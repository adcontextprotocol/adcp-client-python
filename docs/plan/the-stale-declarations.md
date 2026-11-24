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

---

# PHASE 3 FINISHED: 8,205 SURVIVES, AND THE 241 IS TWO POPULATIONS

Phase 3 run alone, **reusing phases 1 and 2's dumps** rather than re-running them
(`up.sig.json` 57 MB, `our.json` 18.8 MB, both under
`test-results/stale-declarations/rejoin/`).

## BOUND SURVIVES AN HONEST RE-JOIN, AND THE TRANSITIONS SAY MORE THAN THE TOTAL

| table | rows | BOUND |
|---|---|---|
| committed | 10,752 | 8,205 |
| the partial phase 3 set aside | 10,748 | 8,205 |
| **honestly re-joined** | **10,748** | **8,205** |

**committed → rejoined: 4 rows GONE, 0 arrived, 0 verdict transitions.** All four are
`UNRESOLVABLE-UPSTREAM` (5 → 1):
`adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItemPropertyIds`,
`domains.account.sync_accounts_response.AccountsItem`,
`domains.core.pricing_option.PricingOptionFlatRate`,
`domains.core.registry_event.RegistryEventAgentVerificationEarnedAgentPayload`.

**One row changed a non-verdict column**: `adcp.types.Format`'s `pairs` 16 → 15 — the
`BOUND-WITHOUT-A-KEY` row set aside from the partial run, moving exactly as predicted.

**partial → rejoined: 0 gone, 0 arrived, 0 transitions, 0 columns changed.** The partial
table WAS the finished phase-3 output; nothing was lost by restoring the committed one.

**So 8,205 holds, and it now means what it says.** The total was never the risk — the risk
was a row leaving while another arrived, and there are **no verdict transitions at all**.

## THE 241 IS REAL, DID NOT COLLAPSE, AND IS NOT ONE NUMBER

`DOCUMENT-WE-DO-NOT-COMPILE` = **241 before and 241 after** the honest re-join. **It was not
the stale table talking.** The gate maps that verdict to
`EMITTER_DEFECT` — *"a document states the subject and we do not compile it"* — and that
mapping is right for part of the population and wrong for the rest. Split by whether the
row's module maps to any of the 1,059 portable documents:

| | rows | the answer |
|---|---|---|
| the module **maps** to a portable document | **153** | candidate **EMITTER DEFECT** — a document is there and the subject is not emitted; owed a per-name reading |
| the module has **no** portable document | **88** | **CLOSED** — nothing states the subject, so nothing is failed to be compiled |

The 88 are `brand_discovery` **69**, `manifest_schema` **15**, `error_details` 2, `manifest` 1,
`trusted_match` 1 — and **0 of 1,059 portable documents match `brand-discovery` or
`manifest-schema`**. Reading those as an emission failure is the verdict name taken literally:
the column records a MODULE we do not compile, and the gate reads it as a SUBJECT we failed to
emit. For 88 rows there is no subject.

**So the named verdict is: 153 candidate EMITTER DEFECT, 88 CLOSED.** Not 241, and not single
digits. The 153 is the largest thing outstanding on the standing course and is owed a per-name
reading — which is the next pass, not this one, because a count of candidates is not a count of
defects and this thread has already paid for that twice.

## WHAT IS STILL RED, AND WHY I STOPPED HERE

The 4 clauses are still red after the re-join, and three of them legitimately so: the
declarations are still six commits behind because **step 2 has not been done**, and
`test_every_non_bound_verdict_is_accounted` still reads 241 against a bound of 1 because the
241 is real. `test_no_new_numbered_group_doubles_a_target` is unexamined.

**Steps 2 and 3 are NOT done.** Retiring the 116 declarations and dropping `_restored` from
`LAYERS` each need the `__all__` raise count measured before and after, separately, and I ran
out of room to do either honestly. After the re-join: `adcp.__all__` **745 / 0 raise**,
`adcp.types.__all__` **4,589 / 0 raise** — unchanged, which is the baseline both steps must be
measured against.
