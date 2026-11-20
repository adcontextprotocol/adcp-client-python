# Regenerate the compatibility surface

The compatibility layer is generated, not hand-maintained. A table maps every public name
upstream `adcp` 9.6.1 declares to the class this tree emits for the same subject, and a
writer turns that table into the modules a consumer imports. This page is the runbook for
maintainers. For the name-by-name catalogue a consumer reads, see
[Porting an application off upstream `adcp`](migration-from-upstream.md).

## The pipeline in one sentence

List upstream's classes, list ours, join the two into a table, and write the modules from
the table — so the public surface is a function of the emission plus one join, and nothing
about it is a judgement call at the moment a name moves.

## The table is the artifact

`survey/adapter-surface-9.6.1.tsv` holds one row per public name upstream declares. As of
the 2026-11-14 join it carries 829 rows, 684 of them `BOUND`.

The columns that carry the mapping:

| Column | What it holds |
|---|---|
| `name` | Upstream's public name |
| `target` | The class this tree emits for the same subject |
| `verdict` | `BOUND`, or why the name reaches nothing |
| `pairs` | The other upstream names that reach the same target |
| `how` | What the join matched on, such as `document+word` |
| `document` | The schema document the subject comes from |
| `note` | The resolution trail, including every rename hop |

**The mapping is many-to-one and the table says so.** Two rows reaching one class:

```
GetCreativeFeaturesResponse1        ->  ...get_creative_features_response.GetCreativeFeaturesResponseSuccess   BOUND
GetCreativeFeaturesSuccessResponse  ->  ...get_creative_features_response.GetCreativeFeaturesResponseSuccess   BOUND
```

Upstream spells one subject twice; this tree emits it once; both spellings bind. That is
the normal case, not an exception to explain.

## Run the three phases

The two trees cannot be imported into one interpreter, so the join needs a dump from each
side before it runs. Upstream 9.6.1 lives in this repository's own history at
`4ed0bce87`, so phase 1 needs no wheel and no network.

```bash
SCRATCH=$(mktemp -d)
T=$(mktemp -d)
git archive 4ed0bce87 src/adcp | tar -x -C "$SCRATCH"

# Phase 1: dump upstream's classes, on an interpreter carrying upstream.
PYTHONPATH="$SCRATCH/src" ./.venv/bin/python survey/structural_signature.py \
    --dump "$T/up.sig.json" --side upstream \
    --relax null-arm,const-default,inline-refs

# Phase 2: dump ours. The whole DECLARED tree, not only the public surface —
# an inner shape nothing exports is still a declaration an adapter may name.
PYTHONPATH=.:src ./.venv/bin/python survey/adapter_surface.py \
    --dump-ours "$T/our.json"

# Phase 3: join, report, and write the modules.
PYTHONPATH=.:src ./.venv/bin/python survey/adapter_surface.py \
    --ours "$T/our.json" --upstream "$T/up.sig.json" \
    --table survey/adapter-surface-9.6.1.tsv --write src/adcp/types
```

Phase 1 takes about 2.5 minutes. `--relax null-arm,const-default,inline-refs` tells the
signature reader which differences between the two sides are decided rather than defects;
drop it and the join reports settled decisions as mismatches.

**Run all three.** Phase 3 alone joins against whatever dump is lying around, binds fewer
names, and writes a smaller surface. That failure is quiet: the writer succeeds and the
layer shrinks.

## Gate the regeneration on the `BOUND` count

Compare the count before and after:

```bash
grep -c $'\tBOUND\t' survey/adapter-surface-9.6.1.tsv
```

A count below the previous one means the join bound fewer names than it used to, which is
a surface regression however clean the diff looks. Revert and find out why before you
commit.

## What `--write` owns, and what it does not

`--write src/adcp/types` rewrites the per-module alias files, including ones already red,
because a path this writer owns going stale has cost the project before. It skips a module
with no bound name and no file yet, so a regeneration never mints a module that exports
nothing.

**`src/adcp/types/__init__.py` is hand-written on purpose.** A package's own `__init__` is
the package, so the flat `adcp.types` names go to `_adapter.py` and `__init__` imports
them. Lines you add to `__init__` by hand survive a regeneration, and lines a regeneration
needs there do not appear by themselves. That asymmetry is the one place this pipeline
expects a person.

## Staleness is the failure mode

The table describes the emission at the commit where the join ran. Change the emission and
the table goes stale, silently: the rows still name classes by their old spelling, those
classes no longer exist, and the names stop binding.

**Measured on 2026-11-20.** The `ejmg` patch pinned `status` on a response branch, which
moved `GetCreativeFeaturesResponseSuccess` to `GetCreativeFeaturesResponseCompleted`. The
table still named the old class from its 2026-11-14 join, so **21 compatibility names
stopped binding and six test modules stopped collecting**. Nothing failed that pointed at
the table. It reached the owner as a question about whether to keep a public spelling,
which it never was — re-running the join answers it.

So regenerate in the same change that moves an emitted name, and treat a drifted table as
the defect rather than the rename.

## A name that reaches nothing has four answers, never five

`CLAUDE.md`'s section on mapping sets the rule: a name that existed before and does not now
is a mapping question. Every non-`BOUND` row owes one of these, and "it does not map" is
not among them:

| The old name's subject | The answer |
|---|---|
| This tree emits it under another name | Map it |
| This tree emits it split across several names | Map it one-to-many, saying which is which |
| This tree fails to emit it | A defect in the emitter — report it |
| No document states the subject any more | Closed, naming the document that dropped it |

The 2026-11-14 join leaves 145 rows non-`BOUND`: 59 `DOCUMENT-NO-WORD-NO-IDENTITY`, 56
`NO-DOCUMENT-NO-SUBJECT`, 10 `UPSTREAM-PRIVATE-MODULE-NOT-A-TYPE`, 6
`MODULE-HAS-NO-BUNDLE-SUBJECT`, and 5 `UPSTREAM-AMBIGUOUS`. Each verdict maps onto one row
of that table, and the ones meaning "this tree fails to emit the subject" are emitter
defects rather than rows to accept.

## Related instruments

- `survey/structural_signature.py` compares the two sides by a class's own resolved JSON
  schema, which is why a rename on either side does not break the join.
- `survey/mechanical_aliases.py --report` prints the 1:1 structural aliases.
- `survey/node_keyed_aliases.py --report` prints the node-keyed aliases.
- `verdicts/name-mapping.md` answers a narrower question: which of upstream's names block
  upstream's own test files, 113 of 1,105. It is not this table and does not replace it.
