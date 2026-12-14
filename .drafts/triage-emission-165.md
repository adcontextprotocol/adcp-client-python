# Triage: the 165 emission-suite failures

**Run:** `test-results/runs/261214-1601-79523d879-dirty-emission.txt` — key
`4613b0a549fa9588`, 120 of 120 subjects, 165 failed / 9,894 passed / 292 skipped / 4 xfailed.
**Instrument:** `python -m survey emit_suite_causes` →
`test-results/emit-suite-causes/{causes.txt,causes.json,failures.txt,residue.txt}` — 119
failures owned by 27 named causes, 46 residue triaged by hand below. Node list:
`test-results/emit/4613b0a549fa9588/_red.txt`.

**The run predates the last three commits.** The suite finished 17:37 (key dir mtime);
`9a559d44b` 19:38, `926306aca` 20:41, `9c85172f3` 21:17 (`git log --format='%h %ci'`). No
emission run exists after them, so their effect on the count is unmeasured. The last
measurable step is 166 → 165: `comm` over `_red.txt` of `ead056ad8b3feadc` (run
261214-0325, `1a2d7e801-dirty`) against `4613b0a549fa9588` shows exactly **one fixed**
(`test_the_adapter_table_is_not_stale.py::test_the_table_is_not_older_than_the_emission`)
and **zero new**. Earlier same-day runs: 169 (`07ef77a10bbe2fbf`), 170
(`325e508985dc071e`), 166, 165 — drifting down, no single event.

## Is 165 one number or several?

Several populations, but **more than half of them trace to one event**: the 3.3 bundle pin
landed without re-measuring the censuses, fixtures, patches and derived name tables that
were taken under 3.2 — which `tests_emit/fresh.py:170-186` itself names as deferred
(quoted in `causes.txt`, cause `absent-bundle-3.3`).

Subjects: 49 of 120 files carry the 165. `test_emit.py` alone carries **40 (24 %)**; the
top four files (`test_emit.py` 40, `test_emit_product.py` 11, `test_import_rule.py` 10,
`test_prose_resolves.py` 10) carry 71 = **43 %** (per-file counts in the run record).
`test_emit.py` is disproportionate because it is the suite's omnibus file, not because one
defect concentrates there.

## Group table (cause × count × verdict)

Counts are OCCURRENCES; the "findings" column is the real population where they differ.

### 1. Defects in the emission (the compiler emits what the document does not say, or drops what it does) — 47 occurrences, ~20 findings

| cause | n | findings | evidence (document, pointer) |
|---|---|---|---|
| union-base-or-conjunct-base-absent | 7 | the set of base-less unions/conjuncts | `adagents.json#/oneOf/1/properties/formats/items/allOf/0` has no `ProductFormatDeclaration` among its bases; a union emits branches and no parent, so `isinstance(x, Parent)` cannot hold — the four-obligation contract in CLAUDE.md, unmet |
| codegen-layering-rule-violated | 10 | ~6 distinct rule breaches | `codegen/constraints.py` imports the model layer; `codegen/facade.py` holds Python source before the renderer. `emit_suite_delta` in `causes.txt`: newly-failing = 0 vs the 264 baseline — pre-existing, not this window's regression |
| strict-validate-disagrees-with-the-document | 6 | 5–6 | `core/budget-range.json` reports `min` required at the wrong loc; `a2ui/bound-value` answers `extra_forbidden` where the document says `oneOf`; `core/postal-area.json` consumer subclass loses its own schema; a submitted arm DID NOT RAISE |
| a-reference-copies-where-it-should-import | 4 | ~3 | `formats/canonical/image.json` `motion_level` binds a copied `MotionLevel` enum where the root enum is `CreativeMotionLevel`; a cross-document `$ref` carries its own `FieldInfo` |
| type-checker-not-clean | 4 | per `survey type_errors` | includes a real emission gap: `src/adcp/reporting/subscriptions/{engine,consumer}.py` import `adcp.types.domains.core.reporting_subscription_coverage` / `..._state` and mypy reports import-not-found — generated modules the 3.3 machinery needs and the tree does not emit (`failures.txt:13409-13412`) |
| format-shape-table-lags | 4 | 3 | `{'email','uuid'}` select a Python type and are uncovered; a format beside a `const` raises `KeyError: 'format'`; `EmailAddress` is minted with a digest |
| node-emits-more-than-one-declaration | 3 | 2–3 | two classes at `core/attestation-issuer.json#/oneOf/2` (instrument flags its own stated example as possibly stale — verify before fixing) |
| annotation-lands-on-the-wrong-carrier | 2 | 2 | `core/app-item.json` `screenshots`: `minLength` rendered on the elements where the bound is the LIST's |
| conjunct-rule-population-not-partitioned | 2 | 1 | `('/properties/creatives/items/allOf/0','CreativeAsset')` claimed by two of the three `not`-shapes — a rule with two readings |
| the-one-document-property-is-broken | 2 | 2 | `/oneOf/2/properties/embedding` is `UrlEmbedding` alone and `PreviewRenderUrlEmbedding` in the bundle — a name depending on which siblings compiled |
| refusal-is-raised-rather-than-reported | 2 | 2 | the CLI raises its refusal as a traceback; an approximation minted outside the one place |
| readme-does-not-execute | 2 | 2 | README fence `from adcp.server import ADCPHandler, serve` exits 1 against the wheel |
| residue: dropped stated default | 1 | 1 | `test_the_compiler_carries_what_the_document_says...`: a field described "Maximum number of items to return per page" — document states `default: 50`, emitted `FieldInfo.default` is `None` (`residue.txt` block) |
| residue: extra= wrong for a silent document | 1 | 1 | `test_extra_follows_the_schema...`: a silent document's model carries `extra='allow'` where the base default is `'ignore'` — **the DR-0036 open-output-schemas decision decides which is right** |
| residue: propertyNames leaks into source | 1 | 1 | `test_a_key_schema_at_a_rule_position...`: `propertyNames` appears in an emitted module where the rule position should state nothing |
| residue: restatement refusal lost | 1 | 1 | `test_a_restatement_contradicting_the_base_still_refuses`: expected a `Refusal`, got `''` — the probe's contradiction now merges silently |
| residue: negated condition not lowered | 1 | 1 | `core/reporting-delivery-capabilities.json#/allOf/0` (`configuration_tasks`): a 3.3 negated condition does not lower as one complemented clause |
| residue: keyless dispatch refusal names no position | 1 | 1 | `AdCPAsyncResponseData <- ...Rejected`: "the keyless screen refused and named no position" — see also `.drafts/upstream-async-response-data-undiscriminated.md` |
| residue: alias module imports what it doesn't declare | 1 | 1 | `WireAnyUrl` imported and not declared (`test_every_alias_the_tree_names_is_declared...`) |

Harness-not-compiler, same category's neighbour: **witness-draws-no-instance (6)** — `accepts=no_witness`
grades a pair on an instance the harness could not draw; the repair is in the construction,
not the class. Plus 2 residue harness gaps (`test_a_refused_payload_is_derived...` missing
`core/reference-constraint.json#`; `test_the_non_pass_pairs_are_named_and_attributed` empty
attribution) and `test_witness_mutations` (isolation ratio 81 < floor 84 — 3.3 keywords the
mutation generator doesn't isolate yet). **Harness subtotal: 9.**

### 2. A decision already taken, reported as a failure — 8 occurrences, 2 findings

| cause | n | the decision, and where it is stated |
|---|---|---|
| declaration-or-record-absent | 4 | the defect is the missing DECLARATION (rebuild-plan §2's own rule): a pin publishing a default not on record, a judgment-table entry naming no defect/ask, a verdict row the run didn't write, an UNDERDETERMINED root emitting undeclared |
| pin-and-manifest-disagree | 4 | one subject: `media-buy/sync-catalogs-response.json#/oneOf/1` is pinned while the manifest still carries a deferred/blocked entry — the pin is the taken decision, the manifest record lags (all four clauses of `test_a_partially_pinned_union_pins_every_branch.py`). These are also the four the open `status` decision governs — see below |

### 3. A stale premise in the check — ~95 occurrences, the dominant category

**3a. Censuses and fixtures pinned under 3.2, bundle now 3.3 — ~44 occurrences, 1 systemic finding + per-table re-pins.**
Owned: pinned-census-moved (11), absent-bundle-3.3 (2 — the instrument corrects its own prior
reason: `schemas/cache/3.3` EXISTS with 1,770 documents; the clauses range over
`fresh.SECOND` and the censuses were never re-measured), empty-node-set-refused (2,
CORRECTLY-RED), clause-pins-a-pointer-the-document-lacks (3 —
`core/creative-representation.json#/allOf/0/oneOf/0` does not exist in the pinned bundle; the
document's `allOf[0]` carries one `$ref` key), probe-fixture-keyword-drift (5),
emitted-source-text-pin (7 — literal substrings asserted over generated source),
census-not-named-or-ratcheted (2, CORRECTLY-RED).
Residue in the same family (~19): the restated-document census (4 clauses, specified
against 14 docs @ 36 positions, now 12 @ 44); `test_a_property_that_admits_nothing` (13 new
pointers in 5 documents — 3.3 states `false` property schemas such as
`core/canonical-media-buy-action.json#/oneOf/0/properties/change_term_id`); the
boolean-schema crash `test_emit.py:6337` `sub.get("type")` on a `bool` — same new 3.3
shape; stating population 1119 vs pinned 1020 (`test_the_query_tool...`); format-drift
reach moved (uri-template 52→56); vocabulary rows (2); const beside-keys gained
`deprecated`; `core/response-collection.json#/allOf/1` is a new required-only conjunct;
`test_envelope_base` walks `/oneOf/0` of an error-response document that no longer has a
`oneOf` (PointerToNowhere); union-disjointness populations (2).

**3b. Derived name artifacts lag the surface — ~34 occurrences, one family.**
Owned: prose-names-a-moved-path (10 — docstrings/`:role:` refs in `server/serve.py`,
`decisioning/handler.py` etc. name paths that moved), name-absent-from-the-surface (8 —
`Format`, `CreativesItem`, `LegacyBuildCreativeResponse`, `SlotsItem`… per CLAUDE.md each is
a MAPPING question, never a rename question), adapter-table-stale (5),
keyword-table-not-regenerated (1), suite-reads-the-wrong-tree-or-bundle (1).
Residue (~9): `src/adcp/types/compat.py` 8 commits behind bound 7;
`BuildCreativeResponse6` routed to `...Async` where its fields say `...Submitted`;
`MacroDeclaration` doubles a target; flat `BuyProductsResponse` and `Role` are "a second
object wearing the flat spelling" (`adcp.types.Role` is
`...enums.adcp_protocol.AdCPProtocol`); the committed transport block disagrees with a fresh
derivation (`media-buy/get-reporting-status-response.json`); upstream's own keys disagree
(`Setup` vs `PendingAccountSetup`); `LegacyBuildCreativeResponse` refused and BOUND at once;
UNDERDETERMINED backlog equality. **This whole family is what the last three commits (the
resolution table, `189971faf`…`9c85172f3`) and the cross-release-renames decision target —
none of it re-measured since.**

### 4. Needs a bundle patch or an upstream issue — 8 occurrences, 2–3 findings

| what | n | repair |
|---|---|---|
| patch 9267 authored against 3.2 digests | 6 | re-author the patch set: `codegen/patch.py:1001` refuses with "this replacement was authored against the published document sha256:9b1a05e9…" for `media-buy/get-reporting-status-response.json` and sha256:5b980352… for `media-buy/get-products-response.json`; the transposition/closure/envelope-residue clauses fail downstream of the same staleness. The guard works; the patch needs 3.3 authorship. Bundle-patch work (`patches/`), ours |
| async-response-data undiscriminated | (counted in cat. 1) | upstream issue already drafted: `.drafts/upstream-async-response-data-undiscriminated.md` — the keyless-dispatch refusal failure is its SDK-side symptom |
| untitled/renamed branch words (BuildCreative, Setup→PendingAccountSetup) | (counted in 3b) | where a document lacks a `title`, CLAUDE.md's rule is a title patch, not an override |

## The four open decisions: reach over the 165

| decision | settles | which |
|---|---|---|
| DR-0036 open output schemas | **1–2** | `test_extra_follows_the_schema_and_a_silent_document_takes_the_base_default` (`'allow'` vs `'ignore'` for a silent document) and the `extra=` item inside strict-validate-disagrees |
| `status` required vs optional-and-defaulted | **5** | the 4 clauses of `test_a_partially_pinned_union_pins_every_branch.py` (defaults on pinned branches, construction with no `status` argument) + `test_union_dispatch::test_a_keyless_dispatch_reports_the_narrowing...` (witness refused: "'status' is a required property") |
| raw ValidationError from `reporting/subscriptions/consumer.py` | **0** | the emission suite sees `consumer.py` only as mypy import-not-found for two missing generated modules (a category-1 emission gap); the leak itself is the SDK suite's |
| cross-release identifier renames | **~8 directly, gates ~34** | directly: `Role`, `BuyProductsResponse`, `LegacyBuildCreativeResponse` (×2), `BuildCreativeResponse6`, `Setup`/`PendingAccountSetup`, upstream root-union TypeAlias rows; the ruling plus one regeneration closes most of family 3b |

Total the four decisions settle directly: **~14–15 of 165**; with the regeneration the
renames ruling gates, **up to ~45**.

## Instrument health notes

- `causes.txt` flags three of its own rules as STALE EVIDENCE (the reason names examples its
  failures no longer carry): `name-absent-from-the-surface`,
  `node-emits-more-than-one-declaration`, `a-reference-copies-where-it-should-import`. The
  groupings reproduce; the worked examples inside the reasons need refreshing.
- `emit_suite_delta --before/--after` takes pytest LOG files, not the `test-results/emit/<key>`
  directories the runs write — it could not be pointed at the two artifact sets; the
  both-ways diff above was taken over the runs' own `_red.txt` artifacts instead.

## What one repair closes the most

**The post-3.3-pin re-measure sweep** — re-run the censuses, re-pin the populations and
pointers, and re-author patch 9267 against the 3.3 digests: ~44 (3a) + 6 (patch) ≈ **50
failures**, none of which is an emission defect. Second: **regenerate the derived name
artifacts under the new resolution table and take the cross-release rename rulings** — ~34
(3b). The genuine compiler work is the ~47 in category 1, of which the largest coherent
piece is the 7-occurrence union/conjunct-base family plus the two missing
`reporting_subscription_*` domain modules.
