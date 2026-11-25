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
gains `Annotated[…, OmittedNotNull]`, §2's `None`-is-absence marker. **The probe is the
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
