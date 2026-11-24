# Measurements that returned the WRONG answer rather than no answer

Eleven corrections from one session of profiling `tests_emit/` (2026-11-23). Nine are
corrections to this lane's own published headline; two are corrections to the reviewer's.
They are collected because the corrections lived only in commit messages, and a commit
message is not where the next person looks.

**They share one shape, and it is the shape worth memorising.** None of them was a tool
that failed, errored, or returned nothing. Each was a tool that returned *a plausible
number that was not the number asked for* — a residue column read as data, a privileged
log degrading to a hint, a cache read as uncalled because it was never wrapped. A failure
that returns nothing gets noticed in the same minute. A failure that returns something
gets published.

---

## 1. An in-process eviction costs an UNPICKLE, not a recompile

**The one to read if you read only one**, because the cache invites the wrong assumption
and two readers made it independently.

**The wrong headline.** "An LRU of 1 on `tests_emit/compiled.py` would thrash:
`test_a_patch_set_reaches_the_tree.py` alternates the patched 1,059-document population
with the published 1,054 inside one file, so each alternation costs a 76 MB unpickle **or a
97 s compile**." The proposal that followed was an LRU of 2, argued from the alternation
pattern.

**What is true.** `compiled.py` has **two layers that key alike** — `functools.cache` in
the process and a pickle on disk under the same digest. Evicting the first leaves the
second, so an in-process miss falls through to `pickle.loads` and **never reaches the
compiler**. A compile happens only if the disk entry is absent, which the 12-hour
retention cannot have done to a key the run just asked for.

**Measured** by replaying the recorded 293-ask sequence (`python -m survey emit_calls
--reduce <dir> --lru 0 1 2 3 4`), at a measured 0.58 s per ask with hits included:

| LRU size | extra misses | extra wall | distinct keys held |
|---|---|---|---|
| unbounded | 0 | 0.0 s | 5 |
| 1 | 20 | 11.7 s | 1 |
| 2 | 7 | 4.1 s | 2 |
| **3** | **0** | **0.0 s** | **3** |
| 4 | 0 | 0.0 s | 4 |

So the hazard is real in direction and negligible in size — 11.7 s over a ~10,000 s run at
the most aggressive bound — and **three is free**. The recommendation of 2 was right about
the shape and wrong about the number, because it was argued rather than replayed.
`tests_emit/compiled.py`'s `_HELD` constant now carries this table at the cache itself.

## 2. The retained compiles are NOT the ~3 GiB a worker holds

**The wrong headline.** "The ~3 GiB per worker beyond collection is `functools.cache` with
nothing evicting — one `Emitted` per distinct `(bundle, population)`, `test_emit.py` asking
five." This was published, restated by the reviewer as settled, and built on.

**Measured** over the twelve workers of one run, peak `VmHWM` against each candidate:

    r(peak, retained population count)  = -0.51
    r(peak, number of FILES run)        = +0.08

The worker holding **five** populations had the **lowest** peak (1.74 GiB); one holding
**one** had the highest (4.32 GiB). Neither count explains it. Peak RSS is a property of
*which* files a worker runs — the 4.32 GiB worker ran `test_conj_rule_beside_a_type.py`
and `test_union_dispatch.py`.

**Confirmed by the repair failing to help**: applying the LRU of 3 moved worst-worker peak
RSS from 4.21 GiB to 4.35 GiB. The bound is hygiene on an unbounded structure. It is not
the memory repair, and the ~3 GiB is still unattributed.

## 3. "100 of 139 emits bypass the cache" is true and implies the wrong repair

**The wrong headline.** The census found 100 of 139 `emit.emit` calls at depth 0 with no
`compiled()` above them, and 25 full-population emits costing 2,919 s — 28 % of the suite.
The implied repair, which the reviewer then endorsed, was to route them through a cache
with a 98.6 % hit rate.

**What a per-call-site reading says.** Of the 13 depth-0 full-population emits, **11
legitimately cannot be cached**: each installs a spy, a tracer, a stub or a swapped
`keywords.TABLE` and then runs a full walk *in order to observe the walk*. A cache hit has
no walk to observe. There is a clause enforcing exactly this —
`tests_emit/test_no_cached_compile_under_a_perturbation.py` — so the repair would have
fought a test that exists on purpose. One of the 13 could be routed (87.7 s).

**And the real saving was somewhere else**: two helpers in `test_union_disjointness.py`
were each called by two tests with an identical population and neither was memoised, so
222.1 s was the same traced walk run twice. 309.8 s of 2,919 s is the honest figure.

**The rule**: a count of call sites is not a count of repairable call sites. Read the site.

## 4. A blocker that was already broken — the `witness` mark

**The wrong headline.** This lane filed a blocker against `--dist loadgroup`: "settle the
cross-file `witness` mark first, or loadgroup splits what the docstring says must not
split."

**Measured.** The docstring's invariant was *already* split. `tests_emit/constructed.py`
holds a warmed `Construction` (~660 MB) `functools.cache`d **per process**; **eight files
import it, one carries the mark**, and under `--dist loadfile` those eight landed on
**seven distinct workers**. The mark is inert twice over — the scheduler does not read it,
and what it claims to protect is multiplied sevenfold anyway.

**And the obvious repair is wrong too**: marking all eight makes one group of 1,430.7 s,
**457 s above the 973.4 s work-limited floor**, so it would become the new pole and
loadgroup would buy less than loadfile does.

**The rule**: before relying on a protective mark, measure whether it protects anything.

## 5. The OOM lines reproduce; the conclusion drawn from them does not

**The wrong headline.** "Two pytest workers were OOM-killed during the run, 4.0 GB and
3.8 GB, so memory is the binding constraint and not scheduling."

**The kill is real** — `Killed process 2464770 (python3) anon-rss:4016964kB`, corroborated
independently by `memory.events`' `oom_kill 14`. **The conclusion was this lane's
inference, not the lines' content.** Every line reads `constraint=CONSTRAINT_NONE ...
global_oom`; `user.slice`'s `memory.max` and `memory.high` both read `max`. It is whole-box
pressure at a moment, not a cgroup limit the suite reproducibly hits — and six of the
twelve kills in two days were `qemu-system-x86` at 8–62 GB anon-rss, killed FIRST, with
the two python workers killed LAST as the OOM killer worked down.

**What the lines do establish is better than what they were cited for**: the kernel's
`anon-rss` is an *independent* measurement of a worker's resident size, 3.83 and 3.60 GiB,
against a `whole()` priced at ~660 MB. That is what prompted recording `VmHWM`.

## 5b. FIXED 2026-11-24: `make` could not honour a worktree's own interpreter

The four wrong figures from a foreign `adcp` all had one cause in common and it was two
lines of Makefile: `PYTHON`/`PYTEST` tested `-f .venv/bin/...`, and `.venv` is a SYMLINK to
the shared environment whose editable `.pth` names one lane.  So `make` in any other
worktree spawned children that imported the sibling checkout, and
`test_a_child_process_imports_this_worktrees_adcp` **was red in every lane but the main
checkout for the whole programme** -- it was among the failures in both halves of this
lane's last matched pair and went unnoticed.

Both now prefer `scripts/worktree_env.sh --path`, a new mode that prints the private
environment if it exists and **creates nothing**, so the question costs ~58 ms and cannot
have a side effect.  Where there is no private environment the old behaviour is kept
exactly, because conjuring one would hide the defect the clause reports.  `MYPY` inherits
the fix, which matters because mypy was one of the four.

Measured: that clause **green in `/srv/ws/wt-prof` through plain `make`**, with no manual
override and no `ADCP_FOREIGN_ADCP_OK` -- the guard's own text says that flag makes a run a
note rather than a measurement.  The emit suite's failure count moves **301 -> 298**.

## 6. `journalctl -k` returned 0 because the account cannot read it

**The reviewer's correction, and it is the same class.** `journalctl -k --since "2 days
ago" | grep -ci "killed process"` returned **0** and was read as the claim failing.
`claudeuser` is in neither `adm` nor `systemd-journal`, so a bare `journalctl -k` prints a
**four-line hint and no kernel log** — and `grep -c` counted the hint. Under `sudo -n`: 14,358
lines and 12 kills.

    $ journalctl -k --since "2 days ago" | wc -l            4
      Hint: You are currently not seeing messages from other users and the system.

**A privileged read that silently degrades to advice is a measurement returning the wrong
answer.** `grep -c` over it cannot tell "no matches" from "no log".

## 7. "28 % removed beats 43 % redistributed"

**The reviewer's second.** With the emit census in hand it was concluded that removing 28 %
of the suite's busy time beat redistributing it, and the scheduler dropped in priority.
Correction 3 disproves the premise: only 309.8 s of the 2,919 s is removable, so the
scheduler is the larger lever again and loadgroup went back to the top.

## 8. A worker filter matched the wrong lane's suite — the `.venv` symlink

`survey/suite_frames.py` identified xdist workers by `str(venv.resolve()) in args`.
`/srv/ws/wt-prof/.venv` is a **symlink** to `/srv/ws/adcp-client-python/.venv`, the venv
every worktree shares, so the filter matched all twelve workers of a *neighbouring* lane's
suite and none of this run's. **658 samples of somebody else's tests, which read as a
plausible histogram.** Kept at `test-results/suite-frames/VOID-wrong-lane-venv-symlink/`.
A worker is now identified by PROCESS TREE off the controller pid, because execnet gives
every lane's worker the same argv and the interpreter path is shared by construction.

## 9. Depth is not a miss count — 86.7 % against a true 98.6 %

The emit census records a call's DEPTH so a cache hit can be told from a miss. Counting
every `emit` at `depth >= 1` as a miss gave 39 misses of 293 asks and an 86.7 % hit rate.
The three nestings are three different things:

    emit at depth 0   100   went round compiled() entirely
    emit at depth 1     4   compiled() MISSED and compiled
    emit at depth 2    35   a store.held round INSIDE an outer emit -- §1's
                            domain-collision repetition, not a miss at all

The true figure is **4 of 293, 98.6 %**. The cache works far better than the wrong reading
said, and the wrong reading pointed at the wrong repair.

## 10. A cache read as uncalled because it was never wrapped

The census promised three caches and `_WRAP` held three entries — `codegen.emit.emit`,
`compiled.compiled`, `codegen.store.held`. **`tests_emit/fresh.py`, the third cache the
question actually named, was not among them.** The capture was therefore SILENT about the
tree layer, and the reduction printed *"0 tree builds — the tree was found on disk"* off a
capture that could not have seen a build either way.

**Silence is not zero.** Every wrap now writes a `(wrapped)` row, so a reducer can tell an
uninstrumented layer from an instrumented one that was never called, and says so.

## 11. Two further instrument limits, declared rather than published

* **Per-file RSS attribution at 250-event granularity.** Attributing RSS growth to the file
  running at each sample produced "3.38 GiB over 1 sample" — a rise spanning many files,
  not an attribution. `INSTRUMENT-CANNOT-ANSWER`; the figures were not reported as a
  finding. The fix is a reading at every file boundary.
* **`--dist` as a passthrough argument.** `suite_timing._run` splices `pytest_args` in
  BEFORE its own flags and pytest's argparse takes the LAST occurrence, so
  `--pytest-arg --dist --pytest-arg loadgroup` was overridden by the `--dist loadfile`
  below it. **A matched pair invoked that way would have been two identical `loadfile` runs
  reported as a comparison.** Caught before the second half started by reading the argv the
  function BUILDS rather than the one the caller wrote. `--dist` is a named parameter now.

---

## What to do about it, in four lines

1. **Read the artifact, not your own summary of it one step earlier.** Corrections 1, 3, 5
   and 9 were all available in data already on disk.
2. **Ask what a zero means before reporting it.** Corrections 6 and 10 are both "no result"
   rendered as "a result of none".
3. **Check that the instrument's population is the question's population.** Corrections 8
   and 11 are both the tool measuring something adjacent and plausible.
4. **State what a figure does NOT establish, in the same breath.** Corrections 2, 5 and 7
   are all a true measurement carrying an untrue inference, and the inference travelled
   because nobody wrote down where it stopped.

---

## A second collection, written independently by the surface lane

The lane working on the emitted surface assembled its own list from the same session,
overlapping this one and adding rows this one does not hold. Both were written because
neither lane could see the other's commits. Kept whole rather than merged, because the
duplication is itself evidence of how often this failure shape recurred.


Every row is a figure that reached a decision-maker and was wrong, with the reading that
would have been right. `CLAUDE.md` carries the rules this file is the evidence for — call an
instrument rather than writing a script, a figure with no artifact is not a measurement, and
**the instrument is usually right and the reading of it is wrong**.

This file is referenced by name as "the genre collector" and did not exist until 2026-11-23.
That is itself the genre: a file everyone believes holds the record, holding nothing.

## THE SHARED `.pth` — FOUR WRONG FIGURES FROM ONE CAUSE, AND A GATE THAT NAMES IT

`.venv` is hardlink-shared across this repository's worktrees and its editable install points
at **one** of them:

```
/srv/ws/adcp-client-python/src
/srv/ws/adcp-client-python/packages/adcp-reporting-storage/src
```

So any process that resolves `adcp` through site-packages reads the MAIN CHECKOUT, whatever
worktree it was started in. Measured instances, in the order they were found:

| the figure | what it was actually measuring |
|---|---|
| a suite count quoted for a lane's branch | trunk's tree |
| `python -I` import probes | nothing of the worktree at all |
| `collapse.py`'s upstream dump — "0 of upstream's 0 class words" | a twelve-day-old `/tmp` venv whose `pydantic` no longer resolved |
| `mypy --strict tests/type_checks/` run in two different trees | trunk, **both times** — byte-identical error lines was the tell |

**THE TELL IS AGREEMENT WHERE THERE SHOULD BE DIFFERENCE.** Two trees that differ by a
whole-bundle rename cannot produce identical output; when they do, neither run read the tree
it was pointed at.

**AND THE GATE ALREADY EXISTS.**
`tests_emit/test_a_child_imports_this_worktree.py::test_a_child_process_imports_this_worktrees_adcp`
fails with *"A CHILD PROCESS IMPORTS ANOTHER LANE'S CHECKOUT, so every figure a child
produces here describes that tree and not this one"*. It passes in the main checkout and
fails in every other lane, so it has been red for every lane that ever quoted a figure. It
was never treated as blocking.

The reading that is right: force the path (`MYPYPATH`, `PYTHONPATH`) at the tree under test
and CHECK it took — compare against a fact that must differ between the trees.

## COUNTING A WORD AND REPORTING A CONSTRUCT

`grep -c TYPE_CHECKING src/adcp/types/__init__.py` answered `2` at three commits and `0` at
trunk, and the conclusion drawn was that a documented architectural property had been dropped
by the commit in between. The two occurrences were the facade re-exporting the **word**
`TYPE_CHECKING`: once as a string inside `__all__`, once as a row of `_OWNED` routing it to
`adcp.types._runtime`.

Measured properly — `if TYPE_CHECKING:` and `if not TYPE_CHECKING:` as STATEMENTS, plus the
absence of any `__init__.pyi` and `__getattr__`'s scope — the property was absent at **all
four** commits and had never been implemented. Nothing was dropped.

The reading that is right: grep for the construct (`^if (not )?TYPE_CHECKING`), or parse the
AST, which is what `tests/test_the_facade_is_annotatable.py` now does.

## A NUMBER WITH NO BASELINE IS NOT DAMAGE

`make test-type-checks` reporting `Found 305 errors in 30 files` was relayed as the cost of a
regression. The same contract at `539b7a3e2` reports **299**, and the dominant class — 107
`valid-type` — is IDENTICAL at both. Six were new.

The reading that is right: take the before figure first, from the same invocation, with the
path forced; a delta is the claim, a total never is.

## A COUNT OVER AN EMPTY POPULATION PASSES EVERY ASSERTION

Three instances in one program:

* `survey/collapse.py` printed "0 of upstream's 0 class words resolve here" and "0 disjoint
  collapse(s)", exit 0, about five live defects. Its upstream dump had come back empty with
  returncode 0, because the failure is per-`getattr` inside a lazy facade and a return code
  cannot carry it.
* `survey/repin_applied_decisions.py` read the key `ours` where the file's key is `target`,
  and reported `0` stale over a population of **52**. `dict.get` does not raise on the wrong
  key; it reports an empty population.
* `survey/emit_suite_delta.py` parsed 251 of 274 `FAILED` lines, because a parametrised node
  id may contain a space and the pattern forbade one — and its self-test, a log diffed
  against ITSELF, reported `0 new / 0 fixed` and looked perfectly healthy.

The reading that is right: **refuse** rather than report zero, and check a parsed count
against the artifact's own stated count. All three instruments now do.

## A SUITE THAT LOSES 3,140 TESTS STILL PRINTS A TIDY SUMMARY

`pytest tests_emit/ -q -n 12` reported `194 failed, 8,520 passed, 257 skipped` — a plausible
line. `--collect-only` on the same tree collects **12,112**. The run executed 8,972 of them:
three workers crashed and `addopts` carries `--max-worker-restart=0`, so each dead worker's
queued tests were dropped with no error line and no count.

The reading that is right: check `failed + passed + skipped + xfailed` against
`--collect-only`, and read `crashed while running` before reading any total.

## THE EMIT-SUITE +27, CLASSIFIED

The figure open for four cycles: `274 failed / 11,571 passed / 12,103 collected` before
option D against `301 / 11,553 / 12,112` after. Diffed both ways with
`survey/emit_suite_delta.py` over the perf lane's crash-free run at `5a70f7082`:

```
still failing              266
no longer failing            8
newly failing               35
clauses whose count moved   38
```

**It is not 27 new failures.** 35 new and 8 fixed — and the 8 are the work landing: six
`test_the_grade_is_green::test_this_pair_meets_the_contract` pairs now meet the emission
contract, and two are `test_every_stamped_pointer_is_a_position_its_document_holds`, the
clause the overlay-twin screen exists to satisfy. A net hid both.

| category | count | what they are |
|---|---|---|
| **(a) stale pin** | 20 | 13 in `test_names_collision.py` (`'DAAST'` where the clause pins `'AssetRequirementsDAAST'`); 2 comparing generated module TEXT; 3 raising `ImportError`/`AttributeError` on a moved word; 1 name dict; 1 pinned census round count, 2 → 4 against a bound of 12 |
| **(c) real regression** | 2 | both name `_schemas/core/format.py::Branch0` — the positional fall of `541a33649`, against a clause quoting *"section 4: no candidate is a position"* |
| **(b) neither tree nor pin** | 1 | the `.pth` child-import gate, new only because the baseline ran in the main checkout |
| unread | 12 | listed in the commit body; each needs its own reading before it gets a category |

**§4 IS STATED TWICE AND THE TWO STATEMENTS DISAGREE**, which is what the regression is.
`codegen/lower/names.py`'s `INDEX_IS_THE_LAST_CANDIDATE` says a branch *"takes its index
among the branches, `<Base>Branch<i>`, as a PRIVATE declaration name pending an upstream
title"* — with `positional_chain` and the whole `A_POSITIONAL_NAME_IS_PRIVATE` ban built to
serve it. `test_no_positional_name_is_public.py` says no DECLARED name carries an index,
privately or otherwise. The positional fall resolved that contradiction in the direction the
tests forbid.

The alternative repair is the one `CLAUDE.md` names first and that was declined on scope:
**patch the untitled node.** `core/format.json#/properties/renders/items/oneOf/0` states no
`title`, which is the whole reason its collision is unresolvable — "the first move at an
untitled node is a patch that states the title, after which the emission is correct and
nothing needs an override."
