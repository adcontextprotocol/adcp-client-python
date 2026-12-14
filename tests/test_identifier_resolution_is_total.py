"""The resolution table is TOTAL over the advertised surface, and every row is the truth.

**WHAT THIS GATES.**  ``survey/identifier-resolution.tsv`` is THE RESOLUTION
(``.drafts/design-one-identifier-resolution.md``): one row per public
``(namespace, identifier)`` over the compat namespaces, one ``(module, attribute)`` value,
the claims that competed and the verdict that fired.  The design's §4 is explicit that a
COUNT is not a gate -- CLAUDE.md's measured record is ``BOUND`` 8,203 -> 8,203 across a
real break -- so every clause below is per row, by name, by object IDENTITY or by verdict
TRANSITION, and never a total.

**FOUR CLAUSES, because the table can be wrong four ways and they fail differently:**

1. an identifier a live ``__all__`` advertises has NO row -- the table is not total, and a
   writer rendering from it would silently drop a public word (the measured
   2026-12-13 shape: 31 ``AuthorizedAgents<N>`` words left ``adcp.types.__all__`` with
   nothing reporting it);
2. an identifier has TWO rows -- two deciders again, which is the disease the table ends;
3. a row's ``(module, attribute)`` is not the object the surface serves -- asked with
   ``is`` per row (a bijection by identity, not ``len()``), which subsumes "0 of
   ``__all__`` raise" and strengthens it to "and each delivers the decided object";
4. the committed table is not what a fresh derivation says -- reported as TRANSITIONS
   (which row arrived, left, changed verdict, moved its object), plus the staleness key:
   the emitted-tree digest the table was decided against must be the committed tree's.

The ratchet shape follows ``tests/test_the_facade_does_not_shadow_an_emitted_class.py``:
a carried record that may only move by a deliberate re-resolution, with every move named.
Here the carried record is the committed artifact itself, so a repair that lands (a title
patch discharging an ``OWED-WINS-EMITTED-YIELDS`` row) must re-run
``python -m survey resolution --write`` in the same change -- the failure message of
clause 4 says exactly that.
"""

from __future__ import annotations

import importlib
import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

TABLE = REPO / "survey" / "identifier-resolution.tsv"


def _resolution():
    from survey import resolution

    return resolution


@pytest.fixture(scope="module")
def committed():
    """The committed table, parsed by its own instrument's reader."""
    return _resolution().parse(TABLE.read_text())


@pytest.fixture(scope="module")
def fresh():
    """A fresh derivation from the claim sources and the live surface. Derived once."""
    return _resolution().derive()


def test_every_advertised_identifier_has_exactly_one_row(committed) -> None:
    """Clause 1: the table is total over every live ``__all__`` it governs.

    Both directions, by name: an advertised word with no row is a decision nobody made,
    and a row for a word no longer advertised is a decision describing nothing.
    """
    survey = _resolution()
    keys = {(row.namespace, row.identifier) for row in committed.rows}
    missing: list[str] = []
    extra_candidates = dict.fromkeys(keys)
    for namespace in survey.NAMESPACES:
        advertised = set(importlib.import_module(namespace).__all__)
        for word in sorted(advertised):
            if (namespace, word) not in keys:
                missing.append(f"{namespace}.{word}")
            else:
                extra_candidates.pop((namespace, word), None)
    extra = sorted(f"{ns}.{word}" for ns, word in extra_candidates)

    assert not missing and not extra, (
        f"{len(missing)} advertised identifier(s) have no resolution row and "
        f"{len(extra)} row(s) describe nothing advertised. A writer rendering from this "
        f"table would drop or invent a public word silently. "
        f"missing: {missing[:20]}; extra: {extra[:20]}. "
        "Re-run `python -m survey resolution --write` in the change that moved the surface."
    )


def test_no_identifier_has_two_rows(committed) -> None:
    """Clause 2: one key, one row -- a duplicate is a second decider."""
    seen: set[tuple[str, str]] = set()
    doubled: list[str] = []
    for row in committed.rows:
        if row.key() in seen:
            doubled.append(f"{row.namespace}.{row.identifier}")
        seen.add(row.key())

    assert not doubled, (
        f"{len(doubled)} identifier(s) carry two rows, so two answers exist for one "
        f"public word -- exactly the disease the resolution exists to end: {doubled[:20]}"
    )


def test_each_row_delivers_the_decided_object(committed) -> None:
    """Clause 3: per-row identity -- ``namespace.identifier`` IS ``module.attribute``.

    ``is``, never ``==`` and never a count: the 2026-11-23 measured failure is a surface
    that kept its totals while a word raised.  A row whose target module no longer binds
    the attribute fails here with the row named, which is the committed-artifact
    staleness CLAUDE.md records as the ``VerifyBrandClaimsResponse`` deferred failure.
    """
    broken: list[str] = []
    for row in committed.rows:
        try:
            served = getattr(importlib.import_module(row.namespace), row.identifier)
        except Exception as error:  # noqa: BLE001 - the row must name the raiser
            broken.append(f"{row.namespace}.{row.identifier} RAISES {type(error).__name__}")
            continue
        try:
            decided = getattr(importlib.import_module(row.module), row.attribute)
        except Exception as error:  # noqa: BLE001
            broken.append(
                f"{row.namespace}.{row.identifier} -> {row.module}.{row.attribute} "
                f"UNRESOLVABLE {type(error).__name__}"
            )
            continue
        if served is not decided:
            broken.append(
                f"{row.namespace}.{row.identifier} serves "
                f"{getattr(served, '__name__', type(served).__name__)} and the row decided "
                f"{row.module}.{row.attribute}"
            )

    assert not broken, (
        f"{len(broken)} row(s) do not deliver the decided object, so the table and the "
        f"surface disagree per row (the bijection is broken by identity, whatever the "
        f"totals say): {broken[:20]}"
    )


def test_the_table_is_what_a_fresh_derivation_says(committed, fresh) -> None:
    """Clause 4: drift is reported as TRANSITIONS, row by row, never as totals.

    A verdict that moves (``UNCONTESTED -> OWED-WINS-EMITTED-YIELDS``) is a new contest;
    a row that leaves is a repair that landed and must be re-recorded; a value that moves
    is a public word changing meaning.  Each is named, because three totals moving by one
    hid exactly such a pair in the adapter table's own history.
    """
    moved = _resolution().transitions(committed, fresh)
    drifted = {kind: entries for kind, entries in moved.items() if entries}

    assert not drifted, (
        "the committed resolution table is not what this tree derives -- the decision "
        "moved without a re-resolution. Transitions, by name: "
        + "; ".join(
            f"{kind}({len(entries)}): " + ", ".join(e.replace("\t", " ") for e in entries[:10])
            for kind, entries in drifted.items()
        )
        + ". If the surface change is intended, re-run "
        "`python -m survey resolution --write` in the same change and review the diff "
        "as verdict transitions, not totals."
    )


def test_the_table_was_decided_against_this_tree(committed) -> None:
    """The staleness key: the table names the emission digest it was decided against.

    This is the gate CLAUDE.md says was genuinely missing -- nothing failed when a table
    was older than the emission it described (six days of drift surfaced as a question
    instead of a red test).
    """
    recorded = committed.meta.get("emitted-tree-digest", "")
    current = f"sha256:{_resolution().tree_digest()}"

    assert recorded == current, (
        f"the committed table was decided against {recorded or '(no digest recorded)'} "
        f"and the committed tree is {current} -- the emission moved without a "
        "re-resolution. Re-run `python -m survey resolution --write`."
    )
