"""Every instrument ``python -m survey`` lists can be IMPORTED.

**THREE DEAD INSTRUMENTS IN ONE WEEK, AND NOTHING WENT RED FOR ANY OF THEM.** An
instrument's imports are covered by nothing, because no test imports an instrument -- so a
module that moves takes the tool with it and the only symptom is a question nobody can answer
any more:

* ``survey/alias_destinations.py`` named four alias layers in a literal and
  ``ec18c267f`` deleted two of them, so the tool that answers "which layer serves this word"
  raised ``ModuleNotFoundError`` for days while that question was being answered by hand.
* ``survey/duplicates.py`` inserted ``tests`` on ``sys.path`` for three modules that live in
  ``tests_emit``, so the census that says WHAT the duplicate gate found could not run at all
  -- while the gate itself was red.
* ``survey/judgment.py`` imported ``tests.judgment``, a path that has not existed since the
  split.

This is the cheapest clause that would have caught all three: it asks the index for its own
list and imports each one. No instrument is named here, so a new one joins by existing and a
renamed one cannot slip out -- the same reason ``survey/__main__.py`` globs rather than
keeping a list.

**IT IMPORTS AND DOES NOT RUN.** An instrument's work is a full emit or an upstream dump, and
a suite that paid that per module would be unrunnable. Import is where the failure actually
was in all three cases: a bad ``sys.path`` line, a moved module, a layer deleted from under a
literal. What import cannot catch -- a flag that stopped being honoured, an artifact path
that moved -- is the gate each instrument owes itself, and
``tests/test_alias_destinations_reads_the_layers_that_exist.py`` is the worked example.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]


def _index() -> dict[str, object]:
    """The index's own list, asked of the index."""
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from survey.__main__ import instruments

    return instruments()


def _names() -> list[str]:
    try:
        return sorted(_index())
    except Exception:  # noqa: BLE001 - reported by the test below rather than at collection
        return []


@pytest.mark.parametrize("short", _names())
def test_the_instrument_imports(short: str) -> None:
    """``survey.<module>`` loads IN ITS OWN PROCESS, so the tool can be run at all.

    Parametrised per instrument so a failure NAMES the one that is broken rather than
    reporting "the survey package does not import" -- which is what a single loop would say,
    and which is one bisect away from useless when 45 modules share it.

    **A SUBPROCESS, AND THE FIRST VERSION OF THIS CLAUSE WAS WRONG WITHOUT ONE.** Importing
    in the pytest process reported ``discriminated_without_base`` and ``duplicates`` as
    broken, and both import perfectly on their own: they bind ``tests_emit/fresh.py``, which
    REFUSES when the generated half of ``adcp.types`` is already bound outside its fresh tree
    -- and pytest has bound it long before. That refusal is the module working as designed,
    so an in-process import asks a question the instrument never has to answer. A subprocess
    is also what ``python -m survey <name>`` actually does, so this grades the real
    invocation. Two false findings out of three is what the first version produced, which is
    the same class of mistake as reading a residue column: the check was measuring its own
    environment.
    """
    path, _purpose, _flags = _index()[short]  # type: ignore[misc]
    module = f"{pathlib.Path(path).parent.name}.{pathlib.Path(path).stem}"
    done = subprocess.run(
        [sys.executable, "-c", f"import {module}"],
        capture_output=True,
        text=True,
        cwd=REPO,
        env={**os.environ, "PYTHONPATH": f"{REPO}:{REPO / 'src'}"},
    )
    assert done.returncode == 0, (
        f"{module} is listed by `python -m survey` and does not import:\n"
        f"{done.stderr.strip()[-700:]}\n"
        "An instrument nobody can import is a question nobody can answer. Fix the import "
        "rather than removing it from the index."
    )


def test_the_index_is_not_empty() -> None:
    """The list this file ranges over is non-empty, so no row above holds vacuously.

    ``tests_emit/nodeset.py``'s rule, which this file needs as much as any survey does: a
    parametrisation over an empty list passes every assertion and is indistinguishable from a
    working check. If the index itself stops answering, THAT is the finding.
    """
    found = _index()
    assert found, (
        "`python -m survey` lists no instrument, so every import clause above was skipped -- "
        "the index is what broke, not an instrument"
    )
    assert len(found) > 30, f"the index lists only {len(found)}; it listed 45 on 2026-11-23"
