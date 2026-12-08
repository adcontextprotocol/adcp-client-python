"""THE COLLECTION RAN AGAINST ONE UPSTREAM, AND NOTHING SAID SO.

Every generated compatibility artefact of this repository was collected against upstream
`adcp` 9.6.1 (`4ed0bce87`), and the machinery the repository now SHIPS is upstream 10.2.1
(merged at `5c78857d8`). A word 10.2.1 uses and 9.6.1 never had was therefore never in the
collection's population -- so nothing downstream could bind it, not because a key failed but
because the ask was never made. **Measured on `claude/integrate-33`: of the 912 reds reading
"cannot import name X from Y", 12 (1%) had a row in `survey/adapter-surface-9.6.1.tsv` at the
module the import names.** 851 of the rest were `Implementation` absent from
`adcp.types.capabilities`, whose own `__adcp_restates_upstream__` marker said `"adcp 9.6.1"`.

**AND NOTHING COULD HAVE FAILED, which is the gap this file closes.** The `BOUND`-count gate
reads one table and a count cannot see a population it never ranged over: both halves of
`adcp.types.capabilities` were internally consistent -- 66 names, 66 bound, 0 refused --
against a name set two releases old. `CLAUDE.md` names the only gate that catches this
("does any live `__all__` name a word that RAISES"), and it was never taken.

## Two tables, and the versions MUST differ

The second key is a second COLLECTION, not a merged dump, and the two tables are kept apart
for two reasons stated at `survey/adapter_surface.SECOND_KEY_RULE`: a table has to stay
diffable against its own history for `--transitions` to mean anything, and the two keys do
not need the same transport (9.6.1 pins AdCP 3.2.7 and needs `Join.repin`'s hop; 10.2.1 pins
3.3.0, which is the bundle this tree emits, so there is nothing to transport).

**THE VERSION LABEL IS THE FIRST THING TO GATE, because it was wrong on the first run.**
`structural_signature.dump` resolved the version from `importlib.metadata.version("adcp")` --
the version of the DISTRIBUTION INSTALLED IN THE ENVIRONMENT -- while the tree being dumped
arrived on `PYTHONPATH` ahead of it. The 9.6.1 collection recorded `9.6.1` because the shared
venv's editable metadata happened to say so, and the first 10.2.1 collection recorded `9.6.1`
too: same label, 12,667 declarations against 11,350, and every row of a join over it a claim
about the wrong release. `--version` is the repair and clause 1 is what keeps it.

## A subject conflict is REPORTED, never resolved by precedence

*"Account is the account that the buy is for, and request/response about it is separate
thing"* (the owner, 2026-12-08) -- uniqueness of a WORD is not identity of a SUBJECT. Where
both releases bind one word to DIFFERENT classes of ours, `CLAUDE.md`'s four-shape table
applies and picking a winner silently is the failure it forbids. So the union keeps the
primary (the binding a consumer has today, which is not a new decision) and the row is
reported. Clause 4 is a RATCHET over that count, computed from the two committed tables and
not from a run's artefact: 26 distinct words over 67 pairs, and it may only fall.
"""

from __future__ import annotations

import ast
import csv
import importlib
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: The primary collection: the release installed consumers have, whose bindings already ship.
PRIMARY = ROOT / "survey" / "adapter-surface-9.6.1.tsv"

#: The second collection: the release whose machinery this repository ships.
SECOND = ROOT / "survey" / "adapter-surface-10.2.1.tsv"

#: `survey/adapter_surface.main`'s own first header line, which is where a table records
#: WHICH upstream it is a collection against.
HEADER = re.compile(r"^#\s*survey/adapter_surface\.py over upstream adcp (?P<version>\S+)\s*$")

#: The bound kinds, `tests_emit/test_the_adapter_table_is_not_stale.BOUND_VERDICTS`' own pair.
#: `BOUND-WITHOUT-A-KEY` binds and is checked for resolution like `BOUND` -- more eagerly if
#: anything, since nothing corroborates it.
BOUND_VERDICTS = ("BOUND", "BOUND-WITHOUT-A-KEY")

#: **PAIRS BOTH RELEASES BIND TO DIFFERENT CLASSES OF OURS. 67, over 26 distinct words.**
#: A RATCHET: it may only fall. Each is the owner's ruling and not this join's, so a rise
#: means a regeneration manufactured one -- which is what the `word-unique`/`Agent` row
#: already filed on this branch is an instance of.
SUBJECT_CONFLICTS = 67

#: Distinct WORDS among those pairs, carried beside the pair count because one word reaching
#: several modules is one decision and four rows. A ratchet for the same reason.
CONFLICTING_WORDS = 26

#: **THE WORDS THE SECOND COLLECTION EXISTS FOR, each with the red count it closed.** Named
#: rather than derived: these are the measurement that justified the second key, so a
#: regeneration that stops serving one of them must say so by name and not by a count moving.
OWED_BY_NAME = {
    ("adcp.types.capabilities", "Implementation"): "851 reds; the module restated 9.6.1's 66",
    ("adcp.types.capabilities", "Sdk"): "42 reds at get_adcp_capabilities_response",
}


#: The writer's own stamp on every module it writes, and therefore the surface's own
#: statement of WHICH COLLECTIONS it was written from: ``"adcp 9.6.1 + 10.2.1"`` after a
#: union run, ``"adcp 9.6.1"`` before one.
MARKER = re.compile(r'__adcp_restates_upstream__\s*=\s*"adcp (?P<versions>[^"]+)"')

#: A module the writer always writes, read for :func:`_surface_was_written_from` below.
STAMPED = ROOT / "src" / "adcp" / "types" / "capabilities.py"


def _surface_was_written_from() -> str:
    """Which collections the CHECKED-IN surface was written from, off the writer's stamp.

    **THE TWO CLAUSES BELOW GRADE A GENERATED ARTEFACT, AND THIS IS HOW THEY SAY SO.**  No
    generated byte under ``src/adcp/types/`` enters a merge -- the integrator re-derives every
    one of them once, which is why eleven lanes merged with zero conflicts -- so between a
    lane's commit and that regeneration the checked-in surface is the PREVIOUS run's.  A
    clause that failed in that window would be red for a reason nobody can fix in the lane,
    and a clause that passed anyway would not be grading anything.

    So the precondition is read off the artefact itself rather than assumed, and a surface
    older than the union SKIPS with the command that re-derives it.  The alternative --
    pinning a figure measured against a tree the repository does not hold -- is the circular
    verdict ``CLAUDE.md`` records, one layer up.
    """
    if not STAMPED.exists():
        return ""
    hit = MARKER.search(STAMPED.read_text())
    return hit.group("versions") if hit else ""


def _needs_the_union_surface() -> None:
    """Skip where the checked-in surface predates the union, naming how to re-derive it."""
    written_from = _surface_was_written_from()
    if "+" not in written_from:
        pytest.skip(
            f"{STAMPED.relative_to(ROOT)} says it restates 'adcp {written_from or '?'}', so "
            "the checked-in surface predates the union and these clauses would grade the "
            "previous run.  Re-derive it: docs/adapter-surface-pipeline.md, phase 4, which "
            "is the join with --union-table survey/adapter-surface-10.2.1.tsv --write"
        )


def rows_of(table: pathlib.Path) -> list[dict[str, str]]:
    lines = [ln for ln in table.read_text().splitlines() if not ln.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def version_of(table: pathlib.Path) -> str:
    """The release a table is a collection against, off its own header line."""
    for line in table.read_text().splitlines():
        if (hit := HEADER.match(line)) is not None:
            return hit.group("version")
        if not line.startswith("#"):
            break
    return ""


def targets_of(raw: str | None) -> list[str]:
    """The targets a row names. A list literal, PARSED -- never split on a dot.

    `test_the_adapter_table_is_not_stale`'s own warning, and it is worth repeating here
    because the two failures are the same number: taking the last dotted segment of the
    bracketed string reported 684 of 684 targets dead where the real figure was 2.
    """
    text = (raw or "").strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            return [str(x) for x in ast.literal_eval(text)]
        except (ValueError, SyntaxError):
            return []
    return [text]


def bound_targets(table: pathlib.Path) -> dict[tuple[str, str], list[str]]:
    """Every pair the table BINDS, against the targets it binds them to."""
    return {
        (row.get("module", ""), row.get("name", "")): targets_of(row.get("target"))
        for row in rows_of(table)
        if row.get("verdict") in BOUND_VERDICTS
    }


def _resolves(qualified: str) -> str:
    """Empty when the target imports, otherwise why it does not."""
    module, _, leaf = qualified.rpartition(".")
    if not module:
        return "no module part"
    try:
        found = importlib.import_module(module)
    except Exception as exc:  # noqa: BLE001 -- any import failure is the finding
        return type(exc).__name__
    return "" if hasattr(found, leaf) else "module has no attribute"


def test_there_are_two_collections_and_they_name_different_releases() -> None:
    """Clause 1. Two tables, each saying which upstream it ranged over, and not the same one.

    **THIS IS THE MISLABEL CLAUSE.** Two collections claiming one version is exactly what the
    first 10.2.1 dump did, and the figures it produced were plausible -- 12,667 declarations
    is a bigger number than 11,350 and nothing about it looked wrong. The label is the only
    thing that says a collection is a collection against something.
    """
    missing = [str(t.relative_to(ROOT)) for t in (PRIMARY, SECOND) if not t.exists()]
    assert not missing, (
        f"the second key needs both collections and {missing} is absent. "
        "docs/adapter-surface-pipeline.md names the phases; the second collection's phase 1 "
        "reads upstream 10.2.1 out of this repository's own history at 5c78857d8^2 and needs "
        "no wheel."
    )
    labels = {t: version_of(t) for t in (PRIMARY, SECOND)}
    unlabelled = [str(t.relative_to(ROOT)) for t, v in labels.items() if not v]
    assert not unlabelled, (
        f"{unlabelled} carries no 'over upstream adcp <version>' header, so nothing says "
        "which release it is a collection against. Re-join with survey/adapter_surface.py "
        "rather than editing the file."
    )
    assert len(set(labels.values())) == 2, (
        "both tables claim upstream "
        f"{next(iter(set(labels.values())))}, which is the MISLABEL "
        "structural_signature.py's --version exists to stop: the dump's version came from "
        "importlib.metadata (the INSTALLED distribution) while the tree being dumped was on "
        "PYTHONPATH. Pass --version, derived from the revision: "
        "git show <rev>:pyproject.toml | sed -n 's/^version = \"\\(.*\\)\"/\\1/p'"
    )


def test_the_shipped_surface_advertises_no_word_that_raises() -> None:
    """Clause 2. **THE GATE `CLAUDE.md` SAYS WAS MISSING, and it is one measurement.**

    *"A VERDICT WHOSE EVIDENCE IS THE GENERATED ARTEFACT SURVIVES UNTIL THE NEXT
    REGENERATION"*, and *"the gate is: does any live `__all__` name a word that raises"* --
    because a re-emission held `BOUND` at 8,203 before and 8,203 after and shipped a public
    word that raised. A count is a sum; this is not.

    `adcp.types.__all__` carries five such words today -- `AccountCapabilities`,
    `AgentOnboarding`, `GrantAbsentDetails`, `TrustAgent`, `TrustGrant`, all `trust/v1` and
    all another lane's subject -- so the clause is a RATCHET per namespace rather than a zero.
    `adcp.__all__` is at zero and stays there: it stood at 1 (`ProtocolTaskStatus`) before the
    second collection gave the join a key for it.
    """
    _needs_the_union_surface()
    allowed = {"adcp": 0, "adcp.types": 5}
    raised: dict[str, list[str]] = {}
    for name, bound in allowed.items():
        module = importlib.import_module(name)
        bad = []
        for word in module.__all__:
            try:
                getattr(module, word)
            except BaseException as exc:  # noqa: BLE001, PERF203 -- the payload is the report
                bad.append(f"{word} [{type(exc).__name__}]")
        raised[name] = bad
        assert len(bad) <= bound, (
            f"{name}.__all__ advertises {len(bad)} word(s) that raise, against a bound of "
            f"{bound}. A public word that is importable and raises is the worst available "
            f"outcome, and a BOUND count cannot see it.\n  " + "\n  ".join(bad)
        )


@pytest.mark.slow
def test_every_bound_target_of_the_second_collection_resolves() -> None:
    """Clause 3. The dead-target clause, for the second table.

    The same staleness the 9.6.1 table has already paid for once: the table describes the
    emission at the commit where the join ran, a class moves, and the rows go on naming a
    spelling that no longer exists. Nothing fails; the surface just shrinks.
    """
    dead = [
        f"  {module}.{name} -> {target}  [{why}]"
        for (module, name), targets in bound_targets(SECOND).items()
        for target in targets
        if (why := _resolves(target))
    ]
    assert not dead, (
        f"{len(dead)} BOUND target(s) of {SECOND.name} do not resolve. Re-join both "
        "collections -- all the phases, because a join against whatever dump is lying "
        "around binds fewer names and writes a smaller surface without failing.\n"
        + "\n".join(dead)
    )


def test_a_subject_conflict_count_only_falls() -> None:
    """Clause 4. Pairs both releases bind to DIFFERENT classes of ours.

    Computed from the two COMMITTED TABLES and never from a run's artefact, for the reason
    `CLAUDE.md` gives about circular verdicts: a justification whose evidence is the thing
    being generated evaporates at the next regeneration. Two tables are inputs.

    **AND IT IS A RATCHET BECAUSE EACH ONE IS THE OWNER'S RULING.** A rise means a
    regeneration manufactured a conflict -- the shape the `word-unique`/`registry.Agent` row
    filed on this branch already has, where 3.3 made a bare word unique and the key repointed
    it at `trust/v1/trust.json`'s `Agent`.
    """
    first, second = bound_targets(PRIMARY), bound_targets(SECOND)
    clash = {
        pair: (first[pair], second[pair])
        for pair in first.keys() & second.keys()
        if first[pair] != second[pair]
    }
    words = {name for _, name in clash}
    assert len(clash) <= SUBJECT_CONFLICTS and len(words) <= CONFLICTING_WORDS, (
        f"{len(clash)} pairs over {len(words)} words bind one word to two subjects, against "
        f"bounds of {SUBJECT_CONFLICTS} and {CONFLICTING_WORDS}. Each is a question for the "
        "owner and CLAUDE.md's four-shape table, not a row to resolve by precedence. "
        "test-results/second-key/union.json carries both targets per row.\n  "
        + "\n  ".join(
            f"{m}.{n}: {a} vs {b}" for (m, n), (a, b) in sorted(clash.items())[:20]
        )
    )


def test_the_words_the_second_collection_exists_for_are_served() -> None:
    """Clause 5. The named regression, because a count cannot name a word.

    `Implementation` was never a missing TYPE: it is
    `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/implementation`
    with `x-added-in: 3.3.0`, this tree emits `class Implementation(AdCPBaseModel)` for it,
    and it was unreachable only because the artefact that would re-export it was built from a
    9.6.1 name set. 851 reds on one absent re-export.
    """
    _needs_the_union_surface()
    unserved = []
    for (module, word), why in sorted(OWED_BY_NAME.items()):
        try:
            getattr(importlib.import_module(module), word)
        except BaseException as exc:  # noqa: BLE001, PERF203 -- the payload is the report
            unserved.append(f"  {module}.{word} [{type(exc).__name__}] -- {why}")
    assert not unserved, (
        "the second collection's own reason for existing is not served:\n"
        + "\n".join(unserved)
        + "\nRe-join with --union-table so a word is reachable if EITHER upstream states it."
    )
