"""A union that DISPATCHES has a base at its own node, and ``isinstance`` holds against it.

``adcp-client-python-lfir``.  Bundle 3.2 states ``discriminator`` beside a
``oneOf``/``anyOf`` at 81 nodes.  56 had a class of ours at the node and **25 did not**,
while the branches of all 25 were emitted -- so upstream's own word ``Refine`` named
nothing, ``isinstance(x, Refine)`` could not hold, and the dispatch the document asks for
had no home.  One statement rendered two ways in one bundle.

**THE PREDICATE THAT SPLIT THEM, measured over a full compile before it was touched**:
``union.lower``'s dispatch, ``node.position is Position.ROOT or
composes_its_siblings(node)``.  ROOT accounted for 40 of the 56 and the sibling screen for
the other 16; **both were false at all 25**.  And the 25 and 40 of the 56 state the SAME
declaration -- ``{oneOf}`` or ``{oneOf, type}`` -- so the two populations differed by
POSITION alone and by nothing their documents say.  The third disjunct is
``union.dispatches``.

**THE POPULATION IS DERIVED AND THE POINTERS ARE NOT WRITTEN DOWN.**  A test naming
today's 25 passes forever once they are fixed and says nothing about the 26th, which is the
drift this file exists to refuse.  So the readings are imported from
``survey/discriminated_without_base.py`` -- the instrument the ticket was raised with --
and the survey is the one derivation both it and this gate range over.

**AND THE WIDER POPULATION IS THE SUBJECT, not the 81.**  §4 derives the dispatch from the
BRANCHES and §6's own row says the keyword "CONFIRMS a dispatch key the branches already
state -- it does not establish one".  Measured: 40 nodes derive a dispatch and only 24 of
them write the keyword down, so a gate reading the keyword would leave 16 nodes dispatching
with no base and would be wrong about its own subject.  :func:`test_every_dispatching_union_has_a_base`
ranges over the 40.

**ONE SITE IS EXEMPT, NAMED, AND THE EXEMPTION MAY ONLY SHRINK.**
``core/requirements/catalog-field-binding.json#/oneOf/2/properties/per_item_bindings/items``
states both branches as bare LOCAL ``$ref``s, and the derivation's resolver refuses a local
pointer by design -- ``mod.target``'s own message is "a pointer into this document, which is
not a binding at all -- the walk resolves one through compiler.local_reference and never
through a binder".  The EMISSION path resolves it (``_inherited`` -> ``compiler.lower_node``,
which has a local arm); only the pure predicate does not, and routing the predicate through
``local_reference`` would DECLARE a symbol as a side effect of being asked.  So it is one
named row with its blocking fact, asserted to be exactly itself, and a second one is red.
"""

from __future__ import annotations

import sys
from pathlib import Path

import constructed
import fresh
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "survey"))

import discriminated_without_base as survey  # noqa: E402

from adcp.types._base import BranchDispatchMixin  # noqa: E402

#: The one node :func:`survey.dispatching_sites` cannot reach, with the fact that blocks
#: it.  **A LIST OF ONE THAT MAY ONLY SHRINK**, which is this repo's own rule for a
#: ratcheting allowlist: the tests below assert the exemption is exactly this set, so a
#: second site cannot join it and fixing this one makes the assertion fail until the row
#: is deleted.
LOCAL_REF_BRANCHES: frozenset[tuple[str, str]] = frozenset(
    {
        (
            "core/requirements/catalog-field-binding.json",
            "#/oneOf/2/properties/per_item_bindings/items",
        )
    }
)


@pytest.fixture(scope="module")
def surface():
    """The survey's three readings, taken once.

    ``stamped()`` walks every module of the emitted tree and ``dispatching_sites()``
    compiles the bundle, so three tests asking separately would pay for both three times
    and -- worse -- would report three readings of one number.
    """
    fresh.graded() if hasattr(fresh, "graded") else None
    return {
        "keyword": survey.keyword_sites(),
        "dispatching": survey.dispatching_sites(),
        "stamped": survey.stamped(),
    }


def test_the_population_is_not_empty(surface) -> None:
    """Asserted FIRST, because every clause below passes over an empty set.

    A predicate that cannot match its own subject reports ABSENCE, which reads as a
    finished answer -- the vacuity ``union.py``'s own ``_PURE_VALUE_SET`` comment measures
    and the hazard ``test_no_positional_name_is_public.py`` is built around.
    """
    assert len(surface["keyword"]) >= 81, (
        f"the bundle states `discriminator` beside a combinator at "
        f"{len(surface['keyword'])} nodes; the reading that raised this ticket found 81, "
        "so a drop means the walk stopped reaching nodes rather than that the bundle changed"
    )
    assert len(surface["dispatching"]) >= 40, (
        f"only {len(surface['dispatching'])} unions derive a dispatch key; 40 did when "
        "`union.dispatches` was written, and this gate says nothing about a population it "
        "cannot see"
    )


def test_every_node_stating_a_discriminator_has_a_class(surface) -> None:
    """The ticket's own question: 81 / 56 / 25 -> 81 / 80 / 1, and the 1 is named.

    Red on the 26th as much as on the 25th, because the population is the bundle walk and
    not a list: a document the next bundle adds joins it by existing.
    """
    missing = {
        (document, pointer)
        for document, pointer, _key in surface["keyword"]
        if (document, pointer) not in surface["stamped"]
    }
    assert missing <= LOCAL_REF_BRANCHES, (
        "node(s) state a dispatch key and our tree declares no class at the node:\n"
        + "\n".join(f"  {document}{pointer}" for document, pointer in sorted(missing - LOCAL_REF_BRANCHES))
        + "\n\nThe document NAMES the property that decides, the branches are emitted, and "
        "nothing answers `isinstance` for the union. `union.lower`'s dispatch is the one "
        "predicate that decides this -- ROOT, `composes_its_siblings`, or `dispatches` -- "
        "and a node reaching none of the three falls to `nested()` and gets `A | B`."
    )


def test_the_local_ref_exemption_is_exactly_one_node_and_still_blocked(surface) -> None:
    """The exemption SHRINKS or the test fails -- it can never silently grow.

    An allowlist that is allowed to grow is not a ratchet. If this fails because the site
    now has a class, delete the row: that is the success condition.
    """
    missing = {
        (document, pointer)
        for document, pointer, _key in surface["keyword"]
        if (document, pointer) not in surface["stamped"]
    }
    assert missing == LOCAL_REF_BRANCHES, (
        f"LOCAL_REF_BRANCHES names {sorted(LOCAL_REF_BRANCHES)} and the measurement says "
        f"{sorted(missing)}. A row whose node now has a class is stale and must be "
        "deleted; the list may only shrink."
    )


def test_every_dispatching_union_has_a_base(surface) -> None:
    """THE WIDER AND REAL SUBJECT: a derived dispatch, keyword or not, has a class.

    This is the clause that cannot be satisfied by reading ``discriminator``. 16 of the 40
    nodes it ranges over write no keyword at all -- ``core/forecast-point-dimensions.json``
    at ``#/items``, ``protocol/get-principal-response.json`` at ``#/properties/result``,
    five ``supported`` sites of ``get-adcp-capabilities-response.json`` and nine more -- and
    §4's derivation makes them the same subject as the 24 that do.
    """
    missing = sorted(site for site in surface["dispatching"] if site not in surface["stamped"])
    assert not missing, (
        "union(s) derive a dispatch key and have no class at the node:\n"
        + "\n".join(f"  {document}{pointer}" for document, pointer in missing)
        + "\n\n`_BRANCH_DISCRIMINATOR` is written on the BASE and "
        "`_base.BranchDispatchMixin._branch_adapter` reads it, so a dispatching union with "
        "no base has a derived fact with nowhere to go."
    )


def test_each_base_carries_the_dispatch_and_its_branches(surface) -> None:
    """A class at the node is not enough: it must BE the union's base.

    Three facts, and the first two are what make the third mean anything: the class mixes
    in ``BranchDispatchMixin``, it declares ``_branch_models``, and every branch model is a
    subclass of it -- which is what ``isinstance(payload, Base)`` rests on.
    """
    import importlib

    checked = 0
    for document, pointer in sorted(surface["dispatching"]):
        symbols = surface["stamped"].get((document, pointer))
        if not symbols:
            continue  # named by the clause above; not re-reported here
        module_path, symbol = _locate(document, pointer, symbols, surface)
        base = getattr(importlib.import_module(module_path), symbol)
        assert issubclass(base, BranchDispatchMixin), f"{symbol} at {document}{pointer}"
        branches = base._branch_models
        assert branches, f"{symbol} at {document}{pointer} declares no `_branch_models`"
        for branch in branches:
            assert issubclass(branch, base), (
                f"{branch.__name__} is a branch of {symbol} and does not subclass it, so "
                f"`isinstance(payload, {symbol})` is false for a payload of that branch"
            )
        checked += 1
    assert checked >= 40, f"only {checked} bases were reachable to grade"


def test_isinstance_holds_with_a_witness_the_document_admits(surface) -> None:
    """THE THING A CONSUMER ACTUALLY DOES, over every node of the population.

    A base class nothing can be recognised as is not the fix, so the witness is BUILT from
    the document by ``codegen.verify.witness.Construction`` -- the compiler's own builder,
    shared through ``tests_emit/constructed.py`` so this file holds no hand-written payload
    and cannot grade one the document refuses.

    Where the construction has no value for a node the node is SKIPPED and counted, and the
    count is asserted: a skip is how this clause would come to pass over the population it
    is about.
    """
    import importlib

    built = constructed.whole()
    held = []
    skipped = []
    for document, pointer in sorted(surface["dispatching"]):
        symbols = surface["stamped"].get((document, pointer))
        if not symbols:
            continue
        witness = built.value(document, pointer.lstrip("#"))
        value = getattr(witness, "value", witness)
        if not isinstance(value, dict):
            skipped.append((document, pointer, type(value).__name__))
            continue
        module_path, symbol = _locate(document, pointer, symbols, surface)
        base = getattr(importlib.import_module(module_path), symbol)
        instance = base.model_validate(value)
        assert isinstance(instance, base), (
            f"{symbol}.model_validate of a witness the document admits returned a "
            f"{type(instance).__name__}, which is not an instance of the base"
        )
        assert type(instance) in set(base._branch_models), (
            f"{symbol} resolved a witness to {type(instance).__name__}, which is not one "
            "of its branches -- the payload reached the base and no branch claimed it"
        )
        held.append((document, pointer))
    assert len(held) >= 30, (
        f"only {len(held)} of {len(surface['dispatching'])} dispatching nodes were graded "
        f"with a witness; {len(skipped)} had no object witness: {skipped[:8]}"
    )


def _locate(document, pointer, symbols, surface):
    """``(module path, symbol)`` for the class our tree declares at this node.

    A node may carry several symbols -- an alias beside the class -- so the one taken is the
    one whose name the module DEFINES, and the module is derived from the document path the
    same way the mirror derives it.
    """
    import importlib

    stem = document[: -len(".json")].replace("-", "_").replace("/", ".")
    module_path = f"adcp.types._schemas.{stem}"
    module = importlib.import_module(module_path)
    own = [
        name
        for name in symbols
        if getattr(getattr(module, name, None), "__module__", None) == module_path
    ]
    return module_path, (own or sorted(symbols))[0]
