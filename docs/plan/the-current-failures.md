# The current SDK test failures

Measured on 2026-11-21 against trunk `ec0d1228e` in `/srv/ws/adcp-client-python`, with
`PYTEST_WORKERS=12 make test-fast` (`tests/` under `-n 12 --dist loadfile`). Artifacts:
`test-results/sdk/report.json` and `test-results/sdk/junit.xml` in that checkout.

**9 failed, 16,291 passed, 2,823 skipped, 1 xfailed in 199.59s (3:19).**

The expected figure of 10 is **refuted**: three more failures closed than the carried list
accounts for, and two new ones arrived.

## Failures by file

| count | file | tests |
|---|---|---|
| 3 | `tests/test_public_words_resolve.py` | `test_our_own_source_does_not_import_a_word_the_package_refuses` (7 imported words declared refused), `test_the_refusal_table_and_the_public_surface_agree` (1 of 745 advertised words: refused and bound), `test_every_declared_refusal_cites_a_location_that_exists` (3 of 9 refusals cite a gone location) |
| 2 | `tests/test_public_api.py` | `test_semantic_aliases_point_to_discriminated_variants`, `test_public_api_surface_matches_snapshot` (extra namespace `adcp.types.domains.brand_discovery`) |
| 2 | `tests/test_one_name_one_module.py` | `test_the_committed_table_is_what_a_fresh_derivation_says` (`adcp.types._OWNED` differs from a fresh derivation), `test_every_routed_word_resolves_to_the_object_the_chain_resolves` (3 of 6,025 routed words: `BuildCreativeResponse2/3/…` → `adcp.types._schemas.media_buy.build_creative_response`) |
| 1 | `tests/test_migrate_v3_to_v4.py` | `test_generated_poc_symbol_map_covers_publicly_exported_names` (`adcp.types.CoreGovernanceAgent` is not public) |
| 1 | `tests/conformance/test_schema_model_parity.py` | `test_schema_and_model_agree[context_match]` (5 documents: the model accepts `property_rid` values the bundle refuses on `format: uuid`) |

## Diff against the carried list

| file | carried | now | verdict |
|---|---|---|---|
| `test_public_words_resolve` | 3 | 3 | REPRODUCES |
| `test_public_api` | 2 | 2 | REPRODUCES |
| `test_migrate_v3_to_v4` | 1 | 1 | REPRODUCES |
| `test_schema_model_parity[context_match]` | 1 | 1 | REPRODUCES |
| `test_the_summary_finds_our_class` | 2 | 0 | DOES NOT REPRODUCE — 12 tests, all passing; closed by `94d46e476` as expected |
| `test_response_str` | 1 | 0 | DOES NOT REPRODUCE — 32 tests, all passing; closed by `94d46e476` as expected |
| `test_discriminated_unions` | 2 | 0 | DOES NOT REPRODUCE — 66 tests, all passing. Not accounted for by `94d46e476` |
| `test_protocol_envelope_inheritance` | 1 | 0 | DOES NOT REPRODUCE — 27 tests, all passing. Not accounted for by `94d46e476` |
| `test_one_name_one_module` | — | 2 | NEW — the file arrived at `799fcb348` (2026-11-20, "one name imports one module, not 1,327"); 6 of its 8 tests pass |

Coverage is not lost at the four closed files: each still collects and runs its full set
(66, 27, 12 and 32 tests), so these are repairs, not disappearances.

13 carried − 3 (memo) − 3 (`test_discriminated_unions`, `test_protocol_envelope_inheritance`)
+ 2 (`test_one_name_one_module`) = 9.

## What to carry forward

* Quote **9**, not 10 or 13.
* Two of the nine are in a test file that did not exist when the old figure was taken, so
  the old list cannot be patched by subtraction alone.
* The closures at `test_discriminated_unions` and `test_protocol_envelope_inheritance` have
  no attributed fix in the carried note. Whichever change closed them is unrecorded.
