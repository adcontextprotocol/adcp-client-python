# Splitting the approximation subject: ENABLED ON THE DEFAULT. Pole -49 %.

**ENABLED 2026-11-24.**  `EMIT_FIRST` now carries `…approximation@1/2` and `@2/2`, so
`make emit-suite` takes the saving rather than merely having the capability.  Re-proved on
the COMMITTED default, not on a pair's second half
(`test-results/shard-proof-default/`): whole 2,641 ids, shards 1,321 + 1,320, union equal
as sets AND byte-identical when sorted, 0 duplicates across shards, and
`ADCP_EMIT_SHARD=3/2` raising `need 1 <= k <= n` rather than defaulting.

**Why it is enabled even though the pair measured only -2.0 % on the whole run.**  That
-2.0 % is a floor from the instrument, not the fix: both halves ran at once, so the idle
capacity the fix exploits was consumed by the other half.  What the fix does to its target
is not in doubt -- **1,712 s -> 874 s, -838 s, -49 %, for +10 s of duplicated fixture** --
and the subject was 100 % of the BEFORE half's wall.  **The lone-run figure is still owed**
and is bounded by `test_emit.py` at 1,436 s.

## THE NEXT POLE, MEASURED (`test-results/next-pole/test_emit-split.txt`)

`test_emit.py`, 2,729 tests, 1,359 s of summed phases against a 1,436 s subject wall:

    420.8 s  31.0 %  FAILED   test_the_output_is_a_function_of_its_inputs_and_of_nothing_else
    146.1 s          passed   test_every_root_reaches_one_arm_and_the_populations_partition…
    118.1 s          passed   test_every_named_document_is_either_emitted_or_refused_by_name
     83.5 s  FAILED   test_only_the_model_validate_path_observes_a_rule
    top 3  50.4 %     top 5  61.8 %     top 10  73.9 %     the rest  26.1 %

**The lever is NOT one test, and the brief's premise for it is superseded by this lane's own
earlier fix.**  That test is documented at 1,012.3 s; it is **420.8 s** now and it FAILS,
because `_CHILD_SECONDS` was brought inside the suite timeout, so it can never cost more
than its bound.  A test that fails at a bound is a cost ceiling, not a cost.

**So sharding `test_emit.py` works but has a floor.**  Round-robin over 2,729 tests cannot
split the 420.8 s test, so a 2-way shard lands near **890 s** (420.8 + half of the other
938 s) and a 3-way near 734 s -- against 1,436 s.  Worth doing, and it will not reach the
1,118 s work floor.

**AND THE ONLY LEVER ON THE 420.8 s ITSELF, named and not taken.**  It needs TWO
full-bundle compiles at two hash seeds and cannot fit 600 s.  `tests_emit/fresh.py` already
materialises one tree per digest key in a child process; if that child were spawned with a
PINNED `PYTHONHASHSEED`, the test would need ONE new child instead of two and the property
is preserved -- two trees, two seeds, both from children running the same compiler.  Cost:
a change to `fresh.py` and to the test, both outside this lane's write scope, and a
reviewer must confirm that a stored tree is still "a fresh run" for the property's purpose.
It weakens no assertion and raises no timeout.

---

# (superseded head) IMPLEMENTED AND MEASURED. Pole -49 %, run -2 %.

**MEASURED 2026-11-24 at `9b4d9b85a` as a simultaneous pair (`test-results/pair/`).**  The
split lands and does what it was designed to do; the RUN barely moves, and the reason is the
next pole:

    pole (the approximation subject)   1,712 s -> 874 s    -838 s, -49 %
    whole run (wall, within the pair)  1,712 s -> 1,678 s   -34 s,  -2.0 %
    CPU user+sys                       9,031 s -> 9,018 s   noise
    duplicated session fixture                   +10 s      not the ~35 s/shard estimated
    total/passed/failed/skipped/xfailed  9,468 / 8,912 / 298 / 257 / 1  IDENTICAL

**`test_emit.py` at 1,436 s was 84 % of the subject being split**, so the run went from
pole-limited at 1,712 s to pole-limited at 1,436 s.  Splitting further means splitting
`test_emit.py`, whose 2,708 tests are heterogeneous rather than one parametrisation -- the
shard plugin would work on it unchanged, but the axis question is a different one.

**THE 1,128 s PREDICTION CAME IN HIGH BY 550 s (49 %).**  The job-count caveat below is part
of it; the larger part is that its LPT used `test_emit.py` at 988 s from a less contended
run against 1,436 s here.  **A makespan prediction is only as good as its SECOND-largest
weight once the largest is split**, and that is the lesson to carry rather than the number.

**AND THE -2.0 % IS A FLOOR.**  A simultaneous pair is the right instrument for a CPU-cost
fix and the wrong one for a scheduling fix: the fix pays off by filling idle capacity and the
pair's own second half consumes exactly that.  A lone run on a quiet box would show more;
it cannot show more than the 1,436 s `test_emit.py` pole.

---

# (original head, kept) NOT NEXT WORK. A bound to RE-MEASURE, not to trust.

**READ THIS HEAD BEFORE THE TABLES BELOW, because the state changed after they were
written.**

* **At `EMIT_JOBS = 6`, where this note was written, splitting made every scenario WORSE.**
  The harness was work-limited and the pole sat BELOW the floor, so there was nothing to
  split. That is still the correct reading of the `EMIT_JOBS = 6` tables below.
* **`EMIT_JOBS` is 8 now** (landed, measured: 1,579 s → **1,381 s**, identical outcomes), so
  the run is pole-limited: wall 1,381 s against a pole of 1,382 s. **The split does bind at
  eight.** Recomputed over the `J = 8` measured times, a two-way split predicts **1,128 s**.
* **BUT THAT FIGURE CARRIES THIS WORK'S OWN CAVEAT AND IS A BOUND, NOT A PROMISE.**  Subject
  times are **not invariant to the job count**: the approximation subject was 1,286 s at six
  jobs and **1,382 s at eight**, and the 108 subjects summed 8,627 s against 8,946 s. More
  concurrency makes every subject slower, which an LPT replay over fixed weights cannot see
  — so the `EMIT_JOBS = 8` prediction of 1,286 s came in at 1,381 s, optimistic by ~95 s, and
  1,128 s should be expected to come in high by a similar margin.
* **And the tree is about to move**: the tracker clause's deletion had not landed when any
  of this was measured.

**So the next lane must RE-MEASURE at the job count it intends to run, not trust 1,128 s.**
The axis analysis below stands unchanged and is the useful part: the unit is natural and the
assignment is arbitrary.

---

**This section corrects the recommendation this lane gave one cycle earlier.** That
recommendation was *"the gap is mostly ONE unsplittable subject, so splitting it inside the
harness is cheaper than swapping the harness for a flag"*. The arithmetic says the first
half is true and the conclusion is false.

## THE HARNESS IS WORK-LIMITED, NOT POLE-LIMITED

LPT over `make emit-suite`'s own 108 per-subject timings (`test-results/emit/suite/*.status`),
with the tracker subject removed because it is being deleted:

    107 subjects, 8,522 s of subject-seconds, longest subject 1,286 s
    EMIT_JOBS = 6  ->  work floor = 8,522 / 6 = 1,420 s
                       pole                   = 1,286 s      <- BELOW the floor

**So the pole is not the constraint and splitting it makes things worse.** The LPT
makespan as-is is 1,420 s; split the approximation subject two ways and it is **1,433 s**,
four ways **1,444 s** — because every part pays the file's parametrise-and-fixture cost
again (~35 s measured as the file's first-test setup) and there is no idle capacity to
absorb it. The measured wall, 1,579 s, is the floor plus harness overhead.

This is the exact opposite of `--dist loadfile`, where one file held 94 % of the wall. Two
harnesses, two different constraints, and the repair that fits one is a regression in the
other.

## SO THE ORDER IS: EMIT_JOBS FIRST, AND IT NEEDS NO CODE

    EMIT_JOBS  floor  pole   LPT as-is  +approx/2  +approx/4   limited by
            6   1420  1286        1421       1433       1444   WORK
            8   1065  1286        1286       1075       1084   POLE
           10    852  1286        1286       1031       1031   POLE
           12    710  1286        1286       1031       1031   POLE

1. **`EMIT_JOBS` 6 → 8.** It is already a `?=` knob. The floor drops below the pole, so the
   makespan becomes pole-limited at **1,286 s** — against a measured 1,579 s, about
   **-293 s for a one-character change and no split at all.**
2. **Then** split the approximation subject two ways: **1,075 s** at `EMIT_JOBS=8`.
3. At `EMIT_JOBS` ≥ 10 a split lands at **1,031 s**, where `test_emit.py` becomes the next
   pole and the question repeats one subject along.

**AND STEP 1 SPENDS THE HARNESS'S ONE REMAINING ADVANTAGE.** At 2.83 GiB per child:

    EMIT_JOBS =  6    ~17.0 GiB in flight
    EMIT_JOBS =  8    ~22.6 GiB
    EMIT_JOBS = 12    ~34.0 GiB      <- xdist loadgroup measured 34.22 GiB summed

So at 12 the memory profile is xdist's, and the reason to keep the harness narrows to its
four reporting properties. `EMIT_JOBS = 6` was also chosen deliberately — the Makefile says
*"the suite's own children take more: `test_emit.py` and three others spawn a whole
`python -m codegen` emission each"* — so effective concurrency already exceeds `EMIT_JOBS`
and raising it is not free of risk, only free of code.

## THE AXIS: the document is NATURAL, the grouping is ARBITRARY

Measured over the 2,641 pair ids (`test-results/gate/report.json`), whose ids are
`{document}{pointer} {ClassName}`:

* **2,641 pairs over 1,020 documents and 23 top-level domains.**
* **By DOMAIN — the only semantic boundary — `core` alone is 47.2 %.** A domain split
  cannot balance: the best two-way split leaves a 607 s part, so it is useless past two.
* **By DOCUMENT — the natural unit — the heaviest document is 92 pairs, 3.5 %**, and the
  median document is 1 pair. Greedy balancing by pair count gives a spread of **one pair**
  at 2, 4 or 6 ways.

**So the honest answer to "what axis" is the one worth flagging: the UNIT is natural and
the ASSIGNMENT is not.** There is no semantic reason for any particular document to be in
bucket 1 rather than bucket 3. It would be a committed list of document→bucket assignments,
or a rule like `hash(document) % N` — balanced, deterministic, and meaningless. That is a
different kind of change from a flag, and it is the thing to decide before any code.

**And balancing by pair COUNT is itself a proxy that does not hold.** Measured per-test CPU
in that file: median 0.0150 s, p90 0.4010 s, p99 5.0290 s, **max 51.728 s**. Equal pair
counts are not equal time. Balancing by measured TIME would need a committed timing table,
which goes stale on every schema bump — and a stale table silently unbalances the split
with nothing failing.

## WHAT `EMIT_REPORT` NEEDS, and it is less than expected

* **Counts: nothing.** It sums `data["summary"]` across per-subject reports, so N rows for
  one file aggregate correctly with no change.
* **The "no shard ran it" reconciliation: nothing**, provided the split subjects ARE the
  entries in `EMIT_SUBJECTS` — it iterates that list and checks membership in `seen`.
* **The subject→name derivation DOES need changing.** The recipe derives a filename with
  `sed -e "s|^tests_emit/||" -e "s|\.py$||" -e "s|::|--|g"` and passes `"$subject"` to
  pytest as ONE argument. A `-k` expression or a `--deselect` list cannot survive either.
  The smallest change is for the recipe to split a subject into a path plus extra args.
* **Cosmetic:** "slowest subjects" would print N rows for one file, so a reader sees parts
  rather than the file. Worth a line in the report if it lands.

## RECOMMENDATION

**Do step 1 and stop there until it is measured.** `EMIT_JOBS` 6 → 8 is one character, needs
no reconciliation change, costs ~5.6 GiB more in flight, and is predicted at **1,286 s
against 1,579 s**.  *(DONE: it landed and measured **1,381 s** — the prediction was ~95 s
optimistic, for the reason in the head of this document. Peak concurrent RSS was 11.49 GiB
with 43.1 GiB still available, so the ~22.6 GiB estimated as 8 x the largest child never
happened.)* Splitting buys a further 211 s and costs a committed arbitrary
assignment plus a recipe change — which is a worse ratio than it looked, and is the owner's
design call rather than a profiling one.

**And take no figure from this document as final, because the tree is about to move.**
`tests_emit/test_the_tracker_titles_match_their_notes.py` is being deleted; measured at
**105 s** as an emit-suite subject — not the 375 s this lane reported, which was its SPAN in
a contended xdist run and is a different quantity. Every number above shifts when that
lands, so the next pair belongs after that merge.
