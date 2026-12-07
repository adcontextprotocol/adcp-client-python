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


def test_reporting_webhook_states_five_properties_and_operation_id_is_not_one() -> None:
    """`operation_id` is not a FIELD here; the pinned document does not state it.

    `core/reporting-webhook.json` in bundle 3.2 states exactly
    `url, token, authentication, reporting_frequency, requested_metrics`, so those
    are the class's fields. A registration that supplies none of the optional ones
    carries no `operation_id` at all -- not a field defaulting to `None`, and not
    an extra.
    """
    webhook = ReportingWebhook(
        url="https://buyer.example/reporting",
        authentication=_AUTHENTICATION,
        reporting_frequency="daily",
    )

    assert set(ReportingWebhook.model_fields) == {
        "url",
        "token",
        "authentication",
        "reporting_frequency",
        "requested_metrics",
    }
    assert webhook.model_extra == {}
    assert "operation_id" not in webhook.model_dump()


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


@pytest.mark.parametrize("operation_id", ["", "a" * 256, "has spaces", "a/b", "a\n", 123])
def test_reporting_webhook_admits_any_operation_id_value(operation_id: object) -> None:
    """No pinned-bundle node states `operation_id`, so nothing constrains its value.

    Measured over `core/reporting-webhook.json` in bundle 3.2 (and in 3.1, and in
    every 3.1/3.2 pre-release but `3.2.0-beta.6`):

        properties: authentication, reporting_frequency, requested_metrics, token, url
        required:   url, authentication, reporting_frequency
        additionalProperties: TRUE

    `ReportingWebhook.model_fields` is exactly those five, so the key arrives as an
    EXTRA and the document's own `additionalProperties: true` is why it is admitted.
    A class refusing one of these values would be narrower than its document. Both
    halves agree -- the model keeps the value verbatim and `strict_validate`, which
    is the document itself, accepts it.

    What stood here asserted the opposite, against the field
    `adcp.types._forward_compat` patched in; that layer is not restored in this
    emission. The beta.6 bundle that DOES state the key is graded at the bottom of
    this file.
    """
    base = {
        "url": "https://buyer.example/reporting",
        "authentication": _AUTHENTICATION,
        "reporting_frequency": "daily",
    }
    webhook = ReportingWebhook.model_validate({**base, "operation_id": operation_id})
    assert webhook.model_extra == {"operation_id": operation_id}
    assert json.loads(webhook.model_dump_json())["operation_id"] == operation_id
    ReportingWebhook.strict_validate({**base, "operation_id": operation_id})


def test_reporting_operation_id_none_rides_the_wire_as_a_supplied_extra() -> None:
    """A `None` passed here is a SUPPLIED extra key, not an absent field.

    The `None`-is-absence rule (`rebuild-plan.md` §2, decision index) governs a
    property the document STATES: an unsupplied optional field is dropped from the
    dump. `operation_id` is not such a property -- the pinned document states it
    nowhere and admits it under `additionalProperties: true` -- so the key is
    carried verbatim, null included. Omitting it is what
    `test_reporting_webhook_states_five_properties_and_operation_id_is_not_one`
    grades, by not supplying it.
    """
    webhook = ReportingWebhook(
        url="https://buyer.example/reporting",
        authentication=_AUTHENTICATION,
        reporting_frequency="daily",
        operation_id=None,
    )
    assert webhook.model_extra == {"operation_id": None}
    assert json.loads(webhook.model_dump_json())["operation_id"] is None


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
    # The key is an EXTRA on the registration -- no node of these documents states
    # it -- so it is read off `model_extra` and is absent when it was not supplied.
    assert request.reporting_webhook.model_extra.get("operation_id") == operation_id
    dumped = request.model_dump(mode="json")
    assert dumped["reporting_webhook"].get("operation_id") == operation_id
    schema = get_portable_schema(tool, "request", version="3.2")
    assert schema is not None
    Draft7Validator(schema, format_checker=FormatChecker()).validate(dumped)
    restored = model.model_validate_json(request.model_dump_json())
    assert restored.reporting_webhook.model_extra.get("operation_id") == operation_id


@pytest.mark.parametrize("model,tool,params", _REQUEST_CASES)
def test_nested_registration_carries_the_unconstrained_extra_through(
    model: Any, tool: str, params: dict[str, Any]
) -> None:
    """A parent adds no constraint the registration document does not state.

    Requiredness is a conjunction, but there is nothing here to conjoin: no node
    of any of these five request documents states `operation_id` under
    `reporting_webhook`, and `core/reporting-webhook.json` admits it as an extra.
    So the value rides through nested construction, through the parent's dump, and
    past the pinned request schema -- measured, Draft7 reports no error for it.

    What stood here expected `reporting_webhook.operation_id` to be refused at the
    parent, which was the patched-in field's constraint and not the document's.
    """
    request = model(
        **params,
        adcp_version="3.2",
        account=_ACCOUNT,
        idempotency_key="reporting_request_001",
        reporting_webhook={
            "url": "https://buyer.example/reporting",
            "authentication": _AUTHENTICATION,
            "reporting_frequency": "daily",
            "operation_id": "invalid value",
        },
    )
    assert request.reporting_webhook.model_extra == {"operation_id": "invalid value"}
    dumped = request.model_dump(mode="json")
    assert dumped["reporting_webhook"]["operation_id"] == "invalid value"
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


def test_only_push_notification_config_states_operation_id_constraints() -> None:
    """One of the two registration documents states the key, and only one.

    `core/push-notification-config.json` states `operation_id` with the 1-255
    `[A-Za-z0-9_.:-]` form, so the class carries it as a constrained field.
    `core/reporting-webhook.json` states it nowhere, so the class carries no such
    field and the key is admitted as an unconstrained extra -- graded by
    `test_reporting_webhook_admits_any_operation_id_value`.

    What stood here asserted the two were in agreement, against the field
    `adcp.types._forward_compat` patched onto `ReportingWebhook`; that layer is
    not restored in this emission, and a class that carried the push document's
    constraints on a key the reporting document never states would be narrower
    than its document.
    """
    push_schema = PushNotificationConfig.model_json_schema()["properties"]["operation_id"]
    assert {key: push_schema[key] for key in ("type", "minLength", "maxLength", "pattern")} == {
        "type": "string",
        "minLength": 1,
        "maxLength": 255,
        "pattern": "^[A-Za-z0-9_.:-]{1,255}$",
    }

    assert "operation_id" not in ReportingWebhook.model_fields
    assert "operation_id" not in ReportingWebhook.model_json_schema()["properties"]


def test_reporting_operation_id_json_null_is_admitted_as_an_extra() -> None:
    """A JSON null is not refused here, because no node of the document refuses it.

    The push field's annotation refuses an explicit null; `ReportingWebhook` has
    no such field to refuse at, and its document's `additionalProperties: true`
    admits the key whatever it holds. Refusing it would be a NARROWING no
    declaration covers.
    """
    base = {
        "url": "https://buyer.example/reporting",
        "authentication": _AUTHENTICATION,
        "reporting_frequency": "daily",
    }
    assert ReportingWebhook.model_validate_json(json.dumps(base)).model_extra == {}
    nulled = ReportingWebhook.model_validate_json(json.dumps({**base, "operation_id": None}))
    assert nulled.model_extra == {"operation_id": None}
    assert ReportingWebhook.strict_validate({**base, "operation_id": None}) is not None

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
    """The beta.6 bundle requires `operation_id`; the pinned bundle does not state it.

    `3.2.0-beta.6` is the one bundle in `schemas/cache` whose
    `core/reporting-webhook.json` carries the key, and it carries it as required.
    This test grades that contract where it lives, in the historical bundle through
    the loader, because no historical CLASS carries it. The compiler emits one class
    per document of the PINNED bundle, so a class that answers for beta.6 does not
    exist and a pinned class cannot stand in for one.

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
