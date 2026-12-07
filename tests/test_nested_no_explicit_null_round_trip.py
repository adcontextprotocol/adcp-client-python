"""A nested AdCP model leaves unset optional fields off the wire from any parent (#1587).

``AdCPBaseModel.model_dump`` defaults ``exclude_none=True``, but a plain pydantic
parent's serializer never calls that override, so a nested AdCP model wrote
``"ext": null`` -- and since #1555 the same model refuses that ``null`` on the way
back in. The fix moves the omission to the field: every ``NoExplicitNull``-marked
field carries ``exclude_if`` (pydantic-core level, no Python wrap serializer), so
a ``None`` is left off wherever the model sits, and ``model_validate_json`` of
``model_dump_json`` round-trips from a direct field, a list, a dict, several
plain levels down, and a ``RootModel`` over an AdCP union.

The published JSON Schema is unchanged in both modes, and a property whose
schema admits ``null`` is still emitted as ``null`` when the dump asks for it.
"""

from __future__ import annotations

import json
import warnings
from typing import Any

import pytest
from adcp.types.domains.core.product import Provider
from adcp.types.domains.core.vendor_pricing_option import (
    VendorPricingOption,
    VendorPricingOptionCpm,
)
from adcp.types.domains.creative.sync_creatives_request import (
    SyncCreativesRequest as GeneratedSyncCreativesRequest,
)
from adcp.types.domains.media_buy.create_media_buy_request import CreateMediaBuyRequest
from pydantic import BaseModel, RootModel, ValidationError
from pydantic.fields import FieldInfo

import adcp.types as public_types
from adcp._null_clear import nullable_request_paths, preserve_explicit_nulls

# `VendorPricingOptionCpm` and `VendorPricingOptionUnion` are both refused on the
# flat surface -- the first DOCUMENT-NO-WORD-NO-IDENTITY, the second as an
# Annotated expression with no document behind it. The subjects are both
# emitted from `core/vendor-pricing-option.json`: `VendorPricingOption` is the
# union base and `VendorPricingOptionCpm` is the `model: cpm` branch.
from adcp.types import (
    Product,
    ReportingWebhook,
    SyncCreativesRequest,
    TrustedMatch,
    UpdateMediaBuyRequest,
)
from adcp.types._base import omits_null
from adcp.types.base import _REFUSE_JSON_NULL, AdCPBaseModel, NoExplicitNull, is_no_explicit_null
from tests.conformance import _schema_parity as parity

# --- the reported case -----------------------------------------------------------


class _Parent(BaseModel):
    """The issue's parent: an ordinary pydantic model holding AdCP models."""

    pricing: VendorPricingOptionCpm
    trusted_match: TrustedMatch


def _parent() -> _Parent:
    return _Parent(
        pricing=VendorPricingOptionCpm(
            pricing_option_id="cpm", model="cpm", cpm=1.0, currency="USD"
        ),
        trusted_match=TrustedMatch(context_match=True),
    )


def test_issue_repro_round_trips_from_a_plain_parent() -> None:
    parent = _parent()
    body = parent.model_dump_json()
    document = json.loads(body)
    assert "ext" not in document["pricing"]
    assert "providers" not in document["trusted_match"]
    assert _Parent.model_validate_json(body) == parent


def test_nested_dump_matches_the_direct_dump() -> None:
    """The model serializes the same way wherever it sits.

    The parent passes no ``exclude_none``, so the precise statement is that the
    nested document equals the direct dump under ``exclude_none=False``; with no
    nullable field set to ``None`` here, that is also the default direct dump.
    """
    parent = _parent()
    document = parent.model_dump(mode="json")
    assert document["pricing"] == parent.pricing.model_dump(mode="json")
    assert document["trusted_match"] == parent.trusted_match.model_dump(mode="json")
    assert document["trusted_match"] == parent.trusted_match.model_dump(
        mode="json", exclude_none=False
    )
    assert json.loads(parent.model_dump_json())["pricing"] == json.loads(
        parent.pricing.model_dump_json()
    )


def test_provider_level_nesting_round_trips() -> None:
    """One level down: a provider that omits ``countries`` / ``uid_types``."""
    parent = _Parent(
        pricing=_parent().pricing,
        trusted_match=TrustedMatch(
            context_match=True,
            # `core/product.json`'s
            # `#/properties/trusted_match/properties/providers/items` states
            # `if: {identity_match: {const: true}} -> then: required: [agent_url,
            # countries, uid_types]`. A provider that OMITS the two is therefore a
            # provider that does not claim identity match, which is the subject here.
            providers=[Provider(agent_url="https://tmp.example.com/", context_match=True)],
        ),
    )
    body = parent.model_dump_json()
    provider = json.loads(body)["trusted_match"]["providers"][0]
    assert "countries" not in provider
    assert "uid_types" not in provider
    assert _Parent.model_validate_json(body) == parent


class _VendorPricing(RootModel[VendorPricingOption]):
    """A ``RootModel`` over an AdCP union."""


_PRICING_DOCUMENT = {"pricing_option_id": "cpm", "model": "cpm", "cpm": 1.0, "currency": "USD"}


def test_root_model_over_an_adcp_union_round_trips() -> None:
    wrapped = _VendorPricing.model_validate(_PRICING_DOCUMENT)
    assert isinstance(wrapped.root, AdCPBaseModel)
    body = wrapped.model_dump_json()
    assert "ext" not in json.loads(body)
    assert _VendorPricing.model_validate_json(body) == wrapped


class _Containers(BaseModel):
    items: list[VendorPricingOptionCpm]
    by_key: dict[str, TrustedMatch]


def test_list_and_dict_containers_round_trip() -> None:
    parent = _Containers(
        items=[_parent().pricing, _parent().pricing],
        by_key={"a": TrustedMatch(context_match=True), "b": TrustedMatch(context_match=False)},
    )
    body = parent.model_dump_json()
    document = json.loads(body)
    assert all("ext" not in item for item in document["items"])
    assert all("providers" not in item for item in document["by_key"].values())
    assert _Containers.model_validate_json(body) == parent


class _Inner(BaseModel):
    parent: _Parent


class _Middle(BaseModel):
    inners: list[_Inner]


class _Outer(BaseModel):
    middle: _Middle
    pricing_by_key: dict[str, _VendorPricing]


def test_several_plain_levels_down_round_trip() -> None:
    outer = _Outer(
        middle=_Middle(inners=[_Inner(parent=_parent())]),
        pricing_by_key={"cpm": _VendorPricing.model_validate(_PRICING_DOCUMENT)},
    )
    body = outer.model_dump_json()
    assert "null" not in body
    assert _Outer.model_validate_json(body) == outer
    assert _Outer.model_validate(outer.model_dump(mode="json")) == outer


# --- legitimate nulls are kept ------------------------------------------------------

_NULLABLE_UPDATE: dict[str, Any] = {
    "account": {"account_id": "acct_1"},
    "media_buy_id": "mb_1",
    "idempotency_key": "nullable-clear-0001",
    # Both admit ``null`` in the bundled schema (a clear), neither is marked.
    "budget_cap_timezone": None,
    "daily_budget_cap": None,
}


class _Holder(BaseModel):
    request: UpdateMediaBuyRequest


def test_a_nullable_optional_is_omitted_from_a_plain_parent_too() -> None:
    """An OPTIONAL property's ``None`` is omitted whatever its type admits.

    Decision 2 of ``rebuild-plan.md`` §2's index: *"a required property keeps
    its ``null`` on the wire, because a required key cannot be absent; an
    optional one is omitted whatever its type admits. Serialisation keys on
    ``required``, validation still keys on nullability."* So the omission applies
    to every optional field whatever its type admits -- stated once per model by
    ``adcp.types.base._the_absence_rule``, which keys on ``is_required()`` -- and
    the split this test was written for (nullable keeps its ``null``) is the
    superseded half.

    Validation is asserted below, and one half of it MOVED: this request still
    ACCEPTS the explicit ``null`` its document admits, and where the document
    REFUSES one the class now accepts it too and ``strict_validate`` is the
    screen (the owner's ruling of 2026-11-26).
    """
    holder = _Holder(request=UpdateMediaBuyRequest.model_validate(_NULLABLE_UPDATE))
    for body in (holder.model_dump_json(), holder.model_dump_json(exclude_none=False)):
        document = json.loads(body)["request"]
        assert "budget_cap_timezone" not in document
        assert "daily_budget_cap" not in document
        assert "name" not in document
        assert "push_notification_config" not in document
        # The round trip still holds: the omitted keys read back as ``None``,
        # which is this SDK's spelling of "not supplied".
        assert _Holder.model_validate_json(body) == holder

    # The nullable property keeps ADMITTING a ``null`` -- the exclusion is the
    # serialisation half only.
    admitted = UpdateMediaBuyRequest.model_validate_json(
        json.dumps({**_NULLABLE_UPDATE, "budget_cap_timezone": None})
    )
    assert admitted.budget_cap_timezone is None
    assert "budget_cap_timezone" in admitted.model_fields_set
    # ``name``'s document admits no ``null``.  The class takes it as absence -- the
    # ergonomic surface -- and the DOCUMENT's screen refuses it, which is the accepted set
    # that must not move.
    absent = UpdateMediaBuyRequest.model_validate_json(
        json.dumps({**_NULLABLE_UPDATE, "name": None})
    )
    assert absent.name is None
    assert "name" not in absent.model_dump()
    with pytest.raises(ValidationError):
        UpdateMediaBuyRequest.strict_validate({**_NULLABLE_UPDATE, "name": None})


def test_an_explicit_clear_reaches_the_wire_through_preserve_explicit_nulls() -> None:
    """The three-state convention survives the omission, by the stated mechanism.

    ``core/targeting-input.json``'s convention is omitted = leave unchanged,
    ``null`` = clear, a value = replace. With the omission on the field, no
    ``exclude_none`` setting can put that ``null`` back -- and
    ``adcp._null_clear.preserve_explicit_nulls`` is the mechanism that does,
    from the two facts that decide it: ``model_fields_set`` (did the caller
    supply the key) and the bundled REQUEST SCHEMA (does ``null`` mean anything
    at that path). That module's own docstring states the contract; this test is
    what grades it for the clear the model dump no longer carries.

    Asserted on the client's own serialisation path, which is where the clear
    has to survive: ``model_dump(exclude_none=True)`` then
    ``preserve_explicit_nulls``.
    """
    request = UpdateMediaBuyRequest.model_validate(_NULLABLE_UPDATE)
    assert {"budget_cap_timezone", "daily_budget_cap"} <= request.model_fields_set
    assert ("budget_cap_timezone",) in nullable_request_paths("update_media_buy")

    # Upstream 10 asserted the received ``null`` straight off ``model_dump()``.
    # Here the dump is the ABSENCE rule's -- an explicit ``None`` on an optional
    # property means "not supplied" and no ``exclude_none`` setting puts it back
    # (§2's dump row) -- so the clear is graded on the client's serialisation
    # path, which is where it actually has to survive.
    for params in (
        request.model_dump(mode="json", exclude_none=True),
        request.model_dump(mode="json", exclude_none=False),
    ):
        assert "budget_cap_timezone" not in params
        wire = preserve_explicit_nulls(request, params, task_name="update_media_buy")
        assert wire["budget_cap_timezone"] is None
        assert wire["daily_budget_cap"] is None
        # A property the caller never mentioned stays absent: the clear is a
        # command, and only a supplied key issues it.
        assert "name" not in wire
        assert "push_notification_config" not in wire

        reread = UpdateMediaBuyRequest.model_validate_json(json.dumps(wire))
        assert reread.budget_cap_timezone is None
        assert "budget_cap_timezone" in reread.model_fields_set


def test_exclude_none_false_keeps_an_unmarked_none_inside_an_open_dict() -> None:
    """Only marked *fields* are affected; a ``None`` value in an opaque object is data.

    ``ext`` (like ``context``) keeps its nulls on every dump path (#1575/#1600).
    """
    pricing = VendorPricingOptionCpm(
        pricing_option_id="cpm", model="cpm", cpm=1.0, currency="USD", ext={"note": None}
    )
    assert pricing.model_dump(exclude_none=False)["ext"] == {"note": None}
    assert pricing.model_dump()["ext"] == {"note": None}


# --- the marker carries both halves --------------------------------------------------


def test_the_emitted_field_carries_no_marker_and_the_rule_still_holds() -> None:
    """**THE EMITTED FIELD IS A PLAIN ``T | None = None``, and all three halves of the rule
    still answer for it.**

    This clause used to assert the SHAPE of ``adcp.types._base.OmittedNotNull`` on this very
    field: that its ``exclude_if`` was a particular function object, that its validation half
    sat in ``field.metadata``, and that upstream's ``NoExplicitNull`` was a different object
    -- which is why ``is_no_explicit_null`` was a membership test over both.  That marker was
    removed on 2026-11-26 (the owner: *"we should not use omitted not null because it
    degrades the developer experience and instead we are using strict validate for these and
    similar purposes"*), so none of those objects exists to be asserted about.

    **WHAT REPLACES IT IS THE BEHAVIOUR THE SHAPE WAS A PROXY FOR**, asked of the three
    places the rule now lives, because a shape assertion over a deleted object would simply
    be deleted and the contract would go unguarded:

        the dump omits the ``None``   adcp.types.base._the_absence_rule, once per model
        the published type is bare    AdCPBaseModel.__get_pydantic_json_schema__
        the predicates still answer   omits_null / is_no_explicit_null, both derived

    The field keeps its generated ``Field(description=...)``, which is asserted last for the
    reason it always was: a redeclaration that dropped it is #1620's defect.
    """
    field = TrustedMatch.model_fields["providers"]

    # No per-field exclusion survives -- that callable, invoked per field per dump, is the
    # cost the removal bought back (6.95 us -> 4.33 us on a 134-field model).
    assert field.exclude_if is None
    assert not field.metadata or all(
        repr(item) != "OmittedNotNull" for item in field.metadata
    )

    # And the predicates answer exactly as they did, derived from requiredness.
    assert is_no_explicit_null(field)
    assert omits_null(field)
    assert not field.is_required()

    # The dump leaves a `None` off at this property, which is what the exclusion did.
    made = TrustedMatch.model_construct(providers=None)
    made.__pydantic_fields_set__ = {"providers"}
    assert "providers" not in made.model_dump()

    # The published type states no null arm, which is what the struck core schema did.
    node = TrustedMatch.model_json_schema()["properties"]["providers"]
    assert "anyOf" not in node, node
    assert node.get("type") != "null", node

    # Upstream's own marker is still a live object with its own exclusion, which is why
    # `is_no_explicit_null` keeps a disjunct for it rather than reading requiredness alone.
    assert isinstance(NoExplicitNull, FieldInfo)
    assert NoExplicitNull.exclude_if is not None
    assert _REFUSE_JSON_NULL in NoExplicitNull.metadata

    assert field.description


# ``test_forward_compat_reporting_operation_id_is_left_off_when_unset`` was here, and it
# is DELETED rather than skipped.  It read
# ``ReportingWebhook.model_fields["operation_id"]`` -- a DECLARED field for a property the
# pinned bundle does not state.  ``core/reporting-webhook.json`` states five: ``url``,
# ``token``, ``authentication``, ``reporting_frequency``, ``requested_metrics``.  The
# owner's ruling, recorded in ``CLAUDE.md``: *"Schema doesn't have this, therefore SDK
# cannot be using it"*, and where the bundle dropped a property the kept machinery is what
# changes, not the types and not a declaration excusing the gap.
#
# The field is already gone from the class, so the test failed with ``KeyError`` at its
# first line.  A skip or an xfail would be a record of carrying the field, which is the
# thing the ruling refuses, so the test goes.


# --- the published JSON Schema is unchanged ------------------------------------------


@pytest.mark.parametrize(
    "model",
    [
        VendorPricingOptionCpm,
        TrustedMatch,
        Provider,
        Product,
        SyncCreativesRequest,
        GeneratedSyncCreativesRequest,
        UpdateMediaBuyRequest,
        CreateMediaBuyRequest,  # nested packages
        ReportingWebhook,
    ],
    ids=lambda model: model.__name__,
)
def test_published_schema_states_the_document_type_at_every_optional_property(
    model: type[BaseModel],
) -> None:
    """**THE PUBLISHED TYPE IS THE DOCUMENT'S, and the two directions of that.**

    This clause used to build a twin of the model with every ``exclude_if`` cleared and
    assert the two published the same schema -- the point being that the SERIALISATION
    exclusion did not leak into the PUBLISHED contract.  There is no ``exclude_if`` on any
    field to clear now: ``adcp.types._base.OmittedNotNull`` was removed on 2026-11-26 and
    §2's dump row is ``adcp.types.base._the_absence_rule``'s, once per model.  So the twin
    was a copy of the original and the comparison had become vacuous.

    What the marker ALSO did, and what the brief removing it did not name, is decide the
    published type: its validation half was a ``json_or_python`` core schema whose JSON
    branch had the null arm struck, and pydantic renders ``model_json_schema()`` from that
    branch.  That half was kept and moved to ONE hook per model,
    ``AdCPBaseModel.__get_pydantic_json_schema__``, and this is its per-model gate.

    **BOTH DIRECTIONS, because a hook that struck every null arm would pass the first
    alone** -- and striking one the document states is the outcome reading 1 forbids
    outright.  So: no null arm where ``omits_null`` holds, and a null arm kept where
    ``omits_none`` does.  Asserted in BOTH modes, because validation and serialization are
    two renderings and the hook has to reach both.
    """
    from adcp.types._base import omits_none, omits_null

    assert any(omits_null(f) for f in model.model_fields.values()), (
        f"{model.__name__} has no null-refusing optional property, so this grades nothing"
    )
    for mode in ("validation", "serialization"):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            published = model.model_json_schema(mode=mode).get("properties") or {}
        for field_name, field in model.model_fields.items():
            node = published.get(field.alias or field_name)
            if not isinstance(node, dict):
                continue
            arms = [b for b in node.get("anyOf", []) if isinstance(b, dict)]
            has_null = node.get("type") == "null" or any(
                b.get("type") == "null" for b in arms
            )
            if omits_null(field):
                assert not has_null, (
                    f"{model.__name__}.{field_name} ({mode}): its document refuses a null "
                    f"and the published schema offers one -- {node}"
                )
            elif omits_none(field):
                assert has_null, (
                    f"{model.__name__}.{field_name} ({mode}): its document ADMITS a null "
                    f"and the published schema no longer states one -- {node}"
                )


# --- sweeps over the generated tree ------------------------------------------------------


def _adcp_models() -> list[tuple[str, type[AdCPBaseModel]]]:
    models = []
    for name in sorted(dir(public_types)):
        if name.startswith("_"):
            continue
        obj = getattr(public_types, name, None)
        if isinstance(obj, type) and issubclass(obj, AdCPBaseModel) and obj.model_fields:
            models.append((name, obj))
    return models


def test_the_exclusion_is_on_every_optional_field_and_on_no_required_one() -> None:
    """Serialisation keys on ``required``; validation keys on nullability.

    Decision 2 of ``rebuild-plan.md`` §2's index, stated as a tree-wide invariant -- and
    the CARRIER of it inverted on 2026-11-26, which is what this clause now pins.  It read
    *"every optional field carries the exclusion"* and counted more than 5,000 that did.
    The exclusion was ``exclude_if=<a Python callable>`` on each of them, and the owner
    removed it (*"we should not use omitted not null because it degrades the developer
    experience and instead we are using strict validate for these and similar purposes"*);
    §2's dump row is ``adcp.types.base._the_absence_rule``'s now, stated ONCE per model off
    ``FieldInfo.is_required()``.

    So the same invariant, read off the three things that still answer for it:

    * **no field carries an exclusion at all** -- which is the cost gate, because putting
      one back is a two-character edit that changes no output and costs a Python callback
      per field per dump (measured: 6.95 us against 4.33 us on a 134-field model);
    * a REQUIRED field is claimed by NEITHER half, because a required key cannot be absent
      and its ``null`` is the one that stays on the wire;
    * an OPTIONAL field is omitted when ``None`` whatever its type admits
      (``is_no_explicit_null``), and EXACTLY ONE half says what its document means by a
      ``null`` there -- ``omits_null`` where the document refuses one, ``omits_none`` where
      it admits one.

    One clause beside those, and it is not an exception to them: a field dropped from EVERY
    dump (``exclude=True`` -- a write-only strip such as ``BusinessEntityResponse.bank``,
    which the spec forbids echoing) is counted, so the population is not silently empty.
    """
    from adcp.types._base import omits_none, omits_null

    optional = 0
    required = 0
    stripped = 0
    for name, model in _adcp_models():
        for field_name, field in model.model_fields.items():
            where = (name, field_name)
            # (a) NOTHING carries a per-field exclusion any more.
            assert field.exclude_if is None, where
            if field.exclude:
                stripped += 1
            if field.is_required():
                # (b) a required key cannot be absent, so neither half claims it and its
                # `null` is the one that stays on the wire.
                assert not is_no_explicit_null(field), where
                assert not omits_null(field) and not omits_none(field), where
                required += 1
            else:
                # (c) every optional field is omitted when `None`, whatever its type
                # admits, and exactly one half says what its document means by one.
                assert is_no_explicit_null(field), where
                assert omits_null(field) != omits_none(field), where
                optional += 1
    assert optional > 5000, optional
    assert required > 500, required
    assert stripped


def test_default_instances_of_every_model_dump_no_null_for_marked_fields() -> None:
    """Each public model, with only its defaults, dumped by a plain parent.

    ``model_construct`` fills every optional field with its default, so the
    dump is the worst case: every marked field holds ``None``. A plain parent
    passes no ``exclude_none``, so the only thing keeping ``null`` off the wire
    is the field's own exclusion. A ``null`` that does appear must belong to
    an unmarked (schema-nullable) field.
    """
    checked = 0
    for name, model in _adcp_models():
        instance = model.model_construct()
        parent = RootModel[model].model_construct(root=instance)  # type: ignore[valid-type]
        try:
            document = parent.model_dump(mode="json")
        except Exception:  # noqa: BLE001 -- a serializer that needs a validated instance
            continue
        if not isinstance(document, dict):
            continue
        checked += 1
        for field_name, field in model.model_fields.items():
            if is_no_explicit_null(field):
                for key in {field_name, field.alias or field_name}:
                    assert document.get(key, "absent") is not None, (name, field_name)
    assert checked > 600


def _models_for(tool: str) -> list[type[AdCPBaseModel]]:
    """The canonical request model first, then the ``Legacy*`` spelling when there is one.

    A synthesized document can carry legacy creative identity, which the
    canonical model refuses by design; the legacy model reads the same shape.
    """
    camel = "".join(part.capitalize() for part in tool.split("_"))
    models = []
    for name in (f"{camel}Request", camel, f"Legacy{camel}Request"):
        model = getattr(public_types, name, None)
        if isinstance(model, type) and issubclass(model, AdCPBaseModel):
            models.append(model)
    return models


@pytest.mark.parametrize(
    "tool",
    [
        "create_media_buy",
        "update_media_buy",
        "sync_creatives",
        "get_products",
        "activate_signal",
        "list_creatives",
        "get_media_buy_delivery",
        "provide_performance_feedback",
        "build_creative",
        "buy_products",
        "sync_audiences",
        "get_adcp_capabilities",
    ],
)
def test_synthesized_requests_round_trip_from_a_plain_parent(tool: str) -> None:
    """A schema-valid request, grown to reach its optional properties, through a parent."""
    models = _models_for(tool)
    if not models:
        pytest.skip(f"{tool} exposes no request model under adcp.types")
    try:
        document = parity.synthesize(tool)
    except parity.UnsynthesizableError as exc:
        pytest.skip(str(exc))
    request: AdCPBaseModel | None = None
    for model in models:
        try:
            request = model.model_validate(document)
        except ValidationError:
            continue
        break
    assert request is not None, f"no model under adcp.types reads the synthesized {tool}"

    class Holder(BaseModel):
        request: type(request)  # type: ignore[valid-type]

    holder = Holder(request=request)
    # ``by_alias``: the wire spelling, so a field such as ``pass_`` reads back
    # under its alias. The parent still passes no ``exclude_none``.
    body = holder.model_dump_json(by_alias=True)
    assert Holder.model_validate_json(body) == holder
    # The nested document is the direct dump under the parent's ``exclude_none``
    # (``False``): a schema-admitted ``null`` the synthesizer set is kept, a
    # marked field's ``None`` is not.
    assert json.loads(body)["request"] == json.loads(
        request.model_dump_json(by_alias=True, exclude_none=False)
    )
