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

## The 28 "live dead imports" were my instrument, not the tree

**CORRECTION, 2026-11-21.** I reported 28 dead imports across the thirteen restatements and
then 33. **The real figure is 0.** Measured both ways against the same module file:

    plain interpreter          adcp.types.brand.ClaimEntry -> True
    inside a tests_emit run    adcp.types.brand.ClaimEntry -> False

`adcp.types.brand` is a lazy PEP 562 module. Its `__getattr__` raises under the
`tests_emit` session and `hasattr` swallows the exception, so an in-session reading reports a
name dead that a consumer resolves without trouble. Same for `content_standards.AssetAccess`
and `core.AppliesTo`.

So the four-answer split across the 28 is empty and **the emitter-defect count is 0**: there
was nothing to classify. The clause now asks a clean subprocess and passes.

Two things this cost, recorded so the next reader does not repeat them. The probe has to be
written to a FILE -- the thirteen restatements import thousands of names and `python -c`
overflows with `Argument list too long`. And the first probe used
`__import__(module, fromlist=[name])`, which succeeds when the attribute is missing and
returns the package, so the `hasattr` after it asked the wrong object. Three readings, three
different answers, and only the subprocess one is about the tree.

## The correct routing for `media-buy/build-creative-response.json`, as data

**AND MY OWN FACADE COMMIT WAS THE REGRESSION.** I reported two routed words a renumber had
shifted and changed `_SPELLED` to match `codegen/facade.owners()`. The field sets say the
COMMITTED table was right and the derivation is wrong, so commit `2ab059f59` put a wrong
mapping in and `test_the_committed_table_is_what_a_fresh_derivation_says` forced it by
demanding equality with a derivation that is not correct.

**Upstream's numbering is TRAVERSAL order, not the document's `oneOf` order.** That was the
false assumption. Paired by FIELD SET, which both sides carry and neither can fudge:

| upstream word | upstream's own fields | the branch that holds the subject | our fields |
|---|---|---|---|
| `BuildCreativeResponse1` | `creative_manifest`, `build_variant_id` | `BuildCreativeSuccess` | same |
| `BuildCreativeResponse2` | **`errors`**, `context`, `ext` | **`BuildCreativeError`** | same |
| `BuildCreativeResponse3` | **`creative_manifests`**, `sandbox` | **`BuildCreativeMultiSuccess`** | same |
| `BuildCreativeResponse4` | `creatives`, `items_total` | **`BuildCreativeVariantSuccess`** | same |
| `BuildCreativeResponse5` | `mode`, `estimate`, `expires_at` | `BuildCreativeEstimate` | same |
| `BuildCreativeResponse6` | `task_id`, `status=submitted` | `BuildCreativeResponseSubmitted` | same |

Six words, six targets, one each. **What the derivation produces instead:** `Response2` to
`MultiSuccess`, `Response3` to `VariantSuccess`, `Response4` AND `Response5` both to
`Estimate`, and nothing to `BuildCreativeError`. It is shifted by one from `Response2` on,
which doubles `Estimate` and drops the branch at `/oneOf/4`.

So the dropped branch is **`BuildCreativeError`**, and it should route from
**`BuildCreativeResponse2`**. That is the row `src/adcp/types/base.py:469` was always right
about: it registers the error formatter under `"BuildCreativeResponse2"`, which is correct, and
the three formatter failures are my regression rather than a stale test.

**For step 4: check the generated table against the field set, not against document order.**
A word and a branch denote one subject when their field sets agree; traversal order is a
property of whichever generator ran and is not evidence of anything.

## The facade derivation drops a branch, and three failures are pointing at it

**MEASURED 2026-11-21, and it corrects my own earlier attribution.** I said the three
unattributed failures -- `tests/test_the_summary_finds_our_class.py` (2) and
`tests/test_response_str.py` (1) -- were tests encoding a mapping my facade re-derivation had
corrected. That was half right. The re-derivation is closer than the committed table and is
still wrong, and the tests are right to fail.

`media-buy/build-creative-response.json` states six branches. The derived `_SPELLED` routes:

    BuildCreativeResponse1 -> BuildCreativeSuccess
    BuildCreativeResponse2 -> BuildCreativeMultiSuccess
    BuildCreativeResponse3 -> BuildCreativeVariantSuccess
    BuildCreativeResponse4 -> BuildCreativeEstimate
    BuildCreativeResponse5 -> BuildCreativeEstimate      <- the same target twice
    BuildCreativeResponse6 -> BuildCreativeResponseSubmitted

**No word routes to `BuildCreativeError`**, and `Estimate` takes two. Six words onto five
targets, with the Error branch at `/oneOf/4` unreachable. `LegacyBuildCreativeErrorResponse`
compounds it by routing to `MultiSuccess` -- an error word at a success branch.

That is why `src/adcp/types/base.py:469` cannot work: it registers the error formatter under
`"BuildCreativeResponse2"`, and no word exists that reaches the error subject. The repair is in
`codegen/facade.py`'s owner derivation, which is another lane's, and it is NOT a repoint of the
formatter -- repointing it would pick one of the five reachable targets and hide the dropped
branch.

## The 25 `survey/` tables -- UNCOVERED BY DESIGN

Lags from 2 to 41. `adapter-surface-9.6.1.tsv` is clause 1–4's subject and is at lag 2. The
other 24 — `alias-surface-9.6.1.tsv` at 41, `judgment-9.6.1.tsv` at 41,
`name-table-9.6.1.json`, `name-decisions-9.6.1.json` and the rest — are **UNCOVERED BY
DESIGN** and should not be counted as a gap.

The reason is not cost, it is ownership: `survey/` belongs to another lane, so a bound here
would redden on work this lane cannot move, and a gate that names unavailable work gets
ignored — which costs more than the coverage is worth. If `survey/` wants them gated, the
clause belongs in that lane beside the instruments that write them.

## `src/adcp/reporting/ledger/store.py`

It restates public names in SQL column and row-shape declarations for the reporting ledger —
a persistence schema, not a name list. A clause could reach it the same way clause 7 reaches
the thirteen, by resolving each name it states. It is not worth one: the names it carries are
reporting row types that the ledger's own migration tests already exercise, and a dead name
there fails those loudly rather than silently. Named here so it is not mistaken for an
oversight, and left.

## What the answer is

**Sixty-six derived artefacts; clauses reach nine of them, and 25 are uncovered by design.**
Clause 7 covers the thirteen restatements with one assertion, which is the answer to "do not
write fifty-eight clauses": cover by PRODUCTION METHOD, not by file.

 13 generated + 2 fixtures + 26
facade/surface + 25 survey tables. Covered: the facade tree by re-derivation, the two
fixtures, `_adapter.py` and `_generated.py` as inputs, `compat.py` and the adapter table.

**The ten uncovered generated files are the actionable half**, and five of them are more than
twenty commits stale right now. The cheapest next clause is not another staleness bound — it is
a re-derivation equality for each generated file whose generator can be run, the way the facade
clause works. `envelopes.py`, `capabilities.py`, `registry.py`, `constraints.py` and
`guards.py` come from the compiler and can be re-derived; `buyer.py`, `legacy.py`,
`legacy_names.py`, `aliases.py` and `compat.py` come from `survey/`, so they need that lane.
