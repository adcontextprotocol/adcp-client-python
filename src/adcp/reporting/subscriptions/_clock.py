"""The period calendar shared by subscription coverage on both sides of the wire.

``core/reporting-schedule.json`` ``period_generation``: every boundary is
calculated directly from the schedule's origin and the interval ordinal by
multiplying each ISO 8601 duration component by the ordinal and applying
years, months, days, hours, minutes, then seconds.

* Origins: ``utc`` counts from 1970-01-01T00:00:00Z; ``account_timezone`` and
  ``source_timezone`` from local midnight on 1970-01-01 in their zone;
  ``billing_cycle`` from its explicit ``period_anchor`` expressed in its zone.
* Years, months and days are local civil arithmetic in the zone. The day is
  clamped from the origin's day (a March 31 anchor gives February 28, then
  March 31 again). A nonexistent local time advances by the gap; an ambiguous
  one takes the earlier instant.
* Hours, minutes and seconds are exact elapsed time added after the civil part,
  so ``PT24H`` differs from ``P1D`` across a DST change. The spec does not say
  whether time components are civil; this matches the TypeScript SDK
  (adcontextprotocol/adcp-client#3505), so both SDKs derive identical periods.
* A zero-length period (a skipped civil date) is never a period.
* Sub-daily local periods (adcp#8588): under ``account_timezone``,
  ``source_timezone`` or ``billing_cycle`` alignment, a duration of hours,
  minutes and seconds only MUST divide 24 hours, and its boundaries are the
  instants whose local wall-clock time is a whole multiple of the duration
  after local midnight, counted afresh each local day. A nonexistent wall time
  yields no boundary and a repeated one yields one boundary per offset, so a
  23-hour DST day has 23 hourly periods and a 25-hour day 25. Local durations
  cannot mix date and time components.
* Day start (3.3.0-beta.3, adcp#8622): each local date's first instant is
  always a boundary of a local schedule, local midnight or the first instant
  after a DST gap at midnight (Havana, Santiago, Cairo). Days therefore nest
  in every sub-daily schedule and ``PT24H`` equals ``P1D``.
* ``billing_cycle`` needs a date component: a sub-daily duration would restart
  at each local midnight and ignore its anchor, so it is refused.

The ledger's ``ReportingScheduleSpec`` treats every component as civil time and
defaults an anchorless civil schedule to the UTC epoch in local time; this
calendar does neither.
"""

from __future__ import annotations

import calendar as _calendar
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from adcp.exceptions import ADCPError, RecoveryLiteral

UTC = timezone.utc

#: COVERAGE_INPUT_INCOMPLETE and COVERAGE_INPUT_INVALID details, from the
#: spec's frozen error-codes.json (vocabulary_version 1).
COVERAGE_INPUT_DETAILS = frozenset(
    {
        "missing_account_timezone",
        "missing_source_timezone",
        "missing_previous_timezone",
        "missing_standard_dimensions",
        "missing_status_retention_days",
        "missing_version_configuration",
        "missing_destination_method",
        "invalid_timezone",
        "invalid_period_duration",
        "invalid_instant",
        "invalid_input",
    }
)


class CoverageInputError(ADCPError, ValueError):
    """Coverage cannot be computed from this input (spec ``error-codes.json``).

    ``code`` is ``COVERAGE_INPUT_INCOMPLETE`` when the input lacks a value the
    rule needs and ``COVERAGE_INPUT_INVALID`` when a value is malformed;
    ``detail`` names the cause. ``recovery`` is ``correctable``. It is a
    local computation, so ``dispatched`` is not set. It stays a
    ``ValueError`` for callers that already catch one.
    """

    recovery: RecoveryLiteral | None = "correctable"

    def __init__(self, detail: str, message: str) -> None:
        if detail not in COVERAGE_INPUT_DETAILS:
            raise AssertionError(f"unknown coverage input detail {detail!r}")
        super().__init__(message)
        self.detail = detail
        self.code = (
            "COVERAGE_INPUT_INCOMPLETE"
            if detail.startswith("missing_")
            else "COVERAGE_INPUT_INVALID"
        )

    @classmethod
    def budget_exceeded(cls, budget: str, message: str) -> CoverageInputError:
        """``COVERAGE_BUDGET_EXCEEDED``: ``budget`` is ``max_periods`` or ``max_iterations``."""
        if budget not in {"max_periods", "max_iterations"}:
            raise AssertionError(f"unknown coverage budget {budget!r}")
        error = cls.__new__(cls)
        super(CoverageInputError, error).__init__(message)
        error.detail = budget
        error.code = "COVERAGE_BUDGET_EXCEEDED"
        return error


_DURATION = re.compile(r"P(?:(\d+)Y)?(?:(\d+)M)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?")
_SLA = re.compile(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?")


def utc_instant(value: datetime, *, field: str = "timestamp") -> datetime:
    """Return ``value`` in UTC, refusing naive datetimes."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise CoverageInputError("invalid_instant", f"{field} must be timezone-aware")
    return value.astimezone(UTC)


@lru_cache(maxsize=1)
def _iana_zones() -> frozenset[str]:
    return frozenset(available_timezones())


def require_zone(name: str | None, *, field: str = "timezone") -> ZoneInfo:
    """A recognized IANA zone; numeric offsets, unknown names and keys that are
    not IANA zone names (``posixrules``, ``right/UTC``, ``posix/...``) are refused."""
    if not name:
        detail = (
            "missing_source_timezone"
            if "source" in field
            else "missing_previous_timezone" if "previous" in field else "missing_account_timezone"
        )
        raise CoverageInputError(detail, f"{field} is required. Supply the IANA zone name.")
    if name[0] in "+-" or name[0].isdigit() or name not in _iana_zones():
        raise CoverageInputError(
            "invalid_timezone",
            f"{field} {name!r} is not a recognized IANA timezone. Use an IANA zone name; "
            "a numeric offset is not one.",
        )
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise CoverageInputError(
            "invalid_timezone", f"{field} {name!r} is not a recognized IANA timezone"
        ) from error


def parse_period_duration(value: str) -> tuple[int, int, int, int]:
    """``(years, months, days, seconds)`` of a strictly positive duration."""
    match = _DURATION.fullmatch(value)
    if match is None or value in {"P", "PT"} or value.endswith("T"):
        raise CoverageInputError(
            "invalid_period_duration",
            f"{value!r} is not a schedule period_duration. Use Y, M and D date and H, M "
            "and S time components; there is no W designator (a week is P7D).",
        )
    years, months, days, hours, minutes, seconds = (int(item or 0) for item in match.groups())
    exact = hours * 3600 + minutes * 60 + seconds
    if not (years or months or days or exact):
        raise CoverageInputError("invalid_period_duration", "period_duration must be positive")
    return years, months, days, exact


def parse_delivery_sla(value: str) -> timedelta:
    """A non-negative ``delivery_sla`` as exact elapsed time (days are 24 hours).

    A ``delivery_sla`` with years or months, which the offering schema allows,
    has no agreed arithmetic across SDKs and is refused.
    """
    match = _SLA.fullmatch(value)
    if match is None or value in {"P", "PT"} or value.endswith("T"):
        raise ValueError(
            f"delivery_sla {value!r} is not supported: use days, hours, minutes and "
            "seconds only (years and months have no agreed arithmetic)"
        )
    days, hours, minutes, seconds = (int(item or 0) for item in match.groups())
    return timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)


def _resolve(local: datetime, zone: ZoneInfo) -> datetime:
    """Local civil time to an instant: a gap advances, a fold takes the earlier."""
    return local.replace(tzinfo=zone, fold=0).astimezone(UTC)


def _add_months(local: datetime, months: int, origin_day: int) -> datetime:
    index = local.year * 12 + (local.month - 1) + months
    year, month = divmod(index, 12)
    month += 1
    day = min(origin_day, _calendar.monthrange(year, month)[1])
    return local.replace(year=year, month=month, day=day)


@dataclass(frozen=True)
class PeriodCalendar:
    """Ordered half-open periods of one schedule in one zone."""

    period_duration: str
    zone_name: str
    origin: datetime  # naive local civil time
    delivery_sla: timedelta = timedelta(0)
    #: Local alignment (anything but ``utc``): sub-daily durations restart at
    #: each local midnight (adcp#8588).
    local: bool = False
    _parts: tuple[int, int, int, int] = field(init=False, repr=False, compare=False)
    _zone: ZoneInfo = field(init=False, repr=False, compare=False)
    _approx: float = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        parts = parse_period_duration(self.period_duration)
        object.__setattr__(self, "_parts", parts)
        object.__setattr__(self, "_zone", require_zone(self.zone_name))
        if self.origin.tzinfo is not None:
            raise ValueError("origin is local civil time and must be naive")
        years, months, days, exact = parts
        if self.local and exact and (years or months or days):
            raise CoverageInputError(
                "invalid_period_duration",
                f"period_duration {self.period_duration!r} mixes date and time components, "
                "which a local alignment does not allow",
            )
        if self.local and exact and not (years or months or days) and 86400 % exact:
            raise CoverageInputError(
                "invalid_period_duration",
                f"period_duration {self.period_duration!r} must divide 24 hours "
                "under a local alignment",
            )
        approx = years * 365.2425 * 86400 + months * 30.436875 * 86400 + days * 86400 + exact
        object.__setattr__(self, "_approx", approx)

    @classmethod
    def for_schedule(
        cls,
        *,
        period_duration: str,
        delivery_sla: str,
        zone_name: str,
        anchor: datetime | None = None,
        local: bool = False,
    ) -> PeriodCalendar:
        """``anchor`` is an instant (``billing_cycle``); otherwise local midnight 1970-01-01.

        ``local`` marks an ``account_timezone``, ``source_timezone`` or
        ``billing_cycle`` schedule.
        """
        zone = require_zone(zone_name)
        origin = (
            utc_instant(anchor, field="period_anchor").astimezone(zone).replace(tzinfo=None)
            if anchor is not None
            else datetime(1970, 1, 1)
        )
        return cls(
            period_duration, zone_name, origin, parse_delivery_sla(delivery_sla), local=local
        )

    @property
    def _subdaily_local(self) -> bool:
        years, months, days, exact = self._parts
        return self.local and bool(exact) and not (years or months or days)

    @lru_cache(maxsize=2048)
    def _day_start(self, day: date) -> datetime:
        return _resolve(datetime.combine(day, time()), self._zone)

    @lru_cache(maxsize=2)
    def _day_boundaries(self, day: date) -> tuple[datetime, ...]:
        """Every boundary on one local date: its day start, then wall-clock multiples
        of the duration after local midnight.

        The day start is local midnight, or the first instant after a DST gap
        at midnight. A civil date skipped in full has no boundaries.
        """
        step = self._parts[3]
        midnight = datetime.combine(day, time())
        day_start = self._day_start(day)
        found: set[datetime] = set()
        if day_start.astimezone(self._zone).date() == day:
            found.add(day_start)
        for index in range(86400 // step):
            wall = midnight + timedelta(seconds=index * step)
            for fold in (0, 1):
                instant = wall.replace(tzinfo=self._zone, fold=fold).astimezone(UTC)
                if instant.astimezone(self._zone).replace(tzinfo=None) == wall:
                    found.add(instant)
        return tuple(sorted(found))

    @lru_cache(maxsize=2048)
    def _offset_transitions(self, day: date) -> tuple[tuple[datetime, timedelta, timedelta], ...]:
        anchor = self._day_start(day)
        minimum = datetime.min.replace(tzinfo=UTC)
        maximum = datetime.max.replace(tzinfo=UTC)
        horizon = timedelta(days=2)
        lower = minimum if anchor - minimum < horizon else anchor - horizon
        upper = maximum if maximum - anchor < horizon else anchor + horizon
        interval = timedelta(minutes=30)
        transitions: list[tuple[datetime, timedelta, timedelta]] = []
        previous = lower
        previous_offset = previous.astimezone(self._zone).utcoffset()
        assert previous_offset is not None
        while previous < upper:
            probe = min(previous + interval, upper)
            probe_offset = probe.astimezone(self._zone).utcoffset()
            assert probe_offset is not None
            if probe_offset != previous_offset:
                low, high = previous, probe
                while high - low > timedelta(seconds=1):
                    seconds = int((high - low).total_seconds()) // 2
                    middle = low + timedelta(seconds=seconds)
                    if middle.astimezone(self._zone).utcoffset() == previous_offset:
                        low = middle
                    else:
                        high = middle
                transitions.append((high, previous_offset, probe_offset))
            previous = probe
            previous_offset = probe_offset
        return tuple(transitions)

    @staticmethod
    def _grid_points_in_interval(
        midnight: datetime,
        following_midnight: datetime,
        interval_start: datetime,
        interval_end: datetime,
        step: timedelta,
    ) -> int:
        lower = max(midnight, interval_start)
        upper = min(following_midnight, interval_end)
        if lower >= upper:
            return 0
        microsecond = timedelta(microseconds=1)
        step_units = step // microsecond
        lower_units = (lower - midnight) // microsecond
        upper_units = (upper - midnight) // microsecond
        first = (lower_units + step_units - 1) // step_units
        after_last = (upper_units + step_units - 1) // step_units
        return after_last - first

    def _transition_day_boundary_count(self, day: date) -> int:
        midnight = datetime.combine(day, time())
        following_midnight = midnight + timedelta(days=1)
        step = timedelta(seconds=self._parts[3])
        count = 86400 // self._parts[3]
        for transition, old_offset, new_offset in self._offset_transitions(day):
            old_wall = (transition + old_offset).replace(tzinfo=None)
            new_wall = (transition + new_offset).replace(tzinfo=None)
            if new_wall > old_wall:
                count -= self._grid_points_in_interval(
                    midnight, following_midnight, old_wall, new_wall, step
                )
            else:
                count += self._grid_points_in_interval(
                    midnight, following_midnight, new_wall, old_wall, step
                )
        day_start = self._day_start(day).astimezone(self._zone).replace(tzinfo=None)
        if day_start.date() == day and (day_start - midnight) % step:
            count += 1
        return count

    @lru_cache(maxsize=2048)
    def _ordinary_day_start(self, day: date) -> datetime | None:
        day_start = self._day_start(day)
        if day_start.astimezone(self._zone).date() != day or day == date.max:
            return None
        if self._day_start(day + timedelta(days=1)) - day_start != timedelta(days=1):
            return None
        return day_start

    @lru_cache(maxsize=2048)
    def _boundary_count(self, day: date) -> int:
        slots = 86400 // self._parts[3]
        if self._ordinary_day_start(day) is not None:
            return slots
        return self._transition_day_boundary_count(day)

    @lru_cache(maxsize=1024)
    def _year_boundary_count(self, year: int) -> int:
        cursor = date(year, 1, 1)
        following_year = date(year + 1, 1, 1)
        count = 0
        while cursor < following_year:
            count += self._boundary_count(cursor)
            cursor += timedelta(days=1)
        return count

    @lru_cache(maxsize=2048)
    def _boundaries_before_year(self, year: int) -> int:
        origin_year = self.origin.year
        if year >= origin_year:
            return sum(self._year_boundary_count(item) for item in range(origin_year, year))
        return -sum(self._year_boundary_count(item) for item in range(year, origin_year))

    @lru_cache(maxsize=4096)
    def _boundaries_since_year_start(self, day: date) -> int:
        cursor = date(day.year, 1, 1)
        count = 0
        while cursor < day:
            count += self._boundary_count(cursor)
            cursor += timedelta(days=1)
        return count

    @lru_cache(maxsize=4096)
    def _boundaries_before_day(self, day: date) -> int:
        origin = self.origin.date()
        return (
            self._boundaries_before_year(day.year)
            + self._boundaries_since_year_start(day)
            - self._boundaries_since_year_start(origin)
        )

    def _local_boundary(self, ordinal: int) -> datetime:
        slots = 86400 // self._parts[3]
        day = self.origin.date() + timedelta(days=ordinal // slots)
        while ordinal < self._boundaries_before_day(day):
            day -= timedelta(days=1)
        while ordinal >= self._boundaries_before_day(day + timedelta(days=1)):
            day += timedelta(days=1)
        index = ordinal - self._boundaries_before_day(day)
        ordinary_start = self._ordinary_day_start(day)
        if ordinary_start is not None:
            return ordinary_start + timedelta(seconds=self._parts[3] * index)
        return self._day_boundaries(day)[index]

    def _day_boundary_index(self, day: date, boundary: datetime) -> int:
        ordinary_start = self._ordinary_day_start(day)
        if ordinary_start is None:
            return self._day_boundaries(day).index(boundary)
        step = timedelta(seconds=self._parts[3])
        offset = boundary - ordinary_start
        if offset % step or not 0 <= offset // step < 86400 // self._parts[3]:
            raise ValueError("instant is not a scheduled period boundary")
        return offset // step

    def _boundaries_from(self, instant: datetime) -> Iterator[datetime]:
        """Sub-daily local boundaries at or after ``instant``, in order."""
        at = utc_instant(instant)
        local_day = at.astimezone(self._zone).date()
        day = local_day if local_day == date.min else local_day - timedelta(days=1)
        step = timedelta(seconds=self._parts[3])
        slots = 86400 // self._parts[3]
        while True:
            ordinary_start = self._ordinary_day_start(day)
            if ordinary_start is not None:
                first = max(0, (at - ordinary_start + step - timedelta(microseconds=1)) // step)
                for index in range(first, slots):
                    yield ordinary_start + step * index
            else:
                for boundary in self._day_boundaries(day):
                    if boundary >= at:
                        yield boundary
            if day == date.max:
                raise ValueError("instant exceeds the supported calendar range")
            day += timedelta(days=1)

    def boundary(self, ordinal: int) -> datetime:
        if self._subdaily_local:
            return self._local_boundary(ordinal)
        years, months, days, exact = self._parts
        local = self.origin
        if years or months:
            local = _add_months(local, (years * 12 + months) * ordinal, self.origin.day)
        if days:
            local = local + timedelta(days=days * ordinal)
        return _resolve(local, self._zone) + timedelta(seconds=exact * ordinal)

    def bounds(self, ordinal: int) -> tuple[datetime, datetime]:
        return self.boundary(ordinal), self.boundary(ordinal + 1)

    def first_ordinal_at_or_after(self, instant: datetime) -> int:
        at = utc_instant(instant)
        if self._subdaily_local:
            boundary = self.ceil(at)
            day = boundary.astimezone(self._zone).date()
            return self._boundaries_before_day(day) + self._day_boundary_index(day, boundary)
        origin = self.boundary(0)
        ordinal = int((at - origin).total_seconds() // self._approx)
        while self.boundary(ordinal) < at:
            ordinal += 1
        while self.boundary(ordinal - 1) >= at:
            ordinal -= 1
        return ordinal

    def ceil(self, instant: datetime) -> datetime:
        """The first boundary at or after ``instant`` (E for a cutover at it)."""
        if self._subdaily_local:
            return next(self._boundaries_from(instant))
        return self.boundary(self.first_ordinal_at_or_after(instant))

    def floor(self, instant: datetime) -> datetime:
        """The last boundary at or before ``instant``."""
        at = utc_instant(instant)
        if self._subdaily_local:
            day = at.astimezone(self._zone).date()
            step = timedelta(seconds=self._parts[3])
            slots = 86400 // self._parts[3]
            while True:
                ordinary_start = self._ordinary_day_start(day)
                if ordinary_start is not None and ordinary_start <= at:
                    index = min(slots - 1, (at - ordinary_start) // step)
                    return ordinary_start + step * index
                if ordinary_start is None:
                    earlier = [item for item in self._day_boundaries(day) if item <= at]
                    if earlier:
                        return earlier[-1]
                if day == date.min:
                    raise ValueError("instant precedes the supported calendar range")
                day -= timedelta(days=1)
        ordinal = self.first_ordinal_at_or_after(at)
        start = self.boundary(ordinal)
        return start if start == at else self.boundary(ordinal - 1)

    def periods(
        self, *, starts_from: datetime, starts_before: datetime
    ) -> Iterator[tuple[datetime, datetime]]:
        """Every nonempty period whose start lies in ``[starts_from, starts_before)``."""
        upper = utc_instant(starts_before)
        if self._subdaily_local:
            boundaries = self._boundaries_from(starts_from)
            start = next(boundaries)
            while start < upper:
                end = next(boundaries)
                yield start, end
                start = end
            return
        ordinal = self.first_ordinal_at_or_after(starts_from)
        start = self.boundary(ordinal)
        while start < upper:
            end = self.boundary(ordinal + 1)
            if end > start:
                yield start, end
            ordinal += 1
            start = end


def iso_z(value: datetime) -> str:
    """RFC 3339 UTC with a ``Z`` suffix and no fractional seconds when whole."""
    instant = utc_instant(value)
    if instant.microsecond:
        return instant.isoformat().replace("+00:00", "Z")
    return instant.strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = [
    "PeriodCalendar",
    "iso_z",
    "parse_delivery_sla",
    "parse_period_duration",
    "require_zone",
    "utc_instant",
]
