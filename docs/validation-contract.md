# Validation contract

The bundled canonical JSON Schemas define AdCP wire validity. Generated
Pydantic models are structural application types: they provide typed fields,
common constraints, and wire-shaped serialization, but they do not promise to
implement every JSON Schema conditional or protocol-specific
`x-adcp-validation` rule.

This distinction matters for cross-field rules. A generated model may accept
an object that has the right individual field types while the canonical schema
rejects the combination through `if` / `then` / `else`, `dependencies`, or
another composition keyword. `x-adcp-validation` carries behavioral rules that
neither Pydantic nor a standard JSON Schema validator interprets generically;
the SDK implements security- and commitment-critical instances explicitly.

Absence and `null` are two different things, and the models keep them apart
the way the schemas do. A property outside `required` may be omitted, and
reads back as `None`; an explicit JSON `null` is a value, valid only where the
schema's type admits it. The generator marks every optional property whose
schema refuses `null` with `adcp.types.base.NoExplicitNull`: a JSON document
carrying `null` there is refused (`model_validate_json`, with the type's own
error, e.g. `list_type`) and `model_json_schema()` publishes no null arm, while
the annotation stays `T | None = None`. A property whose schema lists `null`
(`"type": ["string", "null"]`, an `anyOf` with a null arm) keeps accepting it.

On the Python side `None` remains the spelling of "not supplied":
`Model(field=None)` and `model_validate` on a dict accept it, it reads back as
`None`, and `model_dump()` (which defaults to `exclude_none=True`) leaves it
off the wire — the same document an omitted property produces. Set
`ADCP_STRICT_VALIDATION=1` (the switch that also forbids unknown fields) to
refuse a Python `None` as well, for suites that want to catch it.

The omission is the field's own, not the dump call's. A marked field carries
`exclude_if` (pydantic-core level), so a `None` there is left off whoever
drives the serialization: an AdCP model nested in an ordinary Pydantic
parent — a direct field, a list, a dict, a `RootModel` over an AdCP union —
dumps exactly as it does on its own, and `model_validate_json(model_dump_json())`
round-trips from any parent (#1587). That holds under an explicit
`exclude_none=False` too: `null` is never a valid value for a marked property,
so there is nothing to keep. A property whose schema admits `null` is not
marked and still emits `null` under `exclude_none=False`, from a parent or
directly. One consequence for subclasses: a `field_serializer` that substitutes
a default for `None` no longer runs for a `None` value on a marked field,
because `exclude_if` drops the field before the serializer is reached.

## Wire round trip

AdCP binds bytes to several objects. `core/audience-evidence.json` defines
`content_digest` as SHA-256 over the RFC 8785 (JCS) form of the entry *as
declared*; `core/canonical-proposal.json` binds `terms_digest` to
`commercial_terms` the same way; `core/rights-constraint.json`,
`core/creative-representation-set.json`, `media-buy/acceptance-policy-profile.json`,
the attestation schemas and the governance check carry their own; a `context`
is "echoed unchanged". A model that changes a value between parse and dump
breaks every one of those contracts without failing anything, and until 9.1
the SDK had no invariant saying it must not.

### Root cause

The generator maps each JSON Schema `format` to the pydantic type that
*parses* it best — `AnyUrl`, `AwareDatetime`, `UUID`, `EmailStr` — and those
types re-serialize the value they parsed rather than the text they were given:
a bare origin gains a trailing slash, `+00:00` becomes `Z`, `.000` is dropped,
a UUID is lower-cased, an email's domain is lower-cased. The runtime then adds
rewrites of its own: `model_dump` emits every field, so a schema `default` the
generator wrote into the field appears in the output though the document
omitted it; `exclude_none` (the default) drops an explicit `null` the schema
admits; `by_alias` is off, so `$schema` dumps as `field_schema`; and
`extra='ignore'` drops a property the pinned model does not declare. Each of
these is reasonable for an application type and wrong for a document whose
bytes are an identity.

Four earlier fixes were point patches of this one gap: #1384 typed one field
(`agent_url`) as a wire string because an option ID hashed it; #1449 reported
that dumping a validated `ProductFormatDeclaration` "adds every branch default
to the published format"; #1587 made nested models leave unset fields off from
any parent; #1575 kept a `ContextObject`'s null keys. #1610 found the next
instance in `AudienceEvidence`.

### The invariant

**A value the model did not change is dumped as it was received.** Two
mechanisms carry it, and a conformance suite measures it:

- **Wire-preserving scalar types.** `scripts/post_generate_fixes.py`
  (`preserve_wire_text_on_normalizing_fields`) points every generated
  `format: date-time`, `uri`, `uuid` and `email` field at
  `adcp.types._wire` — `WireDatetime`, `WireAnyUrl`, `WireUuid`, `WireEmail`.
  Each validates exactly as the pydantic type did, keeps the attribute API
  (`.year`, `.tzinfo`, `.host`, `.hex`), compares and hashes as the same
  value, advertises the same JSON Schema, and in JSON mode serializes the text
  it was parsed from — when that text passes the strict wire check the bundled
  validator applies (`adcp._formats`: RFC 3339 for a date-time, RFC 3986
  syntax with an agreeing host for a URI, the hyphenated 8-4-4-4-12 form for a
  UUID, a trimmed address for an email). A string pydantic's lenient parser
  accepts but the schema rejects (`"2026-10-01 00:00:00+00:00"`,
  `"https:x.example"`, `"{...}"`) is normalized, as it always was. A
  `datetime`, `AnyUrl` or `UUID` *object* passed to a constructor has no wire
  text and serializes as before: RFC 3339 with `Z` for UTC and `±HH:MM`
  otherwise, fractional seconds only when non-zero; pydantic's normalized URL
  string; a lower-case hyphenated UUID. Every such field is covered, not only the
  digest-covered ones: a shared class (`AttestationReference`, `Provenance`,
  `Targeting`) sits inside digested and undigested objects alike, so a
  per-subtree rule would have to split classes. The rule covers the generated
  AdCP schema types (`adcp.types.domains`); `adcp.types.registry`, the
  OpenAPI-generated registry client, keeps pydantic's `AnyUrl` and
  `AwareDatetime` — no registry object is digest-covered.
- **The default dump is the document.** `model_dump(mode="json")` leaves off
  a schema-optional default the document did not carry (`OmitUnsetDefault`,
  #1613), writes wire names (`$schema`, `pass`, `from`; #1615), and keeps an
  unknown property where the schema object is open (#1614). For a model built
  in Python it emits the fields the caller set plus the ones the schema
  requires. `model_dump(exclude_unset=False)` gives the SDK 9 output with
  every default materialized.
- **An explicit `null` is kept by `model_dump_as_received()`, and only by it.**
  The default dump omits an optional property's `None` **whatever its type
  admits** — [the decision index][index] states that, and the omission is keyed
  on `required` once per model (`adcp.types.base._the_absence_rule`) rather than
  on null-admission. So recompute a digest over `model_dump_as_received()`,
  which restores a `null` the document carried on a property whose schema admits
  one, and which is what `adcp.decisioning.handler` uses for exactly that reason.

  **This diverges from upstream deliberately and the method is NOT deprecated
  here.** Upstream's #1615 puts the received `null` on the default dump, which
  makes the two dumps the same bytes for a parsed model and leaves
  `model_dump_as_received()` an alias removed in SDK 11. In this tree they
  differ, so the method is the only faithful round-trip and has no replacement
  to be deprecated in favour of; `tests/test_targeting_overlay_compat.py`
  measures the difference and names it, and the client path's
  `preserve_explicit_nulls` is what puts a supplied `null` back on a request.

[index]: plan/rebuild-plan.md

`tests/conformance/test_wire_round_trip.py` runs every bundle schema that has
a model — the bundle's `examples`, a synthesized document, the differential
fixtures, a checked-in corpus for the digest-covered schemas, and variants of
each exercising every form a normalizing parser rewrites — through
`model_validate_json(doc).model_dump(mode="json")` and compares the result to
the input under JCS. A rewritten URL, datetime, UUID, email, value or shape,
an emitted default, a dropped null or a Python-named key fails anywhere. The
digest- and echo-covered schemas must round-trip with no difference of any
class. Under the default dump the suite names the classes that remain, each
with the issue that tracks it, and the list only shrinks:

| class | what happens | where it stands |
| --- | --- | --- |
| `discriminator_emitted` | a document valid under one arm is routed to a sibling arm, whose required single-value `Literal` it does not carry, and the arm's injected default appears | #1414; closed by #1522's construction dispatch. |

## Wire-boundary behavior

- SDK clients validate requests before sending and responses after receiving,
  according to `ValidationHookConfig`.
- `serve()`, `create_mcp_server()`, and `create_a2a_server()` default to strict
  canonical validation for both requests and responses.
- Server adopters can use `ValidationHookConfig` to select `strict`, `warn`, or
  `off` per side. Passing `validation=None` disables boundary validation and is
  the explicit compatibility escape hatch.
- Validation selects the schema bundle matching the negotiated wire version,
  so strict current-version behavior does not tighten legacy 2.5, 3.0, or 3.1
  traffic against the 3.2 schema.
- `"3.2-rc.7"` and `"3.3-rc.3"` are explicit wire compatibility aliases for
  `"3.2"` and `"3.3"`, validated against the stable bundle (`"3.3-rc.3"` is
  deprecated and removed in SDK 11.0). Both are on by default: a server
  without `supported_versions` accepts and advertises `3.3-rc.3`; pass an
  explicit `supported_versions` (for example `["3.0", "3.1", "3.2", "3.3"]`)
  to refuse it. A client that negotiates with a seller advertising
  `3.3-rc.3` speaks 3.3 to it under that alias and validates its responses
  against the 3.3.0 schemas, including bounds rc.3 lacked (strict by default,
  warn under `ADCP_ENV=production`). A server adds its own aliases with
  `serve(version_aliases=...)`; see "Serve extra wire versions" in
  `docs/handler-authoring.md`. Direct schema-loader calls using full historical
  identifiers such as `"3.2.0-rc.7"` retain exact bundle lookup.
- Missing validators for an explicit native-tool version produce
  `VERSION_UNSUPPORTED`, with `field="adcp_version"` and `supported_versions`
  in the wire error details. Ordinary payload violations remain
  `VALIDATION_ERROR`.
- Pre-validation hooks can raise `AdcpError` or `ADCPTaskError` to deliberately
  reject a request. The dispatcher preserves their structured fields; other
  hook exceptions produce `INVALID_REQUEST` with the failing hook's name.
- The dispatcher's own `VERSION_UNSUPPORTED` lists the server's effective served
  versions in `details.supported_versions`: its `supported_versions` selection
  (or every version the SDK serves), followed by its `version_aliases`.

### Response `adcp_version`

The server adds `adcp_version` to a response in two cases, and only where the
schema of the release it served admits a top-level `adcp_version` for that
response variant:

1. **Version conversion.** When the caller's release differs from the release
   the handler runs on, the converted response carries the served release.
2. **Alias echo.** When the caller claimed an alias (built-in, or from
   `version_aliases`), the response carries the caller's alias, so clients
   built against that prerelease can select their response validator. The
   claim is read from the caller's raw request, before pre-validation hooks;
   when the caller sent none, a version a hook supplied counts as the claim.

Otherwise the SDK adds nothing (a handler or `response_enhancer` may set the
field itself). A schema that is closed (`additionalProperties: false`) without
declaring `adcp_version` never gets it: the compact AdCP 3.2 roots of
`list_products`, `buy_products`, `control_media_buy`, `accept_proposal` and
`decline_proposals` are answered without it, even to a `3.2-rc.7` caller. The
check is conservative: any composed object schema that forbids the field
suppresses the echo. Whether every response should carry the served version is
an open spec question (adcontextprotocol/adcp#9370).

### Payload size

Schema validation cost grows with payload size (about 15 µs per JSON node), so
the validator bounds what it will walk. The bound depends on whose payload it
is.

- **Input from a peer** — every request a server receives, and every response
  a client parses — is refused at `DEFAULT_MAX_PAYLOAD_NODES` (10,000) JSON
  nodes with a `payload_size` issue, before any schema work. This guards
  against a hostile peer spending the receiver's CPU and is not configurable.
- **A server's own responses** are validated in full up to
  `ValidationHookConfig.server_response_max_nodes` (default 100,000), so strict
  mode still refuses any schema violation in a large response. A response at
  or over that budget is sent without schema validation and logged at ERROR
  with `extra={"adcp_validation": "response_over_budget"}`; it is never refused
  for size alone. `server_response_max_nodes=None` validates every response in
  full.

Because a buyer's SDK applies the 10,000-node cap to what it receives, a
seller should still page large lists below it. `count_payload_nodes(payload)`
counts nodes the way the validator does:

```python
from adcp.validation import DEFAULT_MAX_PAYLOAD_NODES, count_payload_nodes

assert count_payload_nodes(page) < DEFAULT_MAX_PAYLOAD_NODES
```

Directly constructed models can be checked ergonomically without converting
them to dictionaries first:

```python
from adcp import GetSignalsRequest
from adcp.validation import validate_request

request = GetSignalsRequest(signal_spec="sports fans")
outcome = validate_request("get_signals", request)
if not outcome.valid:
    for issue in outcome.issues:
        print(issue.pointer, issue.keyword, issue.message)
```

Model inputs are serialized with the same JSON mode, aliases, and `None`
exclusion used by SDK calls before canonical validation.

## Maintaining the boundary

Differential fixtures exercise the same payload through Pydantic and the
canonical validator. Any payload accepted by Pydantic but rejected by the
canonical schema must be listed in the narrow checked-in divergence allowlist
with its lost JSON Schema keyword. Removing a generator limitation must also
remove the corresponding allowlist entry.

For irreversible commitments, authorization, signing, and billing semantics,
prefer an additional targeted runtime validator so invalid state fails during
ordinary model construction as well as at the wire boundary. These targeted
checks supplement canonical validation; they do not change which artifact is
the protocol source of truth.

## Seller request subclasses behind routers

A platform method can annotate a stricter subclass of an SDK request to reject
extras or run seller-specific validators. `PlatformRouter`, `LazyPlatformRouter`,
and `TenantRegistry.as_platform()` resolve the tenant and revalidate through the
actual child method's annotation before invoking it. Validation failures return
`INVALID_REQUEST` with correctable recovery and the failing field path.

```python
from pydantic import ConfigDict
from adcp.decisioning import RequestContext
from adcp.types import GetMediaBuysRequest

class StrictMediaBuysRequest(GetMediaBuysRequest):
    model_config = ConfigDict(extra="forbid")

# On your DecisioningPlatform subclass:
def get_media_buys(self, req: StrictMediaBuysRequest, ctx: RequestContext):
    return {"media_buys": []}
```

The same boundary applies to keyword requests and projected model arguments,
such as `update_media_buy(media_buy_id, patch, ctx)`. Scalar IDs, projected
lists, context and additional arguments keep their original calling convention.
