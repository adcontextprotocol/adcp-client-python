# Regenerate the compatibility surface

The compatibility layer is generated, not hand-maintained. A join table maps every public
name an upstream `adcp` release declares to the class this tree emits for the same
subject; the resolution turns those claims into one committed binding table,
`survey/identifier-resolution.tsv`; and the writers render that table into the modules a
consumer imports. This page is the runbook for maintainers. For the name-by-name
catalogue a consumer reads, see
[Porting an application off upstream `adcp`](migration-from-upstream.md). For what a
claim is and the precedence that decides a contested identifier, see
[The alias layer](plan/alias-layer.md).

## `make regenerate` RUNS ALL OF THIS, and the order is why it exists

```bash
eval "$(scripts/worktree_env.sh --export)"
make regenerate
```

Five steps, in order: the tree; `codegen.mirror.compositions`; the joins, which produce
their tables and nothing else; the resolution, `python -m survey resolution --write`;
then the renderers, and `make suites-run`. Read the phases that follow when you need to
run one alone or to understand what a step grades; reach for the command otherwise,
because assembling the sequence by hand is how the order goes wrong.

Two ordering rules carry the whole sequence:

* **`codegen.mirror.compositions` runs before the joins.** The dumps and the resolution
  consult the generated `src/adcp/types/<domain>.py` modules, so those modules have to be
  current before anything reads them. Against a stale composition a true claim cannot be
  verified, and an unverifiable claim becomes a refused row.
* **The resolution runs after the joins and before every module writer.** The joins
  propose, the resolution decides, and the writers render. A writer handed no row writes
  nothing, and a writer refuses a table whose recorded tree digest is not the committed
  tree's — so a renderer run out of order stops instead of shipping a surface decided
  against another emission.

The command refuses three things rather than guessing: a second emission writer, a missing
inherited dump, and a surface that cannot answer for itself
(`scripts/regenerate_check.py` -- every module imports, no live `__all__` word raises).

## The pipeline in one sentence

List each upstream's classes, list ours, join each into a table, resolve every claim into
one row of `survey/identifier-resolution.tsv`, and render the modules from the rows — so
the public surface is a function of the emission plus the committed claim artifacts, and
nothing about it is a judgement call at the moment a name moves.

## There are TWO collections, because there are two upstreams to be reachable from

The surface is reachable from code written against 9.x and from code written against 10.x.

Upstream 9.6.1 is the release installed consumers have, and `CLAUDE.md`'s mapping section is
about never breaking a name that exists. Upstream 10.2.1 is the release whose machinery this
repository ships. A word 10.2.1 uses and 9.6.1 does not is not in the 9.6.1 collection's
population, so a single collection cannot bind it — not because a key fails but because the
claim is never made. Each release therefore gets its own collection.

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
  agree on the document and the hop has nothing to transport. A merged dump would force one
  precedence order on both.

The hop therefore runs for the primary join and not for the second — and every row the hop
could add to the 10.2.1 join is a word 9.6.1 also publishes, so the union covers it anyway.

## The table is the artifact

Each table holds one row per public name its upstream declares. The committed pair holds:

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
second records the commit the join ran at.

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
| `our.json` | **our emission as it stands** | **every time the tree moves** |

So `--ours` is the only one a regeneration owes, and the cheapest check that an inherited one
is current is to take a fresh `--dump-ours` and `cmp` it: identical bytes means the emission
has not moved, and phase 2 costs about 30 seconds.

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
# ahead of it -- so both dumps can carry one label and every row of a join over either is a
# claim about the wrong release.  Derive it from the revision:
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

# Phase 3: the DOMAIN COMPOSITIONS.  BEFORE the joins, so every generated module a
# later step consults is current when it is read.
PYTHONPATH=.:src python -m codegen.mirror.compositions

# Phase 4a: the SECOND collection's join.  One hop: --bundle defaults to the bundle this
# tree emits, which is the one 10.2.1 compiled, so no --ours-was.
PYTHONPATH=.:src python survey/adapter_surface.py \
    --ours "$T/our.json" --upstream "$T/up-1021.sig.json" \
    --table survey/adapter-surface-10.2.1.tsv

# Phase 4b: the PRIMARY join, which unions the second table in.  Tables only: nothing is
# written to src/ until the resolution has decided every row.
PYTHONPATH=.:src python survey/adapter_surface.py \
    --ours "$T/our.json" --upstream "$T/up-961.sig.json" \
    --ours-was "$T/our-was.json" \
    --table survey/adapter-surface-9.6.1.tsv \
    --union-table survey/adapter-surface-10.2.1.tsv

# Phase 5: THE RESOLUTION.  Reads the claim sources -- codegen/published.json, both join
# tables, the emitted tree's export surface -- applies the precedence, and writes
# survey/identifier-resolution.tsv: one row per (namespace, identifier), one
# (module, attribute), a verdict, and evidence naming a document.
PYTHONPATH=.:src python -m survey resolution --write

# Phase 6: the RENDERERS, each a projection of resolution rows for its own namespace.
# None decides a target; each refuses an identifier with no row.
PYTHONPATH=.:src python survey/adapter_surface.py --write src/adcp/types  # upstream module paths
PYTHONPATH=.:src python -m survey emit_legacy_names                       # legacy_names.py
PYTHONPATH=.:src python scripts/regenerate_facade.py                      # the flat root's literals
PYTHONPATH=.:src python -m codegen.mirror.stubs                           # the typed projection
```

**Run all four renderers, because each serves a namespace the others do not.** The
facade's four literals in `src/adcp/types/__init__.py` — `__all__`, `_OWNED`, `_SPELLED`
and `_NAMES_A_MODULE` — and its `if TYPE_CHECKING:` re-export block belong to
`codegen/facade.py`; the adapter writer owns the per-module alias files at upstream's
module paths; `emit_legacy_names` owns `legacy_names.py`; and the stub mirror renders
the typed projection, which is what keeps the type checker and the runtime in agreement
by construction. All four read the same rows, so the layers cannot answer differently
for one word — and a renderer that is skipped leaves its namespace serving rows the
table has superseded, which the per-row identity gate reports with the rows named.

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
primary join's re-pin binds 195 names and declines 26.

**Run every phase.** A join over a stale dump proposes fewer claims, the resolution then
decides over an incomplete claim set, and the surface shrinks. The shrink is quiet at the
join and visible only in the resolution's verdict transitions, so take the dumps the
table above owes rather than reusing whichever is lying around.

## The union: a word is reachable if EITHER upstream states it

`--union-table` is applied **after `--table`** — the table stays the record of its own
collection, and the union is the claim set the resolution reads, so the surface serves a
word if either release states it. The union is **additive over the primary**, which is
three cases and no fourth:

| | what it means | rows |
|---|---|---|
| `added` | the pair is not in the primary's demand at all, because its collection never stated it | 926 rows, 702 of them bound |
| `filled` | the primary has the pair and binds it to nothing; the other collection binds it | 18 |
| `a circular verdict given a key` | the primary is `BOUND-WITHOUT-A-KEY` and the other reaches the SAME class by a real key | 24 |
| `kept` | the primary binds it; the other table changes nothing, whatever it says | 8,534 |

The union takes the primary's **9,832 rows to 10,758 and `BOUND*` to 9,525**.

To re-read the union from the committed tables alone — no dumps, no join, nothing that
consults the live tree:

```bash
PYTHONPATH=.:src python survey/adapter_surface.py \
    --union-only survey/adapter-surface-9.6.1.tsv \
    --union-table survey/adapter-surface-10.2.1.tsv
```

### A subject conflict is a row that records both targets

Where the two releases bind one word to **different** classes of ours, no precedence
resolves it. Uniqueness of a word is not identity of a subject, and a rule that picked a
winner would retarget an import no consumer chose to move. The resolution represents
such a word as one `ESCALATED` row of `survey/identifier-resolution.tsv`: both claims,
both targets, each tagged with the release that states it and with evidence naming its
document. A row with two targets is not a decided row, so no renderer serves the word —
it is absent from the surface rather than quietly meaning one of two things — and the
row itself is the question, standing where the answer will be recorded.

When the count of such rows falls, the reading to take is that a join key improved:
two independently keyed collections converging on one class is the strongest evidence a
key repair can have.

Most of these rows are upstream's own variant renumbering seen from the names —
`CLAUDE.md`'s "codegen variant numbering is unstable" paragraph — reaching our tree as
two different classes:

```
PrincipalReadFailedResult  9.6.1: ...FailedPrincipalRead   10.2.1: ...get_principal_response.Result
```

That one is half of a **swap**: `PrincipalUnconfiguredResult` is `Result` in 9.6.1 and
`Result4` in 10.2.1 while `PrincipalReadFailedResult` goes the other way, so a key that read
an ordinal off one release and applied it to the other would bind each of the two to the
other's subject.

### A disagreement between the two tables is a reading of the key, not of the releases

Where the two tables bind one word to different classes and both rows carry the same `how`
— the same key, the same documents, two answers — the disagreement is one key being
unsound, not two releases differing. The signature of a content key across a bundle bump
is a 9.6.1 note reading *"best field-set overlap 0.75 / 0.64 / 0.53"* beside a 10.2.1 note
reading *"field sets equal"* — which is `Join.repin`'s own sentence: 9.6.1 compiles AdCP
3.2.7, so where a document gains properties in 3.3.0 (`core/deployment.json#/oneOf/1`
gains nine), upstream's 7-field class does not EQUAL our 16-field emission of the same
node, and overlap scoring then prefers the thinner sibling.

**And `repin` cannot repair such a row, because it is a LAST EXIT.** It runs only for a row
that did not bind, and a mis-bound row has bound — to the wrong class. The repair belongs
in the key, which holds three properties:

1. **the family is an INJECTION.** The key's first gate asserts a bijection
   (`len(family) == len(branches) + 1`), so two of their variants reaching one branch of
   ours contradicts its own premise, and the key refuses rather than binds.
2. **a collision is broken by the PINS first.** A shared key pinned to two values is an
   instance the branch refuses, which is the comparison the second gate makes
   positionally — applied per pair, one of their variants against one of our branches, it
   can DECIDE and not only veto.
3. **a tie is a tie at whatever score it happens at.** The pinned-consts and behavioural
   tiers break a tie at any score, not only at 1.00, because the fallback —
   `sorted(...)[0]`, which resolves by the branch's dotted PATH — is alphabetical and
   stands on no evidence. Ties below 1.00 are ordinary: `ProposedCompleted`,
   `ProductsAvailableCompleted` and `RejectedCompleted` state the SAME 25 fields, so every
   variant scores 0.64 against all three.

A key change is read in the TRANSITION report and never in the totals: `BOUND*` moves by
single digits while scores of rows move target, and only the transitions name them.

## Which words each collection states, before any join

```bash
PYTHONPATH=.:src python survey/adapter_surface.py \
    --upstream-delta test-results/join/up-961.sig.json test-results/join/up-1021.sig.json
```

Over the two pinned revisions — 11,350 declarations against 12,667:

| | only 9.6.1 | only 10.2.1 | both |
|---|---|---|---|
| pairs `(module, name)` | 251 | **2,358** | 20,577 |
| bare words | 47 | **498** | 4,696 |

Of the 20,577 pairs both state, 20,502 are the same declaration and 75 are
`declaration-differs` — a CANDIDATE and not a verdict, because 68 of the 75 are upstream's own
generator renumbering. Whether a word is a subject conflict is decided one layer down, by the
union, where both sides have resolved to a class of ours.

## Gate the regeneration, and `BOUND` is NOT the gate

A count is a sum: one row can leave `BOUND` while another arrives and the total holds
steady, so a steady total is no evidence that the surface held.

**The primary gate is per-row identity over the resolution table.** For every row of
`survey/identifier-resolution.tsv`, importing `namespace.identifier` must deliver exactly
the row's `(module, attribute)` object — `is`, not `==`, and never a count — and every
public binding a compatibility namespace carries must have a row. A row whose verdict
changes is a named transition, so a word that changes which class it means is a red test
naming the word. The measurements below ask the live surface the same questions directly,
from a fresh process.

**1. Ask the surface.** One measurement, in a FRESH process:

```bash
PYTHONPATH=.:src python -c "
import adcp, adcp.types
for m in (adcp, adcp.types):
    bad = [n for n in m.__all__ if not hasattr(m, n)]
    print(m.__name__, len(m.__all__), 'names,', len(bad), 'raise', bad[:8])"
```

The committed surface answers `adcp.__all__` 769 names / 0 raise and `adcp.types.__all__`
4,979 / 5 raise; the five are `trust/v1` words, a known subject.

**1b. AND ASK WHAT EACH WORD DENOTES, BECAUSE "IT RESOLVES" IS NOT "IT MEANS THE SAME
THING".** A word bound to the wrong class still resolves, so **both halves of gate 1 read
identically across a retarget** — the counts and the raise set do not move when a word
changes which class it delivers. `CLAUDE.md`: *"a public word that changes meaning
while staying importable is the worst available outcome"* — so the denotation is its own
gate:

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
mapping section says a respelling is nobody's problem, and a word that moves to another
node is the break.

The report counts the published words, the subset carrying a node, and the `subject_moved`,
`renamed_same_node`, gone, arrived and raise sets on each side. Every `subject_moved` row is
verifiable against its document's own branch order:

```
adcp.AgentDeployment     core/deployment.json#/oneOf/0 (DeploymentPlatform)
                      -> core/deployment.json#/oneOf/1 (DeploymentAgent)
adcp.SyncCreativesResponse3  core/task-submitted.json#        (TaskSubmitted)
                      -> creative/sync-creatives-response.json#/oneOf/2 (SyncCreativesResponseAsync)
```

`tests_emit/test_a_public_word_keeps_its_subject.py` holds this as clauses, including the
injectivity claim read straight off the committed tables — which needs no dump, no bundle and
no join, so it runs on a clean checkout.

**And the gate nearest to it does not cover this.**
`tests/test_two_words_two_subjects.py` grades "two words of one module resolve to ONE class
while a sibling is unreachable", and its own screen is *"a sibling is a PROPERTY, never a
union branch"* — the screen that keeps it quiet over ordinary unions. `DeploymentAgent`
beside `DeploymentPlatform` is exactly a `oneOf` sibling, so the screen that makes that
gate quiet is the screen that blinds it to a retargeted union branch. The subject gate is
the cover for that class of defect.

**2. Diff TRANSITIONS, not totals.**

```bash
PYTHONPATH=.:src python survey/adapter_surface.py \
    --transitions OLD.tsv survey/adapter-surface-9.6.1.tsv \
    --transitions-out test-results/second-key/transitions-961
```

The report names every row that newly binds, every row that stops binding, and **every row
that stays `BOUND` and moves target** — the one no verdict count can see.

**3. Re-measure from a FRESH process, and never grade a table a run just wrote.**
`BOUND-WITHOUT-A-KEY` asks the LIVE TREE, and after a write the live tree carries the run's
own output — so a join re-run over byte-identical dumps can convert refusals into bindings
whose only evidence is the layer being graded. Which is also why `BOUND-WITHOUT-A-KEY` is a
**non-result**: no key reaches the word, the layer binds it on its own artefact, and
`CLAUDE.md` records that as a deferred failure rather than a binding.

`tests_emit/test_both_upstreams_bind.py` holds these as clauses, including the ratchet over
the subject-conflict count.

## What `--write` owns, and what it does not

`--write src/adcp/types` renders the per-module alias files at upstream's module paths
from the resolution's rows. It chooses nothing: a target comes from a row, an identifier
with no row is refused, and a row whose target its module does not bind is refused with
the row named — a refusal is a verdict a reader can find, where a silently dropped line
is invisible. It rewrites every file it owns, including ones already red, so a path this
writer owns cannot drift, and it skips a module with no bound name and no file yet, so a
regeneration never mints a module that exports nothing.

**`src/adcp/types/__init__.py` is two things, and only one of them is hand-written.**
Its lookup shim — the module-level machinery that loads the rendered layers — is
authored, and lines you add to it survive a regeneration. Its four literals — `__all__`,
`_OWNED`, `_SPELLED`, `_NAMES_A_MODULE` — and the `if TYPE_CHECKING:` re-export block
belong to `codegen/facade.py`, rendered from the resolution's rows by
`scripts/regenerate_facade.py`; a hand edit to them does not survive the next run.

**And a word upstream publishes at a MIRRORED module has no home this writer can give it.**
`adcp.types.domains.<domain>.<document>` is bound in `sys.modules` as the same object as
`adcp.types._schemas.<domain>.<document>` — the mirror *is* the module, which is what makes
`isinstance` hold across both spellings with nothing copied. So a name upstream declares there
that our `_schemas` module does not declare cannot be re-exported at that path, and the writer
refuses with *"a loader already answers for …"*. The repair for such a spelling belongs to
the mirror in `src/adcp/types/domains/__init__.py`, not to the table.

## Staleness is refused, not discovered

A table describes the emission it ran against. Change the emission and a table's rows
name classes by spellings the tree may not bind, so staleness is gated twice rather than
noticed later:

* `survey/identifier-resolution.tsv` records the digest of the emitted tree its rows
  resolve against, and every renderer refuses a table whose digest is not the committed
  tree's. A change that moves an emitted name therefore cannot ship with stale
  decisions: the writers stop until the resolution runs again.
* The join tables record which upstream each is a collection against and the commit each
  join ran at, and `python -m survey resolution` without `--write` reports
  table-versus-surface drift into `test-results/resolution/`, so the re-measure is an
  artifact and not a guess.

So regenerate every collection in the same change that moves an emitted name, and treat a
drifted table as the defect rather than the rename.

## A name that reaches nothing has four answers, never five

`CLAUDE.md`'s section on mapping sets the rule: a name an upstream release publishes that
this tree does not bind is a mapping question. Every non-`BOUND` row owes one of these, and
"it does not map" is not among them:

| The old name's subject | The answer |
|---|---|
| This tree emits it under another name | Map it |
| This tree emits it split across several names | Map it one-to-many, saying which is which |
| This tree fails to emit it | A defect in the emitter — report it |
| No document states the subject any more | Closed, naming the document that dropped it |

`tests_emit/test_the_adapter_table_is_not_stale.ACCOUNTED` maps every verdict spelling onto
one of the four, so a new spelling cannot arrive unclassified. The committed primary table
leaves 1,459 rows non-`BOUND`: 690 `DOCUMENT-NO-WORD-NO-IDENTITY`, 432
`BOUND-WITHOUT-A-KEY`, 185 `DOCUMENT-NOT-IN-OUR-BUNDLE`, 107 `NO-DOCUMENT-NO-SUBJECT`, 29
`MODULE-HAS-NO-BUNDLE-SUBJECT`, 15 `NOT-A-TYPE` and 1 `UNRESOLVABLE-UPSTREAM`.

### A `BOUND` claim that reaches no path is a refusal with a name

A pair can bind in a join table and still serve no import, because binding a claim and
rendering a binding are different steps. Two refusals account for such rows, and each is
a row of the resolution table rather than a silently dropped line:

* **a mirrored `adcp.types.domains.*` path** — the mirror is the `_schemas` module
  object, so there is no file to re-export at (*"a loader already answers for …"*);
* **a module the adapter writer does not own**, such as `adcp.types.error_details` — the
  word's home is written by another producer, and this writer may not reach into it.

Because each refusal is a row with a verdict, the set is enumerable from the committed
artifact, and a refusal that flips to a binding — or the reverse — is a named
transition rather than a changed total.

## The second pipeline: the N:1 name table

`survey/name_table.py` derives `survey/name-table-9.6.1.json`, a claim source like the
join tables, from a BINDING dump per side — a different reading from
`structural_signature`'s, because the unit is every public module-scope name and not
every class. `survey/emit_legacy_names.py` then renders
`src/adcp/types/legacy_names.py` from the resolution's rows for its namespace (phase 6
above).

```bash
T=test-results/name-table
S=/srv/ws/.adcp-scratch/$(basename "$PWD")

# Their side: the WHOLE tree, because a word in upstream's hand-written layer -- aliases,
# _eager, guards, registry, base -- is still a word their code and their tests import.
PYTHONPATH="$S/up961/src" python survey/name_table.py --dump "$T/bind-up.json"

# Our side: _schemas AND NEVER THE FACADE.  `adcp.types` resolves a name THROUGH the
# layer this pipeline feeds, so reading the facade asks that layer what it currently says
# -- a circular reading, and a circular row is a binding that dies at the next
# regeneration.  The dump therefore walks the definition site.
PYTHONPATH=.:src python survey/name_table.py --dump "$T/bind-ours.json" \
    --root adcp.types._schemas

PYTHONPATH=.:src python survey/name_table.py          # derive the table from the two dumps
```

Both dumps are artifacts under `test-results/`, so a reader can see which revision a run
read and can diff two runs.

## Related instruments

- `survey/structural_signature.py` compares the two sides by a class's own resolved JSON
  schema, which is why a rename on either side does not break the join.
- `survey/mechanical_aliases.py --report` prints the 1:1 structural aliases.
- `survey/node_keyed_aliases.py --report` prints the node-keyed aliases.
- `survey/name_table.py` and `survey/emit_legacy_names.py` are a SECOND pipeline over a second
  table (`survey/name-table-9.6.1.json`), keyed on 9.6.1 alone. It has its own
  two dumps — see the section above.
- `verdicts/name-mapping.md` answers a narrower question: which of upstream's names block
  upstream's own test files, 113 of 1,105. It is not these tables and is not a substitute
  for them.
