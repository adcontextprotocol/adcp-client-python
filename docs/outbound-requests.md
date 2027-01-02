# Requests to URLs somebody else chose

Webhook URLs, property-list agents, creative agents and brand manifests all come
from a counterparty. Dialling them with a plain HTTP client lets that
counterparty aim your server at your own network.

`adcp.outbound` makes those requests safely in one call:

```python
from adcp.outbound import OutboundDeliveryFailed, OutboundRequestBlocked, asend

try:
    result = await asend(url, method="GET", headers={"Accept": "application/json"})
except OutboundRequestBlocked:
    ...  # the URL was refused and nothing was sent
except OutboundDeliveryFailed as exc:
    ...  # exc.reason, exc.http_status, exc.attempts, exc.retry_after
else:
    data = result.json()
```

`send` is the same call for synchronous code.

| You need to | Use |
|---|---|
| Send an AdCP webhook | `adcp.webhook_sender.WebhookSender` |
| Make any other request | `send` or `asend` |
| Accept a URL to store, without DNS | `validate_url_for_registration` |
| Check a URL as it resolves now | `validate_url` |
| Connect an MCP client | `guarded_client_factory` |

## What it does

- Accepts `https` only.
- Resolves the host once, checks the address, and connects to that address.
  Private, loopback, cloud metadata and other special-use ranges are refused.
- Never follows redirects, and ignores proxy and `.netrc` settings.
- Limits the response to 10 MiB after decompression.
- Gives up after 120 seconds in all, covering DNS, every attempt and the waits
  between them. Change it with `deadline=`. `timeout=` limits each connect, read
  and write, so on its own it does not stop a receiver that answers a byte at a
  time.
- Refuses a URL that carries a username or password. Pass them in `headers`.
- Adds `params` after the URL's own query string.
- Tries up to three times, on 429, 500, 502, 503, 504 and connection failures.
  Set `max_attempts=1` for a request the receiver must not see twice.

`OutboundRequestBlocked` has the same message for every cause, so you can return
it to the party that supplied the URL. The cause is in the `adcp.outbound` log.

Checking a URL when you store it does not make it safe to dial later with another
client, because its DNS can change. Dial it with `send` or `asend`.

## Signing

Pass `sign=` to sign each attempt. It receives the exact method, URL and body and
returns headers, so a retry gets a new signature:

```python
await asend(url, json=payload, sign=strategy.build_auth_headers)
```

`strategy` is any `adcp.webhook_auth.WebhookAuthStrategy`. The RFC 9421
and Web Bot Auth ones, `JwkSignerStrategy` and `WbaSignerStrategy`, always sign
`Content-Type: application/json`. Use them with
`json=`, or with `content=` and exactly that header. Anything else, such as a
`GET`, raises `ValueError`; sign those with `adcp.signing.sign_request`.

`send` runs on its own thread, and calls `sign` there.

## MCP clients

```python
factory = guarded_client_factory(agent_url)
transport = StreamableHttpTransport(agent_url, httpx_client_factory=factory)
```

The client connects only to the scheme, host and port in `agent_url`. Retries,
the deadline and the response limit do not apply to it. Each call to the factory
resolves DNS and blocks while it does, so in an async service with slow DNS build
the client in a worker thread.

## Testing

Pass `allow_private=True` to reach a server on loopback or a private network. It
still has to use `https`, and metadata addresses stay blocked. Never set it from
anything in a request.

## Origin

Adapted from the outbound request guard in the
[Prebid Sales Agent](https://github.com/prebid/salesagent), under the Apache
License 2.0.
