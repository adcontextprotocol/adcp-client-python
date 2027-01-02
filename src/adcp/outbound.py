"""Guarded outbound HTTP for URLs somebody else chose.

An AdCP agent dials addresses its counterparties hand it: webhook URLs,
property-list agents, creative agents, brand manifests. Each of those is a
server-side request forgery risk, and each needs the same handling. This module
is that handling in one call, so a service does not have to assemble it from
:mod:`adcp.signing` at every call site:

* ``https`` only. There is no switch for plain ``http``.
* The host is resolved once, checked against the SDK's address policy
  (:func:`adcp.signing.resolve_and_validate_host`), and every attempt connects
  to that checked address. DNS cannot answer differently at connect time.
* Redirects are never followed. A ``3xx`` is a failed delivery.
* Proxy variables and ``.netrc`` in the environment are ignored.
* The response body is capped, after decompression, and the whole call has a
  deadline, so a receiver that answers slowly cannot hold a worker.
* Failures retry on a bounded schedule (1s, 2s, 4s, each plus jitter), and a
  ``Retry-After`` can lengthen a wait but not shorten it.
* A refusal says only that the URL was refused. The reason goes to this
  module's logger, because telling the party that supplied the URL what an
  internal name resolved to maps the network for them (AdCP
  ``building/by-layer/L1/security.mdx``, "Webhook URL validation (SSRF)").

Use :func:`send` or :func:`asend` to make a request, :func:`validate_url` or
:func:`validate_url_for_registration` to judge a URL you will store and dial
later, and :func:`guarded_client_factory` to give an MCP client the same guard::

    from adcp.outbound import OutboundDeliveryFailed, OutboundRequestBlocked, asend

    try:
        result = await asend(url, json=payload, sign=strategy.build_auth_headers)
    except OutboundRequestBlocked:
        ...  # refused before any connection; do not retry
    except OutboundDeliveryFailed as exc:
        ...  # exc.http_status, exc.attempts, exc.retry_after

For AdCP webhooks prefer :class:`adcp.webhook_sender.WebhookSender`, which also
builds and signs the envelope.

This module is adapted from the outbound request guard in the Prebid Sales Agent
(https://github.com/prebid/salesagent, ``src/core/security/``), copyright its
contributors and used under the Apache License, Version 2.0. It differs in using
the SDK's own address policy and plain exceptions, and in running DNS off the
event loop and under the call's deadline.
"""

from __future__ import annotations

import asyncio
import codecs
import concurrent.futures
import contextvars
import ipaddress
import json as _json
import logging
import math
import random
import re
import threading
import time
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, NoReturn, Protocol
from urllib.parse import urlsplit

import anyio
import httpx
import httpx2

from adcp.signing._idna_canonicalize import canonicalize_host
from adcp.signing.ip_pinned_transport import (
    AsyncIpPinnedTransport,
    build_async_ip_pinned_transport2,
)
from adcp.signing.jwks import (
    SSRFValidationError,
    resolve_and_validate_host,
    validate_resolved_ip,
    validate_uri_static,
)
from adcp.webhook_auth import JwkSignerStrategy, WbaSignerStrategy

logger = logging.getLogger(__name__)

__all__ = [
    "DEFAULT_MAX_RESPONSE_BYTES",
    "MAX_RETRY_AFTER_SECONDS",
    "RETRYABLE_STATUSES",
    "McpClientFactory",
    "OutboundDeliveryFailed",
    "OutboundError",
    "OutboundRequestBlocked",
    "OutboundResult",
    "SignAttempt",
    "asend",
    "guarded_async_client",
    "guarded_client_factory",
    "retry_after_seconds",
    "send",
    "validate_url",
    "validate_url_for_registration",
]

#: Largest response body accepted by default, measured after decompression.
DEFAULT_MAX_RESPONSE_BYTES = 10 * 1024 * 1024

#: The most of a counterparty's ``Retry-After`` a retry will wait. The header is
#: a request, not an instruction: honouring any value would let one response
#: header hold a worker for as long as its sender likes.
MAX_RETRY_AFTER_SECONDS = 60.0

#: Statuses worth another attempt. Every other non-2xx is final.
RETRYABLE_STATUSES: frozenset[int] = frozenset({429, 500, 502, 503, 504})

#: Query parameters, added after any the URL already has. Scalars only; build the
#: query string yourself to repeat a key.
QueryParams = Mapping[str, "str | int | float | bool"]

FailureReason = Literal["status", "transport", "timeout", "response_too_large", "response_encoding"]

# OSError covers ssl.SSLError, which the async backend raises unwrapped for a bad
# TLS record or a receiver that wants a client certificate.
_RETRYABLE_EXCEPTIONS = (
    httpx.TimeoutException,
    httpx.NetworkError,
    httpx.RemoteProtocolError,
    OSError,
)

# The receiver picks the charset, and some Python codecs are not text encodings
# or take time quadratic in the body ("punycode"), so only these are honoured.
_TEXT_CODECS = frozenset(
    {"utf-8", "utf-8-sig", "ascii", "iso8859-1", "cp1252", "utf-16", "utf-16-le", "utf-16-be"}
)
_CHARSET = re.compile(r'charset\s*=\s*"?([A-Za-z0-9_.:-]{1,40})', re.IGNORECASE)

# A host whose last label is a number is an IPv4 address in a spelling such as
# 127.1 or 2130706433, which resolvers accept and ipaddress does not.
_NUMERIC_HOST = re.compile(r"(?:^|\.)(?:[0-9]+|0x[0-9a-f]*)$")

# Headers that describe how the body is framed rather than who sent it. A signer
# returning ``Transfer-Encoding: chunked`` next to the ``Content-Length`` httpx
# already computed makes the receiver read different bytes from the ones signed.
_SIGNER_RESERVED_HEADERS = frozenset({"content-length", "transfer-encoding", "host"})

# Names that only ever mean "this machine" or a cloud metadata service. They are
# refused at registration, where nothing is resolved; when a URL is dialled the
# address policy refuses whatever they resolve to.
_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "metadata",
        "metadata.google.internal",
        "instance-data",
        "host.docker.internal",
        "gateway.docker.internal",
        "docker.host.internal",
    }
)

_BLOCKED_MESSAGE = "outbound request refused: the URL is not an allowed destination"


class OutboundError(Exception):
    """Base for both failures this module raises. Never raised itself."""

    #: Last HTTP status seen, or ``None`` when there was no response.
    http_status: int | None = None
    #: How many times the request was tried.
    attempts: int = 0


class OutboundRequestBlocked(OutboundError):  # noqa: N818
    """The URL was refused before any connection was made.

    The message is the same whatever the reason, so it is safe to return to the
    party that supplied the URL. ``__cause__`` may name the resolved address and
    is not. ``transient`` is true when the host did not resolve, which can be
    temporary; every other refusal is final.
    """

    def __init__(self, *, transient: bool = False) -> None:
        super().__init__(_BLOCKED_MESSAGE)
        self.transient = transient


class OutboundDeliveryFailed(OutboundError):  # noqa: N818
    """The URL was allowed, but the request did not get a 2xx answer.

    ``reason`` says what ended it:

    * ``"status"``: a non-2xx status.
    * ``"transport"``: no response, for example a refused connection, a slow read
      or a TLS failure.
    * ``"timeout"``: the whole call passed its deadline. With ``attempts`` at 0 it
      was still resolving the host and sent nothing.
    * ``"response_too_large"``: the body passed the size cap.
    * ``"response_encoding"``: the body could not be decompressed.

    With the last two the receiver did answer, so it may have acted on the
    request. ``retry_after`` is the wait the last response asked for, in seconds
    and not limited to :data:`MAX_RETRY_AFTER_SECONDS`.
    """

    attempts: int

    def __init__(
        self,
        *,
        reason: FailureReason,
        attempts: int,
        http_status: int | None = None,
        retry_after: float | None = None,
    ) -> None:
        status = f", HTTP {http_status}" if http_status is not None else ""
        super().__init__(f"outbound request failed after {attempts} attempt(s): {reason}{status}")
        self.reason: FailureReason = reason
        self.attempts = attempts
        self.http_status = http_status
        self.retry_after = retry_after

    @property
    def retryable(self) -> bool:
        """Whether the same request could succeed later."""
        if self.reason == "status":
            return self.http_status in RETRYABLE_STATUSES
        return self.reason in ("transport", "timeout")


@dataclass(frozen=True)
class OutboundResult:
    """A 2xx response. Header names are lower-case."""

    http_status: int
    headers: Mapping[str, str]
    content: bytes
    attempts: int
    #: Wall time across all attempts, waits included.
    duration_seconds: float

    @property
    def text(self) -> str:
        """The body as text.

        Uses the ``Content-Type`` charset when it is UTF-8, UTF-16, ASCII,
        Latin-1 or Windows-1252, and UTF-8 otherwise. Bytes that do not decode
        are replaced.
        """
        encoding = "utf-8"
        declared = _CHARSET.search(self.headers.get("content-type", ""))
        if declared is not None:
            try:
                name = codecs.lookup(declared.group(1)).name
            except LookupError:
                name = ""
            if name in _TEXT_CODECS:
                encoding = name
        return self.content.decode(encoding, errors="replace")

    def json(self) -> Any:
        """The body as JSON. Raises :class:`ValueError` if it is not."""
        try:
            return _json.loads(self.content)
        except RecursionError:
            raise ValueError("response JSON is nested too deeply") from None


class SignAttempt(Protocol):
    """Signs one attempt and returns the headers to add.

    Called once per attempt with the method, URL and body that will be sent, so
    an RFC 9421 signature gets a fresh nonce on every retry.

    :meth:`adcp.webhook_auth.WebhookAuthStrategy.build_auth_headers` fits as is.
    The RFC 9421 and Web Bot Auth strategies always sign ``application/json``, so a
    request that carries any other, or none, raises :class:`ValueError` rather
    than going out with a signature no verifier accepts.
    """

    def __call__(self, *, method: str, url: str, body: bytes) -> Mapping[str, str]: ...


class McpClientFactory(Protocol):
    """The ``httpx_client_factory`` shape the MCP SDK and FastMCP call."""

    def __call__(
        self,
        headers: dict[str, str] | None = None,
        timeout: httpx2.Timeout | None = None,
        auth: httpx2.Auth | None = None,
        follow_redirects: bool | None = None,
    ) -> httpx2.AsyncClient: ...


def _refuse(cause: str | SSRFValidationError) -> NoReturn:
    logger.warning("Outbound URL refused: %s", cause)
    if isinstance(cause, SSRFValidationError):
        raise OutboundRequestBlocked(transient=cause.transient) from cause
    raise OutboundRequestBlocked()


def _check_static(url: str, *, allowed_ports: frozenset[int] | None) -> str:
    """Judge everything about ``url`` that needs no DNS; return its hostname."""
    try:
        parts = urlsplit(url)
        _ = parts.port  # parsed on access, and raises if it is not a number
    except ValueError:
        _refuse("URL is malformed")
    if parts.scheme != "https":
        _refuse("scheme is not https")
    if not parts.hostname:
        _refuse("URL has no host")
    # httpx would turn these into an Authorization header, replacing the caller's.
    if "@" in parts.netloc:
        _refuse("URL carries credentials")
    try:
        hostname = validate_uri_static(url, allowed_ports=allowed_ports)
    except SSRFValidationError as exc:
        _refuse(exc)
    # The policy reads the URL with urllib and the request is made with httpx.
    # Refuse a URL the two read differently, or the checked host would not be
    # the host the request names.
    try:
        dialled = canonicalize_host(httpx.URL(url).raw_host.decode("ascii"))
    except (httpx.InvalidURL, UnicodeError):
        _refuse("URL is malformed")
    if dialled != hostname:
        _refuse("URL host is ambiguous")
    return hostname


def _resolve(
    url: str, *, allow_private: bool, allowed_ports: frozenset[int] | None
) -> tuple[str, str]:
    """Resolve ``url`` once under the address policy; return ``(hostname, ip)``."""
    _check_static(url, allowed_ports=allowed_ports)
    try:
        hostname, ip, _port = resolve_and_validate_host(
            url, allow_private=allow_private, allowed_ports=allowed_ports
        )
    except SSRFValidationError as exc:
        _refuse(exc)
    return hostname, ip


def validate_url(
    url: str,
    *,
    allow_private: bool = False,
    allowed_ports: frozenset[int] | None = None,
) -> None:
    """Raise :class:`OutboundRequestBlocked` if :func:`send` would refuse ``url``.

    Resolves DNS and sends nothing. The answer holds for now only: a later
    request still has to go through :func:`send`, which resolves again.
    """
    _resolve(url, allow_private=allow_private, allowed_ports=allowed_ports)


def validate_url_for_registration(
    url: str,
    *,
    allow_private: bool = False,
    allowed_ports: frozenset[int] | None = None,
) -> None:
    """Raise :class:`OutboundRequestBlocked` for a URL that can never be allowed.

    For accepting a webhook or similar URL to store. It does no DNS lookup, so it
    cannot block and a host that is not up yet still registers. It refuses a
    malformed or non-``https`` URL, a literal address the policy blocks in any
    spelling, and names such as ``localhost``. A public name that resolves to a private address
    passes here and is refused when :func:`send` dials it.
    """
    hostname = _check_static(url, allowed_ports=allowed_ports)
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        if _NUMERIC_HOST.search(hostname):
            _refuse("host is a non-standard spelling of an IP address")
        local = hostname in _BLOCKED_HOSTNAMES or hostname.endswith(".localhost")
        if local and not allow_private:
            _refuse("hostname is on the blocklist")
        return
    try:
        validate_resolved_ip(address, allow_private=allow_private)
    except SSRFValidationError as exc:
        _refuse(exc)


def retry_after_seconds(status: int, headers: Mapping[str, str]) -> float | None:
    """How long a response asked us to wait, in seconds, or ``None``.

    Reads ``Retry-After``. On a 429 only, falls back to ``RateLimit-Reset``:
    limiters stamp that on every response, so on any other status it is not a
    request to wait. HTTP dates, negative and non-finite values count as absent.
    """
    names = ("retry-after", "ratelimit-reset") if status == 429 else ("retry-after",)
    lowered = {name.lower(): value for name, value in headers.items()}
    for name in names:
        raw = lowered.get(name)
        if raw is None:
            continue
        try:
            seconds = float(raw.strip())
        except ValueError:
            continue
        if math.isfinite(seconds) and seconds >= 0:
            return seconds
    return None


def _with_params(url: str, params: QueryParams | None) -> httpx.URL:
    """Append ``params``, leaving the URL's own query exactly as it was given."""
    parsed = httpx.URL(url)
    if not params:
        return parsed
    added = str(httpx.QueryParams(params)).encode("ascii")
    return parsed.copy_with(query=parsed.query + b"&" + added if parsed.query else added)


def _check_signer(sign: SignAttempt, request: httpx.Request) -> None:
    signer = getattr(sign, "__self__", None)
    content_type = request.headers.get("content-type")
    if (
        isinstance(signer, (JwkSignerStrategy, WbaSignerStrategy))
        and content_type != "application/json"
    ):
        raise ValueError(
            f"{type(signer).__name__} signs Content-Type: application/json, but this request has "
            f"{content_type!r}; send a JSON body with exactly that Content-Type, or sign with "
            "adcp.signing directly"
        )


class _Delivery:
    """One call to :func:`asend`: its attempts, and why the last one failed."""

    def __init__(
        self,
        *,
        max_attempts: int,
        max_response_bytes: int,
        backoff_base_seconds: float,
        deadline: float,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if max_response_bytes < 1:
            raise ValueError("max_response_bytes must be at least 1")
        if not deadline > 0:
            raise ValueError("deadline must be greater than 0")
        self.max_attempts = max_attempts
        self.limit = max_response_bytes
        self.backoff_base = backoff_base_seconds
        self.deadline = deadline
        self.started = time.monotonic()
        self.attempt = 0
        self.failure: OutboundDeliveryFailed | None = None

    def fail(
        self,
        reason: FailureReason,
        *,
        http_status: int | None = None,
        retry_after: float | None = None,
    ) -> OutboundDeliveryFailed:
        return OutboundDeliveryFailed(
            reason=reason,
            attempts=self.attempt,
            http_status=http_status,
            retry_after=retry_after,
        )

    def timed_out(self) -> OutboundDeliveryFailed:
        last = self.failure
        return self.fail(
            "timeout",
            http_status=last.http_status if last else None,
            retry_after=last.retry_after if last else None,
        )

    async def exchange(
        self, transport: httpx.AsyncBaseTransport, request: httpx.Request
    ) -> OutboundResult | None:
        """Send one attempt. Raises if the answer is final; ``None`` means retry.

        Goes to the transport rather than through ``client.send``, which would
        parse a redirect's ``Location``, log the full URL and keep cookies from
        one attempt for the next.
        """
        self.attempt += 1
        try:
            response = await transport.handle_async_request(request)
            try:
                status = response.status_code
                if not 200 <= status < 300:
                    # Judged before reading: the body of an error is not returned.
                    self.failure = self.fail(
                        "status",
                        http_status=status,
                        retry_after=retry_after_seconds(status, response.headers),
                    )
                    if status not in RETRYABLE_STATUSES:
                        raise self.failure
                    return None
                raw = bytearray()
                async for chunk in response.aiter_raw():
                    raw += chunk
                    if len(raw) > self.limit:
                        raise self.fail("response_too_large", http_status=status)
            finally:
                await response.aclose()
        except _RETRYABLE_EXCEPTIONS as exc:
            # The class only: an httpx message can carry the URL's query string.
            logger.warning("Outbound attempt %d failed: %s", self.attempt, type(exc).__name__)
            self.failure = self.fail("transport")
            return None

        coding = response.headers.get("content-encoding", "")
        try:
            content = _decode(bytes(raw), coding, self.limit)
        except (ValueError, zlib.error) as exc:
            raise self.fail("response_encoding", http_status=status) from exc
        if len(content) > self.limit:
            raise self.fail("response_too_large", http_status=status)
        return OutboundResult(
            http_status=status,
            headers=dict(response.headers),
            content=content,
            attempts=self.attempt,
            duration_seconds=time.monotonic() - self.started,
        )

    def wait_seconds(self) -> float:
        """The wait before the next attempt. Raises when none can be made."""
        assert self.failure is not None
        if self.attempt >= self.max_attempts:
            raise self.failure
        jitter = random.random()  # nosec B311 - spreads retries out, not a secret
        backoff = self.backoff_base * (2.0 ** (self.attempt - 1) + jitter)
        # The ceiling limits the header's part only, so a long backoff is never
        # cut short by it.
        wait = max(backoff, min(self.failure.retry_after or 0.0, MAX_RETRY_AFTER_SECONDS))
        if wait >= self.deadline - (time.monotonic() - self.started):
            raise self.failure  # no time left to try again, so do not wait for nothing
        return wait


def _decode(raw: bytes, content_encoding: str, limit: int) -> bytes:
    """Decompress ``raw``, stopping one byte past ``limit``.

    zlib gets the output budget, so a small body that expands to gigabytes costs
    ``limit`` bytes of memory. The caller rejects a result over the limit.
    """
    coding = content_encoding.strip().lower()
    if coding in ("", "identity") or not raw:
        return raw
    if coding in ("gzip", "x-gzip"):
        wbits = 16 + zlib.MAX_WBITS
    elif coding == "deflate":
        # "deflate" means zlib-wrapped, but some servers send the raw stream.
        wrapped = raw[0] & 0x0F == 8 and int.from_bytes(raw[:2], "big") % 31 == 0
        wbits = zlib.MAX_WBITS if wrapped else -zlib.MAX_WBITS
    else:
        raise ValueError("unsupported content encoding")
    decoder = zlib.decompressobj(wbits)
    content = decoder.decompress(raw, limit + 1)
    if len(content) <= limit:
        if not decoder.eof:
            raise ValueError("truncated compressed body")
        if decoder.unused_data:
            # A second gzip member, or junk. Returning only the first part would
            # look like a complete body.
            raise ValueError("data after the compressed body")
    return content


async def _pause(seconds: float) -> None:
    await asyncio.sleep(seconds)


async def asend(
    url: str,
    *,
    method: str = "POST",
    json: Any = None,
    params: QueryParams | None = None,
    headers: Mapping[str, str] | None = None,
    content: bytes | None = None,
    timeout: float = 10.0,
    deadline: float = 120.0,
    max_attempts: int = 3,
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
    backoff_base_seconds: float = 1.0,
    sign: SignAttempt | None = None,
    allow_private: bool = False,
    allowed_ports: frozenset[int] | None = None,
) -> OutboundResult:
    """Send one guarded request and return its 2xx response.

    DNS runs in a worker thread, so a slow resolver does not stall the loop.

    :param timeout: seconds allowed for each connect, read and write. A receiver
        that sends a byte at a time never exceeds it; ``deadline`` is what stops
        that.
    :param deadline: seconds allowed for the whole call: DNS, every attempt and
        the waits between them.
    :param max_attempts: total tries, the first included. Pass ``1`` for a
        request the receiver must not see twice.
    :param sign: called once per attempt; see :class:`SignAttempt`.
    :param allow_private: also allow loopback and private-network addresses, for
        tests and on-premises deployments. Cloud metadata and other special-use
        ranges stay blocked. Never derive it from a request.
    :param allowed_ports: restrict the destination port, for example to
        :data:`adcp.signing.DEFAULT_ALLOWED_PORTS`.
    :raises OutboundRequestBlocked: the URL was refused; nothing was sent.
    :raises OutboundDeliveryFailed: no 2xx response after the allowed attempts.
    """
    delivery = _Delivery(
        max_attempts=max_attempts,
        max_response_bytes=max_response_bytes,
        backoff_base_seconds=backoff_base_seconds,
        deadline=deadline,
    )
    with anyio.move_on_after(deadline):
        hostname, ip = await asyncio.to_thread(
            _resolve, url, allow_private=allow_private, allowed_ports=allowed_ports
        )
        target = _with_params(url, params)
        transport = AsyncIpPinnedTransport(hostname=hostname, resolved_ip=ip)
        async with httpx.AsyncClient(
            transport=transport, timeout=timeout, trust_env=False
        ) as client:
            while True:
                request = client.build_request(
                    method.upper(), target, json=json, headers=headers, content=content
                )
                # Only codings _decode can expand within the cap.
                request.headers["accept-encoding"] = "gzip, deflate"
                if sign is not None:
                    _check_signer(sign, request)
                    signed = sign(method=request.method, url=str(request.url), body=request.content)
                    for name, value in signed.items():
                        if name.lower() in _SIGNER_RESERVED_HEADERS:
                            logger.warning("Dropped header %r returned by the signer", name)
                            continue
                        request.headers[name] = value
                result = await delivery.exchange(transport, request)
                if result is not None:
                    return result
                await _pause(delivery.wait_seconds())
    raise delivery.timed_out()


def send(
    url: str,
    *,
    method: str = "POST",
    json: Any = None,
    params: QueryParams | None = None,
    headers: Mapping[str, str] | None = None,
    content: bytes | None = None,
    timeout: float = 10.0,
    deadline: float = 120.0,
    max_attempts: int = 3,
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
    backoff_base_seconds: float = 1.0,
    sign: SignAttempt | None = None,
    allow_private: bool = False,
    allowed_ports: frozenset[int] | None = None,
) -> OutboundResult:
    """Blocking :func:`asend`, with the same arguments and failures.

    Runs :func:`asend` on a thread of its own, because a blocking DNS lookup or
    read cannot otherwise be stopped at ``deadline``. ``sign`` is called on that
    thread, with the caller's context variables.
    """
    outcome: concurrent.futures.Future[OutboundResult] = concurrent.futures.Future()

    async def deliver() -> None:
        # Settled here rather than after asyncio.run(), which on its way out waits
        # for an abandoned DNS lookup to finish.
        try:
            result = await asend(
                url,
                method=method,
                json=json,
                params=params,
                headers=headers,
                content=content,
                timeout=timeout,
                deadline=deadline,
                max_attempts=max_attempts,
                max_response_bytes=max_response_bytes,
                backoff_base_seconds=backoff_base_seconds,
                sign=sign,
                allow_private=allow_private,
                allowed_ports=allowed_ports,
            )
        except BaseException as exc:  # noqa: BLE001 - re-raised in the caller
            outcome.set_exception(exc)
        else:
            outcome.set_result(result)

    def run() -> None:
        try:
            asyncio.run(deliver())
        except BaseException as exc:  # noqa: BLE001 - the loop itself failed
            if not outcome.done():
                outcome.set_exception(exc)

    context = contextvars.copy_context()
    threading.Thread(
        target=context.run, args=(run,), name="adcp-outbound-send", daemon=True
    ).start()
    return outcome.result()


class _OneOriginTransport(httpx2.AsyncBaseTransport):
    """Refuses a request for any scheme, host or port but the guarded URL's.

    The pinned transport checks the host alone, so a library talked into another
    URL could send its bearer token to a different port, or over plain ``http``.
    """

    def __init__(self, inner: httpx2.AsyncBaseTransport, *, hostname: str, port: int) -> None:
        self._inner = inner
        self._origin = ("https", hostname, port)

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        url = request.url
        try:
            hostname = canonicalize_host(url.raw_host.decode("ascii"))
        except UnicodeError:
            _refuse("URL is malformed")
        if (url.scheme, hostname, url.port or 443) != self._origin:
            _refuse("request left the origin this client is guarded for")
        return await self._inner.handle_async_request(request)

    async def aclose(self) -> None:
        await self._inner.aclose()


def guarded_async_client(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: httpx2.Timeout | None = None,
    auth: httpx2.Auth | None = None,
    allow_private: bool = False,
    allowed_ports: frozenset[int] | None = None,
) -> httpx2.AsyncClient:
    """An ``httpx2`` client that can only reach ``url``'s origin, at its checked address.

    For a library that owns its own session, such as an MCP transport, where
    :func:`asend` does not fit. It gets the address, redirect and environment
    rules, not the retries, the deadline or the size cap. A request to another
    scheme, host or port raises :class:`OutboundRequestBlocked`.

    Resolves DNS before returning, which blocks the event loop if called on it.
    """
    hostname = _check_static(url, allowed_ports=allowed_ports)
    try:
        transport = build_async_ip_pinned_transport2(
            url, allow_private=allow_private, allowed_ports=allowed_ports
        )
    except SSRFValidationError as exc:
        _refuse(exc)
    client = httpx2.AsyncClient(
        transport=_OneOriginTransport(transport, hostname=hostname, port=urlsplit(url).port or 443),
        headers=headers,
        auth=auth,
        follow_redirects=False,
        trust_env=False,
    )
    # Passing None to the constructor would mean no timeout at all.
    if timeout is not None:
        client.timeout = timeout
    return client


def guarded_client_factory(
    url: str,
    *,
    allow_private: bool = False,
    allowed_ports: frozenset[int] | None = None,
) -> McpClientFactory:
    """An MCP ``httpx_client_factory`` guarded for ``url``.

    Pass the same ``url`` the MCP transport dials. The client refuses every other
    origin, and resolves DNS on each call to the factory; see
    :func:`guarded_async_client`. ``follow_redirects`` is accepted because FastMCP
    always passes it, and ignored.
    """

    def factory(
        headers: dict[str, str] | None = None,
        timeout: httpx2.Timeout | None = None,
        auth: httpx2.Auth | None = None,
        follow_redirects: bool | None = None,
    ) -> httpx2.AsyncClient:
        del follow_redirects
        return guarded_async_client(
            url,
            headers=headers,
            timeout=timeout,
            auth=auth,
            allow_private=allow_private,
            allowed_ports=allowed_ports,
        )

    return factory
