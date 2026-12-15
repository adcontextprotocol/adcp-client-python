# A required property the document PINS to one value may default to it

**82 of 559 `Field required` failures are at such a property, and 28 of them are in the
payload-correction set where they do not belong.**

## The line, and it is the whole of the decision

A default on a generated field has been treated as one thing — an **invented default** —
and `adcp-client-python-0z0u` measured 867 such pairs over 624 classes, with
`status: Literal['completed'] = 'completed'` as the example. That reading is right wherever
the document admits several values at the property: a default then picks one of them, the
SDK rather than the document decides which, and a payload omitting the key is accepted as
if it had said something it never said.

It is wrong wherever the document admits **exactly one**. A `const`, or a single-member
`enum`, states the value. A default equal to it decides nothing:

```
core/assets/image-asset.json
  required: ['asset_type', 'url', 'width', 'height']
  properties.asset_type: {"type": "string", "const": "image",
                          "description": "Discriminator identifying this as an image asset."}
```

There is no second value `asset_type` could carry. `ImageAsset(url=…, width=300, height=250)`
cannot mean anything but `asset_type="image"`, and requiring a caller to write it is asking
them to repeat the document back to it.

**So the test is: does the node admit one value, or several?** `const` and a one-member
`enum` admit one. `TaskStatus` admits seven. That is the difference between a default that
is the DOCUMENT'S and a default that is the SDK'S, and it is a property of the node — read,
not judged.

## The measurement

Over the pinned bundle, counting property positions:

| | positions |
|---|---|
| properties the document pins to one value (`const`, or a 1-member `enum`) | 36,535 |
| of those, **`required` at their own node** | 22,252 |

By name, the required-and-pinned positions are the discriminators: `kind` 3,176,
`asset_type` 2,343, `type` 1,468, `scope` 1,142, `operation` 1,113, `dialect` 1,086,
`format_kind` 958, `unavailable_behavior` 663, `mode` 602, `mapping_status` 543,
`status` 541, `value_type` 523.

Over upstream's behavioural suite, taking every `Field required` failure and asking the
answering class's own document whether it pins that property at that node:

| | failures |
|---|---|
| `Field required` in total | 559 |
| **the document PINS the property at the class's node** | **82** |
| the document admits several values there | 475 |
| no class, or the node did not resolve | 2 |

The 82, by `(class, property, the one value)`:

```
28  SyncReportingReceiptsResponse.status        = 'completed'
13  ContextMatchResponseRouterPublisher.type    = 'context_match_response'
13  ContextMatchResponseProviderRouter.type     = 'context_match_response'
12  BuildCreativeEstimate.mode                  = 'estimate'
 7  ImageAsset.asset_type                       = 'image'
 3  ReportingDeliveryCapabilities.status_task    = 'get_reporting_status'
 3  ReportingDeliveryCapabilities.configuration_task = 'sync_accounts'
 1  PublisherDesignatedPreviewProvider.authority = 'publisher_designated'
 1  IndividualImageAsset.asset_type             = 'image'
 1  IdentityMatchResponseRouterPublisher.type   = 'identity_match_response'
```

And the 475 that stay as they are, which is the control: `Format.name` 118 and
`Format.format_id` 118 (the `drawcost` rename), `GetProductsResponse.status` 50 and
`GetAdCPCapabilitiesResponse.status` 38 — `status` typed `TaskStatus`, seven members, where
`'completed'` is one choice among them and the invented-default reading holds exactly.

**`SyncReportingReceiptsResponse.status` is pinned and `GetProductsResponse.status` is not,
in the same bundle.** That pair is why the rule has to be read off the node rather than off
the property's name: the first document's arm states `const: 'completed'`, the second's
states the enum.

## It is the route split again, not a second principle

`adcp.types._base.OmittedNotNull` already draws this line once, for an OPTIONAL property
whose document does not admit `null`: the JSON route refuses the null, the Python route
reads `None` as absence, `ADCP_STRICT_VALIDATION` refuses both, and `strict_validate` — the
document's screen — refuses either way. The same shape answers here:

* **JSON route** (`model_validate_json`): a document omitting a required property is
  refused, with the document's own `required` keyword. Unchanged.
* **Python route** (`Model(…)` and `model_validate` on a dict): the pinned value is
  supplied, because it is the only value the document admits and the caller cannot have
  meant another.
* **`strict_validate`**: the document's screen, unchanged — it refuses the omission.
* **`model_json_schema()`**: publishes `required` as the document states it.

So the accepted set over DOCUMENTS does not move, which is what reading 1 claims and what
`./check` and `tests/conformance/test_schema_model_parity.py` measure. One principle, two
applications, and the second needs no new vocabulary.

## What must NOT be done with this

* **Not a default where the node admits several values.** That is `0z0u` and it stays
  refused. The predicate is `const`, or an `enum` of length exactly 1 — nothing else, and
  in particular not "an enum with an obvious member".
* **Not a hand-written list of the 82.** The predicate is over the node; a list goes stale
  on the next bump and the first stale row is a class accepting a value its document
  dropped.
* **Not read off the property's NAME.** `status` is pinned at 541 positions and unpinned at
  many more.
* **Not a `Literal` narrowing that changes the annotation.** The annotation already states
  the pin; what changes is only whether the Python side supplies it.

## Where it goes

In the emitter, at the one place a `required` property's field is rendered —
`codegen/render.py` with `codegen/ir.py`'s reading of the node — and the Python-side half
beside `OmittedNotNull` in `src/adcp/types/_base.py`, since that marker already owns "the
two routes differ and here is why". One marker, two states: a pinned-and-required property
and an optional non-nullable one are the two cases where the Python spelling of a value is
not the JSON one.

**The gate** is a census, not an example: every required-and-pinned position in the bundle,
asserting the class supplies the value on the Python route and refuses the omission on the
JSON route, and that no UNPINNED required property gained a default — the second half being
what keeps `0z0u` closed.

## Also: this removes 28 payloads from the correction set

`SyncReportingReceiptsResponse.status` is pinned to `'completed'`. Correcting those 28
payloads by writing `"status": "completed"` into them would be writing the document back
into its own instances — correct, and noise. They are not payload defects.

---

# The sibling rule: a branch carries the task state its own SHAPE says it is

**Decided by the owner on 2026-12-15, and it extends the line above rather than crossing
it.** *"A branch defined by a discriminator should carry that field set to the value that
defines the branch — asset types, responses, all of that sort."*

The rule above is keyed on **cardinality**: the node admits one value, so a default decides
nothing. It answers 820 `(branch, field)` pairs. It answers nothing for a response branch
whose document declares no `status` property at all, and 54 branches are in that position:

```
media-buy/create-media-buy-response.json#/oneOf/0   title: CreateMediaBuySuccess
  required: ['media_buy_id', 'confirmed_at', 'revision', 'packages']
  properties: no `status` key
```

`status` arrives from `core/protocol-envelope.json`, which **requires** it and types it as
the nine-value `enums/task-status.json`. So the node admits nine values, the rule above
declines, and the field stayed required:

```python
CreateMediaBuySuccessResponse(media_buy_id="mb-1", packages=[],
                              confirmed_at="2026-01-01T00:00:00Z", revision=1)
# ValidationError: status  Field required
```

The caller had to write `status="completed"` — the only answer a synchronous success has.

## What decides the value, and it is never the branch's name

Two facts of the branch's own declaration:

| the branch's own `required` set | the derived state | count |
|---|---|---|
| contains `errors` | `failed` | 8 |
| anything else | `completed` | 46 |

`core/async-response-data.json`'s root description is the normative sentence behind the
split: *"For completed/failed statuses, use the main task response schema. For rejected
get_products outcomes and working/input-required/submitted statuses, use the
status-specific schemas."* A branch of a main task response therefore carries `completed`
or `failed` and never `working` or `submitted`, and which of the two is the `errors`
question.

## The annotation is the screen, and it is what keeps the rule off six branches

The field must be typed as `TaskStatus` **exactly**. Measured over the 34 candidates a
name-keyed reading would have taken, that one test excludes every case it got wrong:

| excluded | why |
|---|---|
| `InFlight` (two of them) | the branch is a bare `$ref` to a six-branch union and has no shape of its own, so `status` is the TARGET's type |
| `GetProductsInFlight` | pins the five-member in-flight enum, so the node admits several and no default is owed |
| `ListedCreativeNamedFormatReference`, `ListedCreativeCanonicalFormatKind` | `status` is `CreativeStatus` on a creative ITEM, not a task state |
| `VerifyBrandClaimsResultSuccess` | likewise not the envelope's field |

A rule keyed on the property NAME would have written `completed` onto a creative's approval
state and onto a response that is still working. That is the `collapsed-disjunction` defect
and worse: it is wrong on the wire.

## Three properties, and each is asserted

* **The type is NOT narrowed.** The annotation stays `TaskStatus`, so every value the
  branch's document admits is still constructible —
  `CreateMediaBuySuccessResponse(**body, status="working")` builds. Narrowing to
  `Literal['completed']` would refuse a payload the document accepts, which
  `docs/plan/final-state.md` reading 1 forbids outright. **This is the difference from the
  rule above**: there the annotation already states the pin, here it must not.
* **The JSON route still refuses.** `info.mode` and `_strict_validation()` gate the supply
  exactly as they gate the document-stated pins, so a seller omitting a property its
  document requires is still told.
* **A document-stated pin always wins.** `the_branch_status` returns `{}` for any class
  `the_pins` already answers `status` for, so the two cannot disagree.

## Where it goes, and why it is NOT the emitter

`src/adcp/types/_base.py` — `the_branch_status`, folded in by
`AdCPBaseModel._supply_the_pins_the_document_states` beside the document-stated pins.

The emitter was the first candidate and is the wrong seam. The emitter supplies a default by
narrowing `codegen.ir.TypeRef.literals` to a 1-tuple, which `codegen/render.py`'s
`_admits_one_value` then reads — and that renders `Literal['completed']`, refusing every
other state the branch admits. The value here is DERIVED from the branch's shape rather than
STATED by its node, so it belongs where a route can be distinguished and an annotation need
not move. It is also derivable entirely from facts the class already carries, so no
re-emission is owed for it.
