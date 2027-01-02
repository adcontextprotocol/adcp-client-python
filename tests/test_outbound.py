"""Behaviour of :mod:`adcp.outbound`, against a real TLS server on loopback."""

from __future__ import annotations

import asyncio
import gzip
import logging
import socket
import ssl
import threading
import time
import zlib
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer
from typing import Any

import httpx2
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519
from cryptography.x509.oid import NameOID

from adcp import outbound
from adcp.outbound import (
    OutboundDeliveryFailed,
    OutboundRequestBlocked,
    OutboundResult,
    asend,
    guarded_client_factory,
    retry_after_seconds,
    send,
    validate_url,
    validate_url_for_registration,
)
from adcp.signing.crypto import ALG_ED25519
from adcp.webhook_auth import AdcpLegacyHmacStrategy, JwkSignerStrategy, WbaSignerStrategy

Reply = tuple[int, dict[str, str], bytes]


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self) -> None:
        # Skip HTTPServer's reverse DNS lookup of its own address, which can be slow.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = "localhost", self.server_address[1]


class Origin:
    """A TLS server that answers from a script and records what it received."""

    def __init__(self, url: str) -> None:
        self.url = url
        self.replies: list[Reply] = []
        # Written to the socket in place of the next reply, pausing between chunks.
        self.drip: tuple[list[bytes], float] | None = None
        self.requests: list[dict[str, Any]] = []


@pytest.fixture(scope="module")
def tls_files(tmp_path_factory: pytest.TempPathFactory) -> tuple[str, str]:
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    directory = tmp_path_factory.mktemp("tls")
    cert_path, key_path = directory / "cert.pem", directory / "key.pem"
    cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return str(cert_path), str(key_path)


@pytest.fixture
def origin(tls_files: tuple[str, str], monkeypatch: pytest.MonkeyPatch) -> Iterator[Origin]:
    cert_path, key_path = tls_files
    # Honoured by ssl.create_default_context(), which the pinned transports use,
    # so the certificate is verified rather than verification being turned off.
    monkeypatch.setenv("SSL_CERT_FILE", cert_path)
    # The server listens on IPv4 only, and some machines list ::1 first for localhost.
    resolve = socket.getaddrinfo
    monkeypatch.setattr(
        "socket.getaddrinfo",
        lambda host, *args, **kwargs: resolve(
            "127.0.0.1" if host == "localhost" else host, *args, **kwargs
        ),
    )
    state = Origin("")

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def handle_any(self) -> None:
            length = int(self.headers.get("content-length") or 0)
            state.requests.append(
                {
                    "method": self.command,
                    "path": self.path,
                    "headers": {k.lower(): v for k, v in self.headers.items()},
                    "body": self.rfile.read(length),
                }
            )
            if state.drip is not None:
                chunks, pause = state.drip
                self.close_connection = True
                try:
                    for chunk in chunks:
                        self.wfile.write(chunk)
                        time.sleep(pause)
                except OSError:
                    pass  # the client gave up, which is what these tests want
                return
            status, headers, body = state.replies.pop(0) if state.replies else (200, {}, b"{}")
            self.send_response(status)
            for key, value in headers.items():
                self.send_header(key, value)
            if "Content-Length" not in headers:
                self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = do_POST = handle_any  # noqa: N815

        def log_message(self, *args: Any) -> None:
            pass

    server = Server(("127.0.0.1", 0), Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert_path, key_path)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    state.url = f"https://localhost:{server.server_port}/hook"
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    try:
        yield state
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


Call = Callable[..., OutboundResult]


@pytest.fixture(params=["send", "asend"])
def call(request: pytest.FixtureRequest) -> Call:
    """``send`` and ``asend`` behind one signature, with fast retries."""

    def run(url: str, **kwargs: Any) -> OutboundResult:
        kwargs = {"allow_private": True, "backoff_base_seconds": 0, **kwargs}
        if request.param == "send":
            return send(url, **kwargs)
        return asyncio.run(asend(url, **kwargs))

    return run


def _resolve_to(monkeypatch: pytest.MonkeyPatch, *addresses: str) -> list[str]:
    """Make DNS answer with each address in turn, repeating the last.

    Connecting to an address also goes through ``getaddrinfo``; that is not a
    lookup, so it is passed on.
    """
    asked: list[str] = []
    real = socket.getaddrinfo

    def fake(host: str, *args: Any, **kwargs: Any) -> Any:
        if host in addresses:
            return real(host, *args, **kwargs)
        address = addresses[min(len(asked), len(addresses) - 1)]
        asked.append(host)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 0))]

    monkeypatch.setattr("adcp.signing.jwks.socket.getaddrinfo", fake)
    return asked


# -- delivery ---------------------------------------------------------------


def test_returns_the_response(origin: Origin, call: Call) -> None:
    origin.replies = [(201, {"Content-Type": "application/json", "X-Id": "7"}, b'{"ok": true}')]

    result = call(origin.url, json={"a": 1}, params={"q": "x y"}, headers={"X-Mine": "1"})

    assert (result.http_status, result.attempts) == (201, 1)
    assert result.json() == {"ok": True}
    assert result.headers["x-id"] == "7"
    (seen,) = origin.requests
    assert (seen["method"], seen["path"]) == ("POST", "/hook?q=x+y")
    assert seen["headers"]["x-mine"] == "1"
    assert seen["body"] == b'{"a":1}'


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_retryable_status_is_retried(origin: Origin, call: Call, status: int) -> None:
    origin.replies = [(status, {}, b""), (200, {}, b"done")]

    result = call(origin.url)

    assert (result.content, result.attempts) == (b"done", 2)


def test_attempts_run_out(origin: Origin, call: Call) -> None:
    origin.replies = [(503, {"Retry-After": "0"}, b"")] * 3

    with pytest.raises(OutboundDeliveryFailed) as failure:
        call(origin.url, max_attempts=2)

    assert len(origin.requests) == failure.value.attempts == 2
    assert (failure.value.http_status, failure.value.retry_after) == (503, 0.0)
    assert failure.value.retryable


@pytest.mark.parametrize("status", [400, 401, 404, 410, 501])
def test_other_errors_are_final(origin: Origin, call: Call, status: int) -> None:
    origin.replies = [(status, {}, b"")]

    with pytest.raises(OutboundDeliveryFailed) as failure:
        call(origin.url)

    assert len(origin.requests) == 1
    assert (failure.value.reason, failure.value.http_status) == ("status", status)
    assert not failure.value.retryable


@pytest.mark.parametrize("status", [301, 302, 307, 308])
def test_redirects_are_not_followed(origin: Origin, call: Call, status: int) -> None:
    origin.replies = [(status, {"Location": origin.url + "/elsewhere"}, b"")]

    with pytest.raises(OutboundDeliveryFailed) as failure:
        call(origin.url)

    assert failure.value.http_status == status
    assert len(origin.requests) == 1


@pytest.mark.parametrize("location", ["https://xn--a/", "https://[::1"])
def test_malformed_redirect_is_reported_like_any_other(
    origin: Origin, call: Call, location: str
) -> None:
    origin.replies = [(302, {"Location": location}, b"")]

    with pytest.raises(OutboundDeliveryFailed) as failure:
        call(origin.url)

    assert (failure.value.reason, failure.value.http_status) == ("status", 302)
    assert len(origin.requests) == 1


def test_params_are_added_to_the_urls_own_query(origin: Origin, call: Call) -> None:
    for params in ({"q": "x y"}, {}, None):
        call(origin.url + "?token=a%2Fb&flag", params=params)

    assert [r["path"] for r in origin.requests] == [
        "/hook?token=a%2Fb&flag&q=x+y",
        "/hook?token=a%2Fb&flag",
        "/hook?token=a%2Fb&flag",
    ]


def test_cookies_are_not_carried_into_a_retry(origin: Origin, call: Call) -> None:
    origin.replies = [(503, {"Set-Cookie": "id=1; Path=/"}, b""), (200, {}, b"")]

    call(origin.url)

    assert all("cookie" not in r["headers"] for r in origin.requests)


def test_url_is_not_logged(origin: Origin, call: Call, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        call(origin.url + "?token=s3cret")
        for refused in ("https://example.com:bad/?token=s3cret", "https://?token=s3cret"):
            with pytest.raises(OutboundRequestBlocked):
                call(refused)

    assert "s3cret" not in caplog.text


OK_HEAD = b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\n\r\n"


@pytest.mark.parametrize(
    "chunks",
    [[OK_HEAD] + [b"x"] * 50, [b"HTTP/1.1 103 Early Hints\r\n\r\n"] * 50],
    ids=["slow-body", "endless-103"],
)
def test_deadline_stops_a_receiver_that_drips(
    origin: Origin, call: Call, chunks: list[bytes]
) -> None:
    origin.drip = (chunks, 0.1)
    started = time.monotonic()

    with pytest.raises(OutboundDeliveryFailed) as failure:
        call(origin.url, timeout=1, deadline=0.5)

    assert time.monotonic() - started < 2
    assert (failure.value.reason, failure.value.attempts) == ("timeout", 1)
    assert failure.value.retryable


def test_deadline_covers_dns(call: Call, monkeypatch: pytest.MonkeyPatch) -> None:
    release = threading.Event()

    def slow(*_args: Any, **_kwargs: Any) -> Any:
        release.wait(5)
        raise socket.gaierror("too late")

    monkeypatch.setattr("adcp.signing.jwks.socket.getaddrinfo", slow)
    # asyncio.run() waits for the abandoned lookup, so let it end soon after.
    timer = threading.Timer(1.0, release.set)
    timer.start()

    with pytest.raises(OutboundDeliveryFailed) as failure:
        call("https://slow.example.com/", deadline=0.2)

    timer.join()
    assert (failure.value.reason, failure.value.attempts) == ("timeout", 0)


def test_send_returns_at_the_deadline_while_dns_is_still_stuck(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    release = threading.Event()
    monkeypatch.setattr("adcp.signing.jwks.socket.getaddrinfo", lambda *_a, **_k: release.wait(10))
    started = time.monotonic()
    try:
        with pytest.raises(OutboundDeliveryFailed):
            send("https://slow.example.com/", deadline=0.2)
        assert time.monotonic() - started < 2
    finally:
        release.set()


def test_send_works_inside_a_running_event_loop(origin: Origin) -> None:
    async def run() -> OutboundResult:
        return send(origin.url, allow_private=True)

    assert asyncio.run(run()).http_status == 200


def test_connection_failures_are_retried_then_reported(
    call: Call, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        port = unused.getsockname()[1]

        with caplog.at_level(logging.WARNING, "adcp.outbound"):
            with pytest.raises(OutboundDeliveryFailed) as failure:
                call(f"https://localhost:{port}/hook?secret=s3cret", max_attempts=2)

    assert (failure.value.reason, failure.value.http_status) == ("transport", None)
    assert failure.value.attempts == 2
    assert failure.value.retryable
    assert "s3cret" not in caplog.text


def test_untrusted_certificate_is_refused(
    origin: Origin, call: Call, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SSL_CERT_FILE")

    with pytest.raises(OutboundDeliveryFailed) as failure:
        call(origin.url, max_attempts=1)

    assert failure.value.reason == "transport"
    assert origin.requests == []


def test_environment_proxy_and_netrc_are_ignored(
    origin: Origin, call: Call, monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    netrc = tmp_path / "netrc"
    netrc.write_text("machine localhost login me password hunter2\n")
    netrc.chmod(0o600)
    monkeypatch.setenv("NETRC", str(netrc))
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")

    call(origin.url)

    assert "authorization" not in origin.requests[0]["headers"]


# -- response bodies --------------------------------------------------------


def test_response_over_the_cap_is_refused(origin: Origin, call: Call) -> None:
    origin.replies = [(200, {}, b"x" * 101)]

    with pytest.raises(OutboundDeliveryFailed) as failure:
        call(origin.url, max_response_bytes=100)

    assert (failure.value.reason, failure.value.http_status) == ("response_too_large", 200)
    assert not failure.value.retryable
    assert len(origin.requests) == 1


def test_response_at_the_cap_is_accepted(origin: Origin, call: Call) -> None:
    origin.replies = [(200, {}, b"x" * 100)]

    assert len(call(origin.url, max_response_bytes=100).content) == 100


def _raw_deflate(body: bytes) -> bytes:
    compressor = zlib.compressobj(wbits=-zlib.MAX_WBITS)
    return compressor.compress(body) + compressor.flush()


@pytest.mark.parametrize(
    ("coding", "compress"),
    [("gzip", gzip.compress), ("deflate", zlib.compress), ("deflate", _raw_deflate)],
)
def test_compressed_body_is_decoded(
    origin: Origin, call: Call, coding: str, compress: Callable[[bytes], bytes]
) -> None:
    origin.replies = [(200, {"Content-Encoding": coding}, compress(b"hello" * 50))]

    assert call(origin.url).text == "hello" * 50


def test_cap_applies_after_decompression(origin: Origin, call: Call) -> None:
    bomb = gzip.compress(b"\0" * 5_000_000)
    origin.replies = [(200, {"Content-Encoding": "gzip"}, bomb)]

    with pytest.raises(OutboundDeliveryFailed) as failure:
        call(origin.url, max_response_bytes=len(bomb) + 1)

    assert failure.value.reason == "response_too_large"


def test_error_body_is_not_read(origin: Origin, call: Call) -> None:
    origin.replies = [(503, {}, b"x" * 101), (200, {}, b"ok")]

    assert call(origin.url, max_response_bytes=100).content == b"ok"


@pytest.mark.parametrize(
    ("coding", "body"),
    [
        ("br", b"x"),
        ("gzip", b"not gzip"),
        ("gzip", gzip.compress(b"hello")[:-6]),
        ("gzip", gzip.compress(b"hello") + gzip.compress(b"again")),
    ],
    ids=["unsupported", "not-gzip", "truncated", "two-members"],
)
def test_undecodable_body_is_reported(origin: Origin, call: Call, coding: str, body: bytes) -> None:
    origin.replies = [(200, {"Content-Encoding": coding}, body)]

    with pytest.raises(OutboundDeliveryFailed) as failure:
        call(origin.url)

    assert failure.value.reason == "response_encoding"


@pytest.mark.parametrize(
    ("content_type", "expected"),
    [
        ("text/plain; charset=latin-1", "é"),
        ('text/plain; charset="ISO-8859-1"', "é"),
        ("text/plain; charset=nope", "\ufffd"),
        ("text/plain; charset=punycode", "\ufffd"),
        ("text/plain; charset=hex", "\ufffd"),
        ("text/plain; charset=undefined", "\ufffd"),
        ("", "\ufffd"),
    ],
)
def test_text_uses_the_declared_charset(content_type: str, expected: str) -> None:
    result = OutboundResult(200, {"content-type": content_type}, "é".encode("latin-1"), 1, 0.0)

    assert result.text == expected


@pytest.mark.parametrize("body", [b"", b"{", b"\xff", b"[" * 200_000, b"1" * 5_000], ids=len)
def test_bad_json_is_a_value_error_or_parses(body: bytes) -> None:
    try:
        OutboundResult(200, {}, body, 1, 0.0).json()
    except ValueError:
        return
    assert body.isdigit()  # Python builds without the int length limit accept it


# -- signing ----------------------------------------------------------------


@pytest.mark.parametrize("profile", ["rfc9421", "web-bot-auth"])
def test_sdk_signature_strategy_needs_the_content_type_it_signs(
    origin: Origin, call: Call, profile: str
) -> None:
    key = ed25519.Ed25519PrivateKey.generate()
    strategy: JwkSignerStrategy | WbaSignerStrategy
    if profile == "rfc9421":
        strategy = JwkSignerStrategy(private_key=key, key_id="k", alg=ALG_ED25519)
    else:
        strategy = WbaSignerStrategy(
            private_key=key, agent_origin="https://seller.example.com", key_id="k"
        )
    sign = strategy.build_auth_headers

    call(origin.url, json={"a": 1}, sign=sign)
    call(origin.url, content=b"{}", headers={"Content-Type": "application/json"}, sign=sign)
    assert all("signature" in r["headers"] for r in origin.requests)

    unsignable: list[dict[str, Any]] = [
        {"method": "GET"},
        {"content": b"x", "headers": {"Content-Type": "text/plain"}},
        {"content": b"{}", "headers": {"Content-Type": "application/json; charset=utf-8"}},
    ]
    for kwargs in unsignable:
        with pytest.raises(ValueError, match="Content-Type"):
            call(origin.url, sign=sign, **kwargs)
    assert len(origin.requests) == 2

    # The other strategies do not cover Content-Type.
    call(origin.url, method="GET", sign=AdcpLegacyHmacStrategy(b"s", "k").build_auth_headers)


def test_every_attempt_is_signed_over_what_is_sent(origin: Origin, call: Call) -> None:
    origin.replies = [(503, {}, b""), (200, {}, b"")]
    signed: list[tuple[str, str, bytes]] = []

    def sign(*, method: str, url: str, body: bytes) -> dict[str, str]:
        signed.append((method, url, body))
        return {"Signature": f"n{len(signed)}"}

    call(origin.url, json={"a": 1}, params={"q": "1"}, sign=sign)

    assert signed == [("POST", origin.url + "?q=1", b'{"a":1}')] * 2
    assert [r["headers"]["signature"] for r in origin.requests] == ["n1", "n2"]
    assert [r["body"] for r in origin.requests] == [b'{"a":1}'] * 2


def test_signer_cannot_reframe_the_body(origin: Origin, call: Call) -> None:
    def sign(**_kwargs: Any) -> dict[str, str]:
        return {"Transfer-Encoding": "chunked", "Content-Length": "1", "Host": "evil", "X": "y"}

    call(origin.url, content=b"payload", sign=sign)

    (seen,) = origin.requests
    assert seen["body"] == b"payload"
    assert seen["headers"]["host"].startswith("localhost")
    assert "transfer-encoding" not in seen["headers"]
    assert seen["headers"]["x"] == "y"


# -- destinations -----------------------------------------------------------

REFUSED_WITHOUT_DNS = [
    "http://example.com/",
    "ftp://example.com/",
    "example.com",
    "https://",
    "https://[::1",
    "https://example.com:notaport/",
    "https://user:pw@example.com/",
    "https://user@example.com/",
    "https://127.1/",
    "https://2130706433/",
    "https://0x7f000001/",
    "https://127.0.0.1/",
    "https://10.0.0.1/",
    "https://169.254.169.254/latest/meta-data",
    "https://100.64.0.1/",
    "https://[::1]/",
    "https://[::ffff:10.0.0.1]/",
]


@pytest.mark.parametrize("url", REFUSED_WITHOUT_DNS)
def test_refused_destinations(call: Call, url: str) -> None:
    for check in (
        lambda: call(url, allow_private=False),
        lambda: validate_url(url),
        lambda: validate_url_for_registration(url),
    ):
        with pytest.raises(OutboundRequestBlocked) as refusal:
            check()
        assert str(refusal.value) == outbound._BLOCKED_MESSAGE
        assert not refusal.value.transient


def test_url_the_two_parsers_read_differently_is_refused(
    call: Call, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = _resolve_to(monkeypatch, "127.0.0.1")
    with pytest.raises(OutboundRequestBlocked):
        call("https://exam\tple.com/")  # urllib drops the tab, httpx rejects it

    monkeypatch.setattr(outbound, "validate_uri_static", lambda *_a, **_k: "other.example.com")
    with pytest.raises(OutboundRequestBlocked):
        call("https://example.com/")
    assert asked == []


def test_name_resolving_to_a_private_address_is_refused(
    call: Call, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _resolve_to(monkeypatch, "10.1.2.3")

    with caplog.at_level(logging.WARNING, "adcp.outbound"):
        with pytest.raises(OutboundRequestBlocked) as refusal:
            call("https://rebind.example.com/", allow_private=False)

    assert "10.1.2.3" not in str(refusal.value)
    assert "10.1.2.3" in caplog.text


def test_allow_private_keeps_metadata_and_special_use_blocked(
    call: Call, monkeypatch: pytest.MonkeyPatch
) -> None:
    for address in ("169.254.169.254", "100.64.0.1", "224.0.0.1"):
        _resolve_to(monkeypatch, address)
        with pytest.raises(OutboundRequestBlocked):
            call("https://internal.example.com/")


def test_dns_is_asked_once_per_call(
    origin: Origin, call: Call, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A second lookup would answer with an address nothing listens on.
    asked = _resolve_to(monkeypatch, "127.0.0.1", "127.0.0.2")
    origin.replies = [(503, {"Connection": "close"}, b""), (200, {}, b"")]

    assert call(origin.url).attempts == 2
    assert asked == ["localhost"]


def test_unresolvable_host_is_transient(call: Call, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: Any, **_kwargs: Any) -> Any:
        raise socket.gaierror("temporary failure")

    monkeypatch.setattr("adcp.signing.jwks.socket.getaddrinfo", fail)

    with pytest.raises(OutboundRequestBlocked) as refusal:
        call("https://down.example.com/")
    assert refusal.value.transient


def test_allowed_ports(call: Call) -> None:
    with pytest.raises(OutboundRequestBlocked):
        call("https://localhost:6379/", allowed_ports=frozenset({443}))


def test_registration_check_needs_no_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("resolved a name")

    monkeypatch.setattr("adcp.signing.jwks.socket.getaddrinfo", fail)

    validate_url_for_registration("https://not-up-yet.example.com/hook")
    validate_url_for_registration("https://93.184.216.34/hook")
    for name in ("localhost", "LOCALHOST.", "foo.localhost", "metadata.google.internal"):
        with pytest.raises(OutboundRequestBlocked):
            validate_url_for_registration(f"https://{name}/hook")
    validate_url_for_registration("https://localhost/hook", allow_private=True)


# -- retry schedule ---------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "headers", "expected"),
    [
        (503, {"Retry-After": "5"}, 5.0),
        (503, {"retry-after": " 0 "}, 0.0),
        (429, {"RateLimit-Reset": "9"}, 9.0),
        (429, {"Retry-After": "5", "RateLimit-Reset": "9"}, 5.0),
        (503, {"RateLimit-Reset": "9"}, None),
        (503, {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}, None),
        (503, {"Retry-After": "inf"}, None),
        (503, {"Retry-After": "nan"}, None),
        (503, {"Retry-After": "-5"}, None),
        (503, {}, None),
    ],
)
def test_retry_after_seconds(status: int, headers: dict[str, str], expected: float | None) -> None:
    assert retry_after_seconds(status, headers) == expected


@pytest.mark.parametrize(
    ("retry_after", "expected"),
    [(None, [1.0, 2.0, 4.0]), ("3", [3.0, 3.0, 4.0]), ("9999", [60.0, 60.0, 60.0])],
)
def test_waits_double_and_retry_after_only_lengthens(
    origin: Origin,
    monkeypatch: pytest.MonkeyPatch,
    retry_after: str | None,
    expected: list[float],
) -> None:
    waits: list[float] = []

    async def pause(seconds: float) -> None:
        waits.append(seconds)

    monkeypatch.setattr(outbound, "_pause", pause)
    monkeypatch.setattr("adcp.outbound.random.random", lambda: 0.0)
    headers = {} if retry_after is None else {"Retry-After": retry_after}
    origin.replies = [(503, headers, b"")] * 4

    with pytest.raises(OutboundDeliveryFailed):
        send(origin.url, allow_private=True, max_attempts=4)

    assert waits == expected


def test_no_wait_that_would_pass_the_deadline(origin: Origin, call: Call) -> None:
    origin.replies = [(503, {"Retry-After": "30"}, b"")]
    started = time.monotonic()

    with pytest.raises(OutboundDeliveryFailed) as failure:
        call(origin.url, deadline=10)

    assert time.monotonic() - started < 5
    assert (failure.value.reason, failure.value.retry_after) == ("status", 30.0)


@pytest.mark.parametrize("bad", [{"max_attempts": 0}, {"max_response_bytes": 0}, {"deadline": 0}])
def test_invalid_limits_are_rejected(call: Call, bad: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        call("https://example.com/", **bad)


# -- clients handed to other libraries --------------------------------------


def test_guarded_client_reaches_only_its_own_origin(origin: Origin) -> None:
    origin.replies = [(307, {"Location": "https://127.0.0.1/"}, b"")]

    async def run() -> None:
        factory = guarded_client_factory(origin.url, allow_private=True)
        async with factory(
            headers={"X-Mine": "1"}, timeout=httpx2.Timeout(3.0), follow_redirects=True
        ) as client:
            assert client.timeout == httpx2.Timeout(3.0)
            assert (await client.get(origin.url)).status_code == 307
            for elsewhere in (
                "https://127.0.0.1/",
                "https://localhost:1/",
                origin.url.replace("https:", "http:"),
            ):
                with pytest.raises(OutboundRequestBlocked):
                    await client.get(elsewhere)
        async with factory() as client:
            assert client.timeout.connect is not None

    asyncio.run(run())
    assert len(origin.requests) == 1
    assert origin.requests[0]["headers"]["x-mine"] == "1"


def test_guarded_client_refuses_a_blocked_url() -> None:
    with pytest.raises(OutboundRequestBlocked):
        guarded_client_factory("https://10.0.0.1/mcp")()
