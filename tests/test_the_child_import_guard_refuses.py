"""The root ``conftest.py`` guard refuses a foreign ``adcp``, and says so in both directions.

**A GUARD WITH NO GUARD IS THE THING IT REPLACED.** ``conftest.py`` exists because
``tests_emit/test_a_child_imports_this_worktree.py`` was red in every lane but the main
checkout and nobody read it; adding an unexercised refusal in its place would be the same
mistake one layer up. So this grades the refusal itself, both ways, the way that clause
grades its own reading.

Neither direction spawns a child or touches an environment: the probe is
``the_tree_a_child_imports`` and the clause above already proves THAT reading against a real
constructed ``.pth``. What is under test here is the DECISION the guard makes once the probe
has answered -- refuse, or note and continue -- so the probe is substituted and the decision
is what runs.
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]


def _guard():
    """The root ``conftest.py``, imported under a name of its own.

    By path and not by ``import conftest``: pytest has already loaded the root conftest as a
    plugin under its own internal name, and importing it again by that name would hand back
    the loaded instance with the real probe bound. A separate module object is what lets a
    substitution here be local to this test.
    """
    spec = importlib.util.spec_from_file_location("_root_conftest", REPO / "conftest.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_foreign_checkout_refuses_the_session(monkeypatch: pytest.MonkeyPatch) -> None:
    """A child reading another checkout is a ``UsageError`` naming the fix.

    ``UsageError`` and not any exception: it is what makes pytest print the text as an
    ERROR and exit 4 rather than report ``INTERNALERROR ... caught unexpected SystemExit``,
    which is how the first version read and is a message that invites a workaround.
    """
    guard = _guard()
    foreign = pathlib.Path("/srv/ws/another-lanes-checkout")
    monkeypatch.setattr(
        guard,
        "_the_tree_a_child_reads",
        lambda: (foreign, str(foreign / "src" / "adcp" / "__init__.py")),
    )
    monkeypatch.delenv(guard.OVERRIDE, raising=False)

    with pytest.raises(pytest.UsageError) as raised:
        guard.pytest_configure(config=None)

    said = str(raised.value)
    assert "ANOTHER CHECKOUT'S adcp" in said
    # The fix has to be IN the message: a refusal a reader has to go looking for the answer
    # to is the shape that produced four wrong figures.
    assert "scripts/worktree_env.sh" in said, "the refusal does not name the fix"
    assert guard.OVERRIDE in said, "the refusal does not name its own override"
    assert str(foreign) in said, "the refusal does not name the tree the child actually read"


def test_the_override_turns_it_into_a_note(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """With the word set, the session continues and the banner is still printed.

    Both halves matter. Continuing is what keeps a deliberate measurement through the shared
    environment possible; printing anyway is what keeps it from being silent, so the run's own
    output says no figure in it belongs to this tree.
    """
    guard = _guard()
    foreign = pathlib.Path("/srv/ws/another-lanes-checkout")
    monkeypatch.setattr(
        guard,
        "_the_tree_a_child_reads",
        lambda: (foreign, str(foreign / "src" / "adcp" / "__init__.py")),
    )
    monkeypatch.setenv(guard.OVERRIDE, "1")

    guard.pytest_configure(config=None)

    printed = capsys.readouterr().out
    assert "ANOTHER CHECKOUT'S adcp" in printed, "the override made the hazard silent"
    assert "NOTE" in printed


def test_this_worktree_is_silent(monkeypatch: pytest.MonkeyPatch) -> None:
    """A child reading THIS worktree raises nothing and prints nothing.

    The green direction, and the one that says the guard will not fire for a lane that has
    run ``scripts/worktree_env.sh`` -- without which the refusal would be unconditional and
    the override the only way to work, which is a guard nobody can satisfy.
    """
    guard = _guard()
    monkeypatch.setattr(
        guard,
        "_the_tree_a_child_reads",
        lambda: (guard.WORKTREE, str(guard.WORKTREE / "src" / "adcp" / "__init__.py")),
    )
    monkeypatch.delenv(guard.OVERRIDE, raising=False)
    guard.pytest_configure(config=None)


def test_an_unanswerable_probe_does_not_refuse(monkeypatch: pytest.MonkeyPatch) -> None:
    """Where the probe cannot answer, the guard stays out of the way.

    An environment with no importable ``adcp`` at all, or a ``tests_emit`` that does not
    import, is someone else's failure and reddens at the first test that needs one -- with a
    better message than this guard could write. Converting it into a refusal here would make
    this file the reporter of every unrelated environment fault.
    """
    guard = _guard()
    monkeypatch.setattr(guard, "_the_tree_a_child_reads", lambda: None)
    monkeypatch.delenv(guard.OVERRIDE, raising=False)
    guard.pytest_configure(config=None)
