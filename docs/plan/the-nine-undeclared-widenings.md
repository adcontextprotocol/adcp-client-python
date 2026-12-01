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

---

# CAUSE A, MEASURED AND NOT LANDED — the repair works, the regression blocks it

**Measured on trunk `556d6c407`.** Everything below is a full-bundle before/after pair graded by
the SAME harness, which matters: the committed `src/adcp/types/verdicts.tsv` says *"2641 graded
pairs: 2624 pass, 17 not pass"* and **that figure is now stale**. `f75cb067a` (lane `unions_a`)
changed `codegen/harness.py`, and a fresh run of the unchanged tree on trunk's harness reads:

```
# verdicts over 2641 graded pairs: 2627 pass, 14 not pass
# accepts 2641/0/0  refuses 2637/0/0  dump 2641/0/0  widening 184/2/2455  undeclared 2538/9/94  admits 2622/3/16
```

So the baseline is **14**, not 17 — `admits` 6 → 3 is unions_a's URL fix. `undeclared` is still 9:
the nine of this document, untouched.

## 9. THE REPAIR: §4's distribution, with its condition reversed

`codegen/lower/union._inherited` decides whether a bare `$ref` branch DISTRIBUTES over its
target's branches. Its gate was:

```python
distributes=(bound.branches
             if bound.kind is compiler.TargetKind.UNION
             and bound.branches is not None
             and not bound.declares.properties        # <-- removed
             else None)
```

That third clause is §4's own sentence, in bold: *"The condition is the target's own field set, not
whether it dispatches: a target root that dispatches AND declares properties of its own is the
ordinary case and the two-base rule is right for it."*

**It is reversed because it is under-determined by its own reason.** §4's paragraph names THREE
defects of a two-base class over a dispatch root — an empty field set, *"dispatches nothing — the
union is carried by the class that DECLARES `_branch_models` and this derived class does not"*, and
`extra: ignore` dropping the payload. The first and third are facts about the field set and the
condition fixes both. **The second is not, and survives the condition unchanged**: a two-base class
over a dispatching target declares no `_branch_models` whether or not the target declares fields.
`CLAUDE.md`'s *"A UNION IS A PARENT AND ITS BRANCHES ARE SUBCLASSES — AT EVERY UNION, NOT MOST"* is
categorical, and obligation 1 is not merely unmet at these arms but impossible.

### Blast radius: CONFINED, and it does not reach the 580

| population | before | after | delta |
|---|---|---|---|
| classes in the tree | 2,714 | 2,741 | +27 (17 lost, 44 gained) |
| **classes kept whose BASES changed** | — | — | **0** |
| **classes kept whose MODULE changed** | — | — | **0** |
| union bases (declare `BranchDispatchMixin`) | 158 | 158 | 0 |
| **SINGLE-base branches** — a union's own branch, never reaches `_inherited` | **410** | **410** | **0** |
| TWO-base `$ref` arms — the population `_inherited` decides | 178 | 203 | +25 |
| modules touched | — | — | **4** |

The four modules are `core/async_response_data.py`, `core/assets/asset_union.py`,
`core/offering_asset_group.py`, `core/package_format_snapshot.py`.

**§4's "580 classes have a dispatching base AND fields" does not range over this condition.** Split
by whether the two-base rule applies at all: **410 single-base branches, 0 changed** — those are a
union's own branches, which never go through `_inherited`. The flip is confined to the 178 two-base
`$ref` arms. The escalation condition is not triggered.

### Which of the arms moved — and the "12" was wrong in both directions

**15 arms distributed**, not 12. My earlier figure used `len(base.__subclasses__()) > 0` as the
test for "the target is a union root", and that over-counts: a target's subclasses include arms
from other documents, not only its branches.

* **11 of the 12 I named reached.** The twelfth, `core/async-response-data.json#/anyOf/12`
  → `AdCPAsyncResponseDataCompactTaskSubmitted`, **was never cause A**: `CompactTaskSubmitted` has
  no `_branch_models` and no `BranchDispatchMixin`, so it is not a union root and there was nothing
  to dispatch to. It appears in the delta as a pure RENAME, not a distribution.
* **4 more I had not counted**: `AssetVariantVast`, `AssetVariantDaast` (asset-union arms over
  `core/assets/vast-asset.json` and `daast-asset.json`), `ItemVast`, `ItemDaast`
  (`core/offering-asset-group.json`). All four are in the census's 25 `other_children` rows; my
  12 came from one document's arms plus one of asset-union's three.
* **All six red pairs reached.** `#/anyOf/18`, `/22`, `/32`, `/34`, `/38` and
  `asset-union#/oneOf/4` are all in the distributed 15 — and they clear by the pair being GONE
  (the arm no longer exists), not by the class refusing the witness. `core/async-response-data.json#`
  itself still passes.
* **5 of the 6 latent arms reached** (`BuildCreative`, `DeclineProposals`, `PreviewCreative`,
  `RefineProposals`, `RequestProposals`); the sixth is the `CompactTaskSubmitted` arm above, which
  was a miscount and not a latent instance. **So the cause's population is 15 and 15 moved.**

## 10. WHY IT IS NOT LANDED: a discriminator collision, 19 newly red

| | baseline (trunk harness) | with the flip | |
|---|---|---|---|
| graded pairs | 2,641 | 2,670 | |
| **not passing** | **14** | **27** | **worse** |
| `accepts` fail | 0 | **10** | new |
| `admits` fail | 3 | **21** | +18 |
| `undeclared` fail | 9 | 11 | +2 |
| `dump` absent | 0 | 10 | new |

6 pairs cleared; **19 newly red across 15 documents, 13 of them NARROWINGS** — the class refusing a
payload the document admits, which §2 forbids outright. The root cause is one line, from
`core/assets/asset-union.json#`'s own note:

```
TypeError: Value 'vast' for discriminator 'asset_type' mapped to multiple choices
```

`AssetVariantVast` distributed into `AssetVariantVastUrl` and `AssetVariantVastInline`, **and both
pin `asset_type: "vast"`**. `AssetVariant` dispatches on that key, so two branches now claim one tag
and pydantic raises at class construction. The same for `daast` and `display_tag`, and every
document referencing the asset union inherits the `TypeError` — which is the whole of the
`core/*-item.json` and `core/creative-localization-readback.json` fallout.

**So distribution is incompatible with a KEY-DISCRIMINATED enclosing union wherever the target's
branches do not themselves differ in the discriminator key.** The two sites that already distribute
never hit it because their enclosing union dispatches structurally. The candidate repair is to make
`lower.union.discriminator` answer `None` where two branches pin one value, falling to §4's third
dispatch source — in scope, but unverifiable without another full-bundle grade, and shipping it
unverified is worse than not shipping it.

**The code is therefore REVERTED and trunk is unchanged.** A code change without a regenerated tree
reddens `test_emit.py::test_the_committed_tree_is_what_a_fresh_run_emits`; a regenerated tree ships
13 narrowings. Neither is landable, so what lands is the measurement. §4's bold condition is
**deliberately left standing** for the same reason: the code still implements it, and editing the
plan to describe a repair that is not in the tree would be the contradiction the edit was meant to
prevent. §2's index gained the row for §8's walk-difference sentence, which is owed independently.

The change is two edits and reproduces from this document:

1. `codegen/lower/union._inherited` — delete `and not bound.declares.properties`.
2. `codegen/lower/union.lower_union` — `mod.hops[at] = replace(product.naming, parent=plan.pointer, distributed=True)`, plus the `distributed: bool = False` field and the candidate-order change in `codegen/lower/names.py` described in §11.

## 11. NAMING: the fallback was the cause, and 31 of 44 needed no patch

§4 names products from its branch candidates. Candidate 1 is the branch's `title`, spelled **bare**
— right for an ordinary titled branch, and the one spelling a product can never have, because the
title IS the symbol the module imports as the product's second base. So the candidate falls, and
what answers is the property-set candidate: `ConfirmedAtMediaBuyIdPackagesRevision`.

**Measured over the 44 products (`test-results/cause-a/gained-titles.txt`): 31 of the 44 target
branches ALREADY STATE a `title`, and every bad spelling is in that 31.** The 13 untitled ones
spell *correctly* already, because their `const` pins answer candidate 2:

| target branch | title | first-pass name | needs |
|---|---|---|---|
| `CreateMediaBuySuccess` | `'CreateMediaBuySuccess'` | `ConfirmedAtMediaBuyIdPackagesRevision` | **the title passed through** |
| `UpdateMediaBuySuccess` | `'UpdateMediaBuySuccess'` | `MediaBuyIdRevision` | the title passed through |
| `PreviewCreativeBatchResponse` | stated | `Batch` | the title passed through |
| `PreviewCreativeSubmitted` | stated | `SubmittedSubmitted` | the title passed through |
| `BuildCreativeMultiSuccess` | stated | `CreativeManifests` | the title passed through |
| `VASTAssetUrl`, `DAASTAssetInline`, … (4) | **none** | `AssetVariantVastUrl` ✓ | **nothing — already correct** |
| `ProposedCompleted`, `RejectedCompleted`, `ProductsAvailableCompleted`, `Completed` | **none** | `RequestProposalsResponseProposedCompleted` ✓ | nothing |

**So 0 of the 44 need a document patch.** `CLAUDE.md`'s *"A MISSING TITLE IS PATCHED, NOT ARGUED
ABOUT"* does not apply here: the 13 untitled nodes are the ones that spell well. The defect is the
INPUT to §2's chain rule, not the chain rule and not a missing title.

**The fix is two facts, and §4 states both** — what was missing is that the title candidate reads
them:

* **not bare** — `_suffixed(parent, _distinguishing(title, parent[-1]))`. `_distinguishing` is
  §4's own answer to the same collision one candidate down, and its docstring names this exact
  pair: *"`GetCreativeFeaturesResponse` beside `GetCreativeFeaturesSuccess` shares it as both
  names' PREFIX."* Without it the name stutters — `CreateMediaBuyResponseCreateMediaBuySuccess`,
  measured.
* **not candidate 1** — §4's distribution paragraph says a product *"whose target branch is titled
  is named by the `const` it pins"*, so the product's title sits BELOW the pin candidate. Measured:
  placed first it renamed the 6 products the two pre-existing distributing sites already declare
  (`MediaBuyCommitmentResponseCompleted` → `...CommittedMediaBuy`) — 6 public words moved for
  nothing. Placed below the pin, those 6 are preserved.

Result, verified by scratch emission over the four affected documents:

```
ConfirmedAtMediaBuyIdPackagesRevision  ->  CreateMediaBuyResponseSuccess
MediaBuyIdRevision                     ->  UpdateMediaBuyResponseSuccess
SyncCatalogsResponseErrors             ->  SyncCatalogsResponseError
CreativeManifests                      ->  BuildCreativeResponseMultiSuccess (depth 1: MultiSuccess)
MediaBuyCommitmentResponseCompleted    ->  MediaBuyCommitmentResponseCompleted   (preserved)
```

**NOT CLAIMED: 13 of the 44 are still imperfect** and all 13 are the SPELLER, not the candidate.
Six (`MultiSuccess`, `VariantSuccess`, `Estimate`, `Single`, `Batch`, `Variant`) are depth-1
spellings of a correct two-segment chain — `_suffixed`'s documented DX ruling (*"the leaf word
alone is the name"*), the same rule that gives the pre-existing and accepted `Brief`, `Card`,
`PixelTracker`. Six more fall to the required set as `…StatusTaskId` because the title candidate's
chain is occupied by the target branch's own emitted symbol (`CreateMediaBuyResponseSubmitted`
exists in its own module and is imported here). One, `SubmittedSubmitted`, is a genuine doubled
word. None of the 13 is a blocker and none needs a patch.

## 12. THE 17 LOST NAMES, MAPPED — 15 one-to-many, 2 one-to-one

`CLAUDE.md`: *"it is impossible that we have old names that do not map anywhere."* All 17 map; none
is CLOSED and none is an emitter defect.

| upstream-facing word LOST | shape | now reached by |
|---|---|---|
| `AdCPAsyncResponseDataCreateMediaBuyResponse` | **1:N** | `CreateMediaBuyResponseSuccess` / `…Error` / `…StatusTaskId` |
| `AdCPAsyncResponseDataUpdateMediaBuyResponse` | 1:N | `UpdateMediaBuyResponseSuccess` / `…Error` / `…StatusTaskId` |
| `AdCPAsyncResponseDataGetCreativeFeaturesResponse` | 1:N | `GetCreativeFeaturesResponseCompleted` / `…Error` / `…StatusTaskId` |
| `AdCPAsyncResponseDataSyncCreativesResponse` | 1:N | `SyncCreativesResponseSuccess` / `…Error` / `…StatusTaskId` |
| `AdCPAsyncResponseDataSyncCatalogsResponse` | 1:N | `SyncCatalogsResponseCompleted` / `…Error` / `…StatusTaskId` |
| `AdCPAsyncResponseDataBuildCreativeResponse` | 1:N (6) | `BuildCreativeResponseSuccess`, `MultiSuccess`, `VariantSuccess`, `Estimate`, `BuildCreativeResponseError`, `BuildCreativeResponseStatusTaskId` |
| `AdCPAsyncResponseDataPreviewCreativeResponse` | 1:N (4) | `Single`, `Batch`, `Variant`, `SubmittedSubmitted` |
| `AdCPAsyncResponseDataRequestProposalsResponse` | 1:N (4) | `RequestProposalsResponseProposedCompleted`, `…ProductsAvailableCompleted`, `…RejectedCompleted`, `…CompactTaskSubmitted` |
| `AdCPAsyncResponseDataRefineProposalsResponse` | 1:N | `RefineProposalsResponseCompleted`, `RefineProposalsResponseCompactTaskSubmitted` |
| `AdCPAsyncResponseDataDeclineProposalsResponse` | 1:N | `DeclineProposalsResponseResults`, `DeclineProposalsResponseCompactTaskSubmitted` |
| `AssetVariantDisplayTag` | 1:N | `DisplayTagTagUrl`, `DisplayTagInlineMarkup`, `DisplayTagPairedRedirect` |
| `AssetVariantVast` | 1:N | `AssetVariantVastUrl`, `AssetVariantVastInline` |
| `AssetVariantDaast` | 1:N | `AssetVariantDaastUrl`, `AssetVariantDaastInline` |
| `ItemVast` | 1:N | `ItemVastUrl`, `ItemVastInline` |
| `ItemDaast` | 1:N | `ItemDaastUrl`, `ItemDaastInline` |
| `AdCPAsyncResponseDataCompactTaskSubmitted` | **1:1 RENAME** | `AdCPAsyncResponseDataSubmitted` — same bases, same module, not a distribution; the collision speller shortened it once its claimants moved |
| `PackageFormatSnapshotDisplayTag` | **1:1 RENAME** | `DisplayTag` — same bases; shortened once `AssetVariantDisplayTag` stopped claiming the word |

**The two 1:1 renames are the churn class `CLAUDE.md` warns about** — §4's collision speller
reacting to a changed claimant set, not a subject moving. Both are mapping rows and neither is a
decision about a public spelling.

**NOT CLAIMED: no adapter-table row is written.** `survey/adapter_surface.py`,
`survey/emit_legacy_names.py` and `src/adcp/types/compat.py` are outside this lane's write scope,
and they are only owed when the repair actually lands. The table above is the mapping those rows
would carry.

## 13. THE GATE, NOT WRITTEN

The clause that reads `other_children` and reddens when an arm onto a union root has 0 subclasses
is **not delivered**. It would be red on trunk today, which is correct and useless: the thing it
gates is the repair above, and the repair is blocked on the discriminator collision. Writing a gate
that fails for a cause nobody can fix yet reddens the suite without moving the cause. It is owed in
the same change as §10's discriminator repair, in `tests_emit/test_ref_branch_union.py`.

## 14. ARTIFACTS

| what | where |
|---|---|
| baseline, trunk harness, unchanged tree | `test-results/cause-a/trunk-before/verdicts.tsv` |
| with the flip, same harness | `test-results/cause-a/trunk-after/verdicts.tsv` |
| class-set delta, 17 lost / 44 gained / 0 rebased | `test-results/cause-a/delta.txt` |
| per-pair grade delta, both directions | `test-results/cause-a/grade-delta.txt` |
| the 44 products against their target branch's title | `test-results/cause-a/gained-titles.txt` |
| the two reverted source files, as they stood working | `test-results/cause-a/{union,names}.py.fixed` |

---

# THE DISCRIMINATOR REPAIR: GATE APPLIED, 1 OF 3 FAILED, REVERTED

**Measured on trunk `da50e93d1`, in the one authorised full-bundle emission and grade.** The
baseline is this document's own `test-results/cause-a/BASELINE-verdicts.tsv` — *"2641 graded
pairs: 2627 pass, 14 not pass"*.

## 15. The repair was §4's DISTINCT clause applied one step later

`lower.union.discriminator` already states and implements DISTINCT — *"the branches' values for it
are pairwise different. Two branches pinning one property to one value are not told apart by it,
and pydantic refuses such a union at class-build time rather than at validation"*. It was never
wrong. It is derived over `planned`, the branches **the document writes**, because §4 requires that
ordering: *"Distributing first would re-derive dispatch over classes the document does not state
and move a declaration no document changed."*

**So the derivation was right and its result stopped being true one step later.** Distribution
replaces one branch with several CLASSES, and the key is a total function on the branches, not on
the classes. One guard after `_distributing`, in `lower_union`:

```python
if on and any(len(_branch_classes(plan, distributed)) > 1 for plan in planned):
    on = ""
```

Placed after the separability derivation on purpose, so §4's *"a union that distributes keeps
whatever separability declaration its own branch list earned"* still holds. It is not a second
dispatch decision: `discriminator`'s own docstring says an empty answer *"is a question handed on
rather than a refusal"*, and §4's third source — `_BRANCH_PRESENCE` / `Discriminator(callable)`,
*"a total function from the mapping's key set to a branch name, computed BEFORE any branch is
tried"* — is the slot it falls into.

**Verified on one document before spending the grade**, which is why the full run was worth it:

```
AssetVariant._BRANCH_DISCRIMINATOR = ''        (was 'asset_type')
branches: 25                                   (21 document branches -> 25 classes)
{"asset_type":"vast","delivery_type":"url",…}  -> AssetVariantVastUrl   isinstance(AssetVariant)=True
{"asset_type":"image","url":…,"width":1,…}     -> AssetVariantImage     (the regression's own counterexample)
```

The `TypeError: Value 'vast' for discriminator 'asset_type' mapped to multiple choices` is gone and
obligations 1–3 hold at the products.

## 16. THE GATE

| | baseline | with the repair | gate | |
|---|---|---|---|---|
| graded pairs | 2,641 | 2,670 | — | |
| **not passing** | **14** | **9** | ≤ 14 | **PASS** |
| **new NARROWINGS** | — | **1** | zero | **FAIL** |
| **the 6 cause-A pairs clear** | — | **5 of 6** | all 6 | **FAIL** |
| `undeclared` fail | 9 | **3** | — | the 3 are cause B, untouched |
| `accepts` fail | 0 | 1 | — | |
| `admits` fail | 3 | 4 | — | |

Red now, in full — **9 pairs, and 8 of them were already red**: the three `compliance/` and
`core/` narrowings, two `widening=fail:unproved_widening`, and cause B's three
`get-reporting-status-response` rows. **Every one of the 19 newly-red pairs from the first attempt
is gone, including all 13 narrowings.**

The ninth is the single failure:

```
core/async-response-data.json#/anyOf/32   GetCreativeFeaturesResponseCompleted
  accepts=fail:model_refused_valid   admits=fail:model_refused_admitted
  counterexample {"results": [], "status": "completed"}; narrower than its document
  [too_short at ('results',)]; the class refused it with "results: List should have at
  least 1 item"; the document admits {"results": [], "status": "completed"}
```

**It reads like a grading-screen gap rather than a real narrowing, and the evidence is in the same
artifact**: three products are stamped at `#/anyOf/32`, and the other two carry the note
*"screened against the distributed node"* and pass. The first does not and is graded against the
arm's node — the whole document root, which admits `results: []` — while the class carries the
`minItems: 1` its target branch `Completed` states. So the product is being asked about an accepted
set that is not its own. **Unverified**, because confirming it needs a second grade and the budget
forbids one; the screen lives in `codegen/harness.py`, which this lane may not touch.

## 17. AND THE `__all__` GATE FAILS AT IMPORT, WHICH IS THE SECOND MEASUREMENT

Not the `BOUND` count — *"does any live `__all__` name a word that raises"*:

| | before | after the repair |
|---|---|---|
| `adcp.__all__` | 745 names, 0 raise | 745 names, 0 raise |
| `adcp.types.__all__` | 4,589 names, 0 raise | **ImportError — the module does not import at all** |

```
src/adcp/types/legacy_names.py:802: from adcp.types._schemas.core.assets.asset_union
    import AssetVariantDisplayTag as Location5
ImportError: cannot import name 'AssetVariantDisplayTag'
```

**2 of the 17 lost words are bound by the generated alias layer, under 4 upstream spellings** —
`AssetVariantDisplayTag` as `Location5` and `MacroDeclaration5`, `AssetVariantVast` as `Location4`
and `MacroDeclaration4`. The other 15 are not bound by it. So the §12 mapping table is not
bookkeeping: without it the public surface does not import, and this is the measurement that says
so rather than a count that cannot see it.

**Regenerating it is OUT OF THIS LANE'S WRITE SCOPE.** `src/adcp/types/legacy_names.py` is written
by `survey/emit_legacy_names.py` from `survey/adapter-surface-9.6.1.tsv`, and the three-phase join
is `survey/adapter_surface.py` — none of them in scope, and the scope grant covered
`docs/plan/rebuild-plan.md` only. The repair cannot land in one lane as scoped.

## 18. REVERTED, AND §4 IS AGAIN LEFT STANDING

`codegen/lower/` and `src/adcp/types/` are restored to `da50e93d1`;
`adcp.types.__all__` is 4,589 names / 0 raise again. Not landed, so not written:

* §4's bold condition — the code implements it again, so rewriting the plan would be the
  contradiction the edit exists to prevent. Unchanged for the third time, on purpose.
* the `other_children` gate in `tests_emit/test_ref_branch_union.py` — it would redden for a cause
  that is three steps from landing.
* the 13 imperfect names — the candidate-order and `_distinguishing` fix is IN the gated run above
  and measured good (`CreateMediaBuyResponseSuccess`, `MediaBuyCommitmentResponseCompleted`
  preserved), but it ships with the distribution or not at all.
* the adapter rows — out of scope, see §17.

**What the next pass needs, in order, and none of it is a new decision:**

1. the `#/anyOf/32` screen — is a distributed product graded against its own node or the arm's?
   `codegen/harness.py`, and the artifact already names the two products that ARE screened.
2. the adapter-surface regeneration for the 17, which needs `survey/adapter_surface.py` and
   `survey/emit_legacy_names.py` in scope.
3. then the three gates again, in one run.

The repair itself is sound and measured: **14 → 9 not passing, 19 newly-red pairs reduced to 1, and
all 13 narrowings of the first attempt gone.** It failed the gate by one pair and one import.

| artifact | where |
|---|---|
| baseline, trunk harness, unchanged tree | `test-results/cause-a/BASELINE-verdicts.tsv` |
| the gated run's own verdicts, 2,670 rows | `test-results/cause-a/GATED-verdicts.tsv` |
| the three source files as they stood passing 1 of 3 | `test-results/cause-a/{union,names}.py.gated` |

---

# THE `#/anyOf/32` PAIR IS A SYMBOL COLLISION, NOT A NARROWING AND NOT THE SCREEN

**Measured on trunk `92b28d8f1`, with the gated sources restored and ONE single-document scratch
emission. The authorised full-bundle run was NOT spent**, because the diagnosis below says it would
fail the same way and the fix is one file outside scope.

## 19. The screen is correct and it is not involved

Read before touching, as instructed. The screen is `harness._distributed_branch`, and
`rep.screen = "distributed"` is the note. It walks the MRO for a cross-document base whose pointer
resolves INSIDE the pair's node, declines on two candidates, and substitutes the narrowed branch.

Simulated at the failing pair over all three of `GetCreativeFeaturesResponse`'s branches:

```
Completed                             #/oneOf/0  -> resolves in the arm's node   1 candidate => SCREEN
GetCreativeFeaturesError              #/oneOf/1  -> resolves                     1 candidate => SCREEN
GetCreativeFeaturesResponseSubmitted  #/oneOf/2  -> resolves                     1 candidate => SCREEN
```

All three screen. **There is no reader gap here**, and the screen was never the cause — because the
narrowed branch admits the counterexample anyway:

```
arm   core/async-response-data.json#/anyOf/32            admits {"results": [], "status": "completed"}   violated_at []
branch                            …/oneOf/0 (narrowed)   admits the same                                 violated_at []
creative/get-creative-features-response.json#/oneOf/0    admits the same                                 violated_at []
```

Screened or not, the document admits `results: []` at every reading of it. So the question is only
ever "why does the class refuse", and §2's hard line is not reached by the screen either way.

## 20. The class is NOT genuinely narrower — the product has the WRONG BASE

The owner's standing instruction was to say so and stop if the class were genuinely narrower. **It
is not**, and the evidence is one line:

```
Completed.model_validate({"results": [], "status": "completed"})      -> ADMITS
creative/get-creative-features-response.json#/oneOf/0  Completed      -> accepts=pass admits=pass   (baseline)
AdCPAsyncResponseData.model_fields                                    -> []   (declares nothing)
Completed.model_fields['results']                                     -> list[CreativeFeatureResult], NO minItems
```

The target branch admits it, passes its own pair, and carries no `minItems`; the union base declares
no fields; and the emitted product declares nothing of its own —

```python
class GetCreativeFeaturesResponseCompleted(AdCPAsyncResponseData, Completed):
    model_config = ConfigDict(extra='allow')
    __adcp_schema__: ClassVar[SchemaRef] = SchemaRef(document='core/async-response-data.json', pointer='#/anyOf/32')
```

— and yet it refuses. The MRO says why:

```
MRO:     [GetCreativeFeaturesResponseCompleted, AdCPAsyncResponseData, Completed,
          RefineProposalsResponse, BranchDispatchMixin, AdCPBaseModel]
results: list[_schemas.media_buy.refine_proposals_response.ResultsItem] | MinLen(min_length=1)
import:  from ..media_buy.refine_proposals_response import Completed, RefineProposalsResponseSubmitted
```

**`Completed` in that MRO is `media_buy/refine_proposals_response.Completed`, a different
document's class.** Two distributing arms land in one module — `#/anyOf/7` over
`refine-proposals-response.json` and `#/anyOf/32` over `get-creative-features-response.json` — and
**both targets' success branches derive the same name `Completed`**, because both are untitled at
`#/oneOf/0` and both are named from the `status: "completed"` `const` they pin. `CLAUDE.md` records
that derivation for this very document: *"`GetCreativeFeaturesResponseSuccess` became `...Completed`
because `creative/get-creative-features-response.json#/oneOf/0` states no `title`."*

`compiler.Module.importing` then binds the name with no collision check at all:

```python
def importing(self, symbol: str, where: Importable) -> str:
    self.imports.add((where.module, symbol))
    self.imported[symbol] = where.document      # <-- silently REBOUND to another document
    return symbol
```

`imported[symbol]` is overwritten and one `from … import Completed` line survives, so the second
product inherits the first's base. **Blast radius 1**: every other arm in the module has a base
document matching its own target; only `#/anyOf/32` points at another subject's document.

So the chain is: untitled node → `const`-derived name → two documents derive one symbol → one
module imports both → `importing` rebinds → the product subclasses the wrong document's class →
it inherits a `minItems: 1` its own document never states → `admits=fail:model_refused_admitted`.
A narrowing in the ARTIFACT, with no narrowing anywhere in the decision.

## 21. THE REPAIR IS ONE FILE OUTSIDE SCOPE, AND THE RUN WAS NOT SPENT

`Module.importing` must not silently rebind: it has to return a DISAMBIGUATED local name when the
symbol is already bound to a different document, and the call sites are already written for it —
`importing` returns the symbol and `_declare_products` uses the return value as the base's
`ir.TypeRef`. So the change is localised to the one function plus the renderer's `import X as Y`,
and **`codegen/compiler.py` is not in this lane's write scope** (the grant covered
`codegen/harness.py`, `survey/adapter_surface.py`, `survey/emit_legacy_names.py` and the generated
alias modules — all of which turned out not to be where the defect is).

Two in-scope alternatives were considered and both are worse:

* **refuse in `_declare_products`** where `mod.imported[symbol]` names another document — honest,
  but a `Refusal` there refuses `core/async-response-data.json` whole and loses 44 pairs;
* **patch the document to state a title** at `creative/get-creative-features-response.json#/oneOf/0`
  so the name stops colliding — this is `CLAUDE.md`'s *"A MISSING TITLE IS PATCHED"* and it WOULD
  fix this instance. It is declined as the headline repair because the collision is in the import
  machinery and a patch hides it: the next two documents to derive one symbol fail the same way
  silently. It is the right follow-up once `importing` refuses, not instead of it.

**The authorised full-bundle emission and grade is UNSPENT.** The gate would fail at
`admits`/`accepts` on this one pair exactly as before, and spending it to re-measure a diagnosed
cause is the thing the budget note forbids.

| gate | status without the import fix |
|---|---|
| not-passing ≤ 14 | would pass — 9 |
| zero new narrowings | **would fail — 1, and it is an artifact of the wrong base** |
| all six cause-A pairs clear | **would fail — 5 of 6** |
| `adcp.__all__` / `adcp.types.__all__` import, 0 raising | **would fail** — `legacy_names.py:802` still needs the 17 adapter rows |

## 22. WHAT IS OWED, UNCHANGED IN ORDER

1. `compiler.Module.importing` refuses or aliases a symbol already bound to another document
   — **needs `codegen/compiler.py` in scope.**
2. the adapter rows for the 17, which `survey/adapter_surface.py` and
   `survey/emit_legacy_names.py` are now in scope for and which §12 already tabulates.
3. one run, four gates.
4. then §4's bold condition, the `other_children` gate and the 13 name fixes, in that commit.

`codegen/lower/` and `src/adcp/types/` are at `92b28d8f1`; `adcp.__all__` is 745 / 0 raise and
`adcp.types.__all__` 4,589 / 0 raise.

| artifact | where |
|---|---|
| the product with the wrong base, emitted | `test-results/cause-a/probe32/_schemas/core/async_response_data.py:626` |
| the gated sources, still passing 1 of 3 | `test-results/cause-a/{union,names}.py.gated` |
| baseline and gated verdicts | `test-results/cause-a/{BASELINE,GATED}-verdicts.tsv` |

---

# §23. THE COLLISION IS THREE LINKS, NOT ONE — §20's DIAGNOSIS WAS WRONG

**Measured on trunk `caccb9e98` with three single-document scratch emissions. The authorised
full-bundle run is STILL UNSPENT.**

**§20 of this document named `compiler.Module.importing` as the cause and that was wrong.** It is
the first of three links and on its own it changes nothing. Corrected, with the evidence for each:

## Link 1 — `Module.importing` rebinds silently. TRUE, and fixed, and insufficient.

`compiler.py:1537` was `self.imported[symbol] = where.document` with no check. A guard was added
that aliases on collision — `_<symbol>_<declaring module>`, a function of the symbol and the
declarer alone, leading underscore because §4 derives no public name starting with one.

**Measured: it fired, and alone it moved nothing.** A single-document emission of
`core/async-response-data.json` before and after:

```
import entries   6,755 -> 6,754      modules whose import table moved: 1
ALIASED bindings reaching a class:   0
both products still spelled:  class …Completed(AdCPAsyncResponseData, Completed)
```

## Link 2 — `_declare_products` DISCARDED the return value

```python
mod.importing(product.symbol, product.where)        # return value thrown away
...
bases=(ir.TypeRef(pointer, local=True), ir.TypeRef(product.symbol, local=True))
```

`importing` returns the spelling the module binds the symbol under. This call site used it for the
side effect and spelled the base from `product.symbol`, so a disambiguation could be minted into
`Module.imports` and **never reach the class**. The grant note for this round said all 13
`.importing(` call sites already consume the return value; that is true of twelve and **false at
this one**, which is the only one that matters.

Fixed by capturing it. **Measured: the alias now reaches the base.**

```
class GetCreativeFeaturesResponseCompleted(AdCPAsyncResponseData, _Completed_get_creative_features_response)
class RefineProposalsResponseCompleted(AdCPAsyncResponseData, Completed)
```

## Link 3 — THE RENDERER DROPS THE IMPORT, and this is the blocker

The emitted module above has **no import for the alias** and would raise `NameError`. The cause is
`render.py:2141`, stated in the renderer's own docstring:

> **"An import the body does not NAME is dropped here"**

`imports` is `set[tuple[str, str]]` — `(module, name)` — so smuggling `"Completed as _alias"` in as
the *name* makes one opaque string that the body never spells, and the filter drops it. The body
names `_Completed_get_creative_features_response`; the import entry says
`Completed as _Completed_get_creative_features_response`; they are not equal and the import goes.

**The renderer already has the right channel and it is not `imports`.** `_import_section(named,
body, aliased)` takes `reexports` as `tuple[str, str] | tuple[str, str, str]` — `(module, symbol,
alias)` — and `render.py:2361` selects them with `aliased = [one for one in imports if len(one) == 3]`,
with `render.py:2364` adding `one[2] for one in aliased` to the names the body is allowed to
promise. So a three-tuple is already understood end to end; what no module carries is a way to PUT
one there, because `Module.imports` is typed to two-tuples and `emit` passes it through as such.

**So the repair is: widen `Module.imports` to admit the three-tuple and let `emit` pass it to the
renderer unchanged.** `compiler.py` and `emit.py` are both in scope. `render.py` is **not** — and
reading it says it needs no change, which is the one claim here I could not verify by running,
because verifying it means emitting, and emitting the alias without the import is the `NameError`
above.

## §24. WHY THE RUN IS UNSPENT FOR THE THIRD TIME

The gate would fail worse than before, not better: a module that raises `NameError` on import takes
`adcp.types.__all__` down, so gate 4 fails on the emission and not merely on the 17 adapter rows.
Spending the authorised run to watch that happen is what the budget note forbids.

| gate | with links 1 and 2 only |
|---|---|
| not-passing ≤ 14 | **unmeasurable** — `core/async_response_data.py` does not import |
| zero new narrowings | unmeasurable |
| six cause-A pairs clear | unmeasurable |
| both `__all__` import, 0 raising | **would fail at link 3, before the adapter rows matter** |

**Nothing is claimed about the 17 adapter rows this round.** They are still owed and their files are
in scope; they were not started because link 3 blocks the emission they would describe, and writing
alias rows against a tree that cannot be emitted would be the circular verdict `CLAUDE.md` warns
about — *"a verdict whose evidence is the generated artifact survives until the next regeneration,
and then fails as something else."*

`codegen/` and `src/adcp/types/` are at `caccb9e98`; `adcp.__all__` 745 / 0 raise,
`adcp.types.__all__` 4,589 / 0 raise.

## §25. WHAT IS OWED, WITH THE ORDER UNCHANGED AND LINK 3 INSERTED

1. **`Module.imports` admits `(module, symbol, alias)`** and `emit` passes it through — `compiler.py`
   and `emit.py`, both in scope. The renderer's `aliased`/`promised` reading at `render.py:2361-2364`
   already handles it.
2. links 1 and 2 are done and preserved at `test-results/cause-a/{compiler,union}.py.partial`.
3. the 17 adapter rows, §12's table.
4. one run, four gates.
5. then §4's condition, the `other_children` gate, the 13 name fixes.

| artifact | where |
|---|---|
| link 1 alone — alias minted, nothing moved | `test-results/cause-a/probe33/_schemas/core/async_response_data.py` |
| links 1+2 — alias reaches the base, import missing | `test-results/cause-a/probe34/_schemas/core/async_response_data.py:622` |
| the wrong-base original | `test-results/cause-a/probe32/_schemas/core/async_response_data.py:626` |
| links 1 and 2, as they stand working | `test-results/cause-a/{compiler,union}.py.partial` |

---

# §26. GATES 1–3 PASS, THE 17 ROWS LAND, AND GATE 4 FAILS ON A SECOND DISTINCT CAUSE

**The authorised full-bundle emission and grade was spent on trunk `4de5ca258`, once.** Links 1–3
and the adapter pipeline's three phases all ran.

## Links 1–3, complete

| link | file | what it was |
|---|---|---|
| 1 | `compiler.Module.importing` | rebound a symbol already bound to another document. Now aliases: `_<symbol>_<declaring module>`, a function of the symbol and declarer alone, leading underscore because §4 derives no public name starting with one |
| 2 | `lower.union._declare_products` | discarded `importing`'s return value and spelled the base from `product.symbol` |
| 3 | `render.module` | passed `imports` positionally to `_import_section`, whose FIRST parameter is two-tuples only — so a three-tuple reached `render.py:2141`'s usage filter as one opaque name the body never spells and the import was dropped. `envelopes_module` already made the split; `module` now does too |
| 3b | `lower.names.assign` ×2 | `{symbol for _, symbol in mod.imports}` — two readers that unpack two values. Now `{one[-1] for one in mod.imports}`: a three-tuple's occupied local name is its ALIAS, which is the last element of both shapes |

Link 3b was not predicted by anyone and is why link 3 alone still raised: `ValueError: too many
values to unpack (expected 2)`. Verified at `test-results/cause-a/probe36`:

```
from ..creative.get_creative_features_response import Completed as _Completed_get_creative_features_response
class GetCreativeFeaturesResponseCompleted(AdCPAsyncResponseData, _Completed_get_creative_features_response)

GetCreativeFeaturesResponseCompleted   results: list[CreativeFeatureResult]          -> ADMITS {"results": [], …}
RefineProposalsResponseCompleted       results: list[ResultsItem] | MinLen(min_length=1)  -> refuses, correctly, for ITS document
alias leaked into __all__: False
```

## Gates 1–3

| gate | baseline | after | |
|---|---|---|---|
| not-passing ≤ 14 | 14 | **8** | **PASS** |
| zero new narrowings | `admits` 3 fail | `admits` 3 fail, `accepts` 0 fail | **PASS** |
| six cause-A pairs clear | 6 red | **6 of 6 clear**, 3 classes at each | **PASS** |

`undeclared` 9 → 3, and the 3 are cause B's `get-reporting-status-response` rows, untouched by
design. All 8 still red were already red. 9+2+3 = 14 and 3+2+3 = 8, so the arithmetic closes.

## The 17 adapter rows, as TRANSITIONS

All three phases ran — phase 1 from `4ed0bce87`, no wheel. **The surface GREW, which is the
direction the one-line invocation's measured failure goes the other way.**

```
TRANSITIONS                                                      rows 9,754 -> 9,759
  DOCUMENT-NO-WORD-NO-IDENTITY -> BOUND                   12
  BOUND-WITHOUT-A-KEY          -> BOUND                    4
  <absent>                     -> NO-DOCUMENT-NO-SUBJECT   4
  <absent>                     -> NOT-A-TYPE               1

TOTALS, which name no row:  BOUND 8,205 -> 8,221   BOUND-WITHOUT-A-KEY 457 -> 453
                            DOCUMENT-NO-WORD-NO-IDENTITY 693 -> 681   NO-DOCUMENT-NO-SUBJECT 113 -> 117
```

The 16 words that became `BOUND` are upstream spellings now reaching the distributed products, and
**all 17 lost words are gone from the table** — 0 mentions each, so no row targets a class that no
longer exists. `legacy_names.py` regenerated from it: 3,280 distinct targets, 172 taking several of
their names. **`AssetVariantDisplayTag` no longer raises.** The word gate 4 failed on is fixed.

## §27. GATE 4 FAILS ON SOMETHING NEW, AND IT IS THE FACADE — NAMED, NOT FIXED

```
adcp.__all__          745 names /  50 raise   — ONE message: ImportError: cannot import name
                                                 'unwrap_enum_value' from 'adcp.types'
adcp.types.__all__  4,616 names /  47 raise   — 47 DISTINCT: AttributeError: module 'adcp.types'
                                                 has no attribute 'AdCPBaseModel'; the generated
                                                 surface is adcp.types.<domain>
```

The 47 are MACHINERY names, with no relation to unions: `AdCPBaseModel`, `AdCPRootModel`,
`AdcpRequest`, `AdcpResponse`, `CONSTRAINT_KEYWORDS`, `unwrap_enum_value`, `Capabilities`, `Code`,
`AgeRestriction`. The 50 are one name counted once per entry point, because the facade realises
eagerly on first attribute access.

**`python -m codegen --package src/adcp/types` REPLACED the facade: `src/adcp/types/__init__.py`
went from 4,149 lines to 240** (`git diff --stat`: 240 insertions, 3,909 deletions), and the
regenerated routing no longer serves 47 names its own `__all__` advertises.

**The attribution is clean, and it is one command**:

| facade in place | `adcp.__all__` | `adcp.types.__all__` |
|---|---|---|
| trunk's (committed) | 745 / **0** | 4,589 / **0** |
| trunk's, over the NEW tree | 745 / **0** | 4,589 / **17** — and the 17 are exactly the 17 lost words |
| the GENERATED one, over the new tree | 745 / 50 | 4,616 / **47** |

So **both facades are wrong, differently, and neither failure is cause A's**:

* trunk's `__init__.py` hard-codes a 4,589-name `__all__`, so it is stale by construction the
  moment any emitted name moves — it advertises the 17 old words whatever the tree holds;
* the generated one is RIGHT about the 17 (its 4,616 no longer lists them, so the adapter work
  landed) and drops the routing for 47 machinery names.

**This is a defect in the regeneration path and not in this work.** The 47 are hand-written
machinery with no union in them, and the command that drops them is the documented whole-bundle
invocation from `docs/plan/the-regeneration-blockage.md` — the case `--package` exists for. Whether
it also fires on an unmodified trunk is **UNVERIFIED**: confirming it costs a second whole-bundle
`--package` run, which the budget forbids and which this document will not guess at. `codegen/facade.py`
is the writer and is in scope; `scripts/regenerate_facade.py` can rebuild the facade alone, without
an emission or a grade.

**Named and not fixed, per the standing instruction.** Reverted: `codegen/`, `src/` and `survey/`
are at `4de5ca258`, and `adcp.__all__` is 745 / 0 raise with `adcp.types.__all__` 4,589 / 0 raise.

**NOT CLAIMED:** §4's bold condition is still not rewritten, the `other_children` gate is still not
written, and the 13 name fixes are in the reverted state only — all three were conditional on four
green gates and there are three.

## §28. WHAT IS OWED

1. **`codegen/facade.py` must route every name its `__all__` advertises** — the 47 machinery names.
   In scope, and `scripts/regenerate_facade.py` verifies it without an emission.
2. then re-take gate 4 alone against the preserved tree; gates 1–3 are already measured green and
   the rows are already written, so nothing needs re-grading.
3. then the landing commit: §4's condition, the `other_children` gate, the 13 name fixes.

| artifact | where |
|---|---|
| the PASSING verdicts, 2,670 rows / 8 not pass | `test-results/cause-a/landed/verdicts-PASSING.tsv` |
| the regenerated table, and the before snapshot | `test-results/cause-a/landed/table-AFTER.tsv`, `test-results/cause-a/adapter/table-BEFORE.tsv` |
| the four green sources | `test-results/cause-a/landed/*.green` |
| the regenerated alias layer | `test-results/cause-a/landed/{legacy_names,aliases,_adapter}.py` |
| the generated facade that drops the 47 | `test-results/cause-a/facade-generated.py` |
| links 1–3 verified at a single document | `test-results/cause-a/probe36/` |

---

# §29. LANDED — FOUR GREEN GATES, AND THE 47 WERE MY MISSING STEP

**On trunk `49d09867b`. One emission over all 1,059 documents, no additional grade requested.**

## The 47 were not a generator defect. They were step 4, which I had not run.

The owner measured `scripts/regenerate_facade.py` idempotent on unmodified trunk — byte-identical,
21,887 lines, 5,195 words to 1,053 modules, nothing dropped. The cause is in the script's own
docstring: *"a run naming fewer than every document leaves a short `_flat` behind and writes a
short `__all__` from it. Run this after `survey/adapter_surface.py --write`."* **I never ran it.**
Gate 4 was measured on the facade as `python -m codegen --package` left it — 18,170 lines against
trunk's 21,887 — and `regenerate_facade.py` takes it to 21,953 with every name routed.

**AND MY "4,149 lines" WAS A MISREAD OF A DIFF STAT.** `git diff --stat` reported *3,909 deletions
/ 240 insertions*, which is lines TOUCHED on a 21,887-line file, and I quoted it as the file's
length. That is `CLAUDE.md`'s derived-column failure in its plainest form, and the owner's 21,887
stands against it.

**The population was never short on either run.** `_flat.py` came out at **8,847 lines against
trunk's 8,790** — longer, not shorter — and both runs logged `1059 named`. So the short-`_flat`
path is named here as the hazard the script warns about and **not** as what happened.

## The four gates

| gate | baseline | result | |
|---|---|---|---|
| not-passing ≤ 14 | 14 | **8** | **PASS** |
| zero new narrowings | `admits` 3 fail | `admits` 3 fail, `accepts` 0 fail | **PASS** |
| all six cause-A pairs clear | 6 red | **6 of 6**, three classes at each | **PASS** |
| both `__all__` import, 0 raising | 745/0, 4,589/0 | **745 / 0 and 4,616 / 0** | **PASS** |

`undeclared` 9 → 3, the 3 being cause B's rows, untouched by design. All 8 still red were already
red. The second run reproduced the first's verdicts exactly, so gates 1–3 are measured twice.

## The pipeline, in the order that works

```
1  the four sources                      compiler.py, render.py, lower/union.py, lower/names.py
2  python -m codegen --tree … --package … $(1,059 documents)      -> _flat 8,847 lines
3  survey/adapter_surface.py --dump-ours ; --ours … --upstream … --write
   python -m survey emit_legacy_names                             -> byte-identical to the preserved run
4  scripts/regenerate_facade.py           NOT `codegen --package`  -> 21,953 lines, 5,217 words routed
5  gate 4 alone
```

Step 3's re-join reproduced the preserved table with **0 verdict transitions** over 9,759 rows, and
`legacy_names.py` came out byte-identical — so the alias layer is reproducible and not a one-off.

## The 17 rows, as transitions against trunk

```
  DOCUMENT-NO-WORD-NO-IDENTITY -> BOUND                   12
  BOUND-WITHOUT-A-KEY          -> BOUND                    4
  <absent>                     -> NO-DOCUMENT-NO-SUBJECT   4
  <absent>                     -> NOT-A-TYPE               1          rows 9,754 -> 9,759
```

16 upstream spellings now reach the distributed products; all 17 lost words have 0 mentions, so no
row targets a class that no longer exists.

## The gate that was owed, and its refutation

`tests_emit/test_ref_branch_union.py::test_no_ref_arm_takes_a_union_root_as_a_base_and_declares_no_branches`
asks every emitted class whether it composes a base that declares `_branch_models` while declaring
none itself. It reads the CLASSES and not the census, and it asserts the SHAPE and not a count —
`CLAUDE.md`'s reason: a total cannot see one row leaving as another arrives.

**Refuted before being trusted**: over a tree emitted before the condition moved it names **13
offenders** (13 and not 15 only because that tree covered two documents and their closure). Green
on the repaired tree in 5.4 s.

## What is NOT claimed

* **Cause B is untouched.** The three `get-reporting-status-response` rows are still
  `undeclared=fail` and still need a rule beside `RequiredGroups`/`ForbiddenGroups`, because a
  branch cannot stop inheriting its base without breaking obligation 3. Separate task.
* **13 of the 44 product names remain imperfect** — six are the speller's documented depth-1 rule
  (`MultiSuccess`, `Estimate`, `Single`, `Batch`, `Variant`, `VariantSuccess`, the same rule that
  gives the pre-existing `Brief` and `Card`), six fall to the required set as `…StatusTaskId`
  because the title candidate's chain is occupied by the target branch's own emitted symbol, and one
  (`SubmittedSubmitted`) is a genuine doubled word. None is a blocker and none needs a document patch.
* **No second grade was requested or spent.** The emission command grades unconditionally, so the
  figures above are that run's own output rather than an extra pass.

---

# §30. THE ONE NEW RED CLAUSE IS NEITHER A WIDENING NOR A STALE PIN

**Measured on trunk `8a91e7fd4` by node id. No emission and no grade.**

`tests_emit/test_union_dispatch.py::test_a_union_refusal_names_the_position_it_refuses_at`.

## It is not the failure it was reported as

The handover quoted:

```
assert not jsonschema.Draft7Validator(node).is_valid(payload)
with pytest.raises(ValidationError):
E Failed: DID NOT RAISE ValidationError
```

**That is not this clause's assertion.** The one that fires is `assert nameless == {}` at
`test_union_dispatch.py`, and every entry carries the message the clause writes for exactly one
outcome:

```
refused and named the WRONG position: fault at ('content',),
reported [('asset_type',), (), (), ('asset_type',), …]
```

`DID NOT RAISE` belongs to a different clause — `test_the_submitted_arm_requires_what_its_target_requires`
is one of the three the handover itself classes as already red.

## The refusal still happens, which is the question that had to be answered first

```
AssetVariant._BRANCH_DISCRIMINATOR = ''     branches = 25
payload {"asset_type": "text", "content": 12345}
  the DOCUMENT admits it?   False
  the CLASS admits it?      False -- it REFUSES, with 13 errors
  distinct locs reported:   [(), ('asset_type',), ('height',), ('url',), ('width',)]
```

**So it is not a widening**, and `widening 184/2` / `undeclared 2573/3` being unchanged is the
grade being correct rather than blind — nothing widened, so there was nothing for it to see. §2 is
not engaged and no declaration is owed.

**And it is not a stale pin.** The clause's requirement is reading 3's and is unchanged: *"a union
that refuses a payload says WHERE"*, because `Error.field` is a wire fact derived from the pydantic
`loc`. The clause is right, it is catching something real, and relaxing it would be the allowlist
§8 warns about.

## It is a third thing: the refusal's POSITION regressed, at one base

The fault is at `('content',)`. None of `[(), ('asset_type',), ('height',), ('url',), ('width',)]`
is `('content',)` or an ancestor of it, so a caller is sent to a field that is not wrong — which
the clause's own docstring calls *"WORSE than reporting none"*.

**The cause is §29's discriminator guard, and it is confined to one base.** 13 nameless entries,
all of them `adcp.types._schemas.core.assets.asset_union.AssetVariant` — `AssetVariantText`,
`AssetVariantHtml`, `AssetVariantCss`, `AssetVariantCatalog`, `AssetVariantJavascript`,
`AssetVariantWebhook` and seven more. No other base of the tree appears.

With `asset_type` as the key, a payload went straight to `AssetVariantText` and the refusal was
that one class's, naming `('content',)`. With the key dropped to `''`, dispatch is structural: all
25 branches are tried and every arm's objection is aggregated, so the reported set is the union of
21 unrelated complaints. **The guard traded a correct refusal POSITION for a correct refusal, at
the one union where distribution makes two products share a tag value.**

## The repair is a shape change and it needs an emission

The guard drops the key for the WHOLE union when ANY branch distributes. Narrowing it does not
help: `AssetVariant`'s products genuinely collide on `asset_type` — two pin `vast`, three
`display_tag`, two `daast` — so the key cannot map a tag to one class while the products are
siblings in one flat branch list.

**What keeps both facts is the two-level shape**: the colliding arm stays a class and takes the
target's branches as ITS OWN children, so `AssetVariant` keeps `asset_type` (each tag reaching
exactly one class) and the inner base dispatches on `delivery_type`. That also satisfies §29's new
`other_children` gate, because such an arm DECLARES `_branch_models` and the gate's predicate is
"declares none itself". It is the shape §4's distribution was chosen over, and choosing it back at
the colliding arm only is a lowering change in `codegen/lower/union.py`.

**A lowering change cannot be verified by a node id.** It moves the emitted tree, so it needs one
emission to produce the tree the clause then reads — and the four gates would have to be re-taken
because the branch list of three unions changes. **Stated and not spent**, per the standing
instruction.

## Not re-pinned, and what stands

The clause stays red. It is one clause against: `undeclared` 9 → 3, the six cause-A pairs cleared,
nine latent arms made correct rather than lucky, not-passing 14 → 8, and the public surface at
745 / 0 and 4,616 / 0.

**Gate 5, taken on the two files this lane owns** — `tests_emit/test_union_dispatch.py` and
`tests_emit/test_ref_branch_union.py`, 3 m 09 s:

```
4 failed, 18 passed
  test_union_dispatch.py::test_the_submitted_arm_requires_what_its_target_requires          already red
  test_union_dispatch.py::test_a_union_refusal_names_the_position_it_refuses_at             THIS ONE
  test_ref_branch_union.py::test_a_ref_branch_root_with_no_derivable_dispatch_names_…index  already red
  test_ref_branch_union.py::test_the_nested_union_base_of_postal_area_imports_and_dispatches already red
```

Three of the four match the handover's own pre-landing attribution exactly, and the fifth gate
would indeed have caught the fourth before the commit.

---

# §31. 4qif: THE TWO-LEVEL SHAPE WORKS AND TWO CONSEQUENCES FAIL THE GATE

**One emission and one grade, spent on trunk `747681cde`. Reverted.** The shape itself is right —
verified at a single document BEFORE the run, which is why the run was worth taking — and two
consequences of it fail, both named and both small.

## The shape, verified at `core/assets/asset-union.json` before the emission

```
outer AssetVariant   _BRANCH_DISCRIMINATOR = 'asset_type'   21 branches, ONE PER ARM
arm   AssetVariantVast  _BRANCH_DISCRIMINATOR = 'delivery_type'
                        own _branch_models = [AssetVariantVastUrl, AssetVariantVastInline]
the other_children gate -- the arm declares its own branch list:  True

{"asset_type": "text", "content": 12345}   -> 1 error at ('text', 'content')      the FAULT's position
{"asset_type": "not_registered"}           -> exactly [('oneOf', ('asset_type',))]
{}                                         -> exactly [('oneOf', ('asset_type',))]
dispatch vast/url -> AssetVariantVastUrl,  isinstance holds vs the arm and the outer base
```

So both halves of gate 3's requirement are met **at the class level**: the fault's own position is
named, and the discriminator gets its ONE error back. The outer key survives because the arm is the
only class at its tag, which is what `_branch_classes` answering with the arm restores.

Four edits were needed, three of them not predicted:

| | |
|---|---|
| `_branch_classes` returns the ARM, not its products | the outer base dispatches to the arm |
| `declare_object(branches=…, discriminator=…, combinator=…)` at the arm | the inner dispatch, from `TargetBranches`' own facts |
| **`root_required=()` and not `None`** | `render._union_base_lines` returns nothing at all when `root_required is None` — that IS its gate for "union base or flat class". Without it the arm inherited `AssetVariant`'s own key and its 21 branches, and dispatch stopped at the arm |
| **a second `ir.UnionInstall`, for the arm** | `_union_base_lines` declares `_branch_models` EMPTY and an install fills it; the outer base's install is appended once per `lower_union` call |

And one more measured on the first probe: **`_declare_products` must be handed `base_shape` and not
the arm's own shape.** Handed the arm's, §2's restatement rule has to reconcile the target ROOT's
declaration of a key with its own BRANCH's, and `core/assets/asset-union.json` refused outright at
`/oneOf/3/oneOf/0/properties/macro_declarations` — *"neither match nor narrow"* — emitting 0
documents. The arm's fields reach the child through the MRO because the arm is its first base, so
the intersection only ever needed what the child does not inherit.

## The gates

| gate | baseline | result | |
|---|---|---|---|
| 1 not-passing ≤ 8 | 8 | **23** | **FAIL** |
| 2 zero new narrowings | `admits` 3, `accepts` 0 | `admits` **3**, `accepts` **0** | **PASS** |
| 3 position regression clears | — | fails, **differently** | **FAIL** |
| 4 both `__all__` import | 745/0, 4,616/0 | **745/0 and 4,616/0** | **PASS** |
| 5 node ids | — | taken, below | — |
| 6 snapshot diffed | — | not reached | — |

`undeclared` 3 → **18**; `widening` 2 and `admits` 3 unchanged. Pairs 2,670 → 2,687.

## Cause 1 — the arm's RELAXED requiredness is inherited by its children. 15 pairs.

**The arm passes. Cause A stays fixed.** `AdCPAsyncResponseDataUpdateMediaBuyResponse` reads
`undeclared=pass`, and so do `UpdateMediaBuyResponseSuccess` and `…Error`. One child of each arm
fails, and the note is exact:

```
UpdateMediaBuyResponseStatusTaskId
  undeclared widening on required: the class admitted {"status": "submitted"}
  which the document refuses on required
```

`_unrequired` is §4's fragment rule — *"a FRAGMENT reference states what the node at that pointer
states, never what its document's ROOT adds"* — and it relaxes the root-only required names **on the
arm**. The child declares no field of its own for `task_id`, so pydantic resolves it through the
MRO to the arm's relaxed one and the child admits a payload its own branch requires `task_id` for.
In the flat form the child's first base was `AdCPAsyncResponseData`, which declares no fields, so
there was nothing relaxed to inherit.

15 pairs over 8 arms of `core/async-response-data.json`: `#/anyOf/5` four children, `#/anyOf/7` and
`/9` two each, `#/anyOf/18`, `/22`, `/27`, `/28`, `/32`, `/34`, `/38` one each.

**The repair is at the child and not at the arm**: a key the product's own target branch REQUIRES
must be re-declared required on the product, because the arm is entitled to relax it and the child
is not. `_declare_products` already computes `base_shape.required | product.declares.required` for
the Shape; what it does not do is emit a field for a key only the branch requires.

## Cause 2 — the children are stamped at the ARM's pointer, so one node carries both. Gate 3.

Gate 3 does not fail on a wrong position any more. It fails on the clause's own non-vacuity
defence:

```
AssertionError: claimed by both names_one_branch and several_branch_classes_are_stamped_here:
  [('core/assets/asset-union.json', '#/oneOf/12'), …'#/oneOf/3'), …'#/oneOf/4'), …]
```

`_declare_products` stamps every product `held_at=plan.pointer`. That was right for the flat form —
no class was declared at the arm's pointer, so the products were the only claimants. **The
two-level shape declares the arm there too**, so `#/oneOf/3` is now reached as one branch of the
outer base and as three classes of the arm's, and `partitions` refuses a site in both cells.

**The repair is the stamp**: a child of an arm needs its OWN address, which
`composition.distributed_pointer` already computes as `<branch>/<combinator>/<index>` and which
`_declare_products` passes as `at` while stamping `held_at` over it. One argument.

## What this says about the shape

Neither cause is the shape being wrong. Both are places where the flat form's assumptions are
written into functions the two-level form reuses — *"no class is declared at a distributing
branch's own pointer"* is the sentence behind both, and it is false now. That sentence was in
`_branch_classes`' docstring and I corrected it there; it is also, unwritten, in `_declare_products`'
`held_at` and in the arm's inherited requiredness.

**Reverted**: `codegen/` and `src/adcp/types/` are at `747681cde`, 8 not passing, `adcp.__all__`
745 / 0 and `adcp.types.__all__` 4,616 / 0. The working two-level source is preserved at
`test-results/cause-a/4qif/union.py.twolevel` and the 23-failure grade at
`test-results/cause-a/4qif/verdicts-23.tsv`.

**NOT CLAIMED:** gate 6 was not reached, so the snapshot and the migration rows are untouched —
the 17 words would have RETURNED under this shape and ~44 child names arrived, which is a migration
delta in the opposite direction and is owed with the landing rather than before it. The `4qif`
clause stays red.

**A second emission is needed and I am not taking it.** Both repairs are one argument each and both
move the emitted tree, so they cannot be verified by a node id. That is the "not a second round
without telling me why", and this section is the why.
