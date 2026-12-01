# Two open decisions, and development is PAUSED until they are taken

**The owner, 2026-11-24:** *"Note both things for further decision and I would recommend you
pause on all development for now because I'm running out of tokens."*

So nothing below is being worked. Both are written out with the measurement and the example,
so neither needs re-deriving when work resumes.

## Decision 1 — must a synthetic test bundle satisfy the whole compiler?

**Costs 30 emit-suite failures**, the largest single cause, across seven files:
`test_emit_product.py` 13, `test_a_property_that_admits_nothing.py` 6,
`test_required_with_no_declaration.py` 3, `test_emit.py` 3, `test_applied_schema.py` 2,
`test_inner_facts.py` 2, `test_a_record_states_one_id.py` 1.

**The example.** `tests_emit/test_emit_product.py` tests how a `$ref` conjunct becomes a base
class. It writes three JSON files to a temp directory — `core/probe-marker.json`,
`core/probe-composing.json`, and a copy of `core/protocol-envelope.json` — then compiles that
directory and checks the emitted class inherits from the marker's class.

Today it raises before compiling anything, and repairing each layer exposes the next:

1. `codegen/bundle.py`: `BuildFailure: the bundle at ... carries no manifest.json`. Writing a
   one-tool registry naming the two probe documents clears it.
2. `codegen/overrides.py`: `OverrideRefused: core/format.json cannot be read` — its single
   `Override` row names that document unconditionally. Copying the document clears it.
3. `core/format.json` then `$ref`s `core/format-id.json`, which the probe does not hold, and
   copying that pulls its own closure in turn.

**It does not terminate at a known depth**, which is why this is not a fixture edit.

| option | consequence |
|---|---|
| **A** — the fixtures carry the closure | the two refusals stay exactly as written; seven probe files gain a dependency on real documents, so a change to `core/format.json` would redden a test about conjunct ordering |
| **B** — the two refusals narrow | an override whose document is absent is SKIPPED and logged; the task registry is required of a directory that claims to be a protocol bundle rather than of any directory. A three-document probe legitimately has no tasks |

**Against B, in the code's own words**: `bundle.py` says *"silently emitting no base would make
the hierarchy a function of whether a file was found."* Both refusals are stated decisions
with their reasoning at the raise site, so §2's rule is that what is owed is a DECLARATION
rather than a quiet repair — which is why 30 red tests were not treated as licence to loosen
them.

## Decision 2 — may a colliding word differ between the domain path and the flat namespace?

**Costs 4 of the 10 pairs** `tests/test_lazy_types.py::test_partial_module_names_all_resolve_via_adcp_types`
fails on. The other six are words that RAISE flat and are a separate, smaller matter.

**The example.** Two documents both declare `Metric`:

```
media_buy/outcome-target.json                 -> media_buy.outcome_target.Metric
protocol/get-adcp-capabilities-response.json  -> ...get_adcp_capabilities_response.MetricsItem
```

The flat namespace can bind only one word `Metric`, and it binds the second:

```python
>>> adcp.types.Metric
<class '...get_adcp_capabilities_response.MetricsItem'>
>>> adcp.types.media_buy.Metric
<class '...media_buy.outcome_target.Metric'>
```

The clause asserts that every word of a partial module's `__all__` **is the same object** as
the flat word, so it fails. The same holds for `FormatKind`
(`creative/sync-creatives-request.json` against `core/canonical-format-option.json`),
`Results`, and `BuyProductsResponse`.

| option | consequence |
|---|---|
| **correct as emitted** | two documents, two subjects, one flat word available. The clause needs a THIRD outcome: same object, or a different object where the word collides and both documents are named, with only a word that RAISES flat counted as a defect |
| **a defect** | the flat namespace must bind both, which is two classes under one word — the duplication the rebuild removed |

**For the first**, `CLAUDE.md`'s import architecture says a domain path exists for exactly
this: *"reach for it when the flat `adcp.types` namespace cannot bind the name you need,
because several schemas declare it."*

## Where the figures stood when work paused

Trunk `7d6b77c93`.

| | |
|---|---|
| SDK suite | **7 failed** / 16,460 passed — 26 at the session's start |
| Emit suite | 284 failed / 8,913 passed over 107 subjects |
| Harness grade, `make gate` | **2,641 passed, 0 failed** |
| `adcp.__all__` / `adcp.types.__all__` | 745 / 0 raise · 4,589 / 0 raise |

**The emitted types are not the problem and that is the session's whole finding.** The
harness that grades every emitted class against its JSON Schema is green at all 2,641 pairs,
and `accepted-set-moved` is 0 over 2,256 gradable nodes. Of the red worked through, none was
an emission defect: every one was a word that moved when leaf-scoped naming landed, a gate
outliving its subject, a test pinning a premise that has since changed, or a generated table
that did not follow a compiler change.

## The five SDK failures left unread

Not blocked on either decision, and each owed a per-node reading rather than a guess:
the four pre-leaf-scoped imports (`SlotsItem`, `AssetsItemIndividual`, `PackagesItem`,
`AccountSetup`), the `packages` list-variance in `test_type_coercion`, and legacy-asset key
inference.

**Read the error text last.** Six readings this session each landed somewhere other than the
error suggested — a "codemod bug" was a false test premise, a "stale test" was a real binding
defect, a "narrowing a consumer would feel" was a malformed witness payload.
