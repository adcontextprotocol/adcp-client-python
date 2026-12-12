"""Reporting defaults on the wire: what the document requires, and what it defaults."""

import json

import pytest
from pydantic import BaseModel

from adcp.decisioning.capabilities import MediaBuy
from adcp.types import NotificationConfig
from adcp.types.base import AdCPBaseModel
from tests.test_reporting_ledger import _OFFERING

# `core/reporting-delivery-capabilities.json`'s own `required`.
_REQUIRED = {
    "supported": True,
    "configuration_task": "sync_accounts",
    "status_task": "get_reporting_status",
    "offerings": [_OFFERING],
    "automated_recovery_window_seconds": 0,
    "status_retention_days": 30,
}
# Optional, and the document gives each a `default`.
_DOCUMENT_DEFAULTED = ("managed_delivery", "reconciled_billing", "supports_webhook_activity")


@pytest.mark.parametrize("explicit", [False, True])
def test_reporting_capability_wire_carries_what_was_supplied_and_nothing_else(explicit):
    """One model, and the dump keys follow the document rather than supply.

    Two things changed from what stood here, both of them decisions:

    * **There is no bundled/canonical PAIR to parametrize over.** §4's one class
      per SUBJECT means `MediaBuy` is the class; `MediaBuy.__bases__[0]` is
      `AdCPBaseModel`, which states no `reporting_delivery` at all.
    * **A DOCUMENT DEFAULT IS NOT RENDERED, so an unsupplied key does not ride the
      wire.** The owner, 2026-12-12: *"model dump should emit valid payload for
      3.3. If that requires default - then produce it, otherwise no."*
      `managed_delivery`, `reconciled_billing` and `supports_webhook_activity`
      each carry `default: false` on a node admitting both booleans, and none is
      required -- so a caller who says nothing sends nothing, and the reader
      applies the document's default itself. This clause used to demand the
      opposite, which is the half the ruling reverses.

    What the check is FOR is unchanged: the dump follows the document and the
    supply, never the class's own convenience. `model_fields_set` still
    distinguishes the two and is asserted here.
    """
    supplied = dict(_REQUIRED)
    if explicit:
        supplied.update(
            reliable_reporting_version="1.0",
            managed_delivery=False,
            # Required by the document once `reliable_reporting_version` is 1.0.
            revision_content_task="get_media_buy_delivery",
        )
    model = MediaBuy.model_validate({"reporting_delivery": supplied})
    before = set(model.reporting_delivery.model_fields_set)
    assert before == set(supplied)

    for wire in (model.model_dump(mode="json"), json.loads(model.model_dump_json())):
        value = wire["reporting_delivery"]
        assert set(_REQUIRED) <= set(value)
        # A defaulted key rides the wire only where the caller supplied it, which is
        # `managed_delivery` in the explicit case and nothing in the other.
        for key in _DOCUMENT_DEFAULTED:
            assert (key in value) is (key in supplied), key
        assert value["configuration_task"] == "sync_accounts"
        assert value["status_task"] == "get_reporting_status"
        assert ("reliable_reporting_version" in value) is explicit
        assert ("revision_content_task" in value) is explicit
        if explicit:
            assert value["reliable_reporting_version"] == "1.0"
            assert value["managed_delivery"] is False

    assert model.reporting_delivery.model_fields_set == before
    assert model.reporting_delivery.status_task == "get_reporting_status"


@pytest.mark.parametrize("product_event,explicit", [(False, False), (False, True), (True, False)])
def test_nested_notification_defaults_follow_event_and_field_provenance(product_event, explicit):
    class Envelope(BaseModel):
        config: NotificationConfig

    supplied = {
        "subscriber_id": "test",
        "url": "https://buyer.example/events",
        "event_types": ["product.updated" if product_event else "reporting.status_changed"],
    }
    if explicit:
        supplied["product_payload_view"] = "legacy"
    model = Envelope.model_validate({"config": supplied})
    before = set(model.config.model_fields_set)
    for wire in (model.model_dump(mode="json"), json.loads(model.model_dump_json())):
        # AdCP 3.3.0-beta.2 states the default in prose (absent means legacy):
        # an unset view stays absent, on product subscriptions too, never null.
        assert ("product_payload_view" in wire["config"]) is explicit
        assert wire["config"].get("product_payload_view", "legacy") == "legacy"
    assert model.config.model_fields_set == before


def test_unrelated_model_keeps_its_defaults():
    class Unrelated(AdCPBaseModel):
        managed_delivery: bool = False
        supports_webhook_activity: bool = False
        product_payload_view: str = "legacy"

    model = Unrelated()
    expected = {
        "managed_delivery": False,
        "supports_webhook_activity": False,
        "product_payload_view": "legacy",
    }
    assert model.model_dump() == expected
    assert json.loads(model.model_dump_json()) == expected


def test_notification_config_serialization_schema_retains_fields():
    schema = NotificationConfig.model_json_schema(mode="serialization")
    assert schema["type"] == "object"
    assert {"subscriber_id", "url", "event_types"} <= schema["properties"].keys()
