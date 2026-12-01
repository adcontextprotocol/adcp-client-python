"""CLAUDE.md's INSTRUMENT MAP is what a fresh derivation says, and it covers every tool.

**A MAP NOBODY GATES IS A MAP THAT LIES WITHIN A WEEK**, and a stale map is worse than none:
it is read as authoritative and sends a reader to a tool that moved, or hides the one they
need. This repository's own record of that failure mode is the reason the map is generated at
all -- ``survey/__main__.py``: *"a hand-maintained index goes stale on the first new
instrument, which is the failure this file exists to end."*

The map lives in CLAUDE.md because the owner asked for it there, and his reason is what these
clauses enforce: *"make them absolutely available in the Claude MD. So that there is no chance
that you forget that you have scripts that give you this exact information
deterministically."* Four wrong figures reached him that an existing instrument answers
directly; a map that has rotted would have produced a fifth.

**THREE CLAUSES, because there are three ways the map can be wrong and they fail
differently:**

1. the block in CLAUDE.md is not what the generator writes -- somebody edited it by hand, or
   an instrument changed its docstring, its flags or its artifact path and the map was not
   regenerated;
2. an instrument the index lists is in NO group -- the 58th tool was added and nobody said
   which question it answers, so it is absent from the map while appearing in the index;
3. a group names something the index does not list -- a tool was renamed or deleted and the
   grouping still points at it.

Only (1) is a derivation check. (2) and (3) are what keep the one DECLARED part of the
generator -- :data:`survey.instrument_map.GROUPS` -- from rotting, which is the same bargain
``test_the_committed_table_is_what_a_fresh_derivation_says`` makes for the adapter table:
generate what can be derived, declare what cannot, and gate both.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def _writer():
    """The generator, imported the way the index is imported elsewhere in this suite."""
    from survey import instrument_map

    return instrument_map


def _index() -> dict[str, object]:
    from survey.__main__ import instruments

    return instruments()


def test_the_map_in_claude_md_is_what_a_fresh_derivation_says() -> None:
    """The committed block equals the generator's output, byte for byte.

    The failure message is the command that fixes it, because the repair is mechanical and a
    reader who has just been told "the map is stale" should not have to find the writer.
    """
    writer = _writer()
    guide = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    assert writer.BEGIN in guide, (
        "CLAUDE.md carries no generated instrument map at all. Run "
        "`PYTHONPATH=.:src python -m survey instrument_map`."
    )
    assert guide == writer.write(guide, writer.rendered()), (
        "CLAUDE.md's instrument map is not what a fresh derivation says -- an instrument's "
        "docstring, flags or artifact path moved, or the block was edited by hand.\n"
        "Run `PYTHONPATH=.:src python -m survey instrument_map` and commit the result."
    )


@pytest.mark.parametrize("short", sorted(_index()))
def test_every_instrument_is_in_exactly_one_group(short: str) -> None:
    """Every tool the index lists appears once in the map, parametrised so the row NAMES it.

    Parametrised rather than a set comparison for ``test_every_instrument_imports``' reason:
    a failure should say WHICH instrument is unplaced, not that the counts differ.
    """
    groups = [question for question, names in _writer().GROUPS if short in names]
    assert groups, (
        f"`{short}` is listed by `python -m survey` and is in no group of "
        "survey/instrument_map.py's GROUPS, so it is missing from CLAUDE.md's map. Add it "
        "to the question it answers -- a tool nobody can find is a question nobody can "
        "answer deterministically, which is what the map exists to prevent."
    )
    assert len(groups) == 1, f"`{short}` is in {len(groups)} groups: {groups}"


def test_every_grouped_name_is_an_instrument_the_index_lists() -> None:
    """No group points at a tool that has been renamed or deleted."""
    index = set(_index())
    named = {short for _question, names in _writer().GROUPS for short in names}
    gone = sorted(named - index)
    assert not gone, (
        f"survey/instrument_map.py's GROUPS names {len(gone)} tool(s) the index does not "
        f"list: {gone}. They were renamed or deleted; the map would send a reader to "
        "something that is not there."
    )


def test_the_index_is_not_empty() -> None:
    """The parametrisation above is non-empty, so no row of it holds vacuously.

    ``tests_emit/nodeset.py``'s rule, and it is needed here for the same reason: if the index
    stops answering, every parametrised clause above passes by having nothing to range over.
    """
    assert len(_index()) > 1, "the instrument index answered with nothing"
