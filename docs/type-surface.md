# The type surface: what is where

Every class in `adcp.types` is derived from one node of one pinned JSON Schema. This
document says where a class lives, which spelling to import it by, and what you can rely
on from a type before you know which tool produced it.

For how to *extend* a generated type — which base to subclass, `Field(exclude=True)`,
`@model_serializer` — see [extending-types.md](extending-types.md). This document covers
layout and guarantees; that one covers subclassing. For how the tree is produced, see
[design/type-generation.md](design/type-generation.md).

## Where to import from

Three import paths resolve, and each is served differently. The flat namespace and the
upstream module paths render from one committed table,
`survey/identifier-resolution.tsv` — one row per public identifier, naming the one class
it delivers. The domain path renders from nothing: it is the emitted tree itself, a
function of the pinned bundle alone.

### The flat namespace

```python
from adcp.types import CreateMediaBuyRequest, GetProductsResponse, Product
```

Every word `adcp.types` advertises has one row in the resolution table, and the row
names the defining module and the attribute the word delivers. The facade renders those
rows into the package's literals; the runtime lookup loads the literals and arbitrates
nothing. This is the path for everyday code: the shortest spelling, and a word it serves
means exactly one class.

A word several documents declare, where no claim settles which, is refused rather than
guessed, and the refusal's error names the domain paths that resolve. Reach for the
domain path when you hit one.

### The domain path, for names several schemas declare

AdCP names an inline object after the property that holds it, so several schemas
legitimately declare a class called `Creative` or `QuerySummary`. The domain path says
which one you mean, because the import spelling names the schema:

```python
from adcp.types.media_buy import GetProductsResponse                      # one domain
from adcp.types.domains.creative.list_creatives_response import Creative  # one document
from adcp.types.domains.core.product import Product
```

`adcp.types.<domain>` carries every class of one domain, and
`adcp.types.domains.<domain>.<document>` is the module one schema document emits. Both
are functions of the pinned bundle: they render from no table, they carry no claims, and
the resolution is forbidden from touching them. Two consequences for a consumer:

- the spelling names the schema, so it stays unambiguous however many documents declare
  the class name;
- a domain spelling cannot be repointed by a word becoming contested, because no
  precedence applies here.

Use the domain path when the flat word is refused as ambiguous, when the flat word
serves a different document's class than yours, or when you want an import that no
schema addition can move.

### The upstream module paths

```python
from adcp.types.aliases import CreateMediaBuySuccessResponse
from adcp.types.legacy import LegacyCreative
```

`adcp.types.aliases`, `adcp.types.legacy`, `adcp.types.legacy_names`, and
`adcp.types.experimental_identity` serve the spellings an upstream `adcp` release
publishes, at the module paths that release uses, so an application ported from
upstream keeps its imports unchanged. They render from the same resolution table as the
flat namespace: each module is a projection of the table's rows for its own namespace,
and a writer handed no row writes nothing.

These paths are load-bearing, not a courtesy: upstream's kept machinery imports them at
module scope from seven modules of this SDK. Even so, write new code against the flat
namespace or the domain path — the upstream paths exist for ported code.

### Every spelling is the same class

A public name is a re-export of the class its emitted module defines, never a second
class built from the first:

```python
from adcp.types import Product
from adcp.types.domains.core.product import Product as Defined

assert Product is Defined
assert Product.__module__ == "adcp.types._schemas.core.product"
```

`adcp.types.domains.<domain>.<document>` is bound in `sys.modules` as the same object as
the defining `adcp.types._schemas` module, so nothing is copied and nothing can drift.
Because every path delivers the one class, a value constructed through one spelling
passes an `isinstance` check written against another, and `match` statements behave the
same whichever import produced the value.

### Which path, when

| you are | import from |
|---|---|
| writing new application code | the flat namespace, `adcp.types` |
| naming a class several documents declare | the domain path |
| porting an application off an upstream release | its existing spellings, unchanged |
| writing code inside this SDK | the flat namespace or a domain path, never an upstream module path |

## What is deliberately not public

Modules whose names begin with an underscore are the machinery the public paths stand
on: `adcp.types._schemas` is the definition site the domain path mirrors,
`adcp.types._adapter` is a rendered layer the flat lookup loads, and
`adcp.types._generated` and `adcp.types._lookup` are internal plumbing. None of them is
a supported import. Everything they bind is reachable through the three public paths,
and what each public word means is decided in the resolution table — importing around
the public paths buys a spelling that can change without notice.

## `AdcpRequest` and `AdcpResponse`: what a message is, before you know the tool

```python
from adcp.types.base import AdcpRequest, AdcpResponse
```

Every request and response message of every task in the pinned bundle's task registry
descends from one of these two — 154 of 154 messages, over 77 tasks. They are the answer to
"is this an AdCP request?", which no other type in this SDK can give: the name that looks
like it should mean it, `adcp.types.Request`, resolves to a body fragment of one tool.

They are plain classes. They are not `BaseModel` subclasses, they declare no fields, and
that is deliberate: a field on the marker would put `adcp_version` on
`ValidateInputRequest`, whose schema declares no version fields, and inventing a spec field
to satisfy a type is worse than the gap it fills. So `AdcpRequest` cannot be instantiated or
validated against directly — it is an interface. Every class carrying it is a pydantic model
by construction of the pass that inserts it.

### What you can do with one

| Method | On | Returns |
|---|---|---|
| `get_account()` | `AdcpRequest` | the account reference this request names, or `None` |
| `get_idempotency_key()` | `AdcpRequest` | the at-most-once key, or `None` |
| `get_context()` | both | the buyer's context object, or `None` |
| `get_push_notification_config()` | `AdcpRequest` | the webhook config, or `None` |
| `get_adcp_version()` / `get_adcp_major_version()` | `AdcpRequest` | the version pins, or `None` |
| `get_status()` | `AdcpResponse` | the task status |
| `get_task_id()` | `AdcpResponse` | the async task id, or `None` |
| `get_adcp_error()` | `AdcpResponse` | a typed `Error`, or `None` |
| `get_message()` / `get_replayed()` | `AdcpResponse` | the envelope's message and replay marker |

`None` means *this tool's schema declares no such field*, not *the field is empty*. Of the
87 request schemas, 80 declare `context`, 49 declare `account`, 43 declare
`idempotency_key` and 19 declare `push_notification_config` — the axes are genuinely
ragged, so an accessor that answers `None` is answering correctly.

That is enough to write a transport boundary once, for all 77 tools: validate, resolve the
account, decide at-most-once, negotiate the version, echo the context.

### Using descent as a refusal

If you maintain a tool registry and want to refuse a hand-written model that merely looks
like a spec type, use **both** predicates:

```python
from adcp.types import AdcpVersionEnvelope
from adcp.types.base import AdcpRequest

if not (issubclass(model, AdcpRequest) and issubclass(model, AdcpVersionEnvelope)):
    raise TypeError("a tool request model must be an SDK task-request type")
```

Neither alone is sufficient. `AdcpRequest` is field-less, so inheriting it grants nothing — a class
can declare it as a base and invent whatever fields it likes. `AdcpVersionEnvelope` refuses
that, because inheriting it is what supplies the two spec fields; but it accepts a model
that composes the envelope without being any task's message. The conjunction refuses all
three forgeries; either one alone refuses two.

One limit worth knowing: descent from `AdcpRequest` means the generation pass put the class
in a task's request position. It does that for all 77, and a forger can also do it for one.
The conjunction narrows that; it does not close it.

## Envelope fields and payload fields

The spec settles that these are not containers. `core/version-envelope.json` says the
envelope "is part of the payload itself", and `core/protocol-envelope.json` says `payload`
is "a documentary construct — NOT a required wire field": on MCP and REST, envelope fields
and body fields are siblings at the root. So fields stay flat, exactly as on the wire, and
which stratum a field belongs to is answered by **which ancestor declared it**:

```python
wire = response.model_dump()
envelope = {k: wire[k] for k in response.protocol_fields() if k in wire}
body     = {k: wire[k] for k in response.payload_fields() if k in wire}
```

Three classifiers, derived once from the MRO — there is no per-class table to drift:

- `version_fields()` — the intersection with `AdcpVersionEnvelope.model_fields`, empty when
  the class has no envelope ancestry.
- `protocol_fields()` — the intersection with `ProtocolEnvelope.model_fields`.
- `payload_fields()` — `model_fields` minus the other two.

They partition `model_fields`, which is pinned by a test. The tie-breaks follow the
envelopes' own text: `context` is protocol, because the spec says the envelope declaration
is authoritative where a body-level mirror also exists; a `status` narrowed to a `Literal`
on a payload branch is still protocol; `errors` is payload and `adcp_error` protocol, because
the spec says the two must be treated as distinct fields by name. `adcp_version` reports as
version rather than payload even though the wire calls it payload, so that a transport
composing a `DataPart` or an audit record gets tool arguments only — union the two sets if
you want payload-including-version.

### Where the ancestry is incomplete

| | coverage over 77 tasks |
|---|---|
| requests typed `AdcpRequest` | 77 / 77 |
| responses typed `AdcpResponse` | 77 / 77 |
| requests with `AdcpVersionEnvelope` | 76 / 77 |
| responses with `AdcpVersionEnvelope` | 70 / 77 |
| responses with `ProtocolEnvelope` | 67 / 77 |

Counted per branch: a union-rooted message counts only when *every* class it can validate into
has the ancestry, because a branch is what a buyer actually receives.

The residues are the spec's, not the SDK's, and they are visible rather than papered over.
`creative/validate-input-request.json` declares no version fields at all, so the SDK does
not invent them; its `version_fields()` is empty while `get_adcp_version()` still answers,
because the accessor reads the instance, not the MRO. The five compact media-buy responses
compose an envelope-free shared response, and the two proposals responses carry a submitted
branch that declares no version fields. Ten task responses do not compose the protocol
envelope despite its own "REQUIRED on every task response envelope" claim.

Each residue is pinned by equality in the SDK's guard, so a schema that gains the ancestry
upstream fails the guard until its pin is removed — the state cannot silently go stale in
either direction. `scripts/task_message_lattice.py` prints the whole table and names every
residue schema; run it against a checkout or an installed wheel.

## Response variations

A task response whose schema root is a union generates one class per branch and a plain
`TypeAlias` over them. There is no `RootModel` and no `.root`:

```python
CreateMediaBuyResponse: TypeAlias = (
    CreateMediaBuyResponse1 | CreateMediaBuyResponse2 | CreateMediaBuyResponse3
)
```

Dispatch by `isinstance` or structural pattern matching. mypy narrows a closed `TypeAlias`
union through `match`, so the handling is exhaustive:

```python
match response:
    case CreateMediaBuyResponse1() as ok:
        persist(ok.media_buy_id, ok.packages)
    case CreateMediaBuyResponse3() as submitted:
        schedule_poll(submitted.task_id)
    case CreateMediaBuyResponse2() as err:
        raise BuyRejected(err.errors)
```

To validate a union root from raw bytes, use `TypeAdapter` on the alias — the alias is not
a class, so it has no `model_validate`:

```python
from pydantic import TypeAdapter
response = TypeAdapter(CreateMediaBuyResponse).validate_python(raw)
```

Validation resolves branches left to right. Where the schema gives a branch a discriminating
`const`, that becomes a defaulted `Literal` field and pydantic takes it as a fast path. But
most branches have no such tag: of the 58 numbered branch classes across the 22 union-rooted
response modules, 47 declare no `status` field of their own and are distinguished by their
required sets instead — `create-media-buy-response.json`'s error branch is identified by
requiring `errors` and nothing else. A synthetic discriminator field would make every union
pydantic-discriminated, and is refused: it would be either a non-spec field on the wire or a
serialization-excluded phantom that still shows up in `model_fields`, the extra policy and
the idempotency hash.

### The numbered names, and the semantic aliases

`CreateMediaBuyResponse1` is a positional name, and a positional name's meaning can change
without the thing it names changing: insert a branch into a `oneOf` upstream and
`CreateMediaBuyResponse2` becomes a different branch.

The schema carries better names — `create-media-buy-response.json` titles its branches
`CreateMediaBuySuccess`, `CreateMediaBuyError` and `CreateMediaBuySubmitted` — and
`aliases.py` binds a semantic spelling for most of them:

```python
from adcp.types import CreateMediaBuySuccessResponse   # == CreateMediaBuyResponse1
```

The repository carries a graded rule that derives each branch's name from its own schema
node, and the old-to-new table for all 58 numbered branch classes is derivable from it. The
flat surface carries 38 numeric-suffixed names, so: prefer the semantic alias over
the numbered class where one exists, and expect the numbered names to be removed in a
future major with a deprecation shim and a migration table. Writing new code against
`CreateMediaBuyResponse2` is writing against the drift channel.

See [design/type-generation.md](design/type-generation.md) for the rule itself and what
remains to wire it.

## Scalars, unions and composition, in one paragraph each

These are the shapes a consumer meets most often. [extending-types.md](extending-types.md)
covers each in full, including the subclassing rules.

- **A scalar schema root is a plain scalar.** `PropertyTag` is a `str` subclass carrying the
  schema's constraints, not a `RootModel` wrapper. `tag == "sports"` is `True`.
- **An object-union root is a type alias.** Construct the branch you mean; use `TypeAdapter`
  when the branch is not known in advance. A root that composes rather than naming a single
  scalar keeps its `RootModel`; `isinstance(x, RootModel)` distinguishes them.
- **A root `allOf` plus `$ref` is inheritance.** `GetProductsRequest` *is* an
  `AdcpVersionEnvelope`; the envelope's fields are not copied onto it. So an `isinstance`
  check or a generic boundary can bind to the composed base.
- **A canonical creative model is a subclass of the generated class it refines**, not a copy
  of its fields. Every validator the pipeline injects into the generated class therefore
  applies to the public one, and mypy sees every inherited field. One consequence to know:
  a public canonical model refuses what its generated source refuses, so
  `CreativeManifest` requires one of `format_id` or `format_kind`.

## What this surface refuses to do

Each of these is refused by design, and the reason it is refused is the reason not to
propose it.

- **No post-hoc `__all__` deduplication.** Duplicate entries are a symptom of an emitter
  that appends instead of unioning. De-duplicating downstream preserves the defect and
  hides its signal; the emitter should write sets instead. The list carries two duplicate
  entries, `WholesaleFeedEvent` and `WholesaleFeedWebhook`, and they are the emitter's to
  fix.
- **No second mechanism to reach the public classes.** The public canonical models are
  subclasses of the generated classes, so every injected validator reaches them through
  inheritance. Carrying validators onto copies as well would double the mechanism: every
  future validator then needs the second carry, and the day one is forgotten the gap
  reopens silently.
- **No derived type stub.** A `.pyi` generated from `model_fields` repairs a ledger instead
  of deleting it: two artifacts, one derived from the other, drifting between
  regenerations, and a stub states only the fields its generator read — inherited fields go
  missing, optional ones come out required, and nothing catches it. Real source makes the
  stub unnecessary.
- **No permanent numbered aliases.** One major of deprecation shim for the positional
  names, then they are gone. A positional name kept alive indefinitely is the drift channel
  reopened.
- **No generator version bump.** The generator is pinned, and the pin is a constraint the
  whole design is built around. Anything the surface needs
  is reachable through a schema transform, a post-generation pass, or hand-written source
  that inherits from generated output. [design/type-generation.md](design/type-generation.md)
  has the measurements.
