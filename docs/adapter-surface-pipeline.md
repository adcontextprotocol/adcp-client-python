# Regenerate the compatibility surface

The compatibility layer is generated, not hand-maintained. A table maps every public name an
upstream `adcp` release declares to the class this tree emits for the same subject, and a
writer turns those tables into the modules a consumer imports. This page is the runbook for
maintainers. For the name-by-name catalogue a consumer reads, see
[Porting an application off upstream `adcp`](migration-from-upstream.md).

## `make regenerate` RUNS ALL OF THIS, and the order is why it exists

```bash
eval "$(scripts/worktree_env.sh --export)"
make regenerate
```

Four steps: the tree, `codegen.mirror.compositions`, the four joins with the three
downstream producers, then `make suites-run`. Read the phases that follow when you need to
run one alone or to understand what a step grades; reach for the command otherwise, because
assembling the sequence by hand is how the order goes wrong.

**THE STEP THIS DOCUMENT USED TO OMIT, and what omitting it cost.**
`codegen.mirror.compositions` runs BEFORE the join, not after. `--write` screens every row
by asking whether the target's module BINDS the word, so every generated module it reads has
to be current when it runs -- and `src/adcp/types/<domain>.py` is generated while no phase
listed here wrote it. Measured 2026-12-13 with the compositions after the join instead: the
screen refused 85 rows against a stale `adagents.py` and **31 `AuthorizedAgents<N>` words
left `adcp.types.__all__`** while their target classes existed throughout. Nothing reported
it, because the words were absent rather than raising and a `BOUND` total cannot see a row
the writer declined.

The command refuses three things rather than guessing: a second emission writer, a missing
inherited dump, and a surface that cannot answer for itself
(`scripts/regenerate_check.py` -- every module imports, no live `__all__` word raises).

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

Each table holds one row per public name its upstream declares. As of the 2026-12-09 join at
`7aaeb36a2`:

| | rows | `BOUND` | `BOUND-WITHOUT-A-KEY` |
|---|---|---|---|
| `adapter-surface-9.6.1.tsv` | 9,832 | 8,373 | 432 |
| `adapter-surface-10.2.1.tsv` | 10,586 | 8,881 | 432 |

Unioned: **10,758 rows, `BOUND*` 9,525**, 35 subject conflicts.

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

**THE FOUR DUMPS, AND WHICH OF THEM A RUN HAS TO RE-TAKE.** Three are functions of something
that does not move and one is a function of the emission, and conflating them is how a run
reuses the wrong artefact:

| dump | a function of | re-take it when |
|---|---|---|
| `up-961.sig.json` | upstream `4ed0bce87` | never |
| `up-1021.sig.json` | upstream `5c78857d8^2` | never |
| `our-was.json` | our emission of bundle **3.2** | never (it costs a whole 3.2 re-emission) |
| `our.json` | **our emission as it stands now** | **every time the tree moves** |

So `--ours` is the only one a regeneration owes, and the cheapest check that an inherited one
is current is to take a fresh `--dump-ours` and `cmp` it: identical bytes means the emission
has not moved. Measured 2026-12-09, that check is what established the figures above, and
phase 2 costs 31 seconds.

```bash
T=test-results/join
mkdir -p "$T"
S=/srv/ws/.adcp-scratch/$(basename "$PWD")   # NOT /tmp, and NOT inside the worktree
mkdir -p "$S/up961" "$S/up1021"
git archive 4ed0bce87     src/adcp | tar -x -C "$S/up961"
git archive '5c78857d8^2' src/adcp | tar -x -C "$S/up1021"
UP961="$S/up961"; UP1021="$S/up1021"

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

# Phase 3b: the DOMAIN COMPOSITIONS, which phase 4 reads.  BEFORE the join, never after.
PYTHONPATH=.:src python -m codegen.mirror.compositions

# Phase 4: the PRIMARY join, which unions the second table in and writes the modules.
PYTHONPATH=.:src python survey/adapter_surface.py \
    --ours "$T/our.json" --upstream "$T/up-961.sig.json" \
    --ours-was "$T/our-was.json" \
    --table survey/adapter-surface-9.6.1.tsv \
    --union-table survey/adapter-surface-10.2.1.tsv \
    --write src/adcp/types
```

**AND PHASE 4 IS NOT THE FIRST ONE EITHER: `codegen.mirror.compositions` RUNS BEFORE IT.**
`--write` screens every row by asking whether the target's module BINDS the word -- that is
the screen whose refusal reads `TARGET NOT BOUND BY ITS MODULE` -- so every generated module
it consults has to be current when it runs. `src/adcp/types/<domain>.py` is generated, the
join's targets name it (`adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem`),
and nothing in phases 2 to 6 writes it.

**Measured 2026-12-13, running the compositions AFTER phase 4 instead:** the screen refused
85 rows against a stale `adagents.py` and **31 `AuthorizedAgents<N>` words left
`adcp.types.__all__`** while their target classes existed throughout. No count showed it and
no gate caught it: the words were ABSENT rather than raising, and `BOUND` cannot see a
row the writer declined. Diffing `__all__` against the previous commit is what found it, and
re-running the phases in this order restored all 31.

**AND PHASE 4 IS NOT THE LAST PHASE.** Two generated artefacts sit downstream of `--write`
and neither is written by it, so a run that stops at phase 4 ships a surface whose top layer
still answers from the previous one:

```bash
# Phase 5: the N:1 legacy-name layer, over its OWN two dumps (see the section below).
PYTHONPATH=.:src python -m survey emit_legacy_names

# Phase 6: the FACADE's four literals -- __all__, _OWNED, _SPELLED, _NAMES_A_MODULE -- and
# the `if TYPE_CHECKING:` re-export block.  LAST, because it reads the committed package.
PYTHONPATH=.:src python scripts/regenerate_facade.py
```

**Phase 6 is where a moved subject actually reaches a consumer, and skipping it is how one
shipped.** Measured 2026-12-09: with both tables re-joined and `_adapter.py` and `aliases.py`
rewritten to say `DeploymentAgent as AgentDeployment`, `from adcp.types import
AgentDeployment` STILL handed back `DeploymentPlatform` — because `src/adcp/types/__init__.py`
carries `_SPELLED["AgentDeployment"] = "DeploymentPlatform"` and a `TYPE_CHECKING` import to
match, and the facade's lookup chain consults that table ahead of the alias layer. The
pipeline's own sentence below — *"`src/adcp/types/__init__.py` is hand-written on purpose"* —
is true of its lookup shim and **not** of those four literals, which `codegen/facade.py` owns.

Each phase-1 run takes about 2.5 minutes, phase 2 about 30 seconds and each join about 25.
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
primary join's re-pin bound 195 names and declined 26, 2026-12-09.

**Run every phase.** A join alone joins against whatever dump is lying around, binds fewer
names, and writes a smaller surface. That failure is quiet: the writer succeeds and the layer
shrinks.

## The union: a word is reachable if EITHER upstream states it

`--union-table` is applied **after `--table` and before `--write`** — the table stays the
record of its own collection, and the surface is the union of both. It is **additive over the
primary**, which is three cases and no fourth:

| | what it means | 2026-12-09 |
|---|---|---|
| `added` | the pair is not in the primary's demand at all, because its collection never stated it | 926 rows, 702 of them bound |
| `filled` | the primary has the pair and binds it to nothing; the other collection binds it | 18 |
| `a circular verdict given a key` | the primary is `BOUND-WITHOUT-A-KEY` and the other reaches the SAME class by a real key | 24 |
| `kept` | the primary binds it; the other table changes nothing, whatever it says | 8,534 |

Over the 2026-12-09 run the union takes the primary's **9,832 rows to 10,758 and `BOUND*`
to 9,525**.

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

**35 pairs over 17 distinct words**, 2026-12-09, down from 68 over 26. The drop is not a
policy change: it is the ordinal key's third gate (below), after which the two collections
AGREE about `AgentDeployment`, `Deployment2`, `CreateMediaBuyResponse3`,
`RequestProposalsResponse1..3`, `RefineProposalsResponse1` and the `Legacy*` spellings of
them. **Two independently-keyed collections converging on one class is the strongest
evidence a key repair can have**, and it is the reading to take when this count falls.

What remains is mostly upstream's own variant renumbering seen from the names —
`CLAUDE.md`'s "codegen variant numbering is unstable" paragraph — reaching our tree as two
different classes:

```
PrincipalReadFailedResult  9.6.1: ...FailedPrincipalRead   10.2.1: ...get_principal_response.Result
```

That one is half of a **swap**: `PrincipalUnconfiguredResult` is `Result` in 9.6.1 and
`Result4` in 10.2.1 while `PrincipalReadFailedResult` goes the other way, so a key that read
an ordinal off one release and applied it to the other would bind each of the two to the
other's subject.

### A disagreement between the two tables is a reading, and `document+ordinal` was its author

**Measured 2026-12-09 over the committed pair:** 68 rows bound to different classes, over 26
words. **31 of them, over 10 words and 4 documents, were keyed by `document+ordinal` on BOTH
sides** — the same key, the same documents, two answers — so the disagreement was not two
releases differing but one key being unsound. 17 of the 31 had the 9.6.1 side reading *"best
field-set overlap 0.75 / 0.64 / 0.53"* where the 10.2.1 side read *"field sets equal"*, which
is exactly `Join.repin`'s own sentence about a content key across a bundle bump: 9.6.1
compiled AdCP 3.2.7 and `core/deployment.json#/oneOf/1` gained nine properties in 3.3.0, so
upstream's 7-field `Deployment2` stopped EQUALLING our 16-field `DeploymentAgent` and the
7-field `DeploymentPlatform` out-scored it 0.75 to 0.44.

**And `repin` could not help, because it is a LAST EXIT.** It runs only for a row that did not
bind, and these rows bound — to the wrong class. The repair is therefore in the key:

1. **the family is an INJECTION.** The key's first gate already asserts a bijection
   (`len(family) == len(branches) + 1`), so two of their arms reaching one branch of ours
   contradicts its own premise. Measured before the repair: **7 of 86 families bound
   non-injectively, 113 rows**, worst of them `RequestProposalsResponse`, where all FOUR arms
   took `...Submitted`.
2. **a collision is broken by the PINS first.** A shared key pinned to two values is an
   instance the branch refuses, which is the comparison the second gate already makes
   positionally — applied per `(arm, branch)` it can DECIDE and not only veto.
3. **a tie is a tie at whatever score it happens at.** The pinned-consts and behavioural
   tiers were reachable only from a tie at 1.00; a tie at any other score fell through to
   `sorted(...)[0]`, which resolves by the branch's dotted PATH — alphabetically, on no
   evidence. `ProposedCompleted`, `ProductsAvailableCompleted` and `RejectedCompleted` state
   the SAME 25 fields, so every arm scored 0.64 at all three and took the alphabetical last.

After all three: **0 rows stopped binding in either table**, 3 and 6 newly bind, 105 and 76
move target, and every move puts the word at its own document's own arm. `BOUND*` moved
8,802 → 8,805 and 9,307 → 9,313 — which is why the reading is the TRANSITION report and never
the total.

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

`adcp.__all__` 769 names / 0 raise and `adcp.types.__all__` 4,979 / 5 raise, 2026-12-09. The
five are `trust/v1` words and a known subject; `adcp.__all__` stood at 1
(`ProtocolTaskStatus`) before the second collection gave the join a key for it.

**1b. AND ASK WHAT EACH WORD DENOTES, BECAUSE "IT RESOLVES" IS NOT "IT MEANS THE SAME
THING".** This is the gate the repository did not have, and `AgentDeployment` is the
measurement that says so: at `a177b7bcc` the word was `DeploymentAgent`, at `7aaeb36a2` it
was `DeploymentPlatform`, and **both halves of gate 1 read identically on both sides** — 769
/ 0 and 4,979 / 5 — because a word bound to the wrong class still resolves. `CLAUDE.md`: *"a
public word that changes meaning while staying importable is the worst available outcome."*

```bash
PYTHONPATH=.:src python survey/adapter_surface.py --public-subjects \
    --subjects-out test-results/public-subjects/before
# ... regenerate (phases 3-6) ...
PYTHONPATH=.:src python survey/adapter_surface.py --public-subjects \
    --subjects-out test-results/public-subjects/after \
    --subjects-was test-results/public-subjects/before/subjects.json
```

The subject is the NODE — `__adcp_schema__`'s `(document, pointer)`, which every emitted
class carries — and not the class's name, so a RENAME reads as `renamed_same_node` and a
changed meaning reads as `subject_moved`. That distinction is the whole point: `CLAUDE.md`'s
mapping section says a respelling is nobody's problem, and a word that comes to denote
another node is the break.

**Measured 2026-12-09 over the three key repairs below: 5,748 published words, 4,058 of them
carrying a node, SUBJECT MOVED 28, renamed at the same node 0, gone 0, arrived 0, raises 5 on
both sides.** All 28 are repairs and each is verifiable against its document's own arm order:

```
adcp.AgentDeployment     core/deployment.json#/oneOf/0 (DeploymentPlatform)
                      -> core/deployment.json#/oneOf/1 (DeploymentAgent)
adcp.SyncCreativesResponse3  core/task-submitted.json#        (TaskSubmitted)
                      -> creative/sync-creatives-response.json#/oneOf/2 (SyncCreativesResponseAsync)
```

`tests_emit/test_a_public_word_keeps_its_subject.py` holds this as clauses, including the
injectivity claim read straight off the committed tables — which needs no dump, no bundle and
no join, so it runs on a clean checkout.

**And the gate nearest to it would not have caught this.**
`tests/test_two_words_two_subjects.py` grades "two words of one module resolve to ONE class
while a sibling is unreachable", and its own screen is *"a sibling is a PROPERTY, never a
union branch"* — added because six of its seven findings were `oneOf` branch positions.
`DeploymentAgent` beside `DeploymentPlatform` is exactly a `oneOf` sibling, so the screen that
makes that gate quiet is the screen that blinds it to this class of defect. (It is also red
at `7aaeb36a2` on an unrelated cause: `adcp.types.experimental_identity` imports `Account`
from the mirrored `domains.protocol.get_adcp_capabilities_response`, which is the
`domains`-mirror gap below.)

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
mirror in `src/adcp/types/domains/__init__.py`, not to this table. Re-measured 2026-12-09
over the union's own contributions, this refusal accounts for **245 of the 253 rows that
reach no path** — the table two sections above.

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
one of the four, so a new spelling cannot arrive unclassified. The 2026-12-09 primary join
leaves 1,459 rows non-`BOUND`: 690 `DOCUMENT-NO-WORD-NO-IDENTITY`, 432
`BOUND-WITHOUT-A-KEY`, 185 `DOCUMENT-NOT-IN-OUR-BUNDLE`, 107 `NO-DOCUMENT-NO-SUBJECT`, 29
`MODULE-HAS-NO-BUNDLE-SUBJECT`, 15 `NOT-A-TYPE` and 1 `UNRESOLVABLE-UPSTREAM`.

### A second-key word that reaches no path is the WRITER's two refusals, not a stale table

**Measured 2026-12-09, because this reached a triage as "98 of 231 second-key `BOUND` words
are reachable at no path, because `legacy_names.py` was never regenerated from the UNION".**
Over the 720 rows the union contributes (702 `added` + 18 `filled`), asked of the live tree at
the row's own module, at `adcp.types` and at `adcp`:

| | rows | distinct words | why |
|---|---|---|---|
| reachable somewhere | 467 | | |
| **unreachable, at a MIRRORED `adcp.types.domains.*` path** | **245** | 144 | *"a loader already answers for …"* — the mirror IS the `_schemas` module object, so there is no path to re-export at |
| **unreachable, at a module the writer does not own** | **8** | 8 | *"a module of ours, which this writer did not write"* — 5 at `adcp.types.error_details`, 3 at `adcp.types.experimental_identity` |

So the population is 253 of 720 and **both causes are refusals this writer prints by name**;
none is a stale table, and `legacy_names.py` does not take the union as an input at all — it
is rendered from `survey/name-table-9.6.1.json`, the second pipeline's own table. Verified
alongside: every `target` in both committed tables resolves in the live tree, 0 of 9,832 and
0 of 10,586. A re-join of the 10.2.1 table at `7aaeb36a2` with the key unchanged reported
**0 stopped binding and 0 moved target**, so the `joined at f2fb0e184` stamp was stale in its
provenance and not in its content.

## The SECOND pipeline's two dumps, which had no producer at all

`survey/name_table.py` derives the N:1 table that `survey/emit_legacy_names.py` renders into
`src/adcp/types/legacy_names.py` (phase 5 above), and it reads a BINDING dump per side — a
different reading from `structural_signature`'s, because the unit is every public
module-scope name and not every class.

**Until 2026-12-09 it read `/tmp/bind_up.json` and `/tmp/bind_ours.json`, hardcoded, at module
scope, and nothing in the repository produced them.** Both files were dated **Nov 12**, so
every regeneration of `legacy_names.py` in this programme consumed a four-week-old reading of
two trees that had since moved; the read was at module scope, so `import name_table` raised
`FileNotFoundError` on a machine that did not happen to have them, and the whole pipeline
could not be run from a clean checkout. It also broke `CLAUDE.md`'s rule that an artefact goes
under `test-results/` — nobody could see which revision a run had read.

```bash
T=test-results/name-table
S=/srv/ws/.adcp-scratch/$(basename "$PWD")

# Their side: the WHOLE tree, because a word in upstream's hand-written layer -- aliases,
# _eager, guards, registry, base -- is still a word their code and their tests import.
PYTHONPATH="$S/up961/src" python survey/name_table.py --dump "$T/bind-up.json"

# Our side: _schemas AND NEVER THE FACADE.  `adcp.types` exists to resolve a name THROUGH the
# layer this pipeline is about to write, so reading it asks that layer what it currently says.
PYTHONPATH=.:src python survey/name_table.py --dump "$T/bind-ours.json" \
    --root adcp.types._schemas

PYTHONPATH=.:src python survey/name_table.py          # derive the table from the two dumps
```

**The producer is validated against the frozen snapshot: `bind-up.json` comes back
BYTE-IDENTICAL to `/tmp/bind_up.json`** — 21,496 bindings, 7,127,137 bytes — which both proves
the walk and identifies what produced the snapshot in the first place.

**Our side cannot be validated that way, and that is the open half.** The Nov-12 `bind_ours`
walked the whole facade (32,502 bindings, 20,115 of them under `_schemas`); a `_schemas`-rooted
dump today reads 22,536, with 1,965 of the old keys gone and 4,386 new. Re-deriving
`survey/name-table-9.6.1.json` from it moves **229 rows out, 325 in and 251 to a different
target** — including `AgentDeployment`, whose committed row reads
`adcp.types.aliases.AgentDeployment`, a target inside the layer this table FEEDS. That is a
circular row and `CLAUDE.md` calls a circular verdict a deferred failure, so it wants
repairing; but 805 moved rows is its own change with its own verification, and a facade-rooted
re-derivation does not reproduce the committed table either (389 moved), because the emission
moved under it. So the dumps now have a producer and an artefact path, and **which root our
side takes is a decision still to be recorded.**

## Related instruments

- `survey/structural_signature.py` compares the two sides by a class's own resolved JSON
  schema, which is why a rename on either side does not break the join.
- `survey/mechanical_aliases.py --report` prints the 1:1 structural aliases.
- `survey/node_keyed_aliases.py --report` prints the node-keyed aliases.
- `survey/name_table.py` and `survey/emit_legacy_names.py` are a SECOND pipeline over a second
  table (`survey/name-table-9.6.1.json`), and it is still keyed on 9.6.1 alone. It has its own
  two dumps — see below.
- `verdicts/name-mapping.md` answers a narrower question: which of upstream's names block
  upstream's own test files, 113 of 1,105. It is not these tables and does not replace them.
