# Regenerate the compatibility surface

The compatibility layer is generated, not hand-maintained. A table maps every public name an
upstream `adcp` release declares to the class this tree emits for the same subject, and a
writer turns those tables into the modules a consumer imports. This page is the runbook for
maintainers. For the name-by-name catalogue a consumer reads, see
[Porting an application off upstream `adcp`](migration-from-upstream.md).

## The pipeline in one sentence

List each upstream's classes, list ours, join each into a table, union the tables, and write
the modules from the union — so the public surface is a function of the emission plus the
joins, and nothing about it is a judgement call at the moment a name moves.

## There are TWO collections, because there are two upstreams to be reachable from

The owner, 2026-12-08, asked which way to go: *"So that it is reachable from 9.x and from
10.x."*

Upstream 9.6.1 is the release installed consumers have, and `CLAUDE.md`'s mapping section is
about never breaking a name that existed. Upstream 10.2.1 is the release whose machinery this
repository now ships. A word 10.2.1 uses and 9.6.1 never had was never in the first
collection's population, so nothing downstream could bind it — not because a key failed but
because the ask was never made.

**Measured on `claude/integrate-33` before the second collection existed:** of the 912 SDK
failures reading "cannot import name X from Y", **12 (1%) had a row in
`survey/adapter-surface-9.6.1.tsv`** at the module the import names. 851 of the rest were
`Implementation` absent from `adcp.types.capabilities`, a module whose own
`__adcp_restates_upstream__` marker said `"adcp 9.6.1"` and which restated that release's 66
names.

| | the collection | the table | AdCP bundle it pins | needs the re-pin hop |
|---|---|---|---|---|
| primary | upstream 9.6.1, `4ed0bce87` | `survey/adapter-surface-9.6.1.tsv` | 3.2.7 | **yes** |
| second | upstream 10.2.1, `5c78857d8^2` | `survey/adapter-surface-10.2.1.tsv` | 3.3.0 | no |

**Two tables and not one merged dump**, for two reasons (`survey/adapter_surface.SECOND_KEY_RULE`):

* a table is the faithful record of ONE collection against ONE release, which is what
  `--transitions` needs — a merged table changes its own population, and every verdict
  transition then reads as a row that moved;
* **the two keys do not need the same transport.** 9.6.1 pins AdCP 3.2.7 while this tree
  emits 3.3.0, so every content key of that join compares two emissions of two *different*
  documents and needs `Join.repin`'s hop through `--ours-was`. 10.2.1 pins 3.3.0, the bundle
  we emit — both trees' `src/adcp/ADCP_VERSION` say so — so for the second key both sides
  already agree on the document and the hop has nothing to transport. A merged dump would
  force one ladder on both.

Measured, so the claim is not just architectural: running the 10.2.1 join *with* the hop binds
**15 more rows of 10,585 and loses none** (`BOUND*` 9,307 → 9,322, 0 stopped, 0 moved), and
every one of the 15 is a word 9.6.1 also publishes, so the union covers them anyway. The hop
is kept for the primary and dropped for the second.

## The table is the artifact

Each table holds one row per public name its upstream declares. As of the 2026-12-08 join:

| | rows | `BOUND` | `BOUND-WITHOUT-A-KEY` |
|---|---|---|---|
| `adapter-surface-9.6.1.tsv` | 9,788 | 8,345 | 413 |
| `adapter-surface-10.2.1.tsv` | 10,585 | 8,870 | 437 |

The columns that carry the mapping:

| Column | What it holds |
|---|---|
| `name` | Upstream's public name |
| `target` | The class this tree emits for the same subject — **a list literal, parsed and never split on a dot** |
| `verdict` | `BOUND`, or why the name reaches nothing |
| `pairs` | The other upstream names that reach the same target |
| `how` | What the join matched on, such as `document+word` |
| `document` | The schema document the subject comes from |
| `note` | The resolution trail, including every rename hop |

The first header line records **which upstream the table is a collection against**, and the
second records the commit it was joined at.

**The mapping is many-to-one and the table says so.** Two rows reaching one class:

```
GetCreativeFeaturesResponse1        ->  ...get_creative_features_response.GetCreativeFeaturesResponseSuccess   BOUND
GetCreativeFeaturesSuccessResponse  ->  ...get_creative_features_response.GetCreativeFeaturesResponseSuccess   BOUND
```

Upstream spells one subject twice; this tree emits it once; both spellings bind. That is the
normal case, not an exception to explain.

## Run the phases

The trees cannot be imported into one interpreter, so the join needs a dump from each side
before it runs. Both upstreams live in this repository's own history, so phase 1 needs no
wheel and no network.

```bash
T=test-results/join
mkdir -p "$T"
UP961=$(mktemp -d); git archive 4ed0bce87    src/adcp | tar -x -C "$UP961"
UP1021=$(mktemp -d); git archive '5c78857d8^2' src/adcp | tar -x -C "$UP1021"

eval "$(scripts/worktree_env.sh --export)"   # or every phase measures a sibling checkout

# Phase 1a and 1b: dump each upstream's classes, on an interpreter carrying that upstream.
#
# --version IS NOT OPTIONAL HERE.  Without it the dump records the version of the
# DISTRIBUTION INSTALLED IN THE ENVIRONMENT, and the tree being dumped arrives on PYTHONPATH
# ahead of it.  Measured 2026-12-08: the 9.6.1 collection recorded 9.6.1 because the shared
# venv's editable metadata happened to say so, and the first 10.2.1 collection recorded
# 9.6.1 too -- same label, 12,667 declarations against 11,350, and every row of a join over
# it a claim about the wrong release.  Derive it from the revision:
V961=$(git show '4ed0bce87:pyproject.toml'   | sed -n 's/^version = "\(.*\)"/\1/p' | head -1)
V1021=$(git show '5c78857d8^2:pyproject.toml' | sed -n 's/^version = "\(.*\)"/\1/p' | head -1)

PYTHONPATH="$UP961/src" python survey/structural_signature.py \
    --dump "$T/up-961.sig.json" --side upstream --version "$V961" \
    --relax null-arm,const-default,inline-refs

PYTHONPATH="$UP1021/src" python survey/structural_signature.py \
    --dump "$T/up-1021.sig.json" --side upstream --version "$V1021" \
    --relax null-arm,const-default,inline-refs

# Phase 2: dump ours.  The whole DECLARED tree, not only the public surface --
# an inner shape nothing exports is still a declaration an adapter may name.
PYTHONPATH=.:src python survey/adapter_surface.py --dump-ours "$T/our.json"

# Phase 3: the SECOND collection's join.  One hop: --bundle defaults to the bundle this tree
# emits, which is the one 10.2.1 compiled, so no --ours-was.
PYTHONPATH=.:src python survey/adapter_surface.py \
    --ours "$T/our.json" --upstream "$T/up-1021.sig.json" \
    --table survey/adapter-surface-10.2.1.tsv

# Phase 4: the PRIMARY join, which unions the second table in and writes the modules.
PYTHONPATH=.:src python survey/adapter_surface.py \
    --ours "$T/our.json" --upstream "$T/up-961.sig.json" \
    --ours-was "$T/our-was.json" \
    --table survey/adapter-surface-9.6.1.tsv \
    --union-table survey/adapter-surface-10.2.1.tsv \
    --write src/adcp/types
```

Each phase-1 run takes about 2.5 minutes and each join about 4.
`--relax null-arm,const-default,inline-refs` tells the signature reader which differences
between the sides are decided rather than defects; drop it and the join reports settled
decisions as mismatches, and a dump taken at other settings is refused rather than joined.

**`--ours-was` is the FOURTH dump and it is the primary join's only.** It is our emission of
the bundle 9.6.1 compiled — a `--dump-ours` taken over the tree at the commit where it last
compiled `--bundle-was` (`schemas/cache/3.2` by default) — and `Join.repin` transports a
content key's answer through the schema NODE. Without it every content key of that join is
comparing two emissions of two different documents. Re-deriving it costs a whole 3.2
re-emission, so it is kept as an artefact.

**`--bundle` must be the bundle the EMISSION read, not the one upstream compiled.** The
pointer pools, the ordinal families and the scalar catalogue are read off it and compared
against `__adcp_schema__`, which the emitter wrote from the bundle *it* read. The join refuses
a bundle that is BEHIND the emission by deriving the test from the dump's own references, so a
lagging default fails loudly rather than walking the wrong documents. With `--ours-was` the
primary join's re-pin bound 208 names and declined 26, 2026-12-08.

**Run every phase.** A join alone joins against whatever dump is lying around, binds fewer
names, and writes a smaller surface. That failure is quiet: the writer succeeds and the layer
shrinks.

## The union: a word is reachable if EITHER upstream states it

`--union-table` is applied **after `--table` and before `--write`** — the table stays the
record of its own collection, and the surface is the union of both. It is **additive over the
primary**, which is three cases and no fourth:

| | what it means | 2026-12-08 |
|---|---|---|
| `added` | the pair is not in the primary's demand at all, because its collection never stated it | 969 rows, 745 of them bound |
| `filled` | the primary has the pair and binds it to nothing; the other collection binds it | 18 |
| `a circular verdict given a key` | the primary is `BOUND-WITHOUT-A-KEY` and the other reaches the SAME class by a real key | 6 |
| `kept` | the primary binds it; the other table changes nothing, whatever it says | 8,471 |

Over the 2026-12-08 run the union takes the primary's **9,788 rows to 10,757 and `BOUND*`
from 8,758 to 9,521**.

To re-read the union from the committed tables alone — no dumps, no join, nothing that
consults the live tree:

```bash
PYTHONPATH=.:src python survey/adapter_surface.py \
    --union-only survey/adapter-surface-9.6.1.tsv \
    --union-table survey/adapter-surface-10.2.1.tsv
```

### A subject conflict is REPORTED, never resolved by precedence

Where both releases bind one word to **different** classes of ours, `CLAUDE.md`'s four-shape
table applies and picking a winner silently is the failure it forbids. *"Account is the
account that the buy is for, and request/response about it is separate thing"* (the owner,
2026-12-08) — uniqueness of a WORD is not identity of a SUBJECT. So the union keeps the
primary, which is the binding a consumer has today and therefore not a new decision, and
writes the row out with both targets to `test-results/second-key/union.json`.

**67 pairs over 26 distinct words**, 2026-12-08. Most are upstream's own variant renumbering
seen from the names — `CLAUDE.md`'s "codegen variant numbering is unstable" paragraph —
reaching our tree as two different classes:

```
AgentDeployment            9.6.1: ...deployment.DeploymentPlatform   10.2.1: ...deployment.DeploymentAgent
CreateMediaBuyResponse3    9.6.1: ...CreateMediaBuyError             10.2.1: ...CreateMediaBuyResponseAsync
PrincipalReadFailedResult  9.6.1: ...FailedPrincipalRead             10.2.1: ...get_principal_response.Result
```

The third is half of a **swap**: `PrincipalUnconfiguredResult` is `Result` in 9.6.1 and
`Result4` in 10.2.1 while `PrincipalReadFailedResult` goes the other way, so a key that read
an ordinal off one release and applied it to the other would bind each of the two to the
other's subject. That is why the ordinal key is gated twice and why a tie refuses the row.

## Which words each collection states, before any join

```bash
PYTHONPATH=.:src python survey/adapter_surface.py \
    --upstream-delta test-results/join/up-961.sig.json test-results/join/up-1021.sig.json
```

Measured 2026-12-08 — 11,350 declarations against 12,667:

| | only 9.6.1 | only 10.2.1 | both |
|---|---|---|---|
| pairs `(module, name)` | 251 | **2,358** | 20,577 |
| bare words | 47 | **498** | 4,696 |

Of the 20,577 pairs both state, 20,502 are the same declaration and 75 are
`declaration-differs` — a CANDIDATE and not a verdict, because 68 of the 75 are upstream's own
generator renumbering. Whether a word is a subject conflict is decided one layer down, by the
union, where both sides have resolved to a class of ours.

## Gate the regeneration, and `BOUND` is NOT the gate

`CLAUDE.md` is explicit and it was measured: a re-emission held `BOUND` at **8,203 before and
8,203 after** and shipped a public surface with a word that raised `AttributeError`. A count
is a sum, and one row leaving `BOUND` while another arrives is invisible in it.

**1. Ask the surface.** One measurement, in a FRESH process:

```bash
PYTHONPATH=.:src python -c "
import adcp, adcp.types
for m in (adcp, adcp.types):
    bad = [n for n in m.__all__ if not hasattr(m, n)]
    print(m.__name__, len(m.__all__), 'names,', len(bad), 'raise', bad[:8])"
```

`adcp.__all__` 769 names / 0 raise and `adcp.types.__all__` 5,004 / 5 raise, 2026-12-08. The
five are `trust/v1` words and a known subject; `adcp.__all__` stood at 1
(`ProtocolTaskStatus`) before the second collection gave the join a key for it.

**2. Diff TRANSITIONS, not totals.**

```bash
PYTHONPATH=.:src python survey/adapter_surface.py \
    --transitions OLD.tsv survey/adapter-surface-9.6.1.tsv \
    --transitions-out test-results/second-key/transitions-961
```

The report names every row that newly binds, every row that stopped, and **every row that
stayed `BOUND` and moved target** — the one no verdict count can see.

**3. Re-measure from a FRESH process, and never grade a table a run just wrote.** Both
halves cost something. Measured 2026-12-08: re-running the 9.6.1 join over byte-identical
dumps, after its own write, turned 7 `DOCUMENT-NO-WORD-NO-IDENTITY` rows into
`BOUND-WITHOUT-A-KEY` and moved 3 targets. `BOUND-WITHOUT-A-KEY` asks the LIVE TREE, and by
then the live tree carried the previous run's output. Which is also why
`BOUND-WITHOUT-A-KEY` is a **non-result**: no key reaches the word, the layer binds it on its
own artefact, and `CLAUDE.md` records that as a deferred failure rather than a binding.

`tests_emit/test_both_upstreams_bind.py` holds these as clauses, including the ratchet over
the subject-conflict count.

## What `--write` owns, and what it does not

`--write src/adcp/types` rewrites the per-module alias files, including ones already red,
because a path this writer owns going stale has cost the project before. It skips a module
with no bound name and no file yet, so a regeneration never mints a module that exports
nothing.

**`src/adcp/types/__init__.py` is hand-written on purpose.** A package's own `__init__` is the
package, so the flat `adcp.types` names go to `_adapter.py` and `__init__` imports them. Lines
you add to `__init__` by hand survive a regeneration, and lines a regeneration needs there do
not appear by themselves. That asymmetry is the one place this pipeline expects a person.

**And a word upstream publishes at a MIRRORED module has no home this writer can give it.**
`adcp.types.domains.<domain>.<document>` is bound in `sys.modules` as the same object as
`adcp.types._schemas.<domain>.<document>` — the mirror *is* the module, which is what makes
`isinstance` hold across both spellings with nothing copied. So a name upstream declares there
that our `_schemas` module does not declare cannot be re-exported at that path, and the writer
refuses with *"a loader already answers for …"*. Measured 2026-12-08, this is **54 remaining
SDK failures at one module**: 42 `Sdk`, 11 `Account` and 1 `Component` against
`protocol/get-adcp-capabilities-response.json`. Each row is `BOUND` in the 10.2.1 table and
reachable at `adcp.types.capabilities`; the repair for the `domains` spelling belongs to the
mirror in `src/adcp/types/domains/__init__.py`, not to this table.

## Staleness is the failure mode

The tables describe the emission at the commit where each join ran. Change the emission and a
table goes stale, silently: the rows still name classes by their old spelling, those classes
no longer exist, and the names stop binding.

**Measured on 2026-11-20.** The `ejmg` patch pinned `status` on a response branch, which moved
`GetCreativeFeaturesResponseSuccess` to `GetCreativeFeaturesResponseCompleted`. The table still
named the old class from its 2026-11-14 join, so **21 compatibility names stopped binding and
six test modules stopped collecting**. Nothing failed that pointed at the table. It reached the
owner as a question about whether to keep a public spelling, which it never was — re-running
the join answers it.

So regenerate every collection in the same change that moves an emitted name, and treat a
drifted table as the defect rather than the rename.

## A name that reaches nothing has four answers, never five

`CLAUDE.md`'s section on mapping sets the rule: a name that existed before and does not now is
a mapping question. Every non-`BOUND` row owes one of these, and "it does not map" is not
among them:

| The old name's subject | The answer |
|---|---|
| This tree emits it under another name | Map it |
| This tree emits it split across several names | Map it one-to-many, saying which is which |
| This tree fails to emit it | A defect in the emitter — report it |
| No document states the subject any more | Closed, naming the document that dropped it |

`tests_emit/test_the_adapter_table_is_not_stale.ACCOUNTED` maps every verdict spelling onto
one of the four, so a new spelling cannot arrive unclassified. The 2026-12-08 primary join
leaves 1,443 rows non-`BOUND`: 692 `DOCUMENT-NO-WORD-NO-IDENTITY`, 413
`BOUND-WITHOUT-A-KEY`, 186 `DOCUMENT-NOT-IN-OUR-BUNDLE`, 107 `NO-DOCUMENT-NO-SUBJECT`, 29
`MODULE-HAS-NO-BUNDLE-SUBJECT`, 15 `NOT-A-TYPE` and 1 `UNRESOLVABLE-UPSTREAM`.

## Related instruments

- `survey/structural_signature.py` compares the two sides by a class's own resolved JSON
  schema, which is why a rename on either side does not break the join.
- `survey/mechanical_aliases.py --report` prints the 1:1 structural aliases.
- `survey/node_keyed_aliases.py --report` prints the node-keyed aliases.
- `survey/name_table.py` and `survey/emit_legacy_names.py` are a SECOND pipeline over a second
  table (`survey/name-table-9.6.1.json`), and it is still keyed on 9.6.1 alone.
- `verdicts/name-mapping.md` answers a narrower question: which of upstream's names block
  upstream's own test files, 113 of 1,105. It is not these tables and does not replace them.
