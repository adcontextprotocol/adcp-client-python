# 76 % of a worker's peak in one expression: `codegen/catalogue.py:1068`

**APPLIED, and the repair is a THIRD one that neither A nor B below names** — the branches
became a MULTISET whose `repr` is the old rendering, so the bytes do not move and the
retention goes. Landed at `af56a59de`, trunk `0a8d34747`. **The memory half was merged
unmeasured and is measured here**: a matched pair, same file, same box, same invocation as
the measurement above — peak **1.333 → 0.832 GiB**, and `catalogue.py:1068` does not appear
in the post-change reading at all. "WHAT LANDED" at the end of this file is the reading;
sections A, B and "WHAT I WOULD DO" are kept as the proposal they were, and both are
superseded.

## THE MEASUREMENT

`survey/suite_memory.py` over `tests_emit/test_a_patch_set_reaches_the_tree.py` — two
tests, two near-full compiles, 530 s under `memray run --trace-python-allocators`,
aggregated by nearest repository frame at the high-water mark:

    peak                                     1.33 GiB
    1.018 GiB    68,452 allocs   <genexpr> (codegen/catalogue.py:1068)
    0.064 GiB 1,178,621 allocs   of (codegen/catalogue.py:1074)
    0.063 GiB     1,194 allocs   emit (codegen/emit.py:3645)
    0.024 GiB   298,510 allocs   read (codegen/bundle.py:229)

**One generator expression holds 76 % of the peak**, at ~15.6 kB per allocation. And it is
the walk rather than the results: a retained `Emitted` is ~80 MiB
(`suite_memory --populations`), while one cold in-process compile reached 1,350.6 MiB. The
memory of this suite is the compiler walking.

## WHAT THE EXPRESSION HOLDS, AND WHY

```python
elif word in UNORDERED and isinstance(held, list):
    out.append((word, tuple(sorted(repr(self.of(document, e, stack)) for e in held))))
```

`UNORDERED` is `bundle.HELD_IN_A_LIST` — the `BRANCH` and `CONJ` positions, i.e. `allOf`,
`anyOf`, `oneOf`. For each such list the expression computes each arm's full nested
structural key, **renders it with `repr()`**, sorts the strings, and stores **the tuple of
strings** as part of the parent's key.

**The `repr` is there for one reason and it is not serialisation.** `sorted()` needs a
total order, and `of()` returns heterogeneous nested tuples — `str`, `tuple`, `int` — which
Python cannot compare across types. `repr()` makes them comparable. The sort itself is
correct and required: §3a's rule is that "order is the axis a census must not read", because
no payload can see which branch a document wrote first.

**So the cost is incidental to the requirement.** The requirement is an order-insensitive
key; the implementation pays for it in retained text.

**AND IT COMPOUNDS WITH DEPTH, which is the part that makes it 1 GiB rather than tens of
megabytes.** The parent stores *strings*. If that parent is itself an arm of an outer
`UNORDERED` list, the outer level takes `repr()` of a tuple **containing those strings** —
re-serialising everything below it, with quoting and escaping added at each level. A
subtree therefore appears in the retained text once per enclosing `UNORDERED` level, and
each appearance is longer than the last. 68,452 allocations averaging 15.6 kB is consistent
with multi-kilobyte strings; what it is NOT consistent with is one modest string per
combinator node, and the bundle has hundreds of those, not tens of thousands.

## THE PRECEDENT: THIS SWEEP ALREADY HAPPENED ONE LEVEL UP AND MISSED THIS SITE

`catalogue.key()`'s own docstring, which is the same defect and the same repair:

> **A DICT KEY NEEDS NO TEXT AND NO LONGER ASKS FOR IT HERE** (§9: "no structure is
> serialised to identify itself"; `adcp-client-python-g5dx`). … **Measured, and it is why
> the distinction is drawn.** This `repr` was the second-largest allocating location in the
> whole run — **30.98 GB, 16.08 % of everything allocated** — and 881 of the 1,382 samples
> underneath it arrived from `shape_states`, where the text was built, hashed into a dict
> and dropped unread. With it off that path the four structural collections take 4.9 s
> against 7.4 s, and **every entry, every group and every home is identical**.

So: the rule exists (§9), the row exists (`g5dx`), the repair shape exists, and the
verification method exists — "every entry, every group and every home is identical". Line
1068 is the same thing **inside `of()` itself**, at the one site the sweep did not reach,
and it is worse than the sites that were fixed: there the text was built and dropped, here
it is built and **retained** inside the key.

## THE TWO REPAIRS, AND THEY HAVE DIFFERENT GATES

### A. Byte-preserving: memoise the `repr` per distinct subtree

Keep the key's bytes exactly as they are and stop recomputing the same text. `of()` already
memoises reference targets in `self._targets`; a parallel memo from the structure to its
rendered text would make each distinct subtree pay once instead of once per occurrence.

* **Gate**: the ordinary emission gate. `key()`'s bytes do not move, so
  `admitted_identities`, `harness.corpus_key` and the committed corpus store are untouched.
* **Risk**: low. The change is a cache, and the correctness argument is that `repr` of an
  immutable structure is a pure function of it.
* **What it does NOT fix**: the compounding. The outermost level still builds one very
  large string, and the retained total is still the sum of one string per distinct subtree.
  **This is the smaller win and it is the one that can land without regenerating anything.**
* **Verify first**: how much of the 68,452 is repeats rather than distinct subtrees. If the
  arms are mostly distinct, a memo buys little. `python -m survey union --bundle <dir>`
  gives the combinator population to compare against; this document deliberately does not
  guess the ratio.

### B. Structure-preserving: store the structure and sort BY the repr

```python
out.append((word, tuple(sorted((self.of(document, e, stack) for e in held), key=repr))))
```

`sorted(L, key=repr)` yields exactly the order `sorted(repr(x) for x in L)` yields, so the
census is unchanged. What changes is what is KEPT: the nested tuples — which already share
structure, so the retained object is the DAG rather than N serialisations of it — and the
strings become transient garbage. **This removes the compounding entirely**, because an
outer level now reprs a tuple of tuples rather than a tuple of kilobyte strings.

This is also the repair §9 actually asks for: the structure identifies itself and nothing is
serialised to do it.

* **Gate**: larger than the emission gate, and this is the part worth knowing before anyone
  starts. The key's CONTENT changes (strings become tuples). Equality classes are
  preserved — two nodes are equal under the new key exactly when they were equal under the
  old — so every grouping, every home and every census figure must come out identical, and
  that is the assertion to make. But `key()` renders `of()` to bytes for one caller,
  `admitted_identities`, whose sha256 digests are hashed by `harness.corpus_key`, and
  **those digests name the committed corpus files** — a store `codegen/held.py` documents as
  read "by DEFAULT, with no environment variable and no flag", because "a fresh checkout is
  the case the commit exists for".
* **So B renames every committed corpus entry.** Not a regeneration of a derived cache: a
  visible change to committed artifacts, which needs the owner's decision and a plan for
  the store, not just a green gate.

## WHAT I WOULD DO, IF IT WERE MINE TO DO — SUPERSEDED BY "WHAT LANDED" BELOW

**Measure the repeat ratio first** (one instrument run, no code change), because it decides
whether A is worth anything. Then land **A** if the ratio is high — it is cheap, byte-safe
and reviewable in isolation. Put **B** to the owner separately, with the corpus-rename cost
stated up front, because B is the repair that matches §9 and removes the compounding, and
it is the one that would take a worker's peak down rather than trim it.

**And neither is urgent on the suite's behalf.** The scheduler change is worth 38 % of wall
and touches no compiler code; this is worth memory, which stopped being the binding
constraint when the global-OOM reading was withdrawn. It is on this list because 76 % of
peak in one expression is a fact about the compiler that outlives the test suite — which is
why it goes to the owner rather than into this lane's own backlog.

---

## WHAT LANDED: C, A MULTISET — AND THE MEMORY READING THE MERGE DID NOT HAVE

The value at the `UNORDERED` arm is a `frozenset` of `(branch key, count)` whose
`__repr__` is the old rendering (`catalogue.Branches`). So:

* **§3a's order rule is held BY CONSTRUCTION** rather than by a sort. A set of counted
  branches cannot distinguish an order it does not store. The COUNT is why it is a multiset
  and not a set: `anyOf: [X, X]` and `anyOf: [X]` must stay two keys.
* **The sort is gone with the text that bought it.** `sorted()` needed a total order over
  heterogeneous members, which is the only reason `repr` was ever there; equality, not
  comparison, is what an order-insensitive key actually needs. **Neither a digest nor a
  structural comparator was required** — and no order anywhere comes from `hash()`: set
  EQUALITY is salt-free, set ITERATION ORDER is not, and its one reader is `__repr__`,
  which sorts the rendered text before returning. `PYTHONHASHSEED` cannot reach the key.
* **A's gate, not B's.** The bytes do not move, so nothing committed is renamed: this is
  repair B's structural win at repair A's gate, which is the possibility neither section
  considered.

### THE MEMORY, as a matched pair in one worktree

`python -m survey suite_memory --run tests_emit/test_a_patch_set_reaches_the_tree.py`,
both halves, same box, same invocation as THE MEASUREMENT above. Both runs end
`1 failed, 1 passed` — `test_every_patch_set_of_the_build_accounts_for_part_of_the_difference`
is red on trunk too and is in the 303-node failing set on both sides.

|                                    | trunk `d7057d688` | multiset |
|---|---|---|
| peak, as `memray` measured it      | **1.333 GiB** | **0.832 GiB** |
| THE SUBJECT, `catalogue.py:1068`   | **1.018 GiB, 68,452 allocs** | **does not appear** |
| its successor sites                | — | `:1152` 0.0019 GiB / 41,100 + `:951` 0.0093 GiB / 103,637 |
| the subject, total                 | 1.018 GiB | **0.011 GiB** — a 99 % fall at the site |
| all of `catalogue.py`              | 1.155 GiB over 2,583,539 allocs | 0.102 GiB over 1,840,829 |
| live allocations at the peak       | 3,732,304 | 6,854,742 |

The trunk half **REPRODUCES** the reading at the head of this file to the digit — 1.33 GiB
peak, 1.018 GiB and 68,452 allocations at line 1068 — which is what makes the pair a
comparison rather than two measurements.

**AND THE PEAK DID NOT FALL BY THE SITE'S FULL GIGABYTE, WHICH IS A FACT ABOUT THE PEAK AND
NOT A PARTIAL REPAIR.** 1.018 GiB left one site and the peak fell 0.501 GiB, because a peak
is a MOMENT: with the gigabyte gone the high-water mark is reached at a different point in
the run, where other owners are live. `emit.py:3645` reads 0.063 GiB before and 0.186 GiB
after and **did not grow** — the two numbers are taken at two different instants. So no
per-owner figure is comparable across these two runs EXCEPT at the subject, where the line
is absent from a 16,243-frame reading.

**THE ALLOCATION COUNT AT THE PEAK NEARLY DOUBLES, AND THAT IS THE TRADE.** A retained DAG
of small tuples and frozensets replaces a few very large strings — 38 % fewer bytes in 84 %
more live allocations. Under `--trace-python-allocators`, whose cost is per allocation, the
traced pytest wall rose 674 → 907 s. **A traced wall is not a run's wall**, and untraced the
same work is faster: the identity pass and the three structural collections fall 29.7 → 9.6 s
(`python -m survey decided_key`), and `./check`'s compile 3.58 → 2.05 s.

**WHY THE RENDERING STILL BEING THE SAME BYTES DOES NOT KEEP THE MEMORY.** It is the same
text, built at the same places, for the one reader that needs it — and it is now TRANSIENT.
`python -m survey decided_key` still prices the rendered root keys at 343,043,642 bytes over
1,059 documents; what changed is that those bytes are garbage the moment `sha256` has them,
instead of being retained inside every enclosing key and re-quoted at each level above.

### THE ACCURACY GATES, which were the merge's reason and are the stricter half

* `python -m survey decided_key --against trunk branches`: **0 of 1,059** document
  identities moved (`Resolved.key`), **0 of 1,059** root keys moved (`Admitted.key`), all
  three layers' partition digests unmoved — 170 / 2,098 / 891 groups;
* `./check`: `emitted 1059 / refused 0; accounted 1059`, 822 facts in 242 documents;
* `test_the_committed_tree_is_what_a_fresh_run_emits`: green;
* `python -m survey duplicates`: 2,395 class objects, 2,385 distinct types, 7
  cross-document groups, 8 decision-table rows — unchanged;
* `patches/8735/judgment.json`: **353 of 353** row key digests unchanged (`judgment.digest`'s
  own docstring says 109 and is stale by 244);
* `make emit-suite` both ways: failing-node SETS **identical**, 303 nodes each, 0 in either
  direction; collected 9,471 → 9,474 and passed 8,910 → 8,913, which is the three new tests
  and nothing else;
* `make gate` (`test_this_pair_meets_the_contract`): **2,641 passed**.

**The brief's trunk figure of "301 failed / 11,553 passed over 12,112 collected" is a
DIFFERENT invocation** and not this one: `make emit-suite` excludes
`test_the_grade_is_green.py::test_this_pair_meets_the_contract`, which `make gate` owns and
which is 2,641 pairs on its own. Re-measured here, trunk under `make emit-suite` is
303 / 8,910 / 9,471. The verdict above is a SET comparison between two runs of one
invocation, so the stale count does not reach it — but the next lane should not chase 12,112.
