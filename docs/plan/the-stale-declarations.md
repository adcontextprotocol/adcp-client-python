# The 4 + 11 surface failures: two vanished subjects, and a re-join still in flight

**DIAGNOSIS ONLY. NOTHING IS REPAIRED IN THIS PASS**, and the figure the thread wanted —
whether `BOUND` 8,205 survives an honest three-phase re-join — **is not yet measured**. Phases
1 and 2 ran; phase 3 had not written the table when this was committed. `BOUND` is still
8,205 only because the table has not been re-derived, which is not the same statement.

## THE 11 ARE ONE CAUSE, AND THE SUBJECT IS GONE TWICE OVER

`tests_emit/test_the_restored_flat_surface.py` fails every clause with
`ModuleNotFoundError: No module named 'adcp.types._restored'`.

| the gate rests on | state |
|---|---|
| `src/adcp/types/_restored.py` | **deleted** at `ea2a58cf1`, *"remove(types): compat.py and _restored.py, the last two un-deleted producers"* |
| `survey/upstream-machinery-9.6.1.tsv`'s `here_now` column — the gate's own stated authority | **no longer a column of that table** (its columns are `module`, `upstream_path`, `lines`, `adcp_types_imports`, `src`, `src_all`, `tests`, `generated_header`) |
| the word the gate exists to protect, `adcp.types.MEDIA_BUY_LEGACY_STATUS_VALUES` | **still resolves flat** |

So the four-way answer is **CLOSED, with the documents named**: the producer was removed by
decision, the column the gate cites is gone, and the flat spelling it protected is served by
another layer. The 11 are a gate outliving its subject, not a regression in the surface.

**AND THE FACADE STILL DECLARES THE DELETED LAYER.** `codegen/facade.py:247` lists
`adcp.types._restored` in `LAYERS` and the template imports it at line 1982. It degrades
quietly — `ImportError` is caught, and `adcp.types.__all__` has 0 raising words — so the
only symptom is a chain that consults a module which cannot exist. Removing the layer and
retiring the gate is one change; it is **not made here** because it must be measured against
`__all__`'s raise count before and after, and that measurement belongs with the re-join.

## THE 4 NAME THEIR OWN CAUSE, AND ONE OF THEM IS NOT STALENESS

| clause | what it says |
|---|---|
| `test_the_declarations_are_not_older_than_the_table_they_derive_from` | declarations written at `0fb4696ab`, **6 commits** have re-joined the table since |
| `test_no_derived_artefact_is_older_than_what_it_derives_from` | `tests/fixtures/public_api_declarations.json`: 6 behind, newest `4585d79b6` |
| `test_every_non_bound_verdict_is_accounted` | **241 non-bound rows are emitter defects, against 1 after the re-join** |
| `test_no_new_numbered_group_doubles_a_target` | a numbered group doubles a target |

**The 241 is the one that is not staleness.** The clause's own words are *"a rise means the
emission dropped a subject a document states, which is reported and never absorbed into the
table"* — it was 2, both `BrandIdentity` against `brand_discovery`. 241 says the table records
241 subjects the emission no longer produces, and that figure cannot be read off a six-commit-
old table either; it needs the re-join to be believed in **either** direction.

**The stale declarations are identifiable and are NOT a blanket refresh.** The accountability
gate names them: the `relocated-to-document-path` cluster (kind `SAME-WORD-NEW-PATH`, 116
names) declares words whose old spelling was `adcp.types._generated.<Name>` — and
`adcp.types._generated` was removed by `639134c75`, which the declarations file records in its
own `the_tree_the_snapshot_recorded` field. A declaration whose OLD path no longer exists has
nothing left to account for; the answer per name is **CLOSED with the commit named**, and the
removal must be per name with that evidence, never a regeneration — the gate's own sentence:
*"never refresh a snapshot to match the tree, which destroys the only thing that can detect a
vanished name."*

## WHAT THE NEXT PASS NEEDS, IN ORDER

1. **Finish the re-join** (phases 1 and 2 are done; `up.sig.json` is 57 MB at
   `test-results/stale-declarations/rejoin/`). Then report `BOUND` and the verdict
   TRANSITIONS, and re-read the 241 against a current table.
2. **Then** retire the stale declarations name by name, because the re-join can make a
   declared name resolve again and a declaration deleted before the re-join is a decision
   taken on stale evidence.
3. **Then** the 11: drop the `_restored` layer from `codegen/facade.py`, regenerate the
   facade, retire the gate — gated on `adcp.__all__` and `adcp.types.__all__` raising zero
   before and after, which is the check CLAUDE.md records a re-emission shipping without.

## MEASURED THIS PASS

`adcp.__all__` 745 names / **0 raise** · `adcp.types.__all__` 4,589 names / **0 raise** ·
`./check` `emitted 1059 / refused 0; accounted 1059`, 822 facts in 242 documents ·
`tests/test_the_renamed_counterparts_resolve.py` 29 passed ·
`tests/test_public_words_resolve.py` 5 passed · the 4 + 11 red before and after, unchanged,
because nothing was repaired. `test-results/stale-declarations/before.txt` is the run.
