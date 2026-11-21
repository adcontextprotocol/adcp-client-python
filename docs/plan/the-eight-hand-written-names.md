# The eight hand-written names on the compat surface

`src/adcp/types/_restored.py`'s `STATED` map routes eight public words to four
hand-written modules rather than to a schema subject. They are the one input step 2 has
that `survey/adapter-surface-9.6.1.tsv` does not hold: the table joins class signatures,
and a `frozenset`, a function and a metaclass have no row shape there.

The owner asked, on 2026-11-21, not who imports these but whether the emission already
provides them: *"the next step would be to figure out if that code is even required — not
if it is imported, it is, but if it is required as in it has something that the SDK depends
on and is not provided by the proper types emission."* This is that answer, per name.

Every figure here is read by IMPORTING the module, never from source text.

## The eight

| name | what it is | does an emission provide it | verdict |
|---|---|---|---|
| `MEDIA_BUY_LEGACY_STATUS_VALUES` | `frozenset` of six strings | Yes, `MediaBuyStatus` | **migrate** |
| `AccountResponse` | class, subclasses emitted `Account`, adds nothing | Yes, `Account` | **migrate** |
| `BusinessEntityResponse` | class, subclasses emitted `BusinessEntity`, adds nothing | Yes, `BusinessEntity` | **migrate** |
| `BrandSource` | `Enum` | No, vendored from an OpenAPI spec | keep the link |
| `SchemaVariant` | metaclass (`_SchemaVariantMeta`) | No, not a schema subject | keep the link |
| `to_account_response` | function `(Account) -> AccountResponse` | No, a conversion | keep the link |
| `project_geo_postal_areas` | function `(GeoPostalAreas, version) -> dict` | No, a version-aware projection | keep the link |
| `unwrap_enum_value` | function `(Any) -> Any` | No, a helper | keep the link |

Three migrate and five keep their link. An earlier reading of this table said one migrates
and seven keep; the two corrections are `AccountResponse` and `BusinessEntityResponse`, and
the measurement below is why.

## `MEDIA_BUY_LEGACY_STATUS_VALUES`, the case the owner predicted

The frozenset holds six lifecycle words. The emitted `MediaBuyStatus` holds seven:

    MediaBuyStatus          pending_creatives, pending_start, active, paused,
                            completed, rejected, canceled
    the frozenset           active, canceled, paused, pending_creatives,
                            pending_start, rejected

    enum minus frozenset    {'completed'}
    frozenset minus enum    {}

So the frozenset is the enum minus one member, and the SUBTRACTION is the whole of its
content beyond the enum. Upstream excludes `completed` because it is also the 3.1
task-envelope success status — and our emission already separates those two subjects
structurally: `completed` is a member of `MediaBuyStatus` AND of `TaskStatus`, which are
different enums emitted from different documents. A developer handed `MediaBuyStatus`
cannot confuse a lifecycle value with a task status, so the distinction the frozenset
encodes is one the type system makes by construction.

**What migrating costs.** Nothing for a membership test: `value in MediaBuyStatus` answers
for all six. What is lost is the one-word spelling of *"the lifecycle values that are not
`completed`"*. A caller that means that set states the exclusion explicitly instead. No
fact is lost, so this is the first of CLAUDE.md's four mapping answers — we emit it under
another name — and the link disappears rather than being preserved.

## `AccountResponse` and `BusinessEntityResponse`, corrected

Measured: each subclasses its emitted base and adds **zero** fields and **zero** methods.

    AccountResponse         fields beyond Account        []      own methods []
    BusinessEntityResponse  fields beyond BusinessEntity []      own methods []

Their metaclass `_Dispatching` exposes no hooks of its own; its stated job is that
`Base(**data)` is a call on the class, so branch dispatch lives on the metaclass rather
than in `__new__`. That is machinery the emitted bases already carry through
`BranchDispatchMixin`, not a fact about the account subject.

So the subject each names IS the emitted class, and these migrate. This reverses an
earlier reading of mine that called them projection wrappers and kept them: a wrapper that
wraps nothing is a second name for one subject, which is what the mapping table exists to
record.

`to_account_response` stays, and it is worth being clear that this is not inconsistent:
the CONVERSION is a function and no emission provides a function. Once `AccountResponse`
maps to `Account`, that function's signature reads `(Account) -> Account`, which is a
question for whoever owns `projections` and is not this document's to answer.

## `BrandSource`, flagged because its provenance is not the core schema

The owner's standing course is a type system emitted ONLY from the core JSON-Schema
bundle, not from the OpenAPI or MCP projections. `BrandSource` is on the public surface and
is **not** from the bundle:

* the spec is `schemas/registry-openapi.yaml`;
* the generator is `scripts/generate_registry_types.py`, run by `make regenerate-registry`;
* its output is `src/adcp/types/registry.py`, which `pyproject.toml` excludes from both
  ruff and the type-check population by name, as vendored;
* that module exports **155** names, and `_restored.VENDORED` is the one entry of its
  `MODULES` tuple with that provenance.

**The rule is not broken: a link is not an emission.** `BrandSource` reaches the flat
surface because no domain path claims the word, which is the subtraction `_restored`'s
surface ends with — and the owner's ruling of 2026-11-18 already decided the collision
case, giving the short flat spelling to the schema subject and leaving the vendored class
at `adcp.types.registry.<word>`.

**What is worth knowing is the shape of the exposure.** `BrandSource` is the only one of
the eight with OpenAPI provenance, but it is not the only such name on the surface: the
vendored module offers 155, and every one of them is reachable as
`adcp.types.registry.<word>`. So the question the owner may want to ask is not about this
one name but about whether a vendored 155-name module belongs on the public surface at
all. That is his, and this document only records that it is one module, one spec, one
generator, and 155 names.

## What this document is for

`docs/migration-from-upstream.md` carries a marked gap for this table; the per-name rows
above are what fills it. The verdict column is also step 2's input: three of the eight stop
being links and become table rows like every other alias, and five keep a link from the
generated compat module to the module that declares them.
