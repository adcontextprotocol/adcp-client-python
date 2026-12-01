# `adcp.types.compat` is the second dead layer, and 14 emit failures are behind it

**MEASURED on 2026-11-24 at trunk `7c29c2e75`**, by grouping the emit suite's 298 failures
on their pytest `E`-line rather than on the subject names. The result: **two
`ModuleNotFoundError` clusters are the two largest single causes after the bundle fixture**,
and both name a module deleted in one commit.

| n | cause |
|---|---|
| 30 | `BuildFailure: the bundle at /srv/ws/.adcp-scratch/...pytest-of...` — a fixture path |
| 17 | `AssertionError: N bookkeeping failures:` |
| **14** | **`ModuleNotFoundError: No module named 'adcp.types.compat'`** |
| **10** | **`ModuleNotFoundError: No module named 'adcp.types._restored'`** |
| 8 | `core/creative-representation.json#/allOf/N/oneOf/N: []` |
| 4 | `bundle N.N portable documents: empty set of nodes` |

`_restored`'s 10 are already retired with the layer and its gate. **The 14 are the same
shape and are not.** `ea2a58cf1` is one commit — *"remove(types): compat.py and
_restored.py, the last two un-deleted producers"* — so both modules went at once and only
one of the two layers was taken out of the facade.

## Why nothing raised for sixteen days

`codegen/facade.py` lists `adcp.types.compat` in `LAYERS`, and the generated facade carries
a **shim** for it: catch the `ModuleNotFoundError`, return an empty module with an empty
`__all__` and an empty `__adcp_flat_only__`. So `adcp.types.__all__` stays at 4,589 names
with 0 raising, and the only symptom is a consult that cannot answer. That is exactly how
`_restored` survived, and the shim's own comment says what it is for.

## Which tests, and why this is not a one-line removal

| n | file | what it grades |
|---|---|---|
| 9 | `tests_emit/test_the_wheel_is_the_artifact.py` | reading 8: the wheel builds, installs clean, and every exported name imports from it |
| 5 | `tests_emit/test_the_alias_layer_is_names.py` | reading 10: an alias is a NAME and never a second type — `is` and `isinstance`, plus an arithmetic over declarations |
| 2 | `tests_emit/test_the_restored_flat_surface.py` | already deleted with the `_restored` layer |
| 1 | `tests_emit/test_the_resolving_spellings.py` | |
| 1 | `tests_emit/test_the_flat_alias_surface.py` | |

**Both subjects are LIVE even though the module is not.** The alias layer a consumer reaches
today is `aliases.py`, `_adapter.py` and `legacy_names.py`; "an alias is a name and never a
second type" is still the rule, and the wheel is still the artifact. So unlike
`test_the_restored_flat_surface.py` — whose subject, authority column and protected word
were all gone — these clauses must be REPOINTED and not retired.

## And the facade names `compat` in three places, not one

Removing the `LAYERS` row alone leaves the shim and the `_SUBMODULES` entry, so the facade
still consults the module: `adcp.types.compat` survives in the regenerated
`src/adcp/types/__init__.py` after the row is gone. That was tried, measured and REVERTED
rather than landed, because a layer removed from one of three references is the inert change
this repository keeps paying for. The removal is one coherent change — the row, the
`_SUBMODULES` entry, the shim, and the module's prose — plus the five test files repointed at
the live alias modules.
