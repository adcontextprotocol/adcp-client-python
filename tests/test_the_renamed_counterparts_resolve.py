"""Every RENAMED-COUNTERPART row still resolves, and its claimed evidence is still true.

``codegen.facade.RENAMED_COUNTERPARTS`` retargets a vendored word to the core-schema class
that states the same subject under a DIFFERENT spelling -- five rows today, each an enum whose
member set is identical to its target's.

**CLAUDE.md IS EXPLICIT THAT WHAT THIS AREA IS MISSING IS A GATE AND NOT A TABLE**: *"nothing
fails when a `target` stops resolving, when a class we emit has no row, or when the table is
older than the emission it describes -- which is why six days of drift surfaced as a question
instead of a red test."*  A table nobody gates becomes an allowlist: the row survives, the
subject underneath it moves, and the flat word quietly answers with something else.

So this file asks of every row the two things that can rot, and asks them of the LIVE objects
rather than of the table's own text:

1. **the target resolves** -- the module imports and the leaf is there. ``_renamed_counterpart``
   degrades to ``None`` on ``ImportError``/``AttributeError`` by design, so that a tree which
   has not run the compiler still imports; this clause is what makes that silence a RED
   instead of a shrug, and it is the whole reason the degradation is safe;
2. **the evidence is still true** -- a row claiming "member sets IDENTICAL, N of N" is checked
   by comparing the two member sets and their cardinality. A row whose justification has
   stopped holding is worse than a missing row, because the retarget goes on happening.

**AND THE EVIDENCE IS RE-DERIVED, NEVER TRUSTED.**  The ``why`` column names a document and a
member list so a reader can check it by hand; this test checks the part a machine can. What it
deliberately does NOT do is read the adapter table or any other generated artifact: a verdict
whose evidence is the artifact a join generates is the circular verdict CLAUDE.md records as a
deferred failure.
"""

from __future__ import annotations

import enum
import importlib
import pathlib
import re
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

#: The cardinality a row claims, e.g. ``member sets IDENTICAL, 6 of 6``.
CLAIMED = re.compile(r"member sets IDENTICAL, (?P<n>\d+) of (?P<m>\d+)")

#: The module whose words the table retargets.  Named here because a row is only meaningful
#: while the vendored module still binds the word.
VENDORED = "adcp.types.registry"


def _table() -> dict[str, tuple[str, str, str]]:
    from codegen import facade

    return facade.RENAMED_COUNTERPARTS


def _rows() -> list[str]:
    try:
        return sorted(_table())
    except Exception:  # noqa: BLE001 - reported by test_the_table_is_not_empty below
        return []


def test_the_table_is_not_empty() -> None:
    """The parametrisation below is non-empty, so no row of it holds vacuously.

    ``tests_emit/nodeset.py``'s rule. A table that stopped loading would otherwise make every
    clause here pass by having nothing to range over, which is the failure mode this whole
    file exists to prevent, arriving one level up.
    """
    assert _table(), "codegen.facade.RENAMED_COUNTERPARTS answered with nothing"


@pytest.mark.parametrize("word", _rows())
def test_the_target_resolves(word: str) -> None:
    """``<module>.<leaf>`` imports and is a class, so the retarget has something to answer."""
    where, leaf, _why = _table()[word]
    try:
        module = importlib.import_module(where)
    except ImportError as why:  # pragma: no cover - the failure IS the message
        pytest.fail(
            f"RENAMED_COUNTERPARTS[{word!r}] names {where!r}, which does not import: {why!r}.\n"
            "`_renamed_counterpart` degrades to None here, so the flat word silently keeps the "
            "vendored class instead of the schema subject. Fix the row or remove it."
        )
    held = getattr(module, leaf, None)
    assert held is not None, (
        f"RENAMED_COUNTERPARTS[{word!r}] names {where}.{leaf}, which does not exist. The "
        "retarget is silently inert: the flat word keeps the vendored class."
    )
    assert isinstance(held, type), f"{where}.{leaf} is {held!r}, not a class"


@pytest.mark.parametrize("word", _rows())
def test_the_word_is_still_vendored(word: str) -> None:
    """The vendored module still binds the word, so the row is about something live.

    A row for a word ``adcp.types.registry`` no longer declares is dead weight that reads as
    a decision -- and the next regeneration of that module is exactly when it would happen.
    """
    try:
        vendored = importlib.import_module(VENDORED)
    except ImportError as why:  # pragma: no cover
        pytest.fail(f"{VENDORED} does not import: {why!r}")
    assert hasattr(vendored, word), (
        f"RENAMED_COUNTERPARTS has a row for {word!r} and {VENDORED} no longer declares it, so "
        "the row retargets nothing. Remove the row."
    )


@pytest.mark.parametrize("word", _rows())
def test_the_claimed_member_sets_are_still_identical(word: str) -> None:
    """A row claiming "member sets IDENTICAL, N of N" is checked against both classes.

    **This is the clause that keeps the table from rotting into an allowlist.** The retarget is
    safe for a consumer precisely because the accepted set does not move; if a member is added
    to either enum and not the other, the word starts answering with a different accepted set
    and nothing else in this repository would say so.
    """
    where, leaf, why = _table()[word]
    claim = CLAIMED.search(why)
    if claim is None:
        pytest.skip(f"{word} does not claim identical member sets; its evidence is {why[:60]!r}")
    vendored = getattr(importlib.import_module(VENDORED), word)
    target = getattr(importlib.import_module(where), leaf)
    assert issubclass(vendored, enum.Enum), f"{VENDORED}.{word} is not an enum"
    assert issubclass(target, enum.Enum), f"{where}.{leaf} is not an enum"
    ours = {str(member.value) for member in vendored}
    theirs = {str(member.value) for member in target}
    assert ours == theirs, (
        f"{word}: the row claims identical member sets and they are not.\n"
        f"  only {VENDORED}.{word}: {sorted(ours - theirs)}\n"
        f"  only {where}.{leaf}: {sorted(theirs - ours)}\n"
        "The retarget is now a NARROWING or a WIDENING a consumer would feel."
    )
    expected = int(claim["n"])
    assert len(ours) == expected, (
        f"{word}: the row claims {expected} members and both enums carry {len(ours)}. The "
        "evidence is stale even though the sets still agree -- re-measure and correct the row."
    )
