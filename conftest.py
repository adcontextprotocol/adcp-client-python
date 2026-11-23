"""Refuse a session whose CHILD processes import another lane's ``adcp``.

**THE GATE FOR THIS EXISTED AND WAS RED IN EVERY LANE BUT ONE FOR THE WHOLE PROGRAM.**
``tests_emit/test_a_child_imports_this_worktree.py`` measures it exactly and names the fix.
It is one test of 12,112 in a suite ``make test`` does not run, it sorts into the middle of
a 31-minute session, and the baseline it was compared against happened to run IN
``/srv/ws/adcp-client-python`` -- the one checkout the shared ``.pth`` names -- where it
passes. So the clause was green for the person reading it and red for every lane producing
figures, and nobody read it.

**WHAT THAT COST: FOUR WRONG FIGURES, all from one cause**
(``docs/plan/measurements-that-returned-the-wrong-answer.md``):

* a suite count quoted for a lane's branch, measuring trunk;
* ``python -I`` import probes, measuring nothing of the worktree at all;
* ``survey/collapse.py``'s upstream dump -- "0 of upstream's 0 class words resolve here",
  exit 0, over five live defects;
* ``mypy --strict`` run in two different trees, producing BYTE-IDENTICAL error lines because
  both read the main checkout.

**SO IT IS A SESSION-LEVEL REFUSAL AND NOT A TEST, which is the owner's question answered.**
A test can only be read by whoever runs the file it is in. This runs in ``pytest_configure``,
at the repository ROOT, so it is reached by ``make test``, by ``make emit-suite``, by
``pytest <any path>`` and by every lane's first command -- before a single figure is
produced. A guard that fires after the measurement is a note.

**IT IS NOT A WARNING, because a warning is what the previous four figures had.** The
clause's own message was already explicit and already quoted the two trees; being visible was
never the problem. This exits the session.

**AND IT IS OVERRIDABLE, BY A WORD THAT APPEARS IN THE COMMAND.** ``ADCP_FOREIGN_ADCP_OK=1``
turns the refusal into a printed note, so grading through the shared environment stays
possible for anyone who means it -- and the decision is then in the shell history and in any
transcript, which is the property a quiet default does not have. The variable is named in the
refusal itself.

The probe costs one ``python -I -c "import adcp"`` -- about a tenth of a second, once per
session -- and is the SAME function the clause uses, imported rather than reimplemented, so
the two cannot come to disagree about which tree a child reads.
"""

from __future__ import annotations

import os
import pathlib
import sys

#: The word that turns the refusal into a note.  Spelled in the refusal, so a reader never
#: has to find it here.
OVERRIDE = "ADCP_FOREIGN_ADCP_OK"

#: This worktree, derived from this file.  ``tests_emit``'s clause derives its own the same
#: way, from the same kind of fact, so the two answers are in one currency.
WORKTREE = pathlib.Path(__file__).resolve().parent


def _the_tree_a_child_reads() -> tuple[pathlib.Path | None, str] | None:
    """``(checkout, path)`` for the ``adcp`` an isolated child imports, or ``None``.

    ``None`` where the question cannot be asked -- the clause module is not importable, or
    the child could not import ``adcp`` at all.  Both are someone else's failure and neither
    is this guard's to convert into a refusal: an environment with no ``adcp`` reddens at the
    first test that imports one, with a better message than this file could write.
    """
    root = str(WORKTREE / "tests_emit")
    if root not in sys.path:
        sys.path.insert(0, root)
    try:
        from test_a_child_imports_this_worktree import the_tree_a_child_imports
    except Exception:  # noqa: BLE001 - see the docstring: not this guard's failure
        return None
    try:
        return the_tree_a_child_imports(sys.executable)
    except Exception:  # noqa: BLE001 - the child could not import adcp; not ours either
        return None


def pytest_configure(config: object) -> None:
    """Refuse the session where a child would read another checkout's ``adcp``."""
    answer = _the_tree_a_child_reads()
    if answer is None:
        return
    seen, reported = answer
    if seen == WORKTREE:
        return

    # **BUILT FROM LINES AND NOT FROM IMPLICIT CONCATENATION.**  The first version wrote
    # ``"\n" "=" * 78 + "\n" "A CHILD..."`` inside one parenthesised expression, and Python
    # joins adjacent literals BEFORE it multiplies -- so ``"\n" "="`` became ``"\n="`` and the
    # rule printed as 78 two-character lines. The banner is the whole of what this guard
    # delivers, so it is assembled where the precedence cannot reach it.
    rule = "=" * 78
    banner = "\n".join(
        [
            "",
            rule,
            "A CHILD PROCESS IN THIS SESSION IMPORTS ANOTHER CHECKOUT'S adcp.",
            "Every figure a child produces here describes THAT tree and not this one.",
            "",
            f"  this worktree       {WORKTREE}",
            f"  a child's adcp      {reported}",
            f"  which is            {seen if seen is not None else 'under no checkout'}",
            "",
            "Nine worktrees share one .venv by symlink and its editable .pth names ONE of",
            "them. pyproject.toml's `pythonpath` fixes the IN-PROCESS half only.",
            "",
            "THE FIX DEPENDS ON WHAT SPAWNS THE CHILD, and one of the three is not a fix:",
            "",
            f"  an ordinary child      PYTHONPATH={WORKTREE / 'src'}",
            f"  mypy                   MYPYPATH={WORKTREE / 'src'}",
            "                         (its [tool.mypy] sets `files` and no `mypy_path`, so",
            "                          it otherwise resolves adcp through site-packages)",
            "  a child using -I       NEITHER OF THE ABOVE REACHES IT.",
            "                         python -I drops PYTHONPATH and the user site dir by",
            "                         design and rebuilds sys.path from site-packages, so",
            "                         the .pth alone decides. That is why the probe above",
            "                         uses -I: it asks the question the harder way.",
            "",
            "THE ONLY FIX THAT COVERS ALL THREE is an environment of this worktree's own:",
            '  eval "$(scripts/worktree_env.sh --export)"',
            "then run again through the interpreter it prints. Do NOT run `make bootstrap`",
            "instead: it syncs the shared environment and repoints the .pth for every lane",
            "at once. See docs/plan/worktree-environment.md.",
            "",
            "For a measurement you do NOT intend to attribute to this tree, say so in the",
            "command and it becomes a note rather than a refusal:",
            f"  {OVERRIDE}=1 pytest ...",
            "",
            "This has produced four wrong figures in this program -- pytest, a plain",
            "interpreter, survey/collapse.py's upstream dump, and mypy. The detailed",
            "explanation, with the probe and both directions of its proof, is",
            "tests_emit/test_a_child_imports_this_worktree.py; the record of the four is",
            "docs/plan/measurements-that-returned-the-wrong-answer.md. That clause has",
            "been red in every lane but the main checkout for the whole of it, which is",
            "why this is a session refusal and not another test.",
            rule,
        ]
    )

    if os.environ.get(OVERRIDE):
        print(banner)  # noqa: T201 - the one place this file speaks, and it is the point
        print(f"{OVERRIDE} is set, so this is a NOTE: no figure from this run is this tree's.")
        return
    # **``pytest.UsageError`` AND NOT ``SystemExit``.**  Raising ``SystemExit`` from
    # ``pytest_configure`` is reported as ``INTERNALERROR> ... mainloop: caught unexpected
    # SystemExit!``, which reads as a crash in the guard rather than a refusal by it -- and a
    # message that looks like a bug is a message that gets worked around. ``UsageError`` is
    # pytest's own "this invocation cannot be run as asked": it prints the text as an ERROR,
    # exits 4, and says nothing about an internal failure.
    import pytest

    raise pytest.UsageError(banner)
