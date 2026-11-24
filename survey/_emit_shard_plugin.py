"""Select one SHARD of the collected items, so a subject too big for one process can split.

Loaded with ``-p survey._emit_shard_plugin`` and driven by ``ADCP_EMIT_SHARD=k/n``
(1-based ``k``).  Absent or empty, the plugin does nothing at all -- which is what lets the
BEFORE half of a matched pair run with the plugin present and unaffected.

**WHY THIS EXISTS.**  `make emit-suite` shards per SUBJECT with ``xargs -P EMIT_JOBS``, and
one subject -- ``tests_emit/test_the_grade_is_green.py::test_this_pair_has_no_undeclared_approximation``,
2,641 pair cases -- was measured at 1,286 s of a 1,579 s run at six jobs and 1,382 s of a
1,381 s run at eight.  At eight jobs the run is pole-limited: the harness has idle capacity
and one indivisible subject holds the wall.  `xargs` cannot divide a subject; this can.

**IT CHANGES THE ASSIGNMENT AND NOT WHAT A UNIT IS, which is the whole constraint on it.**
``docs/plan/splitting-the-approximation-subject.md`` measured the axis: 2,641 pairs over
1,020 documents, so the UNIT (a pair) is natural and the ASSIGNMENT of pairs to processes is
arbitrary.  This plugin only deselects: every item keeps its node id, its parametrisation
and what it grades, and the union of the ``n`` shards is exactly the unsharded set with each
item in exactly one shard.  Nothing here reads a document, a pointer or a class, so no shard
can grade a different thing from the whole -- which matters because **equal pass counts
would NOT detect a change in what a unit means**, and that is the failure this docstring
exists to rule out.

**ROUND-ROBIN BY COLLECTION INDEX AND NOT CONTIGUOUS BLOCKS**, because equal COUNTS are not
equal TIME.  Measured over that subject: per-test CPU is median 0.0150 s, p90 0.4010 s,
p99 5.0290 s and **max 51.728 s**, so cost is concentrated in a few pairs.  ``harness.pairs``
returns a stable order grouped by document, so a contiguous block would collect whole
documents together and inherit their skew; striding interleaves them and spreads the
expensive ones across shards.  It is still a proxy for time, and a proxy is all a partition
can be without a committed timing table that goes stale on every schema bump.

**THE DESELECTED ITEMS ARE REPORTED AS DESELECTED**, through ``pytest_deselected``, so a
shard's own report says 2,641 collected and N selected rather than claiming the subject is
smaller than it is.  ``EMIT_REPORT`` sums each subject's ``summary`` across the per-subject
reports, so two shards of one subject add up with no change to the reconciliation.
"""

from __future__ import annotations

import os

import pytest

#: ``k/n``, 1-based.  Absent, empty or malformed means NO sharding -- a plugin that guessed
#: a shard from a bad value could silently run a fraction of a suite and report it green,
#: which is the one failure mode worth refusing outright (see :func:`_shard`).
_ENV = "ADCP_EMIT_SHARD"


def _shard() -> tuple[int, int] | None:
    """``(k, n)`` from the environment, or ``None`` for "do not shard".

    **A MALFORMED VALUE RAISES RATHER THAN DEFAULTING.**  Every other outcome here is a
    fraction of a suite reported as a whole one: ``k`` out of range, ``n`` of zero, a typo
    in a Makefile variable.  ``pytest.UsageError`` fails the run by name at configure time,
    which is the only answer that cannot be mistaken for a pass.
    """
    raw = (os.environ.get(_ENV) or "").strip()
    if not raw:
        return None
    try:
        left, _, right = raw.partition("/")
        k, n = int(left), int(right)
    except ValueError:
        raise pytest.UsageError(f"{_ENV}={raw!r} is not of the form k/n") from None
    if n < 1 or not (1 <= k <= n):
        raise pytest.UsageError(f"{_ENV}={raw!r}: need 1 <= k <= n and n >= 1")
    return k, n


def pytest_report_header(config: pytest.Config) -> str | None:
    """Say which shard ran, so a log cannot be read as a whole-subject run."""
    got = _shard()
    return None if got is None else f"emit shard {got[0]}/{got[1]} of the collected items"


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Keep every ``n``-th item from offset ``k-1``; deselect the rest.

    ``trylast`` so this runs after any other plugin that reorders or filters -- the stride
    is over the FINAL collected order, so two shards of one subject cannot both keep an item
    or both drop it however the order was arrived at.
    """
    got = _shard()
    if got is None:
        return
    k, n = got
    keep = [item for index, item in enumerate(items) if index % n == k - 1]
    dropped = [item for index, item in enumerate(items) if index % n != k - 1]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = keep
