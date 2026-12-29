# Authoring an ADCP server handler

This guide is for teams building AdCP-compliant agents — sales agents,
creative agents, governance agents, signals agents — on top of
`adcp.server`. It captures the patterns that keep handlers spec-compliant
and production-grade, plus the hooks the SDK provides so you don't have
to rebuild middleware that already exists.

## 15-minute decision tree

- **Just want an agent running?** → Start with "The one-file starting
  point" below, then `serve()`.
- **Need auth in front of tools?** → If your proxy already validates
  credentials, use "Pattern 1 — reverse-proxy auth". Otherwise copy
  `examples/mcp_with_auth_middleware.py` — it covers the ContextVars
  pattern, the `DISCOVERY_METHODS` + `DISCOVERY_TOOLS` composed bypass
  (note: `tools/list` is pre-auth by default — see
  [tools/list is unauthenticated by default](#toolslist-is-unauthenticated-by-default)),
  and `hmac.compare_digest`.
- **Multi-tenant?** → Subclass `ToolContext`, populate `tenant_id` in
  your `context_factory`, and read the
  [Multi-tenant typing](#multi-tenant-typing) section. The idempotency
  middleware uses `(tenant_id, caller_identity)` for scope isolation —
  populating `tenant_id` is required for cross-tenant safety.
- **Full context?** → Keep reading.

## The one-file starting point

```python
from adcp.server import ADCPHandler, ToolContext, serve
from adcp.server.responses import capabilities_response, products_response

class MyAgent(ADCPHandler):
    async def get_adcp_capabilities(self, params, context=None):
        return capabilities_response(["media_buy"])

    async def get_products(self, params, context=None):
        return products_response(MY_PRODUCTS)

serve(MyAgent(), name="my-agent")
```

That's a complete AdCP agent. All 57+ other tools return `not_supported`
automatically via the `ADCPHandler` default methods; override only what
your agent actually implements.

**`tools/list` reflects your overrides, not the full spec surface.**
By default the SDK advertises only the tools whose methods your
subclass overrode (plus spec-mandated discovery). The minimal
``MySeller`` above would surface two tools to MCP clients
(``get_adcp_capabilities`` + ``get_products``), not 57 — dropping
~20-30K tokens of unused tool schemas from every client's context.
Pass ``advertise_all=True`` to ``serve()`` / ``create_mcp_server()`` /
``create_a2a_server()`` to restore the full surface (spec-compliance
storyboards, agents that deliberately signal
``not_supported`` on specific tools).

### MCP schema modes

AdCP asks agents to keep each ``tools/list`` page under 128 KiB and not to
publish response schemas there. The defaults follow it:

* **No ``outputSchema``.** Tools still return their result as
  ``structuredContent``; only the listing omits the response schema, as the
  TypeScript SDK's framework tools do. Pass ``advertise_output_schemas=True``
  to ``serve()`` / ``create_mcp_server()`` / ``get_tools_for_handler()`` to
  publish them again.
* **``schema_mode="lean"``** inputs. Every root field keeps its name. A field
  the root schema or a branch of its root rules requires (``packages`` on
  ``create_media_buy``), and every scalar or scalar-list field, keeps its
  schema; every other optional object or array field keeps only its type and
  description. Descriptions keep their first sentence, ``title`` /
  ``examples`` are dropped, and ``x-adcp-schema`` gives the published schema's
  URL for a client that wants the full shape. A 14-tool sales agent lists
  about 95 KB, against 540 KB with the previous defaults.

The server validates every request against the exact bundled contract in
every mode, so a leaner listing never admits a request the contract refuses.
``schema_mode="compact"`` restores the previous default, which keeps each
optional root field's bounded schema (about 285 KB for the same agent without
output schemas). It uses local JSON Schema ``$ref`` entries and ``$defs``, as
``"lean"`` does; MCP clients must resolve those references before inspecting
nested fields. If a client does not resolve local JSON Schema references, use
the compatibility escape hatch when constructing the MCP server:

```python
from adcp.server import create_mcp_server

mcp = create_mcp_server(MyAgent(), schema_mode="inline")
```

``schema_mode="inline"`` restores the historical, reference-free schema at
the cost of a substantially larger ``tools/list`` response — inlining
expands every shared subtree once per reference, so a response model whose
compact form is 25 KB can go out at 4.8 MB. Measure before shipping it:
a buyer applying the AdCP default 4 MiB response budget rejects an oversized
``tools/list`` outright, and the agent then looks unreachable rather than
verbose. The SDK logs the payload size at startup and warns past half the
budget.

``schema_mode="defs"`` is also available when a client resolves references
and needs the complete, unpruned Pydantic schema graph.

**Pinned servers.** A server with an ``adcp_version`` pin, or with
``supported_versions`` (which pins it to the newest listed release),
advertises the bundled wire schemas of that release rather than the Pydantic
graph. ``schema_mode`` applies there too: ``"lean"`` bounds it as above, and ``"compact"`` keeps every root field
with its description and rules, every required nested field, every scalar
with its constraints, and re-admits each dropped optional nested field as
``true``, while dropping nested cross-field rules (``if``/``then``/``else``,
``not``), nested ``x-`` metadata and definition descriptions; ``"defs"`` and
``"inline"`` keep the exact bundled schema, complete ``$defs`` included. The
exact schema is large — a single ``get_products`` response resolves about 280
definitions — and MCP cannot share definitions between tools, so an
eleven-tool seller advertising it listed 106,250 JSON members against a buyer
member bound of 100,000 and could not be called at all (#1692). Compact, the
same seller lists about 17,000.

Buyers bound a response's JSON members (object keys plus array elements) as
well as its bytes, and the MCP client lists tools before every call, so a
listing over either bound fails every tool call. The startup line reports
both figures and warns past half of either bound:

```
mcp server tools/list payload: 466730 bytes and 17181 JSON members across 11 tools
```

**Keeping discovery small.** The two levers are the number of tools you
advertise (declare ``advertised_tools``; avoid ``advertise_all=True`` unless
you mean it) and the schema mode. Both are visible in the startup line:

```
mcp server advertising 13 of 13 tools
mcp server tools/list payload: 1351670 bytes across 13 tools
```

**Declaring ``advertised_tools`` makes that class a discovery base.** Once
declared, the framework measures *subclasses* of that class against it, so a
subclass advertises only what it overrides itself — a subclass of a concrete
seller that adds nothing advertises nothing. Declare the set on the class your
adopters subclass, not on a leaf, and subclass ``ADCPHandler`` with your own
declaration rather than extending someone else's concrete handler.

**Custom handler bases — declare ``advertised_tools``.** The override
filter works perfectly for direct ``ADCPHandler`` subclasses and the
specialized bases (``GovernanceHandler``, ``ContentStandardsHandler``,
etc.). But if you're authoring a *new* specialized base that
introduces its own focused tool set — typically a codegen target like
``adcp.decisioning.handler.PlatformHandler``, or a hand-rolled
``ReadOnlyAnalyticsHandler`` — declare the tool set on the class
itself::

    from typing import ClassVar
    from adcp.server import ADCPHandler

    class ReadOnlyAnalyticsHandler(ADCPHandler):
        advertised_tools: ClassVar[set[str]] = {
            "get_products",
            "get_media_buy_delivery",
        }

        # ... method bodies ...

The framework auto-registers ``ReadOnlyAnalyticsHandler ->
advertised_tools`` at class definition time via
``ADCPHandler.__init_subclass__``. The override filter then runs
against this set instead of inheriting ``ADCPHandler``'s full
surface.

Equivalent imperative form — same outcome::

    from adcp.server import register_handler_tools
    register_handler_tools("ReadOnlyAnalyticsHandler", {"get_products", ...})

Without either declaration, ``serve()`` emits a one-time
``UserWarning`` at boot pointing you at the registration paths. The
warning matters because the alternative — silent over-advertisement
of the full ADCPHandler surface — is exactly the discoverability
gap that bites operators in production: ``tools/list`` returns 57
tools when the agent only handles 2.

**What not to build:** don't use ``advertise_all=True`` as a
workaround for missing registration. The flag exists for legitimate
opt-in cases (storyboards, deliberate ``not_supported`` signaling);
using it to silence the registration warning over-advertises every
tool to every buyer.

## The `_impl` pattern (production-grade)

Production agents usually don't put business logic directly on handler
methods. Instead:

- Business logic lives in `src/core/_impl/` or similar — transport-free,
  takes typed domain objects, returns typed responses.
- `ADCPHandler` methods are thin delegations that pull identity /
  adapter config out of `ToolContext` and call the `_impl` function.

This keeps the tested surface independent of whether the caller came in
via MCP, A2A, HTTP, a background job, or a test. The SDK's server
framework is designed for this shape:

```python
from adcp.server import ADCPHandler, ToolContext
from myagent.impl.products import get_products_impl
from myagent.identity import ResolvedIdentity

class MyAgent(ADCPHandler):
    async def get_products(self, params, context: ToolContext | None = None):
        identity = _resolve_identity(context)
        if identity is None:
            return adcp_error("AUTH_REQUIRED", "Authentication required")
        return await get_products_impl(params, identity=identity)

def _resolve_identity(ctx: ToolContext | None) -> ResolvedIdentity | None:
    if ctx is None or ctx.caller_identity is None:
        return None
    return ResolvedIdentity(
        principal_id=ctx.caller_identity,
        tenant_id=ctx.tenant_id,
        # … adapter config, feature flags, etc. from your DB
    )
```

**Why `return None`, not raise.** Raising a non-``ADCPError`` exception
produces a 500 to the client (see *Error handling* below); the
``return None`` shape lets the handler turn the failure into a
spec-compliant ``adcp_error`` envelope. The next section shows the
DB-enrichment variant of the same pattern.

### ResolvedIdentity with DB enrichment

The `# … adapter config, feature flags, etc. from your DB` comment hides
a second DB hop that most production handlers need. `context_factory`
resolves `caller_identity` from the bearer token; `_resolve_identity`
enriches it with per-principal config that isn't available at auth time.
Return `None` on failure so the calling handler converts it to an error
dict (raising a non-`ADCPError` exception produces a 500 — see
[Troubleshooting](#troubleshooting)):

```python
async def _resolve_identity(ctx: ToolContext | None) -> ResolvedIdentity | None:
    if ctx is None or ctx.caller_identity is None:
        return None
    row = await pool.fetchrow(
        "SELECT tenant_id, db_url, feature_flags "
        "FROM principals WHERE id = $1",
        ctx.caller_identity,
    )
    if row is None:
        return None
    return ResolvedIdentity(
        principal_id=ctx.caller_identity,
        tenant_id=row["tenant_id"],
        db_url=row["db_url"],
        feature_flags=frozenset(row["feature_flags"] or ()),
    )
```

**Resolve once per request** at the top of the handler and check for
`None` before delegating to `_impl`:

```python
async def get_products(self, params, context: ToolContext | None = None):
    identity = await _resolve_identity(context)
    if identity is None:
        return adcp_error("AUTH_REQUIRED")
    return await get_products_impl(params, identity=identity)
```

Passing the resolved identity through avoids compounding DB round-trips
when a single handler call delegates to multiple `_impl`s.

## Typed handler params

Handler methods may declare their `params` as a Pydantic model instead
of `dict[str, Any]`. The dispatcher reads the annotation and
deserialises the incoming request before calling your method — you
get IDE autocomplete, Pydantic validation at the handler boundary, and
typed attribute access in exchange for a one-line signature change.

```python
from adcp.server import ADCPHandler, ToolContext
from adcp.types import GetProductsRequest, GetProductsResponse, Product


class MySeller(ADCPHandler):
    async def get_products(
        self,
        params: GetProductsRequest,
        context: ToolContext | None = None,
    ) -> GetProductsResponse:
        # params.buying_mode, params.promoted_offering, params.brief —
        # typed, validated, autocompleted. No params.get(...) anywhere.
        if params.buying_mode.value == "refine":
            ...
        return GetProductsResponse(products=[...])
```

Import request/response types from `adcp.types` (or the top-level `adcp`).
For a narrower surface, six curated partial modules group types by domain:
`adcp.types.media_buy`, `adcp.types.creative`, `adcp.types.signals`,
`adcp.types.protocol`, `adcp.types.buyer`, and `adcp.types.seller`
(e.g. `from adcp.types.buyer import GetProductsRequest`). Never import
from `adcp.types._generated` — it binds a bare name several schemas
declare to one sort-order winner. `adcp.types.domains.<domain>.<schema>`
is public (it is where codegen defines the class); what still changes on
regeneration is a numbered class NAME, which `adcp.types` aliases.

**Validation errors surface as `INVALID_REQUEST`.** A Pydantic
`ValidationError` at the boundary is converted to a structured AdCP
error with the field path and validation detail — callers see the
spec-typed recovery classification (`correctable`), not a stack trace.
The raw offending value is stripped from the error (SDK sends
`include_input=False` to Pydantic) so mistyped secrets don't echo
back to multi-hop intermediaries.

> **Custom validator caveat.** If you layer `@field_validator` or
> `@model_validator` on a custom params model, **don't f-string the
> offending value into the `ValueError` message**
> (`raise ValueError(f"bad token {v}")`). The message text flows into
> the client-visible error — `include_input=False` only suppresses
> Pydantic's default echo, not your own. Stick to describing the
> constraint (`raise ValueError("token must match pk_… pattern")`).

**Back-compat is automatic.** Handlers that keep `params: dict[str, Any]`
work unchanged. The dispatcher falls back to the dict path when no
Pydantic model is in the annotation — migrate incrementally, one
method at a time. Sibling methods with mixed typed/dict signatures
coexist on the same handler.

**Unions with dict are supported.** `params: GetProductsRequest | dict[str, Any]`
(the shape the specialized SDK bases use internally) works — the
dispatcher picks the first Pydantic branch and deserialises. Existing
handlers that do defensive `GetProductsRequest.model_validate(params)`
inside the method still work: Pydantic's `model_validate` on an
already-typed instance is a no-op (returns the same object; field
validators are skipped — so a custom `@field_validator` layered on a
params model won't fire twice, and won't fire again on the defensive
re-call inside the handler). Note: this no-op applies only when
re-validating an instance of the *same* type; the dispatch-boundary
re-validation described below uses `model_dump → model_validate` and
will fire subclass validators exactly once.

**Custom models too.** You aren't restricted to the SDK's generated
request classes. Any `BaseModel` subclass declared on the first
non-self, non-context parameter triggers typed dispatch — useful when
you want to layer stricter field constraints or business invariants on
top of the spec shape. Define the model at module top-level so
forward-reference resolution works (`from __future__ import
annotations` stringifies all annotations).

This applies to both `ADCPHandler` and `DecisioningPlatform` subclasses.
For `DecisioningPlatform`, the framework detects when your platform
method's first parameter annotation is a stricter subclass of the
library's base request type and automatically re-validates the
already-deserialized params through your subclass before calling your
method. For example, a subclass with `extra="forbid"` will reject
unknown fields at the dispatch boundary, and a `@field_validator` that
narrows an enum will fire before your business logic runs. A
`pydantic.ValidationError` from this re-validation surfaces as
`INVALID_REQUEST / correctable` on the wire — not as an opaque
`INTERNAL_ERROR`.

## Authentication

For a server serving both bearer-token and trusted-proxy/mTLS tenants, use
[`BearerTokenAuth(resolve_principal=...)`](principal-resolution.md) with
unauthenticated access disabled. The same typed resolver runs on MCP and A2A.

The SDK does not enforce authentication. There are two supported
integration patterns:

### Pattern 1 — reverse-proxy auth

The proxy (nginx, Caddy, Envoy) validates credentials and forwards only
authenticated requests. The SDK trusts the proxy's decision. Simplest,
and the right choice when your identity provider and tool endpoints run
behind the same gateway.

### Pattern 2 — in-process HTTP middleware (recommended)

Use `BearerTokenAuthMiddleware` and `auth_context_factory` from
`adcp.server`. The SDK owns the four security-critical concerns
(ContextVar carrier, `hmac.compare_digest`, discovery-method bypass,
reset-in-finally); you supply only `validate_token`:

```python
from adcp.server import (
    BearerTokenAuthMiddleware,
    Principal,
    auth_context_factory,
    create_mcp_server,
)

async def validate_token(token: str) -> Principal | None:
    row = await db.fetch_token(token)
    if row is None or row.revoked:
        return None
    return Principal(caller_identity=row.principal_id, tenant_id=row.tenant_id)

mcp = create_mcp_server(MyAgent(), context_factory=auth_context_factory)
app = mcp.streamable_http_app()
app.add_middleware(BearerTokenAuthMiddleware, validate_token=validate_token)
```

`validate_token` may be sync or async — whichever matches your token
store. Return `None` to reject; don't raise (exceptions become 500s
and leak the presence of an auth path to attackers).

Full worked example: `examples/mcp_with_auth_middleware.py`. Integration
test proving the composition: `tests/test_mcp_middleware_composition.py`.

#### Reading "who's calling?" — `auth_principal` vs `caller_identity`

The two identity-shaped fields adopters see have distinct purposes and
the wrong read silently misroutes authorization decisions.

- **`ctx.auth_principal`** — the verified caller's identity label.
  Read this for per-principal ACLs ("can principal X mutate this
  buy?"). Sourced from `AuthInfo.principal` on signed-request flows
  and from the `current_principal` ContextVar on bearer flows.
  `None` for unauthenticated dev fixtures.
- **`ctx.caller_identity`** — a cache scope key, not a principal.
  At the transport layer (`ToolContext.caller_identity`) it's the
  bare principal; the framework dispatch helper mutates it into a
  composite key (`<store_module>.<store_qualname>:<account_id>`)
  before the handler sees a decisioning `RequestContext`. The
  idempotency middleware reads the composite form. Treat as opaque
  inside dispatch handlers — log or forward, but don't parse,
  compare, or rewrite.

Skill-middleware and `context_factory` code (which run at the
transport layer, before dispatch hydration) still read
`context.caller_identity` for legitimate cache / rate-limit keying;
the composite mutation happens later, in `_build_request_context`.

To discriminate auth flows inside a handler — e.g. when a signed-request
buyer and a bearer-token buyer hit the same handler and you want
flow-specific authorization — read `ctx.auth_info.kind`. On bearer
flows the dispatch helper synthesizes
`AuthInfo(kind="bearer", principal=...)` from `current_principal`, so
`ctx.auth_info.kind == "bearer"` is the typed predicate (no
`ctx.auth_info is None` check needed for authenticated bearer
traffic). Signed-request flows carry `kind="http_sig"` with a typed
`HttpSigCredential` when the framework verifies signatures
(`serve(request_signature_verification=...)`, or
`adcp.decisioning.serve(signer_keys=...)`); see
[request-signing-migration.md](request-signing-migration.md#framework-verification).

`ctx.auth_info.operator` is a credential-bound label for multi-operator
proxy deployments and is normally `None`. For buyer-declared accounts
(`require_operator_auth: false`) the operator travels in the request's
`account.operator` — read it from there rather than requiring it from
the authenticated caller.

#### Pattern 2a — custom middleware (when the shipped one doesn't fit)

Subclass `BearerTokenAuthMiddleware` to tighten the discovery bypass,
add extra headers, or customise the 401 response. RFC 9421 signed
requests are handled by the framework (see above). For other non-bearer
auth (mTLS, API key via header), write a Starlette
middleware that populates `adcp.server.auth.current_principal` /
`current_tenant` yourself and keep using `auth_context_factory` — the
`ContextVar`s are the contract, not the middleware class.

#### Pattern 2b — tenant routing via subdomain (nginx → bearer)

Production multi-tenant deployments sometimes route to per-tenant
databases by subdomain (`acme.ads.example.com` → Postgres for tenant
`acme`) before validating the bearer token. The correct shape is two
separate middleware layers — not subdomain logic inside `validate_token`:

```python
from contextvars import ContextVar
from starlette.middleware.base import BaseHTTPMiddleware
from adcp.server import BearerTokenAuthMiddleware, Principal

# Populated by SubdomainTenantMiddleware before BearerTokenAuthMiddleware runs.
_routing_tenant: ContextVar[str | None] = ContextVar("routing_tenant", default=None)


class SubdomainTenantMiddleware(BaseHTTPMiddleware):
    """Extracts tenant from the leftmost hostname label (acme.ads.example.com → 'acme')."""

    async def dispatch(self, request, call_next):
        host = request.headers.get("host", "")
        tenant = host.split(".")[0] if host.count(".") >= 2 else None
        token = _routing_tenant.set(tenant)
        try:
            return await call_next(request)
        finally:
            _routing_tenant.reset(token)


async def validate_token(token: str) -> Principal | None:
    routing_tenant = _routing_tenant.get()
    row = await db.fetchrow(
        "SELECT principal_id, tenant_id FROM tokens "
        "WHERE token_hash = digest($1, 'sha256') AND revoked_at IS NULL",
        token,
    )
    if row is None:
        return None
    # Reject if the subdomain tenant disagrees with the token's tenant —
    # guards against cross-tenant token replay.
    if routing_tenant and row["tenant_id"] != routing_tenant:
        return None
    return Principal(caller_identity=row["principal_id"], tenant_id=row["tenant_id"])


app.add_middleware(BearerTokenAuthMiddleware, validate_token=validate_token)
app.add_middleware(SubdomainTenantMiddleware)  # outermost → runs first
```

> **Middleware order.** Starlette applies `add_middleware` calls from
> bottom to top — `SubdomainTenantMiddleware` is added last so it wraps
> outermost and runs first, populating `_routing_tenant` before
> `BearerTokenAuthMiddleware` calls `validate_token`. Invert the order
> and `_routing_tenant.get()` returns `None` on every request.

### Discovery tools bypass auth

Per AdCP spec, `get_adcp_capabilities` is the handshake — clients MUST
be able to call it before authenticating. The SDK exports the list as a
frozenset:

```python
from adcp.server import DISCOVERY_METHODS, DISCOVERY_TOOLS

async def dispatch(self, request, call_next):
    method, tool_name = _peek_jsonrpc(request)
    is_discovery = method in DISCOVERY_METHODS or (
        method == "tools/call" and tool_name in DISCOVERY_TOOLS
    )
    if not is_discovery:
        self._require_valid_token(request)
    return await call_next(request)
```

Your agent may have additional public discovery tools outside the AdCP
spec (e.g. a public `list_public_formats`); extend with `DISCOVERY_TOOLS
| {"your_tool"}` rather than redefining the set. See also
[tools/list is unauthenticated by default](#toolslist-is-unauthenticated-by-default)
for the MCP-layer handshake methods this same gate covers.

Call `validate_discovery_set` at import time to guard against accidentally
including non-discovery tools in your extension (a common copy-paste error):

```python
from adcp.server import DISCOVERY_TOOLS, validate_discovery_set

MY_DISCOVERY_TOOLS = DISCOVERY_TOOLS | {"list_public_formats", "get_vendor_catalog"}
validate_discovery_set(MY_DISCOVERY_TOOLS)  # raises ValueError for unknown names or mutating tools
```

`validate_discovery_set` does not register the tools — it only validates
the set you pass to your middleware's discovery bypass.

### `tools/list` is unauthenticated by default

MCP's streamable-HTTP transport accepts three JSON-RPC methods as
pre-auth handshake: `initialize` (session setup),
`notifications/initialized` (handshake-completion notification), and
`tools/list` (inventory advertisement). All three are exported as
`DISCOVERY_METHODS` for the composed gate above. This is consistent
with the MCP spec — discovery is a handshake concern — and with the
AdCP spec, where `get_adcp_capabilities` is pre-auth.

An unauthenticated client POSTing `{"method": "tools/list"}` receives
the full tool inventory: names, input schemas, descriptions, and
annotations. The SDK treats tool names and input schemas as
non-sensitive — they are public AdCP spec surface, and AdCP's discovery
flow presumes clients can see them before deciding whether to
authenticate. Freeform description strings are the one leakage vector.
If your deployment:

- **Adds tools outside the AdCP spec** with custom descriptions that
  embed deployment hints (internal names, rollout flags,
  customer-specific surfaces), either scrub the descriptions or gate
  `tools/list`.
- **Ships only spec-defined tools**, the descriptions come from
  `ADCP_TOOL_DEFINITIONS` — already public upstream — and no
  scrubbing is needed.

To gate `tools/list` behind auth, remove it from `DISCOVERY_METHODS`
in your middleware and run the same credential check you run for
`tools/call`. Clients that support auth-on-handshake work fine;
clients that expect pre-auth discovery will break and need an
out-of-band tool manifest.

The integration test at
[`tests/test_mcp_middleware_composition.py`](../tests/test_mcp_middleware_composition.py)
locks the default posture with a positive assertion that `tools/list`
returns 200 without credentials and a negative control that the gate
still lets it through when an invalid bearer is present.

## Custom tools alongside ADCP tools

Some agents need to expose vendor-specific tools (an internal
`list_publishers` endpoint, a custom storyboard hook) that aren't part
of the AdCP spec. `create_mcp_server()` returns a bare FastMCP
instance — register custom tools on it with FastMCP's standard
`@mcp.tool()` decorator:

```python
from adcp.server import create_mcp_server

mcp = create_mcp_server(MyAgent(), name="my-agent")

@mcp.tool()
async def list_publishers(region: str) -> list[dict]:
    """Vendor-specific — not in the AdCP spec."""
    return await my_db.publishers_in(region)

mcp.run(transport="streamable-http")
```

Custom tools appear in `tools/list` alongside the ADCP tools, carry
whatever schema FastMCP generates from the function signature, and do
**not** run through ADCP's spec-driven validation or the `SkillMiddleware`
chain — they're off-spec by construction. Use them for genuinely
vendor-specific surfaces; don't use them to "extend" AdCP operations
(that's what discriminated-union request subclasses are for).

`tools/list` consumers that validate against the ADCP spec will flag
custom tools as unknown. Set expectations accordingly with clients
your agent talks to.

## Request-body size cap

`serve()` installs an ASGI middleware that caps incoming request
bodies at **10 MB by default**. Bodies above the cap are rejected with
HTTP 413 at the ASGI boundary — before FastMCP or a2a-sdk parses the
JSON, and before typed-dispatch runs `model_validate`. This is the
only guard against adversarial callers exhausting validation CPU or
memory with arbitrarily large payloads.

Two layers of enforcement:

1. **Content-Length fast-fail.** If the client advertises a body size
   over the cap, the middleware rejects immediately without reading a
   byte.
2. **Streaming accounting.** For chunked transfers (no
   Content-Length), the middleware totals bytes as they arrive and
   rejects the moment the total crosses the cap.

`GET`, `HEAD`, `OPTIONS` bypass the check (no request body).

Tune via `serve(..., max_request_size=N)`:

```python
# Legitimate multi-package media buys with embedded creative assets
# can run over 10 MB. Bump the cap for those deployments.
serve(MyAgent(), max_request_size=50 * 1024 * 1024)

# Public-facing deployments that only accept small payloads can
# tighten the cap.
serve(MyAgent(), max_request_size=256 * 1024)

# Sellers with genuinely unbounded payloads (not recommended) can
# opt out entirely. You become responsible for enforcing bounds at
# a different layer — usually your reverse proxy or WAF.
serve(MyAgent(), max_request_size=0)
```

Applies to both MCP (streamable-http, sse) and A2A transports. stdio
transport skips the cap since there's no HTTP body to police.

**What this cap does NOT bound.** The middleware caps **bytes** per
request, not **duration**. A slow-loris caller sending 1 byte every
30 seconds stays under the cap forever while tying up a worker. Bound
duration at the layer above:

- `uvicorn --timeout-keep-alive N` caps keep-alive connection idle
  time (but doesn't cover request-body reads).
- Reverse-proxy read timeouts do: nginx `client_body_timeout`, Envoy
  `request_timeout`, Caddy `timeouts.read`.
- Under serverless / platform-managed runtimes (Fly.io, Cloud Run),
  the platform's per-request timeout is the effective upper bound.

For adversarial-tenant deployments, also budget memory: the middleware
buffers the full body up to the cap before replaying to the handler,
so worst-case RSS runs `workers × concurrency × max_request_size`. An
upstream reverse proxy enforcing a smaller per-connection cap is the
right lever if this is too generous.

## Idempotency

The SDK ships an `IdempotencyStore` middleware that honors the
`Idempotency-Key` header per AdCP §idempotency. Requests with the same
`(caller_identity, idempotency_key)` return the cached response instead
of re-executing the handler.

The store keys on `ToolContext.caller_identity` — if your transport
doesn't populate it, per-principal scoping falls through and dedup is
skipped (with a `UserWarning`). A2A populates it automatically from
`ServerCallContext.user`; MCP requires you to wire `context_factory`.

Don't rebuild idempotency in your handler. Import the middleware.

### Protecting the whole server

Give the server a store and every tool that takes an `idempotency_key` is
protected, on MCP and A2A, with no decorator on any method:

```python
from adcp.decisioning import serve
from adcp.server.idempotency import IdempotencyStore, PgBackend

idempotency = IdempotencyStore(
    backend=PgBackend(pool=pg_pool, lock_pool=idempotency_lock_pool),
    ttl_seconds=86_400,
)
serve(MyPlatform(), idempotency=idempotency)
```

On an `ADCPHandler`, set the attribute instead:

```python
class MySeller(ADCPHandler):
    idempotency_store = idempotency
```

What the SDK then does for each keyed tool:

- A repeat of the same request returns the first response with
  `replayed: true`. Your method doesn't run, so completion webhooks aren't sent
  again. A repeat of an async request returns the same `task_id`.
- The same key with a different payload, or on a different tool, is
  `IDEMPOTENCY_CONFLICT`.
- A write without a key is refused with `INVALID_REQUEST`. AdCP 2.5 buyers are
  exempt because that release has no key; their calls run without dedup.
- `get_products` is protected when the buyer sends a key.
- Only successful responses are stored. A failure leaves the key free to retry.
- A key whose replay window has passed is refused with `IDEMPOTENCY_EXPIRED`, so
  a late retry can't repeat the write.
- An agent that creates new keys too fast gets `RATE_LIMITED` with `retry_after`.
  Retries of keys it already used still replay.
- `get_adcp_capabilities` declares the store and its replay window.

Keys are scoped to the tenant, the authenticated agent and the account, and to
the session for `si_send_message`. A caller with no identity is refused. The
tenant and agent come from your `context_factory`, or from the SDK's auth
middleware if you don't set one. If agent names are only unique within a tenant,
set `Principal.tenant_id` or use `SubdomainTenantMiddleware`.

**Account checks.** A replay returns before your method runs. On a
`DecisioningPlatform` the SDK resolves and authorizes the account first, so an
agent that has lost access gets the error rather than the old response. Your
`AccountStore` is therefore called twice for a new write. On an `ADCPHandler`,
override `resolve_idempotency_account(tool_name, params, context)`: check the
caller's access, raise if it's gone, and return your account id.

**Limit on new keys.** Each agent may store 60 new keys a second on each account,
and up to 300 a second over any 10 seconds. That is the spec's recommendation.
Raise it if your buyers send larger bursts:

```python
from adcp.server.idempotency import IdempotencyInsertLimit

idempotency = IdempotencyStore(
    backend=backend,
    insert_limit=IdempotencyInsertLimit(per_second=120, burst=5_000),
)
```

The count is kept in each server process, so with four workers an agent can reach
four times the limit; divide it if that matters. Failed requests don't count.
Keyed `get_products` calls have their own budget, `read_insert_limit`, with the
same defaults. AdCP requires you to document that one for your buyers.

**Expired keys.** A key is remembered for one more `ttl_seconds` after its replay
window, then forgotten; after that it runs as a new request. Change this with
`expired_key_retention_seconds`. Stored responses are kept for as long, so the
default doubles the storage a key needs. A retry up to 60 seconds late still
replays.

**What is still yours.** The store can't tell whether your ad server accepted an
order if the process dies before the response is stored; deduplicate that call
on the buyer's key. Use a durable backend in production.

Methods that still have `@store.wrap` keep working; the server-wide store
handles the call and the decorator steps aside. Responses the decorator stored
earlier are not found under the server-wide scope, so a retry that spans the
upgrade can run again. Don't use `IdempotencyStore.reserve` inside a server
that has a server-wide store. `sync_reporting_receipts` keeps the reporting
service's own replay.

### Wiring `@store.wrap` on single methods

To protect only some methods, decorate the mutating handler methods — `create_media_buy`,
`update_media_buy`, and any other operation your agent implements that
has side effects — with `@idempotency.wrap`:

```python
from adcp.server import ADCPHandler, IdempotencyStore, MemoryBackend, ToolContext
from adcp.server.responses import capabilities_response

idempotency = IdempotencyStore(backend=MemoryBackend(), ttl_seconds=86_400)


class MySeller(ADCPHandler):
    @idempotency.wrap
    async def create_media_buy(self, params, context: ToolContext | None = None):
        return my_create_logic(params)

    @idempotency.wrap
    async def update_media_buy(self, params, context: ToolContext | None = None):
        return my_update_logic(params)

    async def get_adcp_capabilities(self, params, context: ToolContext | None = None):
        return capabilities_response(["media_buy"], idempotency=idempotency.capability())
```

A wrapped method may hand off: a `TaskHandoff` or `WorkflowHandoff`
(`ctx.handoff_to_task(...)` / `ctx.handoff_to_workflow(...)`) is returned to
the dispatcher uncached, because it is a control marker rather than a
response. Nothing is stored for that key, so a retry with the same
`idempotency_key` runs the method again; make the work the handoff enqueues
deduplicate on the key. To keep other results out of the replay cache, pass a
predicate: `@idempotency.wrap(cache_response=lambda result: ...)` caches a
result only when it returns `True`.

For production, swap `MemoryBackend()` for `PgBackend` (note the
import path — `PgBackend` lives in `adcp.server.idempotency`, not the
top-level `adcp.server`):

```python
from adcp.server.idempotency import PgBackend
idempotency = IdempotencyStore(
    backend=PgBackend(pool=pg_pool, lock_pool=idempotency_lock_pool),
    ttl_seconds=86_400,
)
```

The Pg-backed store survives restarts and is shared across workers. Size the
dedicated `lock_pool` for the maximum number of concurrently executing unique
idempotent operations; cache-hit replays do not acquire it. The SDK commits
the cache entry while holding the per-key advisory lock, but it does not share
a transaction with unrelated handler business writes. Protect non-idempotent
business effects with a matching database uniqueness constraint.

**`caller_identity` + `tenant_id` must be populated.** The store keys
its cache on `(tenant_id, caller_identity, idempotency_key)`. If
`context.caller_identity` is `None`, the middleware emits a `UserWarning`
and falls through to your handler with no dedup — repeated requests
re-execute and can double-allocate. Always wire `context_factory` on MCP
servers so the auth middleware populates these fields before the handler
runs.

The same decorator works on `DecisioningPlatform` methods. A key reused with
a different payload raises `IdempotencyConflictError`; the dispatcher
projects it, like any other `ADCPTaskError`, to its own code and recovery
(`IDEMPOTENCY_CONFLICT` / `correctable`) on MCP and A2A rather than
`INTERNAL_ERROR`. You don't need your own translator.

## Error handling

**Handler methods return error dicts — they do not raise.** Use
`adcp_error(code)` from `adcp.server`:

```python
from adcp.server import adcp_error

async def create_media_buy(self, params, context=None):
    if params.get("budget", 0) < 500:
        return adcp_error("BUDGET_TOO_LOW", "Budget must be ≥ $500",
                          field="budget", suggestion="Increase to at least $500")
    if rate_limiter.is_over_limit(context.caller_identity):
        return adcp_error("RATE_LIMITED", retry_after=30)
    return my_create_logic(params)
```

`adcp_error` builds the spec-mandated `{"errors": [...]}` dict and
auto-populates the `recovery` field from a 20+ code table — no
hand-maintaining recovery hints. The SDK translates the returned dict to
the correct wire shape: `ToolError` on MCP, `JSON-RPC error` on A2A.

### Error-code taxonomy

| Recovery | Codes (sample) | Client action |
|---|---|---|
| `transient` | `RATE_LIMITED`, `SERVICE_UNAVAILABLE` | Retry with backoff |
| `correctable` | `BUDGET_TOO_LOW`, `INVALID_REQUEST`, `MEDIA_BUY_NOT_FOUND`, `CONFLICT` | Fix the request and resubmit |
| `terminal` | `AUTH_REQUIRED`, `ACCOUNT_NOT_FOUND`, `ACCOUNT_SUSPENDED` | Stop; require human intervention |

Full list: `adcp.server.helpers.STANDARD_ERROR_CODES`.

### `adcp_error` vs `ADCPTaskError`

`ADCPTaskError` is the exception the **client SDK** raises when it
receives an error response. Server-side handler authors never construct
or raise it. The distinction matters when you're writing both sides:

```python
# SERVER — return a structured error dict:
async def create_media_buy(self, params, context=None):
    return adcp_error("PRODUCT_NOT_FOUND", field="product_id",
                      suggestion="Use get_products to discover available products")

# CLIENT — catch the exception the SDK raises on your behalf:
try:
    await client.create_media_buy(params)
except ADCPTaskError as exc:
    if "PRODUCT_NOT_FOUND" in exc.error_codes:
        products = await client.get_products(...)
```

Custom error codes (outside `STANDARD_ERROR_CODES`) default to
`recovery="terminal"`. Override with `adcp_error("MY_CODE", recovery="correctable")`.

### Rejecting a request with every problem

A `DecisioningPlatform` method that validates a whole request raises one
`AdcpError` carrying every problem, so the buyer fixes the request in one
pass. `AdcpError.from_errors` puts the first entry in the envelope
`adcp_error` and all of them in the payload `errors[]`, on MCP and A2A:

```python
from adcp.decisioning import AdcpError

problems = []
if package_budget < floor:
    problems.append(AdcpError("BUDGET_TOO_LOW", message="budget below minimum",
                              recovery="correctable", field="packages[0].budget"))
if end_time <= start_time:
    problems.append(AdcpError("INVALID_REQUEST", message="end_time before start_time",
                              recovery="correctable", field="end_time"))
if problems:
    raise AdcpError.from_errors(problems)
```

Entries may also be generated `Error` models or wire mappings; one without
`recovery` takes the raised error's. To keep a summary envelope instead, pass
the list as `AdcpError("INVALID_REQUEST", message="2 problems", errors=problems)`.
A list in `details["errors"]` whose entries carry a string `code` and
`message` is lifted into `errors[]` too.

### Did the failed mutation apply? (`mutation_outcome`)

AdCP 3.3 lets an error on a state-changing request say whether seller state
changed, so the buyer knows whether to re-plan:

- `not_applied`: you hold pre-commit evidence that nothing was written, such
  as a typed rejection from validation that runs before the first write.
- `unknown`: some of the change may have committed, and the idempotency claim
  is fenced so a same-key resend cannot run the mutation again.
- `applied`: the change committed and the error reports a later failure.

Leave it unset on reads, on warnings and whenever you make no claim. A
timeout, a crash, or anything raised during or after a write is not
pre-commit evidence.

```python
raise AdcpError("BUDGET_TOO_LOW", message="budget below minimum",
                recovery="correctable", field="packages[0].budget",
                mutation_outcome="not_applied")
```

The framework sets `not_applied` itself on the rejections it raises before a
mutating handler runs (schema and model validation, version gates,
pre-validation hooks) and on `IDEMPOTENCY_CONFLICT`. It never sets the field
on an error your method raises, and never on the `INTERNAL_ERROR` that wraps an
unexpected exception.

Reject an unsupported or removed targeting dimension with
`UnsupportedTargetingDimensionError`, which emits `UNSUPPORTED_FEATURE` with
the `unsupported-targeting-dimension` details:

```python
from adcp.decisioning import UnsupportedTargetingDimensionError

raise UnsupportedTargetingDimensionError(
    unsupported_dimension="geo_metros",
    field="packages[0].targeting_overlay.geo_metros",
    deprecated=True,
    replacement_dimension="geo_regions",
    mutation_outcome="not_applied",
)
```

## Response builders

Manual `model_dump()` on response Pydantic objects is error-prone —
you'll drift from the spec's required fields. Use the response builders:

```python
from adcp.server.responses import media_buy_response, products_response

return media_buy_response(
    media_buy_id="mb_123",
    status="active",  # auto-populates valid_actions from the state machine
)
```

One per AdCP operation. Read the `adcp.server.responses` docstrings.

## Update media buy mutation helpers

`UpdateMediaBuyRequest` is a patch: one request can pause the buy,
change package budgets, adjust targeting, and add packages. The
DecisioningPlatform layer keeps dispatch stable, but exposes helpers
that split the patch into logical mutations so your handler can validate
against the buy's current `available_actions[]`.

```python
from adcp.decisioning import (
    AdcpError,
    decompose_update_media_buy,
    disallowed_update_media_buy_mutations,
)


async def update_media_buy(self, media_buy_id, patch, ctx):
    current = await self.media_buys.load(media_buy_id, account_id=ctx.account.id)

    mutations = decompose_update_media_buy(patch, current_media_buy=current)
    disallowed = disallowed_update_media_buy_mutations(
        patch,
        current["available_actions"],
        current_media_buy=current,
    )
    if disallowed:
        first = disallowed[0]
        raise AdcpError(
            "ACTION_NOT_ALLOWED",
            message=f"Update action '{first.action}' is not available",
            recovery="correctable",
            field=", ".join(first.field_paths),
            details={
                "requested_actions": [m.action for m in mutations],
                "allowed_actions": [
                    action["action"] for action in current["available_actions"]
                ],
            },
        )

    return await self.media_buys.apply_update(media_buy_id, patch, mutations)
```

The helpers accept either generated Pydantic requests or plain dicts.
`available_actions` can be the wire shape returned by `get_media_buys`
or a simple list of action strings. For wire-shaped `available_actions`,
the allowed-action helpers default to immediately executable modes:
`self_serve` and `conditional_self_serve`. Actions currently marked
`requires_approval` or `requires_proposal` are treated as unavailable to
a synchronous self-serve update handler. Pass `allowed_modes=None` only
when you intentionally want to check action presence without enforcing
mode.

When current state is supplied, the helper can infer fine actions such
as `increase_budget`, `decrease_budget`, `extend_flight`,
`shorten_flight`, and `reallocate_budget`. Without current state it
emits the closest coarse action, such as `update_budget` or
`update_dates`. Fields without a protocol action mapping remain visible
from `decompose_update_media_buy()` with `action="unknown"`, but they are
not treated as `ACTION_NOT_ALLOWED` by `disallowed_update_media_buy_mutations()`.

## Multi-tenant typing

Production multi-tenant agents usually carry `tenant + principal +
adapter + testing hooks` in their own identity type. `ToolContext`
exposes the fields those handlers need:

- `ToolContext.tenant_id: str | None` — first-class field; populate from
  your `context_factory`. **Required** for multi-tenant deployments
  whose principal IDs are only unique within a tenant (Okta group-scoped,
  SCIM per-tenant, seller-internal employee IDs) — the idempotency
  store keys its cache on `(tenant_id, caller_identity)`, so leaving
  `tenant_id` unset collapses distinct tenants into the same scope and
  enables cross-tenant response replay.
- `ToolContext.metadata: dict[str, Any]` — escape hatch for adapter
  instance handles, testing hooks, per-tenant config blobs.
- Subclassing `ToolContext` is supported — return the subclass from your
  `context_factory` and your handler methods `isinstance(context,
  MyContext)` (or `cast(MyContext, context)` if you've established the
  invariant via the factory) to reach the extra fields.
- `AccountAwareToolContext` is a shipped subclass that adds
  `account_id` + `account` for handlers that need per-request account
  scope. Pair it with `resolve_account_into_context(params, context,
  resolver)` to collapse the standard three-line boilerplate.

When in doubt, subclass: `metadata: dict[str, Any]` loses type safety.

For the full set of scope invariants — what each field means, how
cache keys are composed, what leaks if you populate fields wrong — see
[docs/multi-tenant-contract.md](./multi-tenant-contract.md).

## Account roster: `sync_accounts` and `list_accounts`

Sales-* adopters expose two account-roster tools so buyers can
declare implicit accounts (`sync_accounts`) or discover explicit ones
(`list_accounts`). Both dispatch through optional Protocols on
your `AccountStore`, not through per-specialism platform methods —
implement them on the same object you use for `AccountStore.resolve`.

```python
from adcp.decisioning import (
    AccountStore,
    DecisioningPlatform,
    ResolveContext,
)
from adcp.decisioning.types import Account, SyncAccountsResultRow


class TenantAccountStore:
    resolution = "explicit"

    def resolve(self, ref, auth_info=None):
        return self._load(ref["account_id"])

    # Optional — opts your platform into ``sync_accounts``.
    async def upsert(
        self,
        refs: list,
        ctx: ResolveContext | None = None,
    ) -> list[SyncAccountsResultRow]:
        principal = ctx.auth_info.principal if ctx and ctx.auth_info else None
        return [
            SyncAccountsResultRow(
                brand=ref.brand.model_dump(),
                operator=ref.operator,
                action="created",
                status="active",
                account_id=self._provision(ref, principal),
            )
            for ref in refs
        ]

    # Optional — opts your platform into ``list_accounts``.
    # Note: the framework calls this with the parameter named ``filter``
    # (matching the Protocol signature). Bind it to ``filter_`` inside
    # your impl so you don't shadow the ``filter`` builtin in the
    # method body.
    async def list(
        self,
        filter: dict | None = None,  # noqa: A002 — Protocol param name
        ctx: ResolveContext | None = None,
    ) -> list[Account]:
        filter_ = filter or {}
        principal = ctx.auth_info.principal if ctx and ctx.auth_info else None
        return self._list_for_principal(principal, filter_)


class MySeller(DecisioningPlatform):
    capabilities = ...  # your sales-* claim
    accounts = TenantAccountStore()
```

**The framework auto-advertises `sync_accounts` / `list_accounts`
for every `sales-*` claim.** When your store doesn't expose `upsert`
or `list`, the per-instance advertisement filter drops the missing
tool from `tools/list` AND emits a one-line `logger.info` at first
boot:

```
PlatformHandler dropped 'sync_accounts' from advertised_tools — platform.accounts
does not implement 'upsert'. Implement the optional AccountStoreUpsert Protocol
method (see adcp.decisioning.accounts) to surface this tool on the wire.
```

If a buyer somehow calls a tool you didn't advertise, the shim
returns `NotImplementedResponse(supported=False)` — never an
`AttributeError`.

**Filter shape for `list`.** The framework projects
`ListAccountsRequest` to a flat dict before calling your store:
`status` (string, e.g. `"active"`), `sandbox` (bool), and
`pagination` (`{"max_results": 50, "cursor": "..."}` — already
`model_dump`-ed, never the typed Pydantic instance). `None` values
are stripped, so you can pattern-match present-vs-absent without
explicit `None` checks.

**`ResolveContext` carries the principal.** `ctx.auth_info` is the
verified credential; `ctx.agent` is the registry-resolved
`BuyerAgent` when you've wired a `BuyerAgentRegistry` (preferred for
commercial-relationship gates like
`BILLING_NOT_PERMITTED_FOR_AGENT`). `ctx.tool_name` is
`'sync_accounts'` / `'list_accounts'` for audit logs.

**Wire-envelope wrapping is automatic.** Return
`list[SyncAccountsResultRow]` / `list[Account]` and the framework
projects each row through `to_wire_sync_accounts_row` /
`to_wire_account` (write-only credential strip on
`billing_entity.bank` and `governance_agents[i].authentication`)
and wraps the result as `{"accounts": [...]}` for the wire. Don't
build the envelope yourself — the framework already does it, AND
runs a defense-in-depth credential scrub on the final payload.

For roster-curated stores that reject `sync_accounts` outright (the
adopter manages accounts out-of-band), see
`adcp.decisioning.create_roster_account_store`. For multi-tenant
stores enforcing per-entry tenant isolation, see
`adcp.decisioning.create_tenant_account_store`.

## Account modes and mock-mode upstream routing

The framework recognizes three operationally distinct account modes
([proposal](https://github.com/adcontextprotocol/adcp-client/blob/main/docs/proposals/lifecycle-state-and-sandbox-authority.md)):

- `mode='live'` — production traffic. Adopter's upstream is truth.
- `mode='sandbox'` — adopter's own test infrastructure (test DB, test
  GAM tenant). Test-only surfaces (`comply_test_controller`) are
  admitted; everything else flows through the adopter's normal code
  path.
- `mode='mock'` — points the adapter's HTTP client at a per-tenant
  mock-server fixture URL. Adapter business logic runs unchanged;
  only the upstream URL changes per request.

Adopters mark accounts with their mode in `AccountStore.resolve`. The
framework reads `account.mode` to gate test-only surfaces and route
upstream HTTP.

### Adapter URL contract

Adapters declare their production upstream URL on the platform class.
The URL is fixed per platform — credentials and per-tenant routing
flow through `ctx.auth_info` and `ctx.account.metadata`, not through
the URL.

```python
class GAMPlatform(DecisioningPlatform, SalesPlatform):
    upstream_url = "https://googleads.googleapis.com"
    ...

    async def get_products(self, req, ctx):
        client = self.upstream_for(ctx, auth=self._auth_for(ctx))
        # client._base_url == upstream_url for mode='live'/'sandbox';
        # client._base_url == account.metadata['mock_upstream_url']
        # for mode='mock'.
        data = await client.get("/v1/products")
        ...
```

`upstream_for(ctx)` returns a cached `UpstreamHttpClient` keyed by
`(base_url, id(auth))`. Connection pooling stays correct across
requests; different tenants with different auth strategies get
distinct clients.

### Mock-mode account fixture URLs

Mock-mode accounts populate `metadata['mock_upstream_url']` in their
`AccountStore.resolve` return value:

```python
ExplicitAccounts(loader=lambda aid: Account(
    id=aid,
    mode="mock",
    metadata={"mock_upstream_url": "http://localhost:4500"},
))
```

The mock-server is per-specialism (`bin/adcp.js mock-server
<specialism>`, default port 4500). Adopters or CI start it before
running storyboards. The SDK does not manage the mock-server's
lifecycle — it just points the adapter at the URL.

### Fail-closed cases

`upstream_for(ctx)` raises `AdcpError(code='CONFIGURATION_ERROR')`
when:

- `mode='mock'` and `metadata['mock_upstream_url']` is missing /
  empty / non-string. Fix in `AccountStore.resolve`.
- `mode='live'` / `mode='sandbox'` and `platform.upstream_url is
  None`. Set the class attribute, or mark the account `mode='mock'`.

`recovery='terminal'` — buyers can't fix this; only the adopter's
deployment can.

### Worked example

See `examples/hello_mock_seller.py` for a single platform with four
accounts demonstrating all four routes (live, sandbox, mock-A,
mock-B).

## A2A transport

`serve(MyAgent(), transport="a2a")` wires the same handler through the
A2A protocol with auto-generated agent card (`/.well-known/agent-card.json`,
with the 0.3 alias `/.well-known/agent.json` also served for backwards
compatibility) derived from the `ADCPHandler` methods your class overrides.

### JSON numbers and the `context` echo

A2A carries skill parameters and results in a protobuf `Struct`, which stores
every JSON number as a double. The SDK restores integers on both sides of that
boundary, so the transport stays invisible to handlers and buyers:

- A DataPart's parameters reach your handler with `7` as `int`, as they do
  over MCP.
- The A2A JSON-RPC response writes integral numbers as JSON integers, so a
  buyer's `context` of `{"count": 7}` is echoed as `7`, not `7.0`. This
  covers every field, not just `context`, which helps buyers whose JSON
  decoders reject `7.0` for an integer field.
- The SDK's A2A client restores integers when it reads a result.

A `Struct` cannot tell `7` from `7.0`, so a buyer's `7.0` comes back over
A2A as `7`. The two are the same JSON number, and MCP still echoes `7.0`
as sent. Integers beyond 2^53 lose precision in the `Struct` before the
SDK receives them, so they stay doubles. TextPart JSON never passes through
a `Struct`, so the handler receives its numbers exactly as the buyer sent
them. A custom `message_parser` that calls `MessageToDict` itself receives
the raw doubles.

### Durable task storage

A2A tracks each long-running operation as a `Task` — the default
`InMemoryTaskStore` keeps them in a process-local dict. That's fine for
demos but tasks vanish on restart and don't share across workers.
Production agents inject a durable `TaskStore`:

```python
from adcp.server import serve
from examples.a2a_db_tasks import SqliteTaskStore

serve(
    MyAgent(),
    transport="a2a",
    task_store=SqliteTaskStore("/var/lib/myagent/tasks.db"),
)
```

The `task_store=` kwarg accepts any `a2a.server.tasks.task_store.TaskStore`
subclass. `examples/a2a_db_tasks.py` is a runnable reference SQLite
implementation; swap in asyncpg / aiomysql / Redis for multi-node
deployments. For maximum correctness, implement the store against the
same engine/transaction as your handler's business writes so
"handler success → task save" happens atomically.

**Four things a durable `TaskStore` MUST do — the
`InMemoryTaskStore` got away with ignoring these because crash =
reset; your persistent store can't:**

1. **Filter every read, write, and delete by the authenticated
   principal.** The `TaskStore` ABC hands you a `ServerCallContext` on
   every call; a2a-sdk's `DefaultRequestHandler` always passes it. If
   your `get(task_id, context)` ignores `context.user`, any principal
   that learns another tenant's task id retrieves that tenant's task —
   history, artifacts, PII, all of it. The reference `SqliteTaskStore`
   derives a `scope` column from `context.user.user_name`; override
   `_scope_from_context` if you carry richer identity.
2. **Protect the database file.** Tasks include buyer-supplied
   `Message.parts` content and artifact metadata. On a shared host the
   default umask leaves the database world-readable. Set `0o600` on
   creation (reference does this), mount on an encrypted volume, and
   treat backups as the same trust boundary as the live DB.
3. **Handle concurrent writes explicitly.** Two workers saving the
   same task interleave. `INSERT OR REPLACE` is last-writer-wins and
   will silently revert state (`completed` → `working`). Add a version
   column, a `WHERE updated_at < ?` guard, or wrap updates in a
   transaction with explicit conflict handling.
4. **Garbage-collect terminal tasks.** Without a TTL / sweeper, your
   database grows unbounded and every completed task is retained
   forever — an ever-expanding exfiltration target. Add a periodic
   sweep deleting tasks in `completed` / `canceled` / `failed` states
   older than your retention policy.

### Durable push-notification config storage

Clients subscribe to task progress by calling
`tasks/pushNotificationConfig/set`. a2a-sdk's default behavior is
**push-notif disabled** — the endpoint surfaces
`UnsupportedOperationError` until you wire a store. Sellers that accept
push-notif subscriptions pass one:

```python
from adcp.server import serve
from examples.a2a_db_tasks import (
    SqliteTaskStore,
    SqlitePushNotificationConfigStore,
)

serve(
    MyAgent(),
    transport="a2a",
    task_store=SqliteTaskStore("/var/lib/myagent/tasks.db"),
    push_config_store=SqlitePushNotificationConfigStore(
        "/var/lib/myagent/push_configs.db",
        allowed_destination_hosts=None,  # public-HTTPS mode
    ),
    push_sender=MyPushNotificationSender(...),
)
```

The store controls subscription registration and discovery; the sender
delivers task updates. Configure both for built-in delivery. Supplying a
store without a sender remains supported for custom delivery pipelines, but
the SDK emits a startup warning because subscriptions would otherwise be
accepted without any notification being sent. Implement the a2a-sdk
`PushNotificationSender` interface when its base sender does not match your
HTTP-client lifecycle or tenant-isolation model.

Choose the destination policy explicitly:

| Mode | Wiring | Behavior |
|---|---|---|
| Disabled | Omit `push_config_store` and `push_sender` | Agent card does not advertise push support; registration is unsupported. |
| Public HTTPS | Pass a store with `allowed_destination_hosts=None` | Accept any HTTPS hostname that resolves only to public, non-reserved addresses. |
| Allowlist | Pass a non-empty `frozenset` | Apply the public HTTPS/SSRF checks, then require an exact canonical hostname match. |

The reference examples expose the same modes through `A2A_PUSH_MODE` set to
`disabled` (the default), `public_https`, or `allowlist`. Allowlist mode also
requires `A2A_PUSH_ALLOWED_HOSTS=buyer.example,another.example`.

**Three things a durable push-notification config store MUST do —
beyond the four from the TaskStore section above:**

1. **Validate the client-supplied `url` before persisting.** a2a-sdk's
   push-notif sender POSTs full task JSON to
   whatever URL is stored, with no built-in validation. An attacker
   registering `url=http://169.254.169.254/…` (cloud metadata) or
   `http://localhost:5432/` (internal services) gets SSRF +
   exfiltration in one call — the task JSON that lands on the
   attacker's server includes `history` and `artifacts`. The
   reference stores reject non-HTTPS destinations and DNS results in private,
   reserved, metadata, or special-use ranges before `set_info` writes anything.
   An exact hostname allowlist is an optional additional policy for closed
   deployments; open buyer ecosystems normally use public-HTTPS mode. Repeat
   the DNS/SSRF validation at delivery and pin the connection to the validated
   address so DNS rebinding cannot bypass the registration-time decision.
2. **Treat `PushNotificationConfig.authentication.credentials` and
   `PushNotificationConfig.token` as secrets at rest.** Clients pass
   bearer tokens / shared secrets so the agent's callbacks can
   authenticate. The reference impl serialises them to plaintext JSON
   under `chmod 0o600` — safe on a single-user host but that
   guarantee doesn't survive backups, Docker bind mounts with wrong
   umask, DB-to-Postgres migrations, or shared-volume mounts.
   Production stores should envelope-encrypt those fields, or persist
   opaque references and keep the secrets in a dedicated backend
   (Vault, AWS KMS, GCP Secret Manager).
3. **Scope by principal, not just by tenant.** Current a2a-sdk handler calls
   pass `ServerCallContext` to push-config methods, and the reference store
   derives its scope from the authenticated principal. A `ContextVar` remains
   only as a compatibility fallback for context-free/background calls. The
   store writes that scope on every row. Cross-scope isolation works; **within
   a scope, multiple principals can still overwrite each other's
   configs** (same `(scope, task_id)`, client omits `config_id`, PK
   collision). For multi-principal-per-tenant deployments, widen the
   scope to include the principal (e.g. `f"{tenant}:{principal}"`) or
   require clients to supply an explicit `config_id`.

**Scoping caveat.** The reference impl's ContextVar approach has a
known gap: a2a-sdk's push-notif sender runs in a background
`asyncio.Task` that inherits the ContextVar snapshot from
task-creation time. If the seller's auth middleware has already reset
the ContextVar before the sender reads it, `get_info` returns empty
and notifications silently drop. Sellers running non-blocking
push-notifs must propagate scope into the sender path explicitly —
either capture the scope at `set_info` time and stash it alongside
the config, or override a2a-sdk's `BasePushNotificationSender` to
re-set the ContextVar before calling `get_info`. Not yet addressed in
the SDK.

**Operator-facing failure modes.** When `scope_provider` returns
`None`, the reference store falls through to an `__anonymous__`
bucket and emits a one-time `UserWarning`. Silent fall-through would
share one push-notif bucket across every unauthenticated caller. The
warning is the signal your auth middleware isn't populating the
ContextVar — treat it as a P0.

### Per-skill middleware (audit, activity feeds, rate limiting, tracing)

Every skill dispatch — on **both** the MCP and A2A transports — can be
wrapped in a chain of middleware callables. Pass them as
`middleware=[...]` to `create_mcp_server` / `create_a2a_server` /
`serve` — first entry wraps outermost, matching Starlette/ASGI
ordering. The same list works across transports; write once, apply to
both:

```python
from adcp.server import SkillMiddleware, ToolContext, serve

async def audit_middleware(
    skill_name: str,
    params: dict,
    context: ToolContext,
    call_next,
) -> Any:
    started = time.monotonic()
    try:
        result = await call_next()
    except Exception as exc:
        audit_log.failure(skill_name, context.caller_identity, exc)
        raise
    audit_log.success(
        skill_name,
        context.caller_identity,
        elapsed_ms=(time.monotonic() - started) * 1000,
    )
    return result

# Works on MCP:
serve(MyAgent(), middleware=[audit_middleware])

# Same middleware list, A2A transport:
serve(MyAgent(), transport="a2a", middleware=[audit_middleware])
```

**Semantics worth knowing:**

- **Composition — put audit outermost.** `middleware=[Audit(),
  RateLimit(), Metrics()]` runs `Audit → RateLimit → Metrics →
  handler` on the way in and unwinds in the opposite order. **If you
  put rate-limiting before audit, rejected requests disappear from
  your audit log** — often the most interesting events for security
  review. Audit always outermost.
- **Short-circuit — cache keys MUST include principal + tenant.** A
  middleware that returns without calling `call_next()` stops the
  chain; its return value becomes the dispatch result. Rate limiters
  / feature flags use this. **Caching middleware that short-circuits
  must key on `(skill_name, params, context.caller_identity,
  context.tenant_id)`** — a cache keyed only on `skill_name + params`
  serves principal A's data to principal B on a matching-params call.
- **Exception observation — never swallow an `ADCPError`.** Catch
  around `await call_next()` to log failures. Re-raise to let the
  executor's normal error path take over (`ADCPError` → failed task
  with `adcp_error` DataPart; other exceptions → opaque failed task
  whose only DataPart is the request's echoed `context`, if it had one).
  Swallowing an `ADCPError` (especially `IdempotencyConflictError` or
  `ADCPTaskError`) and returning a fake-success dict silently converts
  a rejected mutation into a "completed" task — double-billing,
  double-allocation, duplicated side effects. Don't.
- **Exception messages end up in server logs.** Middleware-raised
  exceptions flow through `logger.exception` in the executor before
  client-facing sanitisation. Don't format `params` or
  `context.caller_identity` into exception text — operators read those
  logs.
- **Retry is supported.** Call `call_next()` more than once (e.g.
  retry-on-transient-error middleware). Each call gets a fresh
  inner chain — composition is re-entrant by design.
- **Transform on return, not on input.** `params` passed in is the
  same dict every middleware sees. Mutating it doesn't change what
  the next layer receives. Transforms happen on the *return* side by
  modifying the value of `await call_next()`.
- **Context access**: the middleware sees the `ToolContext` produced
  by the `context_factory` (or the a2a-sdk fallback). Tenant id,
  caller identity, anything your factory populates. `ContextVar`s set
  before `call_next()` propagate to the handler — no `asyncio.create_task`
  needed.

**Security — middleware is a data processor for the full skill
payload.** `params` carries decoded buyer briefs, budgets, brand
refs, proposal text, PII in message parts. `context` carries
`caller_identity` + `tenant_id`. Installing a third-party middleware
(SaaS audit, observability vendor, bespoke tracing) hands that vendor
the complete skill surface. Treat it as a data processor under your
GDPR/CCPA controller-processor agreements.

`SkillMiddleware` applies on both transports — pass the same list to
`create_mcp_server(middleware=...)` and `create_a2a_server(middleware=...)`,
or to `serve(middleware=...)`. Per-transport HTTP middleware (the
`BearerTokenAuthMiddleware` from Pattern 2 above, for instance) is a
separate concern — HTTP middleware runs before JSON-RPC decode;
`SkillMiddleware` runs after skill dispatch is resolved.

### Enforcing signed campaign governance

An agent that declares `governance.campaign` and
`adcp.governance_enforcement` must verify the buyer's opaque
`governance_context` before performing a governed side effect. The service
does not receive or interpret the buyer's plan. It derives its actual monetary
commitment from authoritative local state and verifies the signed audience,
caller, task, request hash, commitment ceiling, expiry, and replay identifier.

`make_governance_enforcement_middleware()` applies the same gate to MCP and
A2A dispatch. Verification and atomic replay consumption complete before the
handler runs:

```python
from contextlib import asynccontextmanager

from adcp.governance import (
    GovernanceCommitment,
    InMemoryGovernanceReplayStore,
)
from adcp.server import (
    GovernanceEnforcementDecision,
    IdempotencyStore,
    MemoryBackend,
    make_governance_enforcement_middleware,
    serve,
)

idempotency = IdempotencyStore(MemoryBackend(), ttl_seconds=86400)

@asynccontextmanager
async def enforcement_state(task, params, context):
    # Hold the resource's revision/write lock across delta calculation,
    # authorization, and the eventual handler commit. Never trust a buyer total.
    async with pricing_store.locked_effective_delta(task, params) as delta:
        yield GovernanceEnforcementDecision(
            required=delta.governance_required,
            commitment=GovernanceCommitment(delta.amount, delta.currency),
        )

async def issuer_jwks(claimed_issuer, task, params, context):
    # Resolve the authenticated principal to its buyer domain first. Return a
    # cached resolver only when brand.json declares an exact URL match in a
    # governance-typed agent entry. Never trust the token issuer itself.
    buyer = await buyer_registry.from_principal(context.caller_identity)
    return await buyer.governance_jwks(claimed_issuer)

governance_gate = make_governance_enforcement_middleware(
    tasks={"create_media_buy", "update_media_buy", "accept_proposal"},
    expected_audience="https://seller.example/adcp",
    resolve_issuer_jwks=issuer_jwks,
    idempotency_store=idempotency,
    replay_store=InMemoryGovernanceReplayStore(),
    resolve_enforcement=enforcement_state,
)

serve(MySeller(), middleware=[governance_gate])
```

The in-memory replay store is for tests and single-process development. A
multi-replica production service must supply an atomic shared
`GovernanceReplayStore` that stores the JTI and its idempotency binding
together. `GovernanceReplayStoreAdapter` can reuse an atomic request-signing
backend only within a single service process; its binding comparison is not
shared across replicas. Missing authentication, malformed tokens, unknown
critical claims, binding mismatches, stale authorization, and replay all fail
closed as `PERMISSION_DENIED` before the business handler runs.
Idempotency is deliberately outside authorization: an identical completed
retry returns the cached success even after the original token expires, while
a cache miss verifies a fresh token under the same per-principal request lock.
A supplied token is always verified, even when current account registration or
an authoritative risk-reducing delta says governance is not required.

Services advertising `online_execution_check` also call
`verify_governance_authorization()` on the governance agent's prepared-result
token before commit. Pass the expected `purchase`, `modification`, or
`delivery` phase, the retained opaque action binding as `expected_subject`,
the seller-authoritative `expected_media_buy_id` where required, and a
freshness-bearing `revocation_resolver`. Execution tokens are capped at 30
days and fail closed after the signed revocation status becomes stale.

Buyer/governance-agent helpers live in `adcp.governance`:

- `build_governance_intent_request()` keeps `target_agent` outside the exact
  downstream payload and requires explicit commitments for conditional tasks.
- `build_governance_execution_request()` keeps `plan_id` and the buyer payload
  out of the seller execution check.
- `build_governance_outcome_request()` binds the terminal result to the exact
  approved check and authorization context.
- `normalize_governance_verdict()` rejects invalid modern verdict/field
  combinations, including conditions at execution time or authorization
  tokens attached to denied/conditions responses.
- `issue_governance_authorization()` and
  `verify_governance_authorization()` implement the compact-JWS profile and
  the shared deterministic conformance vectors.

### Alternative A2A wire formats

The default `ADCPAgentExecutor` parses incoming messages expecting
`DataPart(data={"skill": "<name>", "parameters": {...}})` with a
TextPart JSON fallback. Sellers fronting clients that send a
different shape (JSON-RPC 2.0 bodies, vendor-specific DataParts, bare
TextPart with a different skill layout) can pass a custom
`message_parser`:

```python
from adcp.server import MessageParser, create_a2a_server

def my_parser(context):
    # Parse your wire shape; return (skill_name, params) or (None, {}).
    msg = context.message
    ...
    return skill_name, params

app = create_a2a_server(MyAgent(), message_parser=my_parser)
```

Compose with the default when accepting both shapes — call
`ADCPAgentExecutor._default_parse_request` as a fallback after your
parser returns `(None, {})` for legacy clients.

### Known gaps

All three Phase-2 A2A hooks (#224 TaskStore, #225 PushNotificationConfigStore,
#226 SkillMiddleware) have landed. A2A adoption now reaches parity with
MCP for production agents.

## Webhooks

Synchronous terminal responses do not emit task webhooks. This is the default:
`auto_emit_completion_webhooks=False`. The buyer already has the result inline,
and no registry task exists for a webhook `task_id`.

`TaskHandoff` and `WorkflowHandoff` are different: a push-configured asynchronous
task requires a durable publisher that atomically records the terminal result and
its outbound delivery before acknowledging completion. The PostgreSQL extra now
provides that contract through `PgTaskWebhookOutbox` coupled to `PgTaskRegistry`.
With the default `auto_emit_task_webhooks=True`, push-configured handoffs are
admitted only when this atomic registry/outbox pair is wired, or when a conformant
external owner is declared.

```python
from adcp.decisioning import PgTaskRegistry, PgTaskWebhookOutbox, serve
from adcp.webhook_sender import WebhookSender
from psycopg_pool import AsyncConnectionPool

pool = AsyncConnectionPool("postgresql://...", open=False)
sender = WebhookSender.from_jwk(webhook_signing_jwk_with_private_d)
outbox = PgTaskWebhookOutbox(
    pool=pool,
    sender=sender,
    encryption_key=task_webhook_encryption_key,  # stable 32-byte secret-manager value
    delivery_retry_horizon_seconds=86_400,
)
registry = PgTaskRegistry(pool=pool, task_webhook_outbox=outbox)

async def startup():
    await pool.open()
    await registry.create_schema()
    await outbox.create_schema()

async def shutdown():
    await pool.close()

# Keep webhook_signing_managed_externally=False and the default
# auto_emit_task_webhooks=True. The outbox sender is validated at boot.
serve(
    my_platform,
    registry=registry,
    transport="both",
    on_startup=(startup,),
    on_shutdown=(shutdown,),
)
```

In a separately supervised worker process, construct another outbox against
that process's pool and run `await outbox.run_worker()` with the same database
and encryption key; multiple replicas are safe. Avoid an
unretained `create_task()` beside synchronous `serve()`, because it is not tied
to the server's startup/shutdown lifecycle.

The task registry captures URL, buyer-supplied `operation_id`, token, and any
explicit legacy authentication selector and credentials as an encrypted,
authenticated registration when the task is issued. Presence of
`push_notification_config.authentication` selects Bearer or HMAC-SHA256;
absence selects the configured RFC 9421 sender. HMAC-SHA256 is admitted only
when both `PgTaskWebhookOutbox(legacy_hmac_fallback=True)` and the advertised
`webhook_signing.legacy_hmac_fallback` capability are true. Resolver-based
deployments can preserve hardened legacy egress policy with
`legacy_allowed_destination_ports=` and `legacy_transport_hooks=`. Its
`complete()` / `fail()` transaction writes terminal
state and the encrypted, authenticated webhook envelope together. The task-row
copy of the callback registration is cleared in that transaction. Workers use
expiring leases and exact retries; the 1–7 day horizon begins on the first
attempt and must exactly match the advertised value.

### Multi-tenant webhook signing

Multi-tenant sellers can resolve a different signing identity for each trusted
server-side tenant scope. Use `sender_resolver=` on the outbox and pair it with
`webhook_signing_scope_resolver=` on the registry:

```python
from adcp.decisioning import (
    PgTaskRegistry,
    PgTaskWebhookOutbox,
    ScopePermanentlyUnknown,
    ScopeTransientlyUnavailable,
    WebhookSenderResolution,
)

class TenantWebhookSenders:
    async def resolve(self, signing_scope_id: str):
        credential = await internal_key_store.active_for_scope(signing_scope_id)
        if credential is None:
            raise ScopePermanentlyUnknown
        if credential.rotation_in_progress:
            raise ScopeTransientlyUnavailable
        return WebhookSenderResolution(
            sender=credential.webhook_sender,  # cached, lifecycle-managed sender
            # Read from the same trusted record used by request-scoped capabilities.
            advertised_algorithms=frozenset(credential.webhook_signing_algorithms),
        )

def trusted_signing_scope(context):
    # Use only internal tenant/platform metadata populated by the server.
    return context.account.metadata.webhook_signing_scope_id

outbox = PgTaskWebhookOutbox(
    pool=pool,
    sender_resolver=TenantWebhookSenders(),
    encryption_key=task_webhook_encryption_key,
    delivery_retry_horizon_seconds=86_400,
)
registry = PgTaskRegistry(
    pool=pool,
    task_webhook_outbox=outbox,
    webhook_signing_scope_resolver=trusted_signing_scope,
)
```

The scope is encrypted at task issuance, persisted on the durable outbox row,
and authenticated as envelope AAD. The worker resolves a fresh sender on every
attempt, so key rotation changes the signature without changing the stored body
or idempotency key. `ScopeTransientlyUnavailable` releases the row for retry;
`ScopePermanentlyUnknown` quarantines it for operator reconciliation. Every
resolved sender is revalidated as an RFC 9421 sender using an SDK-owned,
IP-pinned transport with private destinations disabled. Its actual key
algorithm must also appear in the trusted scope's advertised algorithm set;
a mismatch is quarantined before any request is sent.

The resolver owns sender lifecycle. Return cached senders whose clients are
closed during application shutdown; do not allocate a new `WebhookSender` (and
therefore a new connection pool) on every delivery attempt.

Never derive the signing scope from `push_notification_config`, the request's
buyer-supplied `context`, or an unqualified buyer account id. It must be an
opaque identifier obtained from trusted internal tenant/platform metadata.
Pass exactly one of `sender=` or `sender_resolver=`; the fixed-sender path and
existing `NULL signing_scope_id` rows remain backward compatible while that
fixed-sender mode is retained. Before switching an existing deployment to
resolver mode, drain or reconcile its pre-migration `NULL` rows: the worker
cannot safely infer a tenant key for them and will quarantine them rather than
guess a signing identity.

Production adopters may set `auto_emit_task_webhooks=False` only when an external
durable outbox owns publication, retries, immutable body/key retention, and
reconciliation. Set `webhook_signing_managed_externally=True` in the corresponding
capabilities and do not wire an SDK sender or supervisor for that path. Handoffs
without push configuration remain pollable through `get_task_status`.

### Sender constructors

Pick one per `WebhookSender` instance. All three share the same
`send_mcp(url, task_id, task_type, operation_id, status, ...)` delivery API.

| Constructor | Auth mode | When to use |
|---|---|---|
| `WebhookSender.from_jwk(jwk)` | RFC 9421 HTTP-signature | AdCP-conformant buyers; spec baseline (`kid`/`alg`/`adcp_use` live in the JWK dict) |
| `WebhookSender.from_bearer_token(token)` | `Authorization: Bearer` | Simplest; no key management; requires TLS |
| `WebhookSender.from_standard_webhooks_secret(secret, key_id=...)` | Standard Webhooks v1 | Svix / Resend / standardwebhooks.com receivers |

### Registration-time URL validation

Validate durable buyer endpoints before persisting `push_notification_config.url`
or `accounts[].notification_configs[].url` from `sync_accounts`:

```python
from adcp import (
    WebhookChallengeError,
    WebhookDestinationPolicy,
    WebhookSender,
    challenge_webhook_destination,
)

sender = WebhookSender.from_jwk(webhook_signing_jwk_with_private_d)

try:
    if config.active is not False:
        # Challenge new or changed active durable subscriptions before
        # activation. Inactive configs are stored without a network challenge.
        await challenge_webhook_destination(
            url=str(config.url),
            account_id=account_id,
            subscriber_id=config.subscriber_id,
            seller_agent_url=seller_agent_url,
            event_types=config.event_types,
            sender=sender,
            authentication=config.authentication,
            signing_profile=config.signing_profile,
            policy=WebhookDestinationPolicy.production(),
            field="accounts[0].notification_configs[0].url",
        )
except WebhookChallengeError as exc:
    return {"errors": [exc.to_error()]}
```

If you only need to preflight a URL before deciding whether the subscription
changed, use `validate_webhook_destination_url` directly:

```python
from adcp import WebhookDestinationPolicy
from adcp.webhooks import WebhookDestinationValidationError, validate_webhook_destination_url

try:
    validation = validate_webhook_destination_url(
        str(config.url),
        field="accounts[0].notification_configs[0].url",
        policy=WebhookDestinationPolicy.production(),
    )
except WebhookDestinationValidationError as exc:
    return {"errors": [exc.to_error()]}
```

Production policy requires HTTPS and rejects private, loopback, link-local,
reserved, and cloud metadata destinations. Use
`WebhookDestinationPolicy.local_development()` only for local fixtures that
need `http://localhost` or private-network endpoints. The helper returns both
`original_url` and `effective_url`; persist the buyer's original URL in durable
subscription state. The proof-of-control helper uses the SDK-managed pinned
transport, posts a `webhook.challenge`, and requires the receiver to echo the
challenge value in a JSON `challenge` or `token` field. For omitted
`authentication`, pass an RFC 9421 sender that supports the config's selected
signing profile without `client=`; use `WebhookSender.from_jwk(...)` for
`adcp/webhook-signing/v1`, and `WebhookSender.from_wba(...)` or
`with_web_bot_auth(...)` for `web-bot-auth`. Bearer/HMAC durable configs must
pass `authentication=config.authentication`; custom egress clients, proxies,
and mTLS transports are reserved for normal delivery paths, not registration
proof-of-control.

### Wholesale feed notifications

`NotificationConfig`, `WholesaleFeedEvent`, and `WholesaleFeedWebhook` are
stable exports from both `adcp` and `adcp.types`. When firing account-scoped
catalog notifications, preserve the subscriber filter and send through
`WebhookSender`:

```python
if event_type in subscription.event_types:
    await sender.send_wholesale_feed_to_subscription(
        subscription=subscription,
        account_id=account_id,
        notification_type=event_type,
        wholesale_feed_version=feed_version,
        cache_scope="public",
        event=event,
    )
```

### Sender vs. supervisor

`WebhookSender` is the transport layer — it constructs and signs one HTTP POST.
`InMemoryWebhookDeliverySupervisor` adds best-effort retries and circuit breakers
for local development. Neither it nor
[`PgWebhookDeliverySupervisor`](webhooks/pg-delivery-supervisor.md) implements
the atomic terminal-state/outbox contract required for TaskHandoff publication;
use `PgTaskWebhookOutbox` with `PgTaskRegistry` for that lifecycle. The older
supervisors remain explicit/manual delivery utilities.

```python
import os
from adcp.webhook_sender import WebhookSender
from adcp.webhook_supervisor import InMemoryWebhookDeliverySupervisor
from adcp.decisioning import serve

sender = WebhookSender.from_bearer_token(os.environ["WEBHOOK_BEARER_TOKEN"])
# Development/manual delivery only; not a TaskHandoff capability backend.
supervisor = InMemoryWebhookDeliverySupervisor(sender=sender)
serve(my_platform, webhook_supervisor=supervisor)
```

This wiring is for explicit/manual sends only. Do not combine an SDK sender or
supervisor with `webhook_signing_managed_externally=True`; the external-owner
TaskHandoff path must leave both unwired.

For the full constructor reference and a migration table from legacy HMAC / bare
`requests.post` patterns, see
[`docs/webhooks/migration-from-fragmented-senders.md`](webhooks/migration-from-fragmented-senders.md).
See `examples/hello_seller_with_webhooks.py` for a runnable end-to-end wiring example.

## MCP stateful Streamable HTTP lifecycle

The default MCP transport is stateful Streamable HTTP. It is fastest when a
client initializes once, reuses the returned `Mcp-Session-Id` for the whole
workflow, and closes the client session when the workflow ends. Do not create a
fresh MCP client for every AdCP operation (`get_products`, `create_media_buy`,
`sync_creatives`, etc.) unless you also close each session promptly.

SDK clients can explicitly terminate the current stateful MCP session by sending
DELETE with the current `Mcp-Session-Id`:

```python
await client.close_mcp_session()
```

The SDK defaults `session_idle_timeout=1800.0`, so abandoned sessions are reaped
after 30 minutes. Public or service-to-service sellers that may see one-shot
callers should tune this lower:

```python
from adcp.server import serve

serve(
    handler,
    session_idle_timeout=300.0,
)
```

For a hard ceiling, set `max_active_sessions`. New session-creating requests are
rejected with HTTP 429 when the cap is reached, while requests that carry an
existing `Mcp-Session-Id` continue:

```python
serve(
    handler,
    session_idle_timeout=300.0,
    max_active_sessions=200,
)
```

If you build the MCP server yourself, `get_mcp_session_stats()` returns a
snapshot you can export to logs or metrics:

```python
from adcp.server import create_mcp_server, get_mcp_session_stats

mcp = create_mcp_server(handler, max_active_sessions=200)
stats = get_mcp_session_stats(mcp).as_dict()
# stats["active_sessions"], stats["session_age_seconds"], etc.
```

To expose session metrics through the opt-in debug surface, wire a session
source when enabling debug endpoints:

```python
import hmac

serve(
    handler,
    enable_debug_endpoints=True,
    session_count_source=lambda: {
        "active_sessions": current_session_count(),
    },
    debug_validate_request=lambda headers: hmac.compare_digest(
        headers.get("x-debug-token", ""),
        "secret",
    ),
)
```

`GET /_debug/sessions` returns the current snapshot. `GET /_debug/traffic` is
still available when you also pass `debug_traffic_source`. For local-only
storyboard runners, pass `debug_public=True` instead of
`debug_validate_request`; do not use public debug routes on network-reachable
deployments.

If your caller is a one-shot container that cannot retain `Mcp-Session-Id`
across operations, use `stateless_http=True` instead of creating abandoned
stateful sessions:

```python
serve(handler, stateless_http=True)
```

## Testing

The integration test pattern in `tests/test_mcp_middleware_composition.py`
is the shape you can copy for your own middleware tests. Key pieces:

- `create_mcp_server(..., context_factory=build_context)` wires the
  context factory.
- `mcp.settings.stateless_http = True` + `mcp.settings.json_response = True`
  disables the session manager so tests don't need a TaskGroup.
- `mcp.settings.transport_security.allowed_hosts = ["localhost"]` allows
  in-process `httpx.ASGITransport` requests through the DNS-rebinding
  guard.
- Run the app's lifespan manually if you're exercising HTTP endpoints.

## Testing hooks — storyboard + header-driven composition

Two orthogonal test-runtime shapes exist in the wild. Compose them via
the same `context_factory` you already wire for auth:

**Storyboard-driven** (SDK-native). Sellers register a
`TestControllerStore` and clients invoke the `comply_test_controller`
skill with a scenario name (`force_media_buy_status`, `simulate_delivery`,
etc.). This is the AdCP spec's compliance-test shape and what the
conformance suite exercises.

**Header-driven** (downstream pattern, e.g. salesagent's
`AdCPTestContext.from_headers(request.headers)`). Clients pass HTTP
headers like `X-AdCP-Test-Mode: slow` and the server adjusts mock
behavior. Useful for scenario-wide state that doesn't fit the
storyboard frame — "every update in this request returns pending",
"this request simulates a delayed ad server".

Before SDK 3.x you had to pick one. As of #227 both compose through
the existing `context_factory`:

```python
from contextvars import ContextVar
from starlette.middleware.base import BaseHTTPMiddleware

from adcp.server import RequestMetadata, ToolContext, create_mcp_server
from adcp.server.test_controller import (
    TestControllerStore,
    register_test_controller,
)

# 1. ContextVar the HTTP middleware populates from request headers.
_test_context: ContextVar[AdCPTestContext | None] = ContextVar(
    "test_context", default=None
)


# 2. Starlette middleware reads headers into the ContextVar per request.
#    Always reset the token in a finally block — otherwise the set
#    value leaks into the next request that reuses this asyncio task
#    (cross-request state bleed; see PR #232's cross-tenant idempotency
#    scoping for the analogous failure mode).
class TestHeaderMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        token = _test_context.set(AdCPTestContext.from_headers(request.headers))
        try:
            return await call_next(request)
        finally:
            _test_context.reset(token)


# 3. context_factory snapshots the ContextVar onto ToolContext.
def build_context(meta: RequestMetadata) -> ToolContext:
    return ToolContext(
        metadata={"test_context": _test_context.get()},
    )


# 4. Store methods that want header-driven state accept `context`.
class MyStore(TestControllerStore):
    async def force_media_buy_status(
        self,
        media_buy_id: str,
        status: str,
        rejection_reason: str | None = None,
        *,
        context: ToolContext | None = None,
    ) -> dict[str, Any]:
        test_ctx = (context.metadata.get("test_context") if context else None)
        if test_ctx and test_ctx.slow_ad_server:
            status = "pending"  # header-driven behavior override
        self.media_buys[media_buy_id] = status
        return {"previous_state": "active", "current_state": status}


# 5. Wire the same factory into both create_mcp_server AND
#    register_test_controller. Regular handler methods and
#    comply_test_controller both see the same context.
mcp = create_mcp_server(MySeller(), name="my-agent", context_factory=build_context)
register_test_controller(mcp, MyStore(), context_factory=build_context)

app = mcp.streamable_http_app()
app.add_middleware(TestHeaderMiddleware)
```

**Backward compatibility**: stores whose methods don't declare
`context` keep working. The dispatcher inspects the signature and
only passes `context` to methods that opt in. `serve(..., test_controller=...)`
automatically threads `context_factory` through, so no extra wiring is
needed if you use the `serve()` helper.

**When to pick which**: the storyboard skill is for spec-level
compliance tests (scenarios named by the AdCP test suite). Headers are
for your own mock-ad-server behaviors that sit outside the spec.
Sellers typically need both.

## What not to build

- Don't write per-tool `@mcp.tool()` wrappers. `create_mcp_server()`
  registers all ADCP tools from a handler automatically.
- Don't hand-maintain an agent card. A2A auto-derives it from the
  handler methods you override.
- Don't reinvent `IdempotencyStore`, response builders, or error
  classification. Use the shipped helpers.
- Reach for `adcp.types` or `adcp` first; `adcp.types.domains.*` is
  public but is the address for a name the flat surface cannot bind.
  Never import a numbered class name — those renumber between releases
  (see `MIGRATION_v3_to_v4.md`).

## Troubleshooting

**Idempotency dedup isn't firing — repeated creates still execute.**

Check that `context.caller_identity` is non-`None` when the handler
runs. The idempotency middleware silently falls through (with a
`UserWarning` in server logs) when it can't scope the cache namespace.
On MCP servers, this means `context_factory` is absent or returns a
`ToolContext` without `caller_identity`. On A2A servers, it means the
request arrived without a `ServerCallContext.user`. Fix: wire
`context_factory=auth_context_factory` on `create_mcp_server`, and
ensure your `validate_token` returns a `Principal` with
`caller_identity` set.

**`context_factory` returned a plain `dict` and now the handler explodes
with `AttributeError: 'dict' object has no attribute 'caller_identity'`.**

`context_factory` must return a `ToolContext` instance (or a subclass),
not a dict. The SDK's dispatcher reads `context.caller_identity`,
`context.tenant_id`, and any subclass fields as attributes. Returning a
dict is a type error at dispatch time. Fix: return
`ToolContext(caller_identity=..., tenant_id=...)` or your own subclass.

**`tools/list` returns an empty tool list (or just `get_adcp_capabilities`).**

By default the SDK only advertises tools whose handler methods your
subclass actually overrides. A handler that overrides only
`get_adcp_capabilities` + `get_products` surfaces exactly those two.
If you expect all 57 spec tools to appear for a storyboard client,
pass `advertise_all=True` to `serve()` / `create_mcp_server()`.

**`validate_discovery_set` raises `ValueError` listing a tool I know is valid.**

The function checks that every name in the extended set is either in
`DISCOVERY_TOOLS` or an AdCP-defined pre-auth name it recognises. If
you added a vendor-specific handshake tool, the function can't
auto-classify it. Pass the validated set directly to your middleware's
discovery bypass and skip `validate_discovery_set` for your extension
names, or file an issue to add the name to the shipped default.

**Handler raises `AuthenticationRequired` but the client sees `500 Internal Server Error`.**

`AuthenticationRequired` (or any exception that isn't an `ADCPError`
subclass) is translated to an opaque 500 by the executor — intentional,
to avoid leaking server internals. Return `adcp_error("AUTH_REQUIRED")`
instead; the SDK maps it to an authenticated-but-rejected error shape the
client can handle programmatically.

## Where to look next

- `examples/minimal_sales_agent.py` — handler-only starting point.
- `examples/mcp_with_auth_middleware.py` — full auth + typed context
  via `BearerTokenAuthMiddleware`. Foundation for Pattern 2b; bring
  your own subdomain-routing middleware on top.
- `src/adcp/server/responses.py` — response builder reference.
- `src/adcp/server/helpers.py` — error codes, state machine, account
  resolution.
- `tests/test_mcp_middleware_composition.py` — the integration test
  that protects this contract.

### Select served protocol versions

Pass `supported_versions=["3.2"]` to `serve`, `ServeConfig`, the MCP/A2A factories,
or the Decisioning server factory to serve only that installed wire contract.
The testing helpers accept the same option. The selection is frozen per server,
validated before allocation, and reflected in `get_adcp_capabilities`.

Explicit version claims, pre-validation hook results, legacy shape probes and
unversioned defaults must all fit the selection. Excluded versions return
`VERSION_UNSUPPORTED` before handler dispatch, even with schema validation off.
Compatibility aliases must be listed explicitly to accept their wire claim;
`["3.2"]` does not implicitly accept `"3.2-rc.7"`.

This option preserves each handler's existing default pin. Decisioning handlers
use their resolved pin, and trusted alias/patch pins resolve to the corresponding
wire contract. A bare MCP handler still defaults omitted requests to 3.0, which
is rejected if excluded; send an explicit envelope or use a pinned handler.
Independent servers can select different subsets without mutating their shared
handler. A custom external A2A `request_handler` owns dispatch, so its factory
rejects an explicit SDK selection rather than advertising unenforced versions.

### Serve extra wire versions

`version_aliases` serves another wire version as one of the server's releases,
for buyers built against a prerelease whose contract the release still
accepts:

```python
serve(MySeller(), version_aliases={"3.3-rc.2": "3.3"})
```

`serve`, `ServeConfig`, `create_mcp_server`, `create_a2a_server`,
`adcp.decisioning.serve`, `MCPToolSet`, `create_tool_caller` and the testing
helpers accept it. A request claiming an alias is accepted on every tool and
transport, task polling (`get_task_status`, `list_tasks`) and
`comply_test_controller` included. It is validated, converted and handled as
its target: `ToolContext.resolved_adcp_version` is the target, never the alias.
`get_adcp_capabilities` advertises each alias in `adcp.supported_versions`
while it advertises the target (after the `response_enhancer` runs, so an
enhancer cannot drop it), `VERSION_UNSUPPORTED` lists it in
`details.supported_versions`, and responses echo it where the target's response
schema admits `adcp_version` (see "Response `adcp_version`" in
`docs/validation-contract.md`).

Each key must be a release-precision prerelease of its target's own release
line that the SDK does not serve natively: `3.3-rc.2` for `3.3` is accepted,
while a stable key (`3.4` for `3.3`) or another line's prerelease
(`3.3-beta.1` for `3.2`) is refused, since it would advertise a release the
server does not serve and break the spec's downshift rule. Targets must be
native releases the server serves (in `supported_versions`, when given). Configuration errors raise
`ConfigurationError` at construction. With `supported_versions`, the aliases
follow the selection: `supported_versions=["3.3"], version_aliases={"3.3-rc.2":
"3.3"}` serves `["3.3", "3.3-rc.2"]`.

The built-in aliases need no entry: `3.2-rc.7` (served as `3.2`) and
`3.3-rc.3` (served as `3.3`; the rc.3 to 3.3.0 schema delta only adds
`maxItems`/`maxLength` bounds, adcontextprotocol/adcp#9223). The `3.3-rc.3`
alias is deprecated and is removed in SDK 11.0; a seller that still needs it
then passes `version_aliases={"3.3-rc.3": "3.3"}`. An explicit
`supported_versions` list must name a built-in alias (or restate it in
`version_aliases`) to serve it.

### Pre-validation hooks and middleware

`pre_validation_hooks` maps a tool name to a hook or an ordered list of hooks.
The `"*"` key (`adcp.server.GLOBAL_PRE_VALIDATION_HOOK_KEY`) runs for every
tool, before that tool's own hooks, so a cross-cutting hook covers tools added
later. `"*"` hooks never apply to `comply_test_controller`, and the SDK's
managed controller (`test_controller=`) runs no pre-validation hooks at all.

`SkillMiddleware` runs before hooks: the middleware chain wraps the tool
caller, so each middleware receives the caller's raw request. Each hook
receives a shallow copy of the args, so a hook that sets top-level keys or
returns a new dict never changes what middleware holds, before or after
`call_next()`. Middleware can therefore pair the original request with the
response. Nested values are shared; a hook must copy one before mutating it in
place.

### HTTP Host and Origin policy

`serve`, `ServeConfig`, `create_mcp_server`, `create_a2a_server` and
`build_asgi_app` accept `allowed_hosts`, `allowed_origins`,
`enable_dns_rebinding_protection` and `host_validator`. The policy covers MCP,
A2A, AgentCard and ADCP discovery, and operational paths. All HTTP transports
use the SDK's loopback allowlist by default; configure public hosts when
deploying. Configured entries extend the loopback defaults.

```python
serve(
    handler,
    transport="both",
    allowed_hosts=["seller.example"],
    allowed_origins=["https://buyer.example"],
)
```

Host matching is case-insensitive, and one trailing dot (`example.com.`) is
removed from entries and request Hosts alike. A bare Host entry accepts that
host with or without a port. An explicit port accepts only that value; `:*` accepts any
port suffix. Disallowed Hosts return 421 on every path, including discovery.

#### Proxied and multi-tenant hostnames

Sellers behind a reverse proxy or serving one hostname per tenant can use a
leftmost-label wildcard instead of listing every Host:

```python
serve(
    handler,
    transport="both",
    allowed_hosts=["*.agents.example.com", "agents.example.com"],
)
```

- `*.agents.example.com` matches exactly one extra label
  (`acme.agents.example.com`), the same rule as a TLS wildcard certificate.
- `**.agents.example.com` matches one or more labels
  (`eu.acme.agents.example.com`).
- Neither matches the apex `agents.example.com`; list it separately.
- Wildcard entries follow the same port rules as other entries.
- Requests whose Host has userinfo (`@`), a path, whitespace, an empty label,
  a non-numeric port or raw non-ASCII are rejected before matching. Internationalized names arrive as punycode, so list the A-label
  form (`*.xn--bcher-kva.example`); a non-ASCII entry raises `ValueError`.
- Only a whole leftmost label may be a wildcard. `tenant-*.example.com`,
  `a.*.example.com` and a bare `*` raise `ValueError` when the server is built.
- A wildcard must sit under a domain someone can register, checked against
  the SDK's bundled Public Suffix List (both sections). `*.com`, `*.co.uk` and
  `*.github.io` raise `ValueError`; `*.acme.github.io` is accepted. Dev names
  (`*.localhost`, `*.test`, `*.example`, `*.invalid`) are always accepted.

When tenancy lives in a database, pass a callable:

```python
def host_validator(hostname: str) -> bool:
    return tenant_cache.contains(hostname)

serve(handler, transport="both", host_validator=host_validator)
```

The callable runs only when no `allowed_hosts` entry (including the loopback
defaults) matches. It receives the lowercased hostname without the port, after
malformed values have been rejected. It runs synchronously on the event loop
for each such request, so keep it fast and non-blocking: answer from an
in-memory cache you refresh elsewhere. An `async def` validator raises
`TypeError` when the server is built. Only a return value of `True` admits the
Host; any other value, or an exception, rejects it.
`host_validator` has no effect when `enable_dns_rebinding_protection=False`.

The SDK logs a WARNING, once per policy per process, when protection is on,
no `host_validator` is set, every `allowed_hosts` entry is a loopback or dev
host (`localhost`, `*.localhost`, loopback or unspecified IPs, `.test`,
`.example`, `.invalid`), and the listener may be public. That configuration
answers 421 to any request addressed to a public hostname. `serve` judges it
against the address it binds and stays quiet on a loopback IP or for stdio.
`create_mcp_server` uses its `host`; `create_a2a_server` and `build_asgi_app`
do not know where you will serve the app, so they warn whenever the policy is
loopback-only. A bind address given as a hostname is taken as deliberate and
never warned about.

#### Origin

Origins use exact matching or an explicit `:*` port suffix; wildcards are not
expanded for Origins. Missing Origin is valid for native clients. The Origin
check applies to protocol requests (MCP and A2A POSTs) and operational
endpoints. It does not apply to public discovery: GET/HEAD reads of
`/.well-known/agent-card.json`, `/.well-known/agent.json` and
`/.well-known/adcp-agents.json` accept any Origin, so a directory crawler or
browser can fetch the AgentCard from anywhere. A disallowed Origin on a
protocol request returns 403.

Origin policy does not install CORS response headers. If browser clients need
to read public discovery, configure `CORSMiddleware` separately, for example
`asgi_middleware=[(CORSMiddleware, {"allow_origins": ["*"]})]`. Choose your
protocol CORS policy independently; public discovery does not grant permission
to send protocol requests from an unlisted Origin.

When `SubdomainTenantMiddleware` owns Host validation, set
`enable_dns_rebinding_protection=False` and configure `allowed_origins`.
Explicit Origin enforcement stays active independently of the Host flag.
Without explicit Origins, disabling protection retains the historical opt-out.
Tracing and other `asgi_middleware` entries remain outside this policy.

### Repeated MCP application lifespans

Applications from `create_mcp_server(...).streamable_http_app()` and
`build_asgi_app` can enter and exit their lifespan repeatedly, including the
combined MCP+A2A app. Each entry creates a new MCP session manager and binds the
request endpoint to it. Shutdown releases the endpoint and clears ADCP session
bookkeeping. Previous session IDs are invalid after a restart. Stateless and
stateful configurations both support repeated lifespans without an opt-in flag.

Run lifespan on the same event loop that handles requests, using `TestClient`
as a context manager or `LifespanManager` with `httpx.ASGITransport`. Requests
outside lifespan receive HTTP 503. Combined-app startup hooks run after both
transport lifespans enter; shutdown hooks run before transport teardown.
`get_mcp_session_stats(server)` reports configured, inactive defaults outside
lifespan and the live manager's statistics during lifespan. `_session_manager`
is private and is `None` while stopped.

### Operational HTTP routes

Use `unauthenticated_routes` for liveness, readiness, metrics or management
surfaces. It accepts Starlette `Route` and `Mount` objects on `serve`,
`ServeConfig`, both direct server builders and `build_asgi_app` /
`build_test_client`. The operational router is built once, ahead of MCP/A2A
routing and the SDK's bearer/signature checks. Apply authentication in a mounted
application when an operational endpoint needs its own credentials.

```python
from starlette.responses import JSONResponse
from starlette.routing import Route
from adcp.server import ServeConfig, serve

async def alive(request):
    return JSONResponse({"status": "alive"})

serve(handler, config=ServeConfig(
    transport="both",
    unauthenticated_routes=[Route("/healthz", alive, methods=["GET"])],
))
```

The configured Host/Origin transport policy still applies. Operator
`asgi_middleware`, including tracing and metrics, wraps these routes.
On `serve`, `build_asgi_app` and `build_test_client`, `max_request_size`
also caps operational request bodies before their handlers run; `0` disables
that common cap. Host/Origin rejection happens before the SDK reads the body.
Direct MCP Streamable HTTP builders apply their existing `max_request_body_size`
cap to operational routes. Direct SSE builders do the same when the installed
MCP SDK exposes that setting. Direct A2A and MCP 2.0 SSE builders have no SDK
body-cap setting: operators must bound their routes' bodies in their embedding
app, handlers or reverse proxy, and configure request read timeouts.
`SubdomainTenantMiddleware` automatically excludes matching operational Routes
and Mount subtrees, including bare-prefix redirects and method mismatches.
Exclusions use Starlette's matcher; `/manage` does not exclude `/management`.
Other operator-supplied auth/tenant middleware remains responsible for its own
policy. It can inspect the SDK's `scope["adcp.operational_route"]` marker.

Route methods, HEAD behavior and slash redirects follow Starlette; a known path
with an unsupported method returns 405 before protocol auth. Routes at the same
path may declare different methods; the first full match in the supplied order
wins. Root catch-alls, dynamic first path segments and collisions with `/mcp`,
`/sse`, `/messages` or `/.well-known` are rejected at construction. Operational
routes also cannot collide with custom MCP/SSE paths passed to public app builders.
Operational routes are HTTP-only; `stdio` rejects them. Mounted application lifespans are
not automatically entered (standard Starlette behavior); manage their resources
with the combined server's startup/shutdown hooks or the embedding app.

A `/healthz` route reports process liveness. Define `/readyz` separately from
actual dependency, capacity and initialization checks; return 503 when those
checks fail. A successful liveness response alone does not prove readiness.

### MCP success text summaries

`mcp_result_text` is an opt-in MCP-only formatter on `serve`, `ServeConfig`,
`create_mcp_server` and the public testing helpers. A callback receives the tool
name, JSON-ready result dictionary and `ToolContext | None`. Sync and async
callbacks are supported. The exported `MCPResultText` type describes both forms.

```python
from typing import Any
from adcp.server import ToolContext, create_mcp_server

async def summarize(name: str, result: dict[str, Any], context: ToolContext | None) -> str | None:
    if name == "get_products":
        return f"Found {len(result.get('products', []))} products."
    return None

mcp = create_mcp_server(handler, mcp_result_text=summarize)
```

The callback runs after context echo, response enhancement and response
validation. It gets a detached copy so editing a nested value while formatting
cannot change `structuredContent`. A string, including an empty string, replaces
the text block. `None` keeps the serialized JSON fallback. A field-name shorthand
such as `mcp_result_text="message"` uses a string-valued response field and falls
back to JSON when the field is absent or not a string. A2A payloads and default
MCP output stay unchanged.

Error results retain their existing structured error/text conversion. Successful
or error `CallToolResult` values supplied by middleware retain their content and
structured data, including empty content, without wrapping them again or calling
the formatter. Callback failures follow MCP's ordinary tool-error behavior; an
invalid return type raises `TypeError` internally. Formatting happens after
handler execution and does not roll back its effects, so keep callbacks simple.
