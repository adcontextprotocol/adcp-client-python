"""AdCPBaseModel defaults ``serialize_as_any=True`` so that subclass
``@model_serializer`` overrides fire when nested under a base-typed parent
field, and ``Field(exclude=True)`` continues to suppress internal fields at
every nesting depth.

Together these two guarantees mean adopters never need to write parent-side
``model_dump`` overrides that manually walk children — Pydantic does the
walking, ``Field(exclude=True)`` is the wire-isolation contract, and
``@model_serializer`` is the custom-logic seam. The previous default
(``serialize_as_any=False``) silently dropped subclass-only fields and
skipped subclass serializers under nesting; that footgun is what these
tests pin closed.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, SerializationInfo, model_serializer

from adcp.types.base import AdCPBaseModel


class _SpecChild(BaseModel):
    spec_field: str


class _ExtendedChildWithExtraField(_SpecChild):
    """Subclass that adds a non-excluded field — appears in serialized output
    when the parent dispatches via ``serialize_as_any=True``."""

    seller_extension: str = "exposed"


class _ExtendedChildWithExcludedField(_SpecChild):
    """Subclass that adds an internal field marked ``exclude=True`` — must
    never appear on the wire, regardless of serialize_as_any state."""

    internal_id: str = Field(default="internal-42", exclude=True)


class _ExtendedChildWithSerializer(_SpecChild):
    """Subclass with a wrap-mode model serializer — fires under nesting
    once serialize_as_any is set."""

    @model_serializer(mode="wrap")
    def _serialize(self, handler: Any, info: SerializationInfo) -> dict[str, Any]:
        result: dict[str, Any] = handler(self)
        result["normalized_by_subclass"] = True
        return result


class _Parent(AdCPBaseModel):
    """Parent declares the field as the spec base type."""

    child: _SpecChild
    children: list[_SpecChild] = Field(default_factory=list)


def test_subclass_serializer_fires_on_singular_field() -> None:
    parent = _Parent(child=_ExtendedChildWithSerializer(spec_field="ok"))
    dumped = parent.model_dump()
    assert dumped["child"] == {"spec_field": "ok", "normalized_by_subclass": True}


def test_subclass_serializer_fires_on_list_field() -> None:
    parent = _Parent(
        child=_SpecChild(spec_field="root"),
        children=[
            _ExtendedChildWithSerializer(spec_field="a"),
            _ExtendedChildWithSerializer(spec_field="b"),
        ],
    )
    dumped = parent.model_dump()
    for entry in dumped["children"]:
        assert entry["normalized_by_subclass"] is True


def test_subclass_serializer_fires_in_json_dump() -> None:
    """``model_dump_json`` carries the same default."""
    parent = _Parent(child=_ExtendedChildWithSerializer(spec_field="ok"))
    dumped = json.loads(parent.model_dump_json())
    assert dumped["child"]["normalized_by_subclass"] is True


def test_field_exclude_true_still_suppresses_internal_field() -> None:
    """The wire-isolation contract: ``Field(exclude=True)`` keeps internal
    state off the wire even when serialize_as_any honors subclass schemas."""
    parent = _Parent(child=_ExtendedChildWithExcludedField(spec_field="ok"))
    dumped = parent.model_dump()
    assert dumped["child"] == {"spec_field": "ok"}
    assert "internal_id" not in dumped["child"]


def test_field_exclude_true_works_in_list_field() -> None:
    parent = _Parent(
        child=_SpecChild(spec_field="root"),
        children=[
            _ExtendedChildWithExcludedField(spec_field="a"),
            _ExtendedChildWithExcludedField(spec_field="b"),
        ],
    )
    dumped = parent.model_dump()
    for entry in dumped["children"]:
        assert "internal_id" not in entry


def test_subclass_only_field_appears_under_default() -> None:
    """Subclasses that add fields without ``Field(exclude=True)`` will see
    those fields appear on the wire under the new default. This pins the
    behavior change so adopters who relied on the previous accidental
    firewall surface a failing test rather than discovering it in
    production."""
    parent = _Parent(child=_ExtendedChildWithExtraField(spec_field="ok"))
    dumped = parent.model_dump()
    assert dumped["child"] == {"spec_field": "ok", "seller_extension": "exposed"}


def test_caller_can_opt_out_with_explicit_kwarg() -> None:
    """Adopters who want the prior firewall back can pass
    ``serialize_as_any=False`` explicitly — the default only kicks in when
    the kwarg is unset."""
    parent = _Parent(child=_ExtendedChildWithExtraField(spec_field="ok"))
    dumped = parent.model_dump(serialize_as_any=False)
    assert dumped["child"] == {"spec_field": "ok"}
    assert "seller_extension" not in dumped["child"]


class _DeferredChild(AdCPBaseModel):
    spec_field: str


class _DeferredParent(AdCPBaseModel):
    child: _DeferredChild
    children: list[_DeferredChild] = Field(default_factory=list)


def test_serialize_as_any_builds_deferred_nested_serializer() -> None:
    """``defer_build=True`` leaves a nested-only model's serializer as a
    placeholder until first built. ``serialize_as_any=True`` dispatches to that
    placeholder and would raise ``TypeError: 'MockValSer' object is not an
    instance of 'SchemaSerializer'``. The model is built from a dict so the
    child class is never validated or dumped on its own — exactly the path that
    leaves its serializer deferred. ``model_dump``/``model_dump_json`` must
    build it on demand."""
    parent = _DeferredParent.model_validate(
        {"child": {"spec_field": "ok"}, "children": [{"spec_field": "a"}]}
    )
    dumped = parent.model_dump()
    assert dumped["child"] == {"spec_field": "ok"}
    assert dumped["children"] == [{"spec_field": "a"}]
    assert json.loads(parent.model_dump_json())["child"] == {"spec_field": "ok"}


def test_exclude_none_false_does_not_reopen_an_optional_property() -> None:
    """**§2'S DUMP ROW HOLDS UNDER ``exclude_none=False`` TOO, and that is the half this
    clause now states.**

    It read *"the two defaults are independent -- overriding one doesn't disturb the
    other"* and asserted that ``exclude_none=False`` brought an optional property's ``None``
    back onto the wire.  That was true while the omission was a per-FIELD marker the emitter
    wrote: a hand-written class carried none, so the flag was the only thing deciding.

    The omission is ``adcp.types.base._the_absence_rule``'s now -- once per model, keyed on
    ``FieldInfo.is_required()`` -- so it applies to every ``AdCPBaseModel`` alike, an
    adopter's own subclass included.  ``exclude_none=False`` selects the rule's other
    BRANCH (pydantic keeps every ``None`` and the rule takes the optional ones off again)
    rather than switching the rule off, which is why both branches write the same payload.
    ``tests/test_targeting_overlay_compat.py`` already stated this half for an emitted
    class: a ``None`` at a property whose document refuses a ``null`` is left off *"even
    under ``exclude_none=False``"*.

    What the flag still DOES is carried below: a REQUIRED property keeps its ``null``
    whatever the flag says, and a property DECLARED as admitting one
    (``adcp.types._base.OmittedWhenNone``) keeps a SUPPLIED ``null`` under this flag --
    ``adcp.types.base._restore_supplied_nulls`` is that path and
    ``tests/test_supplied_null_survives_a_dump.py`` grades it.
    """

    class _ParentWithOptional(AdCPBaseModel):
        child: _SpecChild
        optional: str | None = None
        required_but_nullable: str | None

    parent = _ParentWithOptional(
        child=_SpecChild(spec_field="ok"), required_but_nullable=None
    )
    for kwargs in ({}, {"exclude_none": False}, {"exclude_none": True}):
        dumped = parent.model_dump(**kwargs)
        assert "optional" not in dumped, (kwargs, dumped)
        assert dumped["required_but_nullable"] is None, (kwargs, dumped)
    # and `serialize_as_any` is still defaulted beside it, which is what "independent"
    # was about: the nested child dumps through its own serializer either way.
    assert parent.model_dump(exclude_none=False)["child"] == {"spec_field": "ok"}
