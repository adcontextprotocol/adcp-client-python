"""Reporting-webhook operation_id: registration, storage, and scheduled delivery."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import httpx
import pytest
from jsonschema import Draft7Validator, FormatChecker
from pydantic import ValidationError

from adcp.types import (
    AcceptProposalRequest as CurrentAcceptProposalRequest,
)
from adcp.types import (
    BuyProductsRequest,
    ControlMediaBuyRequest,
    CreateMediaBuyRequest,
    McpWebhookPayload,
    MediaBuyDeliveryWebhookResult,
    PushNotificationConfig,
    ReportingWebhook,
    UpdateMediaBuyRequest,
)
from adcp.validation.schema_loader import get_named_validator, get_portable_schema
from adcp.validation.version import resolve_bundle_key
from adcp.webhooks import (
    REPORTING_WEBHOOK_OPERATION_ID_MISSING,
    ReportingWebhookOperationIdMissingError,
    WebhookSender,
    create_mcp_webhook_payload,
    create_media_buy_delivery_webhook_payload,
    deliver,
)

_AUTHENTICATION = {
    "schemes": ["Bearer"],
    "credentials": "buyer-reporting-token-1234567890",
}

_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def test_reporting_webhook_states_seven_properties_and_operation_id_is_one() -> None:
    """`operation_id` IS a field here, because bundle 3.3 states it.

    `core/reporting-webhook.json` in bundle 3.3 states
    `url, operation_id, token, authentication, signing_profile,
    reporting_frequency, requested_metrics`, so those are the class's fields.
    Two of the seven arrive with 3.3: `operation_id` and `signing_profile`, both
    `x-added-in: 3.3.0`. The same revision drops `authentication` from `required`
    -- the document requires `url` and `reporting_frequency` and nothing else --
    and forbids `authentication` beside `signing_profile` through a root
    `not: {required: [authentication, signing_profile]}`.

    What stood here asserted five properties against bundle 3.2, where the key
    reached the class as an extra under `additionalProperties: true`. The owner's
    ruling that the SDK cannot use a field no document states (`CLAUDE.md`, on
    `reporting_webhook.operation_id`) pointed the other way at that pin, and 3.3
    reverses the premise rather than the ruling: the document states the key, so
    the class carries it.

    `operation_id` is optional, so a registration that leaves it unset leaves the
    key off its dump -- the `None`-is-absence rule, which governs a property the
    document STATES.
    """
    webhook = ReportingWebhook(
        url="https://buyer.example/reporting",
        authentication=_AUTHENTICATION,
        reporting_frequency="daily",
    )

    assert set(ReportingWebhook.model_fields) == {
        "url",
        "operation_id",
        "token",
        "authentication",
        "signing_profile",
        "reporting_frequency",
        "requested_metrics",
    }
    assert ReportingWebhook.model_json_schema()["required"] == ["url", "reporting_frequency"]
    assert webhook.model_extra == {}
    assert webhook.operation_id is None
    assert "operation_id" not in webhook.model_dump()


def test_authentication_and_signing_profile_are_refused_together() -> None:
    """3.3's root `not` keyword forbids the legacy block beside the profile.

    `core/reporting-webhook.json` states
    `not: {required: [authentication, signing_profile]}`, which the emission
    carries as `ForbiddenGroups((('authentication', 'signing_profile'),))`.
    `strict_validate` is where that rule is graded.
    """
    base = {
        "url": "https://buyer.example/reporting",
        "reporting_frequency": "daily",
    }
    ReportingWebhook.strict_validate({**base, "authentication": _AUTHENTICATION})
    ReportingWebhook.strict_validate({**base, "signing_profile": "adcp/webhook-signing/v1"})
    with pytest.raises(ValidationError):
        ReportingWebhook.strict_validate(
            {
                **base,
                "authentication": _AUTHENTICATION,
                "signing_profile": "adcp/webhook-signing/v1",
            }
        )


@pytest.mark.parametrize("operation_id", ["op_reporting_001", "a" * 255, "buyer.stream:1-2"])
def test_reporting_operation_id_round_trips(operation_id: str) -> None:
    webhook = ReportingWebhook(
        url="https://buyer.example/reporting?route=opaque",
        authentication=_AUTHENTICATION,
        reporting_frequency="daily",
        operation_id=operation_id,
    )
    assert webhook.operation_id == operation_id
    assert webhook.model_dump(mode="json")["operation_id"] == operation_id
    restored = ReportingWebhook.model_validate_json(webhook.model_dump_json())
    assert restored.operation_id == operation_id


@pytest.mark.parametrize("operation_id", ["", "a" * 256, "has spaces", "a/b", 123])
def test_reporting_webhook_refuses_an_operation_id_the_document_refuses(
    operation_id: object,
) -> None:
    """Bundle 3.3 constrains the value, so the class and the document agree on it.

    Measured over `core/reporting-webhook.json` in bundle 3.3:

        properties: authentication, operation_id, reporting_frequency,
                    requested_metrics, signing_profile, token, url
        required:   url, reporting_frequency
        operation_id: type string, minLength 1, maxLength 255,
                      pattern ^[A-Za-z0-9_.:-]{1,255}$

    All three graders refuse each of these values -- the class on construction,
    `strict_validate`, and the bundled Draft7 validator -- so the class is neither
    wider nor narrower than its document here.

    What stood here asserted that nothing constrains the value, which held at the
    3.2 pin where the key reached the class as an extra under
    `additionalProperties: true`. 3.3 states the key, so the premise is gone.
    `test_reporting_operation_id_round_trips` grades the values the document admits.
    """
    base = {
        "url": "https://buyer.example/reporting",
        "authentication": _AUTHENTICATION,
        "reporting_frequency": "daily",
    }
    with pytest.raises(ValidationError):
        ReportingWebhook.model_validate({**base, "operation_id": operation_id})
    with pytest.raises(ValidationError):
        ReportingWebhook.strict_validate({**base, "operation_id": operation_id})
    validator = get_named_validator("core/reporting-webhook.json", version="3.3")
    assert validator is not None
    errors = list(validator.iter_errors({**base, "operation_id": operation_id}))
    assert [list(error.path) for error in errors] == [["operation_id"]] * len(errors)
    assert errors


def test_a_trailing_newline_divides_the_class_from_the_bundled_validator() -> None:
    """One value of the pattern splits the two graders, and the regex engine is why.

    `'a\\n'` is admitted by the class and by `strict_validate`, and refused by the
    bundled Draft7 validator with
    `'a\\n' does not match '^[A-Za-z0-9_.:-]{1,255}$'`. The cause is the anchor:
    Python's `re` matches `$` before a trailing newline and ECMA-262 does not.

    The divergence is not 3.3's. `constraints.py` binds one annotation for this
    pattern and `core/push-notification-config.json` already carried it at the 3.2
    pin, so the same split holds there. No `__adcp_approximations__` entry on
    `ReportingWebhook` declares it; the three entries it carries are all on `url`.
    This test records the measurement so the pair cannot diverge further unseen.
    """
    base = {
        "url": "https://buyer.example/reporting",
        "authentication": _AUTHENTICATION,
        "reporting_frequency": "daily",
    }
    assert ReportingWebhook.model_validate({**base, "operation_id": "a\n"}).operation_id == "a\n"
    assert ReportingWebhook.strict_validate({**base, "operation_id": "a\n"}).operation_id == "a\n"

    validator = get_named_validator("core/reporting-webhook.json", version="3.3")
    assert validator is not None
    refusals = list(validator.iter_errors({**base, "operation_id": "a\n"}))
    assert [error.validator for error in refusals] == ["pattern"]


def test_reporting_operation_id_none_is_absence_and_leaves_the_key_off_the_dump() -> None:
    """A `None` passed here reads as an absent field, not as a supplied key.

    The `None`-is-absence rule (`rebuild-plan.md` §2, decision index) governs a
    property the document STATES, and 3.3's `core/reporting-webhook.json` states
    `operation_id`. So the key leaves no trace on the dump and nothing lands in
    `model_extra`. This reverses the 3.2 reading, under which the key was an extra
    the class carried verbatim, null included.
    """
    webhook = ReportingWebhook(
        url="https://buyer.example/reporting",
        authentication=_AUTHENTICATION,
        reporting_frequency="daily",
        operation_id=None,
    )
    assert webhook.operation_id is None
    assert webhook.model_extra == {}
    assert "operation_id" not in json.loads(webhook.model_dump_json())


_ACCOUNT = {"brand": {"domain": "example.com"}, "operator": "agency.example"}
_REQUEST_CASES = [
    (
        CurrentAcceptProposalRequest,
        "accept_proposal",
        {"proposal_id": "proposal-1", "proposal_terms_digest": "sha256:" + "x" * 43},
    ),
    (
        BuyProductsRequest,
        "buy_products",
        {
            "feed_version": "feed-1",
            "purchases": [{"product_id": "product-1", "pricing_option_id": "price-1"}],
            "start_time": "2026-10-01T00:00:00Z",
            "end_time": "2026-10-31T23:59:59Z",
        },
    ),
    (ControlMediaBuyRequest, "control_media_buy", {"media_buy_id": "buy-1", "revision": 1}),
    (
        CreateMediaBuyRequest,
        "create_media_buy",
        {
            "brand": {"domain": "example.com"},
            "start_time": "2026-10-01T00:00:00Z",
            "end_time": "2026-10-31T23:59:59Z",
            "packages": [
                {"product_id": "product-1", "pricing_option_id": "price-1", "budget": 100.0}
            ],
        },
    ),
    (UpdateMediaBuyRequest, "update_media_buy", {"media_buy_id": "buy-1"}),
]


@pytest.mark.parametrize("model,tool,params", _REQUEST_CASES)
@pytest.mark.parametrize("operation_id", [None, "op_reporting_001"])
def test_all_registration_requests_preserve_optional_reporting_id(
    model: Any, tool: str, params: dict[str, Any], operation_id: str | None
) -> None:
    registration = {
        "url": "https://buyer.example/reporting",
        "authentication": _AUTHENTICATION,
        "reporting_frequency": "daily",
    }
    if operation_id is not None:
        registration["operation_id"] = operation_id
    request = model(
        **params,
        adcp_version="3.2",
        account=_ACCOUNT,
        idempotency_key="reporting_request_001",
        reporting_webhook=registration,
    )
    # 3.3's registration document STATES the key, so it is read off the field and
    # an unsupplied value reads as absence -- `None` on the class, and no key on
    # the dump. The 3.2 request schema admits the key under its own
    # `additionalProperties: true`, which is why the pinned grader stays quiet.
    assert request.reporting_webhook.operation_id == operation_id
    dumped = request.model_dump(mode="json")
    assert dumped["reporting_webhook"].get("operation_id") == operation_id
    assert request.reporting_webhook.model_extra == {}
    schema = get_portable_schema(tool, "request", version="3.2")
    assert schema is not None
    Draft7Validator(schema, format_checker=FormatChecker()).validate(dumped)
    restored = model.model_validate_json(request.model_dump_json())
    assert restored.reporting_webhook.operation_id == operation_id


@pytest.mark.parametrize("model,tool,params", _REQUEST_CASES)
def test_nested_registration_grades_the_registration_document_at_the_parent(
    model: Any, tool: str, params: dict[str, Any]
) -> None:
    """A parent conjoins the registration document's own constraint.

    Requiredness and value constraints are both conjunctions. None of these five
    request documents adds anything at `reporting_webhook`, but
    `core/reporting-webhook.json` states `operation_id`'s pattern in 3.3, so the
    parent refuses `'invalid value'` at the nested position and admits a
    conforming value through nested construction, through the parent's dump, and
    past the pinned request schema.

    What stood here expected the value to ride through unrefused, which held at the
    3.2 pin where the registration document stated no such property.
    """
    registration = {
        "url": "https://buyer.example/reporting",
        "authentication": _AUTHENTICATION,
        "reporting_frequency": "daily",
    }
    with pytest.raises(ValidationError):
        model(
            **params,
            adcp_version="3.2",
            account=_ACCOUNT,
            idempotency_key="reporting_request_001",
            reporting_webhook={**registration, "operation_id": "invalid value"},
        )

    request = model(
        **params,
        adcp_version="3.2",
        account=_ACCOUNT,
        idempotency_key="reporting_request_001",
        reporting_webhook={**registration, "operation_id": "buyer.stream:1-2"},
    )
    assert request.reporting_webhook.operation_id == "buyer.stream:1-2"
    dumped = request.model_dump(mode="json")
    assert dumped["reporting_webhook"]["operation_id"] == "buyer.stream:1-2"
    schema = get_portable_schema(tool, "request", version="3.2")
    assert schema is not None
    Draft7Validator(schema, format_checker=FormatChecker()).validate(dumped)


_DELIVERY_REPORT = {
    "notification_type": "scheduled",
    "sequence_number": 3,
    "reporting_period": {
        "start": "2026-10-01T00:00:00Z",
        "end": "2026-10-02T00:00:00Z",
    },
    "currency": "USD",
    "media_buy_deliveries": [
        {
            "media_buy_id": "mb_001",
            "status": "active",
            "totals": {"impressions": 1000, "spend": 45.0},
            "by_package": [],
        }
    ],
}


def _validate_wire_delivery_webhook(body: bytes) -> dict[str, Any]:
    """Validate the posted bytes against the pinned bundle, envelope and result."""
    wire = json.loads(body)
    for path, value in (
        ("core/mcp-webhook-payload.json", wire),
        ("media-buy/media-buy-delivery-webhook-result.json", wire["result"]),
    ):
        validator = get_named_validator(path, version="3.2")
        assert validator is not None
        validator.validate(value)
    return wire


def test_both_registration_documents_state_the_same_operation_id_constraints() -> None:
    """Each of the two registration documents states the key, under one form.

    `core/push-notification-config.json` states `operation_id` with the 1-255
    `[A-Za-z0-9_.:-]` form, and 3.3's `core/reporting-webhook.json` states the
    same four keywords. The emission binds one annotation for the pair, so the two
    classes carry an identical field and a buyer reads one contract at both
    registration channels.

    The two keys stay independent values. The reporting document says so in its
    own words: the member "is independent of any `push_notification_config.
    operation_id` on the same request".

    What stood here asserted the reporting document states the key nowhere, which
    held at the 3.2 pin.
    """
    push_schema = PushNotificationConfig.model_json_schema()["properties"]["operation_id"]
    reporting_schema = ReportingWebhook.model_json_schema()["properties"]["operation_id"]
    keywords = ("type", "minLength", "maxLength", "pattern")
    stated = {
        "type": "string",
        "minLength": 1,
        "maxLength": 255,
        "pattern": "^[A-Za-z0-9_.:-]{1,255}$",
    }
    assert {key: push_schema[key] for key in keywords} == stated
    assert {key: reporting_schema[key] for key in keywords} == stated

    assert "independent of any `push_notification_config.operation_id`" in str(
        ReportingWebhook.model_fields["operation_id"].description
    )


def test_reporting_operation_id_json_null_reads_as_absence_and_strict_refuses_it() -> None:
    """A JSON null reaches the class as absence and `strict_validate` refuses it.

    3.3 states the field, so both registration channels answer a null the same
    way: the class reads it as absence, which is the ergonomic surface, and the
    refusal lives in `strict_validate` (the owner, 2026-11-26, on the removal of
    `OmittedNotNull`). The document refuses it too -- `type: string` admits no
    null -- so the wire grader and `strict_validate` agree.

    What stood here admitted the null on the reporting side, against the 3.2 pin
    where the key was an extra under `additionalProperties: true`.
    """
    base = {
        "url": "https://buyer.example/reporting",
        "authentication": _AUTHENTICATION,
        "reporting_frequency": "daily",
    }
    assert ReportingWebhook.model_validate_json(json.dumps(base)).model_extra == {}
    nulled = ReportingWebhook.model_validate_json(json.dumps({**base, "operation_id": None}))
    assert nulled.operation_id is None
    assert nulled.model_extra == {}
    assert "operation_id" not in nulled.model_dump()
    with pytest.raises(ValidationError):
        ReportingWebhook.strict_validate({**base, "operation_id": None})

    # The push document DOES state the field, and there a `null` is refused -- by
    # ``strict_validate``, which is where the refusal moved when ``OmittedNotNull`` was
    # removed (the owner, 2026-11-26).  The class reads the `None` as absence, which is the
    # ergonomic surface, and the key is left off its dump.
    pushed = PushNotificationConfig.model_validate_json(
        json.dumps({"url": "https://buyer.example/push", "operation_id": None})
    )
    assert pushed.operation_id is None
    assert "operation_id" not in pushed.model_dump()
    with pytest.raises(ValidationError):
        PushNotificationConfig.strict_validate(
            {"url": "https://buyer.example/push", "operation_id": None}
        )


@pytest.mark.asyncio
async def test_stored_registration_correlates_delivery_and_retry(tmp_path: Path) -> None:
    registration = ReportingWebhook(
        url="https://buyer.example/reporting?operation_id=do-not-parse-this",
        authentication=_AUTHENTICATION,
        reporting_frequency="daily",
        operation_id="op_reporting_001",
        token="buyer-reporting-echo-token",
    )
    stored = tmp_path / "registration.json"
    stored.write_text(registration.model_dump_json())
    restored = json.loads(stored.read_text())
    received: list[bytes] = []

    def receive(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == str(registration.url)
        assert request.headers["authorization"] == "Bearer buyer-reporting-token-1234567890"
        payload = McpWebhookPayload.model_validate_json(request.content)
        assert payload.operation_id == "op_reporting_001"
        assert payload.task_type.value == "media_buy_delivery"
        assert payload.status.value == "completed"
        received.append(request.content)
        return httpx.Response(200)

    async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as client:
        async with WebhookSender.from_bearer_token(
            _AUTHENTICATION["credentials"], client=client
        ) as sender:
            prepared = sender.prepare_media_buy_delivery(
                registration=restored,
                task_id="delivery_report_mb_001_000003",
                result=_DELIVERY_REPORT,
            )
            assert (await sender.send_prepared(prepared)).ok
            assert (await sender.send_prepared(prepared)).ok
    assert received[0] == received[1]
    wire = _validate_wire_delivery_webhook(received[0])
    assert wire["operation_id"] == "op_reporting_001"
    assert wire["token"] == "buyer-reporting-echo-token"
    # AdCP 3.3.0-beta.3: the result carries its task status.
    assert wire["result"] == {"status": "completed", **_DELIVERY_REPORT}
    assert wire["idempotency_key"] != wire["operation_id"]
    # Point-in-time delivery events carry no notification_id.
    assert "notification_id" not in wire


@pytest.mark.asyncio
@pytest.mark.filterwarnings("ignore::DeprecationWarning")
async def test_legacy_deliver_echoes_registered_operation_id() -> None:
    registration = ReportingWebhook(
        url="https://buyer.example/reporting",
        authentication=_AUTHENTICATION,
        reporting_frequency="daily",
        operation_id="op_reporting_legacy",
    )
    received: list[httpx.Request] = []

    def receive(request: httpx.Request) -> httpx.Response:
        received.append(request)
        return httpx.Response(204)

    async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as client:
        response = await deliver(
            registration,
            create_media_buy_delivery_webhook_payload(
                registration, task_id="delivery_report_000001", result=_DELIVERY_REPORT
            ),
            client=client,
        )
    assert response.status_code == 204
    wire = _validate_wire_delivery_webhook(received[0].content)
    assert wire["operation_id"] == "op_reporting_legacy"
    assert received[0].headers["authorization"] == f"Bearer {_AUTHENTICATION['credentials']}"


@pytest.mark.asyncio
async def test_scheduled_sends_skip_and_flag_registrations_without_operation_id(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A legacy registration is suppressed and flagged, never given a minted ID."""
    legacy = {
        "url": "https://buyer.example/reporting/mb_legacy?op=not-a-source",
        "authentication": _AUTHENTICATION,
        "reporting_frequency": "daily",
    }
    current = {**legacy, "url": "https://buyer.example/reporting", "operation_id": "op_current"}
    received: list[dict[str, Any]] = []
    skipped: list[ReportingWebhookOperationIdMissingError] = []

    def receive(request: httpx.Request) -> httpx.Response:
        received.append(json.loads(request.content))
        return httpx.Response(200)

    caplog.set_level(logging.WARNING, logger="adcp.webhooks")
    async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as client:
        async with WebhookSender.from_bearer_token(
            _AUTHENTICATION["credentials"], client=client
        ) as sender:
            # A seller's scheduler loop over stored registrations.
            for media_buy_id, stored in (("mb_legacy", legacy), ("mb_current", current)):
                report = {
                    **_DELIVERY_REPORT,
                    "media_buy_deliveries": [
                        {
                            **_DELIVERY_REPORT["media_buy_deliveries"][0],
                            "media_buy_id": media_buy_id,
                        }
                    ],
                }
                try:
                    result = await sender.send_media_buy_delivery(
                        registration=stored,
                        task_id=f"delivery_report_{media_buy_id}",
                        result=report,
                    )
                except ReportingWebhookOperationIdMissingError as exc:
                    skipped.append(exc)
                    continue
                assert result.ok

    assert [payload["operation_id"] for payload in received] == ["op_current"]
    assert len(skipped) == 1
    assert skipped[0].code == REPORTING_WEBHOOK_OPERATION_ID_MISSING
    assert skipped[0].media_buy_ids == ("mb_legacy",)
    [record] = [r for r in caplog.records if r.name == "adcp.webhooks"]
    assert record.levelno == logging.WARNING
    assert record.adcp_event == REPORTING_WEBHOOK_OPERATION_ID_MISSING  # type: ignore[attr-defined]
    assert record.task_type == "media_buy_delivery"  # type: ignore[attr-defined]
    assert record.notification_type == "scheduled"  # type: ignore[attr-defined]
    assert record.media_buy_ids == ("mb_legacy",)  # type: ignore[attr-defined]
    rendered = record.getMessage() + str(skipped[0])
    assert "buyer.example" not in rendered
    assert _AUTHENTICATION["credentials"] not in rendered


def test_typed_registration_without_operation_id_is_refused() -> None:
    registration = ReportingWebhook(
        url="https://buyer.example/reporting",
        authentication=_AUTHENTICATION,
        reporting_frequency="daily",
    )
    with pytest.raises(ReportingWebhookOperationIdMissingError):
        create_media_buy_delivery_webhook_payload(
            registration,
            task_id="delivery_report_000001",
            result=MediaBuyDeliveryWebhookResult.model_validate(_DELIVERY_REPORT),
        )


def test_generic_mcp_builder_omits_terminal_id_only_for_delivery_reports() -> None:
    delivery = create_mcp_webhook_payload(
        task_id="delivery_report_000001",
        status="completed",
        task_type="media_buy_delivery",
        operation_id="op_reporting_001",
        result=_DELIVERY_REPORT,
    )
    task = create_mcp_webhook_payload(
        task_id="task_001",
        status="completed",
        task_type="create_media_buy",
        operation_id="op_task_001",
    )
    assert delivery.notification_id is None
    assert task.notification_id == "task_001.terminal"


def test_beta6_versioned_request_schema_preserves_reporting_operation_id() -> None:
    """The beta.6 bundle requires `operation_id`; the 3.2 release does not state it.

    `3.2.0-beta.6` is the one 3.2 bundle in `schemas/cache` whose
    `core/reporting-webhook.json` carries the key, and it carries it as required.
    3.3 carries it as optional, which is where the pinned class gets its field.
    This test grades the beta.6 contract where it lives, in the historical bundle
    through the loader, because no historical CLASS carries it. The compiler emits
    one class per document of the PINNED bundle, so a class that answers for beta.6
    does not exist and a pinned class cannot stand in for one.

    `adcp.types.v32` used to supply the second spelling this assertion compared
    against. That module held a version PIN, and
    `docs/migration-from-upstream.md` section 4 states the rule for one: "no
    replacement for the pin ... the difference is the version, which is the wheel's
    and not a class's".
    """
    registration = {
        "url": "https://buyer.example/reporting",
        "authentication": _AUTHENTICATION,
        "reporting_frequency": "daily",
    }
    beta6 = get_named_validator("core/reporting-webhook.json", version="3.2.0-beta.6")
    assert beta6 is not None
    assert [error.message for error in beta6.iter_errors(registration)] == [
        "'operation_id' is a required property"
    ]

    pinned = get_named_validator("core/reporting-webhook.json", version="3.2")
    assert pinned is not None
    assert list(pinned.iter_errors(registration)) == []
    assert list(pinned.iter_errors({**registration, "operation_id": "anything at all"})) == []


def test_webhook_payload_schema_documents_push_notification_operation_id_source() -> None:
    pinned_version = (_REPOSITORY_ROOT / "src/adcp/ADCP_VERSION").read_text().strip()
    schema_path = (
        _REPOSITORY_ROOT
        / "schemas/cache"
        / resolve_bundle_key(pinned_version)
        / "core/mcp-webhook-payload.json"
    )
    schema = json.loads(schema_path.read_text())
    description = schema["properties"]["operation_id"]["description"]

    assert "push_notification_config.operation_id" in description
    assert "reporting_webhook.operation_id" not in description
    assert McpWebhookPayload.model_fields["operation_id"].description == description


@pytest.mark.parametrize("typed", [False, True])
def test_delivery_webhooks_never_send_aggregated_totals(
    typed: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """AdCP 3.3: senders MUST NOT put aggregated_totals in a delivery webhook."""
    report = {
        **_DELIVERY_REPORT,
        "aggregated_totals": {"impressions": 1000, "spend": 45.0, "media_buy_count": 1},
    }
    result: Any = MediaBuyDeliveryWebhookResult.model_validate(report) if typed else report
    registration = {
        "url": "https://buyer.example/reporting",
        "authentication": _AUTHENTICATION,
        "reporting_frequency": "daily",
        "operation_id": "op_reporting_1",
    }
    with caplog.at_level(logging.WARNING, logger="adcp.webhooks"):
        payload = create_media_buy_delivery_webhook_payload(
            registration, task_id="delivery_report_000002", result=result
        )
    body = payload.model_dump(mode="json", exclude_none=True)["result"]
    assert "aggregated_totals" not in body
    assert body["media_buy_deliveries"] == _DELIVERY_REPORT["media_buy_deliveries"]
    assert "Dropped aggregated_totals" in caplog.text
    assert "aggregated_totals" in report  # the caller's object is not mutated
