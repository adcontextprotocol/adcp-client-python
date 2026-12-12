"""An interrupted patch leaves its staged entries, and the next miss must reclaim them.

``codegen.patch.BUILD`` stages ``<key>.<pid>.tmp`` plus one directory per intermediate patch
set, and removes the intermediates only after the final ``os.replace``. A killed suite, a
timeout or a crash skips all of that. Measured 2026-12-12 over ``.adcp-cache/patched-bundle``:
**1,718 of 1,941 entries were abandoned, 106.0 GiB**, against 223 real ones. A root filesystem
filling up is what makes an unrelated test fail with ``No space left on device``, which
happened three times in one day and read as a code regression each time.

So the behaviour graded here is not tidiness. It is that the store cannot grow without bound,
and that reclaiming never touches an entry a live run is holding.
"""

from __future__ import annotations

import os
from pathlib import Path

from codegen.patch import reclaim

#: A key is 64 hex characters, and the reclaim matches on that form rather than on a
#: directory listing, so a file that merely looks adjacent is left alone.
KEY = "a" * 64

#: No process has this id. Asked of ``/proc`` rather than with a signal, so the check needs no
#: permission to the process it asks about.
GONE = 999999


def _entry(root: Path, name: str, *, directory: bool) -> Path:
    at = root / name
    at.mkdir() if directory else at.write_text("x")
    return at


def test_an_abandoned_stage_goes_and_a_live_one_stays(tmp_path: Path) -> None:
    """The PID in the name decides, and nothing else does."""
    abandoned = [
        _entry(tmp_path, f"{KEY}.{GONE}.tmp", directory=True),
        _entry(tmp_path, f"{KEY}.{GONE}.tmp.0", directory=True),
        _entry(tmp_path, f"{KEY}.{GONE}.tmp.provenance.json", directory=False),
    ]
    kept = [
        # A worktree whose patch is in progress. The store is shared, so this is the
        # entry a careless sweep destroys and the build it breaks is someone else's.
        _entry(tmp_path, f"{KEY}.{os.getpid()}.tmp", directory=True),
        # A materialised bundle under its own key, and a held answer beside it.
        _entry(tmp_path, KEY, directory=True),
        _entry(tmp_path, f"{KEY}.pickle", directory=False),
    ]

    assert reclaim(tmp_path) == len(abandoned)
    assert not any(at.exists() for at in abandoned)
    assert all(at.exists() for at in kept)


def test_reclaiming_an_empty_or_missing_directory_is_not_an_error(tmp_path: Path) -> None:
    """Housekeeping must not be able to fail a build.

    The first run against a fresh cache finds no directory at all, and the sweep runs on the
    miss path immediately before a 25-minute patch -- so a raise here turns an empty cache
    into a failed emission.
    """
    assert reclaim(tmp_path) == 0
    assert reclaim(tmp_path / "never-created") == 0


def test_a_name_that_is_not_a_staged_entry_is_left_alone(tmp_path: Path) -> None:
    """Only ``<64 hex>.<pid>.tmp`` is this function's business.

    The cache root holds the materialised bundles themselves, and a sweep keyed on ``.tmp``
    anywhere in the name, or on age, reaches them.
    """
    others = [
        _entry(tmp_path, "not-a-key.1.tmp", directory=True),
        _entry(tmp_path, f"{KEY}.tmp", directory=True),
        _entry(tmp_path, f"{KEY}.{GONE}.pickle", directory=False),
        _entry(tmp_path, "tmp", directory=True),
    ]
    assert reclaim(tmp_path) == 0
    assert all(at.exists() for at in others)
