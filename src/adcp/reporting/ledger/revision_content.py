"""Exact revision reads: serve owed content only when it matches its binding.

AdCP ``revision_unreadable``: when a seller cannot serve or verify the content
of a revision it still owes -- its stored rows are missing or no longer
reproduce ``revision_content_sha256`` -- it opens a ``REVISION_UNREADABLE``
issue naming the revision and each affected obligation, and exact reads return
``SERVICE_UNAVAILABLE``: never ``REFERENCE_NOT_FOUND`` and never rows that fail
the binding.

The issue is projected from the revision's ``readable`` flag (see
:mod:`adcp.reporting.ledger.health`). An exact read that finds the content
missing or contradicting its binding records that, so the issue opens on the
next status read instead of waiting for an operator to notice. A transient
provider failure is not evidence the content is lost and records nothing.
The issue retires when the seller restores the content and sets the revision
readable again.
"""

from __future__ import annotations

import logging
from typing import Any

from adcp.reporting.ledger.models import ReportingRevisionRecord
from adcp.reporting.ledger.row_storage_errors import ReportingRowStoreError
from adcp.reporting.ledger.store import ReportingRowPage

__all__ = [
    "CONTENT_LOST_CODES",
    "check_revision_page",
    "record_unreadable_content",
    "require_readable_revision",
    "verify_revision_content",
]

logger = logging.getLogger(__name__)

#: Row-store failures that say the owed content is gone or no longer matches
#: its binding, as opposed to a provider that is temporarily unreachable.
#: ``ROWS_EXPIRED`` is excluded: content past retention is no longer owed.
CONTENT_LOST_CODES = frozenset({"ROWS_INTEGRITY_FAILED", "ROWS_UNAVAILABLE"})

# The largest row page every ledger store accepts (`revision_row_offset`).
_VERIFY_PAGE = 500


def require_readable_revision(revision: ReportingRevisionRecord) -> None:
    """Refuse a revision already known to be unreadable, before reading rows."""
    if not revision.readable:
        raise ReportingRowStoreError("ROWS_UNAVAILABLE", "revision content is unreadable")


def check_revision_page(revision: ReportingRevisionRecord, page: ReportingRowPage) -> None:
    """A page must belong to the revision and agree with its committed row count."""
    if (
        page.reporting_revision_id != revision.reporting_revision_id
        or page.total_count != revision.row_count
    ):
        raise ReportingRowStoreError(
            "ROWS_INTEGRITY_FAILED", "revision rows do not cover the committed row count"
        )


async def verify_revision_content(
    store: Any, revision: ReportingRevisionRecord, first: ReportingRowPage
) -> None:
    """Reproduce ``revision_content_sha256`` from every stored row.

    ``first`` is the page already read from the start of the revision; the
    rest are read here. Raises ``ROWS_INTEGRITY_FAILED`` when the rows do not
    reproduce the binding.
    """
    from adcp.reporting.ledger.producer import recompute_revision_content_sha256

    check_revision_page(revision, first)
    rows: list[dict[str, Any]] = [dict(row) for row in first.rows]
    page = first
    while page.has_more:
        page = await store.read_revision_rows(
            account_id=revision.account_id,
            reporting_revision_id=revision.reporting_revision_id,
            cursor=page.cursor,
            limit=_VERIFY_PAGE,
        )
        check_revision_page(revision, page)
        rows.extend(dict(row) for row in page.rows)
    if (
        len(rows) != revision.row_count
        or recompute_revision_content_sha256(revision, rows) != revision.revision_content_sha256
    ):
        raise ReportingRowStoreError(
            "ROWS_INTEGRITY_FAILED", "revision rows do not reproduce the committed binding"
        )


async def record_unreadable_content(
    store: Any, revision: ReportingRevisionRecord, error: BaseException
) -> None:
    """Mark ``revision`` unreadable when ``error`` shows its content is lost.

    Best effort: the read still answers ``SERVICE_UNAVAILABLE`` if recording
    fails, and a revision already marked unreadable is left as it is.
    """
    if not revision.readable:
        return
    if not isinstance(error, ReportingRowStoreError) or error.code not in CONTENT_LOST_CODES:
        return
    setter = getattr(store, "set_revision_readable", None)
    if setter is None:
        return
    try:
        await setter(
            account_id=revision.account_id,
            reporting_revision_id=revision.reporting_revision_id,
            readable=False,
        )
    except Exception:
        logger.warning("could not record unreadable reporting revision content", exc_info=True)
