"""Parsing a response does not require ``status`` in SDK 10.x (#1678).

An absent ``status`` reads as ``completed``: ``ProtocolEnvelope.status`` defaults to
``TaskStatus.completed`` in the generated models, and ``validate_response`` accepts a
sync body with no ``status`` key. The server supplies ``status`` wherever the served
release's response requires it; this pins only the lenient read side recorded in
MIGRATION_v9_to_v10.md ("Parsing a response does not require ``status``").
"""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from adcp.types import CreateMediaBuySuccessResponse, GetProductsResponse
from adcp.types.domains.enums.task_status import TaskStatus
from adcp.validation import validate_response
from adcp.validation.client_hooks import validate_incoming_response

# Minimal valid sync bodies at the SDK default pin, deliberately without ``status``.
GET_PRODUCTS: dict[str, Any] = {"products": [], "cache_scope": "public"}
CREATE_MEDIA_BUY: dict[str, Any] = {
    "media_buy_id": "mb-1",
    "packages": [],
    "confirmed_at": "2026-01-01T00:00:00Z",
    "revision": 1,
}


def test_get_products_without_status_reads_as_completed() -> None:
    body = {"products": [], "cache_scope": "public"}
    assert GetProductsResponse(**body).status == TaskStatus.completed
    assert GetProductsResponse.model_validate(body).status == TaskStatus.completed
    parsed = GetProductsResponse.model_validate_json('{"products": [], "cache_scope": "public"}')
    assert parsed.status == TaskStatus.completed


def test_a_body_missing_a_field_the_document_requires_is_still_refused() -> None:
    """The lenience is ``status`` ALONE, and ``cache_scope`` is the control that says so.

    This clause asserted that ``{"products": []}`` reads as completed. It cannot: the
    success branch of ``media-buy/get-products-response.json`` states
    ``required: ["status", "products", "cache_scope"]``, and the document's own terminal
    ``else`` says why -- *"Standard response: products[] MUST be present and cache_scope
    MUST declare the response's cache layer."* So the payload is missing a field no
    default can supply, because ``cache_scope`` admits ``public`` and ``account`` and
    choosing between them would put a value on the wire the caller never picked.

    ``status`` is omittable for the opposite reason and that is the whole distinction:
    the branch pins it to ONE value, so supplying it decides nothing. A clause that
    dropped two fields at once could not tell the two apart, which is why this one drops
    only the field that is genuinely required.
    """
    with pytest.raises(ValidationError):
        GetProductsResponse.model_validate({"products": []})
    with pytest.raises(ValidationError):
        GetProductsResponse.model_validate_json('{"products": []}')


def test_create_media_buy_success_requires_the_status_its_document_does_not_pin() -> None:
    """**A DEFAULT IS OWED WHERE THE NODE ADMITS ONE VALUE, AND NOWHERE ELSE.**

    This clause asserted that ``CreateMediaBuySuccessResponse`` reads an absent ``status``
    as ``completed``. Its branch, ``media-buy/create-media-buy-response.json#/oneOf/0``,
    states ``required: ["media_buy_id", "confirmed_at", "revision", "packages"]`` and
    declares **no ``status`` property at all** -- the field arrives from
    ``core/protocol-envelope.json``, which requires it and types it as the nine-value
    task-status enum. So the node admits nine values here, not one.

    Defaulting it to ``completed`` would be the SDK picking one of the caller's nine
    options and putting it on the wire unasked, which is the ``collapsed-disjunction``
    defect. The document's own description names the value a seller SHOULD send --
    *"top-level `status` is reserved for the protocol-envelope TaskStatus (`completed` on
    synchronous success)"* -- and prose a human reads is not a keyword a compiler can
    pin. ``GetProductsSuccess`` is the contrast: its branch states
    ``status: {"const": "completed"}``, one value, so the default is correct and wanted
    there.
    """
    with pytest.raises(ValidationError):
        CreateMediaBuySuccessResponse(**CREATE_MEDIA_BUY)
    with pytest.raises(ValidationError):
        CreateMediaBuySuccessResponse.model_validate(CREATE_MEDIA_BUY)
    #: And it constructs the moment the caller states the value the document leaves to it.
    stated = CreateMediaBuySuccessResponse(**CREATE_MEDIA_BUY, status="completed")
    assert stated.status == TaskStatus.completed


@pytest.mark.parametrize(
    ("tool", "body"), [("get_products", GET_PRODUCTS), ("create_media_buy", CREATE_MEDIA_BUY)]
)
def test_validate_response_accepts_a_sync_body_without_status(
    tool: str, body: dict[str, Any]
) -> None:
    assert "status" not in body
    outcome = validate_response(tool, body)
    assert outcome.valid is True, outcome.issues
    assert outcome.variant == "sync"


@pytest.mark.parametrize(
    ("tool", "body"), [("get_products", GET_PRODUCTS), ("create_media_buy", CREATE_MEDIA_BUY)]
)
def test_strict_buyer_validation_does_not_fail_a_body_without_status(
    tool: str, body: dict[str, Any]
) -> None:
    outcome = validate_incoming_response(tool, body, "strict")
    assert outcome.valid is True, outcome.issues
    assert outcome.issues == []


def test_explicit_submitted_status_still_selects_the_submitted_variant() -> None:
    body = {"status": "submitted", "task_id": "task-1"}
    outcome = validate_response("get_products", body)
    assert outcome.valid is True, outcome.issues
    assert outcome.variant == "submitted"
    assert validate_incoming_response("get_products", body, "strict").variant == "submitted"
    # The default is a read-side fallback: it never overwrites a status that is present.
    assert body["status"] == "submitted"
