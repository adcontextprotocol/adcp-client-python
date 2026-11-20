# Every file that restates a public name, and whether a clause reaches it

Three layers of derived surface have been found so far, each only when something downstream
broke: the declarations, then the public-API snapshot, then `compat.py` at 7 commits behind
with three dead imports. This is the list that stops it being one layer at a time.

**The evidence that the list is the right artefact.** A regeneration moved public names,
`tests_emit/test_the_tree_imports.py` stayed green throughout because the modules still
IMPORTED, and what broke was what they EXPORT. Sixty-four failures and three dead modules
later, nothing in the gate had reddened.

## The population, and why 367 is the wrong number

4,341 public names are owned by the emitted tree. **367 tracked files mention five or more of
them**, and that is not the population: 164 are ordinary source and 157 are tests that merely
USE a name. A derived artefact is a file that RESTATES the surface as data — a list, a table, a
map — so moving a name silently falsifies it.

Measured by the file's own banner and location, not by name count:

| kind | files | what produces it |
|---|---|---|
| generated restatements under `src/adcp/types/` | 13 | the compiler, `codegen/facade.py`, or `survey/adapter_surface.py` |
| fixtures recording the surface | 2 | `scripts/regenerate_public_api_snapshot.py`, by hand |
| the facade and `_surface/` tree | 26 | `codegen/facade.py` and the compiler |
| `survey/` tables | 25 | the `survey/` instruments |

## The 13 generated restatements, with lag and coverage

`lag` is commits touching `src/adcp/types/_schemas` or `_generated.py` since the file was last
written. A non-zero lag means the file describes a surface that has moved.

| file | lag | produced by | clause | reddens if a name moves? |
|---|---|---|---|---|
| `src/adcp/types/compat.py` | **41** | `survey/alias_surface.py` | 6 | yes, bound 7 |
| `src/adcp/types/envelopes.py` | **38** | compiler | **none** | **no** |
| `src/adcp/types/buyer.py` | **35** | `survey/adapter_surface.py` | **none** | **no** |
| `src/adcp/types/capabilities.py` | **32** | compiler | **none** | **no** |
| `src/adcp/types/registry.py` | **32** | compiler | **none** | **no** |
| `src/adcp/types/legacy_names.py` | **22** | `survey/adapter_surface.py` | **none** | **no** |
| `src/adcp/types/legacy.py` | 5 | `survey/adapter_surface.py` | **none** | **no** |
| `src/adcp/types/_adapter.py` | 5 | `survey/adapter_surface.py` | 3 (as an input) | partly |
| `src/adcp/types/constraints.py` | 4 | compiler | **none** | **no** |
| `src/adcp/types/aliases.py` | 3 | `survey/alias_surface.py` | **none** | **no** |
| `src/adcp/types/_generated.py` | 2 | compiler | 3, 6 (as an input) | partly |
| `src/adcp/types/guards.py` | 2 | compiler | **none** | **no** |
| `src/adcp/reporting/ledger/store.py` | 24 | generator | **none** | **no** |

**TEN OF THE THIRTEEN HAVE NO CLAUSE.** `envelopes.py`, `buyer.py`, `capabilities.py`,
`registry.py` and `legacy_names.py` are each more than twenty commits behind the emission they
restate, and nothing would redden if a name moved in them. Those five are the next `compat.py`,
and `buyer.py` is already failing — it carries the stale `BrandIdentity` refusal that
`test_the_refusal_table_and_the_public_surface_agree` reports.

## The 2 fixtures

| file | lag | produced by | clause | reddens? |
|---|---|---|---|---|
| `tests/fixtures/public_api_snapshot.json` | **43** | `scripts/regenerate_public_api_snapshot.py` | 6 | yes, bound 40 |
| `tests/fixtures/public_api_declarations.json` | 2 | by hand | 5, 6 | yes, bound 0 |

The snapshot is 43 commits behind and its bound is 40, so clause 6 is one commit from
reddening on it. **It may not be regenerated to clear that** — the owner, 2026-11-19: the
snapshot is a CHECK, never an input.

## The facade and `_surface/` tree: 26 files, one clause, and it is the strongest

`src/adcp/types/__init__.py` and the 25 `_surface/` modules are written by
`codegen/facade.py`. They are the best-covered layer in the repository, by
`tests/test_one_name_one_module.py::test_the_committed_table_is_what_a_fresh_derivation_says`
— which does not compare a recorded figure but RE-DERIVES and demands equality. That clause
found two routed words a renumber had shifted (`BuildCreativeResponse2` and `3`), which no
reading would have caught.

**That is the shape every other layer should take.** A clause that re-derives cannot go stale;
a clause that compares against a committed figure goes stale with the figure.

## The 25 `survey/` tables

Lags from 2 to 41. `adapter-surface-9.6.1.tsv` is clause 1–4's subject and is at lag 2. The
other 24 — `alias-surface-9.6.1.tsv` at 41, `judgment-9.6.1.tsv` at 41,
`name-table-9.6.1.json`, `name-decisions-9.6.1.json` and the rest — have **no clause**, and
`survey/` is another lane's, so a clause here would report work this lane cannot do. They are
listed so the count is honest, not because a bound belongs on them today.

## What the answer is

**Sixty-six derived artefacts; clauses reach eight of them.** 13 generated + 2 fixtures + 26
facade/surface + 25 survey tables. Covered: the facade tree by re-derivation, the two
fixtures, `_adapter.py` and `_generated.py` as inputs, `compat.py` and the adapter table.

**The ten uncovered generated files are the actionable half**, and five of them are more than
twenty commits stale right now. The cheapest next clause is not another staleness bound — it is
a re-derivation equality for each generated file whose generator can be run, the way the facade
clause works. `envelopes.py`, `capabilities.py`, `registry.py`, `constraints.py` and
`guards.py` come from the compiler and can be re-derived; `buyer.py`, `legacy.py`,
`legacy_names.py`, `aliases.py` and `compat.py` come from `survey/`, so they need that lane.
