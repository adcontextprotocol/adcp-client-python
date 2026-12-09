"""Attribute EVERY red of our own ``tests/`` suite to ONE named cause and ONE of four kinds.

    eval "$(scripts/worktree_env.sh --export)"
    python -m survey sdk_triage \
        --baseline /srv/ws/adcp-t2-baseline/test-results/sdk/report.json

Writes ``test-results/sdk-triage/`` -- ``reds.tsv`` (one row per report entry),
``causes.tsv`` (one row per cause) and ``summary.json``.

**WHY A THIRD CAUSE INSTRUMENT, AND WHAT IT ADDS TO ``survey.sdk_suite_causes``.**  That
module partitions the run by a MECHANICAL signature, which is the right answer to "what is
in this run" and the wrong one to "whose defect is this": one fault reaches the report under
six signatures (the capabilities words raise an ``ImportError`` in one file, an
``AttributeError`` for an unbound ``__all__`` word in another, and a swallowed
``payload_invalid`` in a third), and one signature covers two faults (``.status: missing``
is a bundle move at 55 positions and a base-ordering defect at 10).  So this module takes
the signature as INPUT and adds the three facts a kind verdict needs:

* **the baseline split** -- what the nodeid did at the pre-merge commit, by id for a test
  and by module PREFIX for a collection error (``survey.sdk_suite_causes.Group.grade``'s
  reading, kept);
* **the TEST FILE's provenance** -- whether ``HEAD``'s copy of the file is byte-identical
  to upstream 10.2.1's (``e4af7b081``), to ours pre-merge (``a177b7bcc``), or to neither.
  This is the fact that separates "we broke it" from "upstream's test arrived": a red in a
  file byte-identical to upstream's was never our test and was never green here;
* **an ordered CAUSE table** whose rows are quotations of a measurement -- each carries the
  kind, the file and clause it points at, and the PROOF that it owns its reds rather than
  co-occurring with them.

**A RED IS SIGNED BY THE FIRST RULE THAT ANSWERS, SO THE TABLE PARTITIONS AND THE SUM IS
CHECKABLE.**  ``summary.json`` carries the report's own red count beside the table's, and
:func:`_main` exits non-zero when they differ -- because a cause table that does not add up
is the failure mode this whole exercise exists to avoid.  Anything no rule answers lands in
``UNCLASSIFIED`` with its signature and file, which is a row to be worked and not a gap to
be read past.

**AND A RULE MAY READ THE CAPTURED LOG, which is why ``evidence`` is a second text.**  Nine
of this run's reds are the async-arm refusal caught by the webhook receiver and re-reported
as ``payload_invalid`` or ``WebhookOutcome does not carry an owned delivery claim``; no
signature over the ``longrepr`` can reach them, and triaged by signature they become four
subjects that do not exist.  ``survey.sdk_suite_causes._everything`` already assembles that
text; the rules below match on it where the fault is only there.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import subprocess
from collections.abc import Callable
from typing import Any

from survey.sdk_suite_causes import _stem, read, signature

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "test-results" / "sdk-triage"
REPORT = REPO / "test-results" / "sdk" / "report.json"

#: Ours, immediately before the v10 merge, on bundle 3.2.  The reference run.
PRE_MERGE = "a177b7bcc"
#: Upstream adcp 10.2.1, the merge's second parent.
UPSTREAM = "e4af7b081"


# ---------------------------------------------------------------------------
# THE CAUSE TABLE
# ---------------------------------------------------------------------------
# Each row: (cause, kind, points_at, proof, predicate).  ORDERED -- the first predicate
# that answers signs the red, so a fault reported under six signatures is counted once and
# a signature covering two faults is split by the rule that names the narrower one FIRST.
#
# `kind` is one of:
#   1  the 3.3 bundle moved a subject -- the test asserts 3.2 content
#   2  the v10 merge brought upstream's SOURCE or its TESTS, written against upstream's tree
#   3  never green -- red at a177b7bcc too
#   4  a real defect this emission or these thirteen lanes introduced
#   0  environment, not the tree

Predicate = Callable[[str, str, str], bool]


def _sig(*needles: str) -> Predicate:
    """True where the SIGNATURE contains any needle."""

    def answer(nodeid: str, sig: str, evidence: str) -> bool:
        return any(needle in sig for needle in needles)

    return answer


def _file(*names: str) -> Predicate:
    """True where the nodeid's FILE is one of ``names``."""

    def answer(nodeid: str, sig: str, evidence: str) -> bool:
        return nodeid.split("::")[0] in names

    return answer


def _evidence(*needles: str) -> Predicate:
    """True where every needle appears in the report text INCLUDING the captured log."""

    def answer(nodeid: str, sig: str, evidence: str) -> bool:
        return all(needle in evidence for needle in needles)

    return answer


def _node(*nodeids: str) -> Predicate:
    def answer(nodeid: str, sig: str, evidence: str) -> bool:
        return nodeid in nodeids

    return answer


def _any(*predicates: Predicate) -> Predicate:
    def answer(nodeid: str, sig: str, evidence: str) -> bool:
        return any(one(nodeid, sig, evidence) for one in predicates)

    return answer


RULES: tuple[tuple[str, int, str, str, Predicate], ...] = (
    # -- kind 3 FIRST, because a never-green red must never be attributed to a change ----
    (
        "never green -- red at a177b7bcc too",
        3,
        "tests/test_decisioning_capabilities_submodule.py::test_wire_spec_names_resolve_in_submodule"
        " and tests/test_error_narrowing.py"
        "::test_e2e_creative_manifest_missing_width_height_surfaces_actionable_errors",
        "these two ARE the pre-merge run's only two failures: 2 failed, 16523 passed at "
        "a177b7bcc (/srv/ws/adcp-t2-baseline/test-results/sdk/make-test-fast.log)",
        _node(
            "tests/test_decisioning_capabilities_submodule.py"
            "::test_wire_spec_names_resolve_in_submodule",
            "tests/test_error_narrowing.py"
            "::test_e2e_creative_manifest_missing_width_height_surfaces_actionable_errors",
        ),
    ),
    # -- environment -------------------------------------------------------------------
    (
        "the box ran out of disk during the sdist build",
        0,
        "tests/test_notification_outbox_artifacts.py"
        "::test_installed_public_import_schema_and_typing; df reported / at 99% during the run",
        "the longrepr is OSError [Errno 28] No space left on device at "
        "/tmp/build-via-sdist-*/adcp-*/src/adcp/types/_schemas; nothing in the tree is named",
        _sig("No space left on device"),
    ),
    # -- the capabilities words --------------------------------------------------------
    (
        "upstream's kept machinery imports Sdk / Account / Component from the domains "
        "mirror, and the mirror IS the emitted module",
        2,
        "src/adcp/server/implementation.py:79,199; src/adcp/capabilities.py:20,207; "
        "src/adcp/types/experimental_identity.py -- the emission declares SdksItem, "
        "ComponentsItem and GetAdCPCapabilitiesResponseAccount at those nodes",
        "PROBE test-results/t2-probe/bind_capabilities_words.py binds the three words on "
        "adcp.types._schemas.protocol.get_adcp_capabilities_response and nothing else: the "
        "22 files carrying these reds go 58 failed + 4 collect-errors -> 13 failed, 0 errors "
        "(test-results/t2-probe/{without,with}-probe.log), so the three words own 49 of 62",
        _any(
            _sig(
                "cannot import name 'Sdk' from 'adcp.types._schemas.protocol"
                ".get_adcp_capabilities_response'",
                "cannot import name 'Account' from 'adcp.types._schemas.protocol"
                ".get_adcp_capabilities_response'",
                "cannot import name 'Component' from 'adcp.types._schemas.protocol"
                ".get_adcp_capabilities_response'",
            ),
            # ``adcp.types.experimental_identity`` declares AccountCapabilities and is
            # advertised in adcp.types.__all__; it cannot import, so the word is unbound.
            _sig("AccountCapabilities"),
        ),
    ),
    # -- the status conjunction, which is the run's biggest single subject --------------
    (
        "3.3 folds core/protocol-envelope.json into 58 more documents, so `status` is "
        "required where 3.2 required nothing",
        1,
        "schemas/cache/3.3/core/protocol-envelope.json (required: ['status']); 58 documents "
        "gained a $ref to it, among them every core/async-response-refs/** arm, "
        "media-buy/*-async-response-{working,submitted,input-required}.json, "
        "governance/check-governance-response.json and media-buy/control-media-buy-response.json",
        "WITNESS REPLAYED AT BOTH COMMITS: media-buy/get-products-async-response-working.json "
        "states no required and no allOf in 3.2 and allOf:[$ref protocol-envelope, $ref "
        "task-working] in 3.3, so AdCPAsyncResponseData.model_validate({'errors':[...]}) "
        "ADMITS at a177b7bcc (GetProductsAsyncWorking) and REFUSES at 7aaeb36a2. "
        "GetAdCPCapabilitiesResponse already required status at a177b7bcc, so the 36 reds in "
        "tests/test_account_id_references.py are the arriving test and not a narrowing",
        _any(
            _sig(".status: missing", "'status' is a required property", "KeyError: 'status'"),
            _sig("ValidationError CheckGovernanceResponse: missing"),
            _sig("GetProductsResponse.status: oneOf"),
            # ``TaskResult[...]``'s own ``data`` field is a plain pydantic ``anyOf`` over
            # the 74 branches, so the refusal reads "and 70 more of this union's 74
            # branches refused" and carries no ``_no_branch`` sentence to match on.  SAME
            # WITNESS: AdCPAsyncResponseData.model_validate({'products': [], 'status':
            # 'completed'}) ADMITS at a177b7bcc (GetProductsAsyncWorking) and REFUSES at
            # 7aaeb36a2, because 3.3's get-products-async-response-working.json pins
            # ``status`` through core/task-working.json.
            _sig("ValidationError TaskResult.data.status: anyOf"),
            _evidence("this union states no discriminator", "'status' is a required property"),
            _evidence("this union states no discriminator", "was expected"),
            # ``src/adcp/decisioning/dispatch.py`` wraps the refusal into an AdcpError, so
            # the keyword survives in the message and not as a pydantic error type.
            _evidence("Field required (field: 'status')"),
        ),
    ),
    (
        "the envelope's status reaches a branch that pins it, and the pinned Literal loses "
        "to the base's TaskStatus",
        4,
        "src/adcp/types/_schemas/media_buy/control_media_buy_response.py -- "
        "ControlSubmitted(ControlMediaBuyResponse, TaskSubmitted) resolves `status` to "
        "TaskStatus, not Literal['submitted']; codegen/compiler.py's "
        "the_bases_nothing_inherits drops a subsumed base but does not ORDER the survivors",
        "pydantic itself names the fault: PydanticUserError \"Model 'ControlSubmitted' needs "
        "field 'status' to be of type `Literal`\". The document that made it reachable is "
        "3.3's media-buy/control-media-buy-response.json, which gained the "
        "core/protocol-envelope.json $ref -- so the trigger is kind 1 and the MRO is ours",
        _sig("needs field 'status' to be of type"),
    ),
    # -- the extra policy --------------------------------------------------------------
    (
        "AdCPBaseModel's extra policy: ours is `ignore`, upstream v10's is `allow`",
        2,
        "src/adcp/types/base.py:109 _resolve_extra_policy() -> Literal['ignore','forbid'], "
        ":132 _EXTRA_POLICY; upstream v10 at e4af7b081:src/adcp/types/base.py declares "
        "Literal['allow','forbid'] (upstream #1614)",
        "src/adcp/types/base.py is BYTE-IDENTICAL a177b7bcc..7aaeb36a2 (git diff --stat is "
        "empty), and tests/test_strict_validation_env.py at HEAD is byte-identical to "
        "upstream's (9256bee == e4af7b081:...), different from ours pre-merge (f8898b4). "
        "So the test moved and the policy did not",
        _any(
            _sig("'ignore' == 'allow'", "'ignore' in {'allow'", "{'ignore': N, 'forbid': N"),
            _file(
                "tests/test_extra_policy.py",
                "tests/test_open_objects.py",
                "tests/test_strict_validation_env.py",
            ),
        ),
    ),
    # -- TaskResult ---------------------------------------------------------------------
    (
        "the merge's src/adcp/core.py lost three members of upstream v10's TaskResult",
        4,
        "src/adcp/core.py:266 -- add `dispatched: Literal[False] | None = None` and the "
        "`expected_confirmation_at` / `mutation_outcome` properties; they are at "
        "e4af7b081:src/adcp/types/core.py:278-318 and the merge resolved that file to ours",
        "diff e4af7b081:src/adcp/types/core.py against src/adcp/core.py is 57 lines and "
        "every one of them is a DELETION from upstream's side: the field, the two properties "
        "and the `from datetime import datetime` they need. Our pre-merge core.py never had "
        "them, so the tests that read them all arrived with the merge",
        _any(
            _sig(
                "has no attribute 'dispatched'",
                "has no attribute 'expected_confirmation_at'",
                "has no attribute 'mutation_outcome'",
            ),
            # Reported as a bare ``assert False`` because the field is absent rather than
            # wrong: ``TaskResult(..., dispatched=False)`` drops the kwarg under
            # ``extra='ignore'`` and ``is_pre_dispatch_error`` then reads ``None``.
            _node(
                "tests/test_pre_dispatch_errors.py::test_is_pre_dispatch_error_checks_the_attribute"
            ),
        ),
    ),
    # -- destination_billing_entity -----------------------------------------------------
    (
        "upstream v10's account projection reads Account.destination_billing_entity, which "
        "the document admits at no value",
        2,
        "src/adcp/decisioning/account_projection.py:110,448 and "
        "tests/test_account_projection.py; core/account.json states "
        "destination_billing_entity: {'not': {}} and root not:{required:[...]}, so the read "
        "model forbids it and the emission declares no field",
        "the keyword is IDENTICAL in 3.2 and 3.3, and Account has 26 fields and no "
        "destination_billing_entity at BOTH a177b7bcc and 7aaeb36a2. What moved is "
        "account_projection.py (+91 lines) and the test (+40), both in the merge",
        _sig("destination_billing_entity"),
    ),
    # -- reporting-webhook operation_id -------------------------------------------------
    (
        "3.3's core/reporting-webhook.json ADDS operation_id, and our source still reads it "
        "off model_extra",
        4,
        "src/adcp/webhooks.py:520 -- `operation_id = (webhook.model_extra or {})"
        ".get('operation_id')` with a comment written for 3.2's five-property document. "
        "3.3 DECLARES operation_id, so model_extra never holds it and every registration "
        "that carries the field is refused",
        "that line is at a177b7bcc:src/adcp/webhooks.py:401 and is ABSENT from upstream v10, "
        "so it is ours; the document gained operation_id with x-added-in: 3.3.0 "
        "(schemas/cache/3.3/core/reporting-webhook.json) and the emitted class declares the "
        "field (ReportingWebhook.model_fields carries operation_id)",
        _sig("ReportingWebhookOperationIdMissingError"),
    ),
    (
        "3.3's core/reporting-webhook.json ADDS operation_id and re-shapes authentication; "
        "the tests assert 3.2's 'no node states it'",
        1,
        "schemas/cache/3.3/core/reporting-webhook.json: +operation_id (x-added-in 3.3.0, "
        "minLength 1, maxLength 255, pattern ^[A-Za-z0-9_.:-]{1,255}$), +signing_profile, "
        "authentication dropped from required, root not:{required:[authentication,"
        "signing_profile]}; tests/test_reporting_webhook_operation_id.py reads it off "
        "model_extra and asserts `'operation_id' not in ReportingWebhook.model_fields`",
        "3.2's document states required ['url','authentication','reporting_frequency'] and NO "
        "operation_id property; 3.3's states required ['url','reporting_frequency'] and the "
        "property. Each red quotes the 3.2 reading in its own comment",
        _file("tests/test_reporting_webhook_operation_id.py"),
    ),
    # -- the public-name layer ----------------------------------------------------------
    (
        "a public word changed MEANING: adcp.AgentDeployment now names DeploymentPlatform",
        4,
        "src/adcp/types/aliases.py:167 -- `from adcp.types.core import DeploymentPlatform as "
        "AgentDeployment`; it should name DeploymentAgent (core/deployment.json#/oneOf/1)",
        "WITNESS REPLAYED AT BOTH COMMITS: `from adcp import AgentDeployment, "
        "PlatformDeployment` gives DeploymentAgent / DeploymentPlatform at a177b7bcc and the "
        "SAME object twice at 7aaeb36a2. core/deployment.json's two arms and both emitted "
        "classes are unchanged between the bundles, so only the alias row moved",
        _any(
            _node(
                "tests/test_type_aliases.py::test_deployment_aliases_point_to_correct_types",
                "tests/test_type_aliases.py::test_deployment_union_contains_all_variants",
                "tests/test_type_aliases.py::test_deployment_aliases_can_instantiate",
                "tests/test_discriminated_unions.py"
                "::TestDeploymentDiscriminators::test_agent_deployment_requires_agent_url",
            ),
            _sig("DeploymentPlatform.type: literal_error"),
        ),
    ),
    (
        "the 3.3 re-emission moved an emitted name and no alias row followed",
        4,
        "survey/adapter-surface-10.2.1.tsv and src/adcp/types/legacy_names.py -- the join was "
        "not re-run against the names this emission spells. "
        "media-buy/create-media-buy-response.json#/oneOf/2 was CreateMediaBuyResponseSubmitted "
        "at a177b7bcc and is CreateMediaBuyResponseAsync now; "
        "refine_proposals_response.Completed is Finalized; adcp.types.Setup is gone",
        "WITNESS REPLAYED AT BOTH COMMITS: the class at SchemaRef(document="
        "'media-buy/create-media-buy-response.json', pointer='#/oneOf/2') answers to "
        "CreateMediaBuyResponseSubmitted at a177b7bcc and to CreateMediaBuyResponseAsync at "
        "7aaeb36a2, and the arm's `title` is CreateMediaBuySubmitted in BOTH bundles -- so "
        "the document did not move and the spelling did",
        _sig(
            "cannot import name 'CreateMediaBuyResponseSubmitted'",
            "cannot import name 'BuildCreativeResponseSubmitted'",
            "cannot import name 'Completed' from 'adcp.types._schemas.media_buy"
            ".refine_proposals_response'",
            "cannot import name 'Setup' from 'adcp.types'",
            "cannot import name 'UniversalMacro3'",
            "assert [] == ['BuildCreati...nseSubmitted']",
            "GetProductsSubmittedResponse is a branch",
        ),
    ),
    (
        "upstream's tests are keyed on upstream's generator-NUMBERED class names",
        2,
        "tests/test_async_result_dispatch.py, tests/test_adcp_3_3_0_adoption.py, "
        "tests/test_response_status_gating.py -- CreateMediaBuyResponse1, PostalArea1, "
        "ListProductsResponse1, CreateMediaBuySuccess, GetProductsAsyncWorking. CLAUDE.md "
        "'Codegen variant numbering is unstable' and 'a name that existed before is a mapping "
        "question'",
        "every one of these files at HEAD is BYTE-IDENTICAL to e4af7b081's copy and has no "
        "copy at a177b7bcc, so the assertion is upstream's own and was never green here",
        _sig(
            "== 'CreateMediaBuyResponse1'",
            "cannot import name 'ListProductsResponse1'",
            "has no attribute 'PostalArea1'",
            "KeyError: 'CreateMediaBuySuccess'",
            "== 'CreateMediaBuyWorking'",
        ),
    ),
    # -- upstream machinery our tree replaced --------------------------------------------
    (
        "upstream v10 machinery our tree replaced, imported at module scope by its own tests",
        2,
        "scripts/post_generate_fixes.py, adcp.types.base.OmitUnsetDefault / "
        "null_admitting_fields / is_omit_unset_default, adcp.types.aliases"
        ".macro_declaration_model -- all present at e4af7b081, none in our tree",
        "all six importing test files are byte-identical to upstream's and absent from "
        "a177b7bcc, and each red is a module-scope ImportError at collection, so the test "
        "never ran here",
        _sig(
            "cannot import name 'post_generate_fixes' from 'scripts'",
            "cannot import name 'OmitUnsetDefault'",
            "cannot import name 'null_admitting_fields'",
            "cannot import name 'is_omit_unset_default'",
            "cannot import name 'macro_declaration_model'",
        ),
    ),
    (
        "upstream's test needs the adcp-reporting-storage extra, which this environment does "
        "not install",
        2,
        "tests/test_reporting_storage_facade.py -- `adcp.storage:postgres ships in "
        "adcp-reporting-storage` is the SDK's own guidance, raised as designed",
        "the file is byte-identical to upstream's and absent from a177b7bcc; the message is "
        "the facade's own install hint and names no defect in the tree",
        _file("tests/test_reporting_storage_facade.py"),
    ),
    (
        "upstream v10 makes the WIRE NAME the default of model_dump (#1615); our "
        "AdCPBaseModel still defaults to the Python name",
        2,
        "src/adcp/types/base.py -- model_dump/model_dump_json do not default by_alias=True; "
        "tests/test_dump_wire_names.py declares its own `_Aliased(AdCPBaseModel)` with "
        "Field(alias='$schema') and Field(alias='pass') and asserts the dump writes $schema "
        "and pass",
        "the test model is declared IN THE TEST, so no document and no emitted class is "
        "involved -- the subject is AdCPBaseModel's dump default alone. base.py is "
        "byte-identical a177b7bcc..7aaeb36a2 and the file is byte-identical to upstream's, "
        "absent from a177b7bcc; its own docstring cites upstream #1615 and 'SDK 10 makes the "
        "wire name the default'",
        _file("tests/test_dump_wire_names.py"),
    ),
    (
        "upstream v10's served-version negotiation sends get_principal / request_account "
        "where our client sends get_adcp_capabilities twice",
        2,
        "tests/test_negotiate_from_served_version.py -- the fake seller records only "
        "['get_adcp_capabilities', 'get_adcp_capabilities']; the negotiation that would send "
        "the second tool is upstream 10.2.1's (its TS-17 case) and our src/adcp/client.py "
        "negotiation path does not reach it",
        "the file is byte-identical to e4af7b081's and has no copy at a177b7bcc, so every "
        "nodeid is `absent` from the baseline and was never green here; the assertion is "
        "about which TOOL the client sent and names no document",
        _file("tests/test_negotiate_from_served_version.py"),
    ),
    (
        "upstream's async task-type dispatch tests read a BARE union; ours is a parent class "
        "whose branches are subclasses",
        2,
        "tests/test_async_result_dispatch.py -- `flatten(AdcpAsyncResponseData, [])` returns "
        "the PARENT among the branches, so `test_every_branch_of_the_union_is_attributed` "
        "reports ['AdCPAsyncResponseData'] unattributed; the same file asserts "
        "type(...).__name__ == 'CreateMediaBuyResponse1'. CLAUDE.md 'A UNION IS A PARENT AND "
        "ITS BRANCHES ARE SUBCLASSES' is the contract the test does not know",
        "the file is byte-identical to e4af7b081's and absent from a177b7bcc, and the shape "
        "it reads is upstream's `RootModel[A | B]` and not this emitter's base-plus-children",
        _file("tests/test_async_result_dispatch.py"),
    ),
    # -- the reporting documents ----------------------------------------------------------
    (
        "3.3's reporting-subscription, reporting-delivery-offering and principal documents moved",
        1,
        "schemas/cache/3.3/core/reporting-delivery-offering.json gains standard_dimensions, "
        "unmapped_dimensions, dimension_systems and available_from and requires "
        "method/method.provider; core/reporting-subscription.json is 3.3-only; "
        "selector.dimensions no longer admits 'device'; scope carries min/maxProperties; "
        "AgentReportingDestinationState.setup is required when state='action_required'",
        "every red here is a pydantic refusal naming the moved node "
        "(ReportingDeliveryOffering.method, .method.provider, : enum; "
        "SyncPrincipalRequest.configuration.reporting_subscriptions.0.scope: "
        "min/maxProperties, .destination: required; "
        "ReportingSubscriptionState.prior_versions: dependencies), and 14 of the 16 are "
        "`absent` from the baseline -- the test arrived with the merge, written for 3.3",
        _sig(
            "ReportingDeliveryOffering",
            "ReportingSubscriptionState",
            "ValidationError ReportingSubscription",
            "SyncPrincipalRequest.configuration.reporting_subscriptions",
            "AgentReportingDestinationState",
            "ReliableReportingServiceError",
            "ReportingSourceConformanceError",
        ),
    ),
    (
        "upstream's 3.3 reporting-subscription suite arrived with the merge -- the KIND is "
        "settled and the per-red document is unread",
        2,
        "tests/test_principal_reporting_subscriptions.py, "
        "tests/test_reporting_subscription_{beta3_engine,beta4,facade,consumer,"
        "dimension_systems}.py, tests/test_reporting_{test_kit,reference_seller,33_rules,"
        "agent_catalog}.py, tests/conformance/reporting/test_reporting_finality_siblings.py "
        "-- all of core/reporting-subscription.json, which is 3.3-only",
        "every file here is BYTE-IDENTICAL to e4af7b081's and has no copy at a177b7bcc, so "
        "the nodeid is `absent` from the baseline and cannot be a regression. What is NOT "
        "established is which of the 3.3 reporting documents each payload comparison turns "
        "on: that is one document reading per red and is the work this row defers",
        _file(
            "tests/test_principal_reporting_subscriptions.py",
            "tests/test_reporting_subscription_beta3_engine.py",
            "tests/test_reporting_subscription_beta4.py",
            "tests/test_reporting_subscription_facade.py",
            "tests/test_reporting_subscription_consumer.py",
            "tests/test_reporting_subscription_dimension_systems.py",
            "tests/test_reporting_test_kit.py",
            "tests/test_reporting_reference_seller.py",
            "tests/conformance/reporting/test_reporting_finality_siblings.py",
        ),
    ),
    # -- our own derived artefacts and surface gates --------------------------------------
    (
        "a derived artefact or surface gate the re-emission invalidated, nothing re-recorded",
        4,
        "CLAUDE.md's instrument map (test_instrument_map_is_current), "
        "survey/union-census-3.2.tsv (test_union_census_is_current), the public-API snapshot "
        "(test_public_api), adcp.types.__all__ against its TYPE_CHECKING block "
        "(test_the_facade_is_annotatable), test_every_public_path_names_a_document, "
        "test_one_name_one_module, test_lazy_types, test_protocol_envelope_inheritance, "
        "test_scalar_roots, test_legacy_surface_names_every_branch",
        "each of these files is byte-identical to ours at a177b7bcc and each red is the gate "
        "reporting its own artefact stale -- so the input moved and the record did not. They "
        "also SURVIVE the capabilities probe (test-results/t2-probe/with-probe.log keeps 13 "
        "failures, 10 of them here), which is how they are told apart from cause 3",
        _file(
            "tests/test_instrument_map_is_current.py",
            "tests/test_union_census_is_current.py",
            "tests/test_public_api.py",
            "tests/test_the_facade_is_annotatable.py",
            "tests/test_every_public_path_names_a_document.py",
            "tests/test_one_name_one_module.py",
            "tests/test_lazy_types.py",
            "tests/test_protocol_envelope_inheritance.py",
            "tests/test_scalar_roots.py",
            "tests/test_legacy_surface_names_every_branch.py",
            "tests/test_two_words_two_subjects.py",
            "tests/test_one_name_one_path.py",
            "tests/test_public_words_resolve.py",
            "tests/test_codegen_invariants.py",
            "tests/test_freezegun_models.py",
        ),
    ),
)


def _provenance(files: list[str]) -> dict[str, str]:
    """For each test file: is HEAD's copy upstream's, ours pre-merge, or neither?

    **THE FACT THAT SEPARATES "WE BROKE IT" FROM "UPSTREAM'S TEST ARRIVED", and a baseline
    verdict of ``green`` does NOT carry it.**  A file present at both commits can still have
    been replaced by upstream's copy in the merge, in which case the nodeid that was green is
    not the test that is red.  Measured on this run: 230 of 367 reds sit in a file
    byte-identical to ``e4af7b081``'s.
    """
    answer: dict[str, str] = {}
    for one in files:
        blobs = {}
        for name, rev in (("head", "HEAD"), ("ours", PRE_MERGE), ("up", UPSTREAM)):
            got = subprocess.run(
                ["git", "-C", str(REPO), "rev-parse", f"{rev}:{one}"],
                capture_output=True,
                text=True,
            )
            blobs[name] = got.stdout.strip() if got.returncode == 0 else None
        if blobs["head"] is not None and blobs["head"] == blobs["up"]:
            answer[one] = "upstream-verbatim"
        elif blobs["head"] is not None and blobs["head"] == blobs["ours"]:
            answer[one] = "ours-unchanged"
        else:
            answer[one] = "merged-or-edited"
    return answer


def _verdict(nodeid: str, where: str, was_green: set[str], was_red: set[str]) -> str:
    """What this nodeid did at the baseline -- by id for a test, by PREFIX for a file."""
    if where == "collect":
        under = nodeid + "::"
        if any(one.startswith(under) for one in was_green):
            return "green"
        if any(one.startswith(under) for one in was_red):
            return "red"
        return "absent"
    if nodeid in was_green:
        return "green"
    if nodeid in was_red:
        return "red"
    return "absent"


def classify(nodeid: str, sig: str, evidence: str) -> int:
    """The index of the first rule that answers for this red, or ``len(RULES)``."""
    for index, (_, _, _, _, predicate) in enumerate(RULES):
        if predicate(nodeid, sig, evidence):
            return index
    return len(RULES)


def _main() -> int:
    parse = argparse.ArgumentParser(description=__doc__)
    parse.add_argument("--report", type=pathlib.Path, default=REPORT)
    parse.add_argument(
        "--baseline",
        type=pathlib.Path,
        required=True,
        help=f"the pre-merge run's report.json (ours at {PRE_MERGE})",
    )
    parse.add_argument("--out", type=pathlib.Path, default=OUT)
    ns = parse.parse_args()
    ns.out = ns.out if ns.out.is_absolute() else (pathlib.Path.cwd() / ns.out).resolve()

    held = json.loads(ns.report.read_text(encoding="utf-8"))
    outcomes, reds, _ = read(ns.report)
    was_outcomes, was_reds, was_passed = read(ns.baseline)
    was_red_ids = {one for one, _, _, _ in was_reds}

    # ``read`` returns (nodeid, where, longrepr, everything); keep ``where`` for the verdict.
    entries: list[dict[str, Any]] = []
    for nodeid, where, text, evidence in reds:
        _, sig = signature(nodeid, text)
        index = classify(nodeid, sig, evidence)
        cause, kind, points_at, proof = (
            RULES[index][:4]
            if index < len(RULES)
            else ("UNCLASSIFIED", -1, "", "no rule of this table answers for it")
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

    prov = _provenance(sorted({one["file"] for one in entries}))
    for one in entries:
        one["test_file"] = prov[one["file"]]

    ns.out.mkdir(parents=True, exist_ok=True)
    columns = (
        "nodeid",
        "where",
        "baseline",
        "test_file",
        "kind",
        "cause",
        "signature",
        "points_at",
    )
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
            else ("UNCLASSIFIED", -1, "", "no rule of this table answers for it")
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

    tsv_columns = (
        "reds",
        "tests",
        "files",
        "signatures",
        "kind",
        "baseline_green",
        "baseline_red",
        "baseline_absent",
        "file_upstream_verbatim",
        "file_ours_unchanged",
        "file_merged",
        "cause",
        "points_at",
    )
    (ns.out / "causes.tsv").write_text(
        "\t".join(tsv_columns)
        + "\n"
        + "".join(
            "\t".join(str(row[column]).replace("\t", " ") for column in tsv_columns) + "\n"
            for row in sorted(rows, key=lambda row: -row["reds"])
        ),
        encoding="utf-8",
    )

    by_kind: collections.Counter[int] = collections.Counter(one["kind"] for one in entries)
    summary = {
        "report": str(ns.report),
        "baseline": str(ns.baseline),
        "head_summary": held.get("summary"),
        "head_collect_errors": outcomes["collect-error"],
        "baseline_summary": {
            "passed": was_outcomes["passed"],
            "failed": was_outcomes["failed"] + was_outcomes["error"],
            "collect_errors": was_outcomes["collect-error"],
            "skipped": was_outcomes["skipped"],
        },
        "reds_in_report": len(reds),
        "reds_in_table": sum(row["reds"] for row in rows),
        "by_kind": {str(kind): count for kind, count in sorted(by_kind.items())},
        "by_test_file_provenance": dict(collections.Counter(one["test_file"] for one in entries)),
        "causes": rows,
    }
    (ns.out / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=False) + "\n", encoding="utf-8"
    )

    head = held.get("summary") or {}
    print(
        f"HEAD      {ns.report}: {head.get('passed', 0)} passed, "
        f"{head.get('failed', 0)} failed, {outcomes['collect-error']} collect-errors, "
        f"{head.get('error', 0)} errors  = {len(reds)} red entries"
    )
    print(
        f"BASELINE  {ns.baseline}: {was_outcomes['passed']} passed, "
        f"{was_outcomes['failed'] + was_outcomes['error']} failed, "
        f"{was_outcomes['collect-error']} collect-errors"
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
    for kind, count in sorted(by_kind.items()):
        print(f"  kind {kind}: {count}")
    print()
    for name in ("reds.tsv", "causes.tsv", "summary.json"):
        print(f"written: {ns.out / name}")

    if summary["reds_in_table"] != summary["reds_in_report"]:
        print(
            f"\nTHE TABLE DOES NOT ADD UP: {summary['reds_in_table']} rows against "
            f"{summary['reds_in_report']} red entries"
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
