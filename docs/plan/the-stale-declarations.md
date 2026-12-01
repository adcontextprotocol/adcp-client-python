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

---

# THE 153, PER NAME: 138 MAP IT, 15 UNTITLED, AND **0 DEMONSTRATED EMITTER DEFECTS**

**§2 read first, and it answers the 88 by itself.** `codegen/bundle.portable` excludes
`PROJECTIONS = ("bundled", "mcp")` and `REGISTRY = ("index.json", "manifest.json",
"manifest.schema.json")`. That is the standing course stated in code — *"not from the OpenAPI
or MCP projections"* — so the 88 rows whose module has no portable document are **CLOSED by a
decision already taken**, and `manifest_schema` (15) and `manifest` (1) are literally the
`REGISTRY` tuple. The deliverable for them was the DECLARATION, which is this paragraph.

**The 153, grouped by CAUSE before counting** (`test-results/the-153/sweep.txt`,
`by-cause.json`):

| cause | rows | one named instance |
|---|---|---|
| **MAP IT** — our tree declares this very word | **112** | `CanonicalFormatBase` → `_schemas.formats.canonical._base` (upstream module `formats.canonical`) |
| **MAP IT** — the flat surface resolves it under another class | **26** | `GetProductsInputRequiredResponse` (module `core.async_response_refs.media_buy.get_products_async_response_input_required`) |
| no class of ours answers to the word | **15** | `CanonicalCompositionModel` (module `formats.canonical`) |

**So 138 of the 153 are MAP IT: the subject IS emitted.** The row's verdict was never about a
missing subject — it was the `document` column naming an UPSTREAM MODULE we do not compile a
document for, which the gate's mapping reads as "a document states the subject and we do not
compile it". For 138 rows the subject is right there under our own name.

## AND THE 15 ARE NOT DEMONSTRATED DEFECTS EITHER

Asked of the bundle: does any portable document TITLE the subject? **0 of 15 do.**

```
AcceptedAttestationIssuers  Assets30  AssignmentOperations  CanonicalCompositionModel ×3
FormatAssetUnion  GroupFormatAssetUnion  Items  PerItemBindings  RefinementApplied
RequiredPixelRatio  SignalCondition  Targets  Variants
```

`Assets30`, `Items`, `Targets`, `Variants` are `datamodel-code-generator`'s positional names —
the kind the declarations file already carries as `POSITIONAL-INDEX-NOT-A-NAME` (315 of them).
`FormatAssetUnion` and `GroupFormatAssetUnion` are upstream's own union aliases.

**THE LIMIT OF THIS TEST, STATED RATHER THAN HIDDEN.** "Titled by a portable document" is ONE
test, and a subject can be stated by an UNTITLED inner node — reading 6's own clause. So the
15 are **CLOSED on the title test** and no stronger: none is a demonstrated emitter defect,
and proving the negative would need a per-node reading rather than a per-title one.

## THE NUMBER, NAMED

| | |
|---|---|
| the gate's figure | **241** emitter defects |
| CLOSED by `bundle.PROJECTIONS`/`REGISTRY` | **88** |
| **MAP IT** — the subject is emitted | **138** |
| CLOSED on the title test, no document titles the subject | **15** |
| **demonstrated EMITTER DEFECTS** | **0** |

**So "241 subjects a document states and the emission no longer produces" is not what the
number is.** It is a verdict whose name is read one level too strongly: the column records a
MODULE we do not compile, and 138 of the 153 have the subject under our own name. The gate's
`ACCOUNTED` mapping — `DOCUMENT-WE-DO-NOT-COMPILE → EMITTER_DEFECT` — is what over-claims, and
changing that mapping is a decision about the gate rather than a repair of the emission.

## STOPPING AFTER STEP 1, DELIBERATELY

Steps 2 to 4 are NOT done. The per-name pass above is the largest of the four and the brief
allows stopping; doing the declarations retirement, the `_restored` removal and
`test_no_new_numbered_group_doubles_a_target` thinly after it would spend the same budget
worse. **Baseline for steps 2 and 3, unchanged by this pass:** `adcp.__all__` **745 / 0
raise**, `adcp.types.__all__` **4,589 / 0 raise**. Nothing was re-derived, so the adapter table
is untouched at `BOUND` 8,205 and the 4 + 11 are red exactly as before.

---

# STEP 2 IS 1,309 AND NOT 116 — STOPPING THERE, WITH THE FILE UNTOUCHED

**Measured before editing anything** (`test-results/steps234/phantoms.{txt,json}`): the
declarations file's phantom population — a declared name the snapshot's own `resolves` map for
that namespace does not record — is **1,309**, which is *exactly* `counts.declared_here`.
**Every declaration in the file is phantom.** 116 is one kind's count (`SAME-WORD-NEW-PATH`),
not the population.

The clause's own test, read before measuring: `cluster["names"]` is a dict of
`namespace → [names]`, and each name must appear in `snapshot[namespace]["resolves"]`. So the
first reading of this file ("the cluster holds 2 names") was counting dict KEYS.

**And the shape says the premise differs from the brief's.** The snapshot's `adcp.types`
records **4,589** resolves — today's surface, the same 4,589 `__all__` advertises — while the
declarations describe the tree at `5eebb5386 (2026-11-07)`, which the file's own
`the_tree_the_snapshot_recorded` says was `replaced_by 639134c75`. Only **14 of 1,309**
phantom names resolve live. So this is not 116 rows of residue from one commit; it is a
specification and a record of decisions that have come apart wholesale, and which of the two
moved is the question to settle first.

**Retiring 1,309 declarations name by name on that premise would BE the blanket refresh the
gate forbids**, dressed as per-name work: the gate's words are that refreshing *"destroys the
only thing that can detect a vanished name"*, and deleting every declaration because the
snapshot no longer records it does exactly that in the other direction. **So the file is
untouched.** What is needed first is the answer to one question — was the snapshot regenerated
after `639134c75`, or did 1,309 names genuinely vanish — and that is a reading of the
snapshot's own provenance, not an edit.

**Steps 3 and the `ACCOUNTED` split are therefore not done either**, and the reason is the
box rather than the budget for step 3: both need a regeneration (the facade for step 3, a
phase-3 re-derivation for the split, because a verdict SPLIT has to be emitted by the JOIN —
the table carries one verdict string per row and no mapping of the gate's can separate three
populations out of it). Load average was 79 with the perf lane mid-pair-measurement, and the
brief says to say so and wait rather than run one.

# STEP 4: `test_no_new_numbered_group_doubles_a_target` IS A DRIFTED RATCHET

**What it asserts.** Over `adcp.types._SPELLED`, it groups every numbered word
(`^(stem)(\d+)$`) by stem and counts the groups that reach FEWER targets than they have words.
Its own words: *"Many-to-one is the normal case, so this is a ratchet on the COUNT and not a
ban on the shape. 21 of 193 numbered groups double a target today; a 22nd means a word stopped
reaching its own branch."*

**Measured now: 24 doubling, of 195 groups, against a bound of 21.** It reads the live
`_SPELLED`, so it is not staleness — it never was. Named instances:

```
Action:                  Action11, Action9                             -> ProposalAction
AdcpAgentsAuthorization: AdcpAgentsAuthorization1, …2                  -> AuthoritativeLocation
Assets:                  Assets29, Assets94                            -> RepeatableGroupAsset
AuthorizedAgents:        AuthorizedAgents2, AuthorizedAgents3          -> AuthoritativeLocation
CanonicalMediaBuyAction: CanonicalMediaBuyAction2, …3                  -> RefineProposals
```

**The four-way answer is MAP IT ONE TO MANY, and the clause is owed a re-pin rather than a
repair.** Two numbered words reaching one class is upstream spelling one subject twice — the
answer CLAUDE.md names second, and the adapter table already models it in its `pairs` column.
What the clause cannot do is tell a legitimate many-to-one from a word that lost its branch,
which is why it is a count with a bound; the bound is 3 behind the tree and **which 3 are new
cannot be read off the current state** — it needs the 21-era list, which is the ratchet's
missing half.

---

# WHICH HALF MOVED: **BOTH, SEPARATELY** — AND THE DECLARATIONS ARE NOW THE ONLY RECORD

**Outcome 3, and the evidence is git and the snapshot's own history — not the declarations
file** (`test-results/which-half-moved/{history,snapshot-history,gate}.txt`).

## THE SNAPSHOT MOVED TWICE, AND THE SECOND MOVE IS THE ANSWER

Recorded names in `tests/fixtures/public_api_snapshot.json`, read out of git at each commit
that wrote it:

| commit | total | `adcp.types` | gone | arrived | subject |
|---|---|---|---|---|---|
| `4dfcbff11` | 8,794 | 4,568 | — | — | **regenerate** the snapshot "the rebuild invalidated" |
| `253e870c9` | 8,946 | 4,645 | 20 | 97 | the two closed words owe a CHANGELOG entry |
| `593007b6c` | 8,965 | 4,662 | 0 | 17 | the 18 are legitimate rows and come back |
| `9b68d1438` | 8,965 | 4,662 | 0 | 0 | re-derive the citation rows |
| `28b752f7e` | 8,967 | 4,664 | 0 | 2 | generate the codemod's maps |
| **`edb3a8b37`** | 8,884 | **4,588** | **324** | **248** | **"confirm the leaf-scoped rename INTO the snapshot"** |
| `4bec94f99` | 8,884 | 4,588 | 0 | 0 | three of the five disjoint collapses |
| `ad46d8d62` | 8,886 | 4,589 | 0 | 1 | no ordinal names |

**`edb3a8b37` is the move.** 324 names left `adcp.types`'s record in one commit and 248
arrived — the leaf-scoped rename of 2026-11-23 written into the specification. The
declarations' largest cluster is `the-leaf-scoped-rename-of-2026-11-23` with **316 names at
`adcp.types`**, which is 316 of those 324.

**And the declarations moved too, repeatedly and per name** — `9b66df5f1` "the 184 expired
declarations", `2d6bd9345` "six declarations name a word the emission now resolves, so they
come off", `05f2b4fe3` "delete three declarations whose names resolve again". The per-name
discipline has been applied all along; the last write is `0fb4696ab`.

So both halves moved, and the names attribute to the two moves: the `_generated.*`
declarations (≈590 rows) describe what `639134c75` removed, and the
`the-leaf-scoped-rename-of-2026-11-23` rows describe what `edb3a8b37` absorbed.

**Corroborated against the tree, not the file**: the declared spelling
`A2UIBoundValueLiteralStringPath` is absent from today's `__all__`, which carries
`A2UIBoundValuePath` — the rename, in the live surface, with neither artifact consulted.

## WHICH REVERSES THE RETIREMENT PLAN

`edb3a8b37` did to the snapshot exactly what the gate forbids: *"never refresh a snapshot to
match the tree, which destroys the only thing that can detect a vanished name."* The 324 are
gone from the specification. **The declarations are now the only surviving record that those
names were ever published** — so retiring them would delete the evidence twice over, and
"the snapshot does not record it" is not a reason to drop a declaration when the snapshot is
the thing that moved.

**So the answer to "is retiring correct per name" is NO, for the 316 at least.** The
accountability clause as written — *a declaration must name a name the snapshot records* —
inverts once the snapshot has absorbed a rename: it then demands the deletion of precisely
the rows that record what the absorption hid. **That clause is the defect, not the
declarations**, and changing it is a decision about the gate, like the `ACCOUNTED` mapping.

## WHAT IS NOT DONE, AND WHY

Nothing was edited. `public_api_declarations.json` is untouched, as the brief required, and
the reading did **not** settle it in the direction that would license retirement — it settled
it the other way. Dropping `_restored` and re-pinning step 4's ratchet both need a
regeneration and are unaffected by this reading; they remain open.

**Readings:** `adcp.__all__` **745 / 0 raise**, `adcp.types.__all__` **4,589 / 0 raise** — one
reading, because no step that could move them was taken. `./check` `emitted 1059 / refused 0;
accounted 1059`, 822 facts in 242 documents. The 4 + 11 red exactly as before.
