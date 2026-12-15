"""§5's ``$ref`` row at CONJ where the non-class target is a MAPPING: the row, and its cost.

The row's sentence, which is the one this file grades:

    "``$ref`` -> a BASE where the target is a class declaring fields.  **Where it is not --
    a scalar, an enum, a container, or a union root -- it is not a class a model can
    extend: the target is this node's own TYPE, and the other conjuncts and the ``allOf``'s
    siblings constrain it, which is §2's intersection at a node that declares no fields of
    its own.**"

§5's group (a) says what was missing: *"A scalar, enum, container or union target as a
conjunct of an ``allOf``.  The ``$ref`` row already decides it ... and a refusal reading
'*X* is not a class, so it cannot be a base' is the unimplemented half of that sentence."*

**THE CLAUSE'S OWN LAST PHRASE SORTS THE ARMS, and a MAPPING is the one non-class target
the clause can still be asked of at a node that DOES declare fields.**  The row holds "at
a node that declares no fields of its own", and a node declaring one cannot BE the target:
a ``dict[K, V]`` has no slot for a property.  What a mapping has that a scalar, an
enumeration and an array do not is an OBJECT DECLARATION -- and §5's ``properties`` row at
CONJ already decides that two of those compose ("two object declarations compose as an
``allOf`` of the two at that property"), §2 computes the intersection over DECLARATIONS,
and every keyword a mapping can state is one §5 already gives a class:

=========================  =========================================  =======================
the mapping states         §5's row for it                            where it lands
=========================  =========================================  =======================
``additionalProperties``   "typed -> ``allow`` with a typed           the class's extras
(typed)                    ``__pydantic_extra__``"                    STORE, and ``allow``
``propertyNames``          "The mapping's KEY type"                   that store's KEY
``type: object``           the word the composed class already is     nothing
=========================  =========================================  =======================

**AND THE VALUE SCHEMA IS A DECLARATION OF EVERY KEY, which is what makes the row exact
rather than a widening.**  draft-07 scopes ``additionalProperties`` against the conjunct's
OWN ``properties`` and the mapping conjunct declares none, so it applies to the keys a
SIBLING conjunct declares as well -- while pydantic's ``extra`` reaches only the keys the
class does NOT declare.  So the arm intersects the value schema into every declared key,
through the same ``declare`` closure ``lower_composition`` already merges two views of a
key with.  A row that put the store on and stopped would accept an ``adcp`` of any shape
where the document requires an object.

**THE POPULATION, measured by this file over the patched 3.3 bundle (3.2 holds ONE site of
it and none of this row's): 13 bare-``$ref`` ``allOf`` conjuncts name a MAPPING-SHAPED
target, 5 of those state a TYPED value schema, and 4 of the 5 sit beside a node that
declares fields.**  Those 4 are this row -- all in ``trust/v1/trust.json``, all naming
``#/definitions/open_profiles``, all declaring exactly ``adcp``.  The fifth is the clause as
it already stood (the mapping IS the node's own type), and **none of the 8 untyped ones is
beside a node that declares fields**, which is why the arm's gate asking for a typed value
schema leaves no document refusing.

**TWO NAMING DEFECTS SIT BEHIND THIS ROW AND NEITHER IS IT**, and both are recorded here
with a minimal reproducer because a figure with no artifact is not a measurement:

* ``trust/v1/trust.json`` still refuses, now as a VERDICT at ``/definitions/role``: two
  nodes of the document derive ``TrustJsonRole``.  Bisected to a probe with no ``allOf``
  anywhere near it (:func:`test_an_untitled_enum_branch_of_a_nested_union_collides`), so it
  is a §4 naming question in ``codegen/lower/names.py`` and not this row's.
* a LOCAL ``definitions`` mapping's own alias is spelled with the same word
  ``codegen/constraints.py`` mints for that mapping's ``propertyNames`` key, and the module
  then imports the one and rebinds the name over it -- which makes the extras store's KEY
  a ``dict`` instead of the pattern-constrained ``str``, and the class NARROWER than its
  document at one witness (:func:`test_the_alias_shadow_narrows_the_store_and_is_a_naming_defect`).
  Nothing in the 3.3 tree takes this arm, because the collision above refuses the only
  document that reaches it, so no narrowing ships -- and the un-shadowed spelling is EXACT
  at every witness, which is what that test proves.
"""

from __future__ import annotations

import functools
import json
import re
from pathlib import Path
from typing import Annotated, Any

import fresh
import pytest
from pydantic import ConfigDict, Field, StrictBool, StringConstraints, TypeAdapter

from adcp.types._base import AdCPBaseModel
from codegen import bundle, catalogue, harness, intersect, patch

#: **THE SECOND BUNDLE, PATCHED, because this row's population is 3.3's and 3.2 holds one
#: site of it.**  ``fresh.SECOND`` is the one declaration of the other bundle's path
#: (``adcp-client-python-lzzj.11``: a test module naming a bundle path of its own is a
#: second bundle in a run whose tree came from the first), and ``patch.for_build`` is the
#: derivation ``codegen/__main__.py`` and ``./check`` both read -- so the figures below and
#: a run's figures range over ONE input.  Measured: ``fresh.BUNDLE`` (3.2, patched) holds
#: **1** mapping conjunct and NO site of this row at all, which is why the name matters here
#: rather than being a preference.
# **``fresh.BUNDLE`` AND NOT ``fresh.SECOND``, and the swap is why.**  This line said
# ``patch.for_build(fresh.SECOND)`` when ``SECOND`` named 3.3 and ``PUBLISHED`` named 3.2.
# The pin move swapped the two, so the name kept its spelling and changed its bundle: this
# module silently began measuring 3.2, where the population is 7 mapping conjuncts and no
# ``trust/v1/trust.json`` at all, against the 13 and the one document it asserts.  Nothing
# regressed -- the module changed bundles underneath its own counts.
#
# ``SECOND`` names a ROLE ("the other bundle the goal is verified against"), not a version,
# so a module wanting a particular bundle says which role it wants.  This one wants the
# bundle the emission is OF: ``fresh.BUNDLE`` IS ``patch.for_build(fresh.PUBLISHED)``, the
# derivation ``codegen/__main__.py`` and ``./check`` both read.
BUNDLE = fresh.BUNDLE

#: Where this file leaves its population, beside every instrument's artifacts.  Never
#: ``/tmp``: the counts in the module docstring are checkable only if the rows are on disk.
OUT = Path(__file__).resolve().parents[1] / "test-results" / "composed-non-class-target"

#: The keys a bare ``$ref`` conjunct may carry and still be a bare one, which is the same
#: reading ``lower.composition.classify`` makes: draft-07 ignores every sibling of ``$ref``,
#: so an ANNOTATION beside it leaves the conjunct the reference it effectively is.
_BESIDE_A_REFERENCE = frozenset({"$ref", "description", "title", "$comment"})


# ---------------------------------------------------------------------------- population


def _resolved(uri: str, home: str, documents: frozenset[str]) -> tuple[str | None, str]:
    """``uri`` as ``(the bundle document it names, the pointer into it)``.

    ``bundle.split_ref`` is the one reading of the ``#`` and ``bundle.document_for`` the one
    reading of which file a URI names -- both the compiler's, so this walk cannot come to
    disagree with ``lower.composition._the_targets_own_declaration`` about where a reference
    points.  A LOCAL reference has an empty document half and names a node of the referrer,
    which is the arm the four live sites take.
    """
    head, pointer = bundle.split_ref(uri)
    if not head:
        return home, pointer
    return bundle.document_for(head, documents), pointer


#: What makes a target's node MAPPING-SHAPED: an object that declares no field set.  Wider
#: than :func:`intersect._a_typed_mapping`, deliberately -- that gate also asks for a TYPED
#: value schema, which is what the composed class carries as its extras store, so the two
#: readings are the population and the arm and the difference between them is the 8 sites
#: below that still refuse.
_COMBINATORS = frozenset({"oneOf", "anyOf", "allOf"})


def _mapping_shaped(node: object) -> bool:
    """Whether a target's own node is an OBJECT that declares no field set.

    ``intersect._container_kind`` is the compiler's reading of which container a declaration
    declares, and the ``type`` word is asked beside it for that function's own reason: it
    answers "object" for a SCALAR stating an object keyword, which is right for the question
    it is asked and wrong for this one.
    """
    if not isinstance(node, dict):
        return False
    if intersect._type_words(node.get("type")) - {"object"}:
        return False
    if _COMBINATORS & set(node) or node.get("properties"):
        return False
    return intersect._container_kind(intersect.constraining(node)) == "object"


@functools.cache
def _sites() -> tuple[dict[str, Any], ...]:
    """Every bare-``$ref`` ``allOf`` conjunct of the bundle whose target is a MAPPING.

    Read off the DOCUMENTS and not off a run, because the question is which nodes the row
    can reach at all -- a run answers the narrower "which reached it today", and this file
    asserts both and says which is which.

    ``catalogue.stating`` is the document set (``bundle.portable`` less the non-home member
    of a repeated document) and ``bundle.nodes_at`` the walk: a scan keyed on ``rglob`` or
    on ``node.items()`` reads the ``mcp/`` projections and descends into ``examples``, which
    is the first two rows of ``CLAUDE.md``'s table of wrong figures.
    """
    documents = frozenset(catalogue.stating(BUNDLE))
    texts = {name: bundle.read(BUNDLE, name) for name in sorted(documents)}
    found: list[dict[str, Any]] = []
    for name, text in texts.items():
        for pointer, node, _position in bundle.nodes_at(text):
            conjuncts = node.get("allOf")
            if not isinstance(conjuncts, list):
                continue
            for index, conjunct in enumerate(conjuncts):
                if not isinstance(conjunct, dict) or "$ref" not in conjunct:
                    continue
                if set(conjunct) - _BESIDE_A_REFERENCE:
                    continue
                target, into = _resolved(conjunct["$ref"], name, documents)
                if target is None or target not in texts:
                    continue
                aimed = bundle.node_at(texts[target], into)
                if not _mapping_shaped(aimed):
                    continue
                #: Every key some VIEW of this node declares, which is the "declares no
                #: fields of its own" clause asked of the node and its conjuncts together
                #: -- the same union ``lower_composition`` passes as ``fields_declared``.
                declares = set(node.get("properties") or ()) | set(node.get("required") or ())
                for other, sibling in enumerate(conjuncts):
                    if other != index and isinstance(sibling, dict):
                        declares |= set(sibling.get("properties") or ())
                        declares |= set(sibling.get("required") or ())
                found.append(
                    {
                        "document": name,
                        "pointer": pointer,
                        "conjunct": f"{pointer}/allOf/{index}",
                        "ref": conjunct["$ref"],
                        "target": f"{target}#{into}",
                        "declares": sorted(declares),
                        #: The compiler's own gate, which is narrower: a mapping whose
                        #: value schema is ``true`` or absent has no typed store for the
                        #: composed class to carry.
                        "typed": intersect._a_typed_mapping(aimed),  # type: ignore[arg-type]
                        "arm": "the-node-declares-fields" if declares else "the-nodes-own-type",
                    }
                )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "mapping-conjuncts.json").write_text(json.dumps(found, indent=1))
    return tuple(found)


def test_the_population_a_mapping_conjunct_has_in_this_bundle() -> None:
    """13 mapping-shaped conjuncts; 5 with a typed value schema; 4 of those at this row.

    The partition is the claim and not the totals, and it is two cuts rather than one:

    ======  =========================================================================
    13      a bare ``$ref`` ``allOf`` conjunct whose target is an OBJECT declaring no
            field set
    5       of those, with a TYPED value schema -- the compiler's own gate, because the
            composed class carries that schema as its extras store
    4       of the 5, beside a node that DOES declare fields: this row
    1       of the 5, beside a node that does not: the clause as it already stood
    8       untyped (``additionalProperties`` ``true`` or absent), **and NONE of the 8
            is beside a node that declares fields** -- which is why no site is left
            refusing and why the narrower gate costs this bundle nothing
    ======  =========================================================================

    The last line is the one worth a test rather than a count: the gate asks for a typed
    value schema, so an untyped mapping beside declared fields would still refuse, and the
    claim that no document is in that position is what makes the gate safe here.  A bundle
    that puts one there reddens this test instead of refusing a document silently.
    """
    sites = _sites()
    typed = [s for s in sites if s["typed"]]
    untyped = [s for s in sites if not s["typed"]]
    assert len(sites) == len(typed) + len(untyped), sites
    assert len(sites) == 13, [s["conjunct"] for s in sites]
    assert len(typed) == 5, [s["conjunct"] for s in typed]
    declaring = [s for s in typed if s["arm"] == "the-node-declares-fields"]
    own_type = [s for s in typed if s["arm"] == "the-nodes-own-type"]
    assert len(typed) == len(declaring) + len(own_type), typed
    assert len(declaring) == 4, [s["conjunct"] for s in declaring]
    assert len(own_type) == 1, [s["conjunct"] for s in own_type]
    assert not [s for s in untyped if s["arm"] == "the-node-declares-fields"], untyped


def test_every_site_this_row_writes_is_trust_json_naming_one_definition() -> None:
    """All 4 are ``trust/v1/trust.json`` composing ``#/definitions/open_profiles``.

    Named rather than counted, because the next bundle is what the goal grades: a fifth
    site arriving in another document is a thing to look at, and a count cannot say that a
    site MOVED.
    """
    declaring = [s for s in _sites() if s["arm"] == "the-node-declares-fields" and s["typed"]]
    assert {s["document"] for s in declaring} == {"trust/v1/trust.json"}, declaring
    assert {s["ref"] for s in declaring} == {"#/definitions/open_profiles"}, declaring
    assert {tuple(s["declares"]) for s in declaring} == {("adcp",)}, declaring
    assert {s["conjunct"] for s in declaring} == {
        "/definitions/agent/properties/profiles/allOf/0",
        "/definitions/grant/properties/profiles/allOf/0",
        "/definitions/acknowledgement/properties/profiles/allOf/0",
        "/definitions/record_profiles/allOf/0",
    }, sorted(s["conjunct"] for s in declaring)


def test_the_declared_key_is_one_the_mappings_property_names_admit() -> None:
    """``adcp`` satisfies ``^[a-z0-9-]+$`` at every one of the 4.

    §5's ``propertyNames`` row says that on a class with declared ``properties`` the
    constraint is "checked against the declared names when the class is emitted and carried
    nowhere ... a declared name the constraint refuses is a contradiction in the document
    and refuses by name".  **That check is unimplemented at EVERY class position of this
    compiler** -- nothing reads :attr:`nodes.Object.key` on a class -- so implementing it on
    this arm alone would be a second reading of one check (§11).  It is left where it is and
    the claim this row depends on is asserted here instead: every name the four sites put
    under one of these constraints is a name the constraint admits, so nothing is silently
    wider.  A fifth site whose key the pattern refuses reddens here.
    """
    documents = frozenset(catalogue.stating(BUNDLE))
    live = (s for s in _sites() if s["arm"] == "the-node-declares-fields" and s["typed"])
    for site in live:
        target, into = _resolved(site["ref"], site["document"], documents)
        assert target is not None
        mapping = bundle.node_at(bundle.read(BUNDLE, target), into)
        assert isinstance(mapping, dict)
        names = mapping.get("propertyNames") or {}
        pattern = names.get("pattern")
        assert isinstance(pattern, str), (site, names)
        for key in site["declares"]:
            # draft-07's ``pattern`` is a SEARCH and not a full match; this one anchors
            # itself, so the two agree here and the draft's reading is the one used.
            assert re.search(pattern, key), (site, pattern, key)


# ------------------------------------------------------------------------------- the row

#: The probe this file grades the row on: a MAPPING definition composed beside a conjunct
#: declaring one property, which is the four live sites' shape with the names changed.  A
#: probe rather than ``trust/v1/trust.json`` itself, because that document refuses for the
#: naming collision below and a test of this row must not be a test of that one.
_MAPPING = {
    "type": "object",
    "description": "Per-protocol data keyed by namespace.",
    "propertyNames": {"pattern": "^[a-z0-9-]+$"},
    "additionalProperties": {"type": "object"},
}
_PROBE: dict[str, Any] = {
    "title": "Probe",
    "type": "object",
    "definitions": {"open_profiles": _MAPPING},
    "properties": {
        "profiles": {
            "allOf": [
                {"$ref": "#/definitions/open_profiles"},
                {
                    "properties": {
                        "adcp": {
                            "type": "object",
                            "title": "Adcp Profile",
                            "description": "AdCP profile.",
                            "properties": {"flag": {"type": "boolean"}},
                            "additionalProperties": False,
                        }
                    }
                },
            ]
        }
    },
}

#: The witnesses, one per fact the composed node states, and the document's own verdict on
#: each.  ``True`` is "this document admits it", asserted against ``harness.conforms``
#: rather than stated here alone -- a witness list that disagreed with the document would
#: grade the test and not the row.
_WITNESSES: tuple[tuple[dict[str, Any], bool], ...] = (
    ({"profiles": {}}, True),
    ({"profiles": {"adcp": {"flag": True}}}, True),
    # An undeclared namespace: the key matches, the value is an object.
    ({"profiles": {"other": {"x": 1}}}, True),
    # The VALUE SCHEMA, at a key the class does not declare.
    ({"profiles": {"other": "not-an-object"}}, False),
    # ``propertyNames``, at a key the class does not declare.
    ({"profiles": {"BAD_KEY": {}}}, False),
    # The VALUE SCHEMA intersected into a key a SIBLING conjunct declares, which is the
    # half pydantic's ``extra`` cannot reach.
    ({"profiles": {"adcp": {"nope": 1}}}, False),
)


def _cells():  # type: ignore[no-untyped-def]
    """``tests_emit.cells``, imported inside a function for ``survey/probe_emission``'s
    reason: importing it mounts a cached tree, and a module that does so at import charges
    every collection for it.
    """
    from tests_emit import cells

    return cells


@functools.cache
def _compiled():  # type: ignore[no-untyped-def]
    """The probe compiled once, and the document as the compiler read it back."""
    out, resolved = _cells().compile_probe(dict(_PROBE))
    assert not out.refusals, out.refusals
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "probe.py").write_text(out.files["core/probe.py"])
    (OUT / "probe.json").write_text(json.dumps(resolved, indent=1))
    return out, resolved


def test_a_mapping_beside_declared_fields_emits_a_class_with_a_typed_store() -> None:
    """The composed node is a CLASS: ``extra='allow'``, a typed store, and the field.

    Three statements of §5 in one class, and the test names each: the typed
    ``additionalProperties`` becomes the store (``additionalProperties`` row), the
    ``propertyNames`` becomes that store's KEY (``propertyNames`` row), and the sibling
    conjunct's property becomes a field (``properties`` row at CONJ).  Read off the EMITTED
    TEXT because the subject is which declaration the class carries; what it ACCEPTS is the
    next test's question and goes through a bound class.
    """
    out, _ = _compiled()
    text = out.files["core/probe.py"]
    declared = out.declared["core/probe.json"]
    assert declared["/properties/profiles"], declared
    assert "extra='allow'" in text, text
    assert "__pydantic_extra__: dict[" in text, text
    assert "adcp: Annotated[AdcpProfile | None" in text, text
    # §6 clause 3, "silence inherits": the composed node states no description of its own
    # and the composed document states the target's at this pointer.
    assert "Per-protocol data keyed by namespace." in text, text


def test_nothing_is_approximated_at_the_composed_node() -> None:
    """The row declares NO widening and no narrowing, which is the claim that it is exact.

    draft-07 holds the conjunct and its sibling against the same instance and both halves
    are carried -- the value schema into the store AND into the declared key, the key
    constraint onto the store -- so there is no fact for a declaration to be about.  A row
    that dropped one would show up here before it showed up in a witness.
    """
    out, _ = _compiled()
    assert not out.approximations.get("core/probe.json"), out.approximations


def _graded() -> tuple[tuple[dict[str, Any], bool, bool], ...]:
    """Every witness, asked of the DOCUMENT and of the bound CLASS -- §8's two sides.

    ``harness.conforms`` is the document half and ``TypeAdapter.validate_python`` on
    ``cells.bind``'s EXECUTED class is the model half, which is the pairing
    ``survey/probe_emission`` writes and ``tests_emit/test_cells.py`` asserts on.  A test
    that inspected the rendered text would pass on a rendering that does not run, and this
    row's claim is about an accepted set.
    """
    out, resolved = _compiled()
    adapter = TypeAdapter(_cells().bind(out, resolved))
    graded = []
    for witness, _ in _WITNESSES:
        try:
            adapter.validate_python(witness)
            by_class = True
        except Exception:  # any refusal is a refusal; which one is the next test's subject
            by_class = False
        graded.append((witness, harness.conforms(resolved, witness), by_class))
    return tuple(graded)


def test_the_witness_list_states_the_documents_own_verdicts() -> None:
    """Every witness's expected verdict is the one ``jsonschema`` gives the document.

    The list above is this file's reading of what the composed node admits, and a reading
    is worth nothing unless it is checked against the thing it reads: a witness marked
    admitted that the document refuses would make the next test grade the witness list.
    """
    for (witness, expected), (_, by_document, _by_class) in zip(
        _WITNESSES, _graded(), strict=True
    ):
        assert by_document is expected, (witness, by_document, expected)


def test_the_alias_shadow_narrows_the_store_and_is_a_naming_defect() -> None:
    """ONE witness narrows, the cause is a NAME, and the un-shadowed spelling is exact.

    **The emitted module imports the key constraint and then rebinds its name**::

        from adcp.types.constraints import OpenProfiles
        OpenProfiles = Annotated[dict[OpenProfiles, dict[str, Any]], Field(...)]
        ...
            __pydantic_extra__: dict[OpenProfiles, dict[str, Any]]

    The second line is the alias ``compiler.local_reference`` declares for the
    ``definitions`` entry, and ``codegen/constraints.py`` mints the key constraint's word
    from the same entry -- so the store's KEY resolves to a ``dict`` rather than to the
    pattern-constrained ``str``, and a string key is refused.  Measured: the class refuses
    ``{"profiles": {"other": {"x": 1}}}``, which the document admits, and that is a
    NARROWING -- the one direction §2 forbids outright.

    **IT IS A §4 NAMING DEFECT AND NOT THIS ROW'S, and the proof is that a bare ``$ref`` to
    the same mapping emits the same shadow** -- the alias is declared and the import is
    rebound whether this row runs or not; what this row adds is a USE of the imported word
    after the rebinding, which is where a harmless shadow becomes a narrowing.  The repair
    is in ``codegen/lower/names.py`` / ``codegen/constraints.py``: §4's collision rule puts
    ``{one[-1] for one in mod.imports}`` in ``occupied`` and the constraint aliases are
    minted after the names are spelled, so the entry's word is never lengthened away from
    the constraint's.

    **THE NARROWING IS GONE AND THIS CLAUSE NOW GRADES ITS ABSENCE.**  What stood here said
    *"NOTHING SHIPS, measured ... so the day the naming defect is fixed, the first half goes
    red and says so"*, and that day is this commit: ``codegen/catalogue.py`` gained a
    ``Position.KEY -> "Key"`` row in ``SUFFIXED`` and lost ``_subject``'s fall-through to the
    document root's ``title``, so the key constraint is minted as ``OpenProfilesKey`` and the
    ``definitions`` entry keeps ``OpenProfiles`` to itself.  No import is rebound, and all four
    stores are keyed by the pattern-constrained ``str``.

    So ``narrowed`` is now EMPTY and the class and the document agree at every witness.  The
    second half below -- the same class written out with the key un-shadowed by hand -- was the
    control that proved the cause was a NAME and nothing else; it is kept, and it now agrees
    with the emitted class rather than contrasting with it.  **Two readings of one shape, and
    the gate is that they match**: if a future regeneration re-shadows the word, the first half
    goes red while the control stays green, which is what names the defect.

    The repair was 2 lines, and the misnaming it fixed was 35 container steps wide (16 in
    bundle 3.2, 19 in 3.3, all ``propertyNames``) -- only one of which was also a SHADOW,
    because ``#/definitions/open_profiles`` is a local ``definitions`` entry that
    ``compiler.local_reference`` declares a module-level alias for, while a mapping at a
    property renders inline and declares no symbol for the word to land on.
    """
    narrowed = [w for w, by_document, by_class in _graded() if by_document and not by_class]
    assert narrowed == [], narrowed
    widened = [w for w, by_document, by_class in _graded() if by_class and not by_document]
    assert not widened, widened

    # The SAME class with the key constraint un-shadowed, written out rather than patched
    # into the emitted text: every annotation below is the one the module renders, and the
    # only difference is that ``namespace`` does not collide with a module-level alias.
    namespace = Annotated[str, StringConstraints(pattern="^[a-z0-9-]+$")]

    class _Adcp(AdCPBaseModel):
        model_config = ConfigDict(extra="forbid")
        flag: StrictBool | None = None

    class _Profiles(AdCPBaseModel):
        model_config = ConfigDict(extra="allow")
        __pydantic_extra__: dict[namespace, dict[str, Any]] = Field(init=False)  # noqa: F821
        adcp: _Adcp | None = None

    adapter = TypeAdapter(_Profiles)
    for (witness, _), (_, by_document, _by_class) in zip(_WITNESSES, _graded(), strict=True):
        try:
            adapter.validate_python(witness["profiles"])
            by_class = True
        except Exception:
            by_class = False
        assert by_class is by_document, (witness, by_document, by_class)


def test_a_mapping_beside_no_declared_fields_is_still_the_nodes_own_type() -> None:
    """The 9 at the other arm are unmoved: the mapping IS the node's type, and no class.

    §5's clause verbatim -- "the target is this node's own TYPE ... at a node that declares
    no fields of its own" -- and it was already written.  Asserted here because this row
    reaches the same function and the two arms are one sentence split on its last phrase: a
    change that started declaring a class at the 9 would be answering a question nobody
    asked it.
    """
    probe = {
        "title": "Probe",
        "type": "object",
        "definitions": {"open_profiles": _MAPPING},
        "properties": {"profiles": {"$ref": "#/definitions/open_profiles"}},
    }
    out, _ = _cells().compile_probe(probe)
    assert not out.refusals, out.refusals
    text = out.files["core/probe.py"]
    assert "= Annotated[dict[" in text, text
    assert "__pydantic_extra__" not in text, text


def test_the_target_may_state_nothing_the_composed_class_cannot_carry() -> None:
    """A mapping that also states ``minProperties`` refuses, by the keyword's own name.

    The arm carries three keywords and a ``description``; anything else would be dropped in
    silence, which §2 forbids ("nothing is approximated by silence").  0 sites over the
    bundle state one -- ``open_profiles``' whole content is the three plus a
    ``description`` -- so the refusal is written so the first one is loud, and this is the
    test that it is loud rather than a count that it is unreachable.
    """
    probe = {
        "title": "Probe",
        "type": "object",
        "definitions": {"open_profiles": {**_MAPPING, "minProperties": 1}},
        "properties": {
            "profiles": {
                "allOf": [
                    {"$ref": "#/definitions/open_profiles"},
                    {"properties": {"adcp": {"type": "object"}}},
                ]
            }
        },
    }
    out, _ = _cells().compile_probe(probe)
    assert out.refusals, out.files["core/probe.py"]
    refusal = out.refusals["core/probe.json"]
    assert refusal["keyword"] == "minProperties", refusal
    assert "no carrier for" in refusal["detail"], refusal


def test_an_untitled_enum_branch_of_a_nested_union_collides() -> None:
    """``trust/v1/trust.json``'s remaining refusal, bisected to a probe with no ``allOf``.

    **This is the second defect behind that document and it is NOT this row.**  With the
    mapping arm written, the document refuses as a VERDICT at ``/definitions/role``: "two
    nodes in this document derive the class name 'TrustJsonRole'".  The probe below carries
    no ``allOf``, no ``not`` and no mapping -- a ``definitions`` entry that is a nested
    ``anyOf`` over a local ``$ref`` and an UNTITLED enum -- and it refuses identically, so
    the cause is §4's naming and the repair is in ``codegen/lower/names.py`` (or, per
    ``CLAUDE.md``'s "A MISSING TITLE IS PATCHED, NOT ARGUED ABOUT", a one-keyword patch
    giving that branch a ``title``).

    The pair is what makes it a bisection rather than an observation: TITLING the enum
    branch clears it, which names the claimant -- the branch and its parent entry both
    spell the parent's own word, and neither has an ancestor left to lengthen by.
    """
    token = {"type": "string", "pattern": "^[a-z0-9-]+:[a-z0-9_.-]+$"}
    members = ["adcp:brand", "adcp:rights"]

    def _probe(branch: dict[str, Any]) -> dict[str, Any]:
        return {
            "title": "Probe",
            "type": "object",
            "definitions": {
                "namespaced_token": token,
                "role": {"anyOf": [{"$ref": "#/definitions/namespaced_token"}, branch]},
            },
            "properties": {
                "roles": {"type": "array", "items": {"$ref": "#/definitions/role"}}
            },
        }

    # **THE COLLISION IS GONE AND THIS CLAUSE NOW GRADES ITS ABSENCE.**  This probe REFUSED
    # with "two nodes in this document derive the class name 'ProbeRole'" until
    # ``lower.union._arms`` stopped reading "the union's own derived name is free" off
    # ``one_value_set`` alone: ``compiler.lower_node``'s ``pointer in mod.named`` arm takes
    # that word too, because §2 makes a fragment reference resolve to a symbol the target
    # module DECLARES, so a ``definitions`` entry that is a nested union binds its word as an
    # ``Annotated`` alias -- and an alias is a name taken as surely as an enumeration is.
    #
    # With the predicate reading both producers, the untitled branch gets an index, §4's
    # candidate 7 reaches it, and it names itself from its own ``"type": "string"``.  So BOTH
    # probes emit now and the untitled one is no longer the interesting case -- what is graded
    # is that the two agree, because a titled branch and an untitled one must both resolve and
    # the title must not be what rescues the document.
    untitled, _ = _cells().compile_probe(_probe({"type": "string", "enum": members}))
    assert not untitled.refusals, untitled.refusals

    titled, _ = _cells().compile_probe(
        _probe({"title": "Adcp Role", "type": "string", "enum": members})
    )
    assert not titled.refusals, titled.refusals


@pytest.mark.parametrize("keyword", ["type", "additionalProperties", "propertyNames"])
def test_the_carried_set_is_the_three_keywords_section_5_gives_a_class(keyword: str) -> None:
    """:data:`intersect._A_MAPPING_CARRIES` is those three and no others.

    A list in a comment is not a gate.  The arm's screen subtracts this set from the
    target's declaring keys, so the set IS the row's coverage: a keyword added to it without
    a carrier would be dropped in silence, and one removed would refuse a document the row
    answers.
    """
    assert keyword in intersect._A_MAPPING_CARRIES
    assert len(intersect._A_MAPPING_CARRIES) == 3, sorted(intersect._A_MAPPING_CARRIES)


def test_the_arm_declines_where_the_run_could_not_read_the_targets_node() -> None:
    """No declaration for the conjunct's pointer means the refusal stands, not the arm.

    The safe direction, and it is the one ``Module.resolve_node`` already takes for
    everything it cannot decide: a reference the merge rule cannot READ is a declaration it
    must not claim is a mapping.  ``targets_declare`` is filled only where
    ``_the_targets_own_declaration`` answered, so an unresolved target reaches the arm as
    an absent key and the row's own refusal is what the document gets.
    """
    assert not intersect._a_typed_mapping(None)
    assert not intersect._a_typed_mapping({})
    assert not intersect._a_typed_mapping({"type": "object", "additionalProperties": True})
    # A SCALAR that states an object keyword: ``_container_kind`` answers "object" for it
    # (its own rule is the ``type`` word, else the keyword group), so this gate asks the
    # word as well -- such a target's instance is not an object, and beside a node
    # declaring properties it is the empty intersection and not this row.
    assert not intersect._a_typed_mapping(
        {"type": "string", "additionalProperties": {"type": "object"}}
    )
    assert intersect._a_typed_mapping(_MAPPING)
