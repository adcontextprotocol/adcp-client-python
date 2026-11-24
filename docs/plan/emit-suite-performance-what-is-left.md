# What this performance work left unmeasured

**CLOSING STATE as of 2026-11-23, and these are the FINAL numbers.** A reader should not
have to diff commits to find where this ended up. Everything under "what is left" is a
PROPOSAL with its evidence named, not work in progress. Measurements are under
`test-results/`; the four instruments this work added are in `python -m survey` —
`suite_timing`, `suite_frames`, `suite_memory`, `emit_calls` — plus two recorder plugins
(`_suite_timing_plugin`, `_emit_counting_plugin`). `why_depth` and the other 40-odd
instruments predate this work.

## WHAT LANDED, final figures

| change | measured |
|---|---|
| `make gate` gets `EMIT_DIST` (`-n 12 --dist loadgroup`) | 2,641 pair tests, one process → **206 s**, sets identical, 0 outcomes changed |
| **`EMIT_JOBS` 6 → 8** | **1,579 s → 1,381 s**, identical 9,471 node ids and identical 301/8,912/257/1 |
| `_CHILD_SECONDS` 1800 → 420, `_COLLECT_SECONDS` 2100 → 480 | the bound was larger than the 600 s timeout, so it was never a bound; 13/13 `sessionfinished`, `node down` 0, 12,112 of 12,112 RUN |
| `_reaching` / `_borne` memoised | full-population emits 8 → 5 over the two files |
| `test_the_published_spelling_is_emitted.py` → `compiled()` | 87.7 s emit → a 0.14 s cache hit |
| `_compiled` → `lru_cache(maxsize=3)` | free by replay over 293 asks; ceiling 160 MiB of 4.35 GiB |
| the scheduler is **per-suite** | `PYTEST_DIST` keeps `loadfile` for `tests/`; `EMIT_DIST` is `loadgroup`. Unifying them reintroduces **156 errors** |

**THE SUITE IS 1,712 s AT `9b4d9b85a`**, measured under a loaded box (mean load1 48.1) and a
PRIVATE worktree environment. Every earlier figure here — 2,273 / 2,124 / 1,579 / 1,381 s —
is superseded for **two** reasons and not one:

* **the tree moved**: the tracker clause is gone, 110 `.pyi` stubs and the adapter re-join
  landed;
* **and every earlier figure was taken with the shared `.venv`, where a child process
  imports the SIBLING checkout's `adcp`.**
  `test_a_child_process_imports_this_worktrees_adcp` was among the failures in BOTH halves
  of the last pair and this lane never noticed. `make`'s `PYTEST := .venv/bin/pytest`
  cannot honour the per-worktree environment the guard demands, which is why that clause
  "has been red in every lane but the main checkout for the whole of it". Under
  `scripts/worktree_env.sh` with `PYTEST=<env>/bin/python -m pytest` the failure count moves
  **301 → 298**.

**So a figure taken in this worktree without that override is not a figure about this
worktree.** A two-way shard of the approximation subject is now implemented and measured —
pole −49 %, run −2.0 %, outcomes identical — in
`docs/plan/splitting-the-approximation-subject.md`.

**AND `loadgroup` IS 18 % OVER THE INCUMBENT, NOT 38 %.** The 62 % / 38 % figure was
measured against `--dist loadfile`, which **nothing in this repository ever used**. Against
the harness that actually runs — `make emit-suite` *plus* `make gate`, 1,785 s — one xdist
`loadgroup` run is 1,465 s: **18 %**, with node-id sets identical and 0 outcomes changed.
The harness keeps a per-subject bound, a per-subject report, a named KILLED subject and
`EMIT_REPORT` reconciliation, and is lighter per process. **It was not replaced and should
not be for 18 %.**

**ONE FIGURE HERE IS AGAINST A TREE THAT IS ABOUT TO MOVE.**
`tests_emit/test_the_tracker_titles_match_their_notes.py` is to be deleted on the owner's
ruling that beads hygiene belongs to the skills — **it had NOT landed when 1,381 s was
measured**, and as of this writing the file is still present and is still the only `bd`
caller in `tests_emit`. Expect roughly another −105 s of subject-seconds (~13 s of makespan
at eight jobs) when it does. **Take the confirming run after that merge.**

## 1. `make emit-suite` against `loadgroup`: MEASURED 2026-11-23 -- loadgroup wins by 18 %

**This item is closed and the answer corrected this work's own headline.**  Full detail in
`test-results/ranking/harness-vs-loadgroup.md`; matched pair, same commit, back to back,
both halves under the same plugin.

    make emit-suite (xargs -P 6)   1,579 s    9,471 collected
    make gate       (loadgroup)      206 s    2,641 collected
    INCUMBENT, sequential          1,785 s   12,112
    one xdist run, loadgroup       1,465 s   12,112

Node-id sets IDENTICAL over all 12,112, **0 outcomes changed**, both 11,553 passed /
301 failed / 257 skipped / 1 xfailed.

**The 62 % / 38 % figure was against `--dist loadfile`, which is NOT the incumbent** --
nothing in this repository ran the suite that way.  Against the harness that actually runs,
loadgroup saves **18 %**, and the harness buys a per-subject bound, a per-subject report, a
named KILLED subject and `EMIT_REPORT`'s "no shard ran it" reconciliation.  **Do not replace
it for 18 %**: the gap is mostly ONE unsplittable subject
(`::test_this_pair_has_no_undeclared_approximation`, 1,286 s of the harness's 1,579 s), so
splitting that subject inside the existing harness is cheaper than swapping the harness for
a flag.  The harness is also lighter per process -- 2.83 GiB largest child against 3.53 GiB
worst worker.

## 1b. The original framing of this item, kept because it was wrong in a useful way

`make emit-suite` runs **one single-process pytest per subject file**, `xargs -P 6`, each
under its own `timeout -k 10`, reconciled by `EMIT_REPORT`. It was never measured against
the xdist pair, and the comparison is not obvious in either direction:

* **it may already be close.** `EMIT_SUBJECTS` names
  `tests_emit/test_the_grade_is_green.py::test_this_pair_has_no_undeclared_approximation`
  as its OWN subject, so the harness already splits the pole that `--dist loadfile` could
  not. The Makefile's own figures — `test_emit.py` 19 min, the approximation half 17 min,
  against 2,344 s of CPU for the other 92 files — put its makespan near 1,140 s, which is
  the same order as loadgroup's 1,324 s on a contended box.
* **and it buys four things a flag does not**: a per-subject bound, a per-subject report, a
  named KILLED subject, and `EMIT_REPORT`'s "no shard ran it" reconciliation.

**So the question is whether loadgroup is worth losing those for, and nobody knows.**
Measure `make emit-suite` with `suite_timing`'s discipline — `neighbours.txt`, wall, peak
RSS, node-id diff — before proposing to replace it. Replacing it on the xdist pair's
evidence would trade four properties for a number that has not been compared to it.

## 2. The waiting half: CLOSED -- NOT A DEFECT, and nothing to repair

All four remaining files (the fifth, the tracker clause, is being deleted) grade a property
that only exists OUTSIDE the grading interpreter, so the subprocess IS the thing under test
and the wait is the measurement.  Verdicts with their figures in
`docs/plan/the-waiting-half-is-not-a-defect.md`.  `busy_total` against `cpu_total` was
~19 % load-bearing child processes and the rest a loaded box.

## 2b. The original framing, kept because it read as a defect and was not one

`busy_total` 11,680 s against `cpu_total` 5,810 s. Half of all busy time is not CPU — and
the RATIO separates a real wait from a descheduled worker, because descheduling can only
inflate wall by the contention factor (~2.0× in that run):

    620.7 s wait   131.2x   test_the_wheel_is_the_artifact.py   wheel build + clean install
    489.0 s wait    31.7x   test_type_checker.py                mypy
    375.3 s wait   911.7x   test_the_tracker_titles_match...py  `bd show`
    200.8 s wait   134.6x   test_readme_executes.py             a subprocess per README fence
    150.1 s wait 5,558.2x   test_the_bundle_a_module_reads.py   a subprocess

Every other file in the top fifteen sits at 1.3–2.2×, which is the box.

**The `bd show` one is a decision rather than a repair.** 375 s of wall for **0.245
CPU-seconds** — the test shells the tracker, and its own comment prices it: *"One `bd show`
is 0.42 s and 239 open rows one at a time is ~96 s."* It is already batched, so 375 s means
either the batching is not holding or the row count grew. The options — cache
`bd show --json` per run, collapse to one call, or move the check out of the suite — are
choices about whether the suite may depend on a CLI and a database, and that is the owner's
call, not a profiling one.

These hold no core, so under `loadgroup` they overlap other work; they are second order.
Except `test_the_wheel_is_the_artifact.py`, which is one whole `xdist_group` unit and
becomes the next constraint once the pole falls.

## 3. The next pole, already named

Under `loadgroup` the longest unit is **`test_the_census_settles_or_reddens.py`, 622 s over
3 tests**. It is **not** a lever: its two full-population emits are §1's domain-collision
repetition and `SETTLES_IN = 2` is asserted, so they ARE the measurement. Anyone optimising
it must change the census, not the test.

## 4. The ~3 GiB per worker: attributed to the WALK, and handed on

Settled enough to stop guessing:

    one cold in-process compile      ~1,350 MiB of working set
    one retained `Emitted`              ~80 MiB
    collection                         ~530 MiB, uniform across workers
    peak worst worker                 4.35 GiB

So it is the compiler walking, not the results retained — which is why peak RSS correlates
with neither the retained-population count (r = −0.51) nor the number of files a worker
runs (r = +0.08), but with WHICH files it runs.

`codegen/catalogue.py:1068` holds **1.018 GiB of a 1.33 GiB peak** and is with
`claude/the-structural-key-without-a-repr`; the diagnosis and both candidate repairs, with
their different gates, are in `docs/plan/catalogue-1068.md`. **Note the gate on repair B**:
it moves `key()`'s bytes, which `harness.corpus_key` hashes, which NAMES THE COMMITTED
CORPUS FILES.

**What is still not attributed** is the rest of the 4.35 GiB. The instrument cannot answer
it yet: `VmRSS` is sampled every 250 events, so per-file attribution produced "3.38 GiB over
1 sample" — a rise spanning many files. The fix is a reading at every FILE BOUNDARY, about
108 extra lines per worker. It was deliberately not applied mid-pair so both halves carried
identical instrumentation.

## 5. Two defects found in passing, filed, not fixed

* **`tests/` depends on file-level co-location and nothing declares it.** 156 tests error
  the moment it is withdrawn, over twelve files under `tests/conformance/reporting/` using
  module- and loop-scoped async fixtures. `--dist loadfile` was doing a grouping job no mark
  expresses. The repair is a `pytestmark = pytest.mark.xdist_group(...)` per file, which
  would make the requirement explicit and survive a scheduler change.
* **The determinism test cannot pass in the suite's budget.** Its measured green cost is
  **1,012.3 s** for two full-bundle emissions against `--timeout=600`. It now fails by its
  own name instead of killing its worker, which is what `adcp-client-python-qte8` closed.
  `docs/plan/xdist-wedge.md` §6 names the two routes — a cheaper compile, or a per-test
  budget — and says the second is the owner's decision. Neither is taken.
  **And a worker SIGKILLed (OOM) still leaks its children**, because the bound is enforced
  in the parent; the timeout path is closed and the catastrophic one is not.

## 6. One figure nobody should quote yet

The SDK baseline. Two runs under the same scheduler disagree by 22 errors, and the totals
say they are not the same tree: 18,856 against 18,828 collected. A worker count cannot
change what is collected. Measured at the Makefile default (`-n 12`), and at `-n 8` to rule
the partition out, `tests/` is **18,828 collected / 18,828 run / 26 failed / 0 errors**,
with four known-flaky node ids named in the row. Until the other run's commit and
environment are named, neither figure is the baseline.

---

**And the method, since it is the part that generalises.** Eleven of this work's
conclusions were corrections to a previously published number, nine of them its own.
`docs/plan/measurements-that-returned-the-wrong-answer.md` collects them, because every one
was a tool that returned *a plausible number that was not the number asked for* — never a
tool that failed. A failure that returns nothing is noticed in the same minute. A failure
that returns something gets published.
