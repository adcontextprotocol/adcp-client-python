"""The records a seller's reporting ledger retains.

These are the seller's *own* durable records, deliberately narrower than the
AdCP wire types they project into.  A store keeps exactly what the seller must
be able to answer with years later; the ``get_reporting_status`` handler
projects them onto the wire.  Keeping the two separate is what lets the wire
shape move (rc.1 to rc.2 to 3.3) without a migration of retained evidence.

Four facts define the model:

1. **Obligations exist before reports.**  At each period close the seller
   freezes the scope and commits an obligation whether or not source data
   exists, so a missing first report is detectable rather than silent.
2. **A zero-row report differs from no report.**  A zero-row revision is a
   revision.  Absence means something is wrong.
3. **Revisions are immutable.**  A snapshot restatement is a *new* revision
   superseding the old one.  An official revision is terminal; a later
   correction is an explicit adjustment, never an edit.
4. **Health is derived, never stored.**  It is a function of the obligations,
   the revisions, and the clock at the snapshot boundary -- so it cannot go
   stale, and two readers of one snapshot cannot disagree.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Literal, Protocol
from zoneinfo import ZoneInfo

from adcp.reporting.currency import validate_currency, validate_currency_units
from adcp.reporting.evidence import (
    ReportingCanonicalDigest,
    ReportingControlTotalRecord,
    consumer_reference,
    freeze_control_totals,
    principal_reference,
)
from adcp.reporting.ledger.coverage import ReportingCoverageRecord
from adcp.reporting.ledger.finality import (
    ReportingContractualCutoffPolicy,
    ReportingFinalityPolicy,
    ReportingSourceFinalPolicy,
    ReportingStabilizedPolicy,
)

if TYPE_CHECKING:
    from adcp.reporting.subscriptions._clock import PeriodCalendar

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


__all__ = [
    "ReportingCaller",
    "ConsumerStatusRecord",
    "ConsumerStatusValue",
    "ReportingDataThroughPrecision",
    "ReportingDefinitionBinding",
    "LedgerChange",
    "LedgerRecordKind",
    "LedgerSnapshot",
    "ReportingAdjustmentRecord",
    "ReportingConfiguration",
    "ReportingConfigurationGenerationKey",
    "ReportingFinality",
    "ReportingHealth",
    "ReportingDeliveryEscalation",
    "ReportingIssue",
    "ReportingIssueLifecycle",
    "ReportingIssueStateValue",
    "ReportingMismatchCode",
    "ReportingObligationRecord",
    "ReportingPeriodBoundary",
    "ReportingProductionStatus",
    "ReportingRevisionRecord",
    "ReportingScheduleSpec",
    "derive_period",
    "iso_duration_to_timedelta",
]

ReportingFinality = Literal["snapshot", "official"]
ReportingHealth = Literal["healthy", "waiting", "delayed", "action_required", "complete"]
ReportingProductionStatus = Literal["not_due", "pending", "published", "failed"]
LedgerRecordKind = Literal["obligation", "revision", "adjustment", "consumer_status"]

#: The five values a consumer may state about one expected period. AdCP
#: 3.2.0-rc.3 adds ``content_mismatch``: reporting that arrived and parsed but
#: contradicts a fact the accepted configuration generation already fixed.
ConsumerStatusValue = Literal[
    "received",
    "obligation_missing",
    "revision_missing",
    "unreadable",
    "content_mismatch",
]

#: Closed reason a consumed revision contradicts the accepted generation. Each
#: value is decidable from the obligation, the pinned report definition, and
#: the revision alone -- never from either party's own measurement. A
#: disagreement about *counts* is not in this set; that is a measurement
#: dispute settled through measurement_terms and makegood_policy.
ReportingMismatchCode = Literal[
    "scope_media_buy_missing",
    "coverage_short",
    "metric_missing",
    "schema_nonconformant",
    "currency_mismatch",
    "period_mismatch",
]

#: Seller-maintained issue lifecycle. Moves forward only. ``open`` is the
#: default when omitted. Only ``open`` and ``acknowledged`` appear in
#: ``issues[]``; retiring an issue removes it from the projection rather than
#: publishing it in a terminal state, so a reader that treats a nonempty
#: ``issues[]`` as degradation stays correct.
ReportingIssueStateValue = Literal["open", "acknowledged", "resolved", "waived"]


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("reporting ledger timestamps must be timezone-aware")
    return value.astimezone(timezone.utc)


def iso_duration_to_timedelta(value: str) -> timedelta:
    """Parse the restricted ISO-8601 durations a reporting schedule may use.

    Days, hours, minutes, seconds only.  Months and years are deliberately
    unsupported: their length depends on a calendar, and a schedule whose
    period length depends on which month it is cannot be derived identically by
    both sides -- which is the whole point of publishing the schedule.
    """
    import re

    match = re.fullmatch(
        r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?",
        value,
    )
    if match is None or value in {"P", "PT"}:
        raise ValueError(
            f"{value!r} is not a supported reporting duration; use day/hour/minute/second "
            "components only (calendar months and years are not derivable identically "
            "by both parties)"
        )
    days, hours, minutes, seconds = match.groups()
    return timedelta(
        days=int(days or 0),
        hours=int(hours or 0),
        minutes=int(minutes or 0),
        seconds=float(seconds or 0),
    )


@dataclass(frozen=True)
class ReportingDefinitionBinding:
    """The content-addressed report definition an obligation reports against.

    Core's wire records are self-describing: a retained revision names the
    exact definition and row schema it was produced under, by URI *and* digest,
    so a consumer reading it years later can verify it is reading what it
    thinks it is.  Without this, ``report_definition_id`` is just a string two
    parties hope still means the same thing.

    Optional on :class:`ReportingConfiguration` only so an in-process pilot can
    get moving; a seller advertising ``reporting.core`` must supply it, because
    :class:`~adcp.reporting.ledger.status.ReportingStatusHandler` cannot emit a
    schema-valid ``reporting-revision`` record without it.
    """

    report_definition_uri: str
    report_definition_sha256: str
    schema_version: str
    schema_uri: str
    schema_sha256: str
    schema_dialect: str = "https://json-schema.org/draft/2020-12/schema"
    schema_ref_policy: str = "local_fragment_only"
    # Trusted projections of the content-addressed definition, not adapter or
    # buyer context. Tuples keep these declarations immutable after acceptance.
    monetary_metric_units: tuple[tuple[str, str], ...] = ()
    monetary_control_total_units: tuple[tuple[str, str], ...] = ()
    finality_policy: ReportingFinalityPolicy | None = None

    def __post_init__(self) -> None:
        for field_name in ("monetary_metric_units", "monetary_control_total_units"):
            units = tuple(
                (name, validate_currency(unit)) for name, unit in getattr(self, field_name)
            )
            if len(dict(units)) != len(units):
                raise ValueError(f"duplicate names in {field_name}")
            object.__setattr__(self, field_name, units)
        if self.finality_policy is not None and type(self.finality_policy) not in (
            ReportingSourceFinalPolicy,
            ReportingContractualCutoffPolicy,
            ReportingStabilizedPolicy,
        ):
            raise ValueError("finality_policy must be a supported reporting finality policy")

    def to_storage(self) -> dict[str, Any]:
        """Retain trusted definition metadata alongside the AdCP wire fields."""
        payload = self.to_wire()
        if self.monetary_metric_units:
            payload["monetary_metric_units"] = list(self.monetary_metric_units)
        if self.monetary_control_total_units:
            payload["monetary_control_total_units"] = list(self.monetary_control_total_units)
        if self.finality_policy is not None:
            payload["finality_policy"] = self.finality_policy.to_storage()
        return payload

    def to_wire(self) -> dict[str, Any]:
        return {
            "report_definition_uri": self.report_definition_uri,
            "report_definition_sha256": self.report_definition_sha256,
            "schema_version": self.schema_version,
            "schema_uri": self.schema_uri,
            "schema_sha256": self.schema_sha256,
            "schema_dialect": self.schema_dialect,
            "schema_ref_policy": self.schema_ref_policy,
        }


@dataclass(frozen=True)
class ReportingScheduleSpec:
    """The clock a reporting configuration creates.

    ``expected_at`` is always ``period.end + delivery_sla``.  Accepting a media
    buy does not start a separate SLA; the configuration is the only clock.
    """

    period_duration: str
    delivery_sla: str
    alignment: Literal["utc", "account_timezone", "custom_timezone", "source_timezone"] = "utc"
    period_timezone: str | None = None
    period_anchor: datetime | None = None

    def timezone_name(self, account_timezone: str) -> str:
        if self.alignment == "utc":
            return "UTC"
        if self.alignment == "account_timezone":
            return account_timezone
        if self.alignment == "source_timezone":
            if not self.period_timezone:
                raise ValueError("source_timezone alignment requires period_timezone")
            return self.period_timezone
        if not self.period_timezone:
            raise ValueError("custom_timezone alignment requires period_timezone")
        return self.period_timezone


@dataclass(frozen=True)
class ReportingPeriodBoundary:
    """One derived half-open period plus the instant its report becomes late."""

    period_key: str
    start: datetime
    end: datetime
    source_timezone: str
    expected_at: datetime

    def __post_init__(self) -> None:
        if _utc(self.end) <= _utc(self.start):
            raise ValueError("a reporting period must be nonempty")
        if _utc(self.expected_at) < _utc(self.end):
            raise ValueError("expected_at cannot precede the period end")


def _schedule_clock(
    schedule: ReportingScheduleSpec, account_timezone: str
) -> tuple[ZoneInfo, timedelta, datetime]:
    zone = ZoneInfo(schedule.timezone_name(account_timezone))
    duration = iso_duration_to_timedelta(schedule.period_duration)
    if duration <= timedelta(0):
        raise ValueError("period_duration must be positive")
    if schedule.alignment == "source_timezone":
        if schedule.period_anchor is not None:
            raise ValueError("source_timezone alignment does not accept period_anchor")
        anchor = datetime(1970, 1, 1)
    else:
        instant = (
            _utc(schedule.period_anchor)
            if schedule.period_anchor is not None
            else datetime(1970, 1, 1, tzinfo=timezone.utc)
        )
        anchor = instant.astimezone(zone).replace(tzinfo=None)
    return zone, duration, anchor


def _is_elapsed_subday_schedule(schedule: ReportingScheduleSpec) -> bool:
    duration = iso_duration_to_timedelta(schedule.period_duration)
    return schedule.period_duration.startswith("PT") and duration < timedelta(days=1)


def _is_local_subday_schedule(schedule: ReportingScheduleSpec) -> bool:
    return schedule.alignment != "utc" and _is_elapsed_subday_schedule(schedule)


@lru_cache(maxsize=128)
def _local_subday_calendar(
    schedule: ReportingScheduleSpec, account_timezone: str
) -> PeriodCalendar:
    from adcp.reporting.subscriptions._clock import PeriodCalendar

    return PeriodCalendar.for_schedule(
        period_duration=schedule.period_duration,
        delivery_sla=schedule.delivery_sla,
        zone_name=schedule.timezone_name(account_timezone),
        anchor=schedule.period_anchor,
        local=True,
    )


def _elapsed_schedule_anchor(schedule: ReportingScheduleSpec, account_timezone: str) -> datetime:
    if schedule.period_anchor is not None:
        return _utc(schedule.period_anchor)
    return _elapsed_schedule_origin(schedule, account_timezone)


def _elapsed_schedule_origin(schedule: ReportingScheduleSpec, account_timezone: str) -> datetime:
    zone = ZoneInfo(schedule.timezone_name(account_timezone))
    return datetime(1970, 1, 1).replace(tzinfo=zone).astimezone(timezone.utc)


def _period_instants(
    schedule: ReportingScheduleSpec, account_timezone: str, ordinal: int
) -> tuple[datetime, datetime]:
    zone, duration, anchor = _schedule_clock(schedule, account_timezone)
    if _is_local_subday_schedule(schedule):
        return _local_subday_calendar(schedule, account_timezone).bounds(ordinal)
    if _is_elapsed_subday_schedule(schedule):
        origin = _elapsed_schedule_anchor(schedule, account_timezone)
        return origin + duration * ordinal, origin + duration * (ordinal + 1)
    # Civil-time boundaries use the first occurrence of an ambiguous local
    # time. A spring-forward gap can collapse a slot to zero elapsed time;
    # the shared schedule iterator skips that slot, never inventing a report.
    start = (anchor + duration * ordinal).replace(tzinfo=zone).astimezone(timezone.utc)
    end = (anchor + duration * (ordinal + 1)).replace(tzinfo=zone).astimezone(timezone.utc)
    return start, end


def _period_ordinal_at(
    schedule: ReportingScheduleSpec, account_timezone: str, instant: datetime
) -> int:
    zone, duration, anchor = _schedule_clock(schedule, account_timezone)
    at = _utc(instant)
    if _is_local_subday_schedule(schedule):
        calendar = _local_subday_calendar(schedule, account_timezone)
        ordinal = calendar.first_ordinal_at_or_after(at)
        if calendar.boundary(ordinal) != at:
            raise ValueError("instant is not a scheduled period boundary")
        return ordinal
    if _is_elapsed_subday_schedule(schedule):
        delta = at - _elapsed_schedule_anchor(schedule, account_timezone)
    else:
        delta = at.astimezone(zone).replace(tzinfo=None) - anchor
    if delta % duration:
        raise ValueError("instant is not a scheduled period boundary")
    ordinal = delta // duration
    if _period_instants(schedule, account_timezone, ordinal)[0] != at:
        raise ValueError("instant is not a scheduled period boundary")
    return ordinal


def derive_period(
    schedule: ReportingScheduleSpec,
    *,
    account_timezone: str,
    ordinal: int,
    activated_at: datetime | None = None,
) -> ReportingPeriodBoundary:
    """Derive period ``ordinal`` from a schedule, the way both sides must.

    Both the buyer and the seller run this calculation independently, and a
    buyer treats a missing obligation as a protocol failure rather than
    evidence that nothing happened.  That only works if the derivation is
    identical, so it lives here rather than in each side's handler.

    Local sub-day periods restart at each local day's first instant. UTC
    sub-day periods retain elapsed arithmetic from their epoch or explicit
    anchor. Longer periods use the Unix epoch's local clock or an explicit anchor.
    A configuration activated mid-period
    begins at the next boundary -- a partial first period would be reported as
    complete and understate delivery.
    """
    zone_name = schedule.timezone_name(account_timezone)
    sla = iso_duration_to_timedelta(schedule.delivery_sla)
    start, end = _period_instants(schedule, account_timezone, ordinal)

    if activated_at is not None and _utc(activated_at) > start:
        raise ValueError(
            "a configuration activated mid-period owes its first obligation at the next "
            "full boundary; a partial first period would understate delivery"
        )
    return ReportingPeriodBoundary(
        # No "/": a period key travels into the source slice request, whose
        # identifier pattern is [A-Za-z0-9_.:-].
        period_key=period_key_for_start(start, zone_name, schedule.period_duration),
        start=start,
        end=end,
        source_timezone=zone_name,
        expected_at=end + sla,
    )


def period_key_for_start(start: datetime, source_timezone: str, duration: str) -> str:
    local = start.astimezone(ZoneInfo(source_timezone))
    offset = local.strftime("%z")
    zone_suffix = "Z" if offset == "+0000" else offset.replace("+", "p").replace("-", "m")
    return f"{local.strftime('%Y-%m-%dT%H:%M:%S')}{zone_suffix}_{duration}"


def first_ordinal_after(
    schedule: ReportingScheduleSpec, *, account_timezone: str, activated_at: datetime
) -> int:
    """The first period ordinal that starts at or after ``activated_at``.

    A configuration activated at 00:20 with hourly aligned periods owes
    ``[01:00, 02:00)`` first, not a 40-minute stub.
    """
    zone, duration, anchor = _schedule_clock(schedule, account_timezone)
    at = _utc(activated_at)
    if _is_local_subday_schedule(schedule):
        return _local_subday_calendar(schedule, account_timezone).first_ordinal_at_or_after(at)
    if _is_elapsed_subday_schedule(schedule):
        ordinal = (at - _elapsed_schedule_anchor(schedule, account_timezone)) // duration
    else:
        local = at.astimezone(zone).replace(tzinfo=None)
        ordinal = (local - anchor) // duration
    # Resolve timezone folds and gaps against instants without scanning from
    # the Unix epoch or constructing overflowing probe dates.
    while _period_instants(schedule, account_timezone, ordinal)[0] < at:
        ordinal += 1
    while _period_instants(schedule, account_timezone, ordinal - 1)[0] >= at:
        ordinal -= 1
    return ordinal


class ReportingCaller(Protocol):
    """Authenticated account/caller coordinates supplied by a trusted transport."""

    @property
    def account_id(self) -> str: ...

    @property
    def consumer_id(self) -> str: ...


_GENERATION_KEY_FIELDS = frozenset(
    {"account_id", "consumer_id", "delivery_config_id", "delivery_config_version", "offering_id"}
)


def _ledger_dict(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    if (
        len(pairs) == len(_GENERATION_KEY_FIELDS)
        and {name for name, _ in pairs} == _GENERATION_KEY_FIELDS
        and dict(pairs)["offering_id"] is None
    ):
        return {name: value for name, value in pairs if name != "offering_id"}
    value = dict(pairs)
    if value.get("kind") == "destination_binding" and value.get("path_template", "") is None:
        # A subscription binding's path_template; account bindings never set
        # it, so their fingerprints and stored payloads are unchanged.
        del value["path_template"]
    if "proof_of_control_ref" in value and value.get("signing_profile", "") is None:
        # A notification subscription that selected no signing profile: left
        # out so subscriptions stored before the field keep their fingerprint.
        del value["signing_profile"]
    return value


def ledger_asdict(value: Any) -> dict[str, Any]:
    """``dataclasses.asdict`` that keeps account-level generation keys byte-stable.

    A generation key's ``offering_id`` is set only for a reporting
    subscription's generation. Left unset it is omitted, so every digest,
    work key and persisted scope derived from an account-level generation is
    exactly what it was before subscriptions existed. Use this, never bare
    ``asdict``, for any value that may contain a generation key.
    """
    return asdict(value, dict_factory=_ledger_dict)


@dataclass(frozen=True)
class ReportingConfigurationGenerationKey:
    """The caller/account-qualified identity of one accepted configuration generation.

    ``delivery_config_id`` is caller-selected and may be reused by another
    account. Use this value for lookups, joins, and leases rather than a tuple
    that could omit the account. It is immutable and hashable for use in maps.
    """

    account_id: str
    consumer_id: str
    delivery_config_id: str
    delivery_config_version: int
    #: Set only for a principal-level reporting subscription's generation: one
    #: generation per resolved offering of a subscription version, since
    #: ``match: all`` and per-product resolution give one version several.
    offering_id: str | None = None

    def __post_init__(self) -> None:
        principal_reference(self.account_id)
        consumer_reference(self.consumer_id)


@dataclass(frozen=True)
class ReportingSubscriptionGeneration:
    """Marks a configuration generation as a reporting subscription's owed set.

    ``delivery_config_id`` is the ``subscription_id`` and
    ``delivery_config_version`` the ``subscription_version``; the consumer is
    the owning principal. The generation holds exactly the obligations the
    subscription engine froze (an owed set). The ledger never fills a period
    grid for it: its obligations are sparse by construction, because a
    subscription owes only the periods its buys' flights and exceptions leave.
    """

    subscription_id: str
    offering_id: str

    def __post_init__(self) -> None:
        if not self.subscription_id or not self.offering_id:
            raise ValueError("subscription generations need subscription_id and offering_id")

    def to_storage(self) -> dict[str, str]:
        return {
            "subscription_id": self.subscription_id,
            "offering_id": self.offering_id,
            "ownership": "owed_set",
        }


@dataclass(frozen=True)
class ReportingConfiguration:
    """One accepted reporting configuration generation.

    A generation is immutable.  Campaign starts, stops, and configuration
    changes alter *future* obligations; they never alter past ones, because a
    buyer that retained this generation must be able to re-derive the same
    expectations from it years later.
    """

    delivery_config_id: str
    delivery_config_version: int
    account_id: str
    consumer_id: str
    report_definition_id: str
    reporting_profile: str
    feed_purpose: str
    schedule: ReportingScheduleSpec
    required_finality: ReportingFinality
    account_timezone: str = "UTC"
    activated_at: datetime | None = None
    deactivated_at: datetime | None = None
    media_buy_ids: tuple[str, ...] = ()
    automated_recovery_window: timedelta = timedelta(hours=6)
    status_retention_days: int = 400
    definition: ReportingDefinitionBinding | None = None
    # AdCP 3.2.0-rc.3 reserves this for the buyer-deposited billing revision
    # task scoped to a later minor. ``seller`` is the default and the only
    # value any 3.2 seller accepts; ``consumer`` is carried rather than
    # dropped so :meth:`ReportingLedgerStore.put_configuration` can reject it
    # with UNSUPPORTED_FEATURE. The spec forbids silently coercing it.
    authoritative_party: Literal["seller", "consumer"] = "seller"
    # Maintenance imports are read-only; recovery requires a new generation.
    quarantined: bool = False
    #: Set for a reporting subscription's generation (an owed set); see
    #: :class:`ReportingSubscriptionGeneration`.
    subscription: ReportingSubscriptionGeneration | None = None
    #: ``media_buy_ids`` reports exactly :attr:`media_buy_ids`, where ``()`` is
    #: a proven zero-buy scope. ``all_media_buys`` has no fixed list: each
    #: period's buy set is frozen at its close by the producer's
    #: :data:`~adcp.reporting.ledger.media_buy_scope.MediaBuyScopeResolver`.
    #: A stored ``all_media_buys`` generation has ``media_buy_ids == ()``; the
    #: producer hands the package roster resolver a per-period copy carrying
    #: that period's frozen buys.
    media_buy_scope: Literal["media_buy_ids", "all_media_buys"] = "media_buy_ids"
    #: ``full`` publishes a period only when its frozen coverage is full.
    #: ``allow_partial`` also publishes a ``partial`` period, over the fully
    #: covered buys only: its revision carries the partial coverage, and its
    #: rows cover only ``covered_package_ids``. A ``none`` or ``unknown``
    #: period publishes nothing under either requirement.
    coverage_requirement: Literal["full", "allow_partial"] = "full"
    account_binding_sha256: str | None = None

    def __post_init__(self) -> None:
        principal_reference(self.account_id)
        consumer_reference(self.consumer_id)
        if self.account_binding_sha256 is not None:
            if not re.fullmatch(r"[0-9a-f]{64}", self.account_binding_sha256):
                raise ValueError("account_binding_sha256 must be a lowercase SHA-256 digest")
            if self.definition is None:
                raise ValueError("account_binding_sha256 requires a pinned report definition")
        if (
            self.subscription is not None
            and self.subscription.subscription_id != self.delivery_config_id
        ):
            raise ValueError(
                "a subscription generation's delivery_config_id is its subscription_id"
            )
        if self.media_buy_scope not in ("media_buy_ids", "all_media_buys"):
            raise ValueError("media_buy_scope must be media_buy_ids or all_media_buys")
        if self.media_buy_scope == "all_media_buys" and self.subscription is not None:
            raise ValueError("a subscription owed set has no all_media_buys scope")
        if self.coverage_requirement not in ("full", "allow_partial"):
            raise ValueError("coverage_requirement must be full or allow_partial")
        if self.coverage_requirement == "allow_partial" and self.subscription is not None:
            raise ValueError("a subscription owed set requires full coverage")

    @property
    def owed_set(self) -> bool:
        """Whether the generation holds a subscription's sparse owed set."""
        return self.subscription is not None

    @property
    def generation_key(self) -> ReportingConfigurationGenerationKey:
        return ReportingConfigurationGenerationKey(
            account_id=self.account_id,
            consumer_id=self.consumer_id,
            delivery_config_id=self.delivery_config_id,
            delivery_config_version=self.delivery_config_version,
            offering_id=None if self.subscription is None else self.subscription.offering_id,
        )


#: ``period_key`` suffix of a billing cutover stub obligation (adcp#8617). The
#: flag rides on the persisted key, so every store keeps it without a column.
STUB_PERIOD_KEY_SUFFIX = "_stub"


@dataclass(frozen=True)
class ReportingObligationRecord:
    """What *should* exist for one configuration generation and period.

    Committed at the period boundary, independently of whether source data is
    available and before any revision.  ``scope_resolved_at`` equals the period
    end: that is the instant the media-buy denominator froze, and a coverage
    evaluation at any other instant is describing a different scope.
    """

    reporting_obligation_id: str
    account_id: str
    consumer_id: str
    delivery_config_id: str
    delivery_config_version: int
    report_definition_id: str
    reporting_profile: str
    feed_purpose: str
    period: ReportingPeriodBoundary
    scope_resolved_at: datetime
    media_buy_ids: tuple[str, ...]
    required_finality: ReportingFinality
    automated_recovery_deadline_at: datetime
    schedule: ReportingScheduleSpec
    coverage_status: Literal["full", "partial", "none", "unknown"] = "full"
    package_ids: tuple[str, ...] = ()
    definition: ReportingDefinitionBinding | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    # None describes legacy evidence only. New writes must freeze a currency;
    # neither a restart nor a source response may fill an unknown historical one.
    currency: str | None = None
    #: The resolved offering of a reporting subscription's obligation; ``None``
    #: for account-level configurations. Authoritative for its timing.
    offering_id: str | None = None
    #: The per-buy coverage partition frozen with the obligation. ``None`` when
    #: :attr:`coverage_status` alone describes it (full coverage, or evidence
    #: that retained only a status): the wire coverage then applies that status
    #: to every buy and package.
    coverage: ReportingCoverageRecord | None = None

    @property
    def generation_key(self) -> ReportingConfigurationGenerationKey:
        return ReportingConfigurationGenerationKey(
            account_id=self.account_id,
            consumer_id=self.consumer_id,
            delivery_config_id=self.delivery_config_id,
            delivery_config_version=self.delivery_config_version,
            offering_id=self.offering_id,
        )

    @property
    def stub(self) -> bool:
        """A billing cutover stub: ``[E, first incoming boundary)``, off the schedule's grid.

        ``core/reporting-obligation.json`` ``stub`` (adcp#8617). It is
        otherwise an ordinary obligation.
        """
        return self.period.period_key.endswith(STUB_PERIOD_KEY_SUFFIX)

    def __post_init__(self) -> None:
        principal_reference(self.account_id)
        consumer_reference(self.consumer_id)
        if self.currency is not None:
            validate_currency(self.currency)
            if self.definition is not None:
                validate_currency_units(
                    self.currency,
                    (
                        *self.definition.monetary_metric_units,
                        *self.definition.monetary_control_total_units,
                    ),
                )
        object.__setattr__(self, "media_buy_ids", tuple(self.media_buy_ids))
        object.__setattr__(self, "package_ids", tuple(self.package_ids))
        if _utc(self.scope_resolved_at) != _utc(self.period.end):
            raise ValueError(
                "scope_resolved_at must equal the period end; the denominator froze there "
                "and a coverage evaluation at another instant describes another scope"
            )
        if _utc(self.automated_recovery_deadline_at) < _utc(self.period.expected_at):
            raise ValueError("the automated recovery deadline cannot precede expected_at")
        coverage = self.coverage
        if coverage is not None and (
            coverage.evaluated_at != _utc(self.scope_resolved_at)
            or coverage.media_buy_ids != tuple(sorted(set(self.media_buy_ids)))
            or coverage.package_ids != tuple(sorted(set(self.package_ids)))
            or coverage.not_owed_media_buy_ids
            or coverage.not_owed_package_ids
            or coverage.status != self.coverage_status
        ):
            raise ValueError(
                "obligation coverage must be evaluated at scope_resolved_at over exactly its "
                "media buys and packages, with the obligation's coverage status"
            )


@dataclass(frozen=True)
class ReportingRevisionRecord:
    """One immutable publication of a period's content.

    ``revision_content_sha256`` is the Core binding: JCS over
    ``{reporting_revision_id, row_count, control_totals, reporting_rows}``,
    SHA-256 of those bytes.  A consumer recomputes it from what it actually
    read, which is what makes an exact read verifiable rather than trusted.

    ``readable`` is not cosmetic.  Core's promise is that a committed revision
    stays readable for ``status_retention_days``; an obligation whose only
    qualifying revision has become unreadable is ``action_required``, not
    ``complete``.
    """

    reporting_revision_id: str
    account_id: str
    reporting_obligation_id: str
    finality: ReportingFinality
    revision_content_sha256: str
    row_count: int
    control_totals: tuple[tuple[str, str], ...]
    observed_at: datetime
    data_through: datetime | None
    created_at: datetime
    data_through_precision: ReportingDataThroughPrecision | None = field(default=None, kw_only=True)
    supersedes_reporting_revision_id: str | None = None
    finality_basis: Literal["source_final", "contractual_cutoff", "stabilized"] | None = None
    finality_policy_id: str | None = None
    finalized_at: datetime | None = None
    readable: bool = True
    readable_at_commit: bool = True
    source_publication_id: str | None = None
    source_manifest_sha256: str | None = None
    # Optional managed evidence supplied by a trusted publisher before any
    # destination work. Core neither computes nor requires this contract.
    canonical_content_digest: ReportingCanonicalDigest | None = None
    managed_control_totals: tuple[ReportingControlTotalRecord, ...] | None = None
    coverage: ReportingCoverageRecord | None = None

    def __post_init__(self) -> None:
        if self.coverage is not None and type(self.coverage) is not ReportingCoverageRecord:
            raise ValueError("revision coverage must be a reporting coverage record")
        object.__setattr__(
            self,
            "data_through_precision",
            resolve_data_through_precision(self.data_through, self.data_through_precision),
        )
        if (
            self.canonical_content_digest is not None
            and type(self.canonical_content_digest) is not ReportingCanonicalDigest
        ):
            raise ValueError("managed revision evidence requires an immutable canonical digest")
        object.__setattr__(
            self, "control_totals", tuple(tuple(item) for item in self.control_totals)
        )
        if self.managed_control_totals is not None:
            object.__setattr__(
                self,
                "managed_control_totals",
                freeze_control_totals(self.managed_control_totals, self.control_totals),
            )
        if self.finality == "official":
            if not (self.finality_basis and self.finality_policy_id and self.finalized_at):
                raise ValueError(
                    "an official revision needs finality basis, policy, and finalized_at; "
                    "without them a consumer cannot tell contractual close from a guess"
                )
        elif self.finality_basis or self.finality_policy_id or self.finalized_at:
            raise ValueError("finality evidence belongs only to an official revision")
        if self.finality == "official" and self.supersedes_reporting_revision_id:
            raise ValueError(
                "an official revision is terminal and cannot supersede another revision; "
                "publish a later source correction as an adjustment"
            )


@dataclass(frozen=True)
class ReportingAdjustmentRecord:
    """An immutable post-official accounting correction.

    An official revision is terminal.  When the source corrects it, the
    correction lands here as a signed delta against an open accounting period,
    preserving the original invoice-to-revision binding rather than rewriting
    it.
    """

    reporting_adjustment_id: str
    account_id: str
    adjusts_reporting_revision_id: str
    reason_code: Literal[
        "invalid_traffic",
        "late_attribution",
        "source_correction",
        "mapping_correction",
        "commercial_adjustment",
        "other",
    ]
    accounting_period_start: datetime
    accounting_period_end: datetime
    control_total_deltas: tuple[tuple[str, str], ...]
    correction_observed_at: datetime
    created_at: datetime
    reason_detail: str | None = None
    managed_control_total_deltas: tuple[ReportingControlTotalRecord, ...] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "control_total_deltas", tuple(tuple(item) for item in self.control_total_deltas)
        )
        if self.managed_control_total_deltas is not None:
            object.__setattr__(
                self,
                "managed_control_total_deltas",
                freeze_control_totals(self.managed_control_total_deltas, self.control_total_deltas),
            )


@dataclass(frozen=True)
class ConsumerStatusRecord:
    """One authenticated consumer statement about what it could consume.

    Separately attributed, append-only, and never seller-authored evidence:
    ``received`` does not satisfy the seller's production health, and a
    conflicting statement degrades **only** the submitting caller's view.  See
    :mod:`adcp.reporting.ledger.consumer_status`.
    """

    reporting_status_id: str
    account_id: str
    consumer_id: str
    delivery_config_id: str
    delivery_config_version: int
    report_definition_id: str
    period_start: datetime
    period_end: datetime
    period_source_timezone: str
    consumer_status: ConsumerStatusValue
    status_as_of: datetime
    recorded_at: datetime
    supersedes_reporting_status_id: str | None = None
    reporting_obligation_id: str | None = None
    reporting_revision_id: str | None = None
    observed_revision_content_sha256: str | None = None
    failure_code: str | None = None
    # AdCP 3.2.0-rc.3. Present exactly when consumer_status is
    # ``content_mismatch``: the closed reason the consumed revision contradicts
    # a fact the accepted configuration generation already fixed. Agents
    # dispatch on this value, never on ``message`` prose.
    mismatch_code: ReportingMismatchCode | None = None
    consumer_commit_ref: str | None = None
    seller_ledger_snapshot_id: str | None = None
    seller_ledger_as_of: datetime | None = None
    superseded: bool = False
    #: A reporting subscription's resolved offering, set when ingest matched
    #: the statement to an owed obligation. Not part of the chain key.
    offering_id: str | None = None

    def __post_init__(self) -> None:
        principal_reference(self.account_id)
        consumer_reference(self.consumer_id)

    @property
    def generation_key(self) -> ReportingConfigurationGenerationKey:
        return ReportingConfigurationGenerationKey(
            account_id=self.account_id,
            consumer_id=self.consumer_id,
            delivery_config_id=self.delivery_config_id,
            delivery_config_version=self.delivery_config_version,
            offering_id=self.offering_id,
        )

    @property
    def chain_key(self) -> tuple[str, str, str, int, str, str, str]:
        """The logical chain this statement belongs to.

        Deliberately keyed *without* the seller's obligation id.  Requiring it
        would make the first missing report invisible again, which is the exact
        failure this loop exists to surface.

        The flat shape is retained for compatibility with persisted statement
        digests. Use ``generation_key`` when joining configuration generations.
        """
        return (
            self.account_id,
            self.consumer_id,
            self.delivery_config_id,
            self.delivery_config_version,
            self.report_definition_id,
            _utc(self.period_start).isoformat(),
            _utc(self.period_end).isoformat(),
        )


@dataclass(frozen=True)
class ReportingIssue:
    """A typed, actionable statement about why a scope is not healthy.

    Issue identity is stable and derived, not stored: the same unresolved
    condition yields the same ``issue_id`` on every read, so a consumer can
    deduplicate across polls and a notification can reference it.
    """

    issue_id: str
    code: str
    severity: Literal["info", "delayed", "action_required"]
    responsible_party: Literal["buyer", "seller", "provider"]
    recommended_action: str
    reporting_obligation_id: str | None = None
    delivery_config_id: str | None = None
    delivery_config_version: int | None = None
    feed_purpose: str | None = None
    media_buy_ids: tuple[str, ...] = ()
    period_start: datetime | None = None
    period_end: datetime | None = None
    expected_at: datetime | None = None
    reporting_status_id: str | None = None
    message: str | None = None
    # AdCP 3.2.0-rc.3 issue lifecycle. ``opened_at`` is when the seller first
    # observed this logical condition and MUST NOT advance while the same
    # ``issue_id`` is re-emitted -- it anchors the escalation clock, so a
    # re-emission that reset it would let a seller hold an unresolved mismatch
    # below action_required forever. Required on CONSUMER_STATUS_MISMATCH.
    opened_at: datetime | None = None
    issue_state: ReportingIssueStateValue | None = None
    # Inert correlation text for the party's own tracker. Never dereferenced,
    # resolved, or executed, and never reused across callers on a
    # caller-scoped issue -- that would leak one tenant's blast radius to
    # another.
    external_ref: str | None = None
    #: The published revision the issue concerns. Required on
    #: ``REVISION_UNREADABLE`` (AdCP 3.3), which names the revision whose
    #: content cannot be served or verified.
    reporting_revision_id: str | None = None

    def to_wire(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "issue_id": self.issue_id,
            "code": self.code,
            "severity": self.severity,
            "responsible_party": self.responsible_party,
            "recommended_action": self.recommended_action,
        }
        optional: dict[str, Any] = {
            "reporting_obligation_id": self.reporting_obligation_id,
            "reporting_revision_id": self.reporting_revision_id,
            "delivery_config_id": self.delivery_config_id,
            "delivery_config_version": self.delivery_config_version,
            "feed_purpose": self.feed_purpose,
            "period_start": self.period_start,
            "period_end": self.period_end,
            "expected_at": self.expected_at,
            "reporting_status_id": self.reporting_status_id,
            "message": self.message,
            "opened_at": self.opened_at,
            "issue_state": self.issue_state,
            "external_ref": self.external_ref,
        }
        for key, value in optional.items():
            if value is not None:
                payload[key] = value.isoformat() if isinstance(value, datetime) else value
        if self.media_buy_ids:
            payload["media_buy_ids"] = list(self.media_buy_ids)
        return payload


@dataclass(frozen=True)
class ReportingIssueLifecycle:
    """Durable state for one logical issue, so ``opened_at`` can stay fixed.

    Issue *identity* elsewhere in this module is derived (see
    :func:`~adcp.reporting.ledger.health.issue_id_for`) because the conditions
    it names are monotone for one immutable obligation.  A consumer mismatch is
    not monotone: the buyer can supersede its statement, the seller can restate,
    and the same logical disagreement can go quiet and come back.  AdCP
    3.2.0-rc.3 also requires ``opened_at`` to survive every re-emission,
    because it anchors the escalation clock -- a derived timestamp would reset
    on each poll and an unattended mismatch would never escalate.

    ``issue_key`` identifies the *condition*; ``issue_id`` identifies one
    *occurrence* of it. Resolution bumps ``generation`` on recurrence; an
    exact bilateral waiver preserves its terminal row and a later disagreement
    uses a new private condition key. Both receive a new ``issue_id`` and
    ``opened_at`` as the spec requires, while an unresolved condition keeps both
    across a severity change from ``delayed`` to ``action_required``.
    """

    issue_key: str
    issue_id: str
    account_id: str
    opened_at: datetime
    issue_state: ReportingIssueStateValue = "open"
    generation: int = 1
    #: Caller-scoped issues (every consumer mismatch) carry the consumer whose
    #: statement caused them. ``None`` is a seller-wide condition.
    consumer_id: str | None = None
    external_ref: str | None = None
    retired_at: datetime | None = None
    #: Private rc.6 waiver binding, captured under the source transaction.
    #: A legacy waiver without this evidence cannot suppress a new projection.
    waived_reporting_status_id: str | None = None
    waived_conflict_sha256: str | None = None

    def __post_init__(self) -> None:
        principal_reference(self.account_id)
        if self.consumer_id is not None:
            consumer_reference(self.consumer_id)

    @property
    def live(self) -> bool:
        """Whether this occurrence still stands, publishable or not.

        ``waived`` retains its terminal record and suppresses only its exact
        statement/conflict binding. A later disagreement uses a new private
        condition key, leaving this audit record and the one-live-row constraint
        intact. Agreement never rewrites a waiver as ``resolved``.

        ``resolved`` frees the condition to recur under a new
        ``issue_id``, and only the projection can set it (see
        :meth:`~adcp.reporting.ledger.store.ReportingLedgerStore.retire_issue`).
        """
        return self.issue_state in {"open", "acknowledged", "waived"}

    @property
    def published(self) -> bool:
        """Whether this occurrence belongs in ``issues[]``.

        Only ``open`` and ``acknowledged``.  Retiring an issue removes it from
        the projection rather than publishing it in a terminal state, so a
        reader that treats a nonempty ``issues[]`` as degradation stays
        correct. Waived occurrences contribute neither an issue nor degradation.
        """
        return self.issue_state in {"open", "acknowledged"}


@dataclass(frozen=True)
class ReportingDeliveryEscalation:
    """The seller's advertised escalation commitment for consumer mismatches.

    Both halves of AdCP 3.2.0-rc.3's
    ``reporting_delivery_capabilities.consumer_mismatch_escalation_seconds`` /
    ``operations_contact`` pair.  The schema makes the contact mandatory when
    the window is advertised, so this class refuses the window without one:
    committing to escalate with nowhere to escalate *to* is the failure the
    requirement exists to prevent.

    ``operations_contact`` is inert human-facing metadata.  Agents surface it
    to an operator and MUST NOT fetch the URL, send protocol traffic to it, or
    treat either value as a credential or a callback.
    """

    consumer_mismatch_escalation: timedelta | None = None
    operations_contact_url: str | None = None
    operations_contact_email: str | None = None

    def __post_init__(self) -> None:
        has_contact = bool(self.operations_contact_url or self.operations_contact_email)
        if self.consumer_mismatch_escalation is not None and not has_contact:
            raise ValueError(
                "consumer_mismatch_escalation requires operations_contact_url or "
                "operations_contact_email; the schema makes the contact mandatory so the "
                "escalation has a destination"
            )
        if (
            self.consumer_mismatch_escalation is not None
            and self.consumer_mismatch_escalation.total_seconds() < 0
        ):
            raise ValueError("consumer_mismatch_escalation cannot be negative")
        if (
            self.consumer_mismatch_escalation is not None
            and self.consumer_mismatch_escalation.total_seconds() % 1
        ):
            raise ValueError("consumer_mismatch_escalation requires integral seconds")
        if self.operations_contact_url is not None and not self.operations_contact_url.startswith(
            "https://"
        ):
            # Same hardened public-origin shape as the offering document URIs.
            # Enforcing the scheme here keeps "never dereference" true by
            # construction for the obvious loopback/credentialed cases.
            raise ValueError("operations_contact_url must be an https:// URL")

    def to_wire(self) -> dict[str, Any]:
        """The fragment a seller merges into its advertised capability block."""
        payload: dict[str, Any] = {}
        if self.consumer_mismatch_escalation is not None:
            payload["consumer_mismatch_escalation_seconds"] = int(
                self.consumer_mismatch_escalation.total_seconds()
            )
        contact = {
            key: value
            for key, value in (
                ("url", self.operations_contact_url),
                ("email", self.operations_contact_email),
            )
            if value is not None
        }
        if contact:
            payload["operations_contact"] = contact
        return payload


@dataclass(frozen=True)
class LedgerChange:
    """One append to the per-account change feed.

    The feed is what makes ``changes_after`` exact.  Every immutable record --
    obligation, revision, adjustment, consumer status -- appends here in the
    same transaction that writes it, so a consumer that persists a checkpoint
    and replays from it cannot miss a record or see one twice under a different
    identity.
    """

    sequence: int
    account_id: str
    record_kind: LedgerRecordKind
    record_id: str
    committed_at: datetime


@dataclass(frozen=True)
class LedgerSnapshot:
    """A consistent read boundary over one account's ledger.

    Every page reached from one cursor returns the same ``snapshot_id`` and
    ``ledger_as_of``.  Records committed *during* pagination appear after the
    returned ``changes_checkpoint`` on the next read, never inside the current
    snapshot -- otherwise a consumer's record count would not match what it
    received, and it could not tell a lost record from a late one.
    """

    snapshot_id: str
    account_id: str
    consumer_id: str
    ledger_as_of: datetime
    max_sequence: int
