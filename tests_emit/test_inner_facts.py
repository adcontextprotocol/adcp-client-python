"""A fact at a position with no field to carry it, and what section 5 does with each.

Three positions in this file, and they are one question asked three ways: a document
states a keyword at a node whose Python rendering has no slot for it, so either the
fact reaches the WRONG thing, or it is dropped in silence, or the walk refuses.

* a ``default`` on a REQUIRED property -- **dropped and reported** (section 5's
  ``default`` row).  Dropping it changes no accepted set: the key is in every instance
  the document admits, so the default can never be applied.  Reported because an
  emitter that discards a document's fact in silence is the one defect nothing else
  here catches.
* a ``format`` with no type selected, at an ELEM, a MAPV or a BRANCH -- **a named
  alias carries it** (section 5's ``format`` row).  On a FIELD it rides as
  ``json_schema_extra``; inside a container there is no field, and on a union branch
  the field holds the other branches too, so a bound written there refuses values the
  document accepts (section 2, "Constraints bind to the type, not the field").
* an array's or a mapping's own bound at a BRANCH -- **on the branch's own type, never
  on the field holding the union** (section 5's ``minItems``/``maxItems`` and
  ``minProperties``/``maxProperties`` rows).
* a ROOT ``required`` naming a key only the BRANCHES declare -- **recorded in
  ``_ROOT_REQUIRED``, with no field on the base** (section 5's ``required`` row at
  ROOT beside a union).  The branch classes hold the fields and their own requiredness
  is what refuses a payload omitting one; the base carries the names so the refusal is
  reported on the document's own ``required`` rather than on the combinator.

Every perturbation here is a PAIR of documents differing in the one key being judged,
so a passing arm and a failing arm are separated by the judged dimension and by
nothing else.
"""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path
from typing import Any

import fresh
import jsonschema
from compiled import compiled
from nodeset import claimed, partitions
from pydantic import ValidationError

from codegen import bundle, emit
from codegen.ir import MISSING
from tests_emit import required_bundle

REPO = Path(__file__).resolve().parents[1]
#: **The bundle a run reads, taken from the ONE declaration of it**
#: (``adcp-client-python-lzzj.11.1``).  This module held its own PUBLISHED literal while
#: every class it grades was emitted from the PATCHED bundle, so its two halves ranged over
#: two different document sets.  Measured against ``fresh.PUBLISHED``: the published
#: directory is portable over 1,054 documents and the run's over 1,059, the five only the
#: patched one holds are documents ``patches/8525`` ADDS, and of the 1,054 they share 211
#: differ -- 200 of those beyond ``$schema``/``title``/``description``.  So the published
#: path is ``adcp-client-python-fr4r``'s lookup error waiting at whichever clause names a
#: document first, and a quietly different answer at each of the others.
BUNDLE = fresh.BUNDLE
DRAFT = "http://json-schema.org/draft-07/schema#"


def _write(tmp_path: Path, documents: dict[str, dict]) -> Path:
    root = tmp_path / "bundle"
    root.mkdir(parents=True, exist_ok=True)
    # The compiler reads a task registry and every `Override` document unconditionally, so a
    # synthetic bundle carries them -- the owner's ruling of 2026-11-25, "the fixtures carry
    # the closure". `required_bundle.prepare` copies the closure and writes a one-tool
    # registry over two of its documents, which asserts nothing about this probe's subject.
    required_bundle.prepare(root, BUNDLE)
    for name, doc in documents.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"$schema": DRAFT, **doc}, indent=1))
    return root


def _defaulted(required: list[str], *, pinned: bool = False) -> dict:
    """One object root with a defaulted boolean property.

    ``pinned`` adds the ``const`` that makes the node admit exactly ONE value, which is the
    half of the rule where a default is KEPT: it decides nothing for the caller, because the
    value cannot differ.
    """
    node: dict = {"type": "boolean", "default": True}
    if pinned:
        node["const"] = True
    return {
        "title": "Probe",
        "type": "object",
        "properties": {"active": node},
        "required": required,
    }


# --------------------------------------------------------------------------- #
# a default on a required property: dropped, and reported
# --------------------------------------------------------------------------- #
def test_a_default_is_kept_only_where_the_node_admits_one_value(
    tmp_path,
) -> None:
    """The distinction, run three ways over documents differing in ``required`` and ``const``.

    **THE OWNER, 2026-12-12:** *"model dump should emit valid payload for 3.3. If that
    requires default - then produce it, otherwise no."*  So requiredness is no longer the
    whole rule, and this check used to assert the half that changed -- it demanded ``= True``
    on an optional property, which is exactly what the ruling removes.

    The ``jsonschema`` lines keep it a measurement rather than a restatement of the code:

    * REQUIRED. The document refuses the empty object, so no admitted instance omits the key
      and the default has no instance to apply to. Dropped.
    * OPTIONAL, several values admitted. The empty object is admitted, and the reader applies
      the document's default itself -- so sending it says nothing extra, while sending it to
      a release that pins the property to another value is refused outright. Dropped, and the
      field carries no default.
    * OPTIONAL, ONE value admitted. ``const`` leaves the caller no choice to take away, which
      is CLAUDE.md section 2's own row. Kept.

    ``out.drops`` grades the same three from the other side, so a default that reappeared or
    a drop that stopped being reported reddens this clause either way.
    """
    demanded, optional = _defaulted(["active"]), _defaulted([])
    pinned = _defaulted([], pinned=True)
    assert not jsonschema.Draft7Validator(demanded).is_valid({})
    assert jsonschema.Draft7Validator(optional).is_valid({})
    assert jsonschema.Draft7Validator(pinned).is_valid({})
    # The pin is what makes the node admit one value, which is the whole of why its default
    # decides nothing: `False` is refused with or without the default.
    assert not jsonschema.Draft7Validator(pinned).is_valid({"active": False})

    #: **THE RENDERED SPELLINGS WERE PINNED AS ``bool`` AND ARE TWO DECISIONS OLD.**  This
    #: clause could not run at all until the fixture closure landed -- ``suite.prev`` shows
    #: it as a ``BuildFailure`` -- so these two strings were never graded and went stale
    #: unobserved.  Neither is a defect; each is §2's index answering:
    #:
    #: * ``bool`` -> ``StrictBool``.  ``codegen/ir.py:145``'s carrier table, whose own row
    #:   reads "``boolean`` -> ``StrictBool``.  Exact on its own" -- the carrier exists so
    #:   the class admits exactly the JSON types the keyword names, where lax ``bool``
    #:   coercion also took ``0``, ``1``, ``1.0`` and ``"1"``.
    #: * the optional field gains NOTHING beside its type: §2's *"A Python ``None`` is
    #:   ABSENCE; a JSON ``null`` is a value"* row used to be carried here by an
    #:   ``Annotated[..., OmittedNotNull]`` marker, and the owner removed it on 2026-11-26
    #:   (*"we are using strict validate for these and similar purposes"*).  The rule is
    #:   ``adcp.types.base._the_absence_rule``'s now, stated once per model off
    #:   requiredness, so the emitted LINE is the bare annotation and its default.
    #:
    #: **THE PROBE IS THE ``= True``, NOT THE TYPE WORD**, which is what keeps this from
    #: being a weakening: the required rendering must carry NO default (the document refuses
    #: the empty object, so the default has no instance to apply to) and the optional one
    #: must carry ``= True``.  Both are asserted below as whole lines, so a default that
    #: reappeared on the required field or vanished from the optional one still reddens
    #: this clause -- and ``out.drops`` grades the same distinction from the other side.
    out = emit.emit(_write(tmp_path / "a", {"core/probe.json": demanded}), ["core/probe.json"])
    assert out.refusals == {}, out.refusals
    assert out.drops == {"core/probe.json": {"/properties/active": True}}, out.drops
    assert "    active: StrictBool\n" in out.files["core/probe.py"], out.files["core/probe.py"]

    out = emit.emit(_write(tmp_path / "b", {"core/probe.json": optional}), ["core/probe.json"])
    assert out.refusals == {}, out.refusals
    assert out.drops == {"core/probe.json": {"/properties/active": True}}, out.drops
    # The `= None` is requiredness alone, not the document's default: this module's own
    # reading, *"the `= None` a reader sees in the emitted class comes from
    # `required=False`"*. The probe is that `True` is gone from the line.
    assert "    active: StrictBool | None = None\n" in out.files["core/probe.py"], out.files[
        "core/probe.py"
    ]

    out = emit.emit(_write(tmp_path / "c", {"core/probe.json": pinned}), ["core/probe.json"])
    assert out.refusals == {}, out.refusals
    assert out.drops == {}, out.drops
    assert (
        "    active: Literal[True] | None = True\n" in out.files["core/probe.py"]
    ), out.files["core/probe.py"]


def _stated_default(document: str, root: Any, sub: Any) -> Any:
    """The ``default`` a property's declaration states, THROUGH a local ``$ref``.

    Draft-07 replaces a ``$ref`` node with its target, so the target's ``default`` IS the
    referring node's -- which is ``adcp-client-python-10l.26``'s own sentence and what
    ``compiler.local_reference`` now carries (``compiler.Module.referred``).  So the
    derivation this check ranges over has to follow the same resolution, or the emitter
    reports a drop the derivation calls invented.

    The node's OWN ``default`` wins where it states one, which is the precedence §5's
    ``$ref`` row gives a ``description`` sibling and the same order ``lower.objects.fields``
    reads the two in.  ``MISSING`` where neither states one, so a ``default: null`` -- a
    legal JSON value, and in this bundle -- is not read as an absence.
    """
    if not isinstance(sub, dict):
        return MISSING
    if "default" in sub:
        return sub["default"]
    ref = sub.get("$ref")
    if not isinstance(ref, str) or not ref.startswith("#"):
        return MISSING
    target = dict(bundle.nodes(root)).get(ref[1:])
    return target["default"] if isinstance(target, dict) and "default" in target else MISSING


def _same_instance_below(node: dict, pointer: str) -> list[tuple[str, dict]]:
    """Every subschema reached from ``node`` by SAME-INSTANCE hops alone, with its
    pointer: the descent §2's intersection follows.

    ``oneOf``/``anyOf``/``allOf`` and nothing else, to any depth.  draft-07 holds each
    of those against the instance the node describes, so a statement the node makes
    about a key holds at every one of them -- which is what makes a chain of them one
    instance and a ``properties`` or ``items`` hop a different one.  ``if``/``then``
    are out for ``_base.SAME_INSTANCE_LIST``'s own reason read on this keyword: a
    ``then`` applies only where the condition holds, so it does not state that the key
    is required.
    """
    out: list[tuple[str, dict]] = []
    for word in ("oneOf", "anyOf", "allOf"):
        for i, branch in enumerate(node.get(word) or ()):
            if not isinstance(branch, dict):
                continue
            where = f"{pointer}/{word}/{i}"
            out.append((where, branch))
            out += _same_instance_below(branch, where)
    return out


def _node_at(document: str, pointer: str) -> Any:
    """The node ``pointer`` names in ``document``, or ``None``."""
    root = bundle.read(BUNDLE, document)
    for at, node in bundle.nodes(root):
        if at == pointer:
            return node
    return None


def _admits_one_value(node: Any) -> bool:
    """Does ``node`` admit exactly ONE value -- a ``const``, or a one-member ``enum``?

    The documents' half of the rule the emitter reads off its lowered type
    (``len(field_type.literals) == 1``). Two derivations of one fact is what CLAUDE.md warns
    about, and they are kept apart here on purpose: this one is a reading of the BUNDLE and
    the emitter's is a reading of its own lowering, so the check can disagree with the
    compiler instead of restating it.
    """
    if not isinstance(node, dict):
        return False
    if "const" in node:
        return True
    enum = node.get("enum")
    return isinstance(enum, list) and len(enum) == 1


def _defaults_on_required_properties(*, only_required: bool = True) -> dict[tuple[str, str], Any]:
    """Every (document, pointer) in the bundle where a property's declaration states a
    ``default`` -- its own, or its local ``$ref`` target's -- and its enclosing object
    REQUIRES the key, against the VALUE that declaration states.

    One derivation and not two: the set the check ranges over and the value each site
    drops are the same reading of the same declaration, so a site cannot be enumerated
    by one rule and graded by another.

    Read off the documents rather than off the run, so the set this check ranges over
    is a property of the bundle and the emitter's own record is what gets compared to
    it.  One level of ``properties`` only: the drop is reported at the pointer
    ``lower.objects.fields`` is handed, and a nested object's own properties are reached
    through their own node at their own pointer, which this enumerates too by walking
    every node the bundle yields.

    **A union BRANCH is enumerated against its enclosing object's declarations too**,
    because §2's intersection rule is what ``lower.objects.fields`` hands the branch: a branch
    of a worded object inherits the object's ``properties`` and its ``required``, so a
    key the object requires and states a ``default`` on is required AND defaulted at the
    branch's own pointer -- the branch restating the key without a default does not
    withdraw either fact.  Reached first by
    ``formats/canonical/seller_rendered_stateful_display.json``
    (``adcp-client-python-10l.50``), whose ``/properties/transitions/items`` requires
    ``transition_mode`` and defaults it to ``instant`` while all six of its branches
    restate the key: the run reports the drop at the object's pointer and at each
    branch's, which is seven sites for one stated fact.

    **THE TWO HALVES OF THE SHAPE MAY SIT AT TWO DIFFERENT POINTERS, and the descent is
    what reaches that.**  §2's intersection is followed as far as the pointer goes, so
    the ``default`` may be the enclosing object's while the ``required`` is a branch's
    OWN -- and then the key is required and defaulted at the branch, which is exactly
    what ``lower.objects.fields`` is handed there.  Two readings this had and now does not:
    it descended ONE combinator hop, so a branch of a branch was outside the
    enumeration; and it asked the enclosing node's ``required`` before looking at any
    branch at all, so a default the object states WITHOUT requiring was never carried
    down.  ``media-buy/proposal-refinement.json`` is both at once -- its root states
    ``change_kind`` with ``default: "amendment"`` and requires only ``proposal_id``,
    while ``/oneOf/1/anyOf/6`` requires ``change_kind`` -- and the run reported the drop
    there against an enumeration that did not hold the site.

    :func:`_same_instance_below` is the descent, and it is the SAME-INSTANCE hops only:
    a ``properties`` or an ``items`` hop moves to another instance and its node is
    enumerated on its own by the walk above.
    """
    found: dict[tuple[str, str], Any] = {}
    for document in bundle.portable(BUNDLE):
        root = bundle.read(BUNDLE, document)
        for pointer, node in bundle.nodes(root):
            props = node.get("properties") if isinstance(node, dict) else None
            if not isinstance(props, dict):
                continue
            demanded = node.get("required") if isinstance(node, dict) else None
            demanded = demanded if isinstance(demanded, list) else []
            for key, sub in props.items():
                stated = _stated_default(document, root, sub)
                if stated is MISSING:
                    continue
                here = key in demanded
                if here or not only_required:
                    found[(document, f"{pointer}/properties/{key}")] = stated
                # §2's intersection at every same-instance descendant of this object,
                # which is where the same fact is handed to a second declaration.  The
                # branch's own ``default`` wins where it states one, which is the
                # precedence the intersection gives every keyword the two declarations
                # share -- and the requiredness holds where EITHER view states it, which
                # is the union §2's intersection spells for that keyword.
                for where, branch in _same_instance_below(node, pointer):
                    own = (branch.get("properties") or {}).get(key)
                    theirs = _stated_default(document, root, own)
                    wanted = branch.get("required")
                    if (
                        only_required
                        and not here
                        and key not in (wanted if isinstance(wanted, list) else [])
                    ):
                        continue
                    found[(document, f"{where}/properties/{key}")] = (
                        stated if theirs is MISSING else theirs
                    )
    return found


def test_every_drop_the_run_reports_is_a_default_the_emitter_declines_to_render()\
        -> None:
    """The reported drops are exactly the shape section 5's row names, over the whole
    portable set, and the set is not empty.

    Both directions matter and only one of them is obvious.  A drop the bundle does
    not state at that shape would be the emitter discarding something else under this
    row's name; and the DOCUMENTS with the shape that this run never reached are
    reported as their own part rather than left in a difference of two totals, because
    a document refused on another row's keyword never reaches ``lower.objects.fields`` at
    all and its default is neither dropped nor rendered.
    """
    out = compiled(BUNDLE, sorted(bundle.portable(BUNDLE)))
    reported = claimed(
        "drops the run reported",
        {(d, p) for d, sites in out.drops.items() for p in sites},
    )
    stated_by = _defaults_on_required_properties(only_required=False)
    stated = claimed("defaults the bundle states on a property", stated_by, inside=None)
    assert reported <= stated, sorted(reported - stated)
    partitions(stated, reported=reported, never_reached=stated - reported)
    # **AND NO OPTIONAL DROP SITS ON A NODE THAT ADMITS ONE VALUE**, which is the half of
    # the rule that KEEPS a default: `const` or a single-member `enum` leaves the caller no
    # choice to take away. Derived from the documents rather than from the run, so a pin the
    # emitter stopped honouring reddens here and not only in the three-case check earlier.
    #
    # REQUIREDNESS WINS WHERE BOTH APPLY, and two sites of the bundle are exactly that:
    # `formats/canonical/seller_rendered_stateful_display.json`'s
    # `/properties/transitions/items/oneOf/3/properties/transition_mode` and
    # `media-buy/proposal-refinement.json`'s `/oneOf/2/anyOf/7/properties/change_kind`. Each
    # is a union branch restating the key with a `const` while inheriting the enclosing
    # object's `default`, and each is required there -- so the older row drops it, because a
    # pydantic field with a default is not required and no admitted instance omits the key.
    demanded = set(_defaults_on_required_properties())
    pinned = sorted(
        site
        for site in reported - demanded
        if _admits_one_value(_node_at(site[0], site[1]))
    )
    assert pinned == [], pinned
    for document, pointer in sorted(reported):
        assert out.drops[document][pointer] == stated_by[(document, pointer)], (
            document,
            pointer,
        )


# --------------------------------------------------------------------------- #
# the documents this row's renderings release, by name
# --------------------------------------------------------------------------- #
#: The documents that refused on one of this row's five causes and now EMIT, by name
#: rather than as a count: section 8's rule is that a check names the set it ranges
#: over, and a total says nothing about which documents moved.  Each is listed at the
#: cause it refused on; the ones that clear their cause and refuse FURTHER ON are
#: :data:`STILL_REFUSED`, which is this row's work done and not this row's failure.
RELEASED: dict[str, tuple[str, ...]] = {
    "a default on a required property": (
        "core/account.json",
        "core/reporting-delivery-config-state.json",
        "core/reporting-delivery-config.json",
    ),
    "a format inside a container": (
        "core/requirements/html-asset-requirements.json",
        "core/requirements/javascript-asset-requirements.json",
        "core/requirements/url-asset-requirements.json",
    ),
    "a format on a union branch": ("core/macro-bearing-url.json",),
    "an array bound on a union branch": (
        "governance/reported-outcome-error.json",
        "media-buy/get-media-buy-delivery-request.json",
        "media-buy/get-media-buys-request.json",
    ),
    # Decided by section 5's minProperties/maxProperties row, owned by
    # salesagent-j3k2l.70, and cleared by the same carrier: a mapping's own key count
    # at a MAPV is the same question as an array's bound at a BRANCH.
    "a mapping bound inside a container": (
        "trusted-match/publisher-targeting-kv-config.json",
        "trusted-match/publisher-tmpx-config.json",
    ),
}

#: The documents this row cleared whose NEXT refusal is another row's keyword, with
#: that keyword.  Named so that a later row clearing one of these moves a name out of
#: this map rather than changing a number -- and so that a document whose FIRST
#: refusal came back is read here as a regression rather than as a count going up.
#: **RE-MEASURED at ``adcp-client-python-10l.20``**, where one entry moved and none left:
#: ``core/media-buy.json`` was ``allOf`` at ``/properties/health/allOf/0``, whose target
#: ``MediaBuyHealth`` is not a class -- §5's ``$ref`` row at CONJ, which step 9 writes --
#: and it is now ``$ref`` at ``/properties/budget_allocation/allOf/0``, a CHAIN through
#: ``core/budget-allocation.json``.  The document got FURTHER and named its next
#: obstruction, which is the direction this map is pinned for.
#:
#: **TWO ENTRIES LEFT AT ``adcp-client-python-10l.21``, which is the SHRINK this map is
#: pinned for.**  ``account/list-accounts-response.json`` and
#: ``core/account-with-authorization.json`` both chained through
#: ``core/account-authorization.json``, whose ``#/properties/field_scopes
#: /additionalProperties`` carries a ``uniqueItems`` at a mapping value -- §5(b)'s row,
#: which this row's second instalment lands as a DECLARED WIDENING rather than a verdict.
#: All three emit.
#: **THREE MORE ENTRIES LEFT AT ``adcp-client-python-10l.21``'s FIFTH INSTALMENT, and
#: it is the same shrink.**  ``core/assets/pixel-tracker-asset.json`` and
#: ``core/assets/url-asset.json`` were both sitting on ``additionalProperties`` at
#: ``/properties/macro_declarations/items/allOf/1/properties/location`` -- a conjunct
#: restating a property ``core/macro-declaration.json`` declares -- which §5's
#: ``properties`` row at CONJ composes per key now, and
#: ``core/product-card-reference-asset.json`` chained behind the first of them.  All
#: three emit.
#: **ONE ENTRY LEFT AT ``adcp-client-python-10l.45``, and it is the same shrink.**
#: ``governance/get-plan-audit-logs-response.json`` chained through
#: ``core/attestation-reference.json``, whose
#: ``/properties/embedded_credential/properties/value`` is a ``type`` LIST with a
#: constraint on one arm -- a shape no check could read, so the row refused the document
#: rather than emit a node no check grades.  ``harness._type_list`` reads a union of arms
#: back as the ``type`` list it spells plus the per-arm facts, so a declaration at such a
#: node is provable and both documents emit.
#: **EMPTY at ``adcp-client-python-10l.109``, and the entry that left is below rather
#: than deleted** -- which is the whole of what this map is pinned for, taken to its end.
#: ``core/media-buy.json`` was the last one and it EMITS; the assertion that caught it
#: said so in as many words ("now emits: move it out of STILL_REFUSED") and could not run,
#: because this file was one of the seven failures the down gate was hiding.
STILL_REFUSED: dict[str, str] = {}

#: The documents that LEFT :data:`STILL_REFUSED` because a later row cleared their next
#: obstruction, with the keyword they were last refused on.  **A named set and not a
#: deletion**, for the reason the map above exists: a document whose refusal comes BACK is
#: a regression, and a count going from one to zero cannot say which document it was.  So
#: the two maps partition this row's whole handoff and each half is asserted in its own
#: direction -- this one EMITS, that one still refuses on the named keyword.
#:
#: ``core/media-buy.json``'s own history is the direction read twice: ``10l.20`` moved it
#: from ``allOf`` at ``/properties/health/allOf/0`` to ``$ref`` at
#: ``/properties/budget_allocation/allOf/0``, a chain through
#: ``core/budget-allocation.json``, and that chain now resolves.
CLEARED_BY_A_LATER_ROW: dict[str, str] = {
    "core/media-buy.json": "$ref",
}


def test_every_document_this_row_releases_emits_and_the_rest_name_their_next_keyword()\
        -> None:
    """The named sets, over a fresh whole-population run.

    A total would be satisfied by any twelve documents.  This asserts the twelve the
    row owns and the ones it cleared a refusal for without finishing, which is what a
    later re-derivation of the ownership can be checked against.
    """
    out = compiled(BUNDLE, sorted(bundle.portable(BUNDLE)))
    released = claimed(
        "documents this row releases",
        {d for names in RELEASED.values() for d in names},
        inside=bundle.portable(BUNDLE),
    )
    assert released <= set(out.emitted), sorted(released - set(out.emitted))
    # The HANDOFF: every document this row cleared a refusal for without finishing,
    # whether it still refuses or has since been released.  Claimed as one set so the
    # denominator cannot go empty by a row emptying one half of it -- which is exactly
    # what happened to ``STILL_REFUSED``.
    handoff = claimed(
        "documents this row cleared a refusal for without finishing",
        set(STILL_REFUSED) | set(CLEARED_BY_A_LATER_ROW),
        inside=bundle.portable(BUNDLE),
    )
    assert handoff.isdisjoint(released), sorted(handoff & released)
    assert set(STILL_REFUSED).isdisjoint(CLEARED_BY_A_LATER_ROW), sorted(
        set(STILL_REFUSED) & set(CLEARED_BY_A_LATER_ROW)
    )
    for document, keyword in sorted(STILL_REFUSED.items()):
        row = out.refusals.get(document)
        assert row is not None, f"{document} now emits: move it to CLEARED_BY_A_LATER_ROW"
        assert row["keyword"] == keyword, (document, row)
    for document, was in sorted(CLEARED_BY_A_LATER_ROW.items()):
        row = out.refusals.get(document)
        assert row is None, (
            f"{document} refuses again on {row and row['keyword']!r}, having been cleared "
            f"of {was!r}: a refusal coming back is a regression and not a count going up"
        )


# --------------------------------------------------------------------------- #
# the facts reach the model, which is what a named carrier is for
# --------------------------------------------------------------------------- #
def test_a_format_inside_a_container_reaches_the_models_own_schema() -> None:
    """The element's ``format`` is in the rendered schema, read off
    ``model_json_schema()`` -- which is the whole point of naming the type rather than
    dropping it.

    Asserted against the emitted CLASS and not against the module text: a name in the
    text proves the alias was referenced, and this proves the alias carries the fact.

    **AND THE FIELD'S SCHEMA IS THE ARRAY, NOT AN ``anyOf`` OVER IT AND ``null``**, which
    is :data:`adcp.types._base.OmittedNotNull`'s other visible half: the document declares
    ``allowed_domains`` outside ``required`` with ``{"type": "array", …}`` and says nothing
    about ``null``, so a published ``anyOf`` with a null arm was the model stating a fact
    its document does not (``adcp-client-python-4yhb``).  The navigation through that arm
    is gone with it, and what replaces it is stronger: the arm is asserted ABSENT.
    """
    from adcp.types._schemas.core.requirements import url_asset_requirements as mod

    array = mod.URLAssetRequirements.model_json_schema()["properties"]["allowed_domains"]
    assert "anyOf" not in array and array["type"] == "array", array
    assert array["items"] == {"type": "string", "format": "hostname"}, array
    assert mod.URLAssetRequirements.model_validate({"allowed_domains": ["a.example.com"]})


def test_an_array_bound_on_a_branch_binds_that_branch_and_not_the_field() -> None:
    """The row's correctness motive, asserted on the accepted set.

    ``{"minItems": 1}`` sits on ONE branch of ``status_filter``'s union.  Written onto
    the field holding the union it would bind the enum branch too, so the field would
    refuse a single status the document accepts -- the added direction.  On the
    branch's own type the document's own set comes back: a bare status, a non-empty
    list, and no empty list.
    """
    from adcp.types._schemas.media_buy.get_media_buys_request import GetMediaBuysRequest as R

    assert R.model_validate({"status_filter": "active"}).status_filter == "active"
    both = R.model_validate({"status_filter": ["active", "paused"]}).status_filter
    assert [s.value for s in both] == ["active", "paused"], both
    try:
        R.model_validate({"status_filter": []})
    except Exception:  # the type is pydantic's and the claim is refusal
        pass
    else:
        raise AssertionError("the empty list was accepted: the branch lost its minItems")
    rendered = R.model_json_schema()["properties"]["status_filter"]
    array = next(b for b in rendered["anyOf"] if b.get("type") == "array")
    assert array["minItems"] == 1, rendered
    assert "minItems" not in rendered, "the bound reached the field holding the union"


def test_a_stores_extra_key_type_is_enforced_although_pydantic_renders_none() -> None:
    """A ``propertyNames`` the model does not RENDER is still ENFORCED, measured.

    The class carries the document's key bound in the key type of its
    ``__pydantic_extra__``, and pydantic renders nothing for it -- so the enforcement
    cannot be read off the rendered schema and is graded on the ACCEPTED SET instead: a
    key one character past the document's ``maxLength: 128`` is refused and a short one
    is accepted, and the rendered schema really does carry no ``propertyNames``.
    """
    from adcp.types._schemas.governance.reported_outcome_error import ReportedOutcomeError as R

    bound = bundle.read(BUNDLE, "governance/reported-outcome-error.json")["propertyNames"]
    # The KEYWORD is asserted and the VALUE is read, not restated: the bound is one
    # document's number and a copy of it here would be a second place to go stale.
    assert sorted(bound) == ["maxLength"], bound
    assert "propertyNames" not in R.model_json_schema(), "pydantic renders it after all"
    assert R.model_validate({"k": "v"}).model_extra == {"k": "v"}
    try:
        R.model_validate({"k" * (bound["maxLength"] + 1): "v"})
    except Exception:  # the type is pydantic's and the claim is refusal
        return
    raise AssertionError("a key past the document's bound was accepted")


# --------------------------------------------------------------------------- #
# a ROOT required naming a key only the branches declare
# --------------------------------------------------------------------------- #
def _union_root(required: list[str]) -> dict:
    """One union root whose branches declare two keys the root's properties do not.

    The shape ``core/product-format-declaration.json`` states at ``/``: a
    discriminated ``oneOf`` whose every branch declares AND requires ``kind`` and
    ``value``, beside a root ``properties`` that declares neither.  ``required`` is the
    judged key and the only difference between the two arms.
    """
    def branch(tag: str, word: str) -> dict:
        return {
            "title": f"Probe {tag.upper()}",
            "properties": {"kind": {"const": tag}, "value": {"type": word}},
            "required": ["kind", "value"],
        }

    return {
        "title": "Probe",
        "type": "object",
        "properties": {"label": {"type": "string"}},
        "required": required,
        "oneOf": [branch("a", "string"), branch("b", "integer")],
    }


def _emitted_model(document: str, out: emit.Emitted) -> Any:
    """The emitted module's root symbol, EXECUTED rather than inspected.

    A constructed document is not in the shipped package, so the text is run into a
    namespace of its own -- the same reading ``test_emit._constructed`` takes, and for
    its reason: a test that inspects the text passes on a rendering that does not run,
    and this row's claim is about an accepted set.  The relative import lines are
    dropped because the sibling modules do not exist here; this document references
    nothing, so nothing is pre-bound.
    """
    text = out.files[document.replace(".json", ".py")]
    module = types.ModuleType("_inner_facts_union_fixture")
    sys.modules[module.__name__] = module
    try:
        exec(  # executing the compiler's own output is the point
            "\n".join(x for x in text.splitlines() if not x.startswith("from .")),
            module.__dict__,
        )
    finally:
        del sys.modules[module.__name__]
    return module.__dict__[module.__all__[0]]


def test_a_root_required_the_branches_declare_is_root_required_and_not_a_field(
    tmp_path,
) -> None:
    """Section 5's ``required`` row at ROOT beside a union, both arms.

    The row reads "required on the base's fields, and the names recorded in
    ``_ROOT_REQUIRED``, so a refusal can separate a field the root requires from one
    that SELECTS A BRANCH" -- which presupposes that a name selecting a branch is not a
    field of the base.  ``lower.objects.fields`` refused the document instead, on the ground
    that the name is a presence rule with no field, and
    ``core/product-format-declaration.json`` was 1 of this row's 3 primary refusals and
    8 of the 11 documents the row held.

    The ``jsonschema`` lines are what make this a measurement: the document refuses a
    payload carrying only ``label`` and admits one carrying both branch keys, so the
    claim about the model is a claim about the document's own accepted set and not
    about the rendering.  Both directions are asserted, because a base that gained a
    required ``kind`` FIELD would also refuse the first payload -- and would then state
    a ``properties`` entry its document does not.
    """
    judged = _union_root(["kind", "value"])
    control = _union_root(["label"])
    assert not jsonschema.Draft7Validator(judged).is_valid({"label": "x"})
    assert jsonschema.Draft7Validator(judged).is_valid({"kind": "a", "value": "s"})
    both = {"label": "x", "kind": "a", "value": "s"}
    assert jsonschema.Draft7Validator(control).is_valid(both)

    bundle_at = _write(tmp_path / "judged", {"core/probe.json": judged})
    out = emit.emit(bundle_at, ["core/probe.json"])
    assert out.refusals == {}, out.refusals
    base = _emitted_model("core/probe.json", out)

    # The names are the BASE's record and not its fields: a field for either would
    # shadow the branches' own typed declaration with whatever the root says about it,
    # which is nothing.
    assert base._ROOT_REQUIRED == ("kind", "value"), base._ROOT_REQUIRED
    assert sorted(base.model_fields) == ["label"], sorted(base.model_fields)
    # **AND THE BASE'S RENDERED SCHEMA STATES NO ``required``.**  Pinned here rather
    # than left implicit: ``_ROOT_REQUIRED`` is a ``ClassVar`` and no
    # ``model_json_schema()`` carries one, so the document's two names appear nowhere in
    # the base's own rendering.  The fact is NOT dropped -- section 8 gives each branch
    # class "its branch node read UNDER THE ROOT'S SIBLINGS", where both names are the
    # branch's own ``required``, and the model refuses a payload omitting either
    # (below).  So what the base carries the names FOR is the refusal's attribution,
    # which is the clause above.
    assert "required" not in base.model_json_schema(), base.model_json_schema()

    # The accepted set, through the base's own dispatch: the branches' requiredness is
    # what refuses, and ``_ROOT_REQUIRED`` is what names it on the document's keyword.
    assert base.model_validate({"kind": "a", "value": "s"}).value == "s"
    try:
        base.model_validate({"label": "x"})
    except ValidationError as err:
        # The error TYPE and its LOCATION, which is the claim: ``_no_branch`` reports a
        # root-required field on the DOCUMENT's own ``required`` at its own location,
        # and the combinator only where nothing of ``_ROOT_REQUIRED`` is absent.
        reported = {(e["type"], e["loc"]) for e in err.errors()}
    else:
        raise AssertionError("a payload the document refuses was accepted")
    assert reported == {("required", ("kind",)), ("required", ("value",))}, reported

    # The control arm: a root ``required`` naming a root PROPERTY is a field's
    # requiredness exactly as it was, and ``_ROOT_REQUIRED`` carries it too.
    bundle_at = _write(tmp_path / "control", {"core/probe.json": control})
    out = emit.emit(bundle_at, ["core/probe.json"])
    assert out.refusals == {}, out.refusals
    other = _emitted_model("core/probe.json", out)
    assert other._ROOT_REQUIRED == ("label",), other._ROOT_REQUIRED
    assert other.model_json_schema()["required"] == ["label"], other.model_json_schema()
