# The 105 `[call-arg]` errors are ONE line in `_base.py`, not 105 fixture defects

**APPLIED. 105 → 10, and the one line is a `dataclass_transform` decorator on
`_Dispatching`.** "WHAT LANDED" at the end of this file is the result and the gates; the
classification above is kept as it was taken, because two of its readings were wrong before
they were right and the record of that is the point. Two things it predicted held: the
decorator does NOT close the 4 dispatching errors, and (b) was and remains **0**.

## THE THREE COUNTS ASKED FOR

| | | |
|---|---|---|
| **(a)** a fixture constructing a union PARENT with a branch's fields | **2** | both in `type_validation_helpers.py`, and the repair is not the one the category assumes |
| **(b)** a field arriving from an IMPORT-TIME PATCHER | **0** | not one row. `_ergonomic`, `_forward_compat`, `canonical_creative` and `aliases` explain none of the 105 |
| **(c)** anything else | **103** | **and it is not a residue: 99 of them are ONE cause** |

(c) by sub-reason, which is where the finding is:

| sub-reason | rows |
|---|---|
| no constructor is synthesised at all | **99** |
| union parent, but the metaclass DISPATCHES, so the fixture is right at runtime | 4 |

`test-results/type-checks/classification.{json,md}` is the per-error table;
`test-results/type-checks/classify_call_arg.py` is the instrument.

## THE CAUSE: `metaclass=_Dispatching` LOSES PYDANTIC'S `dataclass_transform`

Pydantic v2 gives type checkers a synthesised `__init__` by decorating its metaclass with
`dataclass_transform`. **mypy does not carry that spec through a SUBCLASS of that
metaclass**, and `src/adcp/types/_base.py:2222` declares

```python
class AdCPBaseModel(SchemaBound, _UpstreamBaseModel, metaclass=_Dispatching):   # _Dispatching(ModelMetaclass)
```

so no emitted class gets a synthesised constructor. What they inherit instead is
`SchemaBound`'s — and `SchemaBound` declares only `ClassVar`s, so the transform that DOES
reach it synthesises a constructor with **no parameters**. Every keyword at every call site
is therefore "unexpected", whatever the keyword is.

Asked of mypy rather than inferred (`reveal_type`, `test-results/type-checks/probe*.py`):

| probed class | mypy's constructor |
|---|---|
| `class Plain(BaseModel): a: int` | `def (*, a: int)` |
| `class Derived(AdCPBaseModel): a: int` | **`def ()`** |
| `SchemaBound` | **`def ()`** |
| `Duration.__init__` | `def (self: adcp.types._base.SchemaBound)` |
| every one of the 28 classes in the population | **`def ()`** |

And isolated from this repo in four lines — the metaclass is the whole of it:

| probe | mypy's constructor |
|---|---|
| `class M(BaseModel, metaclass=ModelMetaclass): a: int` | `def (*, a: int)` |
| `class M(BaseModel, metaclass=Sub(ModelMetaclass)): a: int` | `def (**data: Any)` — spec lost |
| `class M(SchemaBound): a: int` — no custom metaclass | `def (*, a: int)` |

**THE REPAIR IS ONE DECORATOR AND IT IS MEASURED, NOT PROPOSED.** Applying
`@dataclass_transform(kw_only_default=True, field_specifiers=(Field, PrivateAttr))` to a
`ModelMetaclass` subclass restores synthesis:

    class Bare(ModelMetaclass)       -> def (**data: Any)
    @dataclass_transform(...)
    class Decorated(ModelMetaclass)  -> def (*, a: int)

It belongs on `_Dispatching`. **It is in `src/` and this lane may not write there**, so it
is reported and not done. Expected effect: the 105 fall to the handful that are about an
actual field — the 2 of (a), plus whatever a real constructor then disagrees with, which
cannot be predicted from here and must be re-measured after the decorator lands.

## WHAT (b) WOULD HAVE BEEN, AND WHY IT IS ZERO

Every one of the 105 fields is declared in a class body along the MRO of the class it was
passed to — read from source by AST, per row, in the artifact. Not one of them arrives after
class creation, so the import-time patchers are not implicated and there is no stub,
Protocol or exemption to design for them. **The DX question the category was reaching for is
real, but it is a different one**, below.

## THE SECOND FINDING, WHICH IS THE DX DECISION

`_Dispatching.__call__` makes `Base(**data)` return the BRANCH. Measured:

    Format(format_kind="image", params={})                         -> ImageFormatDeclaration
    AuthorizedAgents(authorization_type="property_ids", ...)       -> PropertyIds

That is CLAUDE.md's union contract working at runtime, and **no static reader can describe
it**: mypy types the call as returning the base. So `authorized_agents_variants.py` is
correct at runtime and its next lines still fail — `"AuthorizedAgentsItem" has no attribute
"authorization_type"` — which is 19 of the file's `[attr-defined]` errors rather than any of
the 105. Even with the decorator above, those remain. Whether the dispatch should be
expressed to a type checker (overloads, a typed `__new__`, a stub) is the owner's call.

## THE 2 THAT ARE GENUINELY (a), AND THEIR SHARPER DEFECT

`tests/type_checks/type_validation_helpers.py:36`

```python
class StrictFormat(Format):              # Format IS the union parent
    format_kind: CanonicalFormatKindStr
strict = StrictFormat(format_kind="image", params={})
```

A fixture-local SUBCLASS of a union parent never dispatches — `_dispatching()` reads
`cls.__dict__.get("_branch_models")` and the hook fills that only on the base it assembled.
Measured with a resolvable annotation: the construction SUCCEEDS, returns a `StrictFormat`,
and **`params` is dropped silently** (`Format` carries `extra="ignore"`, and `params` is a
field of no class in that MRO). So the category's own sentence — "the runtime refuses it
too" — is NOT what the runtime does, and `extra` is the column that decides it.

**And the fixture's real defect is upstream of its constructor**: three of the four names it
imports do not exist on `adcp.types` for either reader, which is why its `assert_type` lines
read `Any`. `CanonicalFormatKindStr` is the worst of them — it is declared in
`src/adcp/types/_adapter.py`, it is NOT in `adcp.types.__all__`, and at runtime
`from adcp.types import CanonicalFormatKindStr` raises `AttributeError`. That is CLAUDE.md's
own gate — "does any live `__all__` name a word that raises" — reached from the other side:
a word that resolves for neither reader and is imported by a graded fixture anyway.

## HOW IT WAS MEASURED, AND THE TWO WRONG ANSWERS ON THE WAY

`MYPYPATH` forced to this worktree, verified by reading back the path mypy resolved rather
than trusting the variable: `/srv/ws/wt-catalogue/src/adcp/__init__.py`. Forcing it also
makes mypy follow `src/adcp` as first-party, so the run reports 2,335 errors over 657 files;
**the fixture population is the 181 lines beginning `tests/type_checks/`** (105 `call-arg`,
22 `assert-type`, 19 `attr-defined`, 7 `list-item`, 7 `assignment`, 5 `type-arg`,
5 `arg-type`, 4 `import-not-found`, 3 `no-any-return`, 2 `valid-type`, 2 `operator`), which
matches the brief's distribution exactly.

Two readings were wrong before they were right, and both are in the instrument's docstring
so the next reader does not repeat them:

1. **"mypy's fields are the annotations along the MRO"** — true of pydantic in general,
   false here, and it put **99 of 105** into "mypy resolves a different class than the
   runtime does". `reveal_type` had never been asked. A classification whose residue is 94 %
   is a defect in the classifier.
2. **`extra` read as the runtime's verdict** — it put all 6 union-parent rows at "the
   runtime drops or refuses it". `_Dispatching.__call__` intercepts `Base(**data)` before
   `extra` is consulted, so 4 of the 6 are correct constructions returning the right branch.
   The column that decides is `_dispatching()`, and it must be read on the class the fixture
   CALLS, not on its base.

---

## WHAT LANDED: ONE DECORATOR, AND 95 OF THE 105 WENT

`@dataclass_transform(kw_only_default=True, field_specifiers=(Field, PrivateAttr, NoInitField))`
on `_Dispatching`, mirroring pydantic's spec on `ModelMetaclass` exactly — including
`NoInitField`, whose omission would reintroduce `adcp-client-python-82m.53` (BaseModel
declares `__pydantic_extra__` as `NoInitField(init=False)`; a spec that does not name that
specifier puts the dunder back into the synthesised `__init__`). Imported under
`TYPE_CHECKING` and bound to `object()` at runtime, which is pydantic's own pattern at
`_internal/_model_construction.py:39-47`, and from `typing_extensions` because
`dataclass_transform` is 3.11+ in the stdlib and this package supports 3.10.

**MYPYPATH FORCED to this worktree, per category, and the total is the gate:**

| category | before | after the decorator | after the (a) repair |
|---|---|---|---|
| **call-arg** | **105** | **11** | **10** |
| arg-type | 5 | 22 | 22 |
| assert-type | 22 | 22 | 22 |
| attr-defined | 19 | 19 | 19 |
| list-item | 7 | 7 | 7 |
| assignment | 7 | 7 | 7 |
| type-arg | 5 | 5 | 5 |
| import-not-found | 4 | 4 | 4 |
| no-any-return | 3 | 3 | 3 |
| valid-type | 2 | 2 | 2 |
| operator | 2 | 2 | 2 |
| **total** | **181** | **104** | **103** |

**"99 go and nothing else moves" is not what happened, and the difference is the point.**
95 of the 105 went. 17 `arg-type` ARRIVED, and every one of them is the next layer of the
same thing: a constructor that exists can finally have its VALUES checked. All 17 are one
shape — the field's declared type is a wrapper and the fixture passes the plain value:

    status="completed"          str      -> expected TaskStatus
    url=AnyUrl(...)             AnyUrl   -> expected WireAnyUrl
    confirmed_at=datetime(...)  datetime -> expected WireDatetime | None

Whether the public constructor should demand `WireAnyUrl`/`WireDatetime`/`TaskStatus` where
an adopter would naturally pass `AnyUrl`/`datetime`/`"completed"` is a DX question and is
not repaired here.

**And 6 `Missing named argument` arrived for the same reason** — `status` at five sites,
`type` at one. Before, no constructor existed, so no argument could be missing; the before
run has **0** such lines. These are genuine fixture defects of the opposite sign, and one of
the fixtures already says so in a comment: *"`status` is required by
`core/protocol-envelope.json`, which this document composes via allOf"*.

### THE ANSWER TO "DOES THE DECORATOR CLOSE THE 4 DISPATCHING ONES": NO

Measured, not predicted. The 4 survive verbatim as
`Unexpected keyword argument "…" for "AuthorizedAgentsItem"`, and they are now CORRECT: the
union parent genuinely declares none of those fields, so a real constructor must refuse
them. `_Dispatching.__call__` returning the branch is invisible to a checker and no
decorator can express it, so **these need their own answer** — a typed `__new__`, overloads,
or a stub — which is the owner's design choice and not a fixture repair.

The 10 survivors, therefore: **4** the dispatch gap above, **6** newly visible missing
required arguments.

### (a), REPAIRED: THE BRANCH AND NOT THE PARENT

`tests/type_checks/type_validation_helpers.py` read `class StrictFormat(Format)`, and
`Format` is `ProductFormatDeclaration` — the union parent. Measured both shapes:

    class OnTheParent(Format):           model_validate({...}) -> params is a field? False
    class OnTheBranch(ImageFormatDeclaration):                 -> params is a field? True

So the parent subclass produced a format declaration with no `params` at all, silently.
Repaired to subclass `ImageFormatDeclaration`, and the construction now goes through
`model_validate` because `params` is a MODEL on the branch and `{}` is a payload. The
`params` error is gone and that file gained nothing.

**Its 4 `attr-defined` errors are NOT repaired and are a MAPPING question, not a fixture
one.** `CanonicalFormatKindStr`, `VendorPricingOptionUnion`, `require_canonical_format_kind`
and `validate_union` are all declared in `src/adcp/types/_adapter.py` and none binds on
`adcp.types` for either reader. CLAUDE.md §"a name that existed before is a mapping
question" gives the four answers, and inventing one in a fixture is not among them.

### THE GATES

1. **Emission.** `./check` → `emitted 1059 / refused 0; accounted 1059`, 822 facts in 242
   documents, unchanged; `test_the_committed_tree_is_what_a_fresh_run_emits` GREEN.
2. **Type checks.** The table above, `MYPYPATH` forced.
3. **The runtime is unchanged, measured and not argued** —
   `test-results/type-checks/runtime_snapshot.py` over all of `adcp.types.__all__` before and
   after: **3,471 models, field-sets digest `43d5f4c1c6fb0051`, field-shapes digest
   `77224a98731db197`** (every `model_fields` key set, every `is_required()`, every alias,
   every `extra`, every `_dispatching()`), and the three sampled constructions — all
   UNCHANGED, 0 models moved. `Format(format_kind='image', params={})` is still an
   `ImageFormatDeclaration` and `AuthorizedAgents(...)` still a `PropertyIds`.
4. **Import peak RSS**, the same probe `tests/test_import_memory.py` uses, before and after:
   `adcp.client` 203, `adcp.server` 223, `adcp.server.test_controller` 223,
   `adcp.decisioning` 231, `adcp.compat.versions` 127 MiB — identical to the MiB on both
   halves, against a 320 MiB budget. No `model_rebuild(force=True)` is added and no
   `model_fields` is edited, so #1694's rule is untouched.

### TWO GATE HAZARDS FOUND WHILE MEASURING, both the sibling-worktree problem

* **`make test-type-checks` in a worktree cannot see a `src/` change.** `[tool.mypy]` sets no
  `mypy_path`, so `adcp` resolves through the venv's editable `.pth` to
  `/srv/ws/adcp-client-python/src` — verified by reading the path mypy loaded:
  `/srv/ws/adcp-client-python/src/adcp/types/_base.py`. Unforced, the run reports **179
  errors with 103 still `call-arg`**; forced, **103 with 10**. The 179 is the neighbouring
  checkout's `_base.py` graded against this worktree's fixtures. CI installs the repo under
  test so it will see the decorator, but no local run will without `MYPYPATH`.
* **`tests/test_import_memory.py::[adcp.types.compat]` fails on trunk and measures the wrong
  tree.** `adcp.types.compat` exists in NEITHER checkout, so the parametrization names a
  module that is gone. And the probe runs `python -I`, which ignores `PYTHONPATH`, so all six
  cases resolve `adcp` from `/srv/ws/adcp-client-python/src` — the figures in gate 4 above
  were taken with `sys.path` inserted explicitly, which is the only way to measure this
  worktree. Both are outside this lane's write scope and are reported, not fixed.

---

## THE DISPATCHING PARENT, RULED AND REPAIRED — AND A SURFACE DEFECT UNDER IT

**The owner, 2026-11-23:** *"this is correct behavior and the parent should not be
constructible. The way to do it, you just do the model validate. Pass the payload, it returns
you the right branch and you're done."*

So the 4 `call-arg` errors on `AuthorizedAgentsItem` were correct and the fixture was wrong.
Repaired to `model_validate` plus an `isinstance` narrowing, which is three of CLAUDE.md's
four union obligations in two lines:

| | before | after |
|---|---|---|
| `tests/type_checks` total | 103 | **95** |
| `authorized_agents_variants.py` | 18 | **10** |
| `call-arg` | 10 | 6 |
| `attr-defined` | 19 | 17 |
| `assert-type` | 22 | 20 |

**Eight closed for a four-error repair, and nothing new exposed.** The narrowing fixes the
READS as well as the construction: `bare.authorization_type` and `bare.property_ids` stop
being `attr-defined` errors and their two `assert_type` assertions start holding. Verified at
runtime — the parent returns `PropertyIds`, `isinstance` holds against the branch and the
parent, and the fields arrive.

### THE 7 `list-item` ERRORS ARE NOT REPAIRED, BECAUSE THE FIXTURE IS RIGHT

`agents: list[AuthorizedAgent]` filled with the six branches is refused, and the reason is not
in the fixture: **`adcp.types.AuthorizedAgent` is not the union parent.** It resolves to
`adcp.types.registry.AuthorizedAgent` — generated from `schemas/registry-openapi.yaml`, two
fields, no subclasses — so no branch of the adagents union is assignable to it. The adapter
table carries both bindings and they disagree:

```
adcp.types.aliases.AuthorizedAgent   BOUND (asserted)      _schemas.adagents.AuthorizedAgentsItem
adcp.types.AuthorizedAgent           BOUND-WITHOUT-A-KEY   adcp.types.registry.AuthorizedAgent
adcp.types.seller.AuthorizedAgent    NO-DOCUMENT-NO-SUBJECT
```

The alias layer's row is **ASSERTED** and names the union base at
`adagents.json#/oneOf/1/properties/authorized_agents/items`. The flat row's own note says *"no
key of this instrument reaches it and the tree binds it to `adcp.types.registry.AuthorizedAgent`
today, so the binding is kept"* — **the circular verdict CLAUDE.md calls a deferred failure,
and here it has already produced the consequence rather than waiting for a regeneration.**

Editing the fixture to say `list[AuthorizedAgents]` would make it pass and would hide that.
It is the same trap the owner named for the enum widening — the plain reading is correct and
the defect is upstream of the fixture — so it is filed (`adcp-client-python-eld1`) rather
than fixed. The question is §4's mapping question and not a rename: does upstream's published
`AuthorizedAgent` mean the adagents union element or the registry type? The alias layer
asserts the former; one of the two bindings is wrong either way.
