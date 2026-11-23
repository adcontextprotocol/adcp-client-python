# 76 % of a worker's peak in one expression: `codegen/catalogue.py:1068`

**Proposal only.** This is compiler code on the emission path, so a change here needs the
emission gate — 1,059 documents, 0 refused, committed tree equals a fresh run — and, as
§4 below shows, rather more than that. Nothing is applied.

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

## WHAT I WOULD DO, IF IT WERE MINE TO DO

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
