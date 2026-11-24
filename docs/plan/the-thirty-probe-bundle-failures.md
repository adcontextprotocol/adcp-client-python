# The 30 bundle failures are one cause and the repair is a decision, not a fixture edit

**MEASURED on 2026-11-24 at trunk `0e67e2bd9`**, from a fresh `make emit-suite`. The emit
suite's **largest single cause at 30 failures** is one `BuildFailure`, across seven files:

| n | file |
|---|---|
| 13 | `test_emit_product.py` |
| 6 | `test_a_property_that_admits_nothing.py` |
| 3 | `test_required_with_no_declaration.py` |
| 3 | `test_emit.py` |
| 2 | `test_applied_schema.py` |
| 2 | `test_inner_facts.py` |
| 1 | `test_a_record_states_one_id.py` |

Every one builds a small SYNTHETIC bundle in a pytest tmpdir — `test_emit_product.py`'s
`_probe` writes three documents plus `core/protocol-envelope.json` — and the compiler now
refuses it.

## The cascade, measured one layer at a time

Each layer was repaired in turn and the next appeared. **The probe bundle cannot satisfy
today's compiler with a bounded set of file copies**, which is the finding:

1. **`codegen/bundle.py` requires `manifest.json`.** *"A registry the bundle does not carry
   is a `BuildFailure` and not an empty answer: the slots are REQUIRED by
   `manifest.schema.json` ... silently emitting no base would make the hierarchy a function
   of whether a file was found."*  Writing a one-tool registry naming the two probe
   documents clears it.
2. **`codegen/overrides.py` reads `core/format.json` unconditionally.** Its single
   `Override` row names that document and `_words` raises `OverrideRefused` when it cannot be
   read, so an override declared against an absent document refuses the whole build. Copying
   the document clears it.
3. **`core/format.json` then `$ref`s `core/format-id.json`**, which the probe does not hold,
   and the approximation census reports the unresolved pointers. Copying that would pull its
   closure in turn.

So the fixture edit does not terminate at a known depth: it imports an arbitrary slice of the
real bundle into a test whose whole purpose is a three-document probe it fully controls.

## Which makes it a decision about what a bundle IS

**Option A — the fixture carries the closure.** Every synthetic bundle copies `manifest.json`,
the override documents and their `$ref` closure. Honest, and it makes seven probes depend on
real documents they say nothing about: a change to `core/format.json` would redden a test
about conjunct ordering.

**Option B — the two unconditional requirements become conditional.** An override declared
against a document the bundle does not hold is SKIPPED rather than refused, and the task
registry is required of a bundle that claims to be a protocol bundle rather than of any
directory. That is architecturally the right shape — a three-document probe legitimately has
no task registry — but it weakens two refusals that were written deliberately, and
`codegen/bundle.py`'s own text argues against exactly this: *"silently emitting no base would
make the hierarchy a function of whether a file was found."*

**The reason it is not mine to take**: both refusals are stated decisions with their
reasoning recorded at the raise site, and §2's rule is that a check reporting a decision is
owed a DECLARATION rather than a repair. Loosening them is a change to what the compiler
guarantees about a bundle, and 30 red tests are not a reason to decide it quietly.

Two fixture edits were made, measured, and REVERTED rather than left: the manifest write and
the `core/format.json` copy each cleared their layer and exposed the next, which is the
evidence for the cascade above.
