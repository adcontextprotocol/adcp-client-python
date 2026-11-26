# The nine `undeclared=fail:widened_undeclared` pairs, partitioned

**Measured on trunk `e140b681d`**, over `src/adcp/types/verdicts.tsv` (header: *"verdicts over
2641 graded pairs: 2624 pass, 17 not pass"*) and
`test-results/emit/suite/test_the_grade_is_green.py--test_this_pair_has_no_undeclared_approximation.json`
(`{'passed': 2624, 'failed': 17, 'total': 2641}`). The two agree, so the committed table is not
stale against the suite that reads it.

## 0. The re-measure: REPRODUCES, and the 17 partition cleanly

`verdicts.tsv`'s own per-check line is the partition and no pair fails two checks:

```
widening 184/2/2455   undeclared 2538/9/94   admits 2619/6/16    (pass/fail/absent)
```

* **9 `undeclared=fail`** — this document's subject.
* **2 `widening=fail:unproved_widening`** (`media-buy/buy-products-request.json#`,
  `media-buy/request-proposals-request.json#`) and **6 `admits=fail:model_refused_admitted`**
  (two `compliance/comply-test-controller-request.json` pairs,
  `compliance/task-completion-data.json#`, and three `Annotated` roots) — the URL-host
  narrowing, lane `unions_a`. Untouched here.

The nine rows are exactly the nine the brief named. No re-pin is owed on the figure.

## 1. THE PARTITION — two causes, and the brief's name for the first is REFUTED

| # | document + pointer | class | aimed kw | `violated_at` | cause |
|---|---|---|---|---|---|
| 1 | `core/assets/asset-union.json#/oneOf/4` | `AssetVariantDisplayTag` | `oneOf` | `oneOf`, `oneOf/0/not`, `oneOf/1/properties/delivery_type/const`, `oneOf/1/properties/markup/minLength`, `oneOf/1/properties/markup_type/enum`, `oneOf/2/not`, `oneOf/2/properties/delivery_type/const`, `oneOf/2/required` | **A** |
| 2 | `core/async-response-data.json#/anyOf/18` | `AdCPAsyncResponseDataCreateMediaBuyResponse` | `oneOf` | `oneOf`, `oneOf/0/not`, `oneOf/1/allOf/0/properties/status/const`, `oneOf/1/not`, `oneOf/1/properties/errors/minItems`, `oneOf/2/not`, `oneOf/2/required` | **A** |
| 3 | `core/async-response-data.json#/anyOf/22` | `AdCPAsyncResponseDataUpdateMediaBuyResponse` | `oneOf` | `oneOf`, `oneOf/0/not`, `oneOf/1/allOf/0/properties/status/const`, `oneOf/1/not`, `oneOf/1/properties/errors/minItems`, `oneOf/2/not`, `oneOf/2/properties/status/const`, `oneOf/2/required` | **A** |
| 4 | `core/async-response-data.json#/anyOf/32` | `AdCPAsyncResponseDataGetCreativeFeaturesResponse` | `oneOf` | `oneOf`, `oneOf/0/not`, `oneOf/1/allOf/0/properties/status/const`, `oneOf/1/not`, `oneOf/2/not`, `oneOf/2/properties/status/const`, `oneOf/2/required` | **A** |
| 5 | `core/async-response-data.json#/anyOf/34` | `AdCPAsyncResponseDataSyncCreativesResponse` | `oneOf` | `oneOf`, `oneOf/0/not`, `oneOf/1/allOf/0/properties/status/const`, `oneOf/1/not`, `oneOf/1/properties/errors/minItems`, `oneOf/2/not`, `oneOf/2/properties/status/const`, `oneOf/2/required` | **A** |
| 6 | `core/async-response-data.json#/anyOf/38` | `AdCPAsyncResponseDataSyncCatalogsResponse` | `oneOf` | `oneOf`, `oneOf/0/not`, `oneOf/1/allOf/1/properties/status/const`, `oneOf/1/not`, `oneOf/1/properties/errors/minItems`, `oneOf/2/not`, `oneOf/2/properties/status/const`, `oneOf/2/required` | **A** |
| 7 | `media-buy/get-reporting-status-response.json#/oneOf/1` | `FailedLookup` | `properties` | `oneOf`, `oneOf/0/additionalProperties`, `oneOf/1/additionalProperties`, `oneOf/1/properties/failure_kind/const` | **B** |
| 8 | `.../get-reporting-status-response.json#/oneOf/1/oneOf/0` | `UnavailableLookup` | `properties` | `additionalProperties` | **B** |
| 9 | `.../get-reporting-status-response.json#/oneOf/1/oneOf/1` | `OperationalFailure` | `properties` | `additionalProperties` | **B** |

The brief's *membership* split (6 / 3) is right. Its *name* for the six is not — see §2.
`violated_at` is `codegen.harness.violated_at`, which is `violated_keywords` plus
`absolute_schema_path`; the note's keyword list is the same facts with the positions dropped,
which is why the notes read as one cause and are two.

### The note text, verbatim from `verdicts.tsv` (truncated by the writer at ~400 chars)

```
core/assets/asset-union.json#/oneOf/4
  undeclared widening on oneOf: the class admitted {"asset_type": "display_tag",
  "delivery_type": "tag_url", "markup": "", "markup_type": "", "url":
  "https://example.com/{id}"} which the document refuses on const, enum, minLength, not,
  oneOf, required; undeclared widening on oneOf: the class admitted {"ad_request_url": "",
  "asset_type": "display_tag", "clickthrough_url": "", "delivery_type": "tag_ur[...]

core/async-response-data.json#/anyOf/18
  undeclared widening on oneOf: the class admitted {"confirmed_at": "2026-11-09T12:00:00Z",
  "errors": [], "media_buy_id": "", "packages": [], "revision": 1, "status": "submitted"}
  which the document refuses on const, minItems, not, oneOf, required; narrower than its
  document [url_parsing at ('push_notification_config', 'url')] on format: [...]

core/async-response-data.json#/anyOf/22
  undeclared widening on oneOf: the class admitted {"errors": [], "media_buy_id": "",
  "revision": 1, "status": "completed"} which the document refuses on const, minItems, not,
  oneOf, required; narrower than its document [url_parsing at
  ('push_notification_config', 'url')] on format: [...]

core/async-response-data.json#/anyOf/32
  undeclared widening on oneOf: the class admitted {"errors": [], "results": [], "status":
  "completed"} which the document refuses on const, not, oneOf, required; [...]

core/async-response-data.json#/anyOf/34
  undeclared widening on oneOf: the class admitted {"creatives": [], "errors": [], "status":
  "completed"} which the document refuses on const, minItems, not, oneOf, required;
  undeclared widening on oneOf: the class admitted {"creatives": [], "status": "completed",
  "task_id": ""} which the document refuses on const, not, oneOf, required; [...]

core/async-response-data.json#/anyOf/38
  undeclared widening on oneOf: the class admitted {"catalogs": [], "errors": [], "status":
  "completed"} which the document refuses on const, minItems, not, oneOf, required; [...]

media-buy/get-reporting-status-response.json#/oneOf/1
  undeclared widening on properties: the class admitted {"data_through": null, "errors":
  [{"code": "NOT_FOUND", "message": "Reporting status resource is unavailable."}],
  "failure_kind": "lookup_unavailable", "status": "failed", "view": "summary"} which the
  document refuses on additionalProperties, const, oneOf; the instance is outside the region
  {"properties": {"health": {"const": "complete"}}, "req[...]

media-buy/get-reporting-status-response.json#/oneOf/1/oneOf/0
  undeclared widening on properties: the class admitted {"data_through": null, "errors":
  [{"code": "NOT_FOUND", "message": "Reporting status resource is unavailable."}],
  "failure_kind": "lookup_unavailable", "status": "failed", "view": "summary"} which the
  document refuses on additionalProperties

media-buy/get-reporting-status-response.json#/oneOf/1/oneOf/1
  undeclared widening on properties: the class admitted {"data_through": null, "errors":
  [{"code": "a", "message": ""}], "failure_kind": "operational", "status": "failed", "view":
  "summary"} which the document refuses on additionalProperties
```

## 2. CAUSE A IS NOT §8'S INSEPARABLE `oneOf`, AND THAT IS THE LOAD-BEARING CORRECTION

The brief, and `codegen/harness._far_side`'s own `how` string, both say these are the
inseparable-union witness:

> `yield ({**instance, **added}, "oneOf", f"adds arm {index}'s required keys, so two arms match at once")`

§8 defines that case precisely — *"An inseparable `oneOf` admits a payload the document refuses —
**one satisfying two of its branches**"* — and `codegen/lower/union.py:2031` is the site that
declares it, `kind=WIDENED`, `rung=JOIN`. **No witness in cause A satisfies two branches.** Every
`violated_at` above lists a refusal under *every* arm:

```
core/async-response-data.json#/anyOf/22   {"errors": [], "media_buy_id": "", "revision": 1, "status": "completed"}
  arm 0  UpdateMediaBuySuccess    not: {"required": ["errors"]}                  -> oneOf/0/not
  arm 1  UpdateMediaBuyError      not: {anyOf:[{required:["media_buy_id"]},...]} -> oneOf/1/not
                                  errors minItems 1, allOf status const "failed" -> oneOf/1/...
  arm 2  UpdateMediaBuySubmitted  required task_id, status const "submitted"     -> oneOf/2/...
```

The witness matches **zero** arms, not two. `_far_side` reads the added key's value off the other
arm's declaration and relies on `refused_witnesses`' `conforms` screen to drop a candidate that
only ends up matching one arm — its own comment names that hazard. What it did not anticipate is a
candidate matching **none**, which also fails `conforms` and so is *taken*, under the `oneOf` label
and the "two arms match at once" sentence. The label is the instrument's aim, not its finding; the
note's `const, minItems, not, oneOf, required` is the finding and it says zero arms.

### What actually admits it: the union base is restated at a `$ref` arm WITHOUT its branches

The mechanism is one fact and it is uniform over all six:

```
UpdateMediaBuyResponse                       (base, 3 branch subclasses)  -> REFUSES the witness
AdCPAsyncResponseDataUpdateMediaBuyResponse  (the arm, 0 subclasses)      -> ADMITS the witness
```

`core/async-response-data.json#/anyOf/22` is a bare `$ref` to
`media-buy/update-media-buy-response.json`, whose root is a three-arm `oneOf`. §4's
base-plus-branches shape is applied at the *target's* own document, so `UpdateMediaBuyResponse`
carries `BranchDispatchMixin` and three branch subclasses, each with the branch's `not` lowered to
a `ForbiddenGroups` rule — and a payload no branch admits is refused, with five validation errors
naming the arms. The arm class is emitted as a **fourth sibling of those branches** instead of as a
restatement of the base: `bases = (AdCPAsyncResponseData, UpdateMediaBuyResponse)`,
`__subclasses__() == []`, `_BRANCH_DISCRIMINATOR == ""`, 13 envelope fields, `extra="allow"`. With
no branches of its own, the mixin has nothing to dispatch to, so the arm admits whatever the
envelope admits.

**The `union` instrument already names this, in a column nothing reads.**
`python -m survey union --tsv …` emits `branch_children` and `other_children`, and
`test-results/the-nine/union-census.tsv` says:

```
media-buy/update-media-buy-response.json#   base=UpdateMediaBuyResponse
  branch_children:  UpdateMediaBuyError | UpdateMediaBuyResponseSubmitted | UpdateMediaBuySuccess
  other_children:   AdCPAsyncResponseDataUpdateMediaBuyResponse        <- the arm

core/assets/display-tag-asset.json#          base=DisplayTagAsset
  branch_children:  InlineMarkup | PairedRedirect | TagURL
  other_children:   AssetVariantDisplayTag                             <- the arm
```

`other_children` is "a class that subclasses a union base without being one of its branches", and
**25 of the census's 657 rows have a non-empty `other_children`.** Cause A is that shape.

`core/assets/asset-union.json#/oneOf/4` is the same thing one document over, which is why it is the
only red pair of that document's 22: `AssetVariantDisplayTag` composes `DisplayTagAsset`, whose
three-arm `oneOf` refuses the witness on its `tag_url` arm's `not` — and the arm class has no
branches, so it admits.

### How many of the family are live, stated as two different numbers

| population | figure | how it is read |
|---|---|---|
| census rows with a non-empty `other_children` | **25** | `test-results/the-nine/union-census.tsv`, column 16 |
| `core/async-response-data.json` arms whose base has real branch subclasses | **11** of 16 | the other 5 bases' only subclass *is* the arm, so there are no branches to lose |
| of those 11, plus `AssetVariantDisplayTag` — the same shape | **12** | 11 + 1 |
| **proved live by a witness and red in the grade** | **6** | the table in §1 |

So six of twelve same-shaped arms are red and six are green — `BuildCreative` (`#/anyOf/27`),
`CompactTaskSubmitted` (`/12`), `DeclineProposals` (`/9`), `PreviewCreative` (`/28`),
`RefineProposals` (`/7`), `RequestProposals` (`/5`). **Green here is not evidence of correctness.**
`media-buy/update-media-buy-response.json#` passes `undeclared` while
`core/async-response-data.json#/anyOf/22` fails it, over the *same document text and the same
class family* — the check starts from the accepted instance drawn at each pair, and whether the
perturbation lands outside every arm depends on which instance was drawn. **The six are the part
of a twelve-row family that this witness derivation happened to reach, and nothing grades the
other six.** That gap is a missing gate, not a measurement: `other_children` is computed and no
test reads it.

## 3. CAUSE B — a closed arm forbids a key the folded conjunction declares

`media-buy/get-reporting-status-response.json#/oneOf/1/oneOf/0` states twelve `properties` and
`additionalProperties: false`. draft-07 evaluates `additionalProperties` against **that schema's
own** `properties`, so the document's closure is over those twelve keys and `data_through` is not
one of them. The emitted class is correct on the keyword §2's index names — `extra="forbid"`, which
is *"`additionalProperties: false` → `forbid`"* exactly — and still admits the witness, because §4's
base-plus-branches shape makes the branch inherit the base's field set:

```
UnavailableLookup   extra=forbid   37 model_fields   bases=(FailedLookup,)
  the arm's own properties:                12
  fields the class has and the arm's closure forbids:  25
    account_id, adjustment_receipts, adjustments, changes_checkpoint, consumer_statuses,
    coverage, data_through, ext, governance_context, health, issues, ledger_as_of,
    ledger_snapshot_id, materializations, next_expected_at, obligation_counts, pagination,
    payload, periods, push_notification_config, receipts, revision, revisions, scope, task_id
```

`extra="forbid"` cannot refuse `data_through` because `data_through` is a *declared field*, not an
extra. `data_through` is only the key the witness happened to pick; 25 are available.

**`FailedLookup` (#7) is this cause and not cause A.** Its `oneOf` is wired correctly — the census
gives it `branch_children: OperationalFailure | UnavailableLookup` and an empty `other_children` —
so it dispatches. It admits the witness because *both of its branches* admit it, for the reason
above, and a dispatch whose every branch admits cannot refuse. Its `oneOf` and
`properties/failure_kind/const` entries in `violated_at` are downstream of the same single
offending key; drop `data_through` from the payload and `UnavailableLookup` takes it.

## 4. WHAT §2'S DECISION INDEX SETTLES, AND WHAT IT DOES NOT

Read in the order CLAUDE.md requires: the index, then the document, then the code.

| index row | reaches these nine? |
|---|---|
| *"A keyword we cannot express WIDENS the annotation, and the widening is DECLARED."* | **Settles the FORM of a repair in general and is NOT the repair here** — see the governing sentence below. |
| *"`extra` follows the schema and nothing else. `additionalProperties: false` → `forbid`."* | **Satisfied already** at all three cause-B pairs, and insufficient: the row is about the `extra` policy and the defect is the inherited field set. |
| *"One class per SUBJECT, not per position."* | Does not reach it. The arm and the target root are one subject and the arm is the *weaker* of the two classes for it. |
| *"A required property the document PINS to one value may default to it."* | Not in play. |

**Neither cause is settled by an index row, and neither is genuinely unmade either — because §2
states the disposing rule two sections later and it is not in the index** (`rebuild-plan.md`,
"A declaration earns its place by a value"):

> **"a count keyword withheld from a class whose extra policy drops the keys it counts is not
> answered by declaring the count — it is answered by the class KEEPING the keys the document
> counts. Declaring it would be declaring a difference the walk created."**

Both causes are differences the walk created, and the proof is that the walk gives two answers to
one document:

* **Cause A** — `UpdateMediaBuyResponse` refuses the witness; the arm restating the same node
  admits it. Same text, two classes, two answers.
* **Cause B** — the arm's own `properties` list is twelve and the class's field set is
  thirty-seven, and the surplus arrives by inheritance the document did not ask for.

**So the repair for all nine is the EMISSION and not a declaration.** This is the one place the
brief's framing and §8's would have sent the work the wrong way: a `WIDENED` `oneOf` declaration at
the six would be honest about the symptom and would record a difference `codegen/lower/union.py`
introduced, which §2 forbids by name. It would also be *unprovable* at the other six same-shaped
arms, whose witness derivation never reaches the boundary — a declaration there is one §8 deletes
("A declaration no value can prove is deleted rather than graded").

**One index defect is owed either way:** §2's table has no row for the sentence above, which is the
sentence that decides nine pairs. It is cited from inside §8's prose and a reader following
CLAUDE.md's order does not reach it. Adding the row is owed and is outside this lane's write scope
(`docs/plan/rebuild-plan.md` is blob-compared and no lane may edit it).

## 5. THE WITNESS IS REFUSED BY `strict_validate` AT ALL NINE — the widening is constructor-only

Asked through `adcp.types._base._refuse_at`, which resolves the ancestor conjunction and gives the
answer `strict_validate` gives (`docs/reading-a-document.md` rule 1):

| pair | `_refuse_at` |
|---|---|
| `#/anyOf/18` | REFUSED — `status: 'failed' was expected` (`const`) |
| `#/anyOf/22` | REFUSED — `status: 'failed' was expected` |
| `#/anyOf/32` | REFUSED — `status: 'failed' was expected` |
| `#/anyOf/34` | REFUSED — `status: 'failed' was expected` |
| `#/anyOf/38` | REFUSED — `status: 'failed' was expected` |
| `asset-union#/oneOf/4` | REFUSED — `delivery_type: 'inline_markup' was expected` |
| `#/oneOf/1` | REFUSED — `failure_kind: 'operational' was expected` |
| `#/oneOf/1/oneOf/0` | REFUSED — `Additional properties are not allowed ('data_through' was unexpected)` |
| `#/oneOf/1/oneOf/1` | REFUSED — `Additional properties are not allowed ('data_through' was unexpected)` |

The witnesses *are* reachable — the conjunction does not make them vacuous, which is the hazard
the brief asked about — and the schema half refuses every one. So:

* **no wire behaviour is wrong today.** CLAUDE.md's *"Validation is `strict_validate`'s job"* holds
  at all nine; nothing emits or accepts an invalid payload through the validating entry point;
* the gap is the **constructor**, which D4 permits to be looser and §2 requires to be declared
  where it is — and §2's walk-difference rule says this particular looseness is to be removed
  rather than declared;
* **the nine are not a wire-correctness incident.** They are the model half failing to carry a
  constraint it demonstrably *can* carry, since the target root carries it over the same document.

## 6. THE REPAIR, PER CAUSE

**Cause A (6 pairs, 12 same-shaped arms).** The arm must reach the target's branches. §4's shape is
already built at the target root, so the arm needs the branch set restated under it — exactly
CLAUDE.md's union contract read at a `$ref` arm, where today obligations 1 and 3 fail: a payload
handed to `AdCPAsyncResponseDataUpdateMediaBuyResponse` cannot come back as
`UpdateMediaBuySuccess`, because the arm names no branches. The site is the `$ref`-arm path in
`codegen/lower/union.py` (the branch that composes `plan.inherits.symbol` at
`union.py:2300-2340`). The gate is `other_children` being empty for every union base — the column
exists and nothing asserts on it.

**Cause B (3 pairs).** The branch must carry its *own* closed key list as a rule, because
`extra="forbid"` is evaluated against the inherited field set and cannot express "closed over these
twelve". The branch cannot stop inheriting the base — obligation 3 (`isinstance(x, Parent)`)
requires it — so the repair is a rule beside the existing `RequiredGroups` / `PresenceGroups` /
`ForbiddenGroups` family, not a narrower field set.

**A second, separable defect, reported and not repaired here.** `codegen/harness.check_refuses`
compares the *aimed* keyword against the declared set, and the aimed keyword at the three cause-B
pairs is `properties` — the explicit-null derivation's label — while the document's refusal is
`additionalProperties`. `refused_witnesses`' own comment measures that *"0 of its 488 declarations
name `properties`"*, so a declaration that would clear these rows has to name `properties` and
would exempt every explicit-null widening at the same pointer. The mismatch is in
`codegen/harness.py`, which this lane may not touch, and it is only a hazard for the declaration
route — the emission repair above does not need it.

## 7. WRITE-SCOPE BLOCKER

The lane's write scope names `codegen/lower/unions.py` and `codegen/lower/combinators.py`,
"whichever exists". **Neither exists.** The union lowering is `codegen/lower/union.py` (singular),
2,500+ lines, and it holds both the `$ref`-arm composition path cause A needs and the
`approximate.declare` site at line 2031. `codegen/lower/composition.py` is the other reader.

Per CLAUDE.md's parallel-agent contract — *"If you discover during execution that you need to
write a file outside your scope, stop and record it in your reply instead"* — the repair is not
written. This document is the partition deliverable and is wholly in scope.

## 8. ARTIFACTS

| what | where |
|---|---|
| the 2,641-row verdict table this reads | `src/adcp/types/verdicts.tsv` (committed, trunk) |
| the suite run that agrees with it | `test-results/emit/suite/test_the_grade_is_green.py--test_this_pair_has_no_undeclared_approximation.json` |
| the union census, with `branch_children` / `other_children` | `test-results/the-nine/union-census.tsv` (657 rows) |
| its summary | `test-results/the-nine/union-summary.txt` |

Re-measure one pair without a full suite run:

```
eval "$(scripts/worktree_env.sh --export)"
python -m pytest "tests_emit/test_the_grade_is_green.py::test_this_pair_has_no_undeclared_approximation[core/async-response-data.json#/anyOf/22 AdCPAsyncResponseDataUpdateMediaBuyResponse]" -q
```

Re-derive the census:

```
python -m survey union --bundle "$(python -c 'import sys;sys.path.insert(0,"tests_emit");import fresh;print(fresh.BUNDLE)')" \
  --tsv test-results/the-nine/union-census.tsv --summary test-results/the-nine/union-summary.txt
```
