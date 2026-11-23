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
