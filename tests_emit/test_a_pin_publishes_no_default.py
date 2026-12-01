"""**A PINNED PROPERTY PUBLISHES NO ``default`` ITS PIN REFUSES**, asserted over every
pinned position of the tree.

``adcp-client-python-rgra``'s gate sentence is *"no unpinned required property gained a
default"*.  This is its MIRROR: a default on a property the document pins, read from the
other side -- not whether a default was invented into ``model_fields``, but whether
``model_json_schema()`` STATES one the pin refuses.

**THE DEFECT, measured on trunk at 3f6d3c6aa.**
``adcp.types._schemas.media_buy.acceptance_policy_profile.Scope`` published, for
``all_jurisdictions``::

    {"const": true, "default": null, "type": "boolean"}

``media-buy/acceptance-policy-profile.json`` states that node as ``{"const": true,
"type": "boolean"}``, the property is OPTIONAL, and the document states no ``default``
keyword anywhere.  So the published ``null`` is refused by the ``const`` AND by the
stated ``type``, and it is published to every consumer who generates code or validators
from our schema.  Not one position: **139 of the tree's 966 const-pinned positions --
every optional one of them**, against 827 required ones publishing none.

**IT IS NOT ``rgra``'s CASE, which is the boundary this file sits against.**  That row
permits ``default = THE CONST`` on a pinned REQUIRED property
(``adcp.types._base.PinnedDefault``), and its argument is that the pin is the only value
the node admits, so the accepted set over documents does not move.  A published ``null``
where the const is ``true`` has no such argument: ``null`` is neither the pin nor of the
stated type, so nothing about it is the document's.  Both readings are asserted here --
``default == the pin`` passes, ``default != the pin`` fails -- so this gate cannot
become a ban on ``rgra``'s decision if a pinned required property ever publishes one.

**THE REPAIR IS A ROUTE SPLIT OVER SURFACES, AND THE TWO HALVES DIVERGE DELIBERATELY**
(``codegen.render.UNPUBLISHED_DEFAULT``, the worked example being
``adcp.types._base.omits_null``).  The PYTHON side keeps ``= None``, because an
optional property must be omittable from a constructor and that is correct ergonomics;
the PUBLISHED SCHEMA states no default the document does not admit.  Nothing else moves,
and that is asserted rather than claimed
(:func:`test_the_python_surface_at_a_repaired_position_is_unmoved`): validation already
refused the incoming ``null`` and the dump already emitted none, both through
the absence rule, so the defect lived on the publication surface alone.

**THE READING IS PERTURBED, because the failure this file is most likely to suffer is
its own.**  A census over ``model_json_schema()`` that stopped recognising a pin would
report zero violations and zero pins, and "repaired" and "the predicate lost its
subject" would be the same green.  So :func:`test_the_reading_finds_a_pin_that_does`
hands the reading a model carrying the exact shape trunk carried and requires it to be
reported, and every set here is named through ``nodeset.claimed``.
"""

from __future__ import annotations

import collections
from enum import StrEnum
from typing import Annotated, Any, Literal, NamedTuple

from nodeset import claimed, partitions
from pydantic import ConfigDict, Field

from adcp.types._base import omits_null
from adcp.types.base import AdCPBaseModel
from survey import invented_defaults

#: **The pins this compiler does NOT reach, named as a set and not as an allowlist.**
#:
#: ``codegen.render._admits_one_value`` answers off the position's own
#: :class:`codegen.ir.TypeRef`, and a property whose type is a REFERENCE to an
#: enumeration class with one member has its cardinality on the referenced enum's
#: declaration instead -- ``TypeRef`` carries no vocabulary size, so the field cannot see
#: it.  These two positions are that shape: each ``$ref``s a one-member ``enum`` and each
#: still publishes ``default: null``, which that ``enum`` refuses exactly as a ``const``
#: would.
#:
#: Kept here rather than silently excluded from the census, because a gate that bounds
#: its own coverage and does not say so reads as "covered everything".  A THIRD such
#: position reddens :func:`test_the_pin_behind_a_reference_is_the_declared_residue`, and
#: so does repairing one of these two without recording it.  The change that closes them
#: is a vocabulary size on ``codegen/ir.py``'s ``TypeRef``, which this commit does not
#: touch.
BEHIND_A_REFERENCE = {
    (
        # **RE-PINNED, NOT GROWN.**  This was
        # ``...WholesaleFeedEventWholesaleFeedBulkChangeFeedPayload`` until ``e46801dff``
        # ("option D lands with the re-emit -- the longest name falls 101 to 61") shortened
        # every such name, and the record was not re-pinned with it -- so this clause was
        # red on trunk from that commit, naming a class the emitted tree no longer declares.
        # The SUBJECT is unchanged and so is the size of the residue; a third position here
        # would still be a new defect.
        "adcp.types._schemas.core.wholesale_feed_event"
        ".WholesaleFeedBulkChangeFeedPayload",
        "recommendation",
    ),
    (
        "adcp.types._schemas.protocol.get_adcp_capabilities_response.WebhookSigning",
        "profile",
    ),
}

#: The witness ``adcp-client-python-0z0u`` names, as ``(class, property)``: the one row of
#: its ``contradicts`` kind that reached a live class of ours.
WITNESS = (
    "adcp.types._schemas.media_buy.acceptance_policy_profile.Scope",
    "all_jurisdictions",
)


class Pinned(NamedTuple):
    """One published position whose subschema admits EXACTLY ONE value."""

    #: ``"<module>.<Class>"``, the key ``invented_defaults.our_classes`` reports.
    key: str
    #: The property's WIRE name, which is how the published schema keys it.
    prop: str
    #: ``"inline"`` where the position's own subschema states the pin, ``"reference"``
    #: where it is a ``$ref`` to a ``$defs`` entry that states it.
    via: str
    #: Whether the document's conjunction requires the property, as published.
    required: bool
    #: The values the pin admits -- a 1-tuple, whether it was spelled ``const`` or as a
    #: one-member ``enum``.  ``codegen.intersect.as_enum``'s equivalence, read on the
    #: published side: "a ``const`` is a one-member vocabulary".
    admits: tuple[Any, ...]
    #: Whether a ``default`` keyword is published at the position, and its value.  The
    #: two are separate because ``None`` is a legitimate value for the keyword to carry
    #: and is exactly the one this file is about.
    publishes_default: bool
    default: Any


#: The keywords that may sit beside a ``$ref`` and leave it a bare reference: the two
#: annotations pydantic writes at a field, and the ``default`` this file is about.
_REF_SIBLINGS = frozenset({"$ref", "default", "description", "title"})


def _admitted(node: Any) -> tuple[Any, ...] | None:
    """The values ``node`` pins, or ``None`` where it pins nothing.

    One subschema, both spellings.  A ``const`` is a 1-tuple by construction; an ``enum``
    is one only when it has a single member, and a two-member ``enum`` is not a pin and
    is not this file's subject.
    """
    if not isinstance(node, dict):
        return None
    if "const" in node:
        return (node["const"],)
    members = node.get("enum")
    if isinstance(members, list) and len(members) == 1:
        return (members[0],)
    return None


def pinned_in(published: dict[str, Any], key: str = "") -> list[Pinned]:
    """Every pinned position of ONE class's published schema.

    **The OWN properties and not the whole document**, which is what makes the census one
    row per position: ``model_json_schema()`` inlines every referenced class under
    ``$defs``, so a reading that walked the whole tree would report one class's property
    once per class that references it -- ``Scope.all_jurisdictions`` appeared eleven
    times under that reading.  Each class is visited in its own right, so each position
    is counted at the class that declares it.

    **A bare ``$ref`` is followed one hop**, because that is how pydantic publishes a
    field whose type is a named enumeration: the siblings (``default``, ``description``)
    stay at the property and the pin is in the ``$defs`` entry.  Followed only where the
    property states nothing of its own beyond those siblings -- a ``$ref`` inside an
    ``anyOf`` or beside a second constraint is a composition and not a pin.
    """
    defs = published.get("$defs") or {}
    required = set(published.get("required") or [])
    found: list[Pinned] = []
    for prop, node in (published.get("properties") or {}).items():
        if not isinstance(node, dict):
            continue
        admits, via = _admitted(node), "inline"
        if admits is None and "$ref" in node and set(node) <= _REF_SIBLINGS:
            admits, via = _admitted(defs.get(node["$ref"].rsplit("/", 1)[-1], {})), "reference"
        if admits is None:
            continue
        found.append(
            Pinned(
                key=key,
                prop=prop,
                via=via,
                required=prop in required,
                admits=admits,
                publishes_default="default" in node,
                default=node.get("default"),
            )
        )
    return found


def _tree() -> list[Pinned]:
    """Every pinned position of the emitted tree, one row per declaring class.

    ``our_classes`` walks the package and can report one module twice, so the classes are
    taken by key: a position counted twice is a position that cannot be partitioned.
    """
    out: list[Pinned] = []
    for key, cls in {k: c for k, c in invented_defaults.our_classes()}.items():
        try:
            published = cls.model_json_schema()
        except Exception:  # noqa: BLE001 -- a class that will not publish is not a reading
            continue
        out.extend(pinned_in(published, key))
    return out


def _admits(pin: Any, value: Any) -> bool:
    """Does ``pin`` admit the published ``default``?

    ``==`` alone is not the question.  ``True == 1`` and ``False == 0`` in Python and
    neither pair is one value in JSON, so a published ``default: 1`` would read as
    admitted by ``const: true``; booleanness is compared first and the equality second.
    Population 0 today -- every published default this file reports is ``null`` -- and
    the strict reading errs toward REPORTING, which is the direction a gate may err in.
    """
    if isinstance(pin, bool) != isinstance(value, bool):
        return False
    return bool(pin == value)


def _refused(rows: list[Pinned]) -> set[tuple[str, str]]:
    """The positions publishing a ``default`` their own pin does not admit."""
    return {
        (row.key, row.prop)
        for row in rows
        if row.publishes_default and not any(_admits(pin, row.default) for pin in row.admits)
    }


# --------------------------------------------------------------------------- #
# 1. the population, named and partitioned, so no claim below holds vacuously
# --------------------------------------------------------------------------- #
def test_the_pinned_positions_are_named_and_partitioned() -> None:
    """Every pinned position of the tree, split by how the pin is spelled and whether
    the document requires the property.

    The partition is the reading's own shape rather than a count: ``inline`` is what
    ``codegen.render._admits_one_value`` reaches and ``reference`` is the ceiling it
    names, ``required`` is ``rgra``'s side and ``optional`` is this file's, and a
    position that is neither would be a shape the reading met and nobody claimed.
    """
    rows = _tree()
    positions = claimed("pinned positions", {(r.key, r.prop) for r in rows})
    assert len(positions) == len(rows), {
        "a position is reported twice": sorted(
            k for k, n in collections.Counter((r.key, r.prop) for r in rows).items() if n > 1
        )
    }

    by_shape: dict[str, set[tuple[str, str]]] = collections.defaultdict(set)
    for row in rows:
        by_shape[f"{row.via}_{'required' if row.required else 'optional'}"].add(
            (row.key, row.prop)
        )
    partitions(positions, **by_shape)

    # The two the claims below range over, named so that neither can empty out quietly.
    claimed("inline pins, optional", by_shape["inline_optional"])
    claimed("inline pins, required", by_shape["inline_required"])
    assert WITNESS in by_shape["inline_optional"], (
        "0z0u's witness is not an optional inline pin any more; if the document moved, "
        "re-read it -- if the reading moved, this file has lost its subject"
    )


# --------------------------------------------------------------------------- #
# 2. the claim: == 0, over the population the compiler decides
# --------------------------------------------------------------------------- #
def test_no_pin_publishes_a_default_its_pin_refuses() -> None:
    """**THE GATE, and it is ``== 0`` rather than a census.**

    Stated over every position whose own subschema states the pin -- which is exactly
    what ``codegen.render._admits_one_value`` decides and therefore exactly what the
    repair is answerable for.  ``rgra``'s side is inside the population and not carved
    out of it: a required pinned property publishing ``default`` equal to its pin passes
    this assertion, because the pin admits that value, and one publishing anything else
    fails it.  So the two readings are one sentence and this gate cannot be satisfied by
    withdrawing the other row's decision.

    The witness is asserted by name as well as by the set, because a set-wide zero and
    "the position is still read and still clean" are different claims and the second is
    the one that would catch the reading drifting off ``Scope``.
    """
    rows = [r for r in _tree() if r.via == "inline"]
    claimed("inline pinned positions", {(r.key, r.prop) for r in rows})
    assert not _refused(rows), {
        "a pinned property publishes a default its pin refuses": sorted(_refused(rows))
    }

    scope = next(r for r in rows if (r.key, r.prop) == WITNESS)
    assert scope.admits == (True,), scope
    assert not scope.publishes_default, (
        "media-buy/acceptance-policy-profile.json's scope.all_jurisdictions publishes a "
        "`default` again; the document states none and its const is `true`"
    )


def test_the_pin_behind_a_reference_is_the_declared_residue() -> None:
    """The positions the compiler cannot reach, by MEMBERSHIP and with the reason.

    :data:`BEHIND_A_REFERENCE` carries why: the pin is a one-member ``enum`` on a
    referenced declaration, and ``codegen.ir.TypeRef`` carries no vocabulary size for the
    field to read.  RED on a third such position -- a new defect -- and RED on one of the
    two being repaired without the record moving, which is the instruction this residue
    comes with rather than an allowance to grow it.
    """
    rows = [r for r in _tree() if r.via == "reference"]
    claimed("pins behind a reference", {(r.key, r.prop) for r in rows})
    assert _refused(rows) == BEHIND_A_REFERENCE, {
        "publishes a default its pin refuses and is not on record": sorted(
            _refused(rows) - BEHIND_A_REFERENCE
        ),
        "on record and clean -- if repaired, delete it from BEHIND_A_REFERENCE": sorted(
            BEHIND_A_REFERENCE - _refused(rows)
        ),
    }


# --------------------------------------------------------------------------- #
# 3. the other surface, which the repair must NOT have moved
# --------------------------------------------------------------------------- #
def test_the_python_surface_at_a_repaired_position_is_unmoved() -> None:
    """**THE WHOLE POINT IS THAT THE TWO SURFACES DIFFER, so both are read.**

    At every optional inline pin: the field's Python default is still ``None``, the field
    is still not required, and ``omits_null`` still holds of it -- so a constructor
    may omit the property, the attribute reads back as ``None``, and the ``null`` the
    document refuses is still refused on the JSON route.  The marker that drops the
    published keyword carries no validation and no serialisation half, and this is what
    says so.

    And the witness's three surfaces by hand, because the claim this file makes is about
    a divergence and a set-wide reading of one side cannot show one.
    """
    rows = [r for r in _tree() if r.via == "inline" and not r.required]
    by_key = {k: c for k, c in invented_defaults.our_classes()}
    positions = claimed("optional inline pins", {(r.key, r.prop) for r in rows})
    moved = []
    for key, prop in sorted(positions):
        fields = by_key[key].model_fields
        found = [f for n, f in fields.items() if (f.alias or n) == prop]
        assert len(found) == 1, f"{key}.{prop}: {len(found)} fields key this property"
        field = found[0]
        if field.default is not None or field.is_required() or not omits_null(field):
            moved.append((key, prop, repr(field.default), field.is_required()))
    assert not moved, {"the Python surface moved at a repaired position": moved}

    from adcp.types._schemas.media_buy.acceptance_policy_profile import Scope

    whole = {"subject_categories": ["privacy"], "applies_to": ["creative"]}
    # PUBLICATION: the pin and the type the document states, the two annotations pydantic
    # writes, and NOTHING ELSE.  The keyword SET and not the whole mapping, so a
    # description the document rewords at a schema bump is not a failure here.
    published = Scope.model_json_schema()["properties"]["all_jurisdictions"]
    assert set(published) == {"const", "description", "title", "type"}, published
    assert (published["const"], published["type"]) == (True, "boolean"), published
    # VALIDATION: unmoved, and it was never the defect.
    try:
        Scope.model_validate_json(
            '{"subject_categories": ["privacy"], "applies_to": ["creative"], '
            '"all_jurisdictions": null}'
        )
    except Exception:  # noqa: BLE001 -- any refusal is the claim; the error shape is not
        pass
    else:  # pragma: no cover - the line above is the claim
        raise AssertionError("an explicit JSON null is admitted at a node refusing one")
    # CONSTRUCTION and DUMP: the property is omittable and omitted, with no `null`.
    built = Scope.model_validate({**whole, "all_jurisdictions": True})
    assert built.all_jurisdictions is True
    assert "all_jurisdictions" not in Scope.model_validate(
        {**whole, "jurisdictions": ["US"]}
    ).model_dump(mode="json")


def test_no_field_the_marker_reaches_has_a_default_to_suppress() -> None:
    """**THE MARKER MAY ONLY DROP A KEYWORD NO DOCUMENT STATES, and this is what holds
    that true where the field itself cannot say so.**

    At a property whose own node pins, ``codegen.render._field`` keys the marker on the
    document stating no ``default`` and refuses the one co-occurrence it could not
    survive.  At the 39 properties whose pin is on a local ALIAS the marker is on the
    ALIAS's line and is INHERITED, so the referencing field has no say -- and a document
    that began stating a ``default`` at one of those would have it silently dropped from
    the published schema, which is the same class of defect as the one this file repairs,
    pointing the other way.

    So the claim is made of the FIELDS the marker reaches: a Python default of ``None``
    is the SDK's spelling of "the document states none" (``omits_null``), and
    anything else is a value the document gave and the publication owes.  RED names the
    position, and the repair is to key the alias's marker on its referrers' defaults
    rather than to delete this.

    **The marker is recognised by its CALLABLE ``json_schema_extra`` and not by
    identity**: pydantic copies a field's metadata when a subclass redeclares the field,
    so an identity read answers for some fields and not others.  Every other
    ``json_schema_extra`` this compiler writes is a dict literal (``format``,
    ``uniqueItems``, a constructed ``default``), which is asserted here too -- so "the
    only callable is the marker" is measured rather than assumed.
    """
    carried, dicts = {}, set()
    for key, cls in {k: c for k, c in invented_defaults.our_classes()}.items():
        for name, field in cls.model_fields.items():
            extra = field.json_schema_extra
            if callable(extra):
                carried[(key, field.alias or name)] = field
            elif extra is not None:
                dicts.add((key, field.alias or name))
    claimed("fields whose json_schema_extra is a dict", dicts)
    reached = claimed("fields the publication marker reaches", set(carried))
    # A REQUIRED field has no default at all (``PydanticUndefined``) and publishes none,
    # so the marker is a no-op there and there is nothing for it to drop.  The claim is
    # about a field that HAS a default: it must be the ``None`` that spells absence.
    wrong = {
        at: repr(field.default)
        for at, field in carried.items()
        if not field.is_required() and field.default is not None
    }
    assert not wrong, {
        "the marker would drop a `default` the document states": sorted(wrong.items())
    }
    assert WITNESS in reached, (
        "0z0u's witness no longer carries the marker; the repair has come off the "
        "position it was measured on"
    )


# --------------------------------------------------------------------------- #
# 4. the reading, perturbed -- it must still be able to see the defect
# --------------------------------------------------------------------------- #
def test_the_reading_finds_a_pin_that_does() -> None:
    """A model carrying trunk's exact shape, and the reading has to report it.

    Written out rather than read from git, for the reason
    ``test_the_invented_default_set`` writes its own witness out: what is graded is the
    PREDICATE, not a past revision's bytes.  Both spellings and both routes to them are
    perturbed -- an inline ``const`` and a one-member ``enum`` behind a ``$ref``, which
    are the two shapes the tree actually has -- so neither arm of :func:`_admitted` and
    neither arm of :func:`pinned_in` can stop matching unnoticed.  And a pinned property
    publishing THE PIN ITSELF is here to hold ``rgra``'s reading open: it is a pinned
    position with a published default, and it must not be reported.
    """

    class Vocabulary(StrEnum):
        ONLY = "only"

    #: ``AdCPBaseModel`` and not a bare ``BaseModel``, because what this fixture claims to
    #: be is *"as trunk published it"* and the striking of an optional property's null arm
    #: is the BASE's now: ``AdCPBaseModel.__get_pydantic_json_schema__``, one hook per model,
    #: where it used to be ``OmittedNotNull`` written beside every field.  A bare
    #: ``BaseModel`` here would publish ``anyOf: [{const: true}, {type: null}]`` -- a
    #: rendering no emitted class has -- and ``pinned_in`` would correctly find no pin in it.
    class AsTrunkPublishedIt(AdCPBaseModel):
        model_config = ConfigDict(extra="forbid")

        pinned: Annotated[Literal[True] | None, Field(description="d")] = None
        vocabulary: Vocabulary | None = None
        the_pin_itself: Literal["x"] = "x"

    rows = pinned_in(AsTrunkPublishedIt.model_json_schema(), key="AsTrunkPublishedIt")
    seen = claimed("the perturbed model's pins", {(r.prop, r.via) for r in rows})
    assert seen == {
        ("pinned", "inline"),
        ("vocabulary", "reference"),
        ("the_pin_itself", "inline"),
    }, sorted(seen)
    assert _refused(rows) == {
        ("AsTrunkPublishedIt", "pinned"),
        ("AsTrunkPublishedIt", "vocabulary"),
    }, sorted(_refused(rows))
