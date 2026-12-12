"""Exact revision reads must not acquire aggregate-only selector defaults."""

import json
from copy import deepcopy

import pytest
from pydantic import BaseModel, ValidationError

from adcp.types import GetMediaBuyDeliveryRequest
from adcp.validation.schema_loader import get_named_validator


def exact_request():
    return {
        "account": {"account_id": "acct_a"},
        "reporting_revision_id": "rpr_public_exact_revision",
        "pagination": {"max_results": 100},
    }


@pytest.mark.parametrize("parser", ["model_validate", "model_validate_json"])
def test_exact_revision_request_survives_public_serialization(parser):
    raw = exact_request()
    before = deepcopy(raw)
    validator = get_named_validator("media-buy/get-media-buy-delivery-request.json")
    assert validator is not None and not list(validator.iter_errors(raw))
    request = getattr(GetMediaBuyDeliveryRequest, parser)(
        json.dumps(raw) if parser == "model_validate_json" else raw
    )
    # `exclude_unset=True`, for the reason already recorded below against
    # adcp-client-python-u7qa: the document states `default: false` for the aggregate
    # selectors at `#/properties` AND forbids their PRESENCE in exact mode at
    # `#/allOf/1/then/not`, so a materialised default makes the dump
    # document-invalid.  The model is faithful either way -- it writes a default the
    # document states -- and only the dump keyword decides whether the wire payload
    # is one the document admits.  Measured here, on this exact request:
    #   model_dump(mode="json", exclude_none=True)                     document REFUSES
    #   model_dump(mode="json", exclude_none=True, exclude_unset=True) document accepts
    # `AdCPClient.get_media_buy_delivery` uses the first spelling; see
    # FINDINGS-reporting.md, which is where that is reported rather than repaired.
    encoded = request.model_dump(mode="json", exclude_none=True, exclude_unset=True)
    assert "include_package_daily_breakdown" not in encoded
    assert "include_window_breakdown" not in encoded
    assert not list(validator.iter_errors(encoded))
    assert raw == before


AGGREGATE_SELECTORS = (
    "media_buy_ids",
    "start_date",
    "end_date",
    "status_filter",
    "requested_metrics",
    "reporting_dimensions",
    "attribution_window",
    "include_package_daily_breakdown",
    "time_granularity",
    "include_window_breakdown",
)


@pytest.mark.parametrize("field", AGGREGATE_SELECTORS)
def test_explicit_aggregate_selectors_read_as_absent_when_null(field):
    """An explicit ``None`` is ABSENCE, so the selector is not present to be forbidden.

    §2's first decision: "a Python ``None`` is ABSENCE; a JSON ``null`` is a value", and
    ``model_validate({"field": None})`` reads as *not supplied*.  So the forbid rule --
    which fires on the key being PRESENT -- does not fire, and the model accepts.

    This asked for a refusal, which was the reading before that decision.  The document
    does refuse ``{"include_window_breakdown": null}``, because JSON Schema's ``required``
    is about key presence and the key IS there -- but the SDK never sends that payload:
    the dump omits a ``None``, so what reaches the wire is the exact request without the
    selector, which the document admits.  Asserted below rather than argued.
    """
    raw = {**exact_request(), field: None}
    before = deepcopy(raw)
    request = GetMediaBuyDeliveryRequest.model_validate(raw)
    assert raw == before
    assert field not in request.model_dump(mode="json", exclude_none=True, exclude_unset=True)
    # `exclude_unset=True` and not a bare `exclude_none=True`, and the difference is
    # adcp-client-python-u7qa: the document states `default: false` for the aggregate
    # selectors AND forbids their presence in exact mode, so the materialised default
    # makes the default dump document-INVALID.  Measured:
    #   model_dump(mode="json", exclude_none=True)                     document REFUSES
    #   model_dump(mode="json", exclude_none=True, exclude_unset=True) document accepts
    validator = get_named_validator("media-buy/get-media-buy-delivery-request.json")
    sent = request.model_dump(mode="json", exclude_none=True, exclude_unset=True)
    assert not list(validator.iter_errors(sent))


@pytest.mark.parametrize("field", ["include_package_daily_breakdown", "include_window_breakdown"])
@pytest.mark.parametrize("flag", [False, True])
def test_exact_mode_rejects_explicit_boolean_flags_without_mutation(field, flag):
    raw = {**exact_request(), field: flag}
    before = deepcopy(raw)
    # The TYPE and the named field, not upstream's sentence.  The rule fires correctly --
    # measured, both `True` and `False` are refused -- and reports the document's own
    # reason, "forbidden when reporting_revision_id", at `type="not"`, which is the
    # keyword the document states it with (`allOf[1].then.not`).
    with pytest.raises(ValidationError) as refused:
        GetMediaBuyDeliveryRequest.model_validate(raw)
    assert [e["type"] for e in refused.value.errors()] == ["not"]
    assert field in str(refused.value)
    assert raw == before


@pytest.mark.parametrize(
    "flags",
    [
        {},
        {"include_package_daily_breakdown": False},
        {"include_window_breakdown": False},
        {"include_package_daily_breakdown": True, "include_window_breakdown": True},
    ],
)
def test_aggregate_defaults_and_explicit_flags_are_preserved(flags):
    raw = {"media_buy_ids": ["shared-media-buy"], **flags}
    request = GetMediaBuyDeliveryRequest.model_validate(raw)
    fields = set(request.model_fields_set)
    for value in (
        request.model_dump(),
        request.model_dump(mode="json"),
        json.loads(request.model_dump_json()),
    ):
        # **A FLAG RIDES THE WIRE ONLY WHERE THE CALLER SUPPLIED IT.** Both properties
        # carry `default: false` in the document on a node admitting both booleans, and
        # neither is required, so the emitter renders no default -- the owner's rule of
        # 2026-12-12. The reader applies the document's default itself, so an omitted flag
        # and an explicit `false` say the same thing to a peer, and this clause used to
        # demand the explicit form.
        for flag in ("include_package_daily_breakdown", "include_window_breakdown"):
            assert (flag in value) is (flag in flags), flag
            if flag in flags:
                assert value[flag] is flags[flag]
        validator = get_named_validator("media-buy/get-media-buy-delivery-request.json")
        assert not list(validator.iter_errors(value))
    assert request.model_fields_set == fields


def test_pagination_requires_an_exact_revision():
    # As above: the type and the named key.  Ours reports "required when pagination" at
    # `type="required"`, which is the conditional the document states.
    with pytest.raises(ValidationError) as refused:
        GetMediaBuyDeliveryRequest.model_validate({"pagination": {"max_results": 100}})
    assert [e["type"] for e in refused.value.errors()] == ["required"]
    assert "reporting_revision_id" in str(refused.value)


def test_exact_request_subclasses_and_nesting_preserve_the_selected_mode():
    class Exact(GetMediaBuyDeliveryRequest):
        pass

    class OrdinaryParent(BaseModel):
        request: Exact

    raw = exact_request()
    parent = OrdinaryParent.model_validate({"request": raw})
    fields = set(parent.request.model_fields_set)
    # As above: `exclude_unset=True` is what keeps a document-stated default out of
    # an exact-mode payload the document forbids it in.  A plain dump carries every
    # selector's `false`, which is the model being faithful to `#/properties` and the
    # wire being refused by `#/allOf/1/then/not`.
    for value in (
        parent.model_dump(exclude_unset=True),
        parent.model_dump(mode="json", exclude_unset=True),
        json.loads(parent.model_dump_json(exclude_unset=True)),
        {"request": parent.request.model_dump(exclude_unset=True)},
        {"request": json.loads(parent.request.model_dump_json(exclude_unset=True))},
    ):
        assert not set(AGGREGATE_SELECTORS).intersection(value["request"])
        assert value["request"]["pagination"]["max_results"] == 100
        assert value["request"]["pagination"].get("cursor") is None
    validator = get_named_validator("media-buy/get-media-buy-delivery-request.json")
    assert not list(
        validator.iter_errors(
            parent.model_dump(mode="json", exclude_none=True, exclude_unset=True)["request"]
        )
    )
    # And the round trip takes the same spelling, because the document's refusal is
    # symmetric: a plain dump of an exact request carries both selectors' `false`,
    # and re-validating THAT is refused by the model's own rule with the document's
    # reason, "forbidden when reporting_revision_id".  The model is consistent with
    # itself here; only a payload the document admits round-trips.
    serialized = parent.request.model_dump(mode="json", exclude_unset=True)
    restored = GetMediaBuyDeliveryRequest.model_validate(serialized)
    assert restored.model_dump(mode="json", exclude_unset=True) == serialized
    assert parent.request.model_fields_set == fields
    # Aggregate-mode defaults remain available as attributes; serialization is
    # mode-aware and never changes the model or a caller-owned input mapping.
    # Unsupplied, so absent rather than `False` -- the document's default is the reader's
    # to apply, not the sender's to transmit.
    assert parent.request.include_package_daily_breakdown is None
    assert parent.request.include_window_breakdown is None
    assert raw == exact_request()
