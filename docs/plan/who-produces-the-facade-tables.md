# Who produces the facade tables after the consolidation

`src/adcp/types/__init__.py` carries four restatements of the public surface: `_OWNED`,
`_SPELLED`, `_NAMES_A_MODULE`, and `__all__`. It is the one file under `src/adcp/types/`
that the generator does not write, so every row in them is maintained by hand.

This document answers one question per table: who should produce it once step 2 is the
single mechanism. It is an input to step 4, not a repair. Nothing here edits source, and
nothing re-derives a table.

[The derived-surface inventory](derived-surface-inventory.md) is the starting list. It
counts 66 artefacts that restate public names and nine that a clause reaches. These four
are inside its "generated restatements under `src/adcp/types/`" row, and they are the ones
whose producer is not yet decided.

---

## The premise needs correcting in both directions

**These tables are not a second copy of `survey/adapter-surface-9.6.1.tsv`.** That file
holds 722 data rows and 755 distinct words. Measured against it:

| table | entries | keys also in the TSV |
|---|---|---|
| `_OWNED` | 1,054 modules, 5,118 distinct names | 715 of the 5,118 names |
| `_SPELLED` | 2,511 words | 324 words |
| `_NAMES_A_MODULE` | 907 words | 0 |
| `__all__` | 4,358 names | 661 |

And where the two do overlap, they state different facts. Take the 143 `_SPELLED` keys
that appear in the TSV with a `word`. The TSV's `name` column agrees with the table's
value for **4** of them, and differs for **139**:

```
word                        _SPELLED value              TSV name
AcceptancePolicyProfileId   StrMinLen1                  AcceptancePolicyProfileId
AcceptedLoss                LossesItem                  AcceptedLoss
AccountReference1           AccountReferenceAccountId   AccountReferenceById
```

The TSV records **upstream's** surface and how it maps to ours. `_SPELLED` records which
attribute **our** owning module answers to. Those are two different columns about two
different trees, so the TSV cannot be the source for any of the four.

**The drift has the cause the owner named, though.** These four are the compiler's own
output, recorded by hand in the one file the compiler does not write. Each states which
module binds which name, and under what spelling. So one fact has two producers. That is
why re-deriving makes the copy correct for one commit and changes nothing else.

So the answer for three of the four is **step 1, the compiler**, and not step 2 and not the
TSV. The fourth can be deleted outright.

---

## `_OWNED` — generate from step 1

**What it restates.** 1,054 module paths, each mapped to the tuple of names it owns: 5,118
distinct names in total.

**Does the TSV hold the equivalent rows?** No. 715 of the 5,118 names appear in it, and the
TSV carries no module-to-names mapping at all.

**Can the modules answer for themselves?** Not completely, and this is the measurement that
decides the verdict. Every emitted module carries an `__all__` written by the emitter, so
the obvious move is to drop the table and read those. Measured:

```
modules in _OWNED            1,054
__all__ agrees with the row    465
__all__ differs                574
module carries no __all__       15
```

Where it differs, `_OWNED` is the broader side. `adcp.types._schemas.a2ui.bound_value`
owns `A2UIBoundValueLiteralBoolean`, `A2UIBoundValueLiteralString`, and
`A2UIBoundValueLiteralNumber` in the table, and its `__all__` lists none of them. So the
table routes names that are importable but not exported, and `__all__` is a narrower fact.

**Verdict: generate it from step 1.** The compiler binds every one of those 5,118 names and
already knows the module it put each in. Emit the table into the generated tree and let the
hand-written file import it. The table is not redundant; its producer is wrong.

## `_SPELLED` — generate from step 1

**What it restates.** 2,511 words, each mapped to the attribute its owning module answers
to. Its own docstring states the contract:
*"Upstream's spelling and ours are two words for one object … Absent means the two
agree."*

**Does the TSV hold the equivalent rows?** No, as section 1 measures: 324 of 2,511 keys
appear, and on the 143 with a `word` the TSV's `name` disagrees 139 times.

**How much is mechanical?** 1,340 of the 2,511 values are a case-insensitive suffix of
their own word, so a rule could produce over half. The rest are the compiler's naming
decisions: case folding such as `A2UiBoundValue` against `A2UIBoundValue`, and numbered
branch names. No rule recovers those from the word alone.

**Verdict: generate it from step 1.** The compiler chooses both spellings, so it is the only
thing that can state the pair without guessing. A derivation that infers the pairing from
the word is what produced the `BuildCreativeResponse` collision: `codegen/facade.py` assumes
`ResponseN` is the Nth `oneOf` branch, upstream numbers by traversal order, and the two
disagree at three rows today.

## `_NAMES_A_MODULE` — DELETE, and resolve instead

**What it restates.** 907 words that name a module rather than a class, each mapped to its
module path.

**Does the TSV hold the equivalent rows?** No. Zero of the 907 appear in it.

**Can something else already answer it?** Yes, and this is the strongest of the four.
Measured:

```
entries                                907
importlib.util.find_spec resolves      907
word equals the module's last segment  883
```

Every row is answerable by asking the import system, and 883 of 907 need no data at all:
the word is the module's own last segment. The 24 exceptions are words whose document
has no module of its own, so each points at another module. Six of them name
`adcp.types._schemas.protocol.get_adcp_capabilities_response`.

**Verdict: delete the stored map.** Replace it with a resolution at lookup time plus a
generated list of the 24 exceptions. That removes 907 hand-maintained rows and leaves 24,
and a word that stops naming a module then fails at import rather than drifting silently.

## `__all__` — DELETE, derive from the other two

**What it restates.** 4,358 names, which is the fourth copy of the same fact.

**Does the TSV hold the equivalent rows?** 661 of the 4,358.

**Can something else already answer it?** Yes: it is the union of `_OWNED`'s names and
`_NAMES_A_MODULE`'s words, both of which this document already assigns a producer.
`codegen.facade.words()` is a fifth statement of it, and
`tests/test_one_name_one_module.py` compares two of the five.

**Verdict: delete the literal and compute it.** One line over the two tables above
replaces 4,358 rows. The comparison that exists to catch their disagreement then has
nothing left to compare.

---

## The shape of the answer

| table | rows restated | TSV equivalent | verdict |
|---|---|---|---|
| `_OWNED` | 1,054 modules, 5,118 names | 715 names, no mapping | generate from step 1 |
| `_SPELLED` | 2,511 words | 324 words, disagreeing 139 of 143 | generate from step 1 |
| `_NAMES_A_MODULE` | 907 words | none | **delete**, resolve plus 24 exceptions |
| `__all__` | 4,358 names | 661 names | **delete**, derive from the two above |

Two of the four go away, which removes 5,265 hand-maintained rows. The other two keep their
rows and change producer, which is what ends the drift: one fact, one mechanism, and the
compiler is the only thing that holds it.

**What this does not settle.** `codegen/facade.py` is the second producer, and `sanitise`
deletes it at step 6. The sequencing question is that lane's.

The `BuildCreativeResponse` collision has a cause outside all four tables. The emitter
binds `BuildCreativeResponse4` and `BuildCreativeResponse5` to one class, and leaves
`BuildCreativeError` with no numbered word. A fresh emission reproduces it, so the
committed tree is not the cause. [The derived-surface
inventory](derived-surface-inventory.md) names it rather than this document.
