# The 17 probe assertions: 16 found, 4 repaired, 2 out of scope, 10 open

**The population measured on `c31fab714`** — five files, one targeted run each, reports under
`test-results/seventeen/`:

| file | failures found | repaired | left |
|---|---|---|---|
| `test_emit_product.py` | 11 | 1 | **10** |
| `test_a_record_states_one_id.py` | 2 | 0 (out of scope) | 2 |
| `test_required_with_no_declaration.py` | 1 | 1 | 0 |
| `test_inner_facts.py` | 1 | 1 | 0 |
| `test_applied_schema.py` | 1 | 1 | 0 |
| `test_a_property_that_admits_nothing.py` | 0 (13 passed) | — | — |

## The closure split, measured against `suite.prev` and not assumed

`test-results/seventeen/compare.txt` compares each failure's **kind** before and after:

```
SECOND-ORDER (was a BuildFailure, so the assertion had never run)   9
PREDATES     (an AssertionError in suite.prev too)                  7
```

**Neither label is "the closure widened a whole-bundle population".** Not one of the 16 is
`test_emit.py`'s prune shape. The 9 are a third thing the brief's two categories do not name:
**newly reached**. The fixture refusal stopped the test building, so the assertion never
executed and went stale unobserved — a stale expectation that predates the closure in age but
could not fail until the closure let the test run.

**And "same kind" is not "same failure".** My first comparison reported all 7 PREDATES as
having DIFFERENT messages; 6 of the 7 differ **only in line number**, because the closure
wiring moved lines. The comparison input included the traceback line number, which is not the
thing under test — the same control error this programme has now logged seven times.

## The four repairs, one per node

**`test_required_with_no_declaration::test_the_bundle_population_is_the_one_this_row_claims`**
— PREDATES. `SOURCE = fresh.BUNDLE`, the real patched 3.2 bundle, so the closure cannot
reach it. Two causes: the spy recorded `pointer or "#"`, which normalises the root and
nothing else, so nested positions stayed unprefixed against a `#`-prefixed pin — the
symmetric difference held *both* spellings of the same three nodes, which is what says one
spelling bug and not six missing sites. Then `SITES` re-pinned **six → four**, and the shrink
is **repairs**: both dropped nodes still state `required: [… namespace, id, content_digest]`
beside `properties: [resource_type, type]`, but each sits at `allOf/1` whose sibling
`allOf/0` is a bare `$ref` to `core/attestation-reference.json`, whose own `subject` is a
bare `$ref` to `core/attestation-subject.json`, which declares all three.
`AttestationResourceSubject` carries them, `__adcp_schema__` naming
`core/attestation-subject.json#/oneOf/2`. Reading the base's own `properties` answers
"declares nothing" while the reference declares everything — I made that mistake once before
checking for the `$ref`.

**`test_inner_facts::test_a_default_is_dropped_…`** — NEWLY REACHED. Two decisions, not
defects: `bool → StrictBool` is `codegen/ir.py:145`'s carrier table, and the optional field
gains nothing beside its type: §2's `None`-is-absence rule is
`adcp.types.base._the_absence_rule`'s, once per model. **The probe is the
`= True`, not the type word** — both lines are asserted whole, so a default reappearing on
the required field or vanishing from the optional one still reddens it, and `out.drops`
grades the same distinction from the other side.

**`test_applied_schema::test_every_class_at_a_constrained_node_refuses_…`** — PREDATES,
identical in `suite.prev` (`assert 327 == 355`), and a **false premise in the test**. It
asserted a bijection between pointers and graded classes; a shared conjunct is one node and
many classes. All 4 duplicated pointers are an `allOf/0` each union branch conjoins —
`core/package-format-snapshot.json#/allOf/0` carried by 16 branch classes,
`core/postal-area.json#/anyOf/0/allOf/0` by 10, two more by 3 each. **0 of the 4 groups
repeats a MODEL.** §2's *"One class per SUBJECT, not per position"* is the row. The duplicate
check is kept as `(pointer, class)`, so a class graded twice still reddens it.

**`test_emit_product::test_a_composing_branch_gains_the_union_base_and_its_conjuncts_bases`**
— NEWLY REACHED. `TypeError: <lambda>() takes 1 positional argument but 2 were given`:
`_base._document` is `(document, root=None)`, the `root` added by `_refuse_at` so a class
cannot validate against whatever record is installed. The monkeypatch stub took one
parameter. Fixed at **both** occurrences (`:839`, `:1710`), which were the same stale stub.

## The 2 that are a finding, not a licence

`test_a_record_states_one_id.py` (2) — PREDATES, and the cause is **`fresh.SECOND` pinning a
bundle that was never committed.** `schemas/cache/3.3` is untracked, not ignored, and absent
from the main checkout; the newest cached bundle is `3.2`. The clause's own prose says
*"Bundle 3.3 is the only committed bundle that states a `$id`"*, and that is false at trunk.
`claimed()` correctly refuses the empty population as vacuous.

**The subject is not gone** — measured over all 31 cached bundles, two state a root `$id`:
`3.0` (503 of 503) and `3.2.0-beta.4` (870 of 870). So the repair is a re-pin, not a
closure.

**It is not mine to make.** `fresh.SECOND` has six readers outside this write scope
(`compiled.py`, `test_the_bundle_a_module_reads.py`, `test_the_compile_store.py`,
`test_a_bundle_states_which_upstream_it_is.py`, `test_a_patched_bundle_says_it_is_patched.py`,
`test_the_second_bundle.py`), and `tests_emit/test_a_bundle_states_which_upstream_it_is.py:144`
records that `tests/test_the_second_bundle.py` already owns it. Re-pinning inside my one file
would make a second spelling of "the second bundle" while five readers kept the 3.3 pin.

## The 10 open in `test_emit_product.py`, with the per-node read started

Each headline below is from `test-results/seventeen/product-11.txt`. **These are not
diagnosed to a cause yet** and the brief's warning applies — the error text pointed the wrong
way about half the time in the session before this one.

| node | headline | before |
|---|---|---|
| `test_the_rows_delta_is_reported_with_its_denominator` | document-list equality, 13 extra items | PREDATES |
| `test_a_keyword_at_the_root_beside_the_conjunct_list_refuses` | `('contains', '$ref')` — refused on the wrong keyword | PREDATES |
| `test_a_restatement_contradicting_the_base_still_refuses_rather_than_merging` | `('type', 'minimum')` — same shape | PREDATES |
| `test_a_ref_conjunct_becomes_a_base_in_the_documents_own_conjunct_order` | base list ends `AdcpResponse` vs `…sionEnvelope` | newly reached |
| `test_a_documents_own_declaration_carries_the_description_at_its_own_pointer` | generated-text assertion | newly reached |
| `test_breaking_the_shared_reader_reddens_the_product_row_and_the_union_row` | generated-text assertion | newly reached |
| `test_an_annotation_on_a_containers_contents_reaches_the_wire` | generated-text assertion | newly reached |
| `test_the_inherited_bound_is_live_on_the_model_validate_path` | `AssertionError: nope` | newly reached |
| `test_the_accepts_and_liveness_checks_are_green_with_a_denominator` | `outcome='no_witness'` | newly reached |
| `test_breaking_the_inner_annotation_carrier_drops_the_fact_at_both_positions` | `KeyError: 'anyOf'` | newly reached |

The three `generated-text assertion` rows share a document (`core/probe-composing.json`) and
are likely one cause; the two `('keyword', 'other')` rows share a shape. Neither grouping is
established — stating it is a hypothesis for the next pass, not a finding.

# The 20 remaining refusals: 9 cleared, 11 blocked on a file outside the write scope

**The denominator again.** `test-results/emit/suite/` listed **22** `BuildFailure`s, not 20 —
it credits `test_emit.py` with 5. Two of those (`test_a_partial_run_prunes_nothing`,
`test_write_removes_a_file_the_run_no_longer_intends`) are **already green on trunk**: they go
through `_prunable`, which was wired in the first seven. The artifact predates that commit, so
the brief's 20 was right and the artifact's 22 is stale. Measured per node, not from the file.

| file | refusals before | after | what the builder needed beyond the one call |
|---|---|---|---|
| `test_ref_branch_union.py` | 3 | **0** | nothing — `_fixture` takes `prepare(at, BUNDLE)` |
| `test_emit.py` | 3 | **0** | **three separate inline builders**, not one helper: a walrus `(BUNDLE_FIXTURE := …)` unpacked to a plain assignment so `prepare` can run before the write, a bare `into = mkdtemp()`, and `tmp_path` in the cycle test — where `prepare` must precede the cycle so the refusal under test is the cycle's and not the registry's |
| `test_union_disjointness.py` | 2 | **0** | nothing |
| `test_nested_union_sibling.py` | 1 | **0** | nothing |
| `test_cells.py` | 9 | **9** | **BLOCKED** |
| `test_decision_set.py` | 2 | **2** | **BLOCKED** |

**No `rglob` in any of the six**, so the `manifest.json` trap did not apply; `portable` was
already the selector everywhere. No `_document` stub in the six either. No whole-tree equality
needed scoping: `test_emit.py:6773`'s `rglob` is the freshness tree compare, over the real
emitted tree against the committed one, which the closure does not touch.

## The 11 that are blocked, and why it is a finding and not a licence

`test_cells.py`'s 9 and `test_decision_set.py`'s 2 do not build their own bundles. Both reach
`tests_emit/cells.py:538 compile_probe`, which creates its own `TemporaryDirectory` —
`test_cells.py::test_allof_intersects` → `_prove` → `compile_probe`, and
`test_decision_set.py::test_no_narrowing_the_run_takes_is_unadmitted` → `_taken` →
`cells.grade` → `compile_probe`. The refusal is raised at `tests_emit/cells.py:553`.

**`tests_emit/cells.py` is not in this pass's write scope**, and because the temp directory is
created inside `compile_probe` there is no seam to inject `prepare` through from either test
file. One call in `compile_probe` clears all 11; nothing in the six files I may edit does.

## What the cleared refusals exposed: 4 assertions, all NEWLY REACHED

Partitioned against `test-results/emit/suite/` as the new before-state, comparing on the
assertion and not on a message carrying a line number:

| node | what it now says |
|---|---|
| `test_union_disjointness::test_a_root_whose_branches_overlap_declares_underdetermined_and_emits` | `assert 'WIDENED' == 'UNDERDETERMINED'` — the kind declared for an overlapping `oneOf` |
| `test_nested_union_sibling::test_a_constraining_sibling_of_a_nested_union_still_refuses` | the refusal's DETAIL text: expects `'no slot for a fact of its own'`, gets `'this step lowers no such keyword (a later D2 row does)'` |
| `test_ref_branch_union::test_a_ref_branch_root_with_no_derivable_dispatch_names_its_branches_by_index` | refused on `title`: *"two nodes in this document derive the class name 'AnimalKind'"* |
| `test_emit::test_a_branch_with_no_derivable_identity_takes_its_index_and_the_document_emits` | generated-text assertion over `x.json` |

All four are **newly reached** — every one was a `BuildFailure` in the before-state, so the
assertion had never executed. **None is diagnosed to a cause**, and two of them ask a question
only `codegen/` could answer (which `kind` an overlapping `oneOf` declares; what wording a
deferred keyword's refusal carries), so they are left rather than adjusted to match whatever
the compiler currently emits — adjusting an expectation to the observed output is how a real
behaviour change gets written down as a stale test.

The other 3 failures in those files (`test_the_nested_union_base_of_postal_area_imports_and_dispatches`,
`test_the_derivation_decides_the_roots_that_reach_it_and_the_refusal_takes_the_rest`,
`test_the_manifests_dispatch_source_has_no_union_to_dispatch_in_this_bundle`,
`test_the_population_the_widening_is_about_is_derived_off_the_bundle`) were already failing in
the before-state as `other`, not as refusals, and are outside this task's population.
