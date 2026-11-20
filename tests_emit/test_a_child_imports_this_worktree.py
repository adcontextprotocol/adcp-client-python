"""A child process imports THIS worktree's ``adcp``, and an environment naming a sibling reddens.

**What this closes, and it is the other half of a check that already exists.**
``tests_emit/test_one_tree_is_graded.py`` reads ``adcp.__file__`` and ``codegen.__file__``
in the grading process and requires one checkout. ``pyproject.toml``'s ``pythonpath = [".",
"src"]`` is what makes that pass: pytest inserts the rootdir's own paths at the front of
``sys.path``, ahead of the shared environment's editable ``.pth``. That fixes the
in-process half and it cannot fix a child process, because a child does not inherit
``sys.path`` -- it rebuilds one from the interpreter, its environment variables and its
``site-packages``. ``python -I`` ignores ``PYTHONPATH`` by design, so an isolated child
resolves ``adcp`` through the ``.pth`` alone.

**The measurement, taken in this worktree on 2026-11-20 and reproduced before this file
was written.** Nine worktrees share one environment by symlink, and its editable ``.pth``
names one tree::

    .venv -> /srv/ws/adcp-client-python/.venv
    .venv/lib/python3.12/site-packages/__editable__.adcp-9.6.1.pth
        /srv/ws/adcp-client-python/src

Probed from ``/srv/ws/wt-literal`` with the suite's own ``pythonpath`` in effect::

    in-process        /srv/ws/wt-literal/src/adcp/__init__.py            this worktree
    child, python -I  /srv/ws/adcp-client-python/src/adcp/__init__.py    another lane

**What it costs, which is why this is a guard and not a note.** The perf program's ranked
costs put 663.6 s -- 60.7 % of wall across 1,942 spawns -- inside child processes. Every
one of those figures describes whatever ``/srv/ws/adcp-client-python`` held at that hour.
Two worktrees measured at the same moment cannot differ in their child half at all,
because both children import the same third tree. So the perf skill's primary instrument
is blind to the suite's largest population, and an A/B comparison over it reads zero by
construction.

**Both directions, because a one-directional check passes on a predicate that never
fails.** :func:`test_a_child_process_imports_this_worktrees_adcp` is the green direction.
:func:`test_the_reading_reddens_when_the_environment_names_a_sibling` is the red one: it
builds a checkout that is not this worktree, builds an environment whose ``site-packages``
carries an editable ``.pth`` naming it, spawns the SAME probe against that environment,
and requires the SAME function to raise. The mutation is the real mechanism rather than a
model of it -- a ``.pth`` in a ``site-packages`` -- so the guard is proved red by
construction.

**Run** ``scripts/worktree_env.sh`` **and grade through the environment it prints.**
The green direction reads ``sys.executable``, so it answers for the interpreter that is
actually running the suite. ``docs/plan/worktree-environment.md`` says why the shared
environment is wrong and why ``make bootstrap`` in a worktree is the unsafe repair.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
import venv

import pytest

#: This worktree, derived from this file rather than configured. ``checkout_of`` below
#: answers in the same currency -- the nearest ancestor holding a ``pyproject.toml`` --
#: so the two sides of the comparison are produced the same way.
WORKTREE = pathlib.Path(__file__).resolve().parents[1]

#: The whole probe. One import and one print, so nothing between the import system and
#: the reading can colour it.
PROBE = "import adcp; print(adcp.__file__)"


def checkout_of(module_file: str | None) -> pathlib.Path | None:
    """Return the checkout a module came from: its nearest ancestor holding a project file.

    ``pyproject.toml`` is what makes a directory this project's root. It is what pytest's
    own rootdir derivation reads, and it carries the ``pythonpath`` this file watches.
    Return ``None`` where no ancestor has one, which means an import from outside every
    checkout. Report that rather than compare it equal to something.
    """
    if module_file is None:
        return None
    for ancestor in pathlib.Path(module_file).resolve().parents:
        if (ancestor / "pyproject.toml").is_file():
            return ancestor
    return None


def the_tree_a_child_imports(
    python: pathlib.Path | str,
) -> tuple[pathlib.Path | None, str]:
    """Spawn an isolated child and report which checkout its ``adcp`` came from.

    ``-I`` is the point and not a precaution. It drops ``PYTHONPATH`` and the user site
    directory, which is what every child spawned through a clean environment already does,
    and it leaves ``site-packages`` as the only thing that decides. A child that inherits
    ``PYTHONPATH`` passes this check for a reason that disappears the moment someone
    sanitises an environment, so the guard asks the harder question.
    """
    ran = subprocess.run(
        [str(python), "-I", "-c", PROBE], capture_output=True, text=True, check=False
    )
    reported = ran.stdout.strip()
    assert ran.returncode == 0, (
        f"the child could not import adcp at all, so it reports no tree:\n"
        f"{ran.stdout}\n{ran.stderr}"
    )
    return checkout_of(reported), reported


def this_worktree_or_another_lanes(seen: pathlib.Path | None, reported: str) -> None:
    """Raise unless the child's ``adcp`` came from this worktree.

    The whole check, in the one place both directions call it from.
    """
    assert seen is not None, (
        f"a child imported adcp from {reported!r}, which is under no checkout: "
        "a child's measurement cannot be attributed to a tree"
    )
    assert seen == WORKTREE, (
        "A CHILD PROCESS IMPORTS ANOTHER LANE'S CHECKOUT, so every figure a child "
        "produces here describes that tree and not this one.\n"
        f"  this worktree            {WORKTREE}\n"
        f"  the child's adcp         {reported}\n"
        f"  which is the checkout    {seen}\n"
        "pyproject.toml's pythonpath cannot reach a child: python -I ignores PYTHONPATH. "
        "Run scripts/worktree_env.sh and grade through the environment it prints; "
        "see docs/plan/worktree-environment.md."
    )


def test_a_child_process_imports_this_worktrees_adcp() -> None:
    """The green direction, for the interpreter that is running this suite."""
    this_worktree_or_another_lanes(*the_tree_a_child_imports(sys.executable))


def _a_checkout_that_is_not_this_one(root: pathlib.Path) -> pathlib.Path:
    """Build a directory ``checkout_of`` answers for, holding an importable ``adcp``."""
    (root / "src" / "adcp").mkdir(parents=True)
    (root / "src" / "adcp" / "__init__.py").write_text("")
    (root / "pyproject.toml").write_text('[project]\nname = "another-lanes-checkout"\n')
    return root


def test_the_reading_reddens_when_the_environment_names_a_sibling(
    tmp_path: pathlib.Path,
) -> None:
    """The red direction: point an environment at another checkout, require the raise.

    Construct both halves rather than name a real sibling, so the proof does not depend
    on this box's layout or on another worktree existing. The environment carries an
    editable ``.pth`` because that is the mechanism in the field, and the child is spawned
    by the same function the green direction uses, with the same flags.
    """
    sibling = _a_checkout_that_is_not_this_one(tmp_path / "another-lanes-checkout")

    environment = tmp_path / "an-environment-that-names-it"
    venv.create(environment, with_pip=False)
    site_packages = next(environment.glob("lib/python*/site-packages"))
    (site_packages / "__editable__.another-lane.pth").write_text(f"{sibling / 'src'}\n")

    seen, reported = the_tree_a_child_imports(environment / "bin" / "python")

    assert seen == sibling, (
        "the child did not resolve adcp from the constructed checkout, so the mutation "
        f"never landed and the raise below would prove nothing: {reported!r}"
    )
    with pytest.raises(AssertionError, match="ANOTHER LANE'S CHECKOUT"):
        this_worktree_or_another_lanes(seen, reported)
