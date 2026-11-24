# The 435 type errors: it is 436, and 324 of them are not a hand edit

**`mypy src/adcp/` on trunk (`6b9b64ba1`) is 436 errors in 42 files over 451 source files, not
435.** One apart from the brief's figure, re-measured on this branch with
`--no-incremental`; the artifact is `test-results/type-errors/mypy-src-adcp.txt` so the
difference is checkable rather than arguable. Everything below is that population.

**THREE NUMBERS, THREE POPULATIONS.** `survey/type_errors.py` prints the distinction in its
own output, because "types: 95" was reported as the type system's error count for days:

| invocation | population | measured |
|---|---|---|
| `mypy src/adcp/` | 451 source files, 42 red | **436** |
| `mypy --strict tests/type_checks/` | 72 checked, 15 red | 95 |
| a lane artifact over the whole tree | 646 files, tests included | 2,120 |

## By origin: only 120 of 436 are a hand edit

```
GENERATED                      204     the repair is the producer's; a hand edit is overwritten
HAND-WRITTEN                   120     local, and the only actionable origin in this pass
A DECISION ALREADY TAKEN       112     mypy is reporting the decision; repair is a cited ignore
```

## By cause, each with one named instance

| n | cause | origin | named instance |
|---|---|---|---|
| **162** | `no-implicit-reexport` — `--strict` sets `no_implicit_reexport`, so a re-export needs `X as X` or an `__all__` | **MIXED** (see split below) | `src/adcp/types/__init__.py:15018` — *Module "adcp.types._scalar" does not explicitly export attribute "JsonSchemaValue"* |
| **111** | `decision:the-domains-compatibility-mirror` | **DECISION** | `src/adcp/utils/format_assets.py:24` — *Cannot find … "adcp.types.domains.core.format_assets"* |
| **58** | `hand-written:attr-defined` — attribute on a union PARENT or a widened dict | HAND-WRITTEN | `src/adcp/feed_mirror.py:591` — *"dict[str, Any]" has no attribute "applies_to"* |
| **16** | `hand-written:type-arg` | HAND-WRITTEN | `src/adcp/types/_base.py:979` — *Missing type arguments for generic type "dict"* |
| **15** | `generated:unreachable` | GENERATED (`survey/adapter_surface.py`) | `src/adcp/types/legacy.py:272` |
| **11** | `hand-written:has-type` | HAND-WRITTEN | `src/adcp/canonical_formats/advisory.py:119` |
| **10** | `generated:attr-defined` | GENERATED | in the adapter-surface modules |
| **10** | `hand-written:call-arg` | HAND-WRITTEN | `src/adcp/canonical_formats/v1_to_v2.py:231` — *Unexpected keyword argument "format_kind" for "ProductFormatDeclaration"* |
| 8 / 7 / 6 / 6 | `no-any-return`, `no-untyped-call`, `no-untyped-def`, `valid-type` | HAND-WRITTEN | `src/adcp/decisioning/_get_products_helpers.py:123` — *Variable `_FieldSelection` is not valid as a type* |
| 3 / 3 / 3 / 2 / 2 / 2 | `assignment`, `unreachable`, `redundant-cast`, `arg-type`, `var-annotated`, `comparison-overlap` | HAND-WRITTEN | `src/adcp/client.py:4499` — *Redundant cast to "TaskResult[Any]"* |
| **1 note** | **THE CONFIG** — sections matching nothing | CONFIG | `pyproject.toml`: `adcp.types.versioned_bases._v30/_v31/_v32` and `adcp.reporting._preview._generated_models.*` match no module |

`no-implicit-reexport` is reported **MIXED** rather than taking whichever row came first: it
spans both origins, and picking one would hide the half that is not a hand edit.

### The 111 are a decision, and the mechanism has its own gate

`adcp.types.domains.*` is the v9.6 module layout served as a **compatibility mirror**: the
already-built module object is bound into `sys.modules` under a second name
(`src/adcp/types/domains/__init__.py`). Its own header carries the measurement — *"91 modules
under `adcp.types.domains` do not exist … all 91 have an exact counterpart under
`adcp.types._schemas` — 91 of 91 — so what is owed is a second NAME for a module, not a second
module"* — and *"77 of [upstream's] test files failed COLLECTION on `No module named
'adcp.types.domains'` alone"*. It is gated by `tests_emit/test_the_domain_surface.py`.

**A checker cannot see a `sys.modules` mirror.** `adcp.client` imports 86 of these at module
scope and imports fine at runtime (verified: `SyncGovernanceRequest` resolves to
`adcp.types._schemas.account.sync_governance_request.SyncGovernanceRequest`). So the repair is
a cited ignore or generated `.pyi` stubs — **never a behaviour change**, and never moving the
import, which would undo the compatibility the mirror exists to provide.

## The 41 files ranked

| 1 | `src/adcp/types/legacy_names.py` | 110 | GENERATED |
| 2 | `src/adcp/client.py` | 86 |  |
| 3 | `src/adcp/types/__init__.py` | 75 | GENERATED |
| 4 | `src/adcp/types/_base.py` | 20 |  |
| 5 | `src/adcp/principal.py` | 19 |  |
| 6 | `src/adcp/webhook_receiver.py` | 12 |  |
| 7 | `src/adcp/reporting_inspection.py` | 12 |  |
| 8 | `src/adcp/canonical_formats/projection.py` | 11 |  |
| 9 | `src/adcp/types/base.py` | 10 |  |
| 10 | `src/adcp/canonical_formats/pixel_tracker.py` | 10 |  |
| 11 | `src/adcp/server/principal.py` | 7 |  |
| 12 | `src/adcp/types/projections.py` | 6 |  |
| 13 | `src/adcp/reporting/adjustment_evidence.py` | 5 |  |
| 14 | `src/adcp/webhook_result.py` | 4 |  |
| 15 | `src/adcp/types/_generated.py` | 4 | GENERATED |
| 16 | `src/adcp/decisioning/_get_products_helpers.py` | 3 |  |
| 17 | `src/adcp/canonical_formats/narrowing.py` | 3 |  |
| 18 | `src/adcp/types/legacy.py` | 3 | GENERATED |
| 19 | `src/adcp/canonical_formats/format_options.py` | 3 |  |
| 20 | `src/adcp/types/capabilities.py` | 2 | GENERATED |
| 21 | `src/adcp/canonical_formats/v1_to_v2.py` | 2 |  |
| 22 | `src/adcp/types/seller.py` | 2 | GENERATED |
| 23 | `src/adcp/types/buyer.py` | 2 | GENERATED |
| 24 | `src/adcp/types/aliases.py` | 2 | GENERATED |
| 25 | `src/adcp/types/_adapter.py` | 2 | GENERATED |
| 26 | `src/adcp/types/domains/brand_discovery.py` | 2 | GENERATED |
| 27 | `src/adcp/types/domains/__init__.py` | 1 |  |
| 28 | `src/adcp/utils/format_assets.py` | 1 |  |
| 29 | `src/adcp/identifiers.py` | 1 |  |
| 30 | `src/adcp/signing/autosign.py` | 1 |  |
| 31 | `src/adcp/signing/client.py` | 1 |  |
| 32 | `src/adcp/feed_mirror.py` | 1 |  |
| 33 | `src/adcp/decisioning/refine.py` | 1 |  |
| 34 | `src/adcp/canonical_formats/advisory.py` | 1 |  |
| 35 | `src/adcp/property_lists.py` | 1 |  |
| 36 | `src/adcp/signing/errors.py` | 1 |  |
| 37 | `src/adcp/capabilities.py` | 1 |  |
| 38 | `src/adcp/signing/ip_pinned_transport.py` | 1 |  |
| 39 | `src/adcp/canonical_formats/v2_to_v1.py` | 1 |  |
| 40 | `src/adcp/server/governance.py` | 1 |  |
| 41 | `src/adcp/webhook_sender.py` | 1 |  |

**The mass is in generated code and in one hand-written file.** `legacy_names.py` (110,
`survey/emit_legacy_names.py`), `client.py` (86, hand-written but 86 of them the mirror
decision) and `types/__init__.py` (75, `codegen/facade.py`) are **271 of 436 — 62 %** in three
files, and two of the three are emitter output. **So the partition is the deliverable**, as the
brief anticipated: the named emitter sites are

| generated file | producer | errors |
|---|---|---|
| `src/adcp/types/legacy_names.py` | `survey/emit_legacy_names.py` | 110 |
| `src/adcp/types/__init__.py` | `codegen/facade.py` (text at `:972`, written by `codegen/__main__.py`) | 75 |
| `legacy.py`, `aliases.py`, `_adapter.py`, `_generated.py`, `buyer.py`, `seller.py`, `capabilities.py`, `domains/brand_discovery.py` | `survey/adapter_surface.py` | 19 |

## What was fixed: 4, and only what is mechanical and in scope

436 → **432**, 42 → **41 files**. In-scope errors 14 → 9. The four are the mirror decision at
the four sites under `src/adcp/decisioning/`, each a `# type: ignore[import-not-found]` with
the decision cited in a comment beside it:
`_get_products_helpers.py:40-41`, `property_list.py:390`, `property_list.py:426`.

**Nothing else was touched, and two groups were deliberately left:**

* **`ReportingControlTotal` has no attribute `name`/`unit`** (5, `reporting/adjustment_evidence.py:236,405,441`).
  `ReportingControlTotal.model_fields` is **empty** — `core/reporting-control-total.json#` is a
  `oneOf` with no top-level `properties`, so the class is a **union parent** carrying
  `BranchDispatchMixin`, and the branches `IntegerReportingControlTotal` /
  `DecimalReportingControlTotal` are what hold `name`, `unit`, `value`, `value_type`. **Runtime
  is correct** — the field holds branch instances — and mypy is correct about the static parent
  type. The repair is narrowing to the branch union, which is a judgement about which branches a
  caller admits, not a mechanical edit.
* **`_FieldSelection` is not valid as a type** (3, `_get_products_helpers.py:111,123,135`). The
  alias is a runtime `|` of three enums assigned to a plain variable; making it a `TypeAlias`
  changes what the annotation means at runtime. Local but not mechanical.

## A fifth instance of the one pattern, and it cost two wrong partitions

The four errors in `survey/enum_widening.py` were one pattern — *a control that is not quite
the thing under test.* This instrument made it a fifth and a sixth before it was right.

**Fifth: the provenance marker set.** `src/adcp/types/__init__.py` is written from
`codegen/facade.py`, and its own header opens *"The generated types."* — matching none of the
seven markers (`GENERATED by`, `DO NOT EDIT`, …). So the first partition called **the single
largest generated file HAND-WRITTEN**, and with 75 errors on it that was the largest
misattribution in the table: `HAND-WRITTEN 195 / GENERATED 129` instead of `120 / 204`.

**Sixth: the scan that replaced it was worse.** Scanning `codegen/` and `survey/` for path
literals attributed `src/adcp/types/_base.py` to `codegen/store.py` — because
`store.py:94` reads `_PACKAGE_INPUTS = ("src/adcp/types/_base.py", …)`, the compiler's cache-key
**inputs**, the exact opposite of its output. **Mentioning a path is not writing it.** A
write-call scan does not fix it either: `codegen/facade.py` contains no `write_text` at all,
because it builds the text and `codegen/__main__.py` writes it.

So provenance is now **two sources with the answer saying which fired** — the header marker, and
a small DECLARED table carrying the citation for a generated file whose header is silent. The
row reads `DECLARED, header states no marker -- codegen/facade.py:1 …`, which makes the absent
marker visible instead of inferred. **The emitter-side repair is for the producer to write the
marker**, after which the header scan alone would answer and the declared table can shrink.

## Gates

* `./check` → `1059 emitted / 0 refused / 1059 accounted`, `822 facts in 242 documents` — trunk's, unchanged
* `tests/test_instrument_map_is_current.py` → **66 passed**, map regenerated to **139 rows** (`type_errors` placed in the decision-state group)
* `mypy --strict tests/type_checks/` → **95 errors in 15 files**, unchanged
* `mypy src/adcp/` → **436 → 432 in 41 files**
* run through `scripts/worktree_env.sh` with no `PYTHONPATH` or `MYPYPATH` set; the interpreter is recorded in the artifact beside the counts, because `[tool.mypy]` has no `mypy_path` and a careless run measures the main checkout
