"""Shared data-through precision rules for reporting evidence."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

ReportingDataThroughPrecision = Literal["exact", "lower_bound", "unknown"]


def resolve_data_through_precision(
    data_through: datetime | None,
    precision: ReportingDataThroughPrecision | None,
) -> ReportingDataThroughPrecision:
    """Resolve the compatibility default and validate its timestamp pairing."""
    if precision is None:
        return "exact" if data_through is not None else "unknown"
    if precision not in {"exact", "lower_bound", "unknown"}:
        raise ValueError("data_through_precision must be exact, lower_bound, or unknown")
    if precision == "unknown":
        if data_through is not None:
            raise ValueError("unknown data_through_precision requires data_through to be null")
    elif data_through is None:
        raise ValueError(f"{precision} data_through_precision requires data_through")
    return precision
