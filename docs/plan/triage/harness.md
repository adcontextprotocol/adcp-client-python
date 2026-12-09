# Harness triage: the 21 not-passing pairs on `claude/t1-harness` (3.3 bundle)

Written 2026-12-09 at `7aaeb36a2` (`claude/t1-harness`, based on `claude/integrate-33`).
A diagnosis only. Nothing in the emitter, the harness, the tests or the bundle was changed
to produce it.

## What was green, and what the honest current figure is

The two must not be confused, because the pair COUNT moved at the same time as the pass
count. The committed `src/adcp/types/verdicts.tsv` header is the artifact for each row;
`git show <commit>:src/adcp/types/verdicts.tsv | head -2` reproduces it.

| commit | subject | graded pairs | pass | not pass |
|---|---|---|---|---|
| `52e151165` | the eveb lift | 2,670 | 2,670 | **0** |
| `eb363dfa8` | local `$ref` branch | 2,673 | 2,673 | **0** |
| `f09c12ae0` | the URL-carrier ruling | 2,689 | 2,687 | 2 |
| `d7541ba07` | examples as witness bases | 2,689 | 2,689 | **0** |
| `416859197` | a keyless union is still a parent | **2,697** | **2,697** | **0** |
| `3cd73427c` | **emit the 3.3 bundle** | **2,915** | 2,892 | **23** |
| `f2fb0e184` | the 3.3 derivation | 2,942 | 2,921 | 21 |
| `7aaeb36a2` | 11 phantom documents out | **2,918** | **2,897** | **21** |

So:

* **green was 2,697 of 2,697 at `416859197`, on bundle 3.2;**
* **the honest figure now is 2,897 of 2,918 on bundle 3.3 — 21 not passing, over 21
  distinct pairs and no more.**

The grade is **not** 2,897 of 2,918 with further hidden failures in other columns. The
header reads `widening 230/3/2685   undeclared 2757/4/157   admits 2898/4/16`, and every
one of those 11 failing cells sits on a row already counted among the 21:

| column | failing cells | which rows |
|---|---|---|
| `accepts` | 21 | all 21 |
| `widening` | 3 | 3 of the 16 `no_witness` rows |
| `undeclared` | 4 | the 4 `model_error` rows |
| `admits` | 4 | the same 4 `model_error` rows |

11 cells, 7 rows, 0 additional pairs. Produced by:

    awk -F'\t' 'NR>5 {bad=""; for(i=5;i<=10;i++) if ($i ~ /fail:/) bad=bad" "$i; \
      if (bad!="") print}' src/adcp/types/verdicts.tsv

artifact: `test-results/triage-harness/failing-rows.tsv` (21 rows).

What the other columns' **absent** counts mean is a separate and real coverage question,
and it is not a pass: `undeclared` has **157 absent** and `widening` **2,685 absent**. See
"the gate hole" below.

## Every not-passing pair

Classification key:

* **(a)** the grader cannot build a witness
* **(a′)** the grader builds a witness the document itself refuses
* **(b)** the class refuses what the document admits
* **(c)** the class admits what the document refuses
* **(d)** a declaration is missing
* **(e)** the document is new in 3.3 and the pair was never graded before

| # | document | pointer | class | column(s) failed | reason | which |
|---|---|---|---|---|---|---|
| 1 | `core/collection-property-delivery-metrics.json` | `#` | `CollectionPropertyDeliveryMetrics` | accepts | `no_witness` — pattern P1 | (a) |
| 2 | `core/creative-variant.json` | `#/allOf/1/properties/generation_context/properties/artifact` | `GenerationContextArtifact` | accepts | `no_witness` — pattern P1 | (a) |
| 3 | `core/identifier.json` | `#` | `Identifier` | accepts, **widening** | `no_witness` — pattern P1; widening `unproved_widening` for want of that witness | (a) |
| 4 | `core/installment-property-delivery-metrics.json` | `#` | `InstallmentPropertyDeliveryMetrics` | accepts | `no_witness` — pattern P1 | (a) |
| 5 | `core/placement-property-delivery-metrics.json` | `#` | `PlacementPropertyDeliveryMetrics` | accepts | `no_witness` — pattern P1 | (a) |
| 6 | `core/property-delivery-metrics.json` | `#` | `PropertyDeliveryMetrics` | accepts | `no_witness` — pattern P1 | (a) |
| 7 | `core/registry-event.json` | `#/oneOf/0` | `PropertyCreatedProperty` | accepts | `no_witness` — pattern P1 | (a) |
| 8 | `core/registry-event.json` | `#/oneOf/0/properties/payload` | `PropertyCreatedPropertyPayload` | accepts | `no_witness` — pattern P1 | (a) |
| 9 | `property/base-property-source.json` | `#/oneOf/2` | `DirectIdentifiersSource` | accepts | `no_witness` — pattern P1 | (a) |
| 10 | `property/delivery-record.json` | `#` | `DeliveryRecord` | accepts | `no_witness` — pattern P1 | (a) |
| 11 | `property/validate-property-delivery-request.json` | `#` | `ValidatePropertyDeliveryRequest` | accepts | `no_witness` — pattern P1 | (a) |
| 12 | `property/validation-result.json` | `#` | `ValidationResult` | accepts | `no_witness` — pattern P1 | (a) |
| 13 | `core/reporting-subscription.json` | `#` | `ReportingSubscription` | accepts, **widening** | `no_witness` — pattern P2; widening unproved for want of it | (a) + (e) |
| 14 | `core/reporting-subscription-state.json` | `#` | `ReportingSubscriptionState` | accepts, **widening** | `no_witness` — pattern P2 (through required `configuration`); widening unproved | (a) + (e) |
| 15 | `trust/v1/trust.json` | `#/definitions/grant` | `Grant` | accepts | `no_witness` — pattern P3 (required `grantee`) | (a) + (e) |
| 16 | `trust/v1/trust.json` | `#/definitions/acknowledgement` | `Acknowledgement` | accepts | `no_witness` — pattern P3 (required `grantor`) | (a) + (e) |
| 17 | `core/audience-evidence.json` | `#/properties/attestation_refs/items` | `Item` | accepts | `witness_refused` — the construction picks the `brand` arm of `core/attestation-subject.json` while the sibling conjunct pins `type` to `const: resource` | **(a′)** |
| 18 | `media-buy/control-media-buy-response.json` | `#` | `ControlMediaBuyResponse` | accepts, **undeclared**, **admits** | `PydanticUserError: Model 'ControlSubmitted' needs field 'status' to be of type Literal` | **(b)** |
| 19 | `media-buy/media-buy-commitment-response.json` | `#` | `MediaBuyCommitmentResponse` | accepts, **undeclared**, **admits** | `PydanticUserError: Model 'CommitmentSubmitted' needs field 'status' to be of type Literal` | **(b)** |
| 20 | `media-buy/accept-proposal-response.json` | `#` | `Annotated` in the table; resolves to `MediaBuyCommitmentResponse` | accepts, **undeclared**, **admits** | the same `CommitmentSubmitted` error | **(b)** |
| 21 | `media-buy/buy-products-response.json` | `#` | `Annotated` in the table; resolves to `MediaBuyCommitmentResponse` | accepts, **undeclared**, **admits** | the same `CommitmentSubmitted` error | **(b)** |

Rows 19-21 are **three documents over ONE class**: `adcp.types.AcceptProposalResponse` is
an `Annotated[MediaBuyCommitmentResponse, …]`, `adcp.types.BuyProductsResponse` IS
`MediaBuyCommitmentResponse`, and all three graded pairs break on the same branch
`CommitmentSubmitted`. So the 4 failing pairs are **2 distinct defective classes**.

### The split, with counts

| which | pairs | distinct root causes |
|---|---|---|
| (a) the grader cannot build a witness | **16** | **3** regex patterns of a shape the witness reader declines by name |
| (a′) the grader builds a witness the document refuses | **1** | 1 — union-arm selection ignores a sibling conjunct's `const` |
| (b) the class refuses what the document admits | **4** | **1** — a branch's pinned discriminator lost to the MRO (2 classes, 4 branch classes) |
| (c) the class admits what the document refuses | **0** | — |
| (d) a declaration is missing | **0** | — |
| (e) new in 3.3, never graded before | **4** (all inside (a)) | — |

The 3 `widening=fail:unproved_widening` cells are **not** category (d). `unproved_widening`
means the class DOES carry widening declarations and the check could not produce a payload
that proves them (`codegen/harness.py:5200-5209`); the reason it could not is the same
missing witness. Repairing (a) clears them.

## Group 1 — 16 × `accepts:no_witness`: three unreadable regexes, all added by 3.3

`accepts:no_witness` means **the grader could not CONSTRUCT a payload**, not that it
constructed one and the class refused it. `codegen/harness.py:3883-3886`:

    res.outcome = "no_witness"
    res.detail = "the construction answers no value for this node"

The construction is `codegen/verify/witness.Construction`, whose module docstring states
the contract: *"THIS IS NOT A REGEX ENGINE AND MUST NOT BECOME ONE … a pattern stating any
of them is NOT ATTEMPTED"*, and *"THE DECLINED LOOKAROUNDS ARE DECLINED BY NAME"*
(`codegen/verify/witness.py:1205-1240`, `_opens`). The decline is by design: the reader
stops rather than guessing a string.

All 16 pairs reduce to three patterns, each reached through a **required** property, so the
whole root witness collapses:

| | pattern | the reader's own reason | reached through | pairs |
|---|---|---|---|---|
| **P1** | `^(?:\*\.)?[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$(?![\s\S])` | *"an anchor inside the pattern"* (`$` is not final) | `core/identifier.json`'s required `value` | 12 |
| **P2** | `^(?!\.{1,2}$)[A-Za-z0-9_.:-]{1,64}$` | *"the lookahead `(?!`"* | `core/reporting-subscription.json`'s required `subscription_id` | 2 |
| **P3** | `^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$` | *"an anchor inside the pattern"* (`$` inside the lookahead body) | `trust/v1/trust.json#/definitions/domain`, required `grantee` / `grantor` | 2 |

Command and artifact: `python test-results/triage-harness/witness_absent_probe.py` →
`test-results/triage-harness/witness-absent.json`. That probe calls the same two
expressions the harness calls at `codegen/harness.py:8518-8521` and `:8541`
(`Construction.applied`, `Construction.admits`); it exists only because the reason the
harness computes is **thrown away** (see "the reporting defect" below).

**P1 is reached because the construction fires the document's own conditional.**
`core/identifier.json` states `allOf[0] = {if: type == "domain", then: {value: {pattern:
P1}}}`. `enums/identifier-types.json`'s first member is `domain` in both bundles, and the
builder folds back each conditional its own value fires, so the witness always takes the
`domain` arm and always meets P1.

### This is the BUNDLE, not us

`grep -rl` over the unbundled documents of each cached bundle:

| pattern | 3.2 documents | 3.3 documents |
|---|---|---|
| P1 (`$(?![\s\S])`) | **0** | 1 (`core/identifier.json`) |
| P2 (`(?!\.{1,2}$)`) | **0** | 1 (`core/reporting-subscription.json`) |
| P3 (`(?=.{1,253}$)`) | **0** | 1 (`trust/v1/trust.json`) |

3.2's `core/identifier.json#/properties/value` states **no `pattern` at all** and no
`allOf` conditional; 3.3 adds both. `witness.py`'s own docstring already measured the 3.2
position — *"107 of 110 distinct patterns and 7,488 of 7,638 pattern-bearing positions are
of the read shape; the 3 that are not are TWO negative lookaheads and one anchor inside a
group's arm"* — so the decline existed on 3.2 and reached nothing graded. 3.3 moved the
unreadable shapes onto required properties of 16 graded roots.

Pairs 13-16 are additionally category **(e)**: `core/reporting-subscription.json`,
`core/reporting-subscription-state.json` and `trust/v1/trust.json` do not exist in
`schemas/cache/3.2`, and no row for their pointers exists in
`git show 416859197:src/adcp/types/verdicts.tsv`.

Pairs 1-12 were **graded and passing** at `416859197`
(`test-results/triage-harness/verdicts-416859197.tsv`, `verdict=pass` for every one), so
they are a regression — caused by a document change, not a code change.

## Group 2 — 1 × `accepts:witness_refused`: the grader's own value is illegal

`core/audience-evidence.json#/properties/attestation_refs/items` is the one pair where the
construction DID produce a value (`held=True`, 485 witnesses in the admits set) and **the
document refuses it**. The row's own note:

> the node refuses the value its own keywords construct, on const; refused
> `{"issuer": …, "subject": {"type": "brand", "brand": {"domain": "a"}, "resource_type":
> "https://adcontextprotocol.org/claims/subjects/audience-evidence", "content_digest":
> "sha256:aaaa…"}}`

The node is `allOf[$ref attestation-reference, {properties: {subject: allOf[$ref
attestation-subject, {properties: {type: {const: "resource"}, …}, required: [type,
resource_type, content_digest]}]}}]`. `core/attestation-subject.json` is a 3-arm
discriminated `oneOf` (`brand` / `agent` / `resource`). **The construction selects arm 0
(`brand`) and the sibling conjunct pins `type` to `resource`.** So the grader, not the
class, is wrong here.

This was `verdict=pass` at `416859197` with `evidence=constructed`. What changed in the
document is the arm screen:

    diff schemas/cache/3.2/core/attestation-subject.json schemas/cache/3.3/core/attestation-subject.json
    -  "additionalProperties": false     (x3, one per arm)
    +  "additionalProperties": true

On 3.2 the `brand` arm forbids `resource_type` and `content_digest`, which the sibling
conjunct REQUIRES, so a brand-shaped subject was unsatisfiable and the arm screen dropped
it. 3.3 relaxed the arms to `additionalProperties: true`, so the brand arm now admits those
keys and the screen no longer rejects it — leaving only the `const`, which the arm
selection does not consult. **The bundle change exposed an existing hole in the arm
selection; the hole is ours.**

## Group 3 — 4 × `accepts:model_error`: two PUBLIC response classes cannot parse anything

**This is the most serious item in the triage, and it is ours.**

    eval "$(scripts/worktree_env.sh --export)"
    python -c "import adcp.types as t; t.ControlMediaBuyResponse.model_validate(
        {'status':'completed','media_buy_id':'a','revision':1})"
    PydanticUserError: Model 'ControlSubmitted' needs field 'status' to be of type `Literal`

The same for `adcp.types.MediaBuyCommitmentResponse`, `adcp.types.AcceptProposalResponse`
and `adcp.types.BuyProductsResponse` (all three resolve to `MediaBuyCommitmentResponse`,
whose branch `CommitmentSubmitted` is broken the same way). **Every `model_validate` on
these four public names raises — they parse no payload at all**, which is why the row also
reads `undeclared=fail:model_error` and `admits=fail:model_refused_admitted`.

### Why

`ControlMediaBuyResponse` declares `_BRANCH_DISCRIMINATOR = "status"`, so pydantic builds a
discriminated union over its branches and requires each branch's `status` to be a
`Literal`. The emitted branch is

    # src/adcp/types/_schemas/media_buy/control_media_buy_response.py:88
    class ControlSubmitted(ControlMediaBuyResponse, TaskSubmitted):
        ...   # and no `status` declaration of its own

and the MRO is `ControlSubmitted → ControlMediaBuyResponse → BranchDispatchMixin →
ProtocolEnvelope → AdCPVersionEnvelope → TaskSubmitted → …`. `ProtocolEnvelope` declares
`status: Annotated[TaskStatus, …]` (an open enum) and precedes `TaskSubmitted`, which
declares `status: Annotated[Literal['submitted'], PinnedDefault]`. The open enum wins.

The branch has nothing of its own to fall back on because the emitter dropped the
restatement: `media-buy/control-media-buy-response.json#/oneOf/2` **still states
`status: {type: string, const: "submitted"}` in its own `properties` and still lists it in
`required`** — 3.3 only ADDED `allOf: [$ref core/task-submitted.json]` beside it. The
suppression is `codegen/lower/inherited.py:796-800` (`_reused`, reached when
`intersect.constraining(out.own[key]) == intersect.constraining(inherited[key])`), with the
second gate at `:807-808`.

The 3.2 emission of the same node declared it:

    # 416859197, control_media_buy_response.py:84
    class ControlSubmitted(ControlMediaBuyResponse):
        status: Annotated[Literal['submitted'], PinnedDefault]

### Blast radius, measured on the live surface

    python test-results/triage-harness/discriminator_literal_probe.py
    → test-results/triage-harness/discriminator-literal.json

**628 classes state `_BRANCH_DISCRIMINATOR`. 4 branch classes over 2 families are broken**,
and no module of `adcp.types._schemas` fails to import:

| parent | branch | discriminator annotation |
|---|---|---|
| `ControlMediaBuyResponse` | `ControlSubmitted` | `TaskStatus` |
| `ControlSubmitted` | `ControlMediaBuyResponseSubmitted` (`core/async_response_data`) | `TaskStatus` |
| `MediaBuyCommitmentResponse` | `CommitmentSubmitted` | `TaskStatus` |
| `CommitmentSubmitted` | `MediaBuyCommitmentResponseSubmitted` (`core/async_response_data`) | `TaskStatus` |

### Recorded repair

Already tracked at **`adcp-client-python-km5a`** (P0, opened 2026-12-08), which names the
same site and the same two candidate repairs. Its headline population is *"10 reds, 5
response families"* — that is the SDK suite's reds, a different population from this
triage's; the harness side is 4 pairs over 2 families and 4 branch classes. A note with the
harness figures has been added to that row rather than a new row opened. Its own
conclusion, which this triage agrees with: *the branch should declare
`status: Literal['submitted']` whatever the base order*, per CLAUDE.md's rule that a branch
class pins its own discriminator.

## The narrowing notes on passing rows

**1,060 rows carry a `narrower than its document` note; 1,059 of them read
`verdict=pass`.** (The one that does not is pair 18, where the cause is the
`PydanticUserError` above.) 413 distinct documents.

    awk -F'\t' 'NR>5 && $13 ~ /narrower than its document/' src/adcp/types/verdicts.tsv | wc -l

By the bracketed cause:

| cause | rows |
|---|---|
| `url_scheme` | 741 |
| `url_parsing` | 306 |
| `oneOf:url_scheme` | 4 |
| `oneOf:url_parsing` | 3 |
| `anyOf:url_scheme` | 3 |
| `anyOf:url_parsing` | 2 |
| `PydanticUserError` | 1 |

So **1,059 of the 1,060 are the URL-carrier ruling** (`f09c12ae0`, "every URL position
carries a URL carrier"): the document admits any `uri`, `AdCPWireUrl` admits only
`http`/`https`, and the class refuses the difference.

### Should the gate fail on them? No — for 984 of them. Yes — for 75.

The population is much larger than the `widening`/`undeclared` failures, and that is
**mostly correct rather than a hole**, because the two columns ask different questions:

* `widening` grades WIDENING declarations — the class admitting more than the document.
  `widening=absent:no_declarations` on 950 of these rows simply means the class claims no
  widening at this node. It is not a contradiction of the note.
* `undeclared` grades NARROWINGS against the declaration the emitter wrote at the node.
  The emitted tree carries **1,191 `NARROWED`** and **632 `WIDENED`** `Approximation`
  records (`grep -rho 'NARROWED\|WIDENED' src/adcp/types/_schemas/ | sort | uniq -c`), e.g.
  `src/adcp/types/_schemas/aao/agent_publishers.py:72`,
  `kind='NARROWED', fact={'format': {'allowed_schemes': ['http','https']}}`.
  `check_admits`' `_NARROWED_CAUSES` (`codegen/harness.py:2845`) maps `format →
  (url_parsing, url_scheme, url_syntax_violation)`, so these causes are matched against a
  declaration that exists.

Of the 1,060 narrowing-note rows, the `undeclared` column reads:

| `undeclared` | rows | reading |
|---|---|---|
| `pass` | **984** | the narrowing is DECLARED; the note is informational and the gate is right to pass |
| `absent:*` | **75** | **the declaration check was NEVER PUT to this row** |
| `fail:model_error` | 1 | pair 18 |

### The gate hole worth its own row

**75 rows are seen to narrow and are not graded on whether the narrowing is declared.**
Causes: `N_of_M_conditionals_unreached` × 59 (the undeclared check could not reach a
conditional region), `no_witness` × 16.

Over the whole table the `undeclared` column's 157 absents are

    awk -F'\t' 'NR>5 {print $9}' src/adcp/types/verdicts.tsv | grep -c conditionals_unreached   73
    awk -F'\t' 'NR>5 {print $9}' src/adcp/types/verdicts.tsv | grep -c "absent:no_witness"      67
    awk -F'\t' 'NR>5 {print $9}' src/adcp/types/verdicts.tsv | grep -c "absent:unrun"           17

and all 2,685 of `widening`'s absents are `absent:no_declarations`
(`awk -F'\t' 'NR>5 {print $8}' … | grep -c "absent:no_declarations"`). The table's header
already says absent is not a pass — *"absent is NOT a pass — it is the check that was never
put to this pair"* — but the headline figure `2,897 pass` does not surface it, and a
narrowing that arrives at one of those 157 positions would read green.

Note that 67 of the 157 are `no_witness` while only 16 pairs FAIL on `accepts:no_witness`:
the `undeclared` check needs its own witness and does not inherit `accepts`'s, so it loses
51 further pairs the accepts check graded from `examples` or the replayed floor.

That is the harness's own coverage question and it is NOT a regression: at `416859197` the
same column read `undeclared 2582/0/115`.

## A reporting defect, with a one-line repair

`codegen/harness.py:8520` and `:8524` write `PairReport.witness_absent` — the exact reason
the witness could not be built, truncated to 300 characters. **Nothing reads it.**

    grep -rn "witness_absent" --include=*.py --include=verify .
    codegen/__main__.py:313   (a comment)
    codegen/harness.py:7166   (the field)
    codegen/harness.py:8520   (written)
    codegen/harness.py:8524   (written)

`verdict_row` (`codegen/harness.py:9270-9330`) never appends it, and `verify.json`'s
`not_pass_rows` carries only `note`. So the 16 `no_witness` rows say "the construction
answers no value for this node" and the sentence naming the pattern is discarded. Thirteen
of the sixteen gave a reader nothing to act on.

**Repair:** in `verdict_row`, append `report.witness_absent` to `notes` when it is
non-empty — one line, beside the `a.detail` append at `codegen/harness.py:9277-9278`.
Everything in "Group 1" above had to be recovered with a one-off probe
(`test-results/triage-harness/witness_absent_probe.py`) that re-calls
`Construction.applied` at the same call site, which is exactly the "a figure with no
artifact" shape CLAUDE.md forbids — the harness already measured it and then dropped it.

## When each group appeared

Verified by running `./verify` at a commit, not by reading a diff. Two scratch worktrees
were created for it (`/srv/ws/.adcp-scratch/wt-t1-head` at `7aaeb36a2`,
`/srv/ws/.adcp-scratch/wt-t1-base` at `416859197`) and the command was

    cd <worktree> && env PYTHONPATH=.:src \
      /home/claudeuser/.local/share/adcp-worktree-envs/adcp-t1-harness-92f1765dfd07/bin/python \
      verify

Exit status recorded to a file, because a backgrounding shell's exit code is not the job's.

### The three runs

| commit | run | result | exit | artifact |
|---|---|---|---|---|
| `7aaeb36a2` (HEAD) | 1,125.5 s, 386 ms/pair | **2,918 graded, 2,897 pass, 21 not pass** — `16 fail:accepts:no_witness`, `4 fail:accepts:model_error`, `1 fail:accepts:witness_refused` | **0** | `verify-head-7aaeb36a2.out` |
| `5c78857d8` (the v10 merge) | 546.8 s, 203 ms/pair | **2,697 graded, 2,697 pass, 0 not pass** | **0** | `verify-v10-5c78857d8.out` |
| `416859197` (last green) | 1,044.3 s, 387 ms/pair | **2,697 graded, 2,697 pass, 0 not pass** | **0** | `verify-base-416859197.out` |

The HEAD run's table is **byte-identical to the committed
`src/adcp/types/verdicts.tsv`** (`diff -q`), so the committed artifact is current and the
21 are not a stale stamp.

The `416859197` run reproduces the green state exactly, including
`undeclared 2582/0/115` — so the absent-cell coverage gap predates 3.3 and is not part of
this regression.

The `5c78857d8` run is **column-for-column identical to `416859197`** —
`accepts 2697/0/0  refuses 2693/0/0  dump 2697/0/0  widening 218/0/2479
undeclared 2582/0/115  admits 2697/0/0` in both — so the v10 merge moved nothing.

| group | pairs | commit that introduced it | how verified |
|---|---|---|---|
| (a) 16 `no_witness` | 16 | **`3cd73427c`** `feat(emit): emit the 3.3 bundle` | the artifact's own header goes 2,697/0 → 2,915/23 at this commit, and the three patterns are absent from `schemas/cache/3.2` and present in `schemas/cache/3.3` |
| (a′) 1 `witness_refused` | 1 | **`3cd73427c`** | same; the trigger is `attestation-subject.json`'s `additionalProperties: false → true` between the two bundles |
| (b) 4 `model_error` | 4 | **`3cd73427c`** | same; the branch declared `status: Literal['submitted']` at `416859197` and does not at `3cd73427c` — `git show 416859197:src/adcp/types/_schemas/media_buy/control_media_buy_response.py` |

**No other candidate commit moved the figure.** The URL-carrier ruling (`f09c12ae0`) cost 2
pairs and `d7541ba07` returned them to 0 three commits later, both still on 3.2. The
bundle replacement at `7aaeb36a2` moved the pair COUNT (2,942 → 2,918, 11 phantom documents
removed) and left the 21 unchanged.

**The v10 merge (`5c78857d8`) was the one candidate the artifact's own history could not
clear**, because `verdicts.tsv` was not re-stamped between `416859197` and `3cd73427c` and
`5c78857d8` sits between them — so the attribution to `3cd73427c` rested on an absence of
evidence. It was run, and it is clear: **2,697 of 2,697, 0 not pass, exit=0, every column
identical to `416859197`.** The thirteen lanes merged onto `claude/integrate-33` all land
after `3cd73427c` and are covered by the `7aaeb36a2` run, which still reads the same 21.

So the whole regression is **one commit, `3cd73427c`**, and the whole of it is in the
bundle bump that commit carries — bar the four `model_error` pairs, which the document
evidence below assigns to the emitter rules in the same commit.

`3cd73427c` is one commit carrying two changes — the bundle bump 3.2 → 3.3 and three
emitter rules ("a base list is an antichain, a patch set re-bases, and `required` with no
`properties` declares fields") — so the commit alone cannot apportion blame. The
apportionment above is from the documents, which do separate it:

* groups (a) and (a′) are the BUNDLE. The three patterns and the
  `additionalProperties` relaxation are statements 3.2 does not make.
* group (b) is OURS. The 3.3 document still states `status: {const: submitted}` locally
  and still requires it; the emitter dropped the field and the MRO handed it to the wrong
  base.

## Is any of it the bundle rather than us?

| | pairs | whose |
|---|---|---|
| 16 `no_witness` | 16 | **the bundle's statement, our grader's declared limit.** The witness reader refuses to be a regex engine by design, and 3.3 put three shapes it declines onto required properties. Nothing in the SDK is wrong; nothing is graded either. The repair is a reader that solves `$(?![\s\S])` and `(?!…)`, or a `patches/` entry that restates the three patterns acceptance-preservingly (`survey/patch_acceptance` is the gate for that), or `examples` on the three nodes — `d7541ba07` already made a document's own `examples` a candidate witness base. |
| 1 `witness_refused` | 1 | **ours, exposed by the bundle.** The arm selection never consulted the sibling `const`; `additionalProperties: false` hid it. |
| 4 `model_error` | 4 | **ours, and the only one of the three that ships a broken class.** |
| 4 of the 16 are also (e) | 4 | new 3.3 documents, never graded before — a gap in coverage, not a regression |

**So: 17 of 21 are grader-side and 4 are a real SDK defect.** Of the 17, 12 are a
regression at pairs that were green on 3.2 and 4 are new pairs; 1 is a latent grader hole
the bundle uncovered.

## Where each item is tracked

| finding | row | state |
|---|---|---|
| (b) 4 pairs, 2 broken public response families | `adcp-client-python-km5a` (P0, 2026-12-08) | existed already, with the correct analysis; a note carries the harness-side figures (4 pairs, 628 dispatch parents, 4 branch classes) and the four public names that raise. Its title's "10 reds, 5 response families" is the SDK suite's population, not this one, and is not refuted |
| (a) 16 pairs, three declined patterns | `adcp-client-python-p41b` (P0, new) | names the three patterns, the 16 pairs and three candidate repairs in cost order |
| (a′) the union-arm `const` hole | `adcp-client-python-pidg` (P1, new) | — |
| the `witness_absent` reporting defect | `adcp-client-python-tk77` (P1, new) | the one-line repair |
| the 2,685 `widening` absents | `adcp-client-python-6r65` (P1) | re-pinned: its figures were 3.2's; `admits` went 429 fail → 4 and 1,512 absent → 16 |
| the 157 `undeclared` absents | `adcp-client-python-ifqp` (P1) | re-pinned to 73 of 157 unreached-conditional, 67 `no_witness`, 17 `unrun` (with a correction note: the first note's "140" was a mis-addition) |

Bead bodies are kept at `test-results/triage-harness/beads/`.

## Reproduction index

| figure | command | artifact |
|---|---|---|
| 21 not-passing rows, all columns | `awk -F'\t' 'NR>5 {…fail:…}' src/adcp/types/verdicts.tsv` | `test-results/triage-harness/failing-rows.tsv` |
| the reason each `no_witness` row has no witness | `python test-results/triage-harness/witness_absent_probe.py` | `test-results/triage-harness/witness-absent.json` |
| 628 dispatch parents, 4 broken branches | `python test-results/triage-harness/discriminator_literal_probe.py` | `test-results/triage-harness/discriminator-literal.json` |
| the 2,697/0 baseline, per pair | `git show 416859197:src/adcp/types/verdicts.tsv` | `test-results/triage-harness/verdicts-416859197.tsv` |
| the grade at HEAD, re-run | `./verify` in `/srv/ws/.adcp-scratch/wt-t1-head` | `test-results/triage-harness/verify-head-7aaeb36a2.out` |
| the grade at the last green commit, re-run | `./verify` in `/srv/ws/.adcp-scratch/wt-t1-base` | `test-results/triage-harness/verify-base-416859197.out` |
| the grade at the v10 merge, re-run | `./verify` in `/srv/ws/.adcp-scratch/wt-t1-v10` | `test-results/triage-harness/verify-v10-5c78857d8.out` |
| 1,060 narrowing notes / 1,191 `NARROWED` declarations | `awk` over the note column; `grep -rho 'NARROWED\|WIDENED' src/adcp/types/_schemas/` | in this document |
| which failing documents exist in 3.2 | `find schemas/cache/3.2 -path '*/<doc>'` | in this document |

Instruments consulted and what they could not answer: `python -m survey` lists 73. None
answers "why did the witness construction decline at this node" — the field exists
(`PairReport.witness_absent`) and no instrument reads it, so the probe above stands in for
it. That is an **INSTRUMENT-CANNOT-ANSWER** finding, and the one-line repair in "a
reporting defect" above removes the need for a new instrument entirely.
