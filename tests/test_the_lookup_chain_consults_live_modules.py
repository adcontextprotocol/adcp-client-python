"""Every module the flat surface's lookup chain consults EXISTS.

**THE GATE THAT WAS MISSING, AND THE COST OF ITS ABSENCE IS MEASURED.**
``src/adcp/types/_restored.py`` was deleted at ``ea2a58cf1``.  The generator's own layer
list dropped the row; the chain did not, because the chain was 229 lines inside
``codegen/facade.py``'s ``TEMPLATE`` -- a triple-quoted string no checker, no linter and no
import could reach.  It went on consulting a module that does not exist for **sixteen
days**, and nothing anywhere reddened.

**NOTHING REDDENED BECAUSE ABSENCE DOES NOT RAISE, WHICH IS DELIBERATE AND IS EXACTLY WHAT
NEEDS A TEST.**  ``adcp.types._lookup.layer`` answers a ``ModuleNotFoundError`` for a
layer's own name with an EMPTY STAND-IN, so a tree that has emitted its classes and not yet
run ``survey/adapter_surface.py`` still imports and the degradation is "one fewer consult".
That is the right behaviour and it is unobservable from outside: the dead consult's only
symptoms were ``__file__ is None`` and a ``STATED`` of ``{}``, so
``if name in restored.STATED`` could never fire and the word the layer existed to serve
resolved from a layer below.  A count cannot see it, an import cannot see it, and the public
surface answers 4,616 of 4,616 either way.

So the gate is the one measurement that CAN see it: **ask each consulted module to import,
in a tree that has run its generators.**  Three lines, and it would have failed the day the
module was deleted.

**AND THE POPULATION IS DERIVED FROM THE CHAIN, WHICH IS THE WHOLE POINT** -- a gate that
restated the list would be a second place to go stale, and two disagreeing statements of one
list is the defect, not the symptom.  ``consulted()`` is built from the constants the chain's
own code reads, and :func:`test_the_declaration_names_every_module_the_chain_imports` is what
says that declaration is COMPLETE: it reads the chain's AST and finds every module handed to
``importlib.import_module``, so a consult added without a row fails here rather than being
covered by nothing.
"""

from __future__ import annotations

import importlib

import pytest

from adcp.types import _lookup

#: The modules a layer is reached FROM rather than reached AS.  The chain imports the facade
#: to read the four literals the generator writes into it, which is not a consult: it is the
#: package this module is a leaf of.  Named here because the AST clause below cannot tell the
#: two apart and would otherwise report the facade as an undeclared consult.
NOT_A_LAYER = frozenset({_lookup.PACKAGE, "adcp"})


def test_every_module_the_chain_consults_imports() -> None:
    """THE GATE. Each module ``adcp.types._lookup.consulted()`` names is importable.

    A failure here is one of exactly two things and the message says which to look for: a
    layer that was deleted and whose row survived (``_restored``, sixteen days), or a layer
    whose generator has not been run in this tree.  The second is a setup problem and the
    first is the defect this file exists for; both are worth a red, because the chain cannot
    tell them apart either and silently treats both as "one fewer consult".
    """
    dead = {}
    for module in _lookup.consulted():
        try:
            importlib.import_module(module)
        except ModuleNotFoundError as missing:
            dead[module] = str(missing)
    assert not dead, (
        f"{len(dead)} of the {len(_lookup.consulted())} modules the lookup chain consults "
        f"cannot be imported: {dead}. A consult of a module that is not there does NOT "
        "raise -- `_lookup.layer` answers it with an empty stand-in -- so the row costs one "
        "import and a miss on every lookup that reaches it and changes no answer. Either "
        "the module was deleted and its row in `_lookup.CONSULTED` was not, or a generator "
        "that writes it has not been run in this tree."
    )


def test_the_declaration_names_every_module_the_chain_imports() -> None:
    """``consulted()`` is COMPLETE: it names every module the chain's code imports by name.

    Read from the chain's own AST, which is the only reading that cannot agree with the
    declaration by construction.  Without this clause the gate above could be made to pass by
    shortening the declaration, which is the same edit that hid ``_restored``: one list
    stated twice, and only the statement nobody checked was the one being consulted.

    The deriver is ``survey/lookup_chain.py``'s, so there is one implementation of "what does
    this file import" rather than two that can disagree -- which is the rule this clause is
    about, applied to the clause itself.
    """
    chain = pytest.importorskip(
        "survey.lookup_chain", reason="the instrument is not on the path"
    )
    path = chain.REPO / "src" / "adcp" / "types" / "_lookup.py"
    resolved, dynamic = chain.consulted(path)
    declaration = set(_lookup.consulted())
    missing = [
        module for module in resolved if module not in declaration and module not in NOT_A_LAYER
    ]
    assert not missing, (
        f"the chain imports {missing} and `_lookup.consulted()` does not name them, so "
        f"{test_every_module_the_chain_consults_imports.__name__} does not range over them. "
        "Add the module to the constant the chain reads it from -- not to this test, and not "
        "to a second list."
    )
    assert dynamic, (
        "the AST clause resolved every import_module argument in the chain, which means the "
        "layer walk is no longer a loop over `CONSULTED`. Re-read this file's reasoning "
        "before relaxing it: the declaration is the population precisely because the walk is "
        "data-driven."
    )


def test_the_population_is_the_layers_and_is_not_empty() -> None:
    """The gate above cannot pass vacuously, and what it ranges over is named.

    ``consulted()`` is a derivation, so it can go empty -- and an empty population passes
    every assertion in this file for free.  The layer modules are asserted PRESENT by name
    because they are what the chain is: a declaration that lost all four rows would otherwise
    read as a clean run.
    """
    population = set(_lookup.consulted())
    assert population, "`_lookup.consulted()` is empty, so the gate ranges over nothing"
    for which in _lookup.CONSULTED:
        assert which.module in population, (
            f"{which.module} is a layer the chain walks and `consulted()` does not name it, "
            "so nothing asserts it imports"
        )
    assert {_lookup.SDK_SURFACE, _lookup.SDK_SOURCE, _lookup.SURFACE} <= population, population


def test_a_shim_can_stand_in_for_its_own_layer() -> None:
    """Every layer tolerates its OWN absence, which is what makes the stand-in reachable.

    ``absent`` is the set of module names whose ``ModuleNotFoundError`` ``layer()`` may answer
    with a shim, and it is deliberately not simply ``(module,)``: the flat layer also
    tolerates its parent package, because a tree that has not run the compiler is missing the
    directory and not only the file.  What it may never OMIT is the layer's own name -- a row
    that did would raise on exactly the absence the shim exists for, turning "one fewer
    consult" back into "`adcp.types` raises", which is the outage measured on 2026-11-22 at
    4,270 advertised words and none resolving.
    """
    for which in _lookup.CONSULTED:
        assert which.module in which.absent, (
            f"{which.module} does not tolerate its own absence, so `layer()` re-raises for "
            "the one case its stand-in is written for"
        )
