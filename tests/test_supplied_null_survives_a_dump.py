"""A `null` the caller SUPPLIED at a property whose document admits one, through the dump.

`adcp-client-python-ilzs`'s sibling reading found that
`decisioning.handler._to_store_dict`'s patch shape turns "clear this field" back into
"leave it unchanged". The mechanism that keeps the three states apart already exists —
`adcp.types.base._restore_supplied_nulls`, gated on the caller asking for nulls — and this
file states the half of its contract that is SETTLED, so a future change cannot quietly
drop it.

**What is settled, and is asserted here.** `core/targeting-input.json` states the three
states outright: *"omission inherits the product default on create or leaves the stored
dimension unchanged on update; null explicitly suppresses"*. So for a property whose
document admits `null`:

* a supplied `null` survives a dump that asks for nulls, at every nesting depth;
* a property the caller never mentioned is absence under every reading, and an UNSET `None`
  is never restored — restoring it would invent the one command the document distinguishes.

**What is NOT asserted here, deliberately.** Whether a plain `model_dump(exclude_none=False)`
owes the same restoration is the owner's open question: `AdCPBaseModel.model_dump_as_received`
records that the two tests in `tests/test_targeting_overlay_compat.py` disagree about it, and
that *"widening the restoration to every caller would pick a side of a question that is the
owner's"*. This file asks nothing of that side.

**The wire question is asked through `strict_validate`** and never a bare constructor, which
is the owner's ruling: a test grading wire behaviour against a bare constructor or a bare
dump is asking the wrong object. So the model under test is parsed from a payload the
document admits, and the document's answer is read through `_refuse_at`.
"""

from __future__ import annotations

import pytest

from adcp.types._base import _refuse_at, omits_none, omits_null
from adcp.types._schemas.media_buy.update_media_buy_request import UpdateMediaBuyRequest

#: A request the document admits, with `frequency_cap` SUPPLIED as `null`. The node is
#: `media-buy/update-media-buy-request.json#/properties/frequency_cap`, an
#: `anyOf` over the cap and `{"type": "null"}`, whose description reads "Replace the hard
#: MediaBuy-level frequency cap; null removes it".
CLEARED: dict[str, object] = {
    "adcp": {"major_versions": [1]},
    "idempotency_key": "idem-0123456789abcdef",
    "media_buy_id": "mb-0123456789",
    "account": {"account_id": "acct-0123456789"},
    "frequency_cap": None,
}

#: The same request with the property never mentioned.
UNSET: dict[str, object] = {k: v for k, v in CLEARED.items() if k != "frequency_cap"}


def test_the_document_admits_the_supplied_null_and_the_absence_alike() -> None:
    """Both payloads, through `_refuse_at`, which resolves the conjunction.

    Requiredness and nullability are a conjunction, so the `anyOf` branch is never read in
    isolation: this document composes `core/version-envelope.json` one `allOf` up, and
    `_refuse_at` is what gives the same answer `strict_validate` gives.
    """
    ref = UpdateMediaBuyRequest.__adcp_schema__
    _refuse_at(ref, CLEARED, "supplied null")
    _refuse_at(ref, UNSET, "omitted")


def test_the_field_carries_the_marker_for_a_document_that_admits_null() -> None:
    """`OmittedWhenNone` and not `OmittedNotNull`, read through the predicates.

    The two markers share one `exclude_if` object -- they owe pydantic-core the same answer
    -- so the distinction is readable only through the halves. Reading it off the exclusion
    answers `True` for both, which is the defect `adcp-client-python-hsht` records.
    """
    field = UpdateMediaBuyRequest.model_fields["frequency_cap"]
    assert omits_none(field) is True, "the document admits null here, so OmittedWhenNone"
    assert omits_null(field) is False, "OmittedNotNull would strike the null branch"


def test_strict_validate_keeps_the_supplied_null_in_the_fields_set() -> None:
    """The wire half: the document's own entry point accepts it and records that it came.

    `model_fields_set` is what separates "supplied as null" from "never mentioned", and it
    is the input to every reading below.
    """
    cleared = UpdateMediaBuyRequest.strict_validate(CLEARED)
    assert "frequency_cap" in cleared.model_fields_set
    assert cleared.frequency_cap is None

    unset = UpdateMediaBuyRequest.strict_validate(UNSET)
    assert "frequency_cap" not in unset.model_fields_set
    assert unset.frequency_cap is None


def test_a_dump_that_asks_for_nulls_keeps_the_supplied_one_and_drops_the_unset_one() -> None:
    """The settled half of the three states, as one pair.

    A single assertion on either payload would pass for the wrong reason: keeping every
    `None` passes the first and fails the second, and dropping every `None` does the
    reverse. Only the pair states the contract.
    """
    cleared = UpdateMediaBuyRequest.strict_validate(CLEARED).model_dump_as_received(
        exclude_unset=True
    )
    assert "frequency_cap" in cleared, (
        "a null the caller SUPPLIED at a property whose document admits one was erased, so "
        "'clear this field' reached the store as 'leave it unchanged'"
    )
    assert cleared["frequency_cap"] is None

    unset = UpdateMediaBuyRequest.strict_validate(UNSET).model_dump_as_received(exclude_unset=True)
    assert "frequency_cap" not in unset, (
        "a property the caller never mentioned was restored as an explicit null, which "
        "invents the one command the document distinguishes"
    )


def test_the_restoration_reaches_a_nested_property_and_not_only_the_root() -> None:
    """Depth, because the restoration is a serializer and not a `model_dump` override.

    Put on the method it reached a top-level `frequency_cap` and not the
    `packages[0].targeting_overlay.geo_countries` one field below it: pydantic-core
    serialises a nested model through its serializer and never through its Python
    `model_dump`.
    """
    payload = {
        **UNSET,
        "packages": [
            {"package_id": "pkg-0123456789", "targeting_overlay": {"geo_countries": None}}
        ],
    }
    dumped = UpdateMediaBuyRequest.strict_validate(payload).model_dump_as_received(
        exclude_unset=True
    )
    overlay = dumped["packages"][0]["targeting_overlay"]
    assert overlay == {"geo_countries": None}, (
        f"the nested supplied null did not survive: {overlay}"
    )


@pytest.mark.parametrize("asked", [True, False], ids=["asks for nulls", "default dump"])
def test_an_unset_none_is_absence_under_every_reading(asked: bool) -> None:
    """The half that holds whatever the caller asks, so the default path cannot move.

    `None` is absence in Python by §2's own row, so a property never mentioned is absent
    whether or not the caller asked for nulls. This is the clause that proves the default
    dump is untouched by anything the restoration does.
    """
    unset = UpdateMediaBuyRequest.strict_validate(UNSET)
    dumped = (
        unset.model_dump_as_received(exclude_unset=True) if asked else unset.model_dump(mode="json")
    )
    assert "frequency_cap" not in dumped


#: A cap the document ADMITS, so the third state is measured and not assumed.
#: `max_impressions` alone is refused -- the node states `dependencies` requiring `per` --
#: which is why this carries all three keys.
A_CAP: dict[str, object] = {
    "max_impressions": 3,
    "per": "devices",
    "window": {"interval": 1, "unit": "days"},
}


@pytest.mark.parametrize(
    ("state", "wire", "key_expected", "value_expected"),
    [
        ("absent", {}, False, None),
        ("explicitly null", {"frequency_cap": None}, True, None),
        ("set to a value", {"frequency_cap": A_CAP}, True, A_CAP),
    ],
)
def test_the_store_patch_carries_all_three_states_apart(
    state: str, wire: dict[str, object], key_expected: bool, value_expected: object
) -> None:
    """The decisioning layer's patch shape, one clause per state the document admits.

    `_refuse_at` admits all three at this node, and the document's own description gives
    the middle one its meaning: *"Replace the hard MediaBuy-level frequency cap; null
    removes it."* Absent is "leave it unchanged" and null is "remove it", so a patch shape
    that answers both with the key missing has lost a command.

    This is what `_to_store_dict` answered before it moved to `model_dump_as_received`:
    the `OmittedWhenNone` marker's serialisation half is an `exclude_if` on the FIELD, and
    pydantic applies that before any dump flag, so the `exclude_none=False` the caller
    passed was read and then overruled.
    """
    from adcp.decisioning.handler import _to_store_dict

    payload = {**UNSET, **wire}
    _refuse_at(UpdateMediaBuyRequest.__adcp_schema__, payload, state)
    patch = _to_store_dict(UpdateMediaBuyRequest.strict_validate(payload), patch=True)
    assert ("frequency_cap" in patch) is key_expected, (
        f"state {state!r}: the document admits it and the patch shape answered "
        f"present={'frequency_cap' in patch}, expected {key_expected}"
    )
    if key_expected:
        assert patch["frequency_cap"] == value_expected


def test_the_store_patch_keeps_a_nested_cleared_dimension() -> None:
    """Depth again, through the decisioning layer rather than the dump directly.

    `core/targeting-input.json` states the three states for every dimension it names, so a
    cleared `geo_countries` one field below the root is the same command as a cleared cap
    at it.
    """
    from adcp.decisioning.handler import _to_store_dict

    payload = {
        **UNSET,
        "packages": [
            {"package_id": "pkg-0123456789", "targeting_overlay": {"geo_countries": None}}
        ],
    }
    patch = _to_store_dict(UpdateMediaBuyRequest.strict_validate(payload), patch=True)
    package = patch["packages"][0]
    assert package["targeting_overlay"] == {"geo_countries": None}
    assert "daily_budget_cap" not in package, (
        "a field the caller never mentioned reached the store, so exclude_unset no longer "
        "holds and every unset property now reads as a command"
    )
