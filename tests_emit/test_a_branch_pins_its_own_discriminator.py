"""**A BRANCH OF A DISCRIMINATED UNION PINS THE FIELD THAT DISCRIMINATES IT**, and a key
the composed document pins with a ``const`` reaches the class as that one value.

The owner, 2026-11-20, stating the contract rather than approving a fix:

    *"For every class which represents the branch of a discriminated union, we set the
    field that discriminates it to the value for this branch.  If ``success`` is true for
    the response-success branch, then the response-success class would have a default
    value of ``status`` equals ``success``.  This creates a nice developer experience:
    when you instantiate the model of the success response you know that ``status`` would
    be ``success``."*

**WHAT THIS FILE EXISTS FOR, measured on ``claude/integrate-33`` at ``7aaeb36a2``.**  Four
public response types could not parse ANYTHING -- not a bad payload, anything:

    adcp.types.ControlMediaBuyResponse.model_validate({})
    pydantic_core.PydanticUserError: Model 'ControlSubmitted' needs field 'status' to be
    of type `Literal`

and the same for ``MediaBuyCommitmentResponse``, ``AcceptProposalResponse`` and
``BuyProductsResponse``.  Pydantic REFUSES TO BUILD a discriminated union whose branch
does not pin its own tag, so the failure is at the TYPE and lands before any payload is
examined -- which is why it is a different and worse thing than a class that accepts too
much.  ``./verify`` read it as 4 of its 21 not-pass pairs, all
``fail:accepts:model_error``.

**THE CAUSE WAS ONE ASYMMETRY IN ``codegen/lower/composition.py``, not a document.**
``media-buy/control-media-buy-response.json#/oneOf/2`` states ``status``
``{"const": "submitted"}`` locally AND composes ``core/task-submitted.json``, which states
the same; its bases are the union root (carrying ``core/protocol-envelope.json``'s open
``enums/task-status.json``) and ``core/task-submitted.json``.  ``inherited`` was a
``dict.update`` per base -- the LAST base's declaration -- while the field python puts on
the class is the FIRST base's, and the requiredness beside it had been read the other way
since ``adcp-client-python-fnus`` (*"requiredness as the MRO RESOLVES it, which is not the
union of the bases'"*).  So the restatement rule compared the branch's ``const`` against a
declaration that already pinned it, concluded the branch added nothing, wrote no field, and
left the open enum standing.  ``inherited.merge``'s DECLARATION OVERLAY is the repair and
it is the requiredness overlay's other half: ``mro_declares`` is the first-declarer reading
of the declaration, and where the composition NARROWS what the MRO resolves the subclass
redeclares the field.

**THE POPULATION IS 79 AND THE 4 ARE THE PART THAT RAISED.**  Of the 79 classes whose
record pins a property with a ``const`` and whose field was typed to the open enum, only 2
are a branch of a union whose base names that property as its ``_BRANCH_DISCRIMINATOR`` --
``ControlSubmitted`` and ``CommitmentSubmitted``, serving 4 public words between them.  The
other 77 were silently WIDER than their document: ``core/compact-task-submitted.json`` and
its ``input-required``/``working`` siblings, and the ~30
``media-buy/*-async-response-*.json`` roots that compose them, each
``allOf: [core/protocol-envelope.json, core/task-submitted.json]`` with no ``status`` of
their own.  **So a count of broken public words is not the measure of this defect**, and
:func:`test_a_const_the_record_pins_reaches_the_field` ranges over the 79 rather than the 2.

**THREE CLAIMS, AND THEY FAIL FOR DIFFERENT REASONS ON PURPOSE.**

1. :func:`test_every_branch_of_a_dispatching_union_pins_its_own_discriminator` -- the
   TYPE-level claim, over every branch of every base carrying a non-empty
   ``_BRANCH_DISCRIMINATOR``.  It is what pydantic itself requires.
2. :func:`test_a_dispatching_union_can_be_handed_a_payload_at_all` -- the same fact asked
   of the RUNTIME, because a union can satisfy (1) and still fail to build for a reason
   this file has not thought of.  A ``PydanticUserError`` is the failure; a
   ``ValidationError`` is the union working.
3. :func:`test_a_const_the_record_pins_reaches_the_field` -- the DOCUMENT-level claim over
   the wider population, read through ``survey.invented_defaults`` so the conjunction is
   resolved the way ``strict_validate`` resolves it (``docs/reading-a-document.md``
   reading 1: requiredness and a pin are a CONJUNCTION over the node and every ancestor
   that applies to the same instance).

**AND THE FOUR OBLIGATIONS ARE PROVED AT CONSTRUCTION AND NOT THROUGH ``strict_validate``**
(:func:`test_the_four_obligations_hold_on_control_media_buy_response`).  ``CLAUDE.md`` §
*"A UNION IS A PARENT AND ITS BRANCHES ARE SUBCLASSES"* states them as four and this is a
developer-experience claim about the class, so the entry point is the class: hand the
PARENT a payload and get the BRANCH, ``isinstance`` against both, and the branch
constructible alone.  The payload is the witness ``codegen.verify.witness.Construction``
builds for that pointer, read through ``constructed.whole`` -- never hand-written, which is
``tests_emit/test_a_none_is_absence_and_a_null_is_not.py``'s own rule for the same reason:
a hand-built payload is this file's opinion of what the document states.

**THE TREE IS THE FRESH ONE** (``fresh.py``, ``docs/plan/architecture.md`` 2026-10-29:
*"grading therefore reads the tree a fresh run emits"*), and the pairing is
``codegen.harness.pairs`` through ``compared.pairs`` -- the suite's one walk, so this file
ranges over the same population every other verdict is stated over.
"""

from __future__ import annotations

import json
import pathlib
import sys
import types
import typing
from typing import Any

import compared
import constructed
import pytest
from nodeset import claimed

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "survey") not in sys.path:
    sys.path.insert(0, str(ROOT / "survey"))

#: The branch whose four obligations are proved by construction, with the pointer its
#: witness is built at.  **ONE pointer and not a sweep**: the obligations are a claim about
#: what a developer can do with one union, the other three tests here range over every
#: union there is, and a worked example that names its subject is what a reader checks the
#: claim against.  It is the subject the defect was reported at.
WORKED_EXAMPLE = ("media-buy/control-media-buy-response.json", "/oneOf/2")


def _pinned(annotation: Any) -> tuple[str, ...] | None:
    """The values ``annotation`` admits where it is a ``Literal``, else ``None``.

    ``X | None`` is unwrapped to ``X``, because an OPTIONAL pinned field still pins: the
    document's ``const`` says what the value is WHEN PRESENT and requiredness is a
    different keyword, read separately (reading 1).  Both union spellings are unwrapped --
    ``typing.Optional`` builds ``typing.Union`` and ``X | None`` builds
    ``types.UnionType``, and a reader that knows only one of them answers ``None`` for
    half the tree.
    """
    if typing.get_origin(annotation) is typing.Literal:
        return tuple(json.dumps(value, sort_keys=True) for value in typing.get_args(annotation))
    if typing.get_origin(annotation) in (types.UnionType, typing.Union):
        members = [a for a in typing.get_args(annotation) if a is not type(None)]
        return _pinned(members[0]) if len(members) == 1 else None
    return None


def _dispatching_bases() -> dict[str, type]:
    """Every emitted class that DECLARES a dispatch key, by name.

    ``cls.__dict__`` and not ``getattr``, which is the runtime's own reading of what a base
    is (``BranchDispatchMixin._dispatching``): a BRANCH inherits its parent's
    ``_BRANCH_DISCRIMINATOR`` and would otherwise be counted as a base of itself, and a
    consumer's subclass with it.  The pairing is ``compared.pairs`` -- the suite's one walk
    over the fresh tree -- and the model is taken off the pair, so a class this reading
    reaches is a class every other verdict in ``tests_emit`` is stated over.
    """
    out: dict[str, type] = {}
    for pair in compared.pairs():
        model = pair.model
        if not isinstance(model, type):
            continue
        held = model.__dict__
        if not (held.get("_BRANCH_DISCRIMINATOR") and held.get("_branch_models")):
            continue
        out[f"{model.__module__}.{model.__name__}"] = model
    return out


def _branch_rows() -> dict[tuple[str, str], tuple[type, type, str]]:
    """``(base, branch) -> (base, branch, dispatch key)`` over every dispatching union.

    Keyed by the PAIR because one branch class may serve more than one base -- a branch of
    a root union that distributes a union target composes both -- and a map keyed on the
    branch alone would grade one of the two.
    """
    out: dict[tuple[str, str], tuple[type, type, str]] = {}
    for name, base in sorted(_dispatching_bases().items()):
        for branch in base.__dict__["_branch_models"]:
            out[(name, f"{branch.__module__}.{branch.__name__}")] = (
                base,
                branch,
                base._BRANCH_DISCRIMINATOR,  # type: ignore[attr-defined]
            )
    return out


def test_every_branch_of_a_dispatching_union_pins_its_own_discriminator() -> None:
    """Pydantic's own requirement, and the reason the four public words raised.

    A ``Field(discriminator=...)`` over a union is built from the branches' tags, so a
    branch whose tag field is not a ``Literal`` makes the BASE unbuildable -- the error
    names the branch and is raised by the parent.  Nothing else in this suite asks the
    question, which is why 2 branches of 500 shipped without it.
    """
    rows = claimed("branch positions of a dispatching union", _branch_rows())
    unpinned = {}
    for pair, (_, branch, key) in sorted(_branch_rows().items()):
        field = branch.model_fields.get(key)
        if _pinned(field.annotation if field is not None else None) is not None:
            continue
        unpinned[pair] = (key, str(field.annotation) if field is not None else None)
    assert not unpinned, (
        f"{len(unpinned)} of {len(rows)} branch positions do not pin their own "
        f"discriminator, so their parent's dispatch cannot be BUILT: {unpinned}"
    )


def test_a_dispatching_union_can_be_handed_a_payload_at_all() -> None:
    """The same fact asked of the RUNTIME rather than of the annotations.

    A ``PydanticUserError`` from ``model_validate`` is a defect in the TYPE: the dispatch
    could not be constructed, so the class refuses every payload including the ones its
    document admits.  A ``ValidationError`` is the union working and is the expected answer
    here -- ``None`` is not an object and no branch admits it.
    """
    from pydantic import PydanticUserError

    bases = claimed("dispatching union bases", _dispatching_bases())
    broken = {}
    for name, base in sorted(_dispatching_bases().items()):
        try:
            base.model_validate(None)  # type: ignore[attr-defined]
        except PydanticUserError as raised:
            broken[name] = str(raised).splitlines()[0]
        except Exception:  # noqa: BLE001 -- a payload-level refusal is the union WORKING
            continue
    assert not broken, (
        f"{len(broken)} of {len(bases)} dispatching unions cannot build their dispatch, so "
        f"they refuse every payload before reading it: {broken}"
    )


def _const_rows() -> dict[tuple[str, str], tuple[Any, str, str]]:
    """``(class, property) -> (model, the one value the record pins, the pointer)``.

    The conjunction and not the node: ``survey.invented_defaults.properties_at`` folds
    every ``allOf`` and every outer statement that reaches the pointer, and
    ``stated_value`` answers ``("const", value)`` only where every node that states one
    states the SAME one -- which is the ``CLAUDE.md`` table's first row, "the node admits
    exactly one, so a default is CORRECT and wanted".  A conjunction reaching two
    disagreeing ``const``s answers ``SEVERAL`` and is not in this population, because
    the pin is then not a reading of the document but a choice between two of them.

    The RECORD is the document of record the compiler wrote beside the class -- the pointer
    on ``__adcp_schema__`` is a pointer into it -- so this asks the same document the class
    was emitted from and cannot drift to another bundle.
    """
    import invented_defaults  # the survey instrument; ROOT/survey is on the path

    records = constructed.records()
    out: dict[tuple[str, str], tuple[Any, str, str]] = {}
    for pair in compared.pairs():
        record = records.get(pair.ref.document)
        if record is None:
            continue
        pointer = pair.ref.pointer.removeprefix("#")
        try:
            properties = invented_defaults.properties_at(record, pointer)
        except Exception:  # noqa: BLE001 -- a pointer this reading cannot walk states no pin
            continue
        for key, nodes in properties.items():
            keyword, value = invented_defaults.stated_value(nodes)
            if keyword != "const":
                continue
            out[(f"{pair.model.__module__}.{getattr(pair.model, '__name__', '?')}", key)] = (
                pair.model,
                value,
                f"{pair.ref.document}{pair.ref.pointer}",
            )
    return out


#: **The one pinned key no FIELD carries, named rather than filtered.**
#: ``extensions/extension-meta.json`` pins ``$schema`` to draft-07's own URI -- it is the
#: meta-schema declaration of an extension FILE, not a property of the subject -- and the
#: emitted class holds no field for it.  A row joining this set means a pin stopped
#: reaching a field, which is the defect above; a row leaving it means the emitter grew a
#: field for ``$schema``, which is also worth a red test.
NOT_A_FIELD = {("adcp.types._schemas.extensions.extension_meta.AdCPExtensionFileSchema", "$schema")}


def test_a_const_the_record_pins_reaches_the_field() -> None:
    """The wider population the 4 broken public words are a corner of: **79 before.**

    A class whose document pins a property to one value and whose field admits nine is
    WIDER than its document at that property -- §2 permits that only as a declared
    widening -- and it also throws away the developer experience the owner's ruling is
    about: a developer instantiating the submitted branch has to name the status the
    document already named.
    """
    rows = claimed("(class, property) pairs the record pins with a const", _const_rows())
    wide = {}
    for pair, (model, value, where) in sorted(_const_rows().items()):
        if pair in NOT_A_FIELD:
            continue
        field = getattr(model, "model_fields", {}).get(pair[1])
        admits = _pinned(field.annotation) if field is not None else None
        if admits == (value,):
            continue
        wide[pair] = (where, value, str(field.annotation) if field is not None else None)
    assert not wide, (
        f"{len(wide)} of {len(rows)} pinned properties reach a field that admits more than "
        f"the one value the record states: {wide}"
    )
    assert NOT_A_FIELD <= set(_const_rows()), (
        "the named exception no longer names a pinned property: re-pin or delete it rather "
        f"than leaving it as a filter nothing matches -- {NOT_A_FIELD - set(_const_rows())}"
    )


def _worked_example() -> tuple[type, type, dict]:
    """``(parent, branch, a payload the document admits)`` for :data:`WORKED_EXAMPLE`.

    The payload is the construction's own witness with nothing removed, so the obligations
    below are put to an instance the DOCUMENT admits rather than to one this file believes
    it admits.  ``value`` takes the pointer without its ``#`` -- the construction keys a
    node by the pointer alone, and ``value(doc, "#")`` raises ``KeyError: '#'``, which is
    the join error that would have emptied this population silently.
    """
    document, pointer = WORKED_EXAMPLE
    payload = constructed.whole().value(document, pointer).value
    parent = branch = None
    for pair in compared.pairs():
        if pair.ref.document != document:
            continue
        if pair.ref.pointer == "#":
            parent = pair.model
        elif pair.ref.pointer == f"#{pointer}":
            branch = pair.model
    if parent is None or branch is None or not isinstance(payload, dict):
        pytest.fail(
            f"{document}{pointer}: no parent/branch pair, or no object witness to prove it on"
        )
    return parent, branch, payload


def test_the_four_obligations_hold_on_control_media_buy_response() -> None:
    """``CLAUDE.md``'s four, proved AT CONSTRUCTION on one real payload.

        1. hand a payload to the PARENT and get the right BRANCH back;
        2. ``isinstance(x, Branch)`` holds;
        3. ``isinstance(x, Parent)`` holds;
        4. the branch is constructible on its own.

    And the fifth thing the pin buys, which is the owner's own reason for wanting it: with
    ``status`` pinned, obligation 4 needs no ``status`` argument at all, because the class
    supplies the value the document states (``PinnedDefault``).  Before the repair this
    test's first line raised ``PydanticUserError``.
    """
    parent, branch, payload = _worked_example()
    held = parent.model_validate(payload)  # type: ignore[attr-defined]
    assert type(held) is branch, (
        f"the parent dispatched to {type(held).__name__} and not to {branch.__name__}"
    )
    assert isinstance(held, branch)
    assert isinstance(held, parent)
    alone = branch(**payload)
    assert isinstance(alone, branch)
    key = parent._BRANCH_DISCRIMINATOR  # type: ignore[attr-defined]
    assert key, f"{parent.__name__} states no dispatch key, so this example proves nothing"
    assert getattr(alone, key) == payload[key]
    # Obligation 4 without the tag: the branch's own default is the value the document pins.
    assert getattr(branch(**{k: v for k, v in payload.items() if k != key}), key) == payload[key]
