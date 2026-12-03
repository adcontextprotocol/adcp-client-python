"""``survey/union-census-3.2.tsv`` is what a fresh run of the census says.

**AN UNGATED CENSUS IS A CENSUS THAT COLLAPSES IN SILENCE, AND THIS ONE DID.**
``survey/union_census.py`` bucketed all 656 occurrences into ``G`` from
``2801997b9`` until 2026-12-03 -- the whole table, every row -- while
``survey/union-census-3.2.tsv`` went on reading the pre-break distribution. The
instrument and its own artifact disagreed completely and nothing said so, because
nothing ran ``--check``.

The break was one rebound name. ``branches`` held the branch NODES and was
reassigned to ``branch_pointers(...)``, a ``frozenset[str]``; ``object_ish``'s own
``isinstance(branch, Mapping)`` guard is ``False`` for a ``str``, so every
occurrence fell past every bucket to the last. Three node-readers were reading
strings (``object_ish``, the ``title`` count, :func:`const_keyed`) while two
pointer-readers were correct, which is why the figures did not merely shift -- they
went to zero. It came in with *"refactor(words): the census says branch, including
its column name"*, the second time a word sweep over this repository has produced a
silently-false reading: the first was an always-false ``len(branches) !=
len(branches)`` that cost 476 pairs.

**SO THE CLAUSE IS THE INSTRUMENT'S OWN ``--check``, AND NOT A RESTATEMENT OF ITS
RULES.** The census decides its seven buckets in ``bucket_of`` and that function is
the authority; a test that re-derived the buckets would be a second implementation
to disagree with the first. What this gates is the one property a reader of the
committed artifact depends on -- that it is what the instrument says TODAY -- plus
the collapse itself, which is cheap to name and was the actual failure.
"""

from __future__ import annotations

import collections
import csv
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TSV = REPO / "survey" / "union-census-3.2.tsv"
BUNDLE = REPO / "schemas" / "cache" / "3.2"

#: Read from the instrument, never restated: :data:`survey.union_census.SHAPES` is the one
#: place a bucket's letter and its NAME are paired, and a copy here would be a second
#: spelling to disagree with it.  The clauses below speak in the names, because "every
#: occurrence is `oneOf/no-class-at-the-node`" is a sentence and "every occurrence is C" is
#: not -- which is the whole reason the column exists.
from survey.union_census import SHAPES  # noqa: E402


def _rows() -> list[dict[str, str]]:
    lines = [line for line in TSV.read_text().splitlines() if not line.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


@pytest.mark.skipif(not BUNDLE.is_dir(), reason="the pinned bundle is not in this checkout")
def test_the_committed_census_is_what_a_fresh_run_says() -> None:
    """``--check`` is the instrument's own comparison, so this clause runs it.

    Not a re-derivation: ``bucket_of`` is the authority on the buckets and a second
    reading of its rules here would be a thing to disagree with it.  The artifact is
    re-recorded by running the instrument with ``--tsv survey/union-census-3.2.tsv``.
    """
    done = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "survey",
            "union",
            "--bundle",
            str(BUNDLE),
            "--tsv",
            str(TSV),
            "--check",
        ],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, (
        "survey/union-census-3.2.tsv is not what a fresh census says. Re-record it with\n"
        "    python -m survey union --bundle schemas/cache/3.2 "
        "--tsv survey/union-census-3.2.tsv\n"
        "and READ THE DIFF rather than committing it: a bucket moving is a change in what "
        "we emit at a union, which is a finding and not churn.\n\n"
        f"{done.stdout[-2000:]}\n{done.stderr[-2000:]}"
    )


def test_the_census_has_not_collapsed_into_one_bucket() -> None:
    """More than one bucket is occupied -- the shape of the failure this file exists for.

    Stated as its own clause because it is the cheap half: ``--check`` above catches a
    collapse too, but only once somebody re-records, and for three weeks nobody did.
    This one reddens on the COMMITTED artifact alone, with no bundle and no run, so a
    checkout that cannot reach the bundle still carries the guard.
    """
    rows = _rows()
    assert rows, f"{TSV} holds no rows"
    counted = collections.Counter(row["shape"] for row in rows)
    unknown = set(counted) - set(SHAPES.values())
    assert not unknown, f"shape(s) no SHAPES entry names: {unknown}"
    assert len(counted) > 1, (
        f"every one of {len(rows)} occurrences is {next(iter(counted))!r}. "
        "The census partitions by SHAPE and the bundle states several, so one bucket "
        "holding all of them is the instrument reading the wrong thing -- which is "
        "exactly what a rebound `branches` did from 2801997b9 to 2026-12-03."
    )


def test_every_occurrence_carries_a_bucket() -> None:
    """The seven partition: no row is unbucketed.

    ``bucket_of``'s own docstring claims it ("Every row therefore gets exactly one
    bucket and no row gets none"), and a claim a function makes about itself is worth
    one assertion over the artifact it produced.
    """
    missing = [
        row
        for row in _rows()
        if not (row.get("bucket") or "").strip() or not (row.get("shape") or "").strip()
    ]
    assert not missing, (
        f"{len(missing)} occurrence(s) carry no bucket or no shape, e.g. {missing[:2]}"
    )
