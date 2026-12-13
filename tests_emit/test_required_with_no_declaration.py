"""``required`` naming a property NO declaration declares: the field.

§5's ``required`` row, on the one shape that gave the row its history: the row called
such a name "a presence rule with no field", and a rule renders no ``required`` into a
model's JSON schema at all while the keyword's own cell is ``rendered=True``.  The
handler refused instead, and **27 of the 95 refusals, 5 of them primary**, stood on this
one shape with no document at fault.

**The claim is about an ACCEPTED SET, so every test here states it with
``jsonschema``.**  "``required: ['x']`` with no declaration for ``x`` admits an object
carrying ``x`` with any value" is a claim about the document, not about the rendering, so
the document's own validator says it first and the model is then asked to agree -- in
both directions, because a field that made the model refuse a payload the document
admits is the narrowing §2 forbids outright, and ``Any`` is only exact if it refuses
nothing.

The negative case -- a required name the BRANCHES of a union declare, which is
``_ROOT_REQUIRED`` and not a field -- lives in
``tests/test_inner_facts.py::test_a_root_required_the_branches_declare_is_root_required_and_not_a_field``
and is not repeated here.  It is the one thing that keeps this answer off a union base,
and ``lower.objects.fields``' ``carried`` argument is the seam between the two.
"""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path
from typing import Any

import fresh
import jsonschema
import pytest
from nodeset import per_bundle
from pydantic import ValidationError

from adcp.types._base import SchemaRef, schema_at
from codegen import bundle, emit, store
from codegen.lower import objects
from tests_emit import required_bundle

DRAFT = "http://json-schema.org/draft-07/schema#"
#: **The bundle a run reads, taken from the ONE declaration of it**
#: (``adcp-client-python-lzzj.11.1``).  This module held its own PUBLISHED literal while
#: every class it grades was emitted from the PATCHED bundle, so its two halves ranged over
#: two different document sets.  Measured against ``fresh.PUBLISHED``: the published
#: directory is portable over 1,054 documents and the run's over 1,059, the five only the
#: patched one holds are documents ``patches/8525`` ADDS, and of the 1,054 they share 211
#: differ -- 200 of those beyond ``$schema``/``title``/``description``.  So the published
#: path is ``adcp-client-python-fr4r``'s lookup error waiting at whichever clause names a
#: document first, and a quietly different answer at each of the others.
SOURCE = fresh.BUNDLE

#: The three documents of the bundle whose ``required`` names a key no declaration
#: declares at a position a CLASS is cut at, and the four nodes they state it at.
#: Derived below rather than trusted: this is the value pin, and
#: :func:`test_the_bundle_population_is_the_one_this_row_claims` is the derivation.
#:
#: Pinned as a SET of sites and not as a count, for §8's reason: a count over the
#: emitted population rises when the emitter emits more, and these are positions of the
#: bundle SOURCE, which does not move when a row lands.
#:
#: **RE-PINNED FROM SIX TO FOUR ON 2026-11-25, AND THE SHRINK IS REPAIRS RATHER THAN LOST
#: COVERAGE** -- which ``CLAUDE.md``'s SUBJECT-GONE-COUNT-STALE verdict requires be said,
#: because the two look identical in a count and opposite in consequence.  The two sites
#: dropped are the ``('namespace', 'id', 'content_digest')`` pair at
#: ``core/rights-attestation-evaluation.json``
#: ``#/properties/reference/allOf/1/properties/subject`` and ``core/rights-constraint.json``
#: ``#/properties/attestation_refs/items/allOf/1/properties/subject``.
#:
#: **Both nodes STILL state the keyword**, so the subject is not gone: each reads
#: ``required: [type, resource_type, namespace, id, content_digest]`` beside
#: ``properties: [resource_type, type]``.  What changed is that the names are now HELD.
#: Each node sits at ``allOf/1`` whose sibling ``allOf/0`` is a bare ``$ref`` to
#: ``core/attestation-reference.json``, whose own ``subject`` is a bare ``$ref`` to
#: ``core/attestation-subject.json`` -- and that document declares all three.  Measured on
#: the emitted tree: ``AttestationResourceSubject`` carries ``content_digest``, ``id`` and
#: ``namespace``, with ``__adcp_schema__`` naming ``core/attestation-subject.json#/oneOf/2``.
#: So the conjunct's referenced declarations reach the handler's ``inherited``/``carried``
#: sets, no field is owed, and the compiler is right to stop reporting them.
#:
#: **Reading the base's own ``properties`` is what makes this look like lost coverage**, and
#: it is the wrong question: ``core/attestation-reference.json``'s ``subject`` node holds
#: ``['$ref']`` and NOTHING else, so a check for declared ``properties`` there answers
#: "declares nothing" while the reference declares everything.
#:
#: **RE-PINNED FROM FOUR TO NONE ON 2026-12-13, PER BUNDLE, AND THE SHRINK IS REPAIRS.**
#: The four were read over bundle 3.2 and the 3.3 pin landed under them.  Measured over
#: bundle 3.3 through the same spy the derivation below uses: **12,525 ``objects.fields``
#: calls and 0 nodes** whose ``required`` names a key neither its ``properties`` nor its
#: inherited/carried sets declare.  Why each closed, named, because a count that moved and
#: coverage that was lost look identical here:
#:
#: * ``creative/validate-input-result.json#/properties/warnings/items`` -- **UPSTREAM
#:   DECLARED IT.**  The node reads ``required: ['rule', 'field']`` beside ``properties:
#:   ['expected', 'field', 'predicted', 'rule']``, and the ``field`` entry carries
#:   ``x-added-in: 3.3.0``.  The defect is fixed in the document;
#: * ``core/format.json#/$defs/baseGroupAsset`` and ``#/$defs/baseIndividualAsset`` -- **THE
#:   NAME IS HELD.**  Both nodes still state ``asset_type`` in ``required`` and declare it in
#:   neither ``properties`` (``['asset_group_id', 'asset_id', 'asset_role', 'overlays',
#:   'required']`` and that plus ``item_type``), so the DOCUMENT shape is unchanged; what
#:   changed is that the name reaches the handler's ``inherited``/``carried`` sets, which is
#:   the same reason the 2026-11-25 re-pin gave for the two sites it dropped;
#: * ``extensions/extension-meta.json#`` -- **THE NAME IS HELD, over an unchanged document.**
#:   The root still reads ``required: ['$schema', '$id', 'title', 'description',
#:   'valid_from', 'type', 'properties']`` with no ``$id`` entry in its ``properties``, and
#:   the spy reaches the node and finds the name declared.  This is the one closure the
#:   document does not explain, and it is recorded rather than asserted away.
SITES: dict[str, set[tuple[str, str, tuple[str, ...]]]] = {
    "3.2": {
        ("core/format.json", "#/$defs/baseGroupAsset", ("asset_type",)),
        ("core/format.json", "#/$defs/baseIndividualAsset", ("asset_type",)),
        ("creative/validate-input-result.json", "#/properties/warnings/items", ("field",)),
        ("extensions/extension-meta.json", "#", ("$id",)),
    },
    "3.3": set(),
}

#: The sites bundle 3.3 CLOSED, each with the reading that says the closure is real.  A
#: closed site leaves :data:`SITES` and must not leave the file with it: a shrink nobody can
#: re-derive is indistinguishable from coverage quietly dropped.
CLOSED_BY_THE_DOCUMENT = (
    ("creative/validate-input-result.json", "#/properties/warnings/items", "field"),
)


def _write(tmp_path: Path, documents: dict[str, dict]) -> Path:
    root = tmp_path / "bundle"
    root.mkdir(parents=True, exist_ok=True)
    # The compiler reads a task registry and every `Override` document unconditionally, so a
    # synthetic bundle carries them -- the owner's ruling of 2026-11-25, "the fixtures carry
    # the closure". `required_bundle.prepare` copies the closure and writes a one-tool
    # registry over two of its documents, which asserts nothing about this probe's subject.
    required_bundle.prepare(root, SOURCE)
    for name, doc in documents.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"$schema": DRAFT, **doc}, indent=1))
    return root


def _model(document: str, out: emit.Emitted, tag: str) -> Any:
    """The emitted module's root symbol, EXECUTED rather than inspected.

    ``tests/test_inner_facts.py``'s reading, and for its reason: a test that inspects
    the rendered text passes on a rendering that does not run, and this row's claim is
    about an accepted set.  The relative import lines go because the sibling modules do
    not exist here, and these fixtures reference nothing.
    """
    text = out.files[document.replace(".json", ".py")]
    module = types.ModuleType(f"_required_no_declaration_{tag}")
    sys.modules[module.__name__] = module
    try:
        exec(  # executing the compiler's own output is the point
            "\n".join(x for x in text.splitlines() if not x.startswith("from .")),
            module.__dict__,
        )
    finally:
        del sys.modules[module.__name__]
    return module.__dict__[module.__all__[0]]


def _probe(**extra: Any) -> dict:
    """One object root requiring a key its ``properties`` does not declare.

    ``extensions/extension-meta.json``'s own shape at ``/``, minus the size: a declared
    property, a required name with no entry anywhere in the document, and silence about
    ``additionalProperties`` -- which §2 reads as ``ignore``, so the key is permitted and
    the document says nothing else about its value.
    """
    return {
        "title": "Probe",
        "type": "object",
        "properties": {"known": {"type": "string"}},
        "required": ["known", "undeclared"],
        **extra,
    }


# --------------------------------------------------------------------------- #
# the field, and that it is EXACT
# --------------------------------------------------------------------------- #
def test_a_required_name_no_declaration_declares_is_a_required_any_field(tmp_path) -> None:
    """The document's accepted set, then the model's, then that they are the same one.

    Three claims, and the middle one is the row:

    * the DOCUMENT admits an object carrying the key with ANY value and refuses one
      omitting it -- stated with ``jsonschema`` over four values of three JSON types,
      because "any value" is the fact ``Any`` is chosen for and one value would not say
      it;
    * the model carries a REQUIRED FIELD for the key, under the document's own spelling,
      and the field's annotation states nothing;
    * the model accepts each of those four payloads and refuses the one the document
      refuses, reporting the absence on the DOCUMENT's own key.

    A model that dropped the name instead would accept the payload the document refuses,
    which is the widening this row declines to take because an exact answer exists.
    """
    document = _probe()
    judge = jsonschema.Draft7Validator(document)
    admitted = [
        {"known": "k", "undeclared": "a string"},
        {"known": "k", "undeclared": 7},
        {"known": "k", "undeclared": None},
        {"known": "k", "undeclared": {"nested": [1, 2]}},
    ]
    for payload in admitted:
        assert judge.is_valid(payload), payload
    assert not judge.is_valid({"known": "k"}), "the document demands the key"

    out = emit.emit(_write(tmp_path, {"core/probe.json": document}), ["core/probe.json"])
    assert out.refusals == {}, out.refusals
    model = _model("core/probe.json", out, "field")

    rendered = model.model_json_schema()
    assert sorted(rendered["required"]) == ["known", "undeclared"], rendered["required"]
    # The field states NOTHING: the entry pydantic renders for it is the empty schema
    # plus a title, which is what makes the answer exact rather than a widening with a
    # declaration.
    assert set(rendered["properties"]["undeclared"]) <= {"title"}, rendered["properties"]
    assert out.approximations == {}, "an exact answer owes no declaration"

    for payload in admitted:
        assert model.model_validate(payload) is not None, payload
    with pytest.raises(ValidationError) as err:
        model.model_validate({"known": "k"})
    assert {(e["type"], e["loc"]) for e in err.value.errors()} == {("missing", ("undeclared",))}


def test_the_field_takes_the_documents_own_spelling_through_an_alias(tmp_path) -> None:
    """``$id`` is not a Python identifier, and the WIRE key is the only accepted one.

    ``extensions/extension-meta.json`` requires ``$id`` at its root, so the name this
    row most needs a field for is one pydantic cannot carry under its own spelling.
    ``lower.objects.fields`` runs it through ``names.field_name`` exactly as a declared
    property's key is, so the alias channel the rest of the tree already uses carries it
    -- and nothing sets ``populate_by_name``, so the attribute spelling is NOT accepted,
    which is what keeps the model's accepted set equal to the document's.
    """
    document = _probe(properties={"known": {"type": "string"}}, required=["$id"])
    out = emit.emit(_write(tmp_path, {"core/probe.json": document}), ["core/probe.json"])
    assert out.refusals == {}, out.refusals
    model = _model("core/probe.json", out, "alias")

    assert model.model_json_schema()["required"] == ["$id"]
    assert model.model_validate({"$id": "urn:x"}) is not None
    with pytest.raises(ValidationError):
        model.model_validate({})


def test_a_required_name_colliding_with_a_declared_one_is_a_verdict(tmp_path) -> None:
    """Two spellings of one field is a VERDICT, as it already is between two declared
    properties.

    ``$id`` and ``id`` both spell the field ``id``, and a class cannot carry two.  The
    declared-property loop above this answer already refuses that collision by name,
    because "a silent collision would drop a property the document admits"; a
    synthesised field reaching the same collision gets the same answer rather than
    silently overwriting the declared field's type with ``Any``.  A VERDICT and not a
    deferral: it is a property of the document, not of unwritten code.
    """
    document = {
        "title": "Probe",
        "type": "object",
        "properties": {"id": {"type": "string"}},
        "required": ["id", "$id"],
    }
    out = emit.emit(_write(tmp_path, {"core/probe.json": document}), ["core/probe.json"])
    refusal = out.refusals["core/probe.json"]
    # **THE KEYWORD IS ``properties`` AND WAS PINNED AS ``required``**, re-measured
    # 2026-12-13.  The collision is reached in the DECLARED-property loop, at
    # ``/properties/id`` -- the pointer the document states the colliding declaration at --
    # and the synthesised field meets it there, which is exactly the "gets the same answer"
    # this clause argues for.  What the clause is about is that the answer is a VERDICT and
    # that it names both spellings; the keyword it is attributed to is the compiler's
    # reading of where the collision was found, and it is pinned beside the pointer so a
    # move in either reddens with both.
    assert (refusal["keyword"], refusal["pointer"]) == ("properties", "/properties/id"), refusal
    assert str(refusal["resolved"]).endswith("verdict"), refusal
    assert "both spell the field" in refusal["detail"], refusal["detail"]


# --------------------------------------------------------------------------- #
# the bundle population this row claims
# --------------------------------------------------------------------------- #
def test_the_bundle_population_is_the_one_this_row_claims() -> None:
    """:data:`SITES`, derived over the bundle SOURCE by asking the handler's question.

    The question is ``lower.objects.fields``' own -- a ``required`` name that is in neither
    the node's ``properties`` nor anything an enclosing class holds -- asked at the
    positions a CLASS is cut at, which is what makes this a population and not a grep:
    129 raw nodes of the bundle state a ``required`` naming a key their own
    ``properties`` do not declare, and all but these four are at a RULE position where
    §5's ``required`` row compiles the keyword to a presence rule and no field is owed.

    Derived through ``emit`` and not re-read off the JSON for that reason: the position
    is the compiler's judgement, and a second reading of it here would be a second
    answer to the question the row is about.
    """
    seen: set[tuple[str, str, tuple[str, ...]]] = set()
    calls = 0
    real = objects.fields

    def spy(props, required, pointer, mod, **kw):
        nonlocal calls
        calls += 1
        held = (*kw.get("inherited", ()), *kw.get("carried", ()))
        undeclared = tuple(r for r in required if r not in props and r not in held)
        if undeclared:
            #: **``pointer or "#"`` NORMALISED THE ROOT AND NOTHING ELSE**, which is why this
            #: clause was red: the compiler hands this hook its own unprefixed spelling, so a
            #: root arrived as ``""`` and became ``"#"`` while every nested position arrived
            #: as ``/$defs/baseGroupAsset`` and stayed that way -- against a :data:`SITES`
            #: pinned in the ``#``-prefixed spelling ``__adcp_schema__`` uses.  The
            #: symmetric difference held BOTH spellings of the same three nodes, which is
            #: what says it is one spelling bug and not six missing sites.
            #:
            #: Prefixed here rather than stripped from :data:`SITES` because the pin is the
            #: addressable form a reader can paste into ``survey query`` -- the same choice
            #: ``survey/query.py``'s own walk makes (``f"#{pointer}"``).
            seen.add((mod.document, "#" + (pointer or ""), undeclared))
        return real(props, required, pointer, mod, **kw)

    from unittest import mock

    # ``store.perturbed()``: ``emit.emit`` holds §1's census on disk under a digest of
    # ``codegen/``'s source (``codegen/store.py``), which this patch does not move, so pass
    # one would be unpickled and the spy would see the final walk alone.
    with mock.patch.object(objects, "fields", spy), store.perturbed():
        emit.emit(SOURCE, sorted(bundle.portable(SOURCE)))

    # **THE NON-VACUITY IS THE DERIVATION HAVING RUN, and it moved there because the
    # population is legitimately EMPTY on this bundle.**  ``claimed`` over ``seen`` was the
    # guard while the bundle stated four such nodes; over bundle 3.3 it states none, so a
    # claim about the members cannot be the guard and a claim about the WALK has to be.
    # 12,525 calls is what one pass over the pinned bundle's portable set costs; a spy that
    # stopped being called -- a renamed hook, a lowering that no longer routes through it --
    # reports 0 here instead of reporting an empty population as agreement.
    assert calls > 1000, (
        f"objects.fields was called {calls} times, so this derivation did not range over "
        "the bundle and its empty answer says nothing about the population"
    )
    # Keyed on ``fresh.PUBLISHED`` and not on ``SOURCE``: the patched derivation is
    # materialised under a DIGEST (``patch.for_build``), so its directory name is not a
    # bundle version and ``per_bundle`` refuses it by name.  The reading is about the
    # bundle the patch sets are applied to, which is the published one.
    want = per_bundle("the nodes this row claims", fresh.PUBLISHED, SITES)
    assert seen == want, sorted(seen ^ want)


@pytest.mark.parametrize(
    ("document", "pointer", "names"),
    sorted(SITES[fresh.PUBLISHED.name]),
    ids=[f"{d}{p}" for d, p, _ in sorted(SITES[fresh.PUBLISHED.name])],
)
def test_every_site_is_a_node_whose_own_properties_declare_none_of_the_names(
    document: str, pointer: str, names: tuple[str, ...]
) -> None:
    """The pin read back against the bundle, which is the half the derivation cannot be.

    :func:`test_the_bundle_population_is_the_one_this_row_claims` asserts the compiler
    reaches exactly these nodes; this asserts that each one is the shape the row claims
    -- the names are in the node's ``required`` and in none of its ``properties`` -- so a
    pin that drifted onto a node of some other shape reddens against the document rather
    than against the compiler that produced it.
    """
    node = schema_at(SchemaRef(document, pointer))
    assert set(names) <= set(node["required"]), (names, node.get("required"))
    assert not set(names) & set(node.get("properties") or {}), names


@pytest.mark.parametrize(
    ("document", "pointer", "name"),
    CLOSED_BY_THE_DOCUMENT,
    ids=[f"{d}{p}" for d, p, _ in CLOSED_BY_THE_DOCUMENT],
)
def test_a_site_the_document_closed_declares_the_name_it_used_to_require_undeclared(
    document: str, pointer: str, name: str
) -> None:
    """A site that LEFT :data:`SITES` because upstream fixed it, read back off the document.

    ``CLAUDE.md``'s SUBJECT-GONE-COUNT-STALE verdict: a shrink is either repairs or lost
    coverage and the two are identical in a count.  So each closure carries a live reading
    that says which it is, and the day a document reverts, this reddens with the document and
    the pointer rather than leaving :data:`SITES` describing a state that has passed.
    """
    node = schema_at(SchemaRef(document, pointer))
    assert name in set(node["required"]), (name, node.get("required"))
    assert name in set(node.get("properties") or {}), (
        f"{document}{pointer} no longer declares {name!r}, so this site has returned to the "
        f"row's population and belongs in SITES: {sorted(node.get('properties') or {})}"
    )
