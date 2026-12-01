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

## Clearing the 111 at the mirror: 432 → 316, and the checker sees MORE, not less

**The mechanism is a `.pyi` stub surface beside the mirror, and both options the brief
offered are refused by the mirror's own construction.**

| offered | why it does not fit |
|---|---|
| a static `domains/**/__init__.py` surface | `PathFinder` would find real `.py` files **first** and execute the private module a second time under the mirror name. The mirror's own header states the consequence: *"minting a second class for every node of the document … and an `isinstance` that is false against the class the runtime validates into"*. The finder sits at the head of `sys.meta_path` precisely to prevent this; a static surface reintroduces it. |
| one cited `# type: ignore` per site | 111 of them is an allowlist, and it declares nothing a reader can check. |

And a third option, tested and **rejected**: a single `[[tool.mypy.overrides]]` with
`ignore_missing_imports` for `module = "adcp.types.domains.*"`. It is one list-free
declaration and it takes 432 → **329**, but `reveal_type` shows what it costs:

```
through the mirror path   Revealed type is "Any"
through the _schemas path Revealed type is "def (*, account_id: str, name: str, ...) -> Account"
```

That is **silencing**: it removes type checking from 103 import sites rather than declaring
anything. Reverted.

### Why a `.pyi` fits where the others do not — measured, both halves

* **The checker gets REAL types.** With the stub in place `reveal_type` through the mirror
  path is byte-identical to the `_schemas` path. A declaration, not `Any`.
* **The runtime does not move.** `.pyi` is not an importable suffix, so the stub is invisible
  to the import system: **97 of 97** mirror modules still satisfy
  `importlib.import_module(mirror) is importlib.import_module(private)`.
* **It cannot disagree.** The stub body is `from adcp.types._schemas.<rest> import *` plus the
  names `__all__` omits. If the counterpart stops existing, **that line fails and mypy says
  so** — loudly, not silently.

110 files: 97 module stubs and 13 package stubs, over the modules the shipped package
actually imports (all 97 confirmed to have a `_schemas` counterpart).

### The transitions

```
by origin                   before      after
  A DECISION ALREADY TAKEN     112  ->      1     <- the 111 cleared
  GENERATED                    204  ->    204
  HAND-WRITTEN                 120  ->    111

by cause
  decision:the-domains-...     111  ->      0
  no-implicit-reexport         162  ->    162
  hand-written:attr-defined     58  ->     61
  total                        432  ->    316
```

The one `A DECISION ALREADY TAKEN` left is `decision:the-python-3.10-floor`.

### What a checker can now see that it could not before

This is the part that is not a count. mypy previously stopped at *"cannot find module"* and
never looked at the names. With the module resolved it reports real ones:

* **`tests/type_checks/domain_variants.py:22-24` imports three names that RAISE at runtime.**
  `from adcp.types.domains.core import DomainBreakdown` →
  `ImportError: cannot import name 'DomainBreakdown' from 'adcp.types._schemas.core'`.
  `adcp.types._schemas.core` binds **zero** public names. This is why
  `mypy --strict tests/type_checks/` went **95 → 96**: two `import-not-found` became three
  `attr-defined`, and all three are TRUE. `tests/type_checks/**` is another lane's, so it is
  reported and not touched.
* A further 25 `attr-defined` surfaced and were **FALSE** — the first stub set was star-only,
  and `import *` honours `__all__`, which the `_schemas` modules define *omitting* names
  consumers import (`AccountReference1`, `AdcpVersionEnvelope`, `McpWebhookPayload`,
  `RequestSigning`, `Assets`). All five exist at runtime. Fixed by naming them explicitly.

### The gate, and it reddens in both directions

`tests_emit/test_the_domain_surface.py` gains two clauses:

* `test_every_name_a_stub_advertises_is_a_name_the_runtime_binds` — **too wide** (a stub names
  something the runtime does not bind: type-checks an import that raises) and **too narrow**
  (the runtime binds a public name no stub advertises: a consumer is told it does not exist).
  Verified: adding `NoSuchName` → fails; deleting `AccountReference1` → fails; restored → passes.
* `test_a_stub_never_shadows_the_mirror_at_runtime` — the stub directories must not let
  `PathFinder` win over the mirror's finder. 97 of 97 identical.

The gate is what makes the 110 files self-policing rather than an allowlist: a document that
gains a public name reddens here instead of silently going unchecked.

### Four more instances of the one pattern, all in this pass

The brief's warning paid for itself four times. Each is *a control that is not quite the thing
under test*:

1. **The gate's own predicate.** `__module__ == private` asks where a name was *declared*, not
   whether the module *binds* it, so legitimately re-exported `__all__` entries read as "too
   wide" and the clause reddened on correct stubs. Split into `present` (binds — decides
   whether an import raises) and `surface` (declares + `__all__` — decides what a stub owes).
2. **Module objects.** A module has no `__module__`, so the declared-here predicate defaulted
   it to "declared" and the generator wrote submodule names into package stubs — and `present`
   held them only once something had imported them, so the same package answered differently
   depending on what ran first. Excluded from both sets.
3. **A conditional star line.** Emitting `from <private> import *` only when `__all__` was
   non-empty dropped every re-exported name from the modules defining none, taking the count
   from 316 back up to **409** (`ContextObject`, `Error`, `PropertyIdentifierTypes`). The star
   line is unconditional; the explicit names are what it misses.
4. **The parser read prose.** `advertised` split stub lines on `" as "` — and the header
   contains the phrase *"reported as missing"*, so the clause reported a stub advertising a
   name called `missing.` at every one of the 110 files. The input to a parser has to be the
   declarations, not the file. (Earlier in the same clause, taking the *first* segment of
   `" as "` named `"from"` as the offender — correct red, wrong symbol.)

### The index row

The mirror had **no row in `rebuild-plan.md` §2** — confirmed by grep over the index table.
One row added, citing the two gate clauses by name, because a decision nobody can find is a
decision that gets rediscovered as a bug, and this one had already been rediscovered as 111
of them.

### Gates

* `mypy --no-incremental src/adcp/` → **432 in 42 files → 316 in 32 files** (561 checked; the stubs add 110 files to the checked set)
* `mypy --strict tests/type_checks/` → **95 → 96**, and the +1 is three true errors replacing two `import-not-found`
* `tests_emit/test_the_domain_surface.py` → 3 failed / 4 passed; the 3 are **pre-existing**, verified by removing every change of this pass and re-running at trunk (same 3)
* `./check` → `1059 / 0 / 1059`, `822 facts in 242 documents` — unchanged
* `tests/test_instrument_map_is_current.py` → 66 passed, 139 rows, map untouched
* `adcp.__all__` **745 / 0 raise**, `adcp.types.__all__` **4,589 / 0 raise** — unchanged

### The surface gates are red on trunk, over a wider population than one file

**Re-measured on BOTH TREES over six files, because the one-file comparison above left no
artifact** — which is this document's own rule from two sections up. Artifacts:
`test-results/surface-gates-two-trees/{trunk,mine,verdict}.txt`.

| | failed | passed |
|---|---|---|
| **trunk** `0ba27a848`, every change of this pass stripped (0 `.pyi` under `domains/`) | **19** | 113 |
| **mine** `80b76ae93`, 110 `.pyi` applied | **19** | 115 |

```
failures only on mine  : 0
failures only on trunk : 0
identical on both      : 19
```

**So none of the 19 is mine, and my change fixes none of them** — expected, since they are
the restored-flat-surface and adapter-staleness subjects, not the mirror. The pass count
moves 113 → 115, which is exactly the two clauses this pass added: the whole delta is
accounted for and nothing is hidden inside it.

The six: `test_the_domain_surface`, `test_the_compat_mirror`, `test_the_flat_alias_surface`,
`test_the_restored_flat_surface`, `test_the_surface_exports_something`,
`test_the_adapter_table_is_not_stale`.

**AND TWO FIGURES THAT LOOKED LIKE ONE.** "91 of 91" is the MIRROR's measurement about
MODULES — *"all 91 have an exact counterpart under `adcp.types._schemas`"*, quoted from
`domains/__init__.py` and still accurate. It is **not** a pass count for
`test_the_domain_surface.py`, which has 7 clauses and of which 3 fail at trunk. The two were
read as one, and a standing "2 failed / 93 passed" for this population was wrong in both the
count and the file set. The failure COUNT of 19 reproduces exactly against an independent run
in the main checkout; that run's 135 passes against this tree's 113 is a 22-pass difference in
tree state, not in the failures, which is the half that decides attribution.

## Re-partitioned at 316: the mirror cause is gone entirely, and the repair is 1 error wide

**Transitions against the 432 partition** (`test-results/type-errors/transitions.txt`, both
logs re-partitioned by the same instrument so the two readings cannot differ):

```
errors 432 -> 316        files 41 -> 32

BY ORIGIN
  A DECISION ALREADY TAKEN   108 ->   1   -107
  GENERATED                  204 -> 204    +0
  HAND-WRITTEN               120 -> 111     -9

BY CAUSE
  decision:the-domains-compatibility-mirror  107 ->   0   -107   REMOVED ENTIRELY
  hand-written:redundant-cast                  3 ->   0     -3   REMOVED ENTIRELY
  hand-written:valid-type                      6 ->   1     -5   shrank
  hand-written:no-any-return                   7 ->   5     -2   shrank
  hand-written:unreachable                     3 ->   1     -2   shrank
  hand-written:attr-defined                   58 ->  61     +3   GREW
  no-implicit-reexport                       162 -> 162     +0
  every other cause                                       unchanged
```

**Two causes the stubs removed entirely**, and only one of them is the mirror. The 3
`redundant-cast` went with it: once `client.py`'s imports resolved, mypy could see that casts
it previously could not judge were redundant — so it stopped guessing, not stopped looking.
Four causes merely shrank, and they shrank for the same reason: a resolved module turns "I
cannot tell" into a definite answer, and some of those answers are "fine".

**And one cause GREW**, which is the half a count hides: `hand-written:attr-defined` 58 → 61.
The stubs resolved the modules, so mypy went on to check the NAMES and found three more real
ones. The shipped-package drop of 116 is therefore 107 declared + 3 removed + 9 net shrink
+ 3 newly visible — not 116 silenced.

`src/adcp/client.py` went from **86 errors to 1**, all 86 the mirror decision. It needed no
edit, which is what the brief asked me to check before touching it.

## The repair: ZERO applied, and why that is the honest answer

The brief named `hand-written:attr-defined` (58) and `type-arg` (16) as mine to repair. **101
of the 111 hand-written errors are in files outside this pass's write scope**
(`test-results/type-errors/handwritten-by-file.txt`):

```
inside scope : 10    reporting/adjustment_evidence.py 5, decisioning/_get_products_helpers.py 3,
                     decisioning/refine.py 1, client.py 1
outside it   : 101   types/_base.py 19, principal.py 19, reporting_inspection.py 12,
                     canonical_formats/projection.py 11, canonical_formats/pixel_tracker.py 10,
                     server/principal.py 7, types/projections.py 6, + 11 files with 1-3 each
```

Of the 10 in scope, 8 were already judged to stay (5 `ReportingControlTotal`, 3
`_FieldSelection`). **The 9th is the same judgement a third time**: `client.py:2605`
`"ProductFormatDeclaration" has no attribute "format_kind"` — measured,
`ProductFormatDeclaration.model_fields` holds 15 names and `format_kind` is not among them,
because `core/product-format-declaration.json#` is a 16-arm `oneOf` and the class is a UNION
PARENT; the branches (`ImageFormatDeclaration`, …) carry `format_kind` and `params`. Runtime
correct, mypy correct, narrowing is a decision with the owner. Stays.

### The 10th is not repairable at the call site, and chasing it found the cause of its family

`decisioning/refine.py:250` reads `GetProductsResponse(status="completed", …)` →
*incompatible type `"str"`; expected `"TaskStatus"`*. The obvious mechanical fix is the enum
member, and I made it. **It changed nothing: 316 → 316**, and the error moved to the new line
unchanged. `reveal_type` says why:

```
reveal_type(TaskStatus)            def (*_args, **_kwds) -> ...enums.task_status.TaskStatus
reveal_type(TaskStatus.COMPLETED)  str
```

**No value can satisfy that annotation, because mypy does not think any `TaskStatus` member is
a `TaskStatus`.** So the change was reverted rather than committed with a confident message —
an inert edit is the same family of failure as a silenced code.

**THE CAUSE, and it is a stale premise in the emitter.** The generated enums open with
`from enum import StrEnum` (468 of them), which is 3.11-only. `codegen/render.py:131` sets
`TARGET = PythonVersion.PY_311` and justifies it in its own comment:

> *"D2's `StrEnum` is 3.11, so `pyproject` raised `requires-python` and this would otherwise
> have stated a floor the project no longer has."*

**That premise is false at trunk.** `pyproject.toml:13` reads `requires-python = ">=3.10"`,
and the classifiers still list 3.10. So:

* `[tool.mypy] python_version = "3.10"` is **correct** — it matches `requires-python` — and it
  is what surfaces the problem. Raising it to 3.11 would make 316 fall and would be pure
  silencing, hiding a real incompatibility in shipped generated code. **`pyproject.toml` was
  therefore not touched.**
* `src/adcp/types/_str_enum.py` already exists for exactly this, docstring *"Python-version-
  compatible StrEnum export for generated schema enums"*, guarded on
  `sys.version_info >= (3, 11)`. **Zero generated modules import it; 468 import `enum`
  directly.** It was written for this population and nothing uses it.

So the named emitter site is **`codegen/render.py:131`** (`TARGET`) together with whatever
writes the enum import, and the repair is for the emitter to emit
`from adcp.types._str_enum import StrEnum`. Out of scope here, and it is one change that would
make generated enums enums to the checker at every consumer at once.

### Gates

* `mypy --no-incremental src/adcp/` → **316 in 32 files**, before and after: no repair applied
* `mypy --strict tests/type_checks/` → **96 in 15 files**; the brief's 95 is one pass stale — the +1 is last pass's three true errors replacing two `import-not-found`, and 96 is trunk `a95e1acdb`'s own figure (this tree is clean against it)
* `./check` → `1059 / 0 / 1059`, `822 facts in 242 documents` — unchanged
* `tests/test_instrument_map_is_current.py` → 66 passed, 139 rows
