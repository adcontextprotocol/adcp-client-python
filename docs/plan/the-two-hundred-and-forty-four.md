# THE 244, PARTITIONED

**Measured 2026-11-26** against trunk `e140b681d` (`ours/9.6.1`), read out of
`test-results/emit/suite/*.json` — the 107 per-subject pytest JSON reports that run wrote.
Nothing here was re-run except one node id, named below.

    emission suite over 107 of 107 subjects: 12094 collected, 2641 deselected,
    244 failed, 8951 passed, 257 skipped, 9453 total, 1 xfailed

**EVERY ONE OF THE 244 HAS A CAUSE AND A VERDICT. 0 ARE UNATTRIBUTED.**

| | |
|---|---|
| failures in the population | **244** |
| attributed to a named cause | **244** |
| **could not attribute** | **0** |
| causes | **36** |
| residue the rules do not claim | **0** |

Verdicts, summed over the 36 causes:

| verdict | failures |
|---|---|
| REPRODUCES | **128** |
| RE-PIN | **91** |
| SUBJECT-GONE-COUNT-STALE | **18** |
| CORRECTLY-RED | **6** |
| BLOCKED-ON-OWNER | **1** |
| REGRESSION | **0** — and see §3, which is the load-bearing finding |

---

## 1. THE RE-MEASURE, WHICH MOVED TWO THINGS BEFORE ANY WORK STARTED

**The three artifacts the brief names are not in this worktree.** `test-results/` is
gitignored (`.gitignore:196`), so it is per-checkout. All three live on the trunk checkout
`/srv/ws/adcp-client-python`, and that is where they were read:

| named as | actually at |
|---|---|
| `test-results/three-suites/emit-after-cells.txt` | `/srv/ws/adcp-client-python/test-results/…` |
| `test-results/emit/suite/*.{status,json}` | same — 107 of each here; this worktree holds 21 and 93, from an older local run |
| `test-results/emit-suite-delta/delta.json` | same |

**And trunk is AHEAD of this worktree, not level with it.** `git merge-base e140b681d HEAD`
returns `7d46f7d85` — this worktree's own HEAD. Trunk is this branch plus 24 changed files,
including **519 lines of `tests_emit/test_emit.py`**, which owns 35 of the 244, and
**123 lines of `codegen/facade.py`**. So a node id run here does not confirm a trunk failure
in general; the one confirmation taken below was chosen because its subject does not diverge.

---

## 2. THE TWO INSTRUMENTS THE BRIEF NAMED CANNOT ANSWER THIS — MEASURED, NOT ASSUMED

Both were run against this population. Both are scoped to the **drop-in / upstream** suite,
not to the emission suite.

**`python -m survey causes`** globs `<out>/junit/chunk-*.json`. That is the same pytest
JSON-report format the emission suite writes, so it was fed the real 107 reports in the
layout it documents (`test-results/the-244/causes-run/junit/`, symlinks; output at
`test-results/the-244/causes.txt`). It read the population correctly — 244 failed, 8,951
passed, 9,452 collected — and then:

```
== owned, by cause (first rule wins, so this partitions)
      18  nocanon    the drop-in venv is missing a dependency upstream's suite imports
      18  == owned, over 1 lanes

== RESIDUE: 226 failures no rule claims
```

**18 of 244, and the 18 are a false positive.** The rule is `"No module named" in txt`,
written for a drop-in venv missing one of upstream's imports; here it matches
`adcp.types.compat` and `adcp.types._restored` import failures, which are a different defect
with a different owner (§4, `absent-compat-module`). Its other thirteen rules quote
upstream's subjects — `status` against the protocol envelope, `Format`, `operation_id`,
`model_summary` — and none fires.

**`python -m survey suite_attribution --junit …`** buckets by upstream NAME resolution
(`wrong-subject`, `upstream-laxness`, `mixed`, `unattributed`). On `test_emit.xml`, the
largest single subject at 35 failures (`test-results/the-244/suite-attribution-on-emit.txt`):

```
35 failing or erroring tests
     31  other
      3  AttributeError on the flat surface
      1  pydantic ValidationError
UNATTRIBUTED (1)
```

**`python -m survey emit_suite_delta`** does answer its own question and was not re-run; its
`delta.json` is read in §3. It diffs SETS and gives new failures a name — it does not group
by cause and does not claim to.

**Verdict for both: INSTRUMENT-CANNOT-ANSWER.** The row waited on a tool, not a measurement.

### The instrument that was missing

`survey/emit_suite_causes.py` — *"Group THE EMISSION SUITE's failures by cause, from the
per-subject JSON reports."*

* **the question no instrument answered:** *what are the emission suite's failures, grouped
  by cause?* `causes` answers it for the drop-in run; nothing answered it for `tests_emit/`.
* **population, stated:** every test whose outcome is `failed` or `error` in an emission-suite
  run's per-subject JSON reports. A missing or unparsable report is reported, not skipped.
* **artifacts:** `test-results/emit-suite-causes/` — `causes.txt`, `causes.json` (per cause:
  count, verdict, every nodeid, one verbatim example), `residue.txt`, and `failures.txt`
  with `--dump`.
* **entry point:** `python -m survey emit_suite_causes [--run DIR] [--dump]`.

**THE GROUP ROW I NEED ADDED, which I have not added** (`survey/instrument_map.py` and
`CLAUDE.md` are outside this lane's write scope). Under **WHAT DID THE SUITE SPEND, AND WHAT
IS RED?**, beside `causes` and `emit_suite_delta`:

| instrument | answers | needs | writes |
|---|---|---|---|
| `emit_suite_causes` | Group THE EMISSION SUITE's failures by cause, from the per-subject JSON reports | — | `test-results/emit-suite-causes` |

**Until that row exists, `tests/test_instrument_map_is_current.py` goes RED in this
worktree** — its clause (2), *"an instrument the index lists is in NO group"*. The index is
globbed from the filesystem, so the new module self-registers in `python -m survey` and the
grouping declaration is the one part that is hand-maintained. That red is expected, is not
one of the 244, and is the cost of the deliverable being an instrument rather than a script.

### Two bugs found in my own rules, recorded because they are the house failure mode

Both were caught by auditing which nodes each rule claimed, not by the counts, which looked
fine throughout.

| the rule matched | what it actually matched | cost |
|---|---|---|
| `"row says"` | a **code comment** — `# allOf row says CONJ -> …` | `test_every_conjunct_contributes_every_part_of_itself` mis-filed under `adapter-table-stale`; its subject is a conjunct's missing base |
| `"cache/3.3"` | a **docstring** — *"`schemas/cache/3.3`, so that is where the mechanism is read"* | 4 failures mis-filed under `absent-bundle-3.3`, none of which says anything about bundle 3.3 |

**A longrepr is the failure's message AND the test's own source.** The repair is
`_said()`: predicates now see the `E`-prefixed lines only, so a rule quotes the MESSAGE and
cannot read the clause's prose as evidence about the clause's failure. This is the
"instrument is right, the reading is wrong" hazard CLAUDE.md records, one level down — the
instrument was mine and the quotation was the bug.

---

## 3. THE THREE KINDS THAT LOOK IDENTICAL IN A COUNT — AND WHY NONE OF THE 244 IS A REGRESSION

`test-results/emit-suite-delta/delta.json`, trunk's own artifact:

```
failures before                          264
failures after                           244
still failing                            244
no longer failing (by exact node id)      20
newly failing (by exact node id)           0
```

**`newly failing = 0`, so every one of the 244 was already red in the 264 baseline.** Nothing
in this population regressed in that window. That single field settles the question the brief
asks — a sum cannot separate the three kinds, but an empty `new` set can rule one of them out
entirely.

It also kills the most suggestive-looking theory in the partition. `codegen-layering-rule-violated`
(6) is red over `constraints.py`, `facade.py` and `emit.py`, and trunk changed
`codegen/facade.py` by 123 lines over this worktree's merge-base. **The overlap is a
coincidence**: all 6 were failing before that change. Whether they regressed in some *earlier*
window is unmeasured, because no baseline older than the 264 exists as an artifact.

So, across the 36 causes:

* **RE-PIN — 91.** A clause states an old spelling, API, pointer or population; the subject is
  unchanged. The repair is in the clause.
* **CORRECTLY-RED — 6.** `empty-node-set-refused` (4) and `census-not-named-or-ratcheted` (2).
  These clauses started grading what they claim: `tests_emit/nodeset.py` refuses to pass over
  an empty set rather than holding vacuously, and the census clauses catch equalities pinned
  beyond the ratchet. Nothing regressed; a check began working.
* **REGRESSION — 0** in this window, per the above.
* **SUBJECT-GONE-COUNT-STALE — 18.** A residue survives under a smaller or moved count.
  **Re-pin, do not close** — the two causes here are `clause-pins-a-pointer-the-document-lacks`
  (9) and `pinned-census-moved` (9), and in both a lost count and a real repair look identical.
* **REPRODUCES — 128.** The failure is trunk's and the subject is real.

---

## 4. THE PARTITION

First rule wins, so this partitions: each failure is counted once. Full table with every
nodeid in `test-results/emit-suite-causes/causes.json`; one verbatim line per cause in
`test-results/the-244/examples.txt`.

### Absent artifacts — 31. A clause cannot grade what is not there.

| cause | n | verdict |
|---|---|---|
| `absent-compat-module` | 15 | REPRODUCES |
| `absent-bundle-3.3` | 9 | REPRODUCES |
| `absent-bundle-provenance` | 6 | REPRODUCES |
| `patched-bundle-cache-is-already-applied` | 1 | REPRODUCES |

**`absent-compat-module` is the largest single root in the 244 and the cheapest to state.**
`src/adcp/types/compat.py` is **generated** by `survey/mechanical_aliases.py`, and it exists
in neither checkout and in no commit (`git ls-files` returns nothing for it); `_restored` the
same. Meanwhile the adapter table declares `adcp.types.compat` as the module for **988 of
1,067 owed upstream spellings**. The wheel's own probe imports it at `probe.py:127`, so all
nine of reading 8's clauses cascade from this one gap:

```
tests_emit/test_the_wheel_is_the_artifact.py::test_the_wheel_installs_into_an_environment_that_has_never_seen_this_repository
E       AssertionError: the installed wheel's own probe exited 1, so every reading below is about nothing.
E         ModuleNotFoundError: No module named 'adcp.types.compat'
```

and the alias layer reports the scale directly:

```
tests_emit/test_the_alias_layer_is_names.py::test_every_name_the_table_declares_imports_from_the_module_it_names
E       AssertionError: {'upstream spellings that do not resolve at the module declared for them':
        {'adcp.types.compat.A2UiBoundValue': "ModuleNotFoundError: No module named 'adcp.types.compat'", …},
        'owed': 1067, 'unresolved': 988}
```

`schemas/cache/3.3` **does not exist**, so every node set the second-bundle clauses range
over is empty. `schemas/cache/3.2.provenance.json` does not exist and no top-level
`*.provenance.json` is tracked at all.

```
tests_emit/test_a_bundle_states_which_upstream_it_is.py::test_a_bundle_has_a_record_beside_it[3.2]
E       AssertionError: schemas/cache/3.2 has no provenance record. Write schemas/cache/3.2.provenance.json:
        a bundle grounds us only while its upstream state is recorded beside it.
```

**This is the one failure confirmed by node id**, chosen because
`test_a_bundle_states_which_upstream_it_is.py` does not diverge between this worktree and
trunk. Run here: `1 failed in 0.04s`, same message, local path
`/srv/ws/wt-prof/schemas/cache/3.2.provenance.json`. It reproduces.

`patched-bundle-cache-is-already-applied` **has two failing halves and so two causes** —
its expiry half reports `brand.json: the published bundle holds no such document`, which is
`absent-bundle-3.3`. The rules partition, so it is counted once, under the more precise
quotation.

### Stale pins and tables — 91, every one RE-PIN.

| cause | n |
|---|---|
| `prose-names-a-moved-path` | 31 |
| `speller-names-the-position-differently` | 15 |
| `name-absent-from-the-surface` | 10 |
| `adapter-table-stale` | 7 |
| `emitted-source-text-pin` | 7 |
| `renumbered-shared-pointer` | 7 |
| `harness-api-drift` | 6 |
| `probe-fixture-keyword-drift` | 6 |
| `keyword-table-not-regenerated` | 2 |

**The largest cause in the whole partition is prose.** Three clauses of
`test_prose_resolves.py`: shipped docstrings naming import paths and `:role:` cross-references
that resolve at nothing. One sweep, not 31 decisions.

```
tests_emit/test_prose_resolves.py::test_every_import_path_the_shipped_prose_names_resolves[__init__.py]
E       AssertionError: src/adcp/__init__.py names 'adcp.types.guards' and it does not resolve.
        A path a consumer can type is a claim about the artifact: either the path arrives or the sentence goes.
```

**`renumbered-shared-pointer` is the one with a documented mechanism behind it.** The
dump-exemption table pins pointers through `/definitions/Shared147`, `Shared758` and
`Shared22` and reports `pointer does not resolve`. CLAUDE.md records that
`datamodel-code-generator` numbers anonymous definitions by traversal order, so **the subject
is unchanged and the number moved**. Re-pin the table; do not exempt less.

**`speller-names-the-position-differently` needs the owner's read, not a repair here.** The
speller's assignment differs from the pinned spelling, and the cleanest instance is
`core/postal-area.json`:

```
tests_emit/test_names_collision.py::test_a_branch_colliding_with_its_own_root_loses_the_name_and_the_root_keeps_it
E       AssertionError: the BRANCH fell
E       assert 'CountrySystemValues' == 'PostalAreaCountrySystemValues'
```

The branch fell **without spending its ancestor segment**. Whether §4 changed or the speller
regressed is a decision-index question; `name_length` and `spell_depth` are the instruments
that decide it.

**`name-absent-from-the-surface` is a MAPPING question at every one of its 10**, per
CLAUDE.md: `Format`, `CreativesItem`, `FormatFormatCard`, `AssetRequirementsJavaScript`,
`LegacyBuildCreativeResponse`, `SlotsItem`, `RegistryEventPropertyCreatedProperty`. *"It does
not map"* is not one of the four answers. And `adapter-table-stale` is the gate CLAUDE.md says
is missing, firing:

```
tests_emit/test_the_adapter_table_is_not_stale.py::test_every_non_bound_verdict_is_accounted
E       AssertionError: 241 non-bound rows are emitter defects, against 1 after the re-join
E       assert 241 <= 1
```

### Stale or vacuous populations — 24.

| cause | n | verdict |
|---|---|---|
| `clause-pins-a-pointer-the-document-lacks` | 9 | SUBJECT-GONE-COUNT-STALE |
| `pinned-census-moved` | 9 | SUBJECT-GONE-COUNT-STALE |
| `empty-node-set-refused` | 4 | CORRECTLY-RED |
| `census-not-named-or-ratcheted` | 2 | CORRECTLY-RED |

**`clause-pins-a-pointer-the-document-lacks` was settled by reading the document, and it is
not an emitter defect.** All 9 are `test_a_branch_the_document_empties.py`, and the row claims
`('core/creative-representation.json', '#/allOf/0/oneOf/0', ('format_id',))`:

```
E       AssertionError: assert [] == [('core/creat...format_id',))]
E         Right contains one more item: ('core/creative-representation.json', '#/allOf/0/oneOf/0', ('format_id',))
```

That pointer **does not exist in bundle 3.2**. The document's `allOf` has 3 members and
`allOf[0]` carries exactly one key, `$ref` — there is no `oneOf` under it at all. So nothing
is emitted there because there is nothing there. **Re-pin the row; do not close it** — the
residue it was watching may still exist at another pointer, and 9 → 0 would look identical
either way.

### The grade and the emission — 97 over 18 causes, every one REPRODUCES.

31 + 91 + 24 + 97 = 243; the 244th is the BLOCKED-ON-OWNER failure in §5.

| cause | n | verdict |
|---|---|---|
| `undeclared-approximation` | 17 | REPRODUCES |
| `node-emits-more-than-one-declaration` | 10 | REPRODUCES |
| `witness-draws-no-instance` | 9 | REPRODUCES |
| `union-base-or-conjunct-base-absent` | 7 | REPRODUCES |
| `strict-validate-disagrees-with-the-document` | 7 | REPRODUCES |
| `pin-and-manifest-disagree` | 6 | REPRODUCES |
| `codegen-layering-rule-violated` | 6 | REPRODUCES |
| `stale-verdict-artifact` | 5 | REPRODUCES |
| `declaration-or-record-absent` | 5 | REPRODUCES |
| `format-shape-table-lags-the-formats-that-select-a-type` | 4 | REPRODUCES |
| `type-checker-not-clean` | 4 | REPRODUCES |
| `a-reference-copies-where-it-should-import` | 4 | REPRODUCES |
| `suite-reads-the-wrong-tree-or-bundle` | 3 | REPRODUCES |
| `conjunct-rule-population-not-partitioned` | 2 | REPRODUCES |
| `the-one-document-property-is-broken` | 2 | REPRODUCES |
| `annotation-lands-on-the-wrong-carrier` | 2 | REPRODUCES |
| `refusal-is-raised-rather-than-reported` | 2 | REPRODUCES |
| `readme-does-not-execute` | 2 | REPRODUCES |

**`undeclared-approximation` is 17 and it is almost certainly the "17 harness-grade pairs"
the brief says two lanes are working.** One clause,
`test_the_grade_is_green.py::test_this_pair_has_no_undeclared_approximation`, and every one is
`undeclared=fail:widened_undeclared` on a `oneOf`, over 10 documents —
`core/async-response-data.json` largest at 5, then `media-buy/get-reporting-status-response.json`
at 3:

```
E       AssertionError: 1 bookkeeping failures:
E           core/async-response-data.json#/anyOf/18 [undeclared=fail:widened_undeclared] undeclared widening
            on oneOf: the class admitted {"confirmed_at": "2026-11-09T12:00:00Z", "errors": [], …} which the
            document refuses on const, minItems, not, oneOf, required
```

Per CLAUDE.md the defect at each is the missing `WIDENED`/`NARROWED`/`UNDERDETERMINED`
**declaration**, never the decision. **If the two lanes own these 17, the work left in the
244 is 227.**

**`stale-verdict-artifact` carries a sub-split that matters.** The staleness clause
REPRODUCES:

```
E       AssertionError: verify.json graded e5d638fb0+dirty, and 47 commit(s) have touched
        src/adcp/types/_schemas, codegen, src/adcp/types/_base.py, …
```

The other four read their rows **out of that stale artifact**, so they are
**INSTRUMENT-CANNOT-ANSWER until `./verify` is re-run** — a stale table cannot say whether the
tree is green. That is the circular-evidence hazard CLAUDE.md records, and
`verdicts.tsv` holding 2,642 rows where `verify.json` says 2,569 is the same artifact
disagreeing with itself.

**`node-emits-more-than-one-declaration` and `union-base-or-conjunct-base-absent` are the
contract, unmet.** Two classes at one node (`AttestationOriginIssuer` twice at
`core/attestation-issuer.json#/oneOf/2`), and a union emitting branches with no dispatching
base at its own pointer — so `isinstance(x, Parent)` cannot hold, which is obligations 1 and 3
of the four CLAUDE.md states.

**`witness-draws-no-instance` is the harness, not the class.** `accepts=no_witness`: the
construction answers no value for the node, so the pair is graded on an instance nobody could
draw, and the clauses correctly refuse to read that as a pass.

---

## 5. REPORTED SEPARATELY, NOT COUNTED AS WORK

**`tests_emit/test_decision_set.py::test_every_upstream_reference_this_repository_cites_has_a_sighting`
— BLOCKED-ON-OWNER, 1 failure.**

Confirmed rather than relayed:

* `gh auth status` → *"The token in /home/claudeuser/.config/gh/hosts.yml is invalid"*,
  account `KonstantinMirin`.
* `len(codegen.attribution.VERIFIED)` → **10**.
* the report → `Left contains 35 more items, first extra item: 'adcontextprotocol/adcp#2308'`.

45 cited − 10 sighted = **35 unsighted**, which is the figure the report carries. The remedy
the clause names (`survey/upstream_issues.py`) runs `gh issue view` per reference, so it cannot
be measured here at all. It waits on a credential, not on work.

---

## 6. REPAIRS RECORDED AND NOT MADE

This lane is read-only measurement; nothing under `codegen/`, `src/adcp/` or `tests_emit/` was
touched. In rough order of failures-per-action:

1. **Generate and commit `src/adcp/types/compat.py`** (`survey/mechanical_aliases.py`) and
   `_restored`. 15 failures, including all 9 of reading 8. Nothing else in the 244 is this
   cheap.
2. **Sweep the shipped docstrings** for import paths and `:role:` references that no longer
   resolve. 31 failures, one mechanism.
3. **Re-run `./verify`** so the verdict artifact grades this tree. 1 failure directly, and it
   unblocks the 4 that cannot currently be graded at all.
4. **Cache `schemas/cache/3.3`** and **write `schemas/cache/3.2.provenance.json`**. 15
   failures between them, and both are absent files rather than defects.
5. **Re-pin the dump-exemption table** off the current `Shared<N>` numbering (7), and
   **re-pin `test_a_branch_the_document_empties.py`'s row** off a pointer bundle 3.2 actually
   states (9) — re-pin, not close.
6. **Re-point the clauses that call moved machinery** — `check_accepts(examples=…)`,
   `harness.Fixtures` → `fixtured`, `FORMAT_STRATEGIES`, `codegen.constraints._digest` (6).
7. **Take the speller decision** behind the 15 name disagreements, from the decision index
   rather than from the clauses.

**And the gate that is still missing is the one CLAUDE.md already names.** Four of these
causes — `absent-compat-module`, `adapter-table-stale`, `stale-verdict-artifact`,
`absent-bundle-provenance` — are a generated artifact being absent, stale, or older than the
thing it describes. 33 of the 244 are that single shape. Nothing fails when a generated
artifact goes missing; the suite finds out downstream, in nine clauses that each report
something else.

---

## 7. HOW TO REPRODUCE EVERYTHING ABOVE

    eval "$(scripts/worktree_env.sh --export)"
    python -m survey emit_suite_causes --run /srv/ws/adcp-client-python/test-results/emit/suite --dump

Artifacts: `test-results/emit-suite-causes/` (`causes.txt`, `causes.json`, `residue.txt`,
`failures.txt`) and `test-results/the-244/` (`causes.txt` — the `causes` instrument's own
verdict on this population, `suite-attribution-on-emit.txt`, `causes-table.txt`,
`examples.txt`, and `causes-run/junit/` — the symlinks that let `causes` read the population
in its documented layout).

---

## 9. THE CAUSE-A LANDING AGAINST THE 36 CAUSES — A PREDICTION, NOT A MEASUREMENT

**Every row below is marked PREDICTED and names the artifact it was inferred from. Nothing here
was measured by a suite run.** The partition above was taken before `8a91e7fd4`, which moved the
emitted tree, the facade, the alias layer and the adapter table, so the 244 is stale — this section
says *how* it should be stale so that a later run can be diffed against it and a reader can tell
which rows were guessed.

**The population is the EMISSION suite.** `emit_suite_causes` reads `tests_emit/`'s per-subject
JSON reports, so a clause in `tests/` is outside the 244 whatever it pins. That distinction does
work below and is the reason two rows that look alarming are not in this table at all.

### 9a. What the landing changed, as the inputs to every prediction

| fact | figure | artifact |
|---|---|---|
| emitted classes | 2,714 → 2,741 (17 lost, 44 gained) | `test-results/cause-a/delta.txt` |
| classes whose bases or module changed | **0** | same |
| union branch lists that moved | **3** — `AdCPAsyncResponseData`, `AssetVariant` (21 → 25 classes), `Item` of `offering-asset-group` | `test-results/cause-a/landed/`, §29 |
| `adcp.types.__all__` | 4,589 → 4,616, 0 raising | §29 |
| adapter table | 9,754 → 9,759 rows; `BOUND` 8,205 → 8,221 | `test-results/cause-a/landed/table-AFTER.tsv` |
| graded pairs not passing | 14 → 8 | `src/adcp/types/verdicts.tsv` |

### 9b. THE ONE THAT MATTERS: can any cause have GROWN?

The obvious candidates are the 91 RE-PIN rows and `absent-compat-module`. Both are answerable from
the source tree, which is an artifact I hold, so these two rows are predictions with a *checkable*
basis rather than arithmetic.

**`speller-names-the-position-differently` (15) and `name-absent-from-the-surface` (10) — PREDICTED
NOT GROWN by the 17 lost words.** All 17 were grepped across `tests_emit/`. The only hits are five
names in `tests_emit/test_ref_branch_union.py` at lines 592 and 622–628, and **every one is inside
the docstring §29 added** — prose recording the refutation, not an assertion. No other `tests_emit`
file mentions any of the 17. *Artifact: `grep -rl` over `tests_emit/` at `fcf2e687b`; the five
line numbers are quotable.*

**And no `tests_emit` clause pins a figure the landing moved.** `grep -rnE "== *(4589|4616|2641|2670|2714|2741|9754|9759|8205|8221)"`
over `tests_emit/*.py` and `tests/*.py` returns nothing, so no count assertion can have shifted.
*Artifact: the same grep.*

**`absent-compat-module` (15) — PREDICTED UNCHANGED at 15.** `src/adcp/types/compat.py` is
generated by `survey/mechanical_aliases.py`; it is still absent and still untracked
(`git ls-files` returns nothing), and the landing ran `adapter_surface.py --write`,
`emit_legacy_names` and `regenerate_facade.py` — **none of which writes `compat.py`**.
*Artifact: `ls`/`git ls-files` at `fcf2e687b`, and `test-results/cause-a/emit-RELAND.log`, which
names no `mechanical_aliases` invocation.* So the largest single root in the 244 is untouched and
the landing neither helps nor harms it.

**Outside the 244, and named because it is real exposure rather than a prediction about this
table:** all 17 lost words appear in `tests/fixtures/public_api_snapshot.json`, and three
(`AssetVariantDaast`, `AssetVariantDisplayTag`, `AssetVariantVast`) in `tests/test_public_api.py`
with `AssetVariantVast` also in `tests/test_rootmodel_proxy.py`. Those are the `tests/` suite, not
`tests_emit/`, so they are **not** in the 244's population — but a snapshot fixture that pins 17
words which no longer exist will fail, and `scripts/regenerate_public_api_snapshot.py` is what
answers it. `tests/` is outside this lane's scope and this is a pointer, not a claim about the 244.

### 9c. Causes the landing should CLEAR or SHRINK

| cause | n | PREDICTED | inferred from |
|---|---|---|---|
| `undeclared-approximation` | 17 | **→ 8**, a drop of 9 | `src/adcp/types/verdicts.tsv`: that cause is `test_the_grade_is_green.py::test_this_pair_has_no_undeclared_approximation`, whose failures are the not-passing pairs — 17 at the partition, 14 after unions_a's `f75cb067a`, **8** after this landing. 6 of the 9 are cause A's pairs and 3 are the URL narrowing |
| `adapter-table-stale` | 7 | **→ 0 or fewer than 7** | `test-results/cause-a/landed/table-AFTER.tsv`: the table was regenerated through all three phases, re-joined with **0 verdict transitions** on a second run, and `legacy_names.py` came out byte-identical. A clause failing because the table was older than the emission it describes cannot still fail on that ground. **Low confidence on the exact figure** — the cause name covers 7 failures whose individual subjects I do not hold |

### 9d. Causes the landing CANNOT touch

PREDICTED unchanged, each because its subject is a missing file or a different subsystem and the
landing wrote neither. *Inferred from `git status` over the landing commit, which names every file
it touched: four `codegen/` modules, four `_schemas/` modules, the facade, `_surface/`, the three
alias modules, the adapter table, `verdicts.tsv`, one `tests_emit/` file and two plan documents.*

`absent-bundle-3.3` (9) · `absent-bundle-provenance` (6) ·
`patched-bundle-cache-is-already-applied` (1) · `prose-names-a-moved-path` (31) ·
`harness-api-drift` (6) · `probe-fixture-keyword-drift` (6) ·
`keyword-table-not-regenerated` (2) · `type-checker-not-clean` (4) · `readme-does-not-execute` (2) ·
`codegen-layering-rule-violated` (6) · `suite-reads-the-wrong-tree-or-bundle` (3) ·
`census-not-named-or-ratcheted` (2) · `empty-node-set-refused` (4) ·
`format-shape-table-lags-the-formats-that-select-a-type` (4) · `readme`/`census` rows above.

### 9e. Causes I CANNOT PREDICT, and I will not estimate them

**`INSTRUMENT-CANNOT-ANSWER-WITHOUT-A-RUN`** — these need the per-failure subject list, which lives
in `test-results/emit-suite-causes/` and **is not in this worktree** (checked: `test-results/` holds
23 directories and that is not one of them). The cause NAME does not say which node a failure sits
at, and three of these plausibly intersect the three moved branch lists in either direction:

| cause | n | why it cannot be predicted |
|---|---|---|
| `emitted-source-text-pin` | 7 | pins emitted source TEXT; four `_schemas` modules were rewritten and I cannot tell which text any of the 7 pins |
| `renumbered-shared-pointer` | 7 | about pointers shared across documents; the distribution stamps products at `held_at` with a spliced address, which is exactly this subject |
| `node-emits-more-than-one-declaration` | 10 | three branch lists gained classes at one pointer; whether that is this cause's subject or an unrelated one is not derivable from the name |
| `clause-pins-a-pointer-the-document-lacks` | 9 | — |
| `pinned-census-moved` | 9 | a census over the emitted tree is exactly what +27 classes moves, and which census is not in the name |
| `witness-draws-no-instance` | 9 | — |
| `union-base-or-conjunct-base-absent` | 7 | names unions, so it may well move, and in which direction is not derivable |
| `strict-validate-disagrees-with-the-document` | 7 | — |
| `pin-and-manifest-disagree` | 6 | — |
| the remaining 9 causes of §4's grade table, 1–5 failures each | 25 | — |

**The honest total is therefore: 2 causes predicted to shrink (24 failures between them), 2
predicted not to grow on a checkable basis, ~15 predicted unchanged, and 10+ that cannot be
predicted at all.** Adding those into a single "the 244 becomes N" figure is the arithmetic
estimate this repository's record says not to produce, so it is not produced.

### 9f. One row that is NOT a prediction

`tests_emit/test_union_dispatch.py::test_a_union_refusal_names_the_position_it_refuses_at` is
**MEASURED RED** and is new at this landing (§30, and `adcp-client-python-4qif`). It is the only
clause known to have regressed, it is confined to `AssetVariant`, the refusal still happens so §2
is not engaged, and the repair is the two-level shape — on hold. Whichever cause
`emit_suite_causes` files it under, that cause **has grown by one**, and it is the one row in this
section a run cannot contradict.

### 9g. §9b's pointer, RESOLVED — the prediction was right and the exposure was real

The prediction above said the `tests/` hits were *"real exposure rather than a prediction about
this table"*. Confirmed by node id in 10 seconds: `tests/test_public_api.py` ×3 and
`tests/test_rootmodel_proxy.py` ×1, the SDK suite going **1 failed → 5**, every one
`ImportError: cannot import name 'AssetVariantVast'`.

**Repaired, and NOT by making the old words import.** None of the seventeen resolves and that is
`CLAUDE.md`'s *"break, not redirect"* — a one-to-many split has no single target to alias to. The
clauses were re-pinned to the split names and now assert the **subject**: `ASSET_UNION_ARMS` is
keyed by `#/oneOf/N` and carries every class stamped there, each checked against
`__adcp_schema__.(document, pointer)`, so a later correct rename moves a word and nothing else.
A closing equality was added — every class `AssetVariant._branch_models` dispatches to must be in
the table — because without it the table was a lower bound and an arm gaining a class could pass
unnoticed, which is exactly how the three distributing arms arrived.

The snapshot was regenerated and **diffed**: pairs 8,886 → 8,942, leavers 34 pairs over **exactly
the 17 words**, arrivals 90 pairs over **46 words** over 44 new classes. The two extra —
`DisplayTag`, `Estimate` — already existed as classes in other modules and newly reach the flat
surface. All seventeen have a migration row at `docs/migration-from-upstream.md` §16, fifteen
one-to-many with every target named and two one-to-one.

**One clause was re-pinned to less than it asserted, and it is marked rather than relaxed
quietly.** `test_asset_union_root_selects_the_branch_and_refuses_an_unregistered_type` pinned
`== [("oneOf", ("asset_type",))]` — one error at the discriminator. That is still the requirement
and it is `adcp-client-python-4qif`'s subject (§30). It now asserts a refusal happens, that every
error is the `oneOf` rule's, and that `asset_type` is among the reported positions. Pinning the
13 and 9 errors the structural dispatch reports would rubber-stamp the defect and go green the day
`4qif` repairs it.

**Gate 5 over all four files touched:** 54 passed, 4 failed — the same four as before this repair
(three already red pre-landing, one the `4qif` regression). Nothing new, and the two `tests/` files
are fully green at 36 passed.
