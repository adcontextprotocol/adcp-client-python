"""``model_dump()`` writes wire names for aliased fields (#1615).

The generator aliases a wire key that is not a Python identifier
(``$schema`` -> ``field_schema``, ``pass`` -> ``pass_``). In SDK 9 a dump
without ``by_alias=True`` wrote the Python name, which is not a key the
schema admits; the SDK's own wire paths passed ``by_alias`` and adopters
dumping a model themselves did not. SDK 10 makes the wire name the default,
and ``tests/conformance/test_wire_round_trip.py`` holds every generated
model to it with no ``alias_emitted`` allowance.
"""

from __future__ import annotations

import json
from typing import Annotated

import pytest
from pydantic import Field

from adcp.types.base import AdCPBaseModel


class _Aliased(AdCPBaseModel):
    field_schema: Annotated[str, Field(alias="$schema")]
    pass_: Annotated[list[str] | None, Field(alias="pass")] = None
    plain: str | None = None


def _aliased_fields(model: type[AdCPBaseModel]) -> dict[str, str]:
    return {
        name: field.alias
        for name, field in model.model_fields.items()
        if field.alias is not None and field.alias != name
    }


@pytest.mark.parametrize("dump", ["model_dump", "model_dump_json"])
def test_default_dump_writes_the_wire_name(dump: str) -> None:
    model = _Aliased.model_validate({"$schema": "https://example.com/ext.json", "pass": ["a"]})
    out = model.model_dump(mode="json") if dump == "model_dump" else model.model_dump_json()
    data = out if isinstance(out, dict) else json.loads(out)
    assert data == {"$schema": "https://example.com/ext.json", "pass": ["a"]}


def test_by_alias_false_restores_the_python_name() -> None:
    model = _Aliased.model_validate({"$schema": "https://example.com/ext.json"})
    assert model.model_dump(mode="json", by_alias=False) == {
        "field_schema": "https://example.com/ext.json"
    }


def test_construction_accepts_both_spellings() -> None:
    by_wire = _Aliased.model_validate({"$schema": "https://example.com/ext.json"})
    by_name = _Aliased(field_schema="https://example.com/ext.json")
    assert by_wire == by_name
    assert by_name.model_dump(mode="json") == {"$schema": "https://example.com/ext.json"}


def test_model_dump_as_received_is_unchanged() -> None:
    """The wire name survives this dump too, and the unmarked ``None`` is omitted.

    ``plain`` is declared here with no ``adcp.types._base.OmittedWhenNone``, which is the
    marker that says a property's DOCUMENT admits an explicit ``null`` and the only thing
    ``_restore_supplied_nulls`` restores on. Without it §2's dump row applies and an
    optional ``None`` is omitted -- the index again: *"an optional one is omitted whatever
    its type admits"*. This clause expected ``plain: None`` back, which no rule in force
    produces and which the marker's removal settled.

    The gate is right for a GENERATED class rather than merely conservative: a document
    that refuses ``null`` at a property refuses it at validation too, so a received
    ``null`` can only ever sit at a property whose document admits one, and that property
    carries the marker. 172 of the tree's 22,731 fields do.
    """
    model = _Aliased.model_validate({"$schema": "https://example.com/ext.json", "plain": None})
    assert model.model_dump_as_received() == {"$schema": "https://example.com/ext.json"}


def test_every_generated_alias_is_its_serialization_alias() -> None:
    """Every aliased key in the generated tree serializes under its wire name.

    **WALKED OVER ``adcp.types._schemas``, WHICH IS WHERE THE CLASSES ARE.** This walked
    ``adcp.types.domains`` and found 4 modules against that tree's 1,194, so it graded
    almost nothing: ``domains/`` is the TYPING-STUB tree ``codegen.mirror.stubs`` writes
    and holds ``.pyi`` files, with real modules under ``trust/v1`` alone. A runtime
    ``adcp.types.domains.core.product`` resolves because the package binds the
    ``_schemas`` module under a second name in ``sys.modules``, which is an attribute
    lookup and not a file ``pkgutil`` can walk.

    The collected set says so on its own: ``$schema`` was the only alias reached, and
    the six this asserted were failing against a population of 4. Over ``_schemas`` the
    answer is **31 aliased fields across 2,643 classes, 7 distinct pairs** -- the six
    below and ``id`` -> ``$id``, which the old assertion could not have named because it
    never saw one.
    """
    import importlib
    import pkgutil

    import adcp.types._schemas as schemas

    seen: set[str] = set()
    for info in pkgutil.walk_packages(schemas.__path__, prefix=schemas.__name__ + "."):
        try:
            module = importlib.import_module(info.name)
        except ImportError:
            # A removed-schema shim that raises on import (``enums.format_category``).
            continue
        for obj in vars(module).values():
            if not (isinstance(obj, type) and issubclass(obj, AdCPBaseModel)):
                continue
            for python_name, alias in _aliased_fields(obj).items():
                seen.add(alias)
                field = obj.model_fields[python_name]
                assert field.serialization_alias in (None, alias), (obj, python_name)
                assert obj.model_config.get("serialize_by_alias") is True, obj
    assert {"$schema", "$id", "pass", "from", "media-buy", "_truncation", "2xl"} <= seen
