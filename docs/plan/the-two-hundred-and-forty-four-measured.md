# THE 244, RE-MEASURED — AND THE PREDICTION GRADED

**Measured 2026-11-26 against trunk `747681cde` (`ours/9.6.1`)**, by one authorised
`make emit-suite` run in `/srv/ws/wt-prof`, partitioned by `python -m survey emit_suite_causes`.
The sha is recorded in the artifact itself (`causes.json:head`) because a cause table is a
statement about one tree and this one moves daily.

    emission suite over 107 of 107 subjects: 9512 collected, 237 failed,
    9017 passed, 257 skipped, 1 xfailed

**THE HEADLINE: 244 → 237. Nine failures left, two arrived, and the two that arrived are
REGRESSIONS — the table carried `REGRESSION = 0` until this run.**

| | before | after |
|---|---|---|
| failures | **244** | **237** |
| attributed to a named cause | 244 | **237** |
| could not attribute | 0 | **0** |
| causes | 36 | **38** |
| residue the rules do not claim | 0 | **0** |

| verdict | before | after | |
|---|---|---|---|
| REPRODUCES | 128 | **119** | −9, all `undeclared-approximation` |
| RE-PIN | 91 | **91** | every one held |
| SUBJECT-GONE-COUNT-STALE | 18 | **18** | every one held |
| CORRECTLY-RED | 6 | **6** | every one held |
| **REGRESSION** | **0** | **2** | **both new, both green→red** |
| BLOCKED-ON-OWNER | 1 | **1** | still the invalid `gh` token |

Reproduce:

    eval "$(scripts/worktree_env.sh --export)"
    make emit-suite
    python -m survey emit_suite_causes --against <previous>/causes.json --dump

Artifacts: `test-results/the-244-measured/` — `SHA.txt`, `BEFORE/` (the 244 partition as read),
`AFTER/` (`causes.txt`, `causes.json`, `transitions.txt`, `transitions.json`, `residue.txt`,
`failures.txt`), `emit-suite-run.log`, `_red.txt`.

---

## 1. THE POPULATION IS COMPARABLE, AND THAT WAS CHECKED FIRST

A transition diff over two runs is worthless if the runs collected different things, so this
is established before any cause is read:

| | before (`e140b681d`) | after (`747681cde`) |
|---|---|---|
| subjects read | 107 | 107 |
| subject report names | — | **byte-identical set**, diffed |
| collected | 9,453 | **9,512** |
| killed subjects / timeouts | 0 | **0** |
| unparsable reports | 0 | **0** |
| subjects exiting 1 | 54 | **54** |
| subjects holding a failed/error test | — | **54, the same set** |

**The exit statuses reconcile against the reports exactly** — 54 subjects exited 1 and 54 hold a
failing test, with the two sets equal, so no subject failed without saying why and none reported
red while exiting 0. The harness's own summary says *"237 failing nodes over 53 files"* because
it counts test FILES and two of the 54 subjects are the `@1/2` and `@2/2` shards of
`test_the_grade_is_green.py`. That is the check which catches a dead run reading as a green one,
and it was taken before any cause below was read.

**The collection GREW by 59 and every one of the 59 is green.** Exactly four subjects gained
tests and the +59 is fully accounted for:

| subject | before → after | |
|---|---|---|
| `test_emit.py` | 2,729 → 2,758 | **+29** |
| `test_the_grade_is_green.py::…approximation@1/2` | 1,321 → 1,335 | **+14** |
| `test_the_grade_is_green.py::…approximation@2/2` | 1,320 → 1,335 | **+15** |
| `test_ref_branch_union.py` | 6 → 7 | **+1** |

The two shards gain **+29 together, which is exactly `verdicts.tsv`'s graded pairs moving
2,641 → 2,670.** (That is not the +27 of §9a's class delta, and should not be read as it: a
graded pair is a *position* — document, pointer, class — so the two counts range over different
things and need not agree.) So "held" below is held across a population that gained tests,
which strengthens the unchanged rows rather than weakening them.

**The run spent one authorisation and no more.** The two second looks taken afterwards are
reads of artifacts already on disk plus one targeted `mypy` invocation on a single `.pyi`
(§5), not suite runs.

---

## 2. THE TRANSITIONS — before, after, held, and who moved

**`0 causes MOVED`, and that is a measurement and not an assumption.** The case the brief
names — a cause whose count is unchanged while one failure left and another arrived — does not
occur anywhere in this diff. Every unchanged row below is unchanged in its MEMBERS, not merely
in its sum: `held` equals both `before` and `after` at 36 of the 38 rows.

| cause | before | after | held | arrived | left | verdict |
|---|---|---|---|---|---|---|
| `stub-surface-lags-the-emitted-tree` | 0 | 1 | 0 | **1** | 0 | **REGRESSION** |
| `union-refusal-names-the-wrong-position` | 0 | 1 | 0 | **1** | 0 | **REGRESSION** |
| `absent-compat-module` | 15 | 15 | 15 | 0 | 0 | REPRODUCES |
| `patched-bundle-cache-is-already-applied` | 1 | 1 | 1 | 0 | 0 | REPRODUCES |
| `absent-bundle-3.3` | 9 | 9 | 9 | 0 | 0 | REPRODUCES |
| `absent-bundle-provenance` | 6 | 6 | 6 | 0 | 0 | REPRODUCES |
| `harness-api-drift` | 6 | 6 | 6 | 0 | 0 | RE-PIN |
| `blocked-on-owner-upstream-sighting` | 1 | 1 | 1 | 0 | 0 | BLOCKED-ON-OWNER |
| `prose-names-a-moved-path` | 31 | 31 | 31 | 0 | 0 | RE-PIN |
| `undeclared-approximation` | 17 | **8** | 8 | 0 | **9** | REPRODUCES |
| `stale-verdict-artifact` | 5 | 5 | 5 | 0 | 0 | REPRODUCES |
| `empty-node-set-refused` | 4 | 4 | 4 | 0 | 0 | CORRECTLY-RED |
| `witness-draws-no-instance` | 9 | 9 | 9 | 0 | 0 | REPRODUCES |
| `renumbered-shared-pointer` | 7 | 7 | 7 | 0 | 0 | RE-PIN |
| `name-absent-from-the-surface` | 10 | 10 | 10 | 0 | 0 | RE-PIN |
| `adapter-table-stale` | 7 | 7 | 7 | 0 | 0 | RE-PIN |
| `speller-names-the-position-differently` | 15 | 15 | 15 | 0 | 0 | RE-PIN |
| `node-emits-more-than-one-declaration` | 10 | 10 | 10 | 0 | 0 | REPRODUCES |
| `union-base-or-conjunct-base-absent` | 7 | 7 | 7 | 0 | 0 | REPRODUCES |
| `emitted-source-text-pin` | 7 | 7 | 7 | 0 | 0 | RE-PIN |
| `codegen-layering-rule-violated` | 6 | 6 | 6 | 0 | 0 | REPRODUCES |
| `keyword-table-not-regenerated` | 2 | 2 | 2 | 0 | 0 | RE-PIN |
| `type-checker-not-clean` | 4 | 4 | 4 | 0 | 0 | REPRODUCES |
| `pin-and-manifest-disagree` | 6 | 6 | 6 | 0 | 0 | REPRODUCES |
| `census-not-named-or-ratcheted` | 2 | 2 | 2 | 0 | 0 | CORRECTLY-RED |
| `clause-pins-a-pointer-the-document-lacks` | 9 | 9 | 9 | 0 | 0 | SUBJECT-GONE-COUNT-STALE |
| `pinned-census-moved` | 9 | 9 | 9 | 0 | 0 | SUBJECT-GONE-COUNT-STALE |
| `format-shape-table-lags-the-formats-that-select-a-type` | 4 | 4 | 4 | 0 | 0 | REPRODUCES |
| `probe-fixture-keyword-drift` | 6 | 6 | 6 | 0 | 0 | RE-PIN |
| `strict-validate-disagrees-with-the-document` | 7 | 7 | 7 | 0 | 0 | REPRODUCES |
| `declaration-or-record-absent` | 5 | 5 | 5 | 0 | 0 | REPRODUCES |
| `conjunct-rule-population-not-partitioned` | 2 | 2 | 2 | 0 | 0 | REPRODUCES |
| `suite-reads-the-wrong-tree-or-bundle` | 3 | 3 | 3 | 0 | 0 | REPRODUCES |
| `the-one-document-property-is-broken` | 2 | 2 | 2 | 0 | 0 | REPRODUCES |
| `a-reference-copies-where-it-should-import` | 4 | 4 | 4 | 0 | 0 | REPRODUCES |
| `annotation-lands-on-the-wrong-carrier` | 2 | 2 | 2 | 0 | 0 | REPRODUCES |
| `refusal-is-raised-rather-than-reported` | 2 | 2 | 2 | 0 | 0 | REPRODUCES |
| `readme-does-not-execute` | 2 | 2 | 2 | 0 | 0 | REPRODUCES |

### The nine that left, named

All nine are `undeclared-approximation`, and they split exactly as the prediction's own
arithmetic said they would — **6 of cause A's pairs and 3 of the URL narrowing**:

```
core/assets/asset-union.json#/oneOf/4              AssetVariantDisplayTag
core/async-response-data.json#/anyOf/18            AdCPAsyncResponseDataCreateMediaBuyResponse
core/async-response-data.json#/anyOf/22            AdCPAsyncResponseDataUpdateMediaBuyResponse
core/async-response-data.json#/anyOf/32            AdCPAsyncResponseDataGetCreativeFeaturesResponse
core/async-response-data.json#/anyOf/34            AdCPAsyncResponseDataSyncCreativesResponse
core/async-response-data.json#/anyOf/38            AdCPAsyncResponseDataSyncCatalogsResponse
core/localized-creative-asset.json#                Annotated
media-buy/accept-proposal-response.json#           Annotated
media-buy/buy-products-response.json#              Annotated
```

The 8 remaining are a strict SUBSET of the 17 — `arrived = 0`, so there is no churn hiding
under the drop. They are `media-buy/get-reporting-status-response.json`'s three
(`FailedLookup`, `OperationalFailure`, `UnavailableLookup`), two `compliance/comply-test-controller-request.json`
positions, `compliance/task-completion-data.json#`, `media-buy/request-proposals-request.json#`
and `media-buy/buy-products-request.json#`.

---

## 3. THE PREDICTION, GRADED ROW BY ROW

Every row [`docs/plan/the-two-hundred-and-forty-four.md`](the-two-hundred-and-forty-four.md) §9
marked PREDICTED, with the verdict this run gives it. **Four CONFIRMED, one REFUTED, ten-plus
ANSWERED, and one MISS the prediction did not consider at all.**

| § | prediction | grade | what the run says |
|---|---|---|---|
| 9c | `undeclared-approximation` 17 → **8**, a drop of 9 | **CONFIRMED** | exactly 8, and the 9 that left are 6 cause-A pairs + 3 `Annotated` roots as the row said. Its basis was right too: `verdicts.tsv`'s own header now reads *"2670 graded pairs: 2662 pass, **8** not pass"* |
| 9c | `adapter-table-stale` 7 → **0 or fewer than 7**, LOW CONFIDENCE | **REFUTED** | **7 → 7, held 7, identical members.** The row's own low-confidence flag was warranted |
| 9b | `absent-compat-module` **UNCHANGED at 15** | **CONFIRMED** | 15 → 15, held 15. `src/adcp/types/compat.py` is still absent and still untracked |
| 9b | `speller-names-the-position-differently` (15) and `name-absent-from-the-surface` (10) **NOT GROWN** | **CONFIRMED, and more strongly than claimed** | not merely equal counts — held 15 and held 10, so no swap is hiding under either |
| 9b | no `tests_emit` clause pins a figure the landing moved | **CONFIRMED** | no count assertion reddened; the two arrivals pin no figure |
| 9e | ten-plus causes `INSTRUMENT-CANNOT-ANSWER-WITHOUT-A-RUN` | **ANSWERED — every one unchanged and held in full** | `emitted-source-text-pin` 7, `renumbered-shared-pointer` 7, `node-emits-more-than-one-declaration` 10, `clause-pins-a-pointer-the-document-lacks` 9, `pinned-census-moved` 9, `witness-draws-no-instance` 9, `union-base-or-conjunct-base-absent` 7, `strict-validate-disagrees-with-the-document` 7, `pin-and-manifest-disagree` 6, and the remaining 9 grade-table causes (25). **Not one moved** |
| 9d | 15 causes the landing CANNOT touch | **CONFIRMED** | every one unchanged, every one held |
| 9f | the `AssetVariant` regression is red, and *"whichever cause `emit_suite_causes` files it under, that cause has grown by one"* | **the failure CONFIRMED; the claim about the cause REFUTED** | it is red. But **no cause filed it** — it fell to RESIDUE, because none of the 36 rules quoted its message. See §4 |

### Why `adapter-table-stale` was refuted

The prediction reasoned that the table was regenerated through all three phases with **0
verdict transitions**, so *"a clause failing because the table was older than the emission it
describes cannot still fail on that ground."* That inference is sound and the premise is true;
the conclusion does not follow, because **these 7 failures are not about the table's AGE.** The
cause's rule quotes four different markers — 241 non-bound rows reading as emitter defects
against 1 after a re-join, a restored path the bytes do not carry, derivation rows §12 lacks,
and aliases reaching a name the surface does not export. Regenerating the table re-derives all
four and changes none of them. The row named its own uncertainty correctly and the lane that
wrote it could not have resolved it without this run.

---

## 4. THE TWO REGRESSIONS, AND THE FOUR VERDICTS

Both arrivals **PASSED in the previous run and FAIL in this one.** That is read off the
previous run's own report as a field — `outcome: "passed"` — and not inferred from absence from
the 244, which is what distinguishes a regression from a clause that did not exist.

Both were **RESIDUE** on first classification: the partition claimed 235 of 237 and no rule
reached either. Residue is the only outcome that needs a decision, so both now carry a rule,
and the table's `REGRESSION` count goes 0 → 2. The rules were verified not to steal: re-reading
the same run with them added moves exactly three rows — the two new causes to 1 each and the
residue to 0.

### (a) `test_union_dispatch.py::test_a_union_refusal_names_the_position_it_refuses_at`

**REPRODUCES.** Filed as `union-refusal-names-the-wrong-position`.

`AssetVariant`'s refusal reports `('asset_type',)` where the perturbed scalar is deeper, over 13
branches of `core/assets/asset-union.json` — a position that is neither the fault nor an
ancestor of it, which the clause states is worse than naming none because it sends a caller to
a field that is not wrong.

**THE TREE MOVED, NOT THE CLAUSE.** The distribution made the asset union two-level, and the
structural dispatch now reports the outer discriminator instead of the branch's inner path. The
clause is encoding exactly the signal it claims to — reading 3's requirement that a union
refusal says WHERE, which `core/error.json` makes a wire fact via `Error.field` and not a
diagnostic. This is `adcp-client-python-4qif`'s subject, the repair is the two-level shape, and
§9f called it correctly.

### (b) `test_the_domain_surface.py::test_every_name_a_stub_advertises_is_a_name_the_runtime_binds`

**REPRODUCES — and this is the prediction's one MISS.** Filed as
`stub-surface-lags-the-emitted-tree`. It appears nowhere in the prediction document, and it
falsifies two of its sentences at trunk: §3's *"REGRESSION — 0"* and §9f's *"it is the only
clause known to have regressed."*

The `.pyi` mirror at `src/adcp/types/domains/core/async_response_data.pyi:16` advertises **11
names the runtime module no longer binds**, verified absent by `hasattr` against the live
module:

```
AdCPAsyncResponseDataBuildCreativeResponse        AdCPAsyncResponseDataPreviewCreativeResponse
AdCPAsyncResponseDataCompactTaskSubmitted         AdCPAsyncResponseDataRefineProposalsResponse
AdCPAsyncResponseDataCreateMediaBuyResponse       AdCPAsyncResponseDataRequestProposalsResponse
AdCPAsyncResponseDataDeclineProposalsResponse     AdCPAsyncResponseDataSyncCatalogsResponse
AdCPAsyncResponseDataGetCreativeFeaturesResponse  AdCPAsyncResponseDataSyncCreativesResponse
AdCPAsyncResponseDataUpdateMediaBuyResponse
```

**All 11 are among the landing's 17 lost public words**, each with a one-to-many migration row
at `docs/migration-from-upstream.md` §16 — and five of them (`#/anyOf/18, 22, 32, 34, 38`) are
the very pairs that LEFT `undeclared-approximation` in §2. **One landing event, two opposite
consequences**: the arms distributed, nine graded pairs went green, and the generated stub that
described the vanished wrappers was not regenerated.

**THE TREE MOVED AND A GENERATED ARTIFACT LAGGED IT. The clause is right, and so is the other
gate.** This is not the missing-gate shape of §6's four causes:

* the stub's own header promises it — *"`tests_emit/test_the_domain_surface.py` re-derives this
  in BOTH directions every run: a stub that drifts from what `sys.modules` binds goes RED, not
  silent"*;
* `mypy src/adcp/types/domains/core/async_response_data.pyi` reports **11 `attr-defined`
  errors**, one per name, which makes good on commit `80b76ae93`'s claim that *"if the
  counterpart stops existing THAT LINE fails and mypy says so."*

So **two independent gates both catch it and the landing shipped past both.** The repair is to
regenerate the domains `.pyi` mirror in the same change that moves an emitted name — CLAUDE.md's
rule, at the fourth generated artifact to need it.

### Why §9b's method could not have caught it

§9b grepped all 17 lost words across `tests_emit/` and found only docstring hits, concluding
PREDICTED NOT GROWN. That conclusion was **correct for the causes it was about** — the two
PINNING causes did not grow. But this clause pins no word: it DERIVES its population at runtime
from the `.pyi` files beside `sys.modules`. **A grep for pinned spellings cannot find a clause
whose population is derived**, however exhaustive the word list. That is the methodological
finding, and it generalises to every clause that re-derives rather than pins.

---

## 5. A THIRD KIND THE BRIEF'S FRAMING DOES NOT COVER, FOUND BY THIS RUN

The brief warns about the case a sum cannot see: a cause still at its count while one failure
left and another arrived. **That case does not occur here — and a third one does, which a
node-level transition diff cannot see either.**

`type-checker-not-clean` reads **4 → 4, held 4, 0 arrived, 0 left** — unchanged by every
measure the table has. Inside one of those four, `test_the_decision_layer_type_checks_clean`,
whose assertion is that `mypy`'s whole output is empty:

| | before | after |
|---|---|---|
| `E`-lines in the clause's reported `mypy` output | 547 | **560** |
| mentions of `AdCPAsyncResponseData*` | **0** | **12** |

**The stale-stub regression of §4(b) also landed inside an already-red clause, and it is
invisible at node granularity.** The clause was red before, is red after, and absorbed 13 new
errors without its outcome changing. The three kinds, stated so the next diff looks for all
three:

1. a count still while members SWAP — the `BOUND` 8,203 shape. **Checked: 0 occurrences here.**
2. a count still while members are IDENTICAL — genuinely unchanged. **36 of 38 rows.**
3. a count still, members identical, and a regression INSIDE a member. **Measured: 1, and only
   because the clause reports its evidence verbatim.**

The third is a limitation of this instrument and is recorded as one. A partition over node
outcomes cannot subdivide an already-failing node, so a clause that asserts over a derived
population is only as informative as the evidence it prints — and the repair, if one is wanted,
is a count the clause itself ratchets, not a finer rule here.

---

## 6. WHAT MOVED IN THE INSTRUMENT, AND WHY

`survey/emit_suite_causes.py` only. Nothing under `codegen/`, `src/adcp/` or `tests_emit/` was
touched; both regressions are reported, neither is repaired.

* **`--against CAUSES_JSON`** — the cause-keyed transition diff, writing `transitions.txt` and
  `transitions.json`. `emit_suite_delta` diffs the same runs' failure SETS and names new
  failures; it does not group by cause and does not claim to, so this question had no
  instrument. `HELD` is a count, `ARRIVED`/`LEFT` are node ids, and a cause with both is
  flagged `MOVED` **however still its count**.
* **`head` in `causes.json`** — the sha, so a figure is attributable. It states in its own value
  when `--run` points outside the reading checkout, because `git rev-parse` answers for the
  working directory and would otherwise name the wrong tree with full confidence while reading
  another worktree's reports — which is how the BEFORE row above honestly reads *"not recorded
  — this run predates `--against`"* rather than inheriting this run's sha.
* **two REGRESSION rules**, §4. Read FIRST, so a clause that has just started failing is not
  absorbed by a standing cause whose quotation it happens to share.

**The diff was self-checked before it was trusted.** Run against the BEFORE reports with the
BEFORE partition as `--against`, it reports 244 → 244, 0 arrived, 0 left, 36 causes, 0 moved —
a diff of a run against its own partition, which must be empty and is.

---

## 7. WHAT THIS CHANGES FOR THE REPAIR ORDER

§6 of the prediction document stands unaltered — none of its seven repairs moved, because every
cause it names is held. Two additions, both at the top on failures-per-action:

1. **Regenerate the domains `.pyi` mirror.** 1 failure here, 13 `mypy` errors inside another,
   and it is the shape CLAUDE.md names: a generated artifact older than the emission it
   describes. It is also the cheapest, being wholly derived.
2. **`4qif`'s two-level shape** remains on hold and is now measured red rather than predicted
   red, confined to `AssetVariant`.

**And the gate CLAUDE.md asks for has a fourth claimant.** §6 counted 33 of 244 as "a generated
artifact absent, stale, or older than the thing it describes" across `absent-compat-module`,
`adapter-table-stale`, `stale-verdict-artifact` and `absent-bundle-provenance`. The stub mirror
is the fourth, and it is the first of them to have **regressed** rather than stood still — which
is the argument for the gate rather than for a fifth row in a table. Here the gates existed and
nothing ran them at the landing; a gate nobody runs is the same outcome as a gate nobody wrote.

---

## 8. §4(b) REPAIRED, AND §7's "CHEAPEST, BEING WHOLLY DERIVED" WAS HALF WRONG

**THE DERIVATION EXISTED AND THE PRODUCER DID NOT.** §7 ranked this repair first on
failures-per-action because the stubs are a function of the tree. They are — but *"regenerate"*
presumes something to run, and **nothing in this repository wrote these 110 files.** Measured:
`codegen.mirror.beside()` returns exactly one entry, `domains/__init__.py`; `codegen/mirror/`
holds no `.pyi` text; no module under `codegen/`, `survey/` or `scripts/` writes one
(`survey/regenerate.py:460` only *unlinks* `*.pyi`, and at a different glob); and
`python -m survey` lists no instrument for it. The 110 landed at `80b76ae93` from a producer that
left nothing behind. So the mirror's own header — *"IT IS STILL EMITTED, which is the half that
matters for staleness"* — is true of the finder it describes and was never true of the stubs
beside it, and §7's row should have read **write the producer, then run it**.

The producer is now `codegen/mirror/stubs.py`, and `--check` is the half a gate calls: it reports
the drift, writes nothing, and exits non-zero.

**IT IS FAITHFUL, AND THAT IS MEASURED RATHER THAN ASSERTED.** A fresh derivation over the
shipped set reproduces **109 of 110 byte-identically**. The one file that moved is the one §4(b)
named. A generator whose first run rewrote all 110 would have proved nothing about the 11.

**AND THE CLAUSE UNDERSTATED ITS OWN FINDING BY 3×, which is §5's third kind one level down.**
The stub had drifted in BOTH directions at once:

| direction | what the clause asks | names |
|---|---|---|
| too wide — advertised, not bound | *"this type-checks an import that raises"* | **11** |
| too narrow — bound, not advertised | *"a consumer importing it is told it does not exist"* | **34** |

The clause asserts too-wide FIRST, so `assert not too_narrow` was never reached and the reported
figure was 11. Both halves are one landing's two faces again: the 11 are the wrappers the
distribution removed, the 34 are the arms it added. **A clause that collects two findings and
asserts them in sequence reports the first and hides the second**, however complete its
collection — the same shape as §5, where an already-red node absorbed 13 new errors invisibly.
`Report.changed` carries both directions per file for that reason.

### The other three failures in that file are NOT the mirror's, and one is not the promotion's either

Read off the pre-landing run's own `outcome` field (`test-results/the-244/causes-run/junit/chunk-074.json`),
which is §4's method and the only one that separates a regression from a clause that was already red:

| clause | before | after | verdict |
|---|---|---|---|
| `test_every_name_a_stub_advertises_is_a_name_the_runtime_binds` | **passed** | failed → **now passes** | the regression; **REPAIRED** |
| `test_every_name_the_surface_exports_resolves_at_exactly_one_domain_name` | failed | failed | **already red**, message byte-identical |
| `test_a_caller_can_name_the_branch_a_union_handed_it` | failed | failed | **already red**, message byte-identical |
| `test_every_class_the_tree_declares_is_reachable_at_one_domain_path` | failed | failed | **already red**; only `classes declared` moved, 3,149 → 3,178 |

**THE FIRST AND THIRD ARE ONE DEFECT, NOT TWO**, and `name_conflicts` already holds it with a
prescribed repair — bucket **(iii)**, 4 rows, *"MINTED alias on an emitted name — DROP THE
ALIAS"*:

```
word          TargetingOverlayGeoProximityItemGeometry
resolves_to   adcp.types._schemas.core.targeting.ObjTypeCoordinates
owed          false          <- nobody upstream publishes it; we minted it
collides_with core/targeting.json#/properties/geo_proximity/items/oneOf/2
```

The minted alias wins the binding, so the union branch at `oneOf/2` is the one class of 3,178
that no domain path reaches. One cause, two clauses: the per-name clause sees the contest, the
every-class clause sees the loser.

**AND IT IS NOT THE CROSS-DOMAIN PROMOTION'S SUBJECT — the ruling says so itself.** §2's index row
for OPTION A closes with *"**§4's 2026-10-30 clause is NOT amended, because it answers a different
question**: … a COLLISION tie-break about which claimant keeps a SPELLING inside one module, not a
rule about which module an entry lives in."* Both claimants here are in **one module**,
`core.targeting`. The promotion decides a cross-domain entry's home; it does not arbitrate this.

So the clause's failure is **neither the mirror's nor the promotion's**, and it is left untouched —
but for a third reason as well, which is the one that would survive being wrong about the first
two: the repair is in the ALIAS layer, and `catalogue_a` is regenerating the tree that layer is
joined against. Were the promotion to dissolve this collision as a side effect — if a shape layer
moved `ObjTypeCoordinates` out of `core` — the repair would be void. L2/L2A were not measured,
so that cannot be excluded here, and either way the action is the same: **sequence it after**.

### What this repair does not cover, stated rather than left to be rediscovered

The CONTENT of every stub is derived. The **MEMBERSHIP** is still the shipped set of 110 files,
because the rule that chose them was *"the modules the shipped package imports"* — a population
belonging to `survey/machinery_demand` and `survey/import_demand`, which range over upstream's
kept machinery and not over the emitted tree. So this producer repairs a **stale** stub and cannot
notice a **missing** one; a mirror module the machinery newly imports still surfaces as `mypy`'s
`import-not-found`, which is the 111-error shape `80b76ae93` was about in the first place.

Two gate seams are also left open, both outside this change's scope and both the reason §7's
fourth claimant is an argument for a gate:

1. **No instrument entry.** `python -m survey` does not list this producer, so the index that
   CLAUDE.md calls the first stop still cannot answer *"what regenerates the stubs"*. Registering
   it moves `survey/instrument_map` and `CLAUDE.md`.
2. **No emit-time byte-compare.** `codegen.mirror.beside()` does not carry the stubs, so
   `tests_emit/test_emit.py`'s compare of the committed tree against a fresh run does not cover
   them — which is exactly why 11 names shipped. Making it cover them means the stubs become a
   function of the emission RECORD rather than of `vars(module)` at runtime, and the clause grades
   the latter; that is a design decision in `codegen/emit.py`, not a line to add.
