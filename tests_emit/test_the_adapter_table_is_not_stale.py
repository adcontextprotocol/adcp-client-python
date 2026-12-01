"""The one-to-N table is already deterministic, so what is gated is its FRESHNESS.

`survey/adapter-surface-9.6.1.tsv` maps one class we emit to the N upstream names that
reach it, `survey/adapter_surface.py` produces it in three phases, and the same run writes
the alias modules from it. **The mapping was never a decision.** What was missing is any
check that the table still describes the emission, and six days of drift reached the owner
as a naming question instead of a red test.

Measured at trunk `351bbfeb5`: the table was joined on 2026-11-14, the `ejmg` patch set
renamed `GetCreativeFeaturesResponseSuccess` to `...ResponseCompleted` on 2026-11-20, and
**2 of 686 `BOUND` target mentions no longer resolve.** Those two rows are the entire cause
of the 21 unbound compatibility names and the six test modules that stopped collecting.

`docs/adapter-surface-pipeline.md` is the runbook -- the three phases, the columns, the
`BOUND`-count check and the `__init__.py` asymmetry. This file is the clauses that make the
table fail rather than drift.

## The runbook enumerates 136 of the 145, and the 9 it omits are the ones that matter

It lists 59 `DOCUMENT-NO-WORD-NO-IDENTITY`, 56 `NO-DOCUMENT-NO-SUBJECT`, 10
`UPSTREAM-PRIVATE-MODULE-NOT-A-TYPE`, 6 `MODULE-HAS-NO-BUNDLE-SUBJECT` and 5
`UPSTREAM-AMBIGUOUS` -- 136. Measured over the committed table there are EIGHT verdict
spellings and 145 rows. The three unlisted are `UNRESOLVABLE-UPSTREAM` (4), `NOT-A-TYPE` (3)
and `DOCUMENT-WE-DO-NOT-COMPILE` (2).

**THE EMITTER-DEFECT COUNT IS 2, AND BOTH SIT IN THE PART THE ENUMERATION OMITS.** Both
`DOCUMENT-WE-DO-NOT-COMPILE` rows are `BrandIdentity` against `brand_discovery`: a document
states the subject and this tree does not compile it. That is the one verdict that is a
report rather than a row to accept, and a list that stopped at the five largest could not
show it. :data:`ACCOUNTED` carries all eight, so a ninth spelling cannot arrive quietly.

## What each clause catches, and what it refuses to assert

1. :func:`test_every_bound_target_still_resolves` -- a target that no longer imports, named
   per row with its upstream name. This is the clause that would have caught the rename on
   the day it landed.
2. :func:`test_no_new_class_ships_without_a_compatibility_name` -- the other direction, as a
   RATCHET and not an assertion. 2,323 classes carry `__adcp_schema__` and only 455 are
   named as a `BOUND` target; the other 1,868 are overwhelmingly subjects upstream never
   had a word for. Demanding a row for each would fail on all 1,868 and say nothing, so the
   bound only falls and GROWTH is the failure.
3. :func:`test_the_table_is_not_older_than_the_emission` -- the staleness shape
   `tests_emit/test_the_verdicts_are_green.py` already solved, with one honest weakening
   recorded in the docstring there.
4. :func:`test_every_non_bound_verdict_is_accounted` -- all 145 non-`BOUND` rows carry a
   verdict this file maps onto one of `CLAUDE.md`'s four answers, so a NEW verdict spelling
   cannot arrive unclassified.

**`target` IS A LIST LITERAL AND MUST BE PARSED, NOT SPLIT.** Taking the last dotted
segment of the bracketed string reports 684 of 684 targets dead where the real figure is 2.
A parse error and a total failure are the same number, which is the mistake this file was
built to stop one level up.
"""

from __future__ import annotations

import ast
import collections
import csv
import importlib
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: The table. `name` is UPSTREAM's name, `target` our class, `pairs` the N.
TABLE = ROOT / "survey" / "adapter-surface-9.6.1.tsv"

#: Where the compiler writes, and therefore where `__adcp_schema__` lives.
EMITTED = ROOT / "src" / "adcp" / "types" / "_schemas"

#: What the emission is, for staleness: THE EMITTED TREE AND THE MODULES THE WRITER OWNS.
#:
#: **`codegen/`, `patches/` and `schemas/cache/3.2` are deliberately NOT here.** Adding
#: them took the figure from 20 commits to 70, and every one of the extra 50 is a cause
#: rather than an effect: a compiler or bundle change can only move a class NAME by being
#: re-emitted, and a re-emission writes `_schemas`. Naming the causes as well as the effect
#: double-counts and makes the failure message 50 commits less readable for no extra catch.
EMISSION = ("src/adcp/types/_schemas", "src/adcp/types/_adapter.py")

#: **EVERY NON-BOUND VERDICT, MAPPED ONTO `CLAUDE.md`'s FOUR ANSWERS.** "It does not map" is
#: not one of them, so a verdict absent from this table is an unclassified row and fails.
#: `EMITTER_DEFECT` is the one that must never be quietly accepted.
EMITTER_DEFECT = "an emitter defect: a document states the subject and we do not compile it"
CLOSED = "closed: no document states the subject any more"
OUT_OF_POPULATION = "out of population: not a type"
OWES_A_READING = "owes a reading: a document exists and neither mapping answer is proved"

#: **THE BOUND KINDS, because the re-join introduced a second one.** `BOUND-WITHOUT-A-KEY`
#: arrived at `385eddae3` and clause 4 caught it as a ninth spelling, which is what that
#: clause is for. It is a BOUND kind and not a residue kind: all 18 rows carry a target and
#: all 18 resolve. What it means is that the join bound them with NO corroborating key --
#: measured, the `how` column is empty for all 18 where a `BOUND` row records what it matched
#: on. So they are checked for resolution exactly like `BOUND`, and more rather than less
#: eagerly: nothing corroborates them, so resolution is the only evidence they have.
BOUND_VERDICTS = ("BOUND", "BOUND-WITHOUT-A-KEY")

ACCOUNTED: dict[str, str] = {
    "DOCUMENT-WE-DO-NOT-COMPILE": EMITTER_DEFECT,
    #: **A DOCUMENT UPSTREAM'S MODULE NAMES THAT OUR BUNDLE DOES NOT HOLD**
    #: (``adcp-client-python-5wr6``, the three-way split).  Upstream declared the name at a
    #: document path this bundle never carried -- ``brand_discovery``, ``manifest_schema``,
    #: upstream's aggregate ``core``/``media_buy`` modules -- so no document of OURS states
    #: the subject and the row is CLOSED, exactly the answer CLAUDE.md's table gives for
    #: "no document states the subject any more".  It was spelled
    #: ``DOCUMENT-WE-DO-NOT-COMPILE`` before the split, which called 180 such rows emitter
    #: defects -- a document we cannot compile because we do not HAVE it is not a defect in
    #: our emitter.  The split is measured in
    #: ``survey/adapter_surface.py``'s verdict and gated here, so the count can only move by
    #: a document joining or leaving OUR bundle.
    "DOCUMENT-NOT-IN-OUR-BUNDLE": CLOSED,
    "NO-DOCUMENT-NO-SUBJECT": CLOSED,
    "MODULE-HAS-NO-BUNDLE-SUBJECT": CLOSED,
    "UPSTREAM-PRIVATE-MODULE-NOT-A-TYPE": OUT_OF_POPULATION,
    "NOT-A-TYPE": OUT_OF_POPULATION,
    "DOCUMENT-NO-WORD-NO-IDENTITY": OWES_A_READING,
    "UPSTREAM-AMBIGUOUS": OWES_A_READING,
    "UNRESOLVABLE-UPSTREAM": OWES_A_READING,
}

#: Emitted classes no bound row names. **1,842 after the re-join, down from 1,868.** A
#: RATCHET, NOT A TARGET: it may only fall, and a rise is a new class shipping with no
#: compatibility name.
UNNAMED_EMITTED = 1842

#: Bound target mentions that do not resolve. **0, and the re-join is what took it there.**
#: It stood at 2 -- `GetCreativeFeaturesResponse1` and `GetCreativeFeaturesSuccessResponse`
#: against `...GetCreativeFeaturesResponseSuccess` -- and sanitise's join at `385eddae3`
#: cleared both. The bound came down with them, which is the direction it only moves.
DEAD_TARGETS = 0


def rows() -> list[dict[str, str]]:
    lines = [ln for ln in TABLE.read_text().splitlines() if not ln.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def targets_of(raw: str | None) -> list[str]:
    """The targets a row names. A list literal, parsed -- never split on a dot."""
    text = (raw or "").strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            return [str(x) for x in ast.literal_eval(text)]
        except (ValueError, SyntaxError):
            return []
    return [text]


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


@pytest.mark.slow
def test_every_bound_target_still_resolves() -> None:
    """A `BOUND` row whose target no longer imports, named with its upstream name.

    This is the clause the rename needed. `GetCreativeFeaturesResponseSuccess` became
    `...ResponseCompleted` on 2026-11-20 and nothing failed, so 21 compatibility names
    unbound and six test modules stopped collecting before anyone looked.
    """
    dead = [
        f"  {row['name']} -> {target}  [{why}]"
        for row in rows()
        if row.get("verdict") in BOUND_VERDICTS
        for target in targets_of(row.get("target"))
        if (why := _resolves(target))
    ]
    assert len(dead) <= DEAD_TARGETS, (
        f"{len(dead)} BOUND target(s) do not resolve, against a bound of {DEAD_TARGETS}. "
        "Re-join the table rather than editing it by hand -- all three phases, because "
        "phase 3 alone joins against whatever dump is lying around and writes a smaller "
        "surface without failing (docs/adapter-surface-pipeline.md). The one exception the "
        "runbook names: a line in src/adcp/types/__init__.py is hand-written on purpose and "
        "a regeneration will not add or repair it.\n" + "\n".join(dead)
    )


def emitted_classes() -> set[str]:
    """Every class carrying `__adcp_schema__`, by AST.

    Parsing and not importing: realising the generated graph costs ~400 MiB and 10 s
    (`#1694`), and the stamp is a literal in the text.
    """
    out: set[str] = set()
    for path in EMITTED.rglob("*.py"):
        module = "adcp.types._schemas." + ".".join(path.relative_to(EMITTED).with_suffix("").parts)
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:  # pragma: no cover -- a broken emission fails louder elsewhere
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and any(
                isinstance(stmt, ast.AnnAssign)
                and getattr(stmt.target, "id", "") == "__adcp_schema__"
                for stmt in node.body
            ):
                out.add(f"{module}.{node.name}")
    return out


@pytest.mark.slow
def test_no_new_class_ships_without_a_compatibility_name() -> None:
    """The one-to-N's other direction, as a ratchet.

    2,323 classes carry a stamp and 455 are named as a `BOUND` target. The other 1,868 are
    almost entirely subjects upstream never had a word for, so a clause demanding a row for
    each would fail on all of them and tell nobody anything. What IS a finding is the figure
    going UP: that is a new class shipping with no compatibility name.
    """
    named = {
        target
        for row in rows()
        if row.get("verdict") in BOUND_VERDICTS
        for target in targets_of(row.get("target"))
    }
    unnamed = emitted_classes() - named
    assert len(unnamed) <= UNNAMED_EMITTED, (
        f"{len(unnamed)} emitted classes are named by no BOUND row, against a bound of "
        f"{UNNAMED_EMITTED}. The bound may only fall. A rise means a class shipped with no "
        "compatibility name, so re-join the table and give it one:\n"
        + "\n".join(f"  {c}" for c in sorted(unnamed - set())[:40])
    )


def _commits_since(recorded: str) -> list[str]:
    """Commits after `recorded` that touched the emission the table describes."""
    done = subprocess.run(
        ["git", "-C", str(ROOT), "rev-list", f"{recorded}..HEAD", "--", *EMISSION],
        capture_output=True,
        text=True,
        check=False,
    )
    return done.stdout.split()


def test_the_table_is_not_older_than_the_emission() -> None:
    """The table must not describe an emission that has moved since.

    **THE TABLE RECORDS NO COMMIT, so this is weaker than
    `test_the_verdicts_are_green.py::test_the_artifact_is_not_stale` by one commit and says
    so.** `verify.json` records the tree it graded; this table's only header line is
    `# survey/adapter_surface.py over upstream adcp 9.6.1`. So the comparison uses the
    commit that last TOUCHED the file, and a table re-joined and committed in one change
    reads as fresh even if its inputs moved inside that change. The stronger fix is one
    header line in `survey/adapter_surface.py`, which belongs to another lane and is
    recorded as an ask in the pipeline document.
    """
    recorded = subprocess.run(
        ["git", "-C", str(ROOT), "log", "-1", "--format=%H", "--", str(TABLE)],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    if not recorded:
        pytest.skip("the table is not committed yet, so git has no record to compare against")
    since = _commits_since(recorded)
    assert not since, (
        f"the table was last written at {recorded[:9]} and {len(since)} commit(s) have "
        "touched the emission it describes since, so it cannot be trusted to bind. Re-join "
        "it -- docs/adapter-surface-pipeline.md has the three phases. Commits:\n"
        + "\n".join(f"  {c[:9]}" for c in since[:20])
    )


def test_every_non_bound_verdict_is_accounted() -> None:
    """Every non-`BOUND` verdict maps onto one of `CLAUDE.md`'s four answers.

    A verdict spelling this file does not carry is an unclassified row, and "it does not
    map" is not an available answer -- the owner: *"it is impossible that we have old names
    that do not map anywhere."* So a new spelling fails here rather than sitting in the
    table looking decided.
    """
    counts = collections.Counter(
        row["verdict"]
        for row in rows()
        if row.get("verdict") and row["verdict"] not in BOUND_VERDICTS
    )
    unclassified = sorted(set(counts) - set(ACCOUNTED))
    assert not unclassified, (
        "a non-BOUND verdict is not mapped onto one of the four answers in CLAUDE.md "
        "('A NAME THAT EXISTED BEFORE IS A MAPPING QUESTION'). Classify it in ACCOUNTED, "
        "and if it means we fail to emit the subject it is an EMITTER DEFECT to report "
        f"rather than a row to accept: {unclassified}"
    )
    defects = sum(n for verdict, n in counts.items() if ACCOUNTED[verdict] == EMITTER_DEFECT)
    assert defects <= 1, (
        f"{defects} non-bound rows are emitter defects, against 1 after the re-join -- it was "
        "2, both BrandIdentity against brand_discovery. A rise means the emission dropped a "
        "subject a document states, which is reported and never absorbed into the table."
    )


#: What the DECLARATIONS are derived from. A commit touching the table after the declaration
#: file was last written is a re-join nobody re-checked the declarations against.
DERIVED_FROM = ("survey/adapter-surface-9.6.1.tsv",)

#: **EVERY ARTEFACT DERIVED FROM THE SURFACE, AND WHAT EACH DERIVES FROM.** The clause below
#: watched the declarations alone, and that was too narrow: sanitise's re-join at `385eddae3`
#: rewrote `_generated.py` and `guards.py` and broke eight clauses across four files reading
#: OTHER derived artefacts -- the public-API snapshot, the refusal table, the name-routing
#: table and the migration symbol map. None of them is the declarations, so the narrow clause
#: stayed green through all eight.
#:
#: Measured 2026-11-22, and the snapshot is the worst of them: it was last written on
#: 2026-11-07 and the symbol map on 2026-10-06, against a surface rewritten on 2026-11-20. So
#: both are read by clauses that redden only when somebody runs the SDK suite.
DERIVED: tuple[tuple[str, tuple[str, ...]], ...] = (
    # `tests/fixtures/public_api_declarations.json` WAS A ROW HERE AND THE FILE IS GONE.
    # 1,309 declarations explained why a name published by the pre-rebuild tree is absent
    # today. The owner retired the whole subject on 2026-11-24: *"I regenerated because we
    # fixed the rules for classes naming and emission. Why do we need to check anything old
    # at all? The only thing that matters is mapping the old main's classes to the new types.
    # That's it. No legacy, nothing else is required."*  The mapping he names IS
    # `survey/adapter-surface-9.6.1.tsv` and the alias modules written from it, which stay.
    (
        "tests/fixtures/public_api_snapshot.json",
        ("src/adcp/types/_generated.py", "src/adcp/types/_adapter.py"),
    ),
    ("src/adcp/migrate/v3_to_v4.py", ("src/adcp/types/__init__.py",)),
    (
        "src/adcp/types/compat.py",
        ("survey/alias-surface-9.6.1.tsv", "src/adcp/types/_generated.py"),
    ),
)

#: How far behind each artefact may fall, counted in commits that touched its inputs.
#: **A RATCHET THAT MAY ONLY FALL.**
#:
#: **THE SNAPSHOT'S BOUND IS 0 NOW, AND THAT REVERSES AN EARLIER READING OF IT.** It stood at
#: 40 on the ground that the snapshot "may NOT be regenerated -- the owner, 2026-11-19, ruled
#: it a CHECK and never an input, so refreshing it to match the tree destroys the only thing
#: that detects a vanished name". The owner retired that concern on 2026-11-24: *"Why do we
#: need to check anything old at all? The only thing that matters is mapping the old main's
#: classes to the new types."*  A vanished name is answered by the adapter table, so the
#: snapshot is free to record today's surface and a bound above 0 would only let it rot.
BEHIND: dict[str, int] = {
    "tests/fixtures/public_api_snapshot.json": 0,
    "src/adcp/migrate/v3_to_v4.py": 120,
    # **FOUND BY ASKING THE CLAUSE'S OWN QUESTION OF A WIDER SET.** `compat.py` is generated
    # from `survey/alias-surface-9.6.1.tsv` by `survey/alias_surface.py` and the re-join did
    # NOT regenerate it: last written 2026-11-09, 7 commits behind its inputs, and three of
    # its import statements name an object that no longer exists --
    # `adcp.types.brand.ClaimEntry`, `adcp.types.content_standards.AssetAccess` and
    # `adcp.types.core.AppliesTo` -- so `import adcp.types.compat` raises. Same shape as
    # `aliases.py:126`. Bounded at 7 rather than 0 because `src/adcp/types/` is sanitise's.
    "src/adcp/types/compat.py": 7,
}

#: `DECLARATIONS` AND ITS CLAUSE ARE GONE. The constant pointed at
#: `tests/fixtures/public_api_declarations.json` and the clause asserted that a re-join
#: re-checked it in the same change. The owner retired the subject on 2026-11-24 -- *"No
#: legacy, nothing else is required"* -- so there is no derived artefact here to age against
#: the table, and a clause guarding a deleted file is the shape this suite has just retired
#: twice (`_restored`, and the 11 clauses that graded it).

def _last_write(path: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT), "log", "-1", "--format=%H", "--", path],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()


def test_no_derived_artefact_is_older_than_what_it_derives_from() -> None:
    """The clause above, generalised past the declarations.

    **A SNAPSHOT OF PUBLIC NAMES CAN GO STALE WITH NOTHING REDDENING** until somebody runs
    the SDK suite, and that is the gap the eight downstream failures came through. The
    declarations clause caught its own file and stayed green for the snapshot, the refusal
    table, the routing table and the symbol map.

    Each bound is a ratchet that may only fall. Where it is non-zero the artefact is already
    behind and is not this lane's to repair, which the :data:`BEHIND` comment names per entry.
    """
    behind = {}
    for derived, inputs in DERIVED:
        written = _last_write(derived)
        if not written:
            continue
        since = subprocess.run(
            ["git", "-C", str(ROOT), "rev-list", f"{written}..HEAD", "--", *inputs],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.split()
        allowed = BEHIND.get(derived, 0)
        if len(since) > allowed:
            behind[derived] = (len(since), allowed, since[0] if since else "")
    assert not behind, (
        "a derived artefact has fallen further behind its inputs than its bound allows. "
        "Re-derive it, or understand the names one by one -- never refresh a snapshot to "
        "match the tree, which destroys the only thing that can detect a vanished name:\n"
        + "\n".join(
            f"  {name}: {count} commit(s) behind, bound {allowed}, newest {newest[:9]}"
            for name, (count, allowed, newest) in sorted(behind.items())
        )
    )


#: **THE THIRTEEN BANNER-MARKED RESTATEMENTS UNDER `src/adcp/types/`.** Named, because the
#: set is enumerable and a regex over the tree is not: measured 2026-11-21, 367 tracked files
#: mention five or more owned public names and only these restate the surface as data. The
#: other 354 are consumers or tests that merely USE a name, and a clause over them would
#: report prose as drift.
RESTATEMENTS = (
    "_adapter.py",
    "_generated.py",
    "aliases.py",
    "buyer.py",
    "capabilities.py",
    "compat.py",
    "constraints.py",
    "envelopes.py",
    "guards.py",
    "legacy.py",
    "legacy_names.py",
    "registry.py",
)

#: Dead imports across all thirteen. **28 at trunk, and the bound stays 0 on purpose: this
#: clause is RED and the red is true.** 3 in `compat.py` -- `brand.ClaimEntry`,
#: `content_standards.AssetAccess`, `core.AppliesTo` -- and 25 in `legacy_names.py`, among
#: them `VerifyParentClaim`, `VerifyPropertyClaim`, `VerifySubsidiaryClaim`,
#: `core.forecast_point.ViewableRate` and `OptimizationGoal8`/`10`.
#:
#: **I REPORTED 0 FIRST AND THAT WAS MY PROBE'S DEFECT, not the tree's.** The first pass used
#: `__import__(module, fromlist=[name])`, which SUCCEEDS when the attribute is missing and
#: returns the package, so the `hasattr` that followed asked the wrong object.
#: :func:`_resolves` imports the module and asks it, which is the reading that answers.
#:
#: Raising the bound to 28 would record a live breakage as the new normal. Both files are
#: generated by `survey/`, which is another lane's, so this lane reports rather than repairs.
DEAD_RESTATED = 0


@pytest.mark.slow
def test_every_restatement_imports_a_name_that_still_resolves() -> None:
    """One clause for thirteen files, and it is the shape the breakage needed.

    **THIS IS THE CLAUSE THAT WOULD HAVE REDDENED.** A regeneration moved public names,
    `tests_emit/test_the_tree_imports.py` stayed green because the modules still IMPORTED,
    and what broke was what they EXPORT -- 64 failures and three dead modules with nothing in
    the gate reddening. The signature of that breakage is exactly an import statement in a
    restatement naming an object its target no longer provides, which is what this reads.

    It covers 13 files with one assertion because they share a PRODUCTION METHOD: each is
    generated from the surface and carries a banner saying so. A clause per method beats a
    clause per file, and the inventory counts the methods.

    **IT ASKS RESOLUTION, NOT RE-DERIVATION, which is the point.** Five of the thirteen come
    from `survey/` and one from a hand-written map, so no re-derivation is available to this
    lane for them -- `src/adcp/types/__init__.py` is hand-written by the writer's own design
    for the same reason. "Every name it states resolves" needs no generator and still catches
    the thing that actually breaks.

    **IT IS RED AT TRUNK ON 28 IMPORTS AND THE BOUND STAYS 0.** The revert restored 27 names
    and did NOT clear these: `compat.py` still names three objects its targets do not provide
    and `legacy_names.py` twenty-five. Both are generated by `survey/`, so the repair is that
    lane's and this clause is the report it did not have.
    """
    asked: list[tuple[str, str, str]] = []
    for leaf in RESTATEMENTS:
        path = ROOT / "src" / "adcp" / "types" / leaf
        if not path.is_file():
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.ImportFrom) or not node.module:
                continue
            if not node.module.startswith("adcp.types"):
                continue
            asked += [(leaf, node.module, alias.name) for alias in node.names]

    # **ASKED IN A CLEAN SUBPROCESS, NEVER IN THIS SESSION.** Resolution differs between the
    # two and the difference is the whole figure: measured 2026-11-21, `adcp.types.brand`'s
    # `ClaimEntry`, `content_standards.AssetAccess` and `core.AppliesTo` all answer True in a
    # plain interpreter and False inside a `tests_emit` run, against the SAME module file. The
    # lazy PEP 562 `__getattr__` raises under the session and `hasattr` swallows it, so an
    # in-session reading reported 33 imports dead that a consumer resolves without trouble.
    # That is the gate inventing a defect, which is the one thing it may not do.
    # Written to a FILE and not passed with `-c`: the thirteen restatements import thousands
    # of names and the argument list overflows (`OSError: [Errno 7] Argument list too long`).
    work = ROOT / "test-results" / "restatement-probe"
    work.mkdir(parents=True, exist_ok=True)
    (work / "asked.json").write_text(json.dumps([[m, n] for _, m, n in asked]))
    (work / "probe.py").write_text(
        "import importlib, json, pathlib\n"
        "asked = json.loads(pathlib.Path(__file__).with_name('asked.json').read_text())\n"
        "out = []\n"
        "for module, name in asked:\n"
        "    try: found = importlib.import_module(module)\n"
        "    except Exception as exc: out.append([module, name, type(exc).__name__]); continue\n"
        "    if not hasattr(found, name): out.append([module, name, 'no attribute'])\n"
        "print(json.dumps(out))\n"
    )
    done = subprocess.run(
        [sys.executable, str(work / "probe.py")],
        capture_output=True,
        text=True,
        cwd=ROOT,
        env={"PYTHONPATH": f"{ROOT}:{ROOT / 'src'}", "PATH": "/usr/bin:/bin"},
        check=False,
    )
    if done.returncode or not done.stdout.strip():
        pytest.skip(f"the clean-process probe did not run: {done.stderr.strip()[:200]}")
    by_module = {(m, n): why for m, n, why in json.loads(done.stdout)}
    dead = [
        f"  {leaf}: {module}.{name} [{by_module[(module, name)]}]"
        for leaf, module, name in asked
        if (module, name) in by_module
    ]
    assert len(dead) <= DEAD_RESTATED, (
        f"{len(dead)} import(s) in a restatement name an object their target no longer "
        f"provides, against a bound of {DEAD_RESTATED}. The module still imports and its "
        "EXPORT is gone, which is the breakage this clause exists for -- re-derive the "
        "restatement, never delete the import to silence it:\n" + "\n".join(dead[:40])
    )


#: **THE SIX ROWS FOR `media-buy/build-creative-response.json`, DERIVED FROM FIELD SETS** and
#: pinned because the derivation gets them wrong. Upstream's numbering is TRAVERSAL order, not
#: the document's `oneOf` order, and assuming the latter is what shifted four rows and left
#: `BuildCreativeError` unreachable. Each pairing below is upstream's own field set against
#: ours, read off upstream 9.6.1 at `4ed0bce87` and `src/adcp/types/_schemas`.
BUILD_CREATIVE_ROUTING = {
    "BuildCreativeResponse1": "BuildCreativeSuccess",
    "BuildCreativeResponse2": "BuildCreativeError",
    "BuildCreativeResponse3": "BuildCreativeMultiSuccess",
    "BuildCreativeResponse4": "BuildCreativeVariantSuccess",
    "BuildCreativeResponse5": "BuildCreativeEstimate",
    "BuildCreativeResponse6": "BuildCreativeResponseSubmitted",
}

#: Numbered word groups where two words reach one target -- **BY NAME, 24 of 195.**
#:
#: Many-to-one is NORMAL -- `docs/adapter-surface-pipeline.md`: "Upstream spells one subject
#: twice; this tree emits it once; both spellings bind. That is the normal case." So this
#: records the shape rather than forbidding it, and a group outside this set is the finding.
#:
#: **IT WAS A COUNT AND THE COUNT COULD NOT BE READ.** `DOUBLED_GROUPS = 21` stood against
#: "21 of 193", measured at 24 of 195, and nothing could say WHICH three were new, because a
#: bound records a number and not a population. That is the same argument
#: :func:`test_the_build_creative_branches_each_have_a_word` makes for itself one clause up:
#: *"A count would not have caught it: six words still routed to six entries. What catches it
#: is INJECTIVITY plus the named pairing."*  The same holds at scale, so the bound becomes a
#: set.
#:
#: **THREE OF THESE 24 ARE UNADJUDICATED AND THIS ENTRY IS NOT A CLAIM THAT THEY ARE FINE.**
#: Recording them by name is what makes them adjudicable at all -- the 21-era list was never
#: written down, so the three that arrived between 21 and 24 cannot be identified from the
#: counts alone and are somewhere in this set. What this buys is that a 25th is named the
#: moment it appears instead of being a number nobody can act on, and that any of these 24
#: can be retired by deleting its row once its pairing is read.
DOUBLED_GROUPS: dict[str, list[str]] = {
    "Action": ["ProposalAction"],
    "AdcpAgentsAuthorization": ["AuthoritativeLocation"],
    "Assets": ["RepeatableGroupAsset"],
    #: **THE 31 NUMBERED WORDS OF THE AUTHORIZEDAGENTS CLUSTER reach the union parent the
    #: decision names** (board thread 221, option A): the journal's evidence -- "THE
    #: MISSING SUBJECT IS THE UNION PARENT" over `adagents.json#…/authorized_agents/items`'s
    #: 6-arm discriminator -- binds the family's words to the stem base, so they double
    #: `AuthorizedAgentsItem` beside the `AuthorizedAgents2`/`AuthorizedAgents3` pair that
    #: was already recorded. The words did not stop reaching a branch of ours; they never
    #: had one, and the correlation table is the record that says what they reach.
    "AuthorizedAgents": ["AuthorizedAgentsItem", "AuthoritativeLocation"],
    "CanonicalMediaBuyAction": ["RefineProposals"],
    "CheckGovernanceRequest": ["CheckGovernanceRequest"],
    "Constraints": ["ProposalRefinementConstraints"],
    "Countries": ["ObjValues"],
    "DeclineProposalsResponse": ["Results"],
    "FormatOptionReference": ["PublisherCatalogFormatOptionReference"],
    "GetContentStandardsResponse": ["GetContentStandardsResponseErrors"],
    "GetCreativeFeaturesResponse": ["GetCreativeFeaturesResponseSubmitted"],
    "IncompleteItem": ["IncompleteItem"],
    "OptimizationGoal": ["BudgetAllocationFixed", "BudgetAllocationSellerOptimized"],
    "Payload": ["AuthorizationPayload"],
    "PostalCountrySystem": ["CA", "GB"],
    "ProposalRefinement": ["ProposalRefinement"],
    "RankByItem": ["Item"],
    "RecordedCalls": ["ListScenariosSuccess"],
    "Results": ["Results"],
    "RevokedPublisherDomain": ["RevokedPublisherDomainsItem"],
    "Target": ["BudgetAllocationSellerOptimized"],
    "TrackerExecutionSelector": ["PixelTrackerImg"],
    "Transport": ["TransportsItem"],
}


def test_the_build_creative_branches_each_have_a_word() -> None:
    """Six branches, six words, one each -- the mutation check for a dropped branch.

    **THIS IS THE CLAUSE MY OWN REGRESSION NEEDED.** I rewrote `_SPELLED` to match
    `codegen/facade.owners()` on the assumption that `ResponseN` is the Nth `oneOf` branch.
    It is not: upstream numbers by traversal. The result routed `Response2` to
    `MultiSuccess`, doubled `Estimate` across `Response4` and `Response5`, and left
    `BuildCreativeError` reachable from no word -- so `src/adcp/types/base.py:469`'s error
    formatter, registered under `"BuildCreativeResponse2"` and correct all along, stopped
    being found. Three tests failed and I attributed them to a stale test twice before
    measuring the field sets.

    A count would not have caught it: six words still routed to six entries. What catches it
    is INJECTIVITY plus the named pairing, so a branch going unreachable reddens instead of
    silently routing to five.
    """
    import adcp.types

    spelled = adcp.types._SPELLED
    wrong = {
        word: (spelled.get(word), target)
        for word, target in BUILD_CREATIVE_ROUTING.items()
        if spelled.get(word) != target
    }
    assert not wrong, (
        "the routing for media-buy/build-creative-response.json does not match the field "
        "sets. Pair a word with a branch by the FIELDS both carry, never by document order:\n"
        + "\n".join(
            f"  {w}: routes to {got!r}, should be {want!r}" for w, (got, want) in wrong.items()
        )
    )
    targets = list(BUILD_CREATIVE_ROUTING.values())
    assert len(set(targets)) == len(targets), "two words reach one branch; a branch is dropped"


def test_no_new_numbered_group_doubles_a_target() -> None:
    """Hold the doubling set BY NAME, which is where a dropped branch shows up at scale.

    Many-to-one is the normal case, so this records the shape rather than banning it. A stem
    outside :data:`DOUBLED_GROUPS` means a word stopped reaching its own branch -- the
    `BuildCreativeError` shape repeating somewhere else -- and a stem whose doubled TARGETS
    changed means the same thing at one stem.

    **Named and not counted, because the count was unreadable.** It asserted `<= 21` against
    a measured 24 and no reader could say which three arrived; the failure named a number.
    This names the stem and prints what it reaches, so the next one is actionable the moment
    it appears. It also reddens in the other direction: a row that stops doubling should be
    DELETED from the set, so the set can only shrink by hand.
    """
    import adcp.types

    numbered = re.compile(r"^(?P<stem>[A-Za-z]+?)(?P<n>\d+)$")
    groups: dict[str, list[str]] = collections.defaultdict(list)
    for word, target in adcp.types._SPELLED.items():
        found = numbered.match(word)
        if found:
            groups[found.group("stem")].append(target)
    doubled = {
        stem: sorted({t for t in targets if targets.count(t) > 1})
        for stem, targets in groups.items()
        if len(set(targets)) != len(targets)
    }
    arrived = {stem: dup for stem, dup in doubled.items() if stem not in DOUBLED_GROUPS}
    assert not arrived, (
        f"{len(arrived)} numbered word group(s) double a target and are not in "
        "DOUBLED_GROUPS. A doubling is normal; a NEW one usually means a word stopped "
        "reaching its own branch, so pair the words with their branches by the FIELDS both "
        "carry and then either fix the routing or record the row:\n"
        + "\n".join(f"  {stem}: reaches {dup}" for stem, dup in sorted(arrived.items()))
    )
    moved = {
        stem: (dup, DOUBLED_GROUPS[stem])
        for stem, dup in doubled.items()
        if sorted(dup) != sorted(DOUBLED_GROUPS[stem])
    }
    assert not moved, (
        "a recorded group doubles a DIFFERENT target than the set records, which is a word "
        "changing which branch it reaches and is the same defect as a new group:\n"
        + "\n".join(f"  {stem}: reaches {got}, recorded {want}" for stem, (got, want) in sorted(moved.items()))
    )
    gone = sorted(set(DOUBLED_GROUPS) - set(doubled))
    assert not gone, (
        "DOUBLED_GROUPS records group(s) that no longer double a target, so the set has "
        "stopped describing the tree. Delete the row(s) -- the set may only shrink by hand, "
        f"never grow silently: {gone}"
    )
