# The emission suite's 240 red nodes, triaged

Measured on `claude/t3-emitsuite` at `7aaeb36a2` ("emit from the bundle AdCP 3.3.0 actually
ships"), 2026-12-09. **This is a diagnosis and a disposition list. Nothing was fixed,
including the tests.**

## 0. The frame, and why every red owes two verdicts

The owner, 2026-12-09:

> *"tests that are not generic enough should be just retired. Test is testing behavior, not
> a specific bundle. The test is for the emission logic. So they should either stay with the
> known bundle OR rewritten to be generic, or be retired if that's impractical."*

So a red node is graded twice here: once on the CODE and once on the TEST. The five
verdicts, as the brief states them:

| kind | the verdict |
|---|---|
| **1** | the test is bundle-pinned and should be **RETIRED** -- it asserts a count or a population that is a property of one bundle and no behaviour of the emitter |
| **2** | the test is bundle-pinned and should be **REWRITTEN GENERIC** -- it grades real behaviour but expresses it as a fixed number |
| **3** | the test legitimately needs a **KNOWN bundle**, and must take it from `tests_emit/fresh.py`'s one declaration and say which ROLE it wants |
| **4** | the test is right and the **CODE is wrong** -- the valuable kind |
| **5** | **never green** -- red before any of this |

## 1. The run this triages

    cd /srv/ws/adcp-t3-emitsuite
    eval "$(scripts/worktree_env.sh --export)"
    make emit-suite EMIT_JOBS=6

Harness report, `test-results/triage/emit-suite-run.log` (exit 2,
`test-results/triage/emit-suite-run.exit`):

    emission suite over 117 of 117 subjects: 13528 collected, 2918 deselected, 2 error,
    238 failed, 10075 passed, 291 skipped, 10610 total, 4 xfailed
    slowest subjects: tests_emit/test_emit.py 1904s,
      test_the_grade_is_green.py::test_this_pair_has_no_undeclared_approximation@1/2 766s, @2/2 755s
    240 failing nodes over 65 files

**240 of 240 reproduced, and the per-file distribution reproduced exactly** (40 / 14 / 11 /
11 / 9 / 9 / 9 / 7 / 7 ...). 51 of 117 subjects green.

Artifacts, all under this worktree:

| artifact | what it holds |
|---|---|
| `test-results/emit/suite/_red.txt` | the 240 node ids, written by the harness itself |
| `test-results/emit/suite/<subject>.{status,json,xml,log}` | one set per subject |
| `test-results/triage/red-digest.tsv` | 240 rows: node id, outcome, phase, crash line, crash message |
| `test-results/triage/red-by-file.txt` | the same grouped by file, with each message |
| `test-results/triage/dispositions.tsv` | **the per-node verdict**: file, test, kind, action |
| `test-results/triage/classify.py` | the script that writes `dispositions.tsv` from the digest, so the tally is mechanical |
| `test-results/triage/repoint/` | the repoint measurement of section 4 (logs, status, diff) |
| `test-results/emit-suite-causes/` | `python -m survey emit_suite_causes` over the same reports |

The **2 errors** are both setup-phase, both
`test_the_resolving_spellings.py` (`test_the_written_table_is_what_a_fresh_derivation_produces`,
`test_the_xor_is_the_payload_and_not_the_caller`), both
`ModuleNotFoundError: No module named 'adcp.types.trust'`. They are counted in the 240.

### Both instruments were verified against the raw artifacts, and both needed it

`python -m survey emit_suite_causes` runs and partitions 157 of the 240 over 31 named
causes. **Its labels are useful and its PROSE is from an earlier run**, exactly as the brief
warned:

* it says *"`schemas/cache/3.3` does not exist, so every node set the second-bundle clauses
  range over is EMPTY"* -- false at `7aaeb36a2`: `schemas/cache/3.3` is the PINNED bundle.
* it says the `core/creative-representation.json#/allOf/0/oneOf/0` pointer is absent "in
  bundle **3.2**". Verified over both: `allOf[0]` is `{"$ref": ...}` with no `oneOf`, in
  **3.2 and 3.3 alike**, so the cause is right and the bundle it names is not.

`emit_suite_delta` was not run: this harness writes one JSON report per subject and leaves
no single pytest log with `FAILED` lines, which is the input that module parses.

## 2. The disposition table

65 files, 240 nodes. Per-node rows are in `test-results/triage/dispositions.tsv`; the
`action` column below is one representative action per kind for that file.

| subject | red nodes | which of the five | the action |
|---|---|---|---|
| `test_emit.py` | 40 | **9** kind 2 / **30** kind 4 / **1** kind 5 | rewrite 9 pinned censuses and source-text pins; 30 real defects; 1 cannot pass |
| `test_prose_resolves.py` | 14 | **14** kind 4 | repair the prose: 13 moved paths/roles, 1 placeholder (`adcp.types.domains.trust.<schema>`) |
| `test_emit_product.py` | 11 | **7** kind 2 / **4** kind 4 | 7 pin generated source text, a pydantic error code or a document list; 4 real |
| `test_witness_construction.py` | 11 | **11** kind 4 | the pattern solver cannot consume a lookahead the bundle states |
| `test_a_branch_the_document_empties.py` | 9 | **9** kind 2 | range over `_emptied()`, not over `SITES` |
| `test_import_rule.py` | 9 | **9** kind 4 | codegen's own layering and purity rules are violated |
| `test_the_wheel_is_the_artifact.py` | 9 | **9** kind 4 | one cause: the installed wheel's probe exits 1 on `Account` |
| `test_the_grade_is_green.py` | 7 | **7** kind 4 | 3 `no_witness`, 4 missing `WIDENED`/`NARROWED` declarations |
| `test_the_kept_machinery_imports.py` | 7 | **7** kind 4 | machinery imports `Account`/`Component`/`Rejection`/`Setup` |
| `test_the_domain_surface.py` | 5 | **5** kind 4 | `trust` aggregator absent (4); the `.pyi` stub lags the tree (1) |
| `test_the_resolving_spellings.py` | 5 | **5** kind 4 | `trust` aggregator absent (3); 2 upstream words unmapped |
| `test_type_checker.py` | 5 | **1** kind 2 / **4** kind 4 | the per-file type-ignore census is pinned as an equality; 3 x `Account`; mypy has no stub for `adcp.types.domains.core.collection` |
| `test_union_disjointness.py` | 5 | **3** kind 2 / **2** kind 4 | 2 derived populations emptied, 1 pinned site census; 2 real |
| `test_a_partially_pinned_union_pins_every_branch.py` | 4 | **4** kind 4 | the manifest and the pin disagree at `media-buy/sync-catalogs-response.json#/oneOf/1` (measured bundle-independent, section 4) |
| `test_a_restated_document_is_one_subject.py` | 4 | **2** kind 2 / **2** kind 4 | 12/43 against a pinned 14/36 and 37/0/2 against 29/1/2; 2 real |
| `test_enum.py` | 4 | **1** kind 2 / **3** kind 4 | pinned document list; a `$ref` to a root enum binds a copy; `core/format` imports `Format` and declares none |
| `test_one_node_is_one_declaration.py` | 4 | **4** kind 4 | two classes at one schema node (measured bundle-independent, section 4) |
| `test_the_public_domain_path.py` | 4 | **4** kind 4 | `src/adcp/types/trust.py` was never generated |
| `test_the_second_bundle.py` | 4 | **4** kind 3 | its whole subject is `fresh.SECOND`; its inventory was measured on 3.3 and `SECOND` is now 3.2 |
| `test_union_dispatch.py` | 4 | **4** kind 4 | `ControlSubmitted.status` is not a `Literal`, so dispatch raises |
| `test_approximation.py` | 3 | **1** kind 2 / **2** kind 4 | pins the wording of a refusal message; the format-shape table lacks `uuid`/`email`; a mapping value has no instance location |
| `test_catalogue.py` | 3 | **1** kind 2 / **2** kind 4 | a pinned allowed-symbol census (`EmailAddress` is new); a declared name claims another document's subject; one structure, two definitions |
| `test_readme_executes.py` | 3 | **3** kind 4 | the README is the artefact and does not run |
| `test_ref_branch_union.py` | 3 | **2** kind 2 / **1** kind 4 | 1 source-text pin, 1 pinned document list; two nodes derive one class name |
| `test_required_with_no_declaration.py` | 3 | **2** kind 2 / **1** kind 4 | the spy derivation returns empty and a pinned SITE now declares its name; the refusal names `properties` where `required` is owed |
| `test_the_adapter_table_is_not_stale.py` | 3 | **3** kind 4 | regenerate the join in the change that moved a name |
| `test_the_alias_layer_is_names.py` | 3 | **3** kind 4 | the alias layer reaches names the surface does not export |
| `test_the_surface_exports_something.py` | 3 | **3** kind 4 | 2 x `Account`; `adcp.types.__all__` promises 5 names it cannot deliver |
| `test_the_surface_provenance.py` | 3 | **3** kind 4 | the `trust` aggregator is absent |
| `test_upstream_states_the_binding.py` | 3 | **3** kind 4 | name-mapping rows that bind nothing, or bind one word to two subjects |
| `test_a_record_states_one_id.py` | 2 | **1** kind 1 / **1** kind 3 | retire: no committed bundle states `properties.$id`; and one wants the bundle that STATES `$id` -- measured green on `fresh.PUBLISHED` |
| `test_conj_rule_beside_a_type.py` | 2 | **2** kind 4 | the three `not`-shapes do not partition their population |
| `test_every_check_names_its_set.py` | 2 | **2** kind 4 | correctly red; the repair is the kind-1 and kind-2 work in this table |
| `test_nested_union_sibling.py` | 2 | **1** kind 2 / **1** kind 4 | 4 new sites the row has not been measured over; a refusal is `DEFERRED` where a verdict is owed |
| `test_patch_8525.py` | 2 | **2** kind 4 | `patches/9200` and `patches/trust-untitled-enum-branches` rewrite nothing once rebased onto 3.3 |
| `test_the_bundle_a_module_reads.py` | 2 | **2** kind 4 | correctly red; the repair is the 8 modules it names (section 3) |
| `test_the_declared_backlog.py` | 2 | **1** kind 2 / **1** kind 4 | a pinned declared-and-not-pinned census; `UNDERDETERMINED` declared at a separable combinator |
| `test_the_name_override_table.py` | 2 | **2** kind 4 | `adcp.types.core.Format` and `CreativesItem` stopped being exported |
| `test_the_verdicts_are_green.py` | 2 | **2** kind 4 | `verify.json` graded `c21263301+dirty`; re-run `./verify` |
| `test_vocabularies.py` | 2 | **2** kind 2 | the vocabulary rows are a bundle census; re-derive |
| `test_a_bound_declares_at_rule.py` | 1 | **1** kind 2 | a pinned condition census; its own message says re-pin |
| `test_a_branch_that_is_a_class_is_named_for_itself.py` | 1 | **1** kind 2 | a population pinned over both bundles |
| `test_a_bundle_states_which_upstream_it_is.py` | 1 | **1** kind 2 | `assert 1141 == 1770`, a bundle document count |
| `test_a_patch_set_reaches_the_tree.py` | 1 | **1** kind 4 | `patches/trust-untitled-enum-branches` reaches nothing in the tree |
| `test_a_patched_bundle_says_it_is_patched.py` | 1 | **1** kind 4 | the double-application refusal does not raise |
| `test_a_pin_publishes_no_default.py` | 1 | **1** kind 4 | a pin publishes a default it refuses, and off record |
| `test_a_presence_union_dispatches_on_its_key_set.py` | 1 | **1** kind 2 | "eight of eleven" is a bundle split |
| `test_a_property_that_admits_nothing.py` | 1 | **1** kind 2 | a pinned site census, not drawn from its claim |
| `test_both_upstreams_bind.py` | 1 | **1** kind 2 | a ratchet pinned at 67/26; it reads 68/26 |
| `test_decision_set.py` | 1 | **1** kind 4 | 35 upstream citations carry no sighting |
| `test_envelope_base.py` | 1 | **1** kind 2 | walks `/oneOf/0`, a pointer the 3.3 document lacks |
| `test_judgment_table.py` | 1 | **1** kind 2 | a committed verdict table pinned to the old bundle |
| `test_keywords.py` | 1 | **1** kind 4 | a new site names keywords outside `codegen/keywords.py` |
| `test_negated_condition.py` | 1 | **1** kind 4 | one negated condition does not lower as one complemented clause |
| `test_preconditions.py` | 1 | **1** kind 4 | `OmitUnsetDefault` and `Account` do not resolve |
| `test_scratch_is_on_disk.py` | 1 | **1** kind 4 | `.adcp-scratch` is not in `.gitignore` by name |
| `test_the_adapter_writer_owns_its_paths.py` | 1 | **1** kind 4 | the table records restored paths the bytes do not |
| `test_the_hierarchy_is_preserved.py` | 1 | **1** kind 4 | branch classes with no dispatching base: CLAUDE.md's four obligations, unmet |
| `test_the_invented_default_set.py` | 1 | **1** kind 4 | the word is bound again with no record of what it reaches |
| `test_the_published_structure_is_bound.py` | 1 | **1** kind 4 | the run recorded names the module does not carry |
| `test_the_restored_machinery.py` | 1 | **1** kind 4 | the flat type surface hands back `adcp.core`'s own objects |
| `test_the_rule_tables_agree.py` | 1 | **1** kind 2 | the drift's reach is a pinned measurement |
| `test_the_run_writes_its_verdicts.py` | 1 | **1** kind 4 | no verdict row for `core/pagination-request.json` |
| `test_witness_applied.py` | 1 | **1** kind 4 | a drawn witness is refused by its own `const` |
| `test_witness_mutations.py` | 1 | **1** kind 2 | a ratchet floor of 84 per hundred; it reads 81 |

### The tally, and it adds to 240

    python3 test-results/triage/classify.py

| kind | nodes |
|---|---|
| 1 -- retire | **1** |
| 2 -- rewrite generic | **52** |
| 3 -- take the bundle from `fresh.py` | **5** |
| 4 -- the code is wrong | **181** |
| 5 -- never green | **1** |
| UNCLASSIFIED | **0** |
| **total** | **240** |

### Kind 2, by what is pinned

The brief's figure was "at least 17 assert a POPULATION of a specific bundle". Measured:

| shape | nodes | the generic assertion that replaces it |
|---|---|---|
| **2a** a bundle population or count pinned as an equality | **33** | derive both sides and name the population (`nodeset.claimed`); where a FLOOR is wanted, a ratchet that may only move one way |
| **2b** a substring of generated SOURCE TEXT | **6** | assert the MEANING -- the emitted class's fields, bases, rules -- not `'class NamelessBranch0(Nameless)' in text` |
| **2c** a message's wording or a library error code | **2** | assert that it refuses and which KEYWORD, never which pydantic code or which sentence |
| **2d** a derived population emptied under the new bundle, and `nodeset` correctly refuses the vacuous pass | **11** | the clause is right; what is owed is either a bundle that has the site (kind 3) or the derivation's repair |
| | **52** | |

**2d is the subtle one and it is not a defect in the clause.** `tests_emit/nodeset.py`
refuses to hold vacuously over an empty set, so when 3.3 removes the last instance of a
shape the clause reddens by name rather than passing silently. That is the designed
behaviour; the disposition is still owed, because "the shape has no site in 3.3" and "the
derivation stopped finding sites that exist" look identical in that message and are
opposite in consequence. One confirmed instance of the second:
`test_required_with_no_declaration.py` reports its population EMPTY while
`extensions/extension-meta.json` **requires `$id` and declares no `properties.$id` entry in
all three bundles** (raw 3.2, raw 3.3, and the patched 3.3 at
`/srv/ws/.adcp-cache/patched-bundle/be622c6d...`). Its derivation is a spy over
`lower.objects.fields` during a compile; a spy that sees nothing cannot distinguish "no
site" from "no compile".

### Kind 4, by cause -- 181 nodes over far fewer defects

Attributed by hand over `test-results/triage/red-digest.tsv`, verified at source for the
top three:

| cause | nodes | verified how |
|---|---|---|
| **`src/adcp/types/experimental_identity.py:47` imports `Account` from `adcp.types.domains.protocol.get_adcp_capabilities_response`, and 3.3's emission does not declare it** | **22** | `grep '^class Account' src/adcp/types/_schemas/protocol/get_adcp_capabilities_response.py` -> `AccountRequestsSupported`, `AccountNotifications`, ... and no `Account`. The installed-wheel probe's traceback is in `test-results/emit/suite/test_the_wheel_is_the_artifact.log:140-142`. CLAUDE.md's rule applies: *a field no document states is not the SDK's to carry* -- the KEPT MACHINERY changes, not the types. The same family takes `Component`, `Rejection` and `Setup`. |
| **`src/adcp/types/trust.py` -- the public aggregator for 3.3's new `trust` domain -- was never written** | **17** | `ls src/adcp/types/trust.py` -> absent; `ls src/adcp/types/_schemas/trust/` -> present (`__init__.py`, `v1`); `ls schemas/cache/3.3/trust/` -> `v1`, and `schemas/cache/3.2/trust/` does not exist. This is MEMORY.md's *"Moving an emitted name: join, then facade"*, at a whole new domain. |
| **the witness construction cannot consume a lookahead the bundle states** | **22** | every message is `pattern '...$(?![\s\S])' is not solved: the lookahead '(?!'` or `accepts=no_witness`. Two patterns do it: `...$(?![\s\S])` (domain names) and `^(?!\.{1,2}$)[A-Za-z0-9_.:-]{1,64}$` (subscription ids). `test_the_bundles_own_lookaround_patterns_split_on_consume_versus_assert` is the splitter itself, red. The repair is in the construction and not in the class. |
| **shipped prose names a moved path or role** | **13** | `adcp.PrincipalRef`, `adcp.supported_versions`, `adcp.implementation`, `adcp.brands`, `adcp.onboarding`, ... each named with its file in the digest. |
| **codegen's own layering and purity rules** | **9** | `constraints.py` imports `pydantic`; `facade.py`, `mirror/stubs.py` and `structure.py` hold strings of Python before the renderer; `emit.py` reads a raw mapping. `emit_suite_causes` records *newly failing = 0* against its 264 baseline, so these predate this window. |
| the remaining kind-4 nodes | **98** | one cause each or small clusters; see `dispositions.tsv` |

**Two of the 9 `test_import_rule.py` reds look like the CHECK rather than the product**, and
are worth a second reading before anyone repairs `codegen/`: `structure.py holds ["line
1202: ''"]` flags an EMPTY string, and `mirror/stubs.py holds ["line 158: 'from
_interpolated import *'", "line 268: 'artifacts: _interpolated'"]` shows the detector
substituting `_interpolated` for an f-string placeholder. A detector that normalises a
placeholder and then matches on the normalised text can report a string that was never
there. They are left as kind 4 because the brief's five kinds have no "the check is buggy
and is not bundle-pinned" bucket; the disposition is **read the detector first**.

## 3. The `fresh.SECOND` / `fresh.PUBLISHED` audit

`tests_emit/fresh.py` declares three bundles and two of them SWAPPED when the pin moved:

    PUBLISHED = REPO / "schemas" / "cache" / "3.3"     # the pinned bundle, unpatched
    BUNDLE    = patch.for_build(PUBLISHED)             # the bundle a run reads
    SECOND    = REPO / "schemas" / "cache" / "3.2"     # the bundle the goal is verified against

**`SECOND` names a ROLE and not a version**, and `fresh.py:132-187` says so in its own
docstring: *"3.3 was the second bundle while 3.2 was emitted, and 3.2 is the second bundle
now that 3.3 is."*

Population: `grep -rln "fresh\.SECOND\|fresh\.PUBLISHED" tests_emit/` -> **37 files.** Of
those, the ones that bind either name to a VALUE (the rest are prose):

| module | the line | means a ROLE or a VERSION | state |
|---|---|---|---|
| `test_a_record_states_one_id.py:89` | `SECOND = fresh.SECOND` | **VERSION** -- it wants "the bundle that STATES `$id`", which is 3.3 | **WRONG.** `fresh.py:178-181` records the figures: 3.3 states a `$id` at 1,140 of 1,141 documents and `schemas/cache/3.2`'s were removed by its vendor transform at 1,625 of 1,625. Should read `fresh.PUBLISHED`. Measured in section 4. |
| `test_the_second_bundle.py:64,66` | `SECOND = fresh.SECOND`, `PUBLISHED = fresh.PUBLISHED` | **ROLE**, correctly | the spelling is right and the CONTENT is stale: its `REFUSES` inventory, its `DISSENTING` pair and its document counts were measured over 3.3 as the second bundle. All **4** of its reds are that. `fresh.py:174-177` already records the debt. |
| `test_a_branch_that_is_a_class_is_named_for_itself.py:109-110` | `BUNDLE = patch.for_build(fresh.SECOND)`, `THREE_THREE = fresh.BUNDLE` | **VERSION** -- the local names mean 3.2 and 3.3 | **ALREADY REPAIRED**, with the swap explained at lines 104-105. Its 1 red is a pinned population, not the swap. |
| `test_a_constrained_key_is_named_for_the_key.py:111` | `BUNDLES = {"3.2": patch.for_build(fresh.SECOND), "3.3": fresh.BUNDLE}` | **VERSION**, keyed by version string | **ALREADY REPAIRED** (lines 99, 106-107). Green. |
| `test_a_constraint_is_not_shadowed_by_an_alias.py:259` | `f"{fresh.SECOND.name}:{path}"` | a LABEL only | lines 107-108 record that this module's bundle line said `fresh.SECOND` and broke at integration; it now reads `PUBLISHED`. The surviving `SECOND.name` is a cache-key string. Green. |
| `test_a_patched_bundle_says_it_is_patched.py:163,197` | `patch.additions(..., fresh.SECOND)`, `{fresh.PUBLISHED, fresh.SECOND}` | **ROLE** -- "the committed bundles", both of them | correct. Its 1 red is the double-application refusal, unrelated. |
| `test_the_compile_store.py:176` | `{"PUBLISHED": ..., "BUNDLE": ..., "SECOND": ...}` | **ROLE**, deliberately all three | correct and green. |
| `test_the_run_writes_its_verdicts.py:58` | `BUNDLE = fresh.PUBLISHED` | **ROLE** -- `--bundle` is the entry point's ARGUMENT | correct. Its 1 red is a missing verdict row. |
| `test_a_bundle_states_which_upstream_it_is.py:128,149-154` | `BUNDLES = [fresh.PUBLISHED]` | **ROLE** | correct spelling; its 1 red is the pinned `1141 == 1770` count. |
| `test_emit.py:7731` | `--bundle str(fresh.PUBLISHED)` | **ROLE** | correct. |
| `compiled.py:18`, `test_the_bundle_a_module_reads.py:101,127-128` | prose: *"`fresh.SECOND` (3.3)"*, *"bundle 3.3's own"* | **stale PROSE** | three sentences still describe `SECOND` as 3.3. No behaviour depends on them; they will mislead the next reader. |

**So the audit finds ONE live role/version fault** (`test_a_record_states_one_id.py`), **one
module with the right spelling and a stale inventory** (`test_the_second_bundle.py`, 4
reds), **three already repaired**, and **three stale sentences**.

### And the bigger population is the modules that name no role at all

`test_the_bundle_a_module_reads.py` is the gate for exactly this question, and its 2 reds
are its own census -- so it names the kind-3 population for free
(`test-results/emit/suite/test_the_bundle_a_module_reads.log:38,76`). **Eight modules read a
bundle the run's tree did not come from and nothing names them**, and **five of them reach a
PATCHED 3.2 derivation `fresh.py` declares no name for**
(`/srv/ws/.adcp-cache/patched-bundle/1f7bb347f462a061...`):

| module | what it spells | red nodes |
|---|---|---|
| `test_a_partially_pinned_union_pins_every_branch.py:59` | `PUBLISHED = ROOT / "schemas" / "cache" / "3.2"` | 4 |
| `test_one_node_is_one_declaration.py:141` | `BUNDLE = patch.for_build(REPO / "schemas" / "cache" / "3.2")` | 4 |
| `test_the_published_structure_is_bound.py:56` | `BUNDLE = patch.for_build(pathlib.Path("schemas/cache/3.2"))` | 1 |
| `test_the_restructured_key_is_node_keyed.py:73,79` | `PINNED` = patched 3.2, `CURRENT` = patched 3.3 | 0 |
| `test_the_direction_proof_reads_no_network.py:72` | `BUNDLE = .../schemas/cache/3.2` | 0 |
| `test_patch_9267.py:69` | `PUBLISHED = Path("schemas/cache/3.2")` | 0 |
| `test_a_branch_that_is_a_class_is_named_for_itself.py:109` | patched `fresh.SECOND` | 1 |
| `test_a_constrained_key_is_named_for_the_key.py:111` | patched `fresh.SECOND` and `fresh.BUNDLE` | 0 |

Every one of these owes a kind-3 declaration: name the ROLE it wants, take the path from
`fresh.py`, and if it wants the PATCHED second bundle then `fresh.py` owes that a name --
there is none today, which is why the gate reddens on the digest rather than on a word.
Four modules outside this list spell a 3.2 path and are already in `BY_DESIGN` with their
reason (`test_patch_8525`, `test_judgment_table`, `judgment.py`,
`test_a_patch_set_reaches_the_tree`, `test_readme_executes`).

## 4. How many of the 240 go green by repointing a pin: **one**

**Measured, not estimated.** Done in a hardlinked scratch copy of the worktree at
`/srv/ws/.adcp-scratch/triage-repoint` (`cp -al`, so no disk was consumed and no byte of
`/srv/ws/adcp-t3-emitsuite` changed). **Nothing was committed and the scratch copy is
removed.** The four repoints are preserved as a diff at
`test-results/triage/repoint/repoint.diff`; the four pytest logs and their exit statuses
are beside it.

    cd /srv/ws/.adcp-scratch/triage-repoint
    ADCP_FOREIGN_ADCP_OK=1 python -m pytest tests_emit/<subject>.py -q \
      --json-report-file=test-results/repoint-<subject>.json

`ADCP_FOREIGN_ADCP_OK=1` is set and here is why that is honest rather than a shortcut: the
scratch tree's `src/` is HARDLINKED to the original, so the `adcp` a child resolves is the
same inode. The only delta between the two trees is the four `tests_emit/` files in the
diff. The guard fired exactly as `tests_emit/test_a_child_imports_this_worktree.py` says it
should, and the flag is the mechanism it offers for a measurement not attributed to the
tree.

| module | repoint applied | reds before | reds after | net |
|---|---|---|---|---|
| `test_a_record_states_one_id.py` | `SECOND = fresh.SECOND` -> `fresh.PUBLISHED` | 2 | 1 | **-1** |
| `test_one_node_is_one_declaration.py` | own patched-3.2 path -> `fresh.BUNDLE` | 4 | 4 | 0, **same four node ids** |
| `test_a_partially_pinned_union_pins_every_branch.py` | own raw-3.2 path -> `fresh.BUNDLE` | 4 | 4 | 0, **same four node ids** |
| `test_the_published_structure_is_bound.py` | own patched-3.2 path -> `fresh.BUNDLE` | 1 | 1 | 0, **a DIFFERENT node** |
| **total** | | **11** | **10** | **-1** |

So **1 of the 240** goes green by repointing a pin:
`test_a_record_states_one_id.py::test_no_record_of_the_second_bundle_states_an_id_below_its_root`.

Three readings worth keeping, because the obvious prediction was wrong three ways:

1. **The eight own-path modules are not failing BECAUSE of the path.** 9 of their 11 reds
   survive the repoint with the same node ids. `test_one_node_is_one_declaration`'s four are
   two classes at one schema node; `test_a_partially_pinned_union`'s four are the manifest
   and the pin disagreeing. Both are real defects that would have been attributed to bundle
   staleness by inspection. The kind-3 obligation in section 3 still stands -- it is a
   correctness hazard (`adcp-client-python-fr4r`'s `KeyError`) and not the cause of these
   reds.
2. **`test_the_published_structure_is_bound` TRADED one red for another.** Before:
   `test_an_upstream_word_is_a_name_and_never_a_second_type`. After:
   `test_the_run_s_record_is_what_a_reader_of_its_own_text_computes`. The total is 1 both
   times and the pair is invisible in it -- CLAUDE.md's *diff transitions, not totals*, at
   the scale of a single file.
3. **The surviving red in `test_a_record_states_one_id` is a finding of its own.** The
   clause's docstring says *"Bundle 3.3 still states the entry"* for
   `extensions/extension-meta.json`'s `properties.$id`. It does not: 3.2 raw, 3.3 raw and
   the patched 3.3 all `required` `$id` and declare no `properties` entry for it. That is the
   one **kind 1** node in the table -- the site is gone from every committed bundle, so the
   clause asserts a property of a bundle that no longer exists. (A `patches/` entry restoring
   the entry would make it gradable again, per CLAUDE.md §"the schema is not sacred"; that is
   an owner-facing choice, not a repair.)

## 5. Kind 5: never green

**One node, and it is documentary rather than measured:**
`test_emit.py::test_the_output_is_a_function_of_its_inputs_and_of_nothing_else`. Its own
source says so at `tests_emit/test_emit.py:7449-7456`:

> *"This test's own measured cost is **1,012.3 s GREEN** -- two full-bundle emissions,
> concurrently -- against a 600 s budget, so it cannot PASS here however the bound is
> spelled. ... `docs/plan/xdist-wedge.md` §6 names the two ways to make it green -- a cheaper
> compile, or a per-test budget -- and says the second is the owner's decision and not a
> repair. Neither is taken here."*

In this run it fails at `_CHILD_SECONDS = 420` with the sentence `_bounded` writes. It is
an owner decision and not a triage verdict, and it must not be "fixed" by raising a timeout.

**THE OTHER 239 ARE NOT GRADED ON KIND 5, AND THAT IS A GAP, NOT A FINDING.** The brief
requires verification by running the node id at `a177b7bcc`, and **no run at `a177b7bcc` was
performed**, so no node is claimed to have been green there. What was measured is the one
cheap bound on the population:

    git merge-base --is-ancestor a177b7bcc HEAD   # YES; 453 commits back
    while read f; do git cat-file -e a177b7bcc:$f || echo ABSENT $f; done < <red files>

**63 of the 65 red files existed at `a177b7bcc`; two did not** --
`tests_emit/test_a_branch_that_is_a_class_is_named_for_itself.py` (1 red) and
`tests_emit/test_both_upstreams_bind.py` (1 red). Those two cannot be graded against that
commit at all.

What it would take to close the gap: a checkout at `a177b7bcc` with its own worktree
environment and one `make emit-suite` there (~30 min at `EMIT_JOBS=6`, plus the fresh-tree
compile, which is content-addressed and would not be reused because the bundle pin differs).
There is **no committed baseline artifact** in the repository to compare against instead --
`git ls-files` finds no `_red.txt`, no emit-suite report, and nothing under `docs/plan/` that
holds one. `emit_suite_causes` quotes a "264 baseline" and a "previous run's report"; those
live in a `test-results/` tree that is not committed, and they are not in this worktree.

## 6. What this says about the owner's rule

**52 of 240 are bundle-pinned (kind 1 and 2 together: 53), and 1 is retirement.** The rule
reads as if the suite were full of bundle trivia; measured, it is not. Almost every pinned
number here sits on a clause that does grade the emitter, so the disposition is REWRITE and
not RETIRE in 52 of 53 cases. The one retirement is a clause whose site vanished from every
committed bundle.

**181 of 240 are the valuable kind, and they trace to far fewer than 181 defects.** Five
causes account for 83 of them, and the top two -- one hand-written import of a dropped name,
and one never-generated facade module -- account for 39. Both are the same shape:
**a generated artefact was not regenerated with the emission it describes.** CLAUDE.md
already carries that rule twice (the join-then-facade note, and the `_adapter.py`
circular-verdict record) and both halves of it fired on this pin.

**And `test_the_grade_is_green.py` is the worked example the brief named, already paid.**
It held a bundle path of its own and was 2,918 of 3,150 red nodes; repointed at `fresh.py`'s
one declaration it is 7. Section 3's eight modules are the same shape and
`test_the_bundle_a_module_reads.py` is the gate that names them -- but section 4 measured
that repointing them buys 1 node, not 11. The reason to do it is correctness, not the count.
