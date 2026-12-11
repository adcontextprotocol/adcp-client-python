"""Name the cause of every red ``survey.sdk_triage`` leaves UNCLASSIFIED, and dump its text.

    eval "$(scripts/worktree_env.sh --export)"
    python -m survey sdk_345_residue \
        --report test-results/runs/261211-1149-897bc3016-sdk.json \
        --baseline /srv/ws/adcp-client-python/test-results/sdk/report.json

Writes ``test-results/sdk-345/residue/`` -- ``evidence.txt`` (the full report text of each
residue red, so a reader checks a rule against what the test said), ``reds.tsv`` (one row per
residue red) and ``summary.json``.

**WHY A FOURTH CAUSE INSTRUMENT, AND WHAT IT ADDS TO ``survey.sdk_triage``.**  That module's
ordered table was written against the run at ``7aaeb36a2`` -- 367 reds, 14 of them collection
errors.  The run this module reads is ``897bc3016``: 345 reds, no collection error, and
thirteen lanes of repair between the two commits.  That table still signs 292 of the 345 and
signs the other 53 ``UNCLASSIFIED`` -- which its own docstring calls "a row to be worked and
not a gap to be read past".  This module works those rows and nothing else: :func:`residue`
applies ``survey.sdk_triage.classify`` first and keeps only what no rule of that table
answers for, so the two tables PARTITION the run and the sum is checkable.

**THE RESIDUE IS A LONG TAIL, WHICH IS A FINDING AND NOT AN OBSTACLE.**  The 53 carry 46
distinct signatures over 27 files: nothing in them is one fault reported many ways, so the
rows below are small on purpose and each names the document, the keyword or the module it
turns on.  A row covering one red is still a named cause; a row covering one red while
claiming to be a subject of forty would not be.

**EVERY RULE READS THE SAME TWO TEXTS ``survey.sdk_triage`` READS** -- the signature over the
first phase's ``longrepr``, and ``everything`` (every phase plus the captured ``stdout``,
``stderr`` and ``log``).  The nine webhook reds are the clear case: their assertions say only
``payload_invalid`` or ``assert False``, and their captured log carries the one refusal they
share, so no signature over the ``longrepr`` can reach them.

**AND EVERY ``proof`` BELOW IS A MEASUREMENT TAKEN AT THIS COMMIT, not a reading of the
assertion.**  Where a row says the document states a keyword, the keyword was read out of
``schemas/cache/3.3/``; where it says a class refuses a payload, the payload was replayed
against the emitted class.  The ones worth knowing:

* ``{"status": "completed", "media_buy_id": "mb_1"}`` -- the result every webhook fixture
  sends -- is refused by ``CreateMediaBuyResponse`` because 3.3's ``CreateMediaBuySuccess``
  requires ``confirmed_at``, ``revision`` and ``packages``;
* ``hold_extension``, ``include_snapshot``, ``include_history``, ``allow_separate_account``,
  ``data_provider_domains_complete`` and ``consumed_for_production`` each state a ``default``
  in their own 3.3 document, and ``AdCPBaseModel.model_dump`` does not set ``exclude_unset``;
* ``enums/advertiser-industry.json`` states ``x-extensible: true`` BESIDE an ``x-pattern``,
  and ``codegen/patch.py`` records that ``patches/extensible-enums-oneof`` opens exactly
  those roots and leaves ``enums/agent-onboarding-requirement-kind.json`` closed because it
  states no ``x-pattern``.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
from typing import Any

from survey.sdk_suite_causes import _stem, read, signature
from survey.sdk_triage import (
    RULES as TRIAGE_RULES,
)
from survey.sdk_triage import (
    _evidence,
    _file,
    _node,
    _provenance,
    _sig,
    _verdict,
    classify,
)

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "test-results" / "sdk-345" / "residue"

# ---------------------------------------------------------------------------
# THE RESIDUE'S CAUSE TABLE
# ---------------------------------------------------------------------------
# Same five columns and the same ordering discipline as ``survey.sdk_triage.RULES``: the
# first predicate that answers signs the red.  ``kind`` keeps that module's numbering and
# adds one --
#   1  the 3.3 bundle moved a subject; the test asserts 3.2 content
#   2  the v10 merge brought upstream's SOURCE or its TESTS, written against upstream's tree
#   4  a real defect this emission or these thirteen lanes introduced
#   5  OPEN: the measurement does not settle whose repair it is, and the document named in
#      ``points_at`` says the question is the owner's
RULES: tuple[tuple[str, int, str, str, Any], ...] = (
    (
        "3.3's protocol envelope requires `status`, and the refusal reaches these four "
        "through a wrapper, a counted figure and the client's TaskResult",
        1,
        "schemas/cache/3.3/core/protocol-envelope.json (required: ['status']); "
        "src/adcp/decisioning/dispatch.py wraps the refusal into AdcpError INVALID_REQUEST; "
        "tests/test_manifest_response_readback.py pins 15 vacuous branches of "
        "core/async-response-data.json; tests/test_experimental_identity.py hands the client "
        "a result with no envelope status",
        "REPLAYED AT THIS COMMIT: GetPrincipalResponse.model_validate({'result': {...}}) "
        "refuses with `status Field required` and ADMITS the same document plus "
        "status='completed'; GetAdCPCapabilitiesResponse answers the same way to the "
        "capabilities payload. The vacuity red reads 42 branches and 0 vacuous against a "
        "pinned 15, which is the same fold counted rather than refused, and the seller-rules "
        "red's captured log is `status #/oneOf/0 (GetProductsUnchanged): Field required`. "
        "survey.sdk_triage signs 90 reds to this subject already",
        _node(
            "tests/test_decisioning_33_seller_rules.py"
            "::test_get_products_refuses_a_product_advertising_an_undeclared_window",
            "tests/test_manifest_response_readback.py"
            "::test_the_empty_object_satisfies_fifteen_of_the_forty_two_branches",
            "tests/test_experimental_identity.py"
            "::test_client_opt_in_preserves_relationship_response",
            "tests/test_experimental_identity.py"
            "::test_client_preserves_unknown_onboarding_requirements_and_signing_profiles",
        ),
    ),
    (
        "the webhook fixtures send a 3.2-minimal create_media_buy result, and 3.3's success "
        "branch requires confirmed_at, revision and packages",
        1,
        "tests/conformance/signing/* -- every fixture calls create_mcp_webhook_payload("
        "task_type='create_media_buy', status='completed', result={'media_buy_id': 'mb_1'}); "
        "src/adcp/webhook_receiver.py:994 grades `result` against "
        "core/async-response-data.json and answers 400 payload_invalid, after which "
        "acknowledge() raises `WebhookOutcome does not carry an owned delivery claim`",
        "REPLAYED AT THIS COMMIT: CreateMediaBuyResponse.model_validate({'status': "
        "'completed', 'media_buy_id': 'mb_1'}) refuses -- #/oneOf/0 (CreateMediaBuySuccess) "
        "wants confirmed_at, revision and packages. The captured log of all nine reds says "
        "the structural selection matched core/async-response-data.json#/anyOf/15 "
        "(AdCPAsyncResponseDataGetSignalsResponse) and that no branch admits the payload, so "
        "the 400 is the union working and the fixture is what predates 3.3",
        _evidence("core/async-response-data.json#/anyOf"),
    ),
    (
        "`model_dump` writes a field the caller never set, carrying the document's own "
        "default -- upstream v10 makes the default dump the document (#1613, #1615)",
        5,
        "src/adcp/types/base.py:1322-1331 (model_dump sets exclude_none and NOT "
        "exclude_unset) against :1333-1375 (model_dump_as_received sets exclude_unset=True, "
        "exclude_none=False). The comment at :1365-1375 is the ruling this row defers to: "
        "'widening the restoration to every caller would pick a side of a question that is "
        "the owner's'. src/adcp/server/responses.py:207 dumps feed items the same way",
        "EACH KEY READ OUT OF ITS OWN 3.3 DOCUMENT: hold_extension (boolean, default false, "
        "protocol/get-adcp-capabilities-response.json), include_snapshot (default false) and "
        "include_history (default 0) in media-buy/get-media-buys-request.json, "
        "allow_separate_account (default false) in account/request-account-request.json, "
        "data_provider_domains_complete (default true), consumed_for_production (default "
        "true) in core/canonical-projection-slot-override.json, profiles (default "
        "['adcp/webhook-signing/v1']) under webhook_signing. Each red's diff is exactly one "
        "such key and carries the document's own default value, and two of the tests quote "
        "#1613 in their own comments. ONE MECHANISM IS UNMEASURED: emitted "
        "WebhookSigning.model_fields['profiles'].default is PydanticUndefined, so for the "
        "capabilities-projection red some layer between the caller's object and the wire "
        "supplies the document's default rather than the field carrying it",
        _node(
            "tests/test_decisioning_capabilities_projection.py"
            "::test_request_scoped_webhook_signing_can_be_adopter_managed",
            "tests/test_decisioning_negotiation.py"
            "::test_capability_discovery_projects_manager_refinement",
            "tests/test_decisioning_negotiation.py"
            "::test_authenticated_capability_discovery_projects_tenant_manager_refinement",
            "tests/test_decisioning_33_seller_rules.py"
            "::test_capabilities_projection_truncates_and_flags_oversized_lists",
            "tests/test_account_change.py"
            "::test_a_money_change_with_revision_is_updated_with_effective_at",
            "tests/test_canonical_formats_v1_to_v2.py"
            "::test_seller_slots_override_registry_retina_slot_contract",
            "tests/test_client.py::test_get_media_buys_parses_response",
            "tests/test_client.py::test_get_media_buys_parses_snapshot_response",
            "tests/test_wire_types.py"
            "::test_model_dump_as_received_leaves_off_what_the_document_omitted",
            "tests/test_wire_types.py"
            "::test_model_dump_as_received_keeps_an_admitted_null_and_the_wire_alias",
            "tests/test_feed_version.py::test_model_and_wire_dict_items_give_the_same_token",
        ),
    ),
    (
        "`patches/extensible-enums-oneof` opens an x-extensible enum ON PURPOSE, and the "
        "parity gate's DECLARED table does not carry the decision",
        4,
        "tests/conformance/_schema_parity.py:587 DECLARED -- six request roots report "
        "advertiser_industry = 'yes' and 'true' as 'the model accepts a document the bundled "
        "schema refuses'. codegen/patch.py:299-323 is the decision: three roots state `enum` "
        "beside `x-extensible: true` and an `x-pattern`, each becomes `oneOf: [{enum}, "
        "{pattern, not: {enum}}]`, and the patch 'IS NOT ACCEPTANCE-PRESERVING, BY DESIGN'",
        "READ OUT OF THE DOCUMENT: enums/advertiser-industry.json states `x-extensible: "
        "true` and `x-pattern: ^[a-z][a-z0-9_]+(\\.[a-z][a-z0-9_]+)?$` beside its 81-value "
        "enum, and its own description says sellers MUST accept unknown values. The emitted "
        "field is `AdvertiserIndustryStandard | Annotated[str, pattern, NotValue(the 81)]`, "
        "so 'yes' and 'true' match the pattern and sit outside the enum. A draft-07 "
        "validator ignores both `x-` keywords, which is the whole divergence. CLAUDE.md: "
        "where a check reports a decision as a failure, the defect is the missing "
        "DECLARATION and never the decision",
        _file("tests/conformance/test_schema_model_parity.py"),
    ),
    (
        "a public word changed MEANING: `Component` names the a2ui component enum, not the "
        "capabilities component list",
        4,
        "src/adcp/server/implementation.py -- `_COMPONENT_ORDER` is ('types', 'schemas', "
        "'lifecycle', ...) and `Component` now resolves to an enum of 'Text', 'Button', "
        "'Column', 'ProductCard'; `Component.types` raises AttributeError, and the class the "
        "attribute error names is `Item`",
        "the same shape survey.sdk_triage signs for `adcp.AgentDeployment` -> "
        "DeploymentPlatform: two different documents state a subject spelled Component, and "
        "the flat surface binds one of them. Both reds are the gate reading the word it was "
        "written against, and the test file is byte-identical to neither tree's copy",
        _file("tests/test_implementation_report.py"),
    ),
    (
        "the branch's own `title` loses to the composed async envelope's: the document says "
        "BuildCreativeSubmitted and the emission spells BuildCreativeResponseAsync",
        4,
        "media-buy/build-creative-response.json#/oneOf/5 states `title: "
        "BuildCreativeSubmitted` and `allOf: [$ref core/task-submitted.json]`; the emitted "
        "class is BuildCreativeResponseAsync. §4's pascal_case(title) is what the speller "
        "owes and the composed reference is what it took",
        "READ OUT OF THE DOCUMENT at this commit: the branch carrying `status: {const: "
        "submitted}` is titled BuildCreativeSubmitted. survey.sdk_triage signs the other "
        "half of the same subject -- media-buy/create-media-buy-response.json#/oneOf/2, "
        "titled CreateMediaBuySubmitted in BOTH bundles and emitted as "
        "CreateMediaBuyResponseAsync -- so this is one speller fault at two nodes and not a "
        "bundle move",
        _node(
            "tests/test_decisioning_specialisms.py"
            "::test_build_creative_response_includes_submitted_arm"
        ),
    ),
    (
        "upstream's test reads a branch's `status` as the wire ENUM; ours pins the branch's "
        "own `const` as a Literal",
        2,
        "tests/test_protocol_task_status_alias.py asserts "
        "model_fields['status'].annotation is adcp.types.ProtocolTaskStatus for four media-buy "
        "success classes; the emission answers Literal['completed'] carrying PinnedDefault",
        "the file is byte-identical to upstream 10.2.1's and absent from the baseline, and "
        "CLAUDE.md states the pinned value as the CONTRACT: 'for every class which "
        "represents the branch of a discriminated union, we set the field that discriminates "
        "it to the value for this branch'. The node admits exactly one value, which is the "
        "row of that table where a default is 'CORRECT, and wanted'",
        _file("tests/test_protocol_task_status_alias.py"),
    ),
    (
        "upstream's `TrustRecord` is a RootModel and ours is a class, so `.root` names nothing",
        2,
        "tests/test_identity_preview_schemas.py:148 -- "
        "TrustRecord.model_validate(document).root; the emitted TrustRecord carries the "
        "document's own fields (schema_, version, agents, grants, profiles, ext) and no root",
        "the AttributeError is raised inside pydantic's own __getattr__ and the repr beside "
        "it lists the fields the class does hold, so the payload VALIDATED and only the "
        "access failed. CLAUDE.md's union contract is base-plus-children and §1 keeps a "
        "RootModel out of a composing position, so `.root` is upstream's shape and not a gap",
        _sig("'TrustRecord' object has no attribute 'root'"),
    ),
    (
        "`agent_identity` is refused because an x-extensible enum with NO x-pattern stays "
        "closed -- a decision taken, not a narrowing",
        4,
        "enums/agent-onboarding-requirement-kind.json states `x-extensible: true` and no "
        "`x-pattern`; codegen/patch.py:321-323 -- 'agent-onboarding-requirement-kind.json "
        "and media-buy-action-mode.json state x-extensible with NO x-pattern, so nothing "
        "bounds their open half and there is no second branch to write until the protocol "
        "states one. They stay closed'",
        "READ OUT OF THE DOCUMENT: the enum lists eight kinds, states x-extensible: true, "
        "and its description says readers MUST treat an unknown kind as unsatisfiable by "
        "machine. The emitted field refuses 'agent_identity' exactly as the patch table "
        "says it will, so the two reds grade a decision whose record is in codegen/patch.py "
        "and in no DECLARATION the suite reads",
        _sig("ValidationError AgentOnboardingRequirement: enum"),
    ),
    (
        "upstream's post-generate fixer attached a per-branch field validator; this emission "
        "declares none",
        2,
        "tests/test_trusted_match_validation.py:67 -- "
        "`'_require_https_endpoint' in arm.__pydantic_decorators__.field_validators` for both "
        "provider-registration branches; the emitted branches carry an empty field_validators "
        "and one model validator",
        "the validator is upstream's own machinery (scripts/post_generate_fixes.py), which "
        "survey.sdk_triage already signs a cause for at the import level; this is the same "
        "machinery graded by its EFFECT. The test names a validator function rather than a "
        "refusal, and CLAUDE.md puts a wire rule's grading through strict_validate",
        _file("tests/test_trusted_match_validation.py"),
    ),
    (
        "`TmpxSlot` names no subject any document states -- CLOSED, with the document named",
        1,
        "trusted-match/provider-registration.json states `tmpx_slots` as `type: array`, "
        "`items: {type: string}`, `maxItems: 2` -- opaque provider-local slot identifiers, so "
        "there is no object to emit a class for. tests/test_tmpx_macro_removal.py asserts "
        "hasattr(adcp.types.domains.trusted_match.provider_registration, 'TmpxSlot')",
        "READ OUT OF THE DOCUMENT at this commit; the other three parameters of the same test "
        "(TmpxChunk, TmpxProviders, PublisherTmpxMacroMapping) pass, so the emission is not "
        "broadly missing the domain. This is the fourth verdict of CLAUDE.md's mapping table: "
        "no document states the subject any more, so the row is CLOSED and names the document",
        _file("tests/test_tmpx_macro_removal.py"),
    ),
    (
        "3.3 adds `configuration_tasks` to core/reporting-delivery-capabilities.json with a "
        "conditional requirement, and the fixture carries neither key",
        1,
        "schemas/cache/3.3/core/reporting-delivery-capabilities.json:33 "
        "(`configuration_tasks`, x-added-in 3.3.0, enum sync_principal/sync_accounts) and "
        ":194-206 (`if not required[configuration_tasks] then required[configuration_task]`); "
        "the red reads `reporting.configuration_task required when configuration_tasks absent`",
        "READ OUT OF BOTH BUNDLES: no document of schemas/cache/3.2 states "
        "`configuration_tasks` at all, and 3.3 states it with the if/then above. The fixture "
        "in the test sets supported, offerings, automated_recovery_window_seconds and "
        "status_retention_days, and neither key",
        _file("tests/conformance/reporting/test_reporting_status_capabilities.py"),
    ),
    (
        "the conformance test pins the INDEX of the allOf branch carrying the conditional "
        "requirement, and 3.3 moved it from 1 to 3",
        1,
        "tests/conformance/reporting/test_reporting_offering_conditional_widening.py:122 "
        "asserts the refusal path is ('allOf', 1, 'then', 'properties', 'reporting_profile', "
        "'required'); the document answers ('allOf', 3, ...)",
        "the refusal MESSAGES the same test asserts one line earlier are unchanged -- "
        "'canonicalization_contract_version' and 'canonicalization_media_type' are still the "
        "conditionally required pair -- so the subject holds and only the branch's position "
        "in the allOf moved",
        _file("tests/conformance/reporting/test_reporting_offering_conditional_widening.py"),
    ),
    (
        "`destination_billing_entity` is refused at the branch that forbids it -- the subject "
        "survey.sdk_triage signs, reported through the request root",
        2,
        "core/account.json states `destination_billing_entity: {'not': {}}` and a root "
        "`not: {required: [...]}`; the red reads `#/properties/accounts/items/oneOf/0 "
        "(ProvisioningMode): 'destination_billing_entity' requires 'operator_identity', "
        "'revision'` and `are present together, which the document forbids`",
        "survey.sdk_triage's own row proves the subject: the keyword is IDENTICAL in 3.2 and "
        "3.3, Account has 26 fields and no destination_billing_entity at both commits, and "
        "what moved is account_projection.py and this test, both in the merge. The only "
        "reason this red is residue is that its SIGNATURE is "
        "`ValidationError SyncAccountsRequest: oneOf` and the word is in the body",
        _file("tests/test_account_requests_seller.py"),
    ),
    (
        "a keyless `anyOf` of a 3.3 request refuses a fixture written for 3.2, and names the "
        "branch that matched",
        1,
        "tests/test_expected_confirmation_at.py -- media-buy/buy-products-request.json#"
        "/anyOf/1 (BuyProductsRequestAccount) refuses because 'brand' is a required property; "
        "tests/test_reporting_subscription_managed.py -- CreateMediaBuyRequest.proposal_id "
        "refused at an anyOf while the fixture passes packages and no proposal_id",
        "both refusals are the structural-selection message in full -- 'this union states no "
        "discriminator its document guarantees, so the branch is selected by structure, and "
        "no branch's document admits this payload' -- which is CLAUDE.md's Case C working: "
        "the branch is named, the missing key is named, and the payload is the fixture's",
        _node(
            "tests/test_expected_confirmation_at.py"
            "::test_decisioning_handoff_carries_the_estimate_on_the_submitted_envelope",
            "tests/test_reporting_subscription_managed.py"
            "::test_a_decisioning_platform_is_served_through_its_own_handler",
        ),
    ),
    (
        "the preflight's issue pointer carries the branch's action segment, where the payload "
        "states the key at the refinement root",
        4,
        "src/adcp/decisioning preflight_refine_proposals reports "
        "('invalid_request_schema', '/refinements/0/finalize/installment_changes') and the "
        "payload's own pointer is '/refinements/0/installment_changes'",
        "READ OUT OF THE DOCUMENT: media-buy/proposal-refinement.json states "
        "`installment_changes` at the refinement root (:106) and forbids it inside the "
        "finalize branch through `not: {anyOf: [{required: [installment_changes]}, ...]}` "
        "(:146-180). So the key the rule refuses is at the root, the `finalize` segment "
        "exists only in the SCHEMA's branch, and an instance pointer cannot carry it",
        _file("tests/test_negotiation.py"),
    ),
    (
        "the shared `{amount, currency}` subject is keyed at the governance document's "
        "`execution_commitment`, and the test pins the money definition",
        1,
        "tests/test_derive_packages.py:109 expects "
        "CreateMediaBuyRequest.total_budget's class to carry pointer "
        "'#/definitions/money'; the class answers SchemaRef(document="
        "'governance/check-governance-request.json', pointer='#/properties/"
        "execution_commitment')",
        "READ OFF THE CLASS at this commit: the field's type is `ExecutionCommitment` with "
        "that SchemaRef, so §4's one-class-per-SUBJECT rule placed the shared subject at the "
        "governance position rather than at media-buy/change-term-constraints.json#"
        "/definitions/money. The test's own docstring states the 3.2 address as its premise",
        _file("tests/test_derive_packages.py"),
    ),
    (
        "the advertised targeting overlay carries 40 fields and the test pins 37",
        1,
        "tests/test_targeting_overlay_schema.py:156 -- `assert len(fields) == 37`, answered "
        "40; the set comparison against TargetingOverlayInput.model_json_schema() one line "
        "above PASSES",
        "the passing line is the proof the subject holds: the advertised fields and the "
        "model's agree exactly, so nothing drifted between the advertisement and the class "
        "and only the pinned count is older than the document",
        _file("tests/test_targeting_overlay_schema.py"),
    ),
    (
        "two instruments materialise a SECOND bundle through tests_emit.fresh, and the "
        "patch's carried-file digest moved",
        4,
        "survey/census_rounds.py and survey/duplicates.py bind tests_emit/fresh.py; the "
        "refusal names the figure to re-record -- 'add "
        "sha256:4d1e08c7646c71bcafba3f93e4cfb03df507655ab0560432ef0b070420a5a614 to the list "
        "instead'",
        "the refusal is the patch layer's own guard text and it arrives on stderr of a "
        "SUBPROCESS import, which is what tests/test_every_instrument_imports.py grades; the "
        "test file is byte-identical to ours at the baseline and the other instruments of "
        "the same index import, so this is one recorded digest and not an index-wide fault",
        _file("tests/test_every_instrument_imports.py"),
    ),
    (
        "the served tool definition carries no `outputSchema`, because advertising one is off "
        "by default",
        4,
        "src/adcp/server/mcp_tools.py:3467 `advertise_output_schemas: bool = False` and "
        ":3643-3644 `if not advertise_output_schemas: definition.pop('outputSchema', None)`; "
        "tests/test_discovery_payload_size.py:337 reads tools['list_products']['outputSchema'] "
        "from a default get_tools_for_handler call",
        "READ OFF THE SOURCE at this commit: the default is False at all three entry points, "
        "and the second provider of the key is :2914 (_PYDANTIC_OUTPUT_SCHEMAS). WHICH of "
        "the two stopped answering for list_products is NOT measured here -- the red proves "
        "the key is absent under the default call and no more than that",
        _node(
            "tests/test_discovery_payload_size.py"
            "::test_compact_output_schemas_still_reject_unknown_fields"
        ),
    ),
    (
        "the inline tools/list payload is smaller than the budget the test pins it above",
        1,
        "tests/test_discovery_payload_size.py:215 -- `assert inline > "
        "BUYER_RESPONSE_BYTE_BUDGET` reads 1,785,364 > 4,194,304; the comment above it "
        "records the measurement as 996,968 compact against 6,840,581 inline",
        "the first assertion of the same test (`inline > 5 * compact`) PASSES, so the "
        "compact/inline ratio the test exists to show still holds and what moved is the "
        "absolute size of the inline advertisement -- a figure the test's own comment calls "
        "'not a constant of the design'",
        _node(
            "tests/test_discovery_payload_size.py::test_inline_schema_mode_is_the_expensive_opt_in"
        ),
    ),
)


def residue(report: pathlib.Path) -> list[tuple[str, str, str, str]]:
    """The reds of ``report`` that no rule of ``survey.sdk_triage.RULES`` answers for."""
    _, reds, _ = read(report)
    kept = []
    for nodeid, where, text, evidence in reds:
        _, sig = signature(nodeid, text)
        if classify(nodeid, sig, evidence) >= len(TRIAGE_RULES):
            kept.append((nodeid, where, text, evidence))
    return kept


def _classify(nodeid: str, sig: str, evidence: str) -> int:
    """The index of the first rule of THIS table that answers, or ``len(RULES)``."""
    for index, (_, _, _, _, predicate) in enumerate(RULES):
        if predicate(nodeid, sig, evidence):
            return index
    return len(RULES)


def _main() -> int:
    parse = argparse.ArgumentParser(description=__doc__)
    parse.add_argument("--report", type=pathlib.Path, required=True)
    parse.add_argument("--baseline", type=pathlib.Path, required=True)
    parse.add_argument("--out", type=pathlib.Path, default=OUT)
    parse.add_argument(
        "--evidence-chars",
        type=int,
        default=6000,
        help="how much of each red's text to keep in evidence.txt",
    )
    ns = parse.parse_args()
    ns.out = ns.out if ns.out.is_absolute() else (pathlib.Path.cwd() / ns.out).resolve()

    _, all_reds, _ = read(ns.report)
    _, was_reds, was_passed = read(ns.baseline)
    was_red_ids = {one for one, _, _, _ in was_reds}

    kept = residue(ns.report)
    entries: list[dict[str, Any]] = []
    texts: list[str] = []
    for nodeid, where, text, evidence in kept:
        _, sig = signature(nodeid, text)
        index = _classify(nodeid, sig, evidence)
        cause, kind, points_at, proof = (
            RULES[index][:4]
            if index < len(RULES)
            else ("UNCLASSIFIED", -1, "", "no rule of this table answers for it either")
        )
        entries.append(
            {
                "nodeid": nodeid,
                "stem": _stem(nodeid),
                "file": nodeid.split("::")[0],
                "where": where,
                "signature": sig,
                "baseline": _verdict(nodeid, where, was_passed, was_red_ids),
                "cause": cause,
                "kind": kind,
                "points_at": points_at,
                "proof": proof,
            }
        )
        texts.append(
            f"{'=' * 100}\n{nodeid}\n  signature: {sig}\n  cause: {cause} (kind {kind})\n"
            f"{'-' * 100}\n{evidence[: ns.evidence_chars]}\n"
        )

    prov = _provenance(sorted({one["file"] for one in entries}))
    for one in entries:
        one["test_file"] = prov[one["file"]]

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "evidence.txt").write_text("".join(texts), encoding="utf-8")

    columns = ("nodeid", "where", "baseline", "test_file", "kind", "cause", "signature")
    (ns.out / "reds.tsv").write_text(
        "\t".join(columns)
        + "\n"
        + "".join(
            "\t".join(str(one[column]).replace("\t", " ") for column in columns) + "\n"
            for one in sorted(entries, key=lambda row: (row["kind"], row["cause"], row["nodeid"]))
        ),
        encoding="utf-8",
    )

    rows: list[dict[str, Any]] = []
    for index in list(range(len(RULES))) + [len(RULES)]:
        cause, kind, points_at, proof = (
            RULES[index][:4]
            if index < len(RULES)
            else ("UNCLASSIFIED", -1, "", "no rule of this table answers for it either")
        )
        mine = [one for one in entries if one["cause"] == cause]
        if not mine:
            continue
        split: collections.Counter[str] = collections.Counter(one["baseline"] for one in mine)
        whose: collections.Counter[str] = collections.Counter(one["test_file"] for one in mine)
        rows.append(
            {
                "cause": cause,
                "kind": kind,
                "reds": len(mine),
                "tests": len({one["stem"] for one in mine}),
                "files": len({one["file"] for one in mine}),
                "signatures": len({one["signature"] for one in mine}),
                "baseline_green": split["green"],
                "baseline_red": split["red"],
                "baseline_absent": split["absent"],
                "file_upstream_verbatim": whose["upstream-verbatim"],
                "file_ours_unchanged": whose["ours-unchanged"],
                "file_merged": whose["merged-or-edited"],
                "points_at": points_at,
                "proof": proof,
                "examples": sorted({one["nodeid"] for one in mine})[:4],
            }
        )

    summary = {
        "report": str(ns.report),
        "baseline": str(ns.baseline),
        "reds_in_report": len(all_reds),
        "signed_by_sdk_triage": len(all_reds) - len(kept),
        "residue": len(kept),
        "residue_in_table": sum(row["reds"] for row in rows),
        "by_kind": {
            str(kind): count
            for kind, count in sorted(collections.Counter(one["kind"] for one in entries).items())
        },
        "by_test_file_provenance": dict(collections.Counter(one["test_file"] for one in entries)),
        "causes": rows,
    }
    (ns.out / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=False) + "\n", encoding="utf-8"
    )

    print(
        f"{len(all_reds)} reds; survey.sdk_triage signs {len(all_reds) - len(kept)}; "
        f"residue {len(kept)}"
    )
    print()
    print(f"{'reds':>5} {'kind':>4} {'green':>6} {'absent':>6} {'upstm':>6}  cause")
    for row in sorted(rows, key=lambda row: -row["reds"]):
        print(
            f"{row['reds']:5d} {row['kind']:4d} {row['baseline_green']:6d} "
            f"{row['baseline_absent']:6d} {row['file_upstream_verbatim']:6d}  "
            f"{row['cause'][:92]}"
        )
    print()
    for kind, count in sorted(collections.Counter(one["kind"] for one in entries).items()):
        print(f"  kind {kind}: {count}")
    print()
    for name in ("evidence.txt", "reds.tsv", "summary.json"):
        print(f"written: {ns.out / name}")

    if summary["residue_in_table"] != summary["residue"]:
        print(
            f"\nTHE TABLE DOES NOT ADD UP: {summary['residue_in_table']} rows against "
            f"{summary['residue']} residue reds"
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
