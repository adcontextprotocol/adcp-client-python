"""Per-buy accounting evidence for an immutable reporting adjustment."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from adcp.reporting.evidence import ReportingControlTotalRecord

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from adcp.reporting.ledger.models import ReportingAdjustmentRecord, ReportingObligationRecord


@dataclass(frozen=True, slots=True)
class ReportingMediaBuyDelta:
    """Signed control-total deltas at buy or buy-package grain."""

    media_buy_id: str
    control_total_deltas: tuple[ReportingControlTotalRecord, ...]
    package_id: str | None = None

    def __post_init__(self) -> None:
        if type(self.media_buy_id) is not str or not 1 <= len(self.media_buy_id) <= 500:
            raise ValueError("media buy delta requires a frozen buy ID")
        if self.package_id is not None and (
            type(self.package_id) is not str or not 1 <= len(self.package_id) <= 500
        ):
            raise ValueError("media buy delta requires a frozen package ID")
        if not 1 <= len(self.control_total_deltas) <= 100 or any(
            type(total) is not ReportingControlTotalRecord for total in self.control_total_deltas
        ):
            raise ValueError("media buy deltas require 1–100 typed control totals")
        if len({total.name for total in self.control_total_deltas}) != len(
            self.control_total_deltas
        ):
            raise ValueError("media buy delta control-total names must be unique")
        if any(_decimal(total.value)[0] == 0 for total in self.control_total_deltas):
            raise ValueError("media buy delta entries require nonzero control totals")
        object.__setattr__(self, "control_total_deltas", tuple(self.control_total_deltas))

    def to_wire(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "media_buy_id": self.media_buy_id,
            "control_total_deltas": [total.to_wire() for total in self.control_total_deltas],
        }
        if self.package_id is not None:
            result["package_id"] = self.package_id
        return result

    @classmethod
    def from_wire(cls, value: object) -> ReportingMediaBuyDelta:
        if (
            not isinstance(value, dict)
            or not {
                "media_buy_id",
                "control_total_deltas",
            }
            <= value.keys()
        ):
            raise ValueError("invalid retained media buy delta")
        totals = value["control_total_deltas"]
        if not isinstance(totals, list):
            raise ValueError("invalid retained media buy delta")
        return cls(
            media_buy_id=value["media_buy_id"],
            package_id=value.get("package_id"),
            control_total_deltas=tuple(
                ReportingControlTotalRecord.from_wire(item) for item in totals
            ),
        )


def _decimal(value: str) -> tuple[int, int]:
    negative = value.startswith("-")
    integer, _, fraction = value.removeprefix("-").partition(".")
    coefficient = int(integer + fraction)
    return (-coefficient if negative else coefficient), len(fraction)


def _add(left: tuple[int, int], right: tuple[int, int]) -> tuple[int, int]:
    scale = max(left[1], right[1])
    return (
        left[0] * 10 ** (scale - left[1]) + right[0] * 10 ** (scale - right[1]),
        scale,
    )


def validate_media_buy_deltas(
    deltas: Sequence[ReportingMediaBuyDelta] | None,
    totals: Sequence[ReportingControlTotalRecord] | None,
    *,
    media_buy_ids: Iterable[str],
    package_ids: Iterable[str],
    package_grain: bool,
) -> None:
    """Check frozen scope, grain and exact signed sums without rounding."""
    if deltas is None:
        return
    if not 1 <= len(deltas) <= 1000 or totals is None:
        raise ValueError("media buy deltas require typed aggregate totals")
    allowed_buys = frozenset(media_buy_ids)
    allowed_packages = frozenset(package_ids)
    aggregate = {total.name: total for total in totals}
    if len(aggregate) != len(totals):
        raise ValueError("aggregate control-total names must be unique")
    if any(len(total.value) > 255 for total in totals):
        raise ValueError("aggregate control-total value exceeds the schema limit")
    sums: dict[str, tuple[int, int]] = {}
    seen: set[str] = set()
    for entry in deltas:
        if type(entry) is not ReportingMediaBuyDelta:
            raise ValueError("media buy deltas require immutable typed entries")
        if entry.media_buy_id not in allowed_buys:
            raise ValueError("media buy delta names a buy outside frozen scope")
        if package_grain != (entry.package_id is not None) or (
            entry.package_id is not None and entry.package_id not in allowed_packages
        ):
            raise ValueError("media buy delta package is outside frozen report grain")
        key = entry.package_id if entry.package_id is not None else entry.media_buy_id
        if key in seen:
            raise ValueError("duplicate media buy delta scope")
        seen.add(key)
        if not any(_decimal(total.value)[0] != 0 for total in entry.control_total_deltas):
            raise ValueError("media buy delta must change at least one control total")
        for total in entry.control_total_deltas:
            if len(total.value) > 255:
                raise ValueError("media buy delta value exceeds the schema limit")
            expected = aggregate.get(total.name)
            if expected is None or (
                total.value_type,
                total.unit,
            ) != (expected.value_type, expected.unit):
                raise ValueError("media buy delta control total differs from aggregate declaration")
            sums[total.name] = _add(sums.get(total.name, (0, 0)), _decimal(total.value))
    if any(
        _add(sums.get(name, (0, 0)), (-_decimal(total.value)[0], _decimal(total.value)[1]))[0] != 0
        for name, total in aggregate.items()
    ):
        raise ValueError("media buy deltas must sum exactly to aggregate control totals")


def validate_adjustment_media_buy_deltas(
    adjustment: ReportingAdjustmentRecord, obligation: ReportingObligationRecord
) -> None:
    """Validate the optional breakdown against the target's frozen denominator."""
    coverage = obligation.coverage
    packages = (
        coverage.covered_package_ids
        if coverage is not None
        else obligation.package_ids if obligation.coverage_status == "full" else ()
    )
    validate_media_buy_deltas(
        adjustment.media_buy_deltas,
        adjustment.managed_control_total_deltas,
        media_buy_ids=(
            (*coverage.fully_covered_media_buy_ids, *coverage.partially_covered_media_buy_ids)
            if coverage is not None
            else obligation.media_buy_ids if obligation.coverage_status == "full" else ()
        ),
        package_ids=packages,
        package_grain=bool(obligation.package_ids),
    )
