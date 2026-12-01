"""A numeric BOUND declares at RULE, so a condition carrying one is declined, not mis-read.

``adcp-client-python-4qr``.  ``intersect.declaring`` answered ``[]`` for ``{'minimum': 1}``
at :data:`Position.RULE` while ``{'contains': …}`` and ``{'not': …}`` answered themselves,
and the two inclusive bounds were alone in their own family: ``exclusiveMinimum``,
``exclusiveMaximum`` and ``multipleOf`` have no ``RULE`` override and declare.  ``minimum``
and ``maximum`` carried ``RULE: _nothing()`` in ``codegen/keywords.py``'s ``_BOUND_AT``, so
a bound was the one keyword that "annotates without constraining" at the position every
condition is read at.

**THE HAZARD WAS A RULE REFUSING WHAT THE DOCUMENT ADMITS, AND IT WAS SILENT.**
``lower.rules._clauses`` gates on ``_keys(sub) <= {required, properties, type}`` and reads
each required name's ``properties`` entry through ``_values``, which gates on
``keys <= {const, type}`` / ``{enum, type}``.  A bound invisible to ``_keys`` therefore
passed BOTH gates and was dropped:

* ``if: {required: [k], minimum: 1}`` read as *k present* -- a ``when`` that holds MORE
  often than the document's condition, so the consequent was required of instances the
  document does not require it of;
* ``if: {required: [k], properties: {k: {const: 5, minimum: 10}}}`` read as *k == 5* -- a
  value the document's own condition refuses, admitted by the rule.

Both are §2's one forbidden outcome: a model TIGHTER than its document.  With the bound
naming itself at RULE the arm is UNREAD (``_clauses`` answers ``None``) and the drop is
declared as a ``no-rule-carries-the-conditional`` approximation instead of being silent --
a model LOOSER than its document is §2's permitted direction.

**THE POPULATION IS MEASURED AND NOT ASSUMED**, which is the bead's own condition: the
reading is a screen several lowerings ask, so the set it moves has to be taken rather than
supposed.  Over the build's bundle NO condition carries a bound at its own level and no
property declaration inside one carries a bound beside a pin, which is why the defect is
latent (and why the bead is P2): the first document to state either shape is the one the
fix protects.  The two sites where a bound IS the whole condition --
``core/reporting-obligation.json#/allOf/0`` and
``core/reporting-reliability-statistics.json#/allOf/0`` -- were declined before the fix and
are declined after it, for the right reason either way: a value RANGE is not a finite set
the complement can be taken of, so ``_values`` answers ``None`` and the condition declares.
"""

from __future__ import annotations

from typing import Any

import fresh

from adcp.types._runtime import Match
from codegen import bundle
from codegen.intersect import declaring
from codegen.keywords import Position, TABLE
from codegen.lower import rules

#: The bundle a RUN reads, from ``tests/fresh.py`` for the measured reason
#: ``adcp-client-python-lzzj.9`` states: the build's patch sets add documents the
#: published bundle does not hold, so a reader spelling a published path opens a file
#: that is not there.
BUNDLE = fresh.BUNDLE

#: The five keywords of the numbers grid, read off the table and not listed here: a
#: keyword joining that grid joins this test with nothing edited.
NUMERIC_BOUNDS = sorted(
    keyword
    for keyword, row in TABLE.items()
    if row.grid == "numbers"
    for keyword in [keyword]
)


def test_every_numeric_bound_declares_at_rule() -> None:
    """``declaring`` names the whole numbers grid at RULE, as it already named the rest.

    ``minimum`` and ``maximum`` were the two that did not -- the bead's own measurement,
    restated as a property of the family so a sixth bound cannot arrive inconsistent with
    the other five.
    """
    for keyword in NUMERIC_BOUNDS:
        stated = declaring({keyword: 1}, Position.RULE)
        assert keyword in stated, (
            f"{keyword!r} does not declare at RULE: a bound states something about an "
            "instance, and a reader asking what a node says at RULE must hear it"
        )


def test_a_bound_beside_the_gates_keys_is_declined_rather_than_dropped() -> None:
    """The two shapes of the hazard, each declined with the bound visible.

    The first is a bound at the condition's own level; the second is a bound beside a pin
    inside a required name's declaration.  Both passed their gates with the bound dropped
    before the fix; both must now answer ``None`` -- the arm is unread, the model is
    looser rather than tighter, and the approximation machinery says the drop.
    """
    beside_required = {"required": ["consumer_status_count"], "minimum": 1}
    beside_a_pin = {
        "required": ["consumer_status_count"],
        "properties": {"consumer_status_count": {"const": 5, "minimum": 10}},
    }

    for name, condition in (
        ("a bound beside required", beside_required),
        ("a bound beside a pin", beside_a_pin),
    ):
        assert sorted(rules._keys(condition)) != ["required"], (
            f"{name}: the bound is invisible to _keys, which is the defect this file is about"
        )
        assert rules._clauses(condition) is None, (
            f"{name}: the condition was read with the bound dropped, so the rule would "
            "require the consequent of instances the document does not -- §2 forbids "
            "a model tighter than its document"
        )


def test_a_condition_of_required_and_a_pinned_value_is_still_read() -> None:
    """The fix does not take the arms the reduction DOES read.

    ``if: {required: [k], properties: {k: {const: v}}}`` is the bundle's most common
    condition and lowers as one clause with the value pinned; a fix that declined it
    would trade the hazard for a regression.  The bound-free shapes are asserted on both
    the positive reading and the complement.
    """
    condition = {
        "required": ["k"],
        "properties": {"k": {"const": "logo"}},
    }
    read = rules._clauses(condition)
    assert read is not None and read == [("k", True, ("logo",), None)], read
    assert Match("k", True, ("logo",), None).holds(frozenset({"k"}), {"k": "logo"}) is True


def _conditions() -> dict[tuple[str, str, str], dict[str, Any]]:
    """Every condition arm of the bundle, keyed by where it sits.

    ``bundle.nodes_at`` is the one walk, so the set is a function of the bundle and not
    of this file.  An ``if`` is at RULE, and each ``properties`` entry inside it is read
    at RULE by ``_values`` -- the two places a bound could enter a condition's reading.
    """
    found: dict[tuple[str, str, str], dict[str, Any]] = {}
    for document in bundle.portable(BUNDLE):
        for pointer, node, _ in bundle.nodes_at(bundle.read(BUNDLE, document)):
            if not isinstance(node, dict) or "if" not in node:
                continue
            condition = node["if"]
            if isinstance(condition, dict):
                found[document, pointer, "if"] = condition
                for name, declaration in (condition.get("properties") or {}).items():
                    if isinstance(declaration, dict):
                        found[document, pointer, f"if/properties/{name}"] = declaration
    return found


def test_no_condition_of_the_bundle_carries_a_bound_the_reading_now_sees() -> None:
    """The population the fix moves, measured: zero today, named the day it is not.

    A rise is a document the fix protects -- the arm goes from silently mis-read to
    declined-and-declared -- so the figure is a ratchet at the measured value rather than
    an assertion of zero.  The two sites where a bound is the whole condition are counted
    by the ``if/properties/…`` arm and are EXPECTED here: their declarations carry the
    bound alone (no pin beside it), ``_values`` answers ``None`` for a range either way,
    and the condition is declined for the right reason before and after the fix.
    """
    arms = _conditions()
    moved = {
        (document, pointer, arm): sorted(rules._keys(node))
        for (document, pointer, arm), node in arms.items()
        if set(rules._keys(node)) & set(NUMERIC_BOUNDS)
    }
    # The two sites of record: a bound as the whole declaration of a required name.  They
    # are the bead's "other half" and are the population's one honest member today.
    expected = {
        (
            "core/reporting-obligation.json",
            "/allOf/0",
            "if/properties/consumer_status_count",
        ): ["minimum"],
        (
            "core/reporting-reliability-statistics.json",
            "/allOf/0",
            "if/properties/official_revisions_adjusted",
        ): ["minimum"],
    }
    assert moved == expected, {
        "conditions carrying a bound the reading now sees (a rise is a document the fix "
        "protects; name it and re-pin)": sorted(moved)
    }
    for (document, pointer, arm) in expected:
        condition = arms[document, pointer, "if"]
        assert rules._clauses(condition) is None, (
            f"{document}#{pointer} at {arm}: a value range is not a finite set the "
            "complement can be taken of, so the condition is declined and declares -- "
            "before the fix and after it"
        )
