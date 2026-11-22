"""``survey/alias_destinations.py`` reads the layers THIS tree has, and says which are gone.

**THE GATE THAT WAS MISSING, and the cost it would have caught.** That instrument answers
"which layer serves this word, confirmed by identity" -- the question two cycles of figures
were produced by hand instead. It named four layers in a literal: ``compat``, ``flat_only``,
``_adapter``, ``_restored``. ``ec18c267f`` deleted ``compat.py`` and ``_restored.py``, two of
its four inputs, so it raised ``ModuleNotFoundError`` and could not run in this worktree at
all -- and **nothing reddened**, because no test imported it.

So this file asserts the two properties a derived reading must have and a listed one cannot:
the layer set is the facade's own declaration rather than a copy of it, and a layer that
stops importing is REPORTED by name rather than crashing the run or being skipped silently.

Shaped like ``test_the_committed_table_is_what_a_fresh_derivation_says``: it RE-DERIVES and
compares the two derivations, never a recorded figure. A count pinned here would go stale on
the next layer and would be the second place the layer set is written down, which is the
defect this is about.
"""

from __future__ import annotations

import importlib

import pytest


@pytest.fixture(scope="module")
def instrument():
    return pytest.importorskip(
        "survey.alias_destinations", reason="the survey package is not on the path"
    )


def test_the_layer_set_is_the_facades_own_declaration(instrument) -> None:
    """``layers()`` is ``codegen.facade.LAYERS`` minus what will not import, in its order.

    Asked against the facade rather than against a list here, so a layer added or deleted
    later moves through both with nothing edited. The ORDER matters as much as the set:
    ``answered_by`` attributes a word to the first layer that holds the object the facade
    returned, and a reordered walk would attribute it to a layer that did not serve it.
    """
    facade = pytest.importorskip("codegen.facade", reason="the generator is not on the path")
    derived = instrument.layers()
    expected = []
    for module, attributes in facade.LAYERS:
        try:
            importlib.import_module(module)
        except Exception:  # noqa: BLE001 - this is the condition under test
            continue
        expected.append((module, attributes))
    assert derived == expected, (
        "alias_destinations.layers() is not the facade's chain: it must be LAYERS minus the "
        "layers that do not import, in LAYERS' own order"
    )
    assert derived, "no layer of the facade's chain imports, so every reading below is vacuous"


def test_a_layer_that_stops_importing_is_named_and_not_skipped(instrument) -> None:
    """A deleted layer is a FINDING with its cause, never a quietly shorter table.

    "The layer is gone" and "the layer holds no word" are different answers and a reader of
    a count cannot tell them apart, so ``missing()`` carries the module and the exception.
    Asserted as a round trip over the facade's own list: every layer of the chain is either
    importable or named in ``missing()``, and nothing is in both.
    """
    facade = pytest.importorskip("codegen.facade", reason="the generator is not on the path")
    held = {module for module, _ in instrument.layers()}
    gone = instrument.missing()
    declared = {module for module, _ in facade.LAYERS}

    assert held | set(gone) == declared, (
        f"the chain declares {sorted(declared)} and this reading accounts for "
        f"{sorted(held | set(gone))}; a layer in neither set is one nobody can see"
    )
    assert not (held & set(gone)), f"a layer cannot be both read and missing: {held & set(gone)}"
    for module, why in gone.items():
        assert why, f"{module} is reported missing with no cause, which is not a finding"


def test_every_table_is_claimed_before_a_figure_is_read_off_it(instrument) -> None:
    """No layer contributes an empty table, so no count below holds vacuously.

    ``tests_emit/nodeset.py``'s rule, applied to this instrument's own inputs: "a derivation
    that selects nothing passes every assertion over it and is indistinguishable from a
    working check". An importable layer advertising no word is a layer that has gone wrong,
    and it would make the attribution counts quietly short.
    """
    tables = instrument.tables()
    assert tables, "no layer advertised a table at all"
    empty = sorted(label for label, words in tables.items() if not words)
    assert not empty, f"these layers advertise an empty table: {empty}"


def test_the_artifact_path_is_defaulted_and_under_test_results(instrument) -> None:
    """The instrument writes without being asked, and not into a scratch directory.

    It wrote only when handed ``--json``, so no run of it left anything a later reader could
    check -- which is why its figures were re-derived by hand each time. ``CLAUDE.md``: "a
    figure with no artifact is not a measurement", and ``/tmp`` is forbidden for one.
    """
    out = instrument.OUT
    assert out.parts[0] == "test-results", f"{out} is not under test-results/"
    assert "tmp" not in out.parts, f"{out} is a scratch path"
