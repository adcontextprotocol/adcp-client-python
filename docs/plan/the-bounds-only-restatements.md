# The bounds-only restatements: 11 sites, 10 no-ops, 1 repair

`adcp-client-python-lfir`. The split asked for before the rule "a bound on a container does
not re-open the element" is applied, and it reverses the reason the repair was parked.

## The headline

| | |
|---|---|
| distinct bounds-only restatements | **11** |
| no-ops under the rule | **10** (`minItems` 6, `required` 3, `minProperties` 1) |
| real changes | **1** |
| graded pairs that would stop being graded | **0** |

**So it is a 1-site repair, not a 6-site repair wearing a 66-site diff.** The site is
`adagents.json#/oneOf/1/allOf/0/anyOf/0/properties/authorized_agents`, and it is exactly the
one cause of the six gate failures.

## The 66 was a CALL count and not a site count, which is why this was parked

The earlier figure came from wrapping `intersect.intersection` and counting invocations:
**66**. That function is called more than once per restatement — once per arm the merge
considers — and the whole emission runs once per naming-census round, so one site can
contribute several calls per round. Keyed on `(document, pointer)` through
`inherited.merge`'s own `at` mapping, which is the pointer the restatement is AT, the
population is **11**.

The parked reasoning was "66 sites changed to fix 6, and 60 of them include `required`-only
restatements the owner already ruled on". The blast-radius arithmetic was wrong and the
`required` worry does not arise: **all 3 `required`-only sites are no-ops**, so the
2026-11-17 ruling's CONJ/BRANCH split is never reached by this rule.

## What makes a site a no-op, and it is measurable rather than argued

The rule only stops the element subtree being RE-LOWERED at the restating pointer. So a
site is a no-op exactly when the walk declares no class below that pointer: there is
nothing for the rule to remove. Read off the run's own `declared` record, 10 of the 11 have
nothing below them.

## The one real change, and what is under it

`adagents.json#/oneOf/1/allOf/0/anyOf/0/properties/authorized_agents` states
`{"minItems": 1}` — a bound on the ARRAY, declaring no element — and 10 declarations sit
below it:

* **6 branch classes** at `…/items/oneOf/0` through `/oneOf/5`. These are the six gate
  failures. They are classes at a pointer **no document states**: the raw document and the
  record both stop at `{"minItems": 1}` with no `items` key, which is why
  `verify.witness.Construction` cannot build a payload for them and the pairs report
  `accepts=fail:no_witness`. `tests_emit/test_every_class_is_stamped_at_a_pointer_its_record_holds.py`
  says the same thing in one line.
* **4 `delegation_type` declarations** under those branches. **None of them carries
  `__adcp_schema__`** — measured over the whole emitted tree, adagents.json stamps zero
  `delegation_type` classes — so they are enumerations and not graded pairs.

**Which settles the condition that matters: 0 pairs stop being graded.** The 6 that
disappear are the 6 that fail today, and the 4 enums were never in the gate's population.
The count goes green because six wrong classes stop being minted, not because the
population shrank.

## What this does not settle

The repair itself. The element type at the restating position must be RE-USED from the base
— which already declares one at the stated `#/oneOf/1/properties/authorized_agents/items` —
and the `minItems: 1` has to ride onto the field, which `codegen/intersect.py`'s own cell
already says it does (`minItems` at PROP is "-> on the field"). Dropping that bound while
re-using the type would be a widening with no declaration, so the mutation check has to
cover both halves: revert the rule and the six go red, and the bound must still be on the
field in the passing direction.
