# Splitting the approximation subject: PROPOSAL, and the first thing it says is don't

**This corrects the recommendation this lane gave one cycle earlier.** That recommendation
was *"the gap is mostly ONE unsplittable subject, so splitting it inside the harness is
cheaper than swapping the harness for a flag"*. The arithmetic says the first half is true
and the conclusion is false.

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
against 1,579 s**. Splitting buys a further 211 s and costs a committed arbitrary
assignment plus a recipe change — which is a worse ratio than it looked, and is the owner's
design call rather than a profiling one.

**And take no figure from this document as final, because the tree is about to move.**
`tests_emit/test_the_tracker_titles_match_their_notes.py` is being deleted; measured at
**105 s** as an emit-suite subject — not the 375 s this lane reported, which was its SPAN in
a contended xdist run and is a different quantity. Every number above shifts when that
lands, so the next pair belongs after that merge.
