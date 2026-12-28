"""Adapter-first orchestration for AdCP Reliable Reporting.

The low-level reporting modules deliberately separate source acquisition,
ledger durability, status projection, and transport handlers. This module is
the adopter-facing composition layer: register small source adapters, resolve
trusted account context once per configuration generation, then let one
service own workers, exact reads, status handlers, and lifecycle.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import re
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from random import SystemRandom
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Literal, Protocol, cast, runtime_checkable
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel

from adcp.reporting._errors import (
    ReliableReportingConfigurationError,
    installed_reporting_call,
)
from adcp.reporting._settlement import cancel_and_settle, settle_task
from adcp.reporting._source_authorization import source_turn
from adcp.reporting.canonical_json import canonical_json_sha256_v1
from adcp.reporting.definition_versions import (
    ReportDefinitionContractVersion,
    ReportDefinitionVersions,
    UndeclaredReportDefinitions,
    served_reporting_delivery,
)
from adcp.reporting.inline_source import (
    InlineFetchResult,
    InlineReportingSource,
    InMemorySealStore,
    InMemoryStagingStore,
    ReportingSealStore,
    ReportingStagingStore,
)
from adcp.reporting.ledger import (
    ConsumerStatusIngest,
    InMemoryReportingLedgerStore,
    ProducerOfferings,
    ReportingConfiguration,
    ReportingConfigurationGenerationKey,
    ReportingDeliveryEscalation,
    ReportingLedgerStore,
    ReportingObligationRecord,
    ReportingProducer,
    ReportingStatusCaller,
    ReportingStatusHandler,
    WorkerTurn,
)
from adcp.reporting.ledger.finality import (
    ReportingFinalityPolicy,
    ReportingStabilizedPolicy,
    finality_policy_source_class,
    stabilization_history_limit,
)
from adcp.reporting.ledger.media_buy_scope import (
    MediaBuyScopeResolver,
    reject_unsupported_media_buy_scope,
)
from adcp.reporting.ledger.models import iso_duration_to_timedelta
from adcp.reporting.ledger.package_roster import PackageRosterResolver
from adcp.reporting.ledger.producer import (
    _advertised_reporting_delivery,
    _supports_official_source_formats,
    snapshot_restatement_cadence,
)
from adcp.reporting.ledger.provisional import ProvisionalPolicy
from adcp.reporting.ledger.row_storage_errors import ReportingRowStoreError
from adcp.reporting.ledger.schedule import committed_periods
from adcp.reporting.ledger.status import _DEFAULT_STATUS_WALK_TTL
from adcp.reporting.ledger.store import (
    LedgerConflictError,
    ReportingWorkerRetryPolicy,
    decode_cursor,
)
from adcp.reporting.service_lifecycle import (
    ReliableReportingServiceError,
    ReliableReportingShutdownTimeoutError,
    ReliableReportingState,
    ReliableReportingUnavailableError,
    ReportingServiceResource,
    _ServiceLifecycle,
)
from adcp.reporting.source import (
    AuthoritativeOfferingV1,
    ProvisionalSnapshotOfferingV1,
    ReportingContractIdentityV1,
    ReportingSourceCapabilitiesV1,
    ReportingSourceExecutor,
    ReportingSourceSliceRequestV1,
    iso_duration_milliseconds_v1,
)
from adcp.types import ReportingDeliveryOffering


def _current_daily_due(configuration: ReportingConfiguration, *, now: datetime) -> bool:
    try:
        if iso_duration_to_timedelta(configuration.schedule.period_duration) != timedelta(days=1):
            return False
        latest_closed = None
        for period in committed_periods(configuration, near=now):
            if period.end > now:
                break
            latest_closed = period
        return latest_closed is not None and latest_closed.expected_at <= now
    except Exception:
        # The ordinary binding run owns configuration-error isolation and reporting.
        logger.warning(
            "Reliable Reporting daily priority classification failed; using ordinary order",
            exc_info=True,
        )
        return False


if TYPE_CHECKING:
    from adcp.reporting.issue_events import (
        ReportingIssueDelivery,
        ReportingIssueEventDispatcher,
        ReportingIssueObserver,
    )
    from adcp.reporting.production.contracts import ReportingProductionSourceBinding
    from adcp.reporting.production.service import ReportingProductionSupport
    from adcp.reporting.service_production import ReportingProductionOptions
    from adcp.reporting.service_subscriptions import (
        ReportingSubscriptionServiceOptions,
        SubscriptionPlanningFailure,
    )
    from adcp.reporting.subscriptions.managed import ManagedSubscriptions, SubscriptionOptions
    from adcp.storage import ReportingStorage

__all__ = [
    "AdapterRegistration",
    "ReliableReportingConfigurationError",
    "ReliableReportingService",
    "ReliableReportingServiceError",
    "ReliableReportingShutdownTimeoutError",
    "ReliableReportingState",
    "ReliableReportingTurn",
    "ReliableReportingUnavailableError",
    "ReportingAccountContext",
    "ReportingAdapter",
    "ReportingAdapterRegistry",
    "ReportingBackgroundWorker",
    "ReportingCallerResolver",
    "ReportingContextResolver",
    "ReportingReceiptHandler",
    "ReportingServiceResource",
    "ReportingWorkerErrorHandler",
]

_ROUTE_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
logger = logging.getLogger(__name__)

#: How often the scheduled worker runs the notification worker on its own,
#: independent of the configuration pass, so a revision's notification goes
#: out within seconds of commit rather than after every configuration's
#: source read. A shorter ``worker_interval`` is used instead. A failing run
#: backs off, doubling up to ``worker_interval``.
_NOTIFICATION_INTERVAL = timedelta(seconds=5)
_LOCK_RETRY_INITIAL_SECONDS = 1.0
_LOCK_RETRY_MAX_SECONDS = 30.0
_LOCK_RETRY_CONCURRENCY = 4
_LOCK_RETRY_JITTER_FRACTION = 0.2
_LOCK_RETRY_RANDOM = SystemRandom()


@runtime_checkable
class ReportingAdapter(Protocol):
    """The minimum source adapter: declaration plus one normalized slice read.

    ``fetch_slice`` contains no MCP, A2A, or AdCP task-handler concerns. It may
    be synchronous (the SDK moves it to a worker thread) or asynchronous.
    """

    @property
    def capabilities(self) -> ReportingSourceCapabilitiesV1: ...

    def fetch_slice(
        self, request: ReportingSourceSliceRequestV1
    ) -> InlineFetchResult | Sequence[Mapping[str, Any]] | None | Awaitable[Any]: ...


@runtime_checkable
class ReportingBackgroundWorker(Protocol):
    """Optional managed-delivery or notification worker extension."""

    async def run_once(self) -> Any: ...


@runtime_checkable
class ReportingReceiptHandler(Protocol):
    """Optional reconciled-billing receipt task extension."""

    async def handle(
        self, request: dict[str, Any], *, account_id: str, consumer_id: str
    ) -> dict[str, Any]: ...


ReportingContextResolver = Callable[
    [ReportingConfiguration], "ReportingAccountContext | Awaitable[ReportingAccountContext]"
]
ReportingAgentOfferings = Sequence[ReportingDeliveryOffering | Mapping[str, Any]]
ReportingAgentOfferingsResolver = Callable[
    [str], ReportingAgentOfferings | Awaitable[ReportingAgentOfferings]
]
ReportingAgentResolver = Callable[[Any | None], str | Awaitable[str]]
ReportingAgentDefinitionVersions = Callable[
    [str],
    Mapping[str, ReportDefinitionContractVersion]
    | Awaitable[Mapping[str, ReportDefinitionContractVersion]],
]
ReportingOfferingSupport = Callable[
    [str, ReportingConfiguration, "ReportingAccountContext"], bool | Awaitable[bool]
]
ReportingOfferingDeactivation = Callable[
    [str, ReportingConfiguration, "ReportingAccountContext"], None | Awaitable[None]
]
ReportingCallerResolver = Callable[
    [Any, Any | None], "ReportingStatusCaller | Awaitable[ReportingStatusCaller]"
]
ReportingWorkerErrorHandler = Callable[[str, BaseException], Any | Awaitable[Any]]
ProducerFactory = Callable[..., ReportingProducer]


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    return value


def _thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw(item) for item in value]
    return value


def _wire(value: Any) -> dict[str, Any]:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json", exclude_none=True)
    if isinstance(value, Mapping):
        return {str(key): _thaw(item) for key, item in value.items()}
    raise TypeError(f"expected a request model or mapping, got {type(value).__name__}")


def _matches_public_contract(
    contract: ReportingContractIdentityV1, public: Mapping[str, Any]
) -> bool:
    """Compare the public offering's declared definition and profile with the source."""
    profile = public.get("reporting_profile", {})
    return all(
        declaration.get(name, expected) == expected
        for declaration, name, expected in (
            (public, "report_definition_id", contract.report_definition_id),
            (public, "report_definition_uri", contract.report_definition_uri),
            (public, "report_definition_sha256", contract.report_definition_sha256),
            (profile, "id", contract.reporting_profile),
            (profile, "version", contract.schema_version),
            (profile, "schema_uri", contract.schema_uri),
            (profile, "schema_sha256", contract.schema_sha256),
            (profile, "schema_dialect", contract.schema_dialect),
            (profile, "schema_ref_policy", contract.schema_ref_policy),
        )
    )


def _validate_account_source_requirements(
    configuration: ReportingConfiguration,
    context: ReportingAccountContext,
    offerings: Sequence[ProvisionalSnapshotOfferingV1 | AuthoritativeOfferingV1],
) -> None:
    """Reject account declarations that cannot serve any configured period."""
    try:
        period_ms = iso_duration_milliseconds_v1(configuration.schedule.period_duration)
        source_timezone = configuration.schedule.timezone_name(context.account_timezone)
    except ValueError as error:
        raise ReliableReportingConfigurationError(
            "reporting schedule cannot be served by the account source"
        ) from error
    for offering in offerings:
        if configuration.report_definition_id not in offering.product_ids:
            raise ReliableReportingConfigurationError(
                "report definition is outside the account source offering products"
            )
        if offering.source_timezone is not None and offering.source_timezone != source_timezone:
            raise ReliableReportingConfigurationError(
                "account source timezone does not match the reporting schedule"
            )
        minimum_ms = iso_duration_milliseconds_v1(offering.windowing.minimum_window)
        maximum_ms = iso_duration_milliseconds_v1(offering.windowing.maximum_window)
        provider_maximum_ms = (
            offering.provider_execution.maximum_window_days_per_request * 24 + 2
        ) * 3_600_000
        if not minimum_ms <= period_ms <= maximum_ms or period_ms > provider_maximum_ms:
            raise ReliableReportingConfigurationError(
                "reporting period is outside the account source window bounds"
            )
        requestable_metrics = {
            metric.name for metric in offering.metrics if metric.support in {"exact", "partial"}
        }
        if not set(context.requested_metrics).issubset(requestable_metrics):
            raise ReliableReportingConfigurationError(
                "requested metrics are unavailable in the account source offering"
            )
        exact_dimensions = {
            dimension.name for dimension in offering.dimensions if dimension.support == "exact"
        }
        if not set(context.requested_dimensions).issubset(exact_dimensions):
            raise ReliableReportingConfigurationError(
                "requested dimensions are unavailable in the account source offering"
            )


async def _resolve(value: Any) -> Any:
    return await value if inspect.isawaitable(value) else value


#: Principal tasks the managed subscription path serves.
_MANAGED_TASKS = frozenset({"get_principal", "sync_principal"})


def _written_account(params: Any, context: Any | None) -> str | None:
    """The account a served write names, when it names exactly one."""
    account_id = getattr(context, "account_id", None)
    if isinstance(account_id, str) and account_id:
        return account_id
    account = getattr(params, "account", None)
    if account is None and isinstance(params, Mapping):
        account = params.get("account")
    value = getattr(account, "account_id", None)
    if value is None and isinstance(account, Mapping):
        value = account.get("account_id")
    if value is None:
        value = getattr(getattr(account, "root", None), "account_id", None)
    return value if isinstance(value, str) and value else None


@dataclass(frozen=True)
class ReportingAccountContext:
    """Trusted source facts frozen for one configuration generation."""

    account_id: str
    adapter: str
    currency: str
    source_scope: Mapping[str, Any]
    account_timezone: str = "UTC"
    snapshot_offering_id: str | None = None
    official_offering_id: str | None = None
    requested_metrics: tuple[str, ...] = ("impressions", "spend")
    requested_dimensions: tuple[str, ...] = ()
    capability_offering: Mapping[str, Any] = field(default_factory=dict)
    publication_namespace: str = "reporting-source:default"
    slice_timeout: timedelta = timedelta(minutes=10)
    source_capabilities: ReportingSourceCapabilitiesV1 | None = None
    serving_agent_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "requested_metrics", tuple(self.requested_metrics))
        object.__setattr__(self, "requested_dimensions", tuple(self.requested_dimensions))
        if not self.account_id:
            raise ReliableReportingConfigurationError("account_id is required")
        if not _ROUTE_RE.fullmatch(self.adapter):
            raise ReliableReportingConfigurationError(
                "adapter must be a stable identifier containing only letters, digits, ._:-"
            )
        if not re.fullmatch(r"[A-Z]{3}", self.currency):
            raise ReliableReportingConfigurationError("currency must be an ISO 4217 alpha-3 code")
        try:
            ZoneInfo(self.account_timezone)
        except ZoneInfoNotFoundError as error:
            raise ReliableReportingConfigurationError(
                f"unknown account_timezone {self.account_timezone!r}"
            ) from error
        if self.snapshot_offering_id is None and self.official_offering_id is None:
            raise ReliableReportingConfigurationError(
                "at least one snapshot or official source offering is required"
            )
        if not self.requested_metrics:
            raise ReliableReportingConfigurationError("requested_metrics must not be empty")
        if self.slice_timeout <= timedelta(0):
            raise ReliableReportingConfigurationError("slice_timeout must be greater than zero")
        object.__setattr__(self, "source_scope", _freeze(self.source_scope))
        object.__setattr__(self, "capability_offering", _freeze(self.capability_offering))

    def producer_offerings(self) -> ProducerOfferings:
        return ProducerOfferings(
            snapshot_offering_id=self.snapshot_offering_id,
            official_offering_id=self.official_offering_id,
            publication_namespace=self.publication_namespace,
            requested_metrics=self.requested_metrics,
            requested_dimensions=self.requested_dimensions,
            currency=self.currency,
            source_scope=_thaw(self.source_scope),
            slice_timeout=self.slice_timeout,
        )

    def binding_sha256(self, *, include_serving_agent: bool = True) -> str:
        """Digest the account facts and complete public and source declarations."""
        if self.source_capabilities is None and self.serving_agent_id is None:
            raise ReliableReportingConfigurationError(
                "account binding digest requires source_capabilities"
            )
        public = ReportingDeliveryOffering.model_validate(
            _thaw(self.capability_offering)
        ).model_dump(mode="json", exclude_none=True)
        return canonical_json_sha256_v1(
            {
                "account_id": self.account_id,
                "adapter": self.adapter,
                "currency": self.currency,
                "source_scope": _thaw(self.source_scope),
                "account_timezone": self.account_timezone,
                "snapshot_offering_id": self.snapshot_offering_id,
                "official_offering_id": self.official_offering_id,
                "requested_metrics": self.requested_metrics,
                "requested_dimensions": self.requested_dimensions,
                "capability_offering": public,
                "publication_namespace": self.publication_namespace,
                "slice_timeout_microseconds": self.slice_timeout // timedelta(microseconds=1),
                "source_capabilities_sha256": (
                    self.source_capabilities.capabilities_sha256
                    if self.source_capabilities is not None
                    else None
                ),
                **(
                    {"serving_agent_id": self.serving_agent_id}
                    if include_serving_agent and self.serving_agent_id is not None
                    else {}
                ),
            }
        )


@dataclass(frozen=True)
class AdapterRegistration:
    name: str
    executor: ReportingSourceExecutor
    object_reader: ReportingStagingStore | None
    adapter: ReportingAdapter | None = None
    capability_offerings: tuple[Mapping[str, Any], ...] = ()


class _AuthorizedInlineSource(InlineReportingSource):
    """Forward the adopter's existing production authority without caching it."""

    def __init__(
        self,
        *,
        configuration_binding: Callable[
            [ReportingConfiguration], ReportingProductionSourceBinding | None
        ],
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._configuration_binding = configuration_binding

    def configuration_binding(
        self, configuration: ReportingConfiguration
    ) -> ReportingProductionSourceBinding | None:
        return self._configuration_binding(configuration)


class ReportingAdapterRegistry:
    """Named source adapters available to one service process."""

    def __init__(
        self,
        *,
        clock: Callable[[], datetime],
        staging: ReportingStagingStore | None = None,
        seals: ReportingSealStore | None = None,
    ) -> None:
        self._clock = clock
        self._staging = staging
        self._seals = seals
        self._registrations: dict[str, AdapterRegistration] = {}
        self._frozen = False

    def register(
        self,
        name: str,
        adapter: ReportingAdapter,
        *,
        staging: ReportingStagingStore | None = None,
        seals: ReportingSealStore | None = None,
        constituent_of: (
            Callable[[Mapping[str, Any], ReportingSourceSliceRequestV1], str | None] | None
        ) = None,
        capability_offerings: Sequence[ReportingDeliveryOffering | Mapping[str, Any]] = (),
    ) -> AdapterRegistration:
        """Wrap a small adapter using this service's default source storage.

        Managed adapters also implement the existing production source method
        ``configuration_binding(configuration)``. It is forwarded on every
        authorization check, without an SDK cache: revocation takes effect at
        the next dispatch or publish. Adopters own callback caching and latency.
        Explicit stores are borrowed and must have their schemas prepared.
        ``constituent_of`` supports row contracts with custom constituent keys;
        otherwise rows use media_buy_id, package_id, product_id or constituent_id.
        ``capability_offerings`` declares the public buyer contract before any
        account configures reporting. Source cadence alone cannot imply its SLA.
        """
        if not isinstance(adapter, ReportingAdapter):
            raise TypeError("adapter must expose capabilities and fetch_slice(request)")
        if staging is None:
            staging = self._staging if self._staging is not None else InMemoryStagingStore()
        if seals is None:
            seals = self._seals if self._seals is not None else InMemorySealStore()
        authority = getattr(adapter, "configuration_binding", None)
        source_type = _AuthorizedInlineSource if callable(authority) else InlineReportingSource
        executor = source_type(
            capabilities=adapter.capabilities,
            fetch=adapter.fetch_slice,
            staging=staging,
            seals=seals,
            constituent_of=constituent_of,
            clock=self._clock,
            **({"configuration_binding": authority} if callable(authority) else {}),
        )
        return self.register_executor(
            name,
            executor,
            object_reader=staging,
            adapter=adapter,
            capability_offerings=capability_offerings,
        )

    def register_executor(
        self,
        name: str,
        executor: ReportingSourceExecutor,
        *,
        object_reader: ReportingStagingStore | None,
        adapter: ReportingAdapter | None = None,
        capability_offerings: Sequence[ReportingDeliveryOffering | Mapping[str, Any]] = (),
    ) -> AdapterRegistration:
        """Advanced registration for custom manifest/staging implementations."""
        if self._frozen:
            raise ReliableReportingConfigurationError(
                "source registration is frozen after service initialization"
            )
        if not _ROUTE_RE.fullmatch(name):
            raise ReliableReportingConfigurationError(f"invalid adapter route {name!r}")
        if name in self._registrations:
            raise ReliableReportingConfigurationError(
                f"adapter route {name!r} is already registered"
            )
        registration = AdapterRegistration(
            name=name,
            executor=executor,
            object_reader=object_reader,
            adapter=adapter,
            capability_offerings=tuple(
                _freeze(
                    ReportingDeliveryOffering.model_validate(_wire(item)).model_dump(
                        mode="json", exclude_none=True
                    )
                )
                for item in capability_offerings
            ),
        )
        declared = {
            str(item["offering_id"]): item
            for registered in self._registrations.values()
            for item in registered.capability_offerings
        }
        for public in registration.capability_offerings:
            offering_id = str(public["offering_id"])
            if offering_id in declared and declared[offering_id] != public:
                raise ReliableReportingConfigurationError(
                    f"capability offering {offering_id!r} has conflicting declarations"
                )
            declared[offering_id] = public
            for finality in public["supported_finality"]:
                matching = [
                    source
                    for source in executor.capabilities.offerings
                    # The definition selected at admission determines which
                    # source class can prove an official delivery.
                    if (finality == "official" or isinstance(source, ProvisionalSnapshotOfferingV1))
                    and _matches_public_contract(source.contract, public)
                ]
                if not matching:
                    raise ReliableReportingConfigurationError(
                        f"capability offering {public['offering_id']!r} has no matching "
                        f"{finality} source contract on adapter {name!r}"
                    )
        self._registrations[name] = registration
        return registration

    def get(self, name: str) -> AdapterRegistration:
        try:
            return self._registrations[name]
        except KeyError as error:
            raise ReliableReportingConfigurationError(
                f"configuration names unregistered reporting adapter {name!r}"
            ) from error

    def bind_capabilities(
        self,
        registration: AdapterRegistration,
        capabilities: ReportingSourceCapabilitiesV1,
    ) -> AdapterRegistration:
        """Bind account capabilities to the registered source and its shared stores."""
        source = registration.executor
        if not isinstance(capabilities, ReportingSourceCapabilitiesV1):
            raise ReliableReportingConfigurationError(
                "account source_capabilities must be a checksummed declaration"
            )
        try:
            capabilities = ReportingSourceCapabilitiesV1.model_validate(
                capabilities.model_dump(mode="json")
            )
        except ValueError as error:
            raise ReliableReportingConfigurationError(
                "account source_capabilities checksum does not match its declaration"
            ) from error
        if not isinstance(source, InlineReportingSource) or type(source) not in (
            InlineReportingSource,
            _AuthorizedInlineSource,
        ):
            raise ReliableReportingConfigurationError(
                "account source_capabilities require a registered inline source"
            )
        if capabilities.adapter_build != source.capabilities.adapter_build:
            raise ReliableReportingConfigurationError(
                "account source_capabilities adapter build differs from the registered source"
            )
        source_type = type(source)
        try:
            bound = source_type(
                capabilities=capabilities,
                fetch=source._fetch,
                staging=source._staging,
                seals=source._seals,
                constituent_of=source._constituent_of,
                staged_commit_prefix=source._staged_commit_prefix,
                include_exception_detail=source.include_exception_detail,
                monetary_metrics=source._monetary,
                clock=source._clock,
                **(
                    {"configuration_binding": source._configuration_binding}
                    if isinstance(source, _AuthorizedInlineSource)
                    else {}
                ),
            )
        except ValueError as error:
            raise ReliableReportingConfigurationError(
                "account source_capabilities cannot be served by the registered inline source"
            ) from error
        return replace(registration, executor=bound)

    def freeze(self) -> None:
        self._frozen = True

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._registrations))


class _AgentDefinitionVersions(ReportDefinitionVersions):
    def __init__(self, base: ReportDefinitionVersions, registered: Sequence[Mapping[str, Any]]):
        super().__init__(base.known(), undeclared="withhold_from_pre_3_3")
        self._base = base
        self._registered = registered

    def serves(self, offering: Mapping[str, Any], adcp_version: str | None) -> bool:
        if self.version(offering.get("report_definition_sha256")) is None and any(
            _thaw(item) == offering for item in self._registered
        ):
            return self._base.serves(offering, adcp_version)
        return super().serves(offering, adcp_version)


@dataclass(frozen=True)
class _Binding:
    configuration: ReportingConfiguration
    context: ReportingAccountContext
    producer: ReportingProducer

    @property
    def missing_stabilization_lookup(self) -> bool:
        definition = self.configuration.definition
        return (
            definition is not None
            and isinstance(definition.finality_policy, ReportingStabilizedPolicy)
            and self.producer._stabilization_schedule_store() is None
        )

    @property
    def needs_close_recovery_check(self) -> bool:
        return self.missing_stabilization_lookup or (
            self.configuration.definition is not None
            and self.configuration.definition.finality_policy is not None
            and self.producer._optional_publication_store() is None
        )


class _MissingFinalityPolicyError(ReliableReportingConfigurationError):
    """A retained generation may still serve reads while its producer is unbound."""

    def __init__(self) -> None:
        super().__init__("official reporting requires a selected finality policy")


class _AccountContextResolutionError(Exception):
    """Distinguish resolver failures from invalid static configuration."""

    def __init__(self, error: Exception, *, permanent: bool = False) -> None:
        super().__init__("account context resolution failed")
        self.error = error
        self.permanent = permanent or isinstance(error, ReliableReportingConfigurationError)


@dataclass
class ReliableReportingTurn:
    """Result of one service turn across all frozen configuration routes."""

    configurations: dict[ReportingConfigurationGenerationKey, WorkerTurn] = field(
        default_factory=dict
    )
    configuration_errors: dict[ReportingConfigurationGenerationKey, BaseException] = field(
        default_factory=dict
    )
    configuration_definition_ids: dict[ReportingConfigurationGenerationKey, str] = field(
        default_factory=dict
    )
    extension_results: list[Any] = field(default_factory=list)
    extension_errors: dict[str, BaseException] = field(default_factory=dict)
    #: Reporting-subscription obligations written this turn.
    subscription_obligations_written: int = 0
    #: (principal subject, account_id, subscription_id) -> why it was not planned.
    subscription_errors: dict[tuple[str, str | None, str | None], BaseException] = field(
        default_factory=dict
    )
    #: What the issue observer's delivery did this turn, when one is configured.
    issue_events: ReportingIssueDelivery | None = None
    #: A background batch was still active. The closed obligations remain due in the ledger.
    latest_publication_deferred: bool = False

    @property
    def did_work(self) -> bool:
        return (
            any(turn.did_work for turn in self.configurations.values())
            or bool(self.extension_results)
            or bool(self.configuration_errors)
            or bool(self.extension_errors)
            or bool(self.subscription_obligations_written)
            or bool(self.subscription_errors)
            or (self.issue_events is not None and self.issue_events.did_work)
        )


class ReliableReportingService:
    """High-level owner of adapters, ledger handlers, workers, and lifecycle.

    Admitted calls own a task so transport cancellation cannot interrupt their
    cleanup. Invoke them outside caller-owned ledger transactions; use the
    low-level store API when composing an ambient transaction batch. Injected
    resources are borrowed unless explicitly transferred via ``owned_resources``.
    """

    def __init__(
        self,
        *,
        store: ReportingLedgerStore | None = None,
        account_context: ReportingContextResolver,
        caller_resolver: ReportingCallerResolver | None = None,
        consumer_status_enabled: bool = False,
        escalation: ReportingDeliveryEscalation | None = None,
        clock: Callable[[], datetime] | None = None,
        worker_interval: timedelta | None = None,
        maintenance_seconds: float | None = 60.0,
        producer_factory: ProducerFactory = ReportingProducer,
        read_jitter_window: timedelta | None = None,
        package_roster_resolver: PackageRosterResolver | None = None,
        media_buy_scope_resolver: MediaBuyScopeResolver | None = None,
        admit_all_media_buys: bool = False,
        materialization_worker: ReportingBackgroundWorker | None = None,
        notification_worker: ReportingBackgroundWorker | None = None,
        notification_attempt_store: Any | None = None,
        receipt_handler: ReportingReceiptHandler | None = None,
        reconciled_billing: bool = False,
        worker_error_handler: ReportingWorkerErrorHandler | None = None,
        issue_observer: ReportingIssueObserver | None = None,
        owned_resources: Sequence[ReportingServiceResource] = (),
        production: ReportingProductionOptions | None = None,
        automated_recovery_window: timedelta = timedelta(hours=6),
        status_retention_days: int = 400,
        status_walk_ttl: timedelta = _DEFAULT_STATUS_WALK_TTL,
        staging: ReportingStagingStore | None = None,
        seals: ReportingSealStore | None = None,
        initialize_source_storage: Callable[[], Awaitable[None]] | None = None,
        reporting_subscriptions: ReportingSubscriptionServiceOptions | None = None,
        subscriptions: SubscriptionOptions | None = None,
        storage: ReportingStorage | None = None,
        report_definition_versions: Mapping[str, ReportDefinitionContractVersion] | None = None,
        undeclared_report_definitions: UndeclaredReportDefinitions = "assume_pre_1_2",
        agent_offerings: ReportingAgentOfferingsResolver | None = None,
        serving_agent: ReportingAgentResolver | None = None,
        agent_definition_versions: ReportingAgentDefinitionVersions | None = None,
        capability_projection: Literal["installed", "manual"] = "installed",
        supports_frozen_offering: ReportingOfferingSupport | None = None,
        deactivate_unserved_generation: ReportingOfferingDeactivation | None = None,
        unrecoverable_generations: Literal["fail_startup", "set_aside"] = "fail_startup",
    ) -> None:
        """``staging``/``seals`` are the default source stores adapters register with;
        ``initialize_source_storage`` runs once at startup, after ``store.create_schema()``,
        so a durable storage distribution can install its own schema.

        ``subscriptions`` serves AdCP 3.3 principal-level reporting subscriptions
        on the managed path (see :mod:`adcp.reporting.subscriptions.managed`):
        its presence enables them, and the service derives the principal
        runtime, roster, buys, offerings and scheduling from the platform it is
        installed on. ``reporting_subscriptions`` is the advanced composition,
        where the host builds and links the engine itself. Without either the
        service is unchanged.

        ``storage`` is the one storage decision (:mod:`adcp.storage`):
        ``memory_storage()`` or ``postgres_storage(...)``. It supplies the
        ledger ``store``, the default ``staging``/``seals``, and the principal
        and subscription-state stores of the managed subscription path. Durable
        storage checks its schema version at startup instead of changing it.
        Pass ``storage`` or ``store``, not both.

        ``issue_observer`` is called once per lifecycle transition of a
        reporting issue (``opened``, ``escalated``, ``acknowledged``,
        ``waived``, ``resolved``) with a
        :class:`~adcp.reporting.issue_events.ReportingIssueEvent`, from the
        worker turn, after the transition commits. Delivery is at least once:
        deduplicate on ``event.event_id``. An observer that raises is reported
        to ``worker_error_handler`` and retried; it never fails a buyer's call.
        It needs a store that records issue events (the in-memory store, or
        adcp-reporting-storage 0.2.0b4+ with migration ``0008``) and a
        scheduled worker turn somewhere. See :mod:`adcp.reporting.issue_events`.

        ``report_definition_versions`` maps each advertised offering's
        ``report_definition_sha256`` to its definition's ``contract_version``.
        Buyers pinned below AdCP 3.3 accept only ``1.0`` and ``1.1``
        definitions, so a ``1.2`` offering is left out of their capabilities
        and a configuration they send that names one is refused
        (``UNSUPPORTED_FEATURE``). A production graph reads the version from
        its verifier's definition bytes instead, and refuses at boot a
        ``1.2`` offering under a protocol pin below 3.3. An offering whose
        version is neither declared nor readable is served to everyone under
        ``undeclared_report_definitions="assume_pre_1_2"`` (the default, with
        a boot warning naming it), or withheld from buyers below 3.3 under
        ``"withhold_from_pre_3_3"``. Product catalogs are the seller's own:
        leave ``1.2`` offering ids out of ``reporting_delivery_offering_ids``
        on products served to buyers below 3.3. See
        :mod:`adcp.reporting.definition_versions`.

        ``unrecoverable_generations`` decides what startup does with a stored
        configuration generation it cannot bind again, for example one whose
        frozen account binding the resolved account context no longer
        satisfies. ``"fail_startup"`` (the default) fails startup, so a
        release that cannot serve its stored generations never becomes ready.
        ``"set_aside"`` starts every other generation and account instead: the
        failed generation is logged, kept in :attr:`initialization_errors` and
        reported in each turn's ``configuration_errors``. A configuration
        error is not retried until ``configure`` is called for it again; any
        other error is retried on the next worker turn. A multi-tenant seller
        should opt in, so one tenant's bad generation cannot stop every
        tenant. It applies to the generations startup recovers from the
        store (a service without ``production=``)."""
        if storage is not None:
            from adcp.storage import ReportingStorage

            if not isinstance(storage, ReportingStorage):
                raise ReliableReportingConfigurationError(
                    "storage must be memory_storage() or postgres_storage(...)"
                )
            if store is not None:
                raise ReliableReportingConfigurationError("pass storage or store, not both")
            store = storage.ledger
            staging = staging if staging is not None else storage.staging
            seals = seals if seals is not None else storage.seals
            if storage.close is not None:
                owned_resources = (*owned_resources, ReportingServiceResource(close=storage.close))
        if store is None:
            raise ReliableReportingConfigurationError(
                "pass storage=memory_storage() or postgres_storage(...), or a ledger store="
            )
        if not isinstance(status_walk_ttl, timedelta) or status_walk_ttl <= timedelta(0):
            raise ValueError("status_walk_ttl must be a positive timedelta")
        if maintenance_seconds is not None and not 0.01 <= maintenance_seconds <= 86_400:
            raise ValueError("maintenance_seconds must be from 0.01 to 86400 or None")
        if capability_projection not in ("installed", "manual"):
            raise ReliableReportingConfigurationError("invalid capability_projection")
        if unrecoverable_generations not in ("fail_startup", "set_aside"):
            raise ReliableReportingConfigurationError("invalid unrecoverable_generations")
        if agent_offerings is not None and (
            production is not None
            or subscriptions is not None
            or reporting_subscriptions is not None
        ):
            raise ReliableReportingConfigurationError(
                "agent offerings require a core service without managed production or subscriptions"
            )
        if agent_offerings is not None:
            from adcp.reporting.ledger.producer_progress import ReportingProducerProgress

            if supports_frozen_offering is None or deactivate_unserved_generation is None:
                raise ReliableReportingConfigurationError(
                    "agent offerings require supports_frozen_offering and "
                    "deactivate_unserved_generation"
                )
            if (
                producer_factory is not ReportingProducer
                or not callable(getattr(store, "commit_agent_obligation", None))
                or isinstance(store, ReportingProducerProgress)
            ):
                raise ReliableReportingConfigurationError(
                    "agent offerings require a core ledger with lifecycle fencing"
                )
        self._storage = storage
        self._agent_offerings = agent_offerings
        self._capability_projection = capability_projection
        self._unrecoverable_generations = unrecoverable_generations
        self._serving_agent = serving_agent
        self._agent_definition_versions_resolver = agent_definition_versions
        self._supports_frozen_offering = supports_frozen_offering
        self._deactivate_unserved_generation = deactivate_unserved_generation
        self._definition_versions = ReportDefinitionVersions(
            report_definition_versions, undeclared=undeclared_report_definitions
        )
        self._warned_definitions: set[str] = set()
        if production is not None and (
            caller_resolver is not None
            or producer_factory is not ReportingProducer
            or read_jitter_window is not None
            or worker_interval is not None
            or materialization_worker is not None
            or notification_worker is not None
            or notification_attempt_store is not None
            or receipt_handler is not None
            or reconciled_billing
            or worker_error_handler is not None
        ):
            raise ReliableReportingConfigurationError(
                "production options compose their own workers, admission and receipt handlers"
            )
        if production is not None and issue_observer is not None:
            raise ReliableReportingConfigurationError(
                "issue_observer is not supported with production= yet "
                "(adcp-client-python#1873); compose the service without production= to "
                "observe reporting issues"
            )
        if subscriptions is not None and reporting_subscriptions is not None:
            raise ReliableReportingConfigurationError(
                "pass subscriptions (managed) or reporting_subscriptions (advanced), not both"
            )
        if (
            production is not None
            and reporting_subscriptions is not None
            and reporting_subscriptions.bind_managed_generation is None
        ):
            raise ReliableReportingConfigurationError(
                "production serves reporting subscriptions through managed delivery; "
                "supply reporting_subscriptions.bind_managed_generation"
            )
        if (
            production is not None
            and subscriptions is not None
            and subscriptions.bind_managed_generation is None
        ):
            raise ReliableReportingConfigurationError(
                "production serves reporting subscriptions through managed delivery; "
                "supply SubscriptionOptions.bind_managed_generation"
            )
        effective_clock = clock or (lambda: datetime.now(timezone.utc))
        self.store = store
        self._production: ReportingProductionSupport | None = None
        self._production_options = production
        self._initialize_source_storage = initialize_source_storage
        self.sources = ReportingAdapterRegistry(clock=effective_clock, staging=staging, seals=seals)
        self._context_resolver = account_context
        self._caller_resolver = caller_resolver or (
            self._managed_caller if subscriptions is not None else self._default_caller
        )
        self._consumer_status_enabled = consumer_status_enabled
        self._escalation = escalation or ReportingDeliveryEscalation()
        self._clock = effective_clock
        if automated_recovery_window < timedelta(0) or status_retention_days < 1:
            raise ReliableReportingConfigurationError("invalid reporting recovery/retention policy")
        self._automated_recovery_window = automated_recovery_window
        self._status_retention_days = status_retention_days
        self._status_walk_ttl = status_walk_ttl
        self._worker_interval = worker_interval
        self.maintenance_seconds = maintenance_seconds
        self.maintenance_report: dict[str, dict[str, int]] = {}
        self._producer_factory = producer_factory
        # Preserve the existing custom-factory keyword contract unless the
        # caller explicitly opts into forwarding this additional setting.
        self._pass_read_jitter_window = (
            producer_factory is ReportingProducer or read_jitter_window is not None
        )
        self._read_jitter_window = (
            timedelta(minutes=5) if read_jitter_window is None else read_jitter_window
        )
        self._package_roster_resolver = package_roster_resolver
        self._media_buy_scope_resolver = media_buy_scope_resolver
        # Off until every reporting process reads storage contract 3: an
        # earlier-release process reads an all_media_buys generation as an
        # exact empty scope and would commit proven zero-buy obligations.
        self._admit_all_media_buys = admit_all_media_buys
        if self._read_jitter_window < timedelta(0):
            raise ReliableReportingConfigurationError("read jitter window must be nonnegative")
        self._materialization_worker = materialization_worker
        self._notification_worker = notification_worker
        # One notification run at a time in this process: the scheduled
        # notification loop and a turn's end-of-pass run share this lock.
        self._notification_lock = asyncio.Lock()
        self._notification_attempt_store = notification_attempt_store
        self._receipt_handler = receipt_handler
        self._reconciled_billing = reconciled_billing
        self._worker_error_handler = worker_error_handler
        self._issue_events: ReportingIssueEventDispatcher | None = None
        if issue_observer is not None:
            self._issue_events = self._issue_event_dispatcher(store, issue_observer)
        self._bindings: dict[ReportingConfigurationGenerationKey, _Binding] = {}
        self._pending_bindings: dict[ReportingConfigurationGenerationKey, _Binding] = {}
        self._initialized = False
        self._configuration_lock = asyncio.Lock()
        self._initialization_errors: dict[ReportingConfigurationGenerationKey, Exception] = {}
        self._initialization_error_configurations: dict[
            ReportingConfigurationGenerationKey, ReportingConfiguration
        ] = {}
        self._pending_recovery: dict[
            ReportingConfigurationGenerationKey, ReportingConfiguration
        ] = {}
        self._pending_deactivations: dict[
            ReportingConfigurationGenerationKey,
            tuple[ReportingConfiguration, ReportingAccountContext],
        ] = {}
        self._turn_lock = asyncio.Lock()
        self._latest_close_slots: asyncio.Semaphore | None = None
        self._latest_publication: asyncio.Task[None] | None = None
        self._generation_locks: dict[ReportingConfigurationGenerationKey, asyncio.Lock] = {}
        self._generation_lock_users: dict[ReportingConfigurationGenerationKey, int] = {}
        self._lock_retry_tasks: dict[ReportingConfigurationGenerationKey, asyncio.Task[None]] = {}
        self._lock_retry_slots = asyncio.Semaphore(_LOCK_RETRY_CONCURRENCY)
        self._scheduled_retry_enabled = False
        self._subscriptions = reporting_subscriptions
        self._subscription_planner: Any | None = None
        self._managed: ManagedSubscriptions | None = None
        if subscriptions is not None:
            from adcp.reporting.subscriptions.managed import ManagedSubscriptions

            try:
                self._managed = ManagedSubscriptions(
                    subscriptions,
                    clock=effective_clock,
                    status_retention_days=status_retention_days,
                    report=self._report_planning_failure,
                    principal_store=None if storage is None else storage.principals,
                    state_store=None if storage is None else storage.subscriptions,
                )
            except TypeError as error:
                raise ReliableReportingConfigurationError(str(error)) from None
            owned_resources = (
                *owned_resources,
                ReportingServiceResource(close=self._managed.aclose),
            )
        if reporting_subscriptions is not None and production is None:
            self._build_subscription_planner()
        self._lifecycle = _ServiceLifecycle(
            self._initialize,
            resources=(
                (*owned_resources, ReportingServiceResource(close=self._close_production))
                if production is not None
                else owned_resources
            ),
            configuration_error=ReliableReportingConfigurationError,
        )

    def _issue_event_dispatcher(
        self, store: ReportingLedgerStore, observer: ReportingIssueObserver
    ) -> ReportingIssueEventDispatcher:
        from adcp.reporting.issue_events import ReportingIssueEventDispatcher
        from adcp.reporting.ledger.issue_events import (
            ReportingIssueEventStore,
            supports_issue_events,
        )

        if not callable(observer):
            raise ReliableReportingConfigurationError("issue_observer must be callable")
        if not supports_issue_events(store):
            raise ReliableReportingConfigurationError(
                f"issue_observer needs a ledger store that records issue events, and "
                f"{type(store).__name__} does not: use memory_storage(), or "
                "postgres_storage(...) with adcp-reporting-storage 0.2.0b4 or later "
                "(pip install -U adcp-reporting-storage), then run python -m adcp migrate"
            )
        return ReportingIssueEventDispatcher(
            cast(ReportingIssueEventStore, store),
            observer,
            escalation=self._escalation,
            on_error=self._report_worker_error,
        )

    @classmethod
    def from_production(
        cls,
        production: ReportingProductionSupport,
        *,
        owned_resources: Sequence[ReportingServiceResource] = (),
    ) -> ReliableReportingService:
        """Own a preassembled B2 graph with durable fixed-profile admission.

        Mount the exact handler returned by ``install(application)`` before
        startup. This explicit bridge requires the real production components
        and a source registry; it is not an adapter-first component factory.
        Production tasks use their existing indexed leases. Pools and providers
        stay borrowed unless explicitly transferred in ``owned_resources``.
        """
        from adcp.reporting.production.service import ReportingProductionSupport

        if (
            type(production) is not ReportingProductionSupport
            or production.source_registry is None
            or production._task is not None
            or production._closed
            or production._service_lifecycle is not None
        ):
            raise ReliableReportingConfigurationError(
                "requires an unstarted registered production graph"
            )

        def unavailable(_: ReportingConfiguration) -> ReportingAccountContext:
            raise ReliableReportingConfigurationError(
                "production requires typed sync_accounts admission"
            )

        service = cls(
            store=production.store,
            account_context=unavailable,
            owned_resources=(*owned_resources, ReportingServiceResource(close=production.aclose)),
        )
        service._production = production
        # The graph read its definitions' versions when it was built.
        service._definition_versions = production.definition_versions
        production._service_lifecycle = service._lifecycle
        return service

    @classmethod
    def memory(
        cls,
        *,
        account_context: ReportingContextResolver,
        caller_resolver: ReportingCallerResolver | None = None,
        clock: Callable[[], datetime] | None = None,
        production: ReportingProductionOptions | None = None,
        **kwargs: Any,
    ) -> ReliableReportingService:
        """Create a deterministic in-memory service for tests and pilots."""
        from adcp.reporting.production.memory import InMemoryReportingProductionStore

        store = (
            InMemoryReportingProductionStore(clock=clock, notifications=production.notifications)
            if production is not None
            else InMemoryReportingLedgerStore(clock=clock)
        )
        return cls(
            store=store,
            account_context=account_context,
            caller_resolver=caller_resolver,
            clock=clock,
            production=production,
            **kwargs,
        )

    def _build_subscription_planner(self) -> None:
        from adcp.reporting.subscriptions.ledger import SubscriptionObligationPlanner

        assert self._subscriptions is not None
        try:
            self._subscription_planner = SubscriptionObligationPlanner(
                self.store,
                offerings=self._subscriptions.engine.offerings,
                currency=self._subscription_currency,
                definitions=self._subscriptions.definitions,
                automated_recovery_window=self._automated_recovery_window,
                status_retention_days=self._status_retention_days,
                install=self._install_subscription_generation,
                package_roster_resolver=self._package_roster_resolver,
            )
        except TypeError as error:
            raise ReliableReportingConfigurationError(str(error)) from None

    def _compose_managed(self) -> None:
        """Build the managed subscription runtime from the registered offerings (once)."""
        managed = self._managed
        if managed is None or managed.composed:
            return
        if self._production_options is not None:
            offerings = [_wire(item.offering) for item in self._production_options.offerings]
        else:
            offerings = [
                dict(item)
                for name in self.sources.names
                for item in self.sources.get(name).capability_offerings
            ]
        self._subscriptions = managed.compose([_thaw(item) for item in offerings])
        if self._production_options is None:
            self._build_subscription_planner()

    @property
    def principals(self) -> Any:
        """The principal runtime the managed subscription path owns.

        A :class:`~adcp.server.PrincipalService`; use it, for example, to make
        a ``sync_accounts`` implementation reject a ``delivery_config_id`` that
        equals one of the caller's subscription ids.
        """
        if self._managed is None:
            raise ReliableReportingConfigurationError(
                "the principal runtime belongs to ReliableReportingService(subscriptions=...)"
            )
        self._compose_managed()
        return self._managed.principals

    async def get_principal(self, request: Any, context: Any | None = None) -> Any:
        """Serve ``get_principal`` from the managed principal runtime."""
        managed = self._require_managed()
        return await managed.get_principal(request, context)

    async def sync_principal(self, request: Any, context: Any | None = None) -> Any:
        """Serve ``sync_principal`` and reconcile the principal when it changed."""
        managed = self._require_managed()
        return await managed.sync_principal(request, context)

    async def touch(self, *, account_id: str | None = None, context: Any | None = None) -> None:
        """Reconcile now after a change the SDK did not serve (a seller UI, a batch job).

        Reconciles every principal whose subscriptions include ``account_id``
        (and the principal ``context`` authenticates, if given). The worker's
        boundary sweep catches such changes anyway; this is for immediacy.
        """
        managed = self._require_managed()
        await managed.touch(account_id=account_id, context=context)

    async def explain_coverage(
        self,
        principal: Any,
        account_id: str,
        *,
        period: Any,
        subscription_id: str | None = None,
        media_buy_id: str | None = None,
        offering_id: str | None = None,
        invisible_buys: Sequence[Any] = (),
        now: datetime | None = None,
    ) -> list[Any]:
        """Why each selected period is, or is not, owed: the seller's ``CoverageTrace`` list.

        ``period`` is a ``YYYY-MM-DD`` local date read in each offering's
        zone, an instant, or ``{"start", "end"}``. Omit ``subscription_id``
        for every subscription covering the account and ``media_buy_id`` for
        every buy. Traces carry ``side="seller"`` and a ``seller_only`` block;
        call ``trace.for_buyer()`` before showing one to a buyer. See
        :func:`adcp.reporting.subscriptions.explain_subscription_coverage`.
        """
        if self._managed is not None:
            self._compose_managed()
        if self._subscriptions is None:
            raise ReliableReportingConfigurationError(
                "explain_coverage needs ReliableReportingService(subscriptions=...) or "
                "reporting_subscriptions=..."
            )
        return await self._subscriptions.engine.explain_coverage(
            principal,
            account_id,
            period=period,
            subscription_id=subscription_id,
            media_buy_id=media_buy_id,
            offering_id=offering_id,
            invisible_buys=invisible_buys,
            now=self._clock() if now is None else now,
        )

    @property
    def grants(self) -> Any:
        """Push grant changes into the grant journal (``await reporting.grants.changed(...)``).

        See :class:`~adcp.reporting.subscriptions.managed.SubscriptionGrants`.
        """
        return self._require_managed().grants

    async def _project_accounts(self, response: Any, context: Any | None) -> Any:
        """Serve the grant journal's ``authorized_at`` on an account response."""
        if self._managed is None:
            return response
        return await self._managed.project_accounts(response, context)

    def _require_managed(self) -> ManagedSubscriptions:
        if self._managed is None:
            raise ReliableReportingConfigurationError(
                "principal tasks are served by ReliableReportingService(subscriptions=...)"
            )
        self._compose_managed()
        return self._managed

    def _bind_handler(self, handler: Any) -> None:
        """Called by the decisioning ``PlatformHandler`` serving the installed platform."""
        if self._managed is not None:
            self._managed.bind_handler(handler)

    async def _subscription_write(self, account_id: str | None, context: Any | None) -> None:
        """Trigger: a served account or media-buy write may change what is owed.

        Queues the reconcile on the background drain, so the buyer's write
        never waits for it.
        """
        if self._managed is None or not self._managed.composed:
            return
        try:
            await self._managed.trigger(account_id=account_id, context=context)
        except Exception:  # noqa: BLE001 - a trigger never fails the buyer's write
            logger.exception("Reliable Reporting subscription trigger failed")

    async def drain_subscription_triggers(self) -> None:
        """Wait until every reconcile queued by served writes has run (tests, shutdown)."""
        if self._managed is not None:
            await self._managed.drain()

    def _compose_production(self) -> None:
        if self._production_options is None or self._production is not None:
            return
        from adcp.reporting.production.store import ReportingProductionStore

        if (
            not isinstance(self.store, ReportingProductionStore)
            or not self.store.is_sdk_production_store()
        ):
            raise ReliableReportingConfigurationError(
                "production options require a memory or postgres production store"
            )
        subscriptions = self._subscriptions
        self._production = self._production_options._compose(
            store=self.store,
            sources=self.sources,
            account_context=self._context_resolver,
            clock=self._clock,
            escalation=self._escalation,
            consumer_status_enabled=self._consumer_status_enabled,
            authorize_subscription_delivery=(
                subscriptions.engine.authorizes_delivery if subscriptions is not None else None
            ),
            definition_versions=self._definition_versions,
            maintenance_seconds=self.maintenance_seconds,
        )
        self._production._service_lifecycle = self._lifecycle
        if subscriptions is not None:
            self._compose_production_subscriptions()
        self.sources.freeze()

    def _compose_production_subscriptions(self) -> None:
        """Serve reporting subscriptions through production managed delivery."""
        from adcp.reporting.service_subscriptions import ProductionSubscriptionHooks
        from adcp.reporting.subscriptions.ledger import SubscriptionObligationPlanner

        support, subscriptions = self._production, self._subscriptions
        assert support is not None and subscriptions is not None
        if not all(
            callable(getattr(self.store, name, None))
            for name in (
                "admit_subscription_generation",
                "subscription_generation_admitted",
                "commit_subscription_obligation",
                "production_owed_sets",
            )
        ):
            raise ReliableReportingConfigurationError(
                "this production store cannot hold reporting-subscription owed sets"
            )
        offerings = {item.offering_id: item for item in support.offerings}
        try:
            self._subscription_planner = SubscriptionObligationPlanner(
                self.store,
                offerings=subscriptions.engine.offerings,
                # The installed verification key is the definition each
                # managed generation must report against.
                definitions={
                    offering_id: item.verification_key.definition
                    for offering_id, item in offerings.items()
                },
                currency=lambda configuration: (
                    self._production_offering(configuration).producer._offerings.currency
                ),
                automated_recovery_window=support.automated_recovery_window,
                status_retention_days=support.status_retention_days,
                install=self._install_production_generation,
                commit=self._commit_production_obligation,
                package_roster_resolver=self._package_roster_resolver,
            )
        except TypeError as error:
            raise ReliableReportingConfigurationError(str(error)) from None
        support.subscription_cycle = self._production_subscription_cycle
        support.subscription_hooks = ProductionSubscriptionHooks(subscriptions, self.store)

    def _production_offering(self, configuration: ReportingConfiguration) -> Any:
        assert self._production is not None and configuration.subscription is not None
        wanted = configuration.subscription.offering_id
        matches = [o for o in self._production.offerings if o.offering_id == wanted]
        if len(matches) != 1:
            raise ReliableReportingConfigurationError(
                f"offering {wanted!r} is not a production offering"
            )
        return matches[0]

    async def _install_production_generation(
        self, configuration: ReportingConfiguration, version: Mapping[str, Any]
    ) -> None:
        """Bind, admit and activate a managed subscription generation (idempotent)."""
        from adcp.reporting.service_subscriptions import check_managed_binding

        assert self._production is not None and self._subscriptions is not None
        binder = self._subscriptions.bind_managed_generation
        assert binder is not None and configuration.subscription is not None
        if await self.store.subscription_generation_admitted(  # type: ignore[attr-defined]
            configuration
        ):
            return  # bound once, before its first obligation
        binding = await _resolve(binder(configuration, version))
        check_managed_binding(binding, configuration, version)
        await self.store.admit_subscription_generation(  # type: ignore[attr-defined]
            configuration, binding, offering_id=configuration.subscription.offering_id
        )
        await self._production.activate(account_id=configuration.account_id)

    async def _commit_production_obligation(
        self, configuration: ReportingConfiguration, obligation: Any
    ) -> Any:
        """Commit an owed obligation with the constituents of exactly its media buys.

        The host's current source binding is the authorized pool; every media
        buy the obligation owes must be in it, or the subscription fails to
        plan this turn and nothing is written.
        """
        from adcp.reporting.production.contracts import (
            ReportingProductionSource,
            ReportingProductionSourceBinding,
        )
        from adcp.reporting.source import MediaBuyConstituentV1

        offering = self._production_offering(configuration)
        source = offering.producer._source
        if not isinstance(source, ReportingProductionSource):
            raise ReliableReportingConfigurationError("production source is unavailable")
        binding = source.configuration_binding(configuration)
        if type(binding) is not ReportingProductionSourceBinding:
            raise LedgerConflictError(
                "SOURCE_UNAUTHORIZED", "the source does not authorize this generation"
            )
        binding.check(configuration, source.capabilities, offering.source_offering_id)
        pool = dict(binding.media_buy_products)
        missing = sorted(set(obligation.media_buy_ids) - set(pool))
        if missing:
            raise LedgerConflictError(
                "SOURCE_UNAUTHORIZED",
                "the source does not authorize every media buy the subscription owes",
            )
        constituents = tuple(
            MediaBuyConstituentV1(
                constituent_id=media_buy_id,
                media_buy_id=media_buy_id,
                product_id=pool[media_buy_id],
            )
            for media_buy_id in sorted(obligation.media_buy_ids)
        )
        return await self.store.commit_subscription_obligation(  # type: ignore[attr-defined]
            configuration, obligation, constituents
        )

    async def _production_subscription_cycle(self) -> None:
        from adcp.reporting.service_subscriptions import plan_subscription_cycle

        assert self._production is not None and self._subscriptions is not None
        production = self._production
        if self._managed is not None:
            for failure in await self._managed.sweep(now=self._clock()):
                await self._report_planning_failure(failure)
        _, failures = await plan_subscription_cycle(
            self._subscriptions,
            self._subscription_planner,
            now=self._clock(),
            stopping=lambda: production._stop.is_set(),
        )
        for failure in failures:
            await self._report_planning_failure(failure)

    async def _close_production(self) -> None:
        if self._production is not None:
            await self._production.aclose()

    async def configure(
        self,
        configuration: ReportingConfiguration,
        *,
        adcp_version: str | None = None,
        serving_agent_id: str | None = None,
    ) -> None:
        """Resolve trusted account facts once and freeze this generation's route.

        Pass ``adcp_version`` as the release the buyer's ``sync_accounts`` was
        served at (``context.resolved_adcp_version``). A configuration whose
        offering's report definition that release cannot accept (a ``1.2``
        definition below AdCP 3.3) is refused with ``UNSUPPORTED_FEATURE``
        before anything is installed. Without it the buyer is taken to be on
        the SDK's release.
        """
        if self._production is not None or self._production_options is not None:
            raise ReliableReportingConfigurationError(
                "production requires typed sync_accounts admission"
            )
        if configuration.media_buy_scope == "all_media_buys" and not self._admit_all_media_buys:
            raise LedgerConflictError(
                "UNSUPPORTED_FEATURE",
                "all_media_buys admission is off; enable admit_all_media_buys once every "
                "reporting process reads storage contract 3",
            )
        reject_unsupported_media_buy_scope(
            configuration, resolver_wired=self._media_buy_scope_resolver is not None
        )

        async def configure() -> None:
            async with self._configuration_lock:
                await self._configure(
                    configuration, adcp_version=adcp_version, serving_agent_id=serving_agent_id
                )

        await self._lifecycle.call(configure, before_start=True)

    def _refuse_unserved_offering(
        self,
        configuration: ReportingConfiguration,
        offering: Mapping[str, Any],
        adcp_version: str | None,
        *,
        versions: ReportDefinitionVersions | None = None,
    ) -> None:
        """Refuse a configuration naming an offering the caller's release cannot accept."""
        public = _thaw(offering)
        versions = versions or self._definition_versions
        if versions.serves(public, adcp_version):
            return
        offering_id = str(public.get("offering_id"))
        raise LedgerConflictError(
            "UNSUPPORTED_FEATURE",
            versions.refusal_message(public),
            field="reporting_delivery_configs",
            # Server-held values only: details reach the caller's model context.
            details={"offering_id": offering_id},
        )

    async def _configure(
        self,
        configuration: ReportingConfiguration,
        *,
        persist: bool = True,
        recovering: bool = False,
        retrying: bool = False,
        adcp_version: str | None = None,
        serving_agent_id: str | None = None,
    ) -> None:
        key = configuration.generation_key
        existing = self._bindings.get(key) or self._pending_bindings.get(key)
        if existing is not None:
            if self._agent_offerings is not None and not recovering:
                await self._check_agent_offering(
                    configuration, serving_agent_id, existing.context, adcp_version
                )
            self._refuse_unserved_offering(
                configuration, existing.context.capability_offering, adcp_version
            )
            if existing.configuration != configuration:
                raise ReliableReportingConfigurationError(
                    f"configuration {key.delivery_config_id}@{key.delivery_config_version} "
                    f"for account {key.account_id!r} is already frozen with other facts"
                )
            return
        resolver = self._context_resolver
        if configuration.owed_set and self._managed is not None:
            resolver = self._managed.options.configure or resolver
        try:
            if configuration.required_finality == "official" and (
                configuration.definition is None or configuration.definition.finality_policy is None
            ):
                raise _MissingFinalityPolicyError()
            context = await _resolve(resolver(configuration))
        except Exception as error:
            if recovering:
                raise _AccountContextResolutionError(
                    error, permanent=isinstance(error, _MissingFinalityPolicyError)
                ) from error
            raise
        try:
            if not isinstance(context, ReportingAccountContext):
                raise TypeError("account_context must resolve ReportingAccountContext")
            if context.account_id != configuration.account_id:
                raise ReliableReportingConfigurationError(
                    "resolved account context does not match the configuration account"
                )
            # An owed set never derives periods from its schedule: each
            # obligation carries its own period and source timezone.
            if (
                not configuration.owed_set
                and context.account_timezone != configuration.account_timezone
            ):
                raise ReliableReportingConfigurationError(
                    "resolved account timezone does not match the configuration timezone"
                )
            registration = self.sources.get(context.adapter)
            if context.source_capabilities is not None:
                registration = self.sources.bind_capabilities(
                    registration, context.source_capabilities
                )
                digest = configuration.account_binding_sha256
                if digest != context.binding_sha256() and not (
                    recovering
                    and self._agent_offerings is not None
                    and digest == context.binding_sha256(include_serving_agent=False)
                ):
                    raise ReliableReportingConfigurationError(
                        "account binding does not match the frozen configuration generation"
                    )
            elif configuration.account_binding_sha256 is not None and (
                self._agent_offerings is None or not context.serving_agent_id
            ):
                raise ReliableReportingConfigurationError(
                    "account binding requires source_capabilities"
                )
            elif configuration.account_binding_sha256 is not None and (
                configuration.account_binding_sha256 != context.binding_sha256()
            ):
                raise ReliableReportingConfigurationError(
                    "account binding does not match the frozen configuration generation"
                )
            if self._agent_offerings is not None:
                if recovering and configuration.account_binding_sha256 is None:
                    pass
                elif not context.serving_agent_id or configuration.account_binding_sha256 is None:
                    raise ReliableReportingConfigurationError(
                        "agent offering requires a pinned generation"
                    )
                elif recovering:
                    if self._supports_frozen_offering is None:
                        raise ReliableReportingConfigurationError(
                            "recovery requires supports_frozen_offering"
                        )
                    try:
                        supported = await _resolve(
                            self._supports_frozen_offering(
                                context.serving_agent_id, configuration, context
                            )
                        )
                    except Exception as error:
                        raise _AccountContextResolutionError(error, permanent=False) from error
                    if type(supported) is not bool:
                        raise _AccountContextResolutionError(
                            TypeError("supports_frozen_offering must return a boolean"),
                            permanent=False,
                        )
                    if not supported:
                        if configuration.deactivated_at is None:
                            self._pending_deactivations[key] = (configuration, context)
                        raise _AccountContextResolutionError(
                            RuntimeError("frozen offering cannot be served"),
                            permanent=False,
                        )
                else:
                    await self._check_agent_offering(
                        configuration, serving_agent_id, context, adcp_version
                    )
        except _AccountContextResolutionError:
            raise
        except Exception as error:
            if retrying or (
                recovering
                and self._agent_offerings is not None
                and isinstance(error, ReliableReportingConfigurationError)
            ):
                raise _AccountContextResolutionError(error, permanent=True) from error
            raise
        # Check registered source facts separately from the returned account
        # context. Initial setup failures abort startup; queued retries record
        # configuration errors without interrupting healthy bindings.
        if registration.executor.capabilities.scope != "effective_account":
            raise ReliableReportingConfigurationError(
                "registered source capabilities must be scoped to an effective account"
            )
        try:
            self._refuse_unserved_offering(configuration, context.capability_offering, adcp_version)
            offerings = context.producer_offerings()
            if not isinstance(offerings, ProducerOfferings):
                raise TypeError("producer_offerings must return ProducerOfferings")
            snapshot = next(
                (
                    offering
                    for offering in registration.executor.capabilities.offerings
                    if offering.offering_id == offerings.snapshot_offering_id
                ),
                None,
            )
            offerings = replace(
                offerings,
                snapshot_requests_official_close=(
                    isinstance(snapshot, ProvisionalSnapshotOfferingV1)
                    and snapshot.official_close_lag is not None
                ),
            )
        except Exception as error:
            if retrying or (recovering and isinstance(error, _MissingFinalityPolicyError)):
                raise _AccountContextResolutionError(error, permanent=True) from error
            raise
        producer = self._producer_factory(
            source=registration.executor,
            offerings=offerings,
            store=self.store,
            object_reader=registration.object_reader,
            escalation=self._escalation,
            worker_id=f"reporting-service:{context.adapter}",
            clock=self._clock,
            **(
                {"read_jitter_window": self._read_jitter_window}
                if self._pass_read_jitter_window
                else {}
            ),
            **(
                {"configuration_fence": getattr(self.store, "commit_agent_obligation")}
                if self._agent_offerings is not None
                else {}
            ),
            **(
                {"package_roster_resolver": self._package_roster_resolver}
                if self._package_roster_resolver is not None
                else {}
            ),
            # The opt-in is enforced here too, where every route to a producer
            # passes (including a configure override that skips this class's
            # checks): without it no producer can close an all_media_buys period.
            **(
                {"media_buy_scope_resolver": self._media_buy_scope_resolver}
                if self._media_buy_scope_resolver is not None and self._admit_all_media_buys
                else {}
            ),
        )
        try:
            frozen = None
            if configuration.definition and isinstance(
                configuration.definition.finality_policy, ReportingStabilizedPolicy
            ):
                frozen = await producer._recover_stabilization_schedule(
                    configuration, required=producer._stabilization_requested(configuration)
                )
            policy = self._validate_offerings(
                configuration,
                context,
                registration,
                frozen=frozen,
                check_declaration=(
                    self._agent_offerings is None
                    or (recovering and configuration.account_binding_sha256 is None)
                ),
            )
            if isinstance(policy, ReportingStabilizedPolicy):
                producer._stabilization_store()
            elif policy is not None:
                producer._official_publication_lock()
        except LedgerConflictError as error:
            raise ReliableReportingConfigurationError(str(error)) from error
        except Exception as error:
            if retrying or (recovering and isinstance(error, _MissingFinalityPolicyError)):
                raise _AccountContextResolutionError(error, permanent=True) from error
            raise
        binding = _Binding(configuration=configuration, context=context, producer=producer)
        if persist and not self._initialized:
            self._pending_bindings[key] = binding
            # Schema initialization makes it possible to distinguish a new snapshot
            # generation from an existing one whose frozen close needs recovery.
            if not binding.needs_close_recovery_check:
                self._bindings[key] = binding
        else:
            await self._install_binding(binding, persist=persist)
        self._initialization_errors.pop(key, None)
        self._initialization_error_configurations.pop(key, None)
        self._pending_recovery.pop(key, None)
        self._pending_deactivations.pop(key, None)

    async def _install_binding(self, binding: _Binding, *, persist: bool) -> None:
        configuration = binding.configuration
        key = configuration.generation_key
        if (
            binding.needs_close_recovery_check
            and (
                not persist
                or any(
                    stored.generation_key == key
                    for stored in await self.store.list_configurations(
                        caller=ReportingStatusCaller(key.account_id, key.consumer_id),
                        delivery_config_ids=[key.delivery_config_id],
                    )
                )
            )
            and await binding.producer._has_retained_official_close(key)
        ):
            if binding.missing_stabilization_lookup:
                raise ReliableReportingConfigurationError(
                    "recovering a selected stabilized generation requires "
                    "get_stabilization_schedule"
                )
            raise ReliableReportingConfigurationError(
                "official finality requires an account publication lock"
            )
        if binding.context.capability_offering:
            self._warn_undeclared_definitions([_thaw(binding.context.capability_offering)])
        if persist:
            await self.store.put_configuration(configuration)
        self._bindings[key] = binding

    @property
    def initialization_errors(self) -> Mapping[ReportingConfigurationGenerationKey, Exception]:
        """Read-only view of unresolved stored configuration bindings.

        Worker turns retry temporary resolution and construction failures and
        include all unresolved errors in ``configuration_errors``. Configuration
        errors and invalid contexts returned during recovery retries require an
        explicit ``configure`` call after the underlying facts are fixed. With
        ``unrecoverable_generations="set_aside"``, this also holds each
        generation startup set aside instead of failing.
        """
        return MappingProxyType(self._initialization_errors)

    async def _install_subscription_generation(
        self, configuration: ReportingConfiguration, version: Mapping[str, Any]
    ) -> None:
        """Install one subscription generation through the trusted configure path."""
        async with self._configuration_lock:
            await self._configure(configuration)

    def _subscription_currency(self, configuration: ReportingConfiguration) -> str:
        return self._bindings[configuration.generation_key].context.currency

    async def _plan_subscriptions(self, turn: ReliableReportingTurn, *, now: datetime) -> None:
        from adcp.reporting.service_subscriptions import plan_subscription_cycle

        assert self._subscriptions is not None
        written, failures = await plan_subscription_cycle(
            self._subscriptions,
            self._subscription_planner,
            now=now,
            stopping=lambda: self._lifecycle.stopping,
        )
        turn.subscription_obligations_written += written
        for failure in failures:
            turn.subscription_errors[failure.key] = failure.error
            await self._report_planning_failure(failure)

    async def _report_planning_failure(self, failure: SubscriptionPlanningFailure) -> None:
        assert self._subscriptions is not None
        handler = self._subscriptions.planning_error_handler
        if handler is None:
            await self._report_worker_error(
                "subscription:"
                f"{failure.principal.subject}:{failure.account_id or ''}:"
                f"{failure.subscription_id or ''}",
                failure.error,
            )
            return
        try:
            await _resolve(handler(failure))
        except Exception:
            logger.error("Reliable Reporting subscription planning error handler failed")

    async def _recover_configuration(
        self, configuration: ReportingConfiguration, *, retrying: bool = False
    ) -> None:
        try:
            await self._configure(configuration, persist=False, recovering=True, retrying=retrying)
        except Exception as failure:
            set_aside = False
            if isinstance(failure, _AccountContextResolutionError):
                error = failure.error
                permanent = failure.permanent
            elif retrying:
                # Initial static setup still fails startup. A queued account
                # retry owns its entire binding attempt, including construction,
                # so it cannot interrupt already-bound healthy accounts.
                error = failure
                permanent = isinstance(error, ReliableReportingConfigurationError)
            elif self._unrecoverable_generations == "set_aside":
                # The adopter opted out of failing startup for one generation:
                # it is set aside like a failed retry, and the rest start.
                error = failure
                permanent = isinstance(error, ReliableReportingConfigurationError)
                set_aside = True
            else:
                raise
            key = configuration.generation_key
            self._initialization_errors[key] = error
            self._initialization_error_configurations[key] = configuration
            if permanent:
                self._pending_recovery.pop(key, None)
            else:
                self._pending_recovery[key] = configuration
            # Provider errors can contain credentials or account identifiers.
            # Detailed failures remain available through the read-only property.
            if set_aside:
                logger.warning(
                    "Reliable Reporting set aside a stored configuration generation it could"
                    " not recover at startup (%s); see initialization_errors",
                    type(error).__name__,
                )
            else:
                logger.warning("Reliable Reporting stored account context could not be resolved")

    async def _deactivate_unserved_configurations(self) -> None:
        for key, (configuration, context) in tuple(self._pending_deactivations.items()):
            try:
                callback = self._deactivate_unserved_generation
                if callback is None:
                    raise ReliableReportingConfigurationError(
                        "historical offering cannot be served; deactivation is required"
                    )
                assert context.serving_agent_id is not None
                await _resolve(callback(context.serving_agent_id, configuration, context))
                async with self._configuration_lock:
                    retained = await self.store.list_configurations(
                        caller=ReportingStatusCaller(
                            configuration.account_id, configuration.consumer_id
                        ),
                        delivery_config_ids=[configuration.delivery_config_id],
                    )
                    deactivated = next(
                        (
                            item
                            for item in retained
                            if item.generation_key == key and item.deactivated_at is not None
                        ),
                        None,
                    )
                    if deactivated is None:
                        raise ReliableReportingConfigurationError(
                            "historical offering deactivation was not persisted"
                        )
                    binding = self._bindings.get(key) or self._pending_bindings.get(key)
                    if binding is not None:
                        expected = replace(
                            binding.configuration,
                            activated_at=deactivated.activated_at,
                            deactivated_at=deactivated.deactivated_at,
                            automated_recovery_window=deactivated.automated_recovery_window,
                            status_retention_days=deactivated.status_retention_days,
                        )
                        if expected != deactivated:
                            self._bindings.pop(key, None)
                            self._pending_bindings.pop(key, None)
                            self._prune_generation_lock(key)
                            raise ReliableReportingConfigurationError(
                                "deactivated configuration differs from its frozen binding"
                            )
                        updated = replace(binding, configuration=deactivated)
                        if key in self._bindings:
                            self._bindings[key] = updated
                        if key in self._pending_bindings:
                            self._pending_bindings[key] = updated
                        self._prune_generation_lock(key)
                        self._pending_recovery.pop(key, None)
                        self._initialization_errors.pop(key, None)
                    else:
                        self._pending_recovery[key] = deactivated
                    self._pending_deactivations.pop(key, None)
            except Exception as error:
                self._initialization_errors[key] = error
                logger.warning("Reliable Reporting stored configuration could not be deactivated")

    async def _refresh_agent_bindings(self) -> None:
        retained = {
            item.generation_key: item for item in await self.store.list_all_configurations()
        }
        for key, binding in tuple(self._bindings.items()):
            current = retained.get(key)
            if current is None:
                self._bindings.pop(key, None)
                self._prune_generation_lock(key)
                self._initialization_errors[key] = ReliableReportingConfigurationError(
                    "stored configuration generation is unavailable"
                )
                continue
            expected = replace(
                binding.configuration,
                activated_at=current.activated_at,
                deactivated_at=current.deactivated_at,
                automated_recovery_window=current.automated_recovery_window,
                status_retention_days=current.status_retention_days,
            )
            if expected != current:
                self._bindings.pop(key, None)
                self._prune_generation_lock(key)
                self._initialization_errors[key] = ReliableReportingConfigurationError(
                    "stored configuration differs from its frozen binding"
                )
                continue
            self._bindings[key] = replace(binding, configuration=current)
        for key in tuple(self._pending_recovery):
            if key in retained:
                self._pending_recovery[key] = retained[key]
                if retained[key].deactivated_at is not None:
                    self._pending_deactivations.pop(key, None)

    def _validate_offerings(
        self,
        configuration: ReportingConfiguration,
        context: ReportingAccountContext,
        registration: AdapterRegistration,
        *,
        frozen: ProvisionalPolicy | None = None,
        check_declaration: bool = True,
    ) -> ReportingFinalityPolicy | None:
        capabilities = registration.executor.capabilities
        if capabilities.source_scope != _thaw(context.source_scope):
            raise ReliableReportingConfigurationError(
                "resolved source_scope does not match the registered adapter capabilities"
            )
        selected: list[ProvisionalSnapshotOfferingV1 | AuthoritativeOfferingV1] = []
        snapshot = None
        official = None
        if context.snapshot_offering_id is not None:
            try:
                offering = capabilities.offering(context.snapshot_offering_id)
            except KeyError as error:
                raise ReliableReportingConfigurationError(
                    f"snapshot offering {context.snapshot_offering_id!r} is not registered"
                ) from error
            if not isinstance(offering, ProvisionalSnapshotOfferingV1):
                raise ReliableReportingConfigurationError(
                    "snapshot_offering_id must name a provisional snapshot offering"
                )
            snapshot = offering
            selected.append(snapshot)
        if context.official_offering_id is not None:
            try:
                official = capabilities.offering(context.official_offering_id)
            except KeyError as error:
                raise ReliableReportingConfigurationError(
                    f"official offering {context.official_offering_id!r} is not registered"
                ) from error
            if not isinstance(official, AuthoritativeOfferingV1):
                raise ReliableReportingConfigurationError(
                    "official_offering_id must name an authoritative offering"
                )
            selected.append(official)
        for offering in selected:
            if (
                context.source_capabilities is not None
                and offering.publication_namespace != context.publication_namespace
            ):
                raise ReliableReportingConfigurationError(
                    "source offering publication namespace does not match the account context"
                )
            if isinstance(
                registration.executor, InlineReportingSource
            ) and not registration.executor.supports_output_format(offering.formats):
                raise ReliableReportingConfigurationError(
                    "inline source formats must include uncompressed NDJSON"
                )
            if (
                offering.contract.report_definition_id != configuration.report_definition_id
                or offering.contract.reporting_profile != configuration.reporting_profile
            ):
                raise ReliableReportingConfigurationError(
                    "source offering contract does not match the reporting configuration"
                )
            if configuration.definition is not None and any(
                getattr(offering.contract, name) != value
                for name, value in configuration.definition.to_wire().items()
            ):
                raise ReliableReportingConfigurationError(
                    "source offering contract does not match the pinned report definition"
                )
        if context.source_capabilities is not None:
            _validate_account_source_requirements(configuration, context, selected)
        if configuration.required_finality == "snapshot" and snapshot is None:
            raise ReliableReportingConfigurationError(
                "snapshot configuration requires a matching snapshot source offering"
            )
        policy = None
        if (
            frozen is not None
            or configuration.required_finality == "official"
            or (snapshot is not None and snapshot.official_close_lag is not None)
        ):
            definition = configuration.definition
            if definition is None or definition.finality_policy is None:
                raise _MissingFinalityPolicyError()
            policy = definition.finality_policy
            source_class = finality_policy_source_class(policy)
            source = official if source_class == "official" else snapshot
            if source is None:
                raise ReliableReportingConfigurationError(
                    f"selected finality policy requires a matching {source_class} source offering"
                )
            if isinstance(policy, ReportingStabilizedPolicy) and isinstance(
                source, ProvisionalSnapshotOfferingV1
            ):
                try:
                    stabilization_history_limit(
                        policy,
                        (
                            frozen.cadence
                            if frozen is not None
                            else snapshot_restatement_cadence(
                                source, configuration.schedule.period_duration
                            )
                        ),
                    )
                except LedgerConflictError as error:
                    raise ReliableReportingConfigurationError(str(error)) from error
            used = [source]
            if (
                configuration.required_finality == "snapshot"
                and snapshot is not None
                and snapshot is not source
            ):
                used.append(snapshot)
            for used_offering in used:
                if not _supports_official_source_formats(used_offering):
                    raise ReliableReportingConfigurationError(
                        "official source formats must be JSON or NDJSON with gzip or no compression"
                    )
            if not _matches_public_contract(source.contract, context.capability_offering):
                raise ReliableReportingConfigurationError(
                    "selected policy's source contract does not match the public offering"
                )
        declared_id = context.capability_offering.get("offering_id")
        if not declared_id:
            raise ReliableReportingConfigurationError(
                "capability_offering must contain the advertised offering_id"
            )
        if context.capability_offering.get("feed_purpose") != configuration.feed_purpose:
            raise ReliableReportingConfigurationError(
                "advertised capability offering feed_purpose does not match the configuration"
            )
        if (
            context.capability_offering.get("report_definition_id")
            != configuration.report_definition_id
        ):
            raise ReliableReportingConfigurationError(
                "advertised capability offering report definition does not match the configuration"
            )
        supported_finality = context.capability_offering.get("supported_finality", ())
        if configuration.required_finality not in supported_finality:
            raise ReliableReportingConfigurationError(
                "advertised capability offering does not support the required finality"
            )
        strict_public = context.source_capabilities is not None or not check_declaration
        if strict_public or registration.capability_offerings:
            try:
                public = ReportingDeliveryOffering.model_validate(
                    _thaw(context.capability_offering)
                ).model_dump(mode="json", exclude_none=True)
            except ValueError as error:
                raise ReliableReportingConfigurationError(
                    "account capability offering is not a valid reporting delivery offering"
                ) from error
            if strict_public and any(
                not _matches_public_contract(offering.contract, public) for offering in selected
            ):
                raise ReliableReportingConfigurationError(
                    "account source contract does not match the public offering"
                )
            if strict_public:
                schedule = public["schedule"]
                configured_schedule = configuration.schedule
                if any(
                    schedule.get(name) != getattr(configured_schedule, name)
                    for name in ("period_duration", "delivery_sla", "alignment")
                ):
                    raise ReliableReportingConfigurationError(
                        "account capability schedule does not match the reporting configuration"
                    )
                if schedule.get("period_timezone") is not None and (
                    schedule["period_timezone"] != configured_schedule.period_timezone
                ):
                    raise ReliableReportingConfigurationError(
                        "account capability timezone does not match the reporting configuration"
                    )
                advertised_anchor = schedule.get("period_anchor")
                if advertised_anchor is not None and (
                    configured_schedule.period_anchor is None
                    or datetime.fromisoformat(advertised_anchor.replace("Z", "+00:00"))
                    != configured_schedule.period_anchor
                ):
                    raise ReliableReportingConfigurationError(
                        "account capability anchor does not match the reporting configuration"
                    )
                if public.get("method") is not None and self._materialization_worker is None:
                    raise ReliableReportingConfigurationError(
                        "managed delivery offering requires a materialization worker"
                    )
                if (
                    public["reconciliation_mode"] == "consumer_receipt"
                    and not self._reconciled_billing
                ):
                    raise ReliableReportingConfigurationError(
                        "receipt offering requires reconciled billing"
                    )
                available_finality = {"snapshot"} if snapshot is not None else set()
                if policy is not None:
                    available_finality.add("official")
                if not set(public["supported_finality"]).issubset(available_finality):
                    raise ReliableReportingConfigurationError(
                        "account capability advertises unavailable finality"
                    )
            declarations = (
                (
                    item
                    for name in self.sources.names
                    for item in self.sources.get(name).capability_offerings
                )
                if context.source_capabilities is not None
                else iter(registration.capability_offerings)
            )
            if check_declaration and not any(_thaw(item) == public for item in declarations):
                raise ReliableReportingConfigurationError(
                    "capability offering must match a registered public offering for the agent"
                )
        return policy

    def validate(self) -> None:
        """Fail fast on tier combinations the configured components cannot honor."""
        self._compose_managed()
        self._compose_production()
        if self._production is not None and self._production_options is None and self.sources.names:
            raise ReliableReportingConfigurationError(
                "production adapters must belong to its frozen source registry"
            )
        if self._worker_interval is not None and self._worker_interval <= timedelta(0):
            raise ReliableReportingConfigurationError("worker_interval must be greater than zero")
        if self._notification_worker is not None and self._notification_attempt_store is None:
            raise ReliableReportingConfigurationError(
                "a notification worker requires durable notification attempt storage"
            )
        if self._subscriptions is not None:
            self._validate_subscriptions()
        if self._receipt_handler is not None and self._materialization_worker is None:
            raise ReliableReportingConfigurationError(
                "receipt handling requires managed delivery/materialization"
            )
        if self._reconciled_billing and (
            self._receipt_handler is None or self._materialization_worker is None
        ):
            raise ReliableReportingConfigurationError(
                "reconciled billing requires managed delivery and a receipt handler"
            )
        if self._production is None:
            for name in self.sources.names:
                for offering in self.sources.get(name).capability_offerings:
                    if offering.get("method") and self._materialization_worker is None:
                        raise ReliableReportingConfigurationError(
                            "managed capability offerings require a materialization worker"
                        )
                    if (
                        offering["reconciliation_mode"] == "consumer_receipt"
                        and not self._reconciled_billing
                    ):
                        raise ReliableReportingConfigurationError(
                            "consumer_receipt offerings require reconciled billing"
                        )
        self._record_production_definitions()
        self._warn_undeclared_definitions()

    def _validate_subscriptions(self) -> None:
        assert self._subscriptions is not None
        engine = self._subscriptions.engine
        if engine.status_retention_days != self._status_retention_days:
            raise ReliableReportingConfigurationError(
                "the reporting subscription engine must use the status_retention_days this "
                "service advertises"
            )
        mapped = {item.offering_id for item in engine.offerings}
        if self._production_options is not None:
            for item in self._production_options.offerings:
                wire = _wire(item.offering)
                if wire["offering_id"] not in mapped:
                    raise ReliableReportingConfigurationError(
                        f"offering {wire['offering_id']!r} has no subscription dimension "
                        "mapping; register it with the reporting subscription engine"
                    )
                if wire["reconciliation_mode"] != "delivery_only":
                    raise ReliableReportingConfigurationError(
                        "reporting subscriptions do not yet serve receipt-reconciled offerings"
                    )
        for name in self.sources.names:
            for offering in self.sources.get(name).capability_offerings:
                # adcp#8585: every advertised offering publishes standard_dimensions,
                # so buyers resolve a selector from the wire as the engine does.
                if offering["offering_id"] not in mapped:
                    raise ReliableReportingConfigurationError(
                        f"offering {offering['offering_id']!r} has no subscription dimension "
                        "mapping; register it with the reporting subscription engine"
                    )
                if offering.get("method") or offering["reconciliation_mode"] != "delivery_only":
                    raise ReliableReportingConfigurationError(
                        "reporting subscriptions do not yet serve managed or receipt-reconciled "
                        "offerings"
                    )

    async def initialize(self) -> None:
        """Prepare resources once; start/run_worker opens reporting admission."""
        await self._lifecycle.initialize()

    def _require_durable_subscriptions(self) -> None:
        """Refuse process-local reporting-subscription storage outside development."""
        managed = self._managed
        if managed is None:
            return
        from adcp.storage import require_durable

        if self._storage is not None:
            require_durable(self._storage.durable, stores="memory_storage()")
            return
        stores = {
            "the reporting ledger": self.store,
            "the principal records": getattr(managed.principals, "_store", None),
            "the subscription engine state": managed.engine.store,
        }
        volatile = [name for name, item in stores.items() if not getattr(item, "is_durable", False)]
        require_durable(not volatile, stores=", ".join(volatile))

    async def _initialize(self) -> None:
        self.validate()
        self._require_durable_subscriptions()
        from adcp.reporting.ledger.storage_contract import require_storage_contract

        # A storage distribution of another contract fails once here, naming
        # the pair and the fix, never on every turn (#1763).
        require_storage_contract(self.store)
        async with self._configuration_lock:
            if self._storage is not None and self._storage.check_schema is not None:
                # Migrations own the schema; startup only refuses one that is behind.
                await self._storage.check_schema()
            else:
                await self.store.create_schema()
            if self._initialize_source_storage is not None:
                await self._initialize_source_storage()
            issue_events = self._issue_events
            if issue_events is not None and not await issue_events.store.issue_events_ready():
                raise ReliableReportingConfigurationError(
                    "issue_observer needs the issue-event table (adcp-reporting-storage "
                    "migration 0008): run python -m adcp migrate"
                )
            for binding in self._pending_bindings.values():
                await self._install_binding(binding, persist=True)
            self._pending_bindings.clear()
            if self._production is None and self.sources.names:
                # Older custom stores can retain explicit configure() startup.
                # Built-in stores recover all generations in one scan, without
                # rewriting their activation, retirement or producer progress.
                enumerate_configurations = getattr(self.store, "list_all_configurations", None)
                if callable(enumerate_configurations):
                    for configuration in await enumerate_configurations():
                        await self._recover_configuration(configuration)
                # Recovered account contexts can advertise offerings of their own.
                self._warn_undeclared_definitions()
            self.sources.freeze()
            if self._production is not None:
                await self._production.start()
            self._initialized = True
        await self._deactivate_unserved_configurations()

    async def start(self) -> None:
        await self.initialize()
        await self._lifecycle.activate(
            self._monitor_production
            if self._production is not None
            else (self._scheduled_workers if self._worker_interval is not None else None)
        )

    async def _monitor_production(self) -> None:
        assert self._production is not None
        while not self._lifecycle.stopping:
            self._production._assert_components()
            stop = asyncio.create_task(self._lifecycle.wait_for_stop(60))
            workers = [
                task
                for task in (self._production._task, self._production._notification_task)
                if task is not None
            ]
            try:
                await asyncio.wait([stop, *workers], return_when=asyncio.FIRST_COMPLETED)
            finally:
                stop.cancel()
                await asyncio.gather(stop, return_exceptions=True)

    @property
    def state(self) -> ReliableReportingState:
        """Current process lifecycle; STOPPING retains all unsettled ownership."""
        return self._lifecycle.state

    @property
    def ready(self) -> bool:
        """Whether this process admits work (not a durable-tier graph proof)."""
        return self._lifecycle.ready

    @property
    def failure(self) -> ReliableReportingServiceError | None:
        """Sanitized first terminal lifecycle failure, if any."""
        return self._lifecycle.failure

    async def close(self, *, timeout: float | None = None) -> None:
        """Reject new work, drain admitted operations, then close owned resources.

        A timeout or cancelled waiter leaves the shared shutdown running and the
        service STOPPING until settlement. Injected components are borrowed;
        transfer lifetime explicitly with ``owned_resources`` to close them here.
        """
        await self._lifecycle.close(timeout=timeout)

    async def wait(self) -> None:
        """Wait for shutdown and raise a typed failure if supervision failed."""
        await self._lifecycle.wait()

    async def __aenter__(self) -> ReliableReportingService:
        await self.start()
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.close()

    def _prune_generation_lock(self, key: ReportingConfigurationGenerationKey) -> None:
        if self._generation_lock_users.get(key) or key in self._lock_retry_tasks:
            return
        lock = self._generation_locks.get(key)
        if lock is not None and not lock.locked():
            self._generation_locks.pop(key, None)

    @asynccontextmanager
    async def _generation_turn(
        self, key: ReportingConfigurationGenerationKey
    ) -> AsyncIterator[None]:
        lock = self._generation_locks.setdefault(key, asyncio.Lock())
        self._generation_lock_users[key] = self._generation_lock_users.get(key, 0) + 1
        try:
            async with lock:
                yield
        finally:
            users = self._generation_lock_users[key] - 1
            if users:
                self._generation_lock_users[key] = users
            else:
                self._generation_lock_users.pop(key)
            self._prune_generation_lock(key)

    async def _scheduled_workers(self) -> None:
        """The ``worker_interval`` schedule: configuration passes and notifications.

        A pass reads every configuration's source in turn and can run far longer
        than ``worker_interval``. Notifications committed during a pass go out
        from their own loop instead of waiting for the pass to end.
        """
        self._scheduled_retry_enabled = True
        maintenance = (
            asyncio.create_task(
                self._maintenance_loop(), name="adcp-reliable-reporting-maintenance"
            )
            if self.maintenance_seconds is not None
            and callable(getattr(self.store, "prune_expired_status_walks", None))
            else None
        )
        notifications = (
            asyncio.create_task(
                self._notification_loop(), name="adcp-reliable-reporting-notifications"
            )
            if self._notification_worker is not None
            else None
        )
        try:
            try:
                await self._worker_loop()
            except BaseException:
                if notifications is not None:
                    await cancel_and_settle(notifications)
                raise
            # Shutdown and scheduler failure both set the stop flag: the loop
            # finishes the run in progress and starts no other. Notifications it
            # did not deliver stay in the outbox for the next process.
            if notifications is not None:
                await settle_task(notifications)
        finally:
            if maintenance is not None:
                await cancel_and_settle(maintenance)
            self._scheduled_retry_enabled = False
            for retry in tuple(self._lock_retry_tasks.values()):
                await cancel_and_settle(retry)
            self._lock_retry_tasks.clear()

    async def _maintenance_loop(self) -> None:
        prune = getattr(self.store, "prune_expired_status_walks")
        interval = self.maintenance_seconds
        assert interval is not None
        while not self._lifecycle.stopping:
            started = asyncio.get_running_loop().time()
            try:
                result = await prune(stopping=lambda: self._lifecycle.stopping)
            except asyncio.CancelledError:
                raise
            except Exception as error:
                self.maintenance_report["status_walk_pruning"] = {"failed": 1}
                await self._report_worker_error("status_walk_pruning", error)
            else:
                self.maintenance_report["status_walk_pruning"] = {
                    "swept": int(getattr(result, "swept", 0)),
                    "row_limited": int(getattr(result, "row_limited", 0)),
                    "time_limited": int(getattr(result, "time_limited", 0)),
                }
            await self._lifecycle.wait_for_stop(
                max(0.0, started + interval - asyncio.get_running_loop().time())
            )

    def _is_lock_contention(self, error: BaseException) -> bool:
        from adcp.reporting.inline_storage import _InlineStorageLockContentionError

        if isinstance(error, _InlineStorageLockContentionError):
            return True
        return isinstance(self.store, ReportingWorkerRetryPolicy) and isinstance(
            error, self.store.worker_lock_errors()
        )

    def _schedule_lock_retry(self, key: ReportingConfigurationGenerationKey) -> None:
        if not self._scheduled_retry_enabled or key in self._lock_retry_tasks:
            return
        task = asyncio.create_task(
            self._retry_configuration(key), name="adcp-reliable-reporting-lock-retry"
        )
        self._lock_retry_tasks[key] = task

    async def _retry_configuration(self, key: ReportingConfigurationGenerationKey) -> None:
        delay = _LOCK_RETRY_INITIAL_SECONDS
        try:
            while True:
                interval = min(
                    delay
                    * _LOCK_RETRY_RANDOM.uniform(
                        1 - _LOCK_RETRY_JITTER_FRACTION, 1 + _LOCK_RETRY_JITTER_FRACTION
                    ),
                    _LOCK_RETRY_MAX_SECONDS,
                )
                await self._lifecycle.wait_for_stop(interval)
                if self._lifecycle.stopping:
                    return
                async with self._lock_retry_slots:
                    async with self._generation_turn(key):
                        async with self._configuration_lock:
                            binding = self._bindings.get(key)
                        if binding is None or binding.configuration.quarantined:
                            return
                        try:
                            with source_turn():
                                await binding.producer.run_configuration(binding.configuration)
                        except Exception as error:
                            await self._report_worker_error(
                                "configuration:"
                                f"{key.account_id}:{key.delivery_config_id}@"
                                f"{key.delivery_config_version}",
                                error,
                            )
                            if not self._is_lock_contention(error):
                                return
                        else:
                            return
                delay = min(delay * 2, _LOCK_RETRY_MAX_SECONDS)
        finally:
            if self._lock_retry_tasks.get(key) is asyncio.current_task():
                self._lock_retry_tasks.pop(key, None)
            self._prune_generation_lock(key)

    async def _notification_loop(self) -> None:
        worker = self._notification_worker
        assert worker is not None and self._worker_interval is not None
        ceiling = self._worker_interval.total_seconds()
        interval = min(_NOTIFICATION_INTERVAL.total_seconds(), ceiling)
        delay = interval
        while not self._lifecycle.stopping:
            try:
                await self._run_notifications(worker)
            except Exception as error:
                # Isolated and reported like a turn's notification failure. The
                # worker's outbox keeps each notification's own retry schedule;
                # this backoff only spaces out runs that fail outright.
                await self._report_worker_error("notification", error)
                delay = min(delay * 2, ceiling)
            else:
                delay = interval
            await self._lifecycle.wait_for_stop(delay)

    async def _run_notifications(self, worker: ReportingBackgroundWorker) -> Any:
        # The notification loop and a turn's end-of-pass run never overlap in
        # this process; across processes the outbox's leases already fence
        # each notification to one claimant.
        async with self._notification_lock:
            if self._lifecycle.stopping:
                return None
            return await worker.run_once()

    async def _worker_loop(self) -> None:
        assert self._worker_interval is not None
        while not self._lifecycle.stopping:
            try:
                await self.run_worker()
            except Exception as error:
                # Configuration and extension failures are isolated inside a
                # turn. Only a failure of the scheduler itself stops service.
                if not self._lifecycle.stopping:
                    await self._lifecycle.fail("service")
                    await self._report_worker_error("service", error)
                return
            await self._lifecycle.wait_for_stop(self._worker_interval.total_seconds())

    async def _report_worker_error(self, component: str, error: BaseException) -> None:
        # Preserve the adopter callback's detailed identity and original error,
        # without writing account identifiers or provider bodies to SDK logs.
        logger.error("Reliable Reporting worker component %s failed", component.split(":", 1)[0])
        if self._worker_error_handler is None:
            return
        try:
            await _resolve(self._worker_error_handler(component, error))
        except Exception:
            logger.error("Reliable Reporting worker error handler failed")

    async def run_worker(self, *, now: datetime | None = None) -> ReliableReportingTurn:
        """Route one turn across every frozen configuration generation."""
        if self._production is not None or self._production_options is not None:
            raise ReliableReportingConfigurationError("production workers are owned by start/close")
        await self.initialize()
        await self._lifecycle.activate()
        return await self._lifecycle.call(lambda: self._run_worker(now=now))

    async def run_latest_closed_subday_periods(
        self,
        now: datetime,
        definition_ids: Sequence[str] | None = None,
        *,
        generation_keys: Sequence[ReportingConfigurationGenerationKey] | None = None,
        publication: Literal["wait", "background", "none"] = "wait",
    ) -> ReliableReportingTurn:
        """Freeze the latest closed period of each selected sub-day generation.

        The entire selection closes before this call starts any source reads.
        Pass the original boundary time to close an exact missed period.
        The producer clock advances retry eligibility without changing that
        selection. Roster checks and durable writes are identical in all modes.

        * ``wait`` returns publication outcomes as well as the close result.
          Cancellation waits for in-flight source work to settle.
        * ``none`` only closes. Use it for a missing obligation even while a
          previous fetch or its cancellation is still running.
        * ``background`` also offers the closed periods to one service-owned
          publisher. If busy, ``latest_publication_deferred`` is true. No work
          queues in memory. Retry outstanding ledger periods on a later turn.

        Both nonwaiting modes return only the close result. Check
        ``configuration_errors`` and each worker's ``obligations_committed``.
        Read revisions from the ledger. Shutdown drains admitted publication
        before releasing resources.
        """
        if publication not in ("wait", "background", "none"):
            raise ValueError("publication must be 'wait', 'background' or 'none'")
        if self._production is not None or self._production_options is not None:
            raise ReliableReportingConfigurationError("production workers are owned by start/close")
        await self.initialize()
        await self._lifecycle.activate()
        return await self._lifecycle.call(
            lambda: self._run_latest_closed_subday_periods(
                now,
                definition_ids=definition_ids,
                generation_keys=generation_keys,
                publication=publication,
            )
        )

    async def _run_latest_closed_subday_periods(
        self,
        now: datetime,
        *,
        definition_ids: Sequence[str] | None,
        generation_keys: Sequence[ReportingConfigurationGenerationKey] | None,
        publication: Literal["wait", "background", "none"],
    ) -> ReliableReportingTurn:
        self._lifecycle.require_ready()
        selected = frozenset(definition_ids) if definition_ids is not None else None
        selected_generations = frozenset(generation_keys) if generation_keys is not None else None

        def selected_subday(
            key: ReportingConfigurationGenerationKey, configuration: ReportingConfiguration
        ) -> bool:
            return (
                (selected_generations is None or key in selected_generations)
                and configuration.schedule.period_duration.startswith("PT")
                and iso_duration_to_timedelta(configuration.schedule.period_duration)
                < timedelta(days=1)
                and (selected is None or configuration.report_definition_id in selected)
            )

        async with self._configuration_lock:
            bindings = tuple(
                (key, binding)
                for key, binding in self._bindings.items()
                if selected_subday(key, binding.configuration)
            )
            failed_bindings = tuple(
                (key, configuration, self._initialization_errors[key])
                for key, configuration in self._initialization_error_configurations.items()
                if selected_subday(key, configuration)
            )
        turn = ReliableReportingTurn()
        turn.configuration_errors.update((key, error) for key, _, error in failed_bindings)
        turn.configuration_definition_ids.update(
            (key, binding.configuration.report_definition_id) for key, binding in bindings
        )
        turn.configuration_definition_ids.update(
            (key, configuration.report_definition_id) for key, configuration, _ in failed_bindings
        )
        store_capacity = getattr(self.store, "latest_period_batch_capacity", 8)
        if not isinstance(store_capacity, int) or store_capacity < 1:
            raise ReliableReportingConfigurationError(
                "latest period production requires positive batch capacity"
            )

        if self._latest_close_slots is None:
            self._latest_close_slots = asyncio.Semaphore(store_capacity)

        # Closures are idempotent ledger writes. Never take the publication
        # turn or generation locks here: a cancelled fetch may still own them.
        ready: list[tuple[_Binding, ReportingObligationRecord]] = []
        for key, binding in bindings:
            self._lifecycle.require_ready()
            worker = WorkerTurn()
            try:
                async with self._latest_close_slots:
                    self._lifecycle.require_ready()
                    obligation = await binding.producer._close_latest_period(
                        binding.configuration, worker, now=now
                    )
            except Exception as error:
                turn.configuration_errors[key] = error
                await self._report_worker_error(
                    f"latest_period:{key.account_id}:{key.delivery_config_id}@{key.delivery_config_version}",
                    error,
                )
                continue
            turn.configurations[key] = worker
            if obligation is not None:
                ready.append((binding, obligation))

        if not ready or publication == "none":
            return turn
        if publication == "wait":
            await self._publish_subday(ready, now, turn)
        elif self._latest_publication is not None and not self._latest_publication.done():
            turn.latest_publication_deferred = True
        else:
            self._latest_publication = asyncio.create_task(
                self._publish_subday_background(ready, now),
                name="adcp-reporting-subday-publication",
            )
        return turn

    async def _publish_subday_background(
        self, ready: Sequence[tuple[_Binding, ReportingObligationRecord]], now: datetime
    ) -> None:
        try:
            async with self._lifecycle.admit():
                await self._publish_subday(ready, now, None)
        except Exception as error:
            if isinstance(error, ReliableReportingUnavailableError) and self._lifecycle.stopping:
                return
            await self._report_worker_error("latest_publication", error)

    async def _publish_subday(
        self,
        ready: Sequence[tuple[_Binding, ReportingObligationRecord]],
        now: datetime,
        turn: ReliableReportingTurn | None,
    ) -> None:
        for binding, obligation in ready:
            key = binding.configuration.generation_key
            # Yield between bindings so an ordinary due daily turn can run.
            async with self._turn_lock, self._generation_turn(key):
                if self._lifecycle.stopping:
                    return
                # Background work must never mutate an already returned close result.
                worker = WorkerTurn() if turn is None else turn.configurations[key]
                try:
                    await binding.producer._publish_latest_period(
                        binding.configuration, obligation, worker, now=now
                    )
                except Exception as error:
                    if turn is not None:
                        turn.configuration_errors[key] = error
                    await self._report_worker_error(
                        "latest_period:"
                        f"{key.account_id}:{key.delivery_config_id}@"
                        f"{key.delivery_config_version}",
                        error,
                    )
            await asyncio.sleep(0)

    async def _run_worker(self, *, now: datetime | None) -> ReliableReportingTurn:
        async with self._turn_lock:
            # A turn admitted before STOPPING may have waited behind another
            # turn. It must not start fresh work after that turn has drained.
            self._lifecycle.require_ready()
            turn = ReliableReportingTurn()
            try:
                async with self._configuration_lock:
                    if self._agent_offerings is not None:
                        await self._refresh_agent_bindings()
                    for configuration in tuple(self._pending_recovery.values()):
                        if self._lifecycle.stopping:
                            break
                        await self._recover_configuration(configuration, retrying=True)
            except Exception as error:
                if self._agent_offerings is None:
                    raise
                turn.extension_errors["configuration_refresh"] = error
                await self._report_worker_error("configuration_refresh", error)
                return turn
            await self._deactivate_unserved_configurations()
            turn.configuration_errors.update(self._initialization_errors)
            if self._subscriptions is not None and not self._lifecycle.stopping:
                instant = now or self._clock()
                if self._managed is not None:
                    # The boundary sweep: freeze every period that ended since
                    # its principal's last reconcile before planning it.
                    for failure in await self._managed.sweep(now=instant):
                        turn.subscription_errors[failure.key] = failure.error
                        await self._report_planning_failure(failure)
                # Plan first, so newly frozen obligations run in this turn.
                await self._plan_subscriptions(turn, now=instant)
            priority_instant = now or self._clock()
            with source_turn():
                for key, binding in sorted(
                    self._bindings.items(),
                    key=lambda item: (
                        item[0].account_id,
                        not _current_daily_due(item[1].configuration, now=priority_instant),
                        item[0].delivery_config_id,
                        item[0].delivery_config_version,
                        item[0].consumer_id,
                        item[0].offering_id or "",
                    ),
                ):
                    if self._lifecycle.stopping:
                        break
                    async with self._generation_turn(key):
                        try:
                            turn.configurations[key] = await binding.producer.run_configuration(
                                binding.configuration, now=now
                            )
                        except Exception as error:
                            turn.configuration_errors[key] = error
                            await self._report_worker_error(
                                "configuration:"
                                f"{key.account_id}:{key.delivery_config_id}@"
                                f"{key.delivery_config_version}",
                                error,
                            )
                            if self._is_lock_contention(error):
                                self._schedule_lock_retry(key)
                        else:
                            retry = self._lock_retry_tasks.get(key)
                            if retry is not None:
                                retry.cancel()
            extensions = (
                ("materialization", self._materialization_worker),
                ("notification", self._notification_worker),
            )
            for name, extension in extensions:
                if self._lifecycle.stopping:
                    break
                if name == "notification" and self._scheduled_retry_enabled:
                    continue
                if extension is not None:
                    try:
                        result = await (
                            self._run_notifications(extension)
                            if name == "notification"
                            else extension.run_once()
                        )
                    except Exception as error:
                        turn.extension_errors[name] = error
                        await self._report_worker_error(name, error)
                        continue
                    if result is not None:
                        turn.extension_results.append(result)
            if self._issue_events is not None and not self._lifecycle.stopping:
                try:
                    turn.issue_events = await self._issue_events.run_once()
                except Exception as error:
                    # The observer's own failures are reported per event and
                    # retried; this is the store (claim, sweep) failing.
                    turn.extension_errors["issue_events"] = error
                    await self._report_worker_error("issue_events", error)
            return turn

    async def caller_for(self, request: Any, context: Any | None) -> ReportingStatusCaller:
        caller = await _resolve(self._caller_resolver(request, context))
        if not isinstance(caller, ReportingStatusCaller):
            raise TypeError("caller_resolver must resolve ReportingStatusCaller")
        return caller

    @classmethod
    def _managed_caller(cls, request: Any, context: Any | None) -> ReportingStatusCaller:
        """The managed subscription path's default caller, which also works over plain MCP.

        As :meth:`_default_caller`; when the context carries an authenticated
        caller but no resolved account (a plain ``ToolContext`` from
        ``serve()``), the account is the one the request names. The
        subscription grant check then refuses an account the caller holds no
        grant on, as for any other read (adcp-client-python#1771).
        """
        try:
            return cls._default_caller(request, context)
        except ReliableReportingConfigurationError:
            from adcp.reporting.subscriptions.managed import request_principal_id

            consumer_id = request_principal_id(context)
            payload = _wire(request) if request is not None else {}
            account = payload.get("account") if isinstance(payload, Mapping) else None
            account_id = account.get("account_id") if isinstance(account, Mapping) else None
            if not consumer_id or not account_id:
                raise
            return ReportingStatusCaller(account_id=str(account_id), consumer_id=consumer_id)

    @staticmethod
    def _default_caller(request: Any, context: Any | None) -> ReportingStatusCaller:
        del request
        # RequestContext is duck-typed here: importing decisioning.context at
        # module scope would cycle through the decisioning reporting helpers.
        # Its caller_identity is a per-account cache key, not a buyer identity.
        if hasattr(context, "account_id"):
            # AccountAwareToolContext.account is an opaque adopter object;
            # resolve_account_into_context supplies its stable id separately.
            account_id = getattr(context, "account_id", None)
            consumer_id = getattr(context, "caller_identity", None)
        else:
            from adcp.server.auth import current_principal

            account_id = getattr(getattr(context, "account", None), "id", None)
            consumer_id = current_principal.get()
            if consumer_id is None:
                # Signed requests carry their verified identity on AuthInfo,
                # without populating the bearer middleware's ContextVar.
                auth_principal = getattr(context, "auth_principal", None)
                auth_info = getattr(context, "auth_info", None)
                if auth_principal == getattr(auth_info, "principal", None):
                    consumer_id = auth_principal
        if not account_id or not consumer_id:
            raise ReliableReportingConfigurationError(
                "default caller resolution requires AccountAwareToolContext.account_id and "
                "authenticated caller_identity, or RequestContext.account.id and an "
                "authenticated current_principal or verified auth_principal; "
                "provide caller_resolver for another trust model",
                kind="auth_required" if not consumer_id else "misconfiguration",
            )
        return ReportingStatusCaller(account_id=account_id, consumer_id=consumer_id)

    async def get_reporting_status(
        self, request: Any, context: Any | None = None
    ) -> dict[str, Any]:
        if self._production is not None:
            return _wire(await self._production.handler.get_reporting_status(request, context))
        return await self._lifecycle.call(lambda: self._get_reporting_status(request, context))

    def _reporting_status_handler_for_support(self) -> ReportingStatusHandler:
        return ReportingStatusHandler(
            self.store,
            consumer_status_enabled=self._consumer_status_enabled,
            escalation=self._escalation,
            status_walk_ttl=self._status_walk_ttl,
        )

    async def _require_grant(
        self, request: Any, context: Any | None, caller: ReportingStatusCaller, task: str
    ) -> None:
        if self._subscriptions is None:
            return
        from adcp.reporting.service_subscriptions import require_subscription_grant

        await require_subscription_grant(
            self._subscriptions,
            self.store,
            request=request,
            context=context,
            account_id=caller.account_id,
            consumer_id=caller.consumer_id,
            task=task,
        )

    async def _get_reporting_status(self, request: Any, context: Any | None) -> dict[str, Any]:
        caller = await self.caller_for(request, context)
        await self._require_grant(request, context, caller, "get_reporting_status")
        response = await self._reporting_status_handler_for_support().handle(
            _wire(request), caller=caller
        )
        if self._subscriptions is None:
            return response
        from adcp.reporting.service_subscriptions import with_subscription_coverage

        return await with_subscription_coverage(
            response,
            self._subscriptions,
            request=request,
            context=context,
            account_id=caller.account_id,
            consumer_id=caller.consumer_id,
        )

    async def sync_reporting_status(
        self,
        request: Any,
        context: Any | None = None,
        *,
        cancelled: Callable[[], bool] | None = None,
    ) -> dict[str, Any]:
        if self._production is not None:
            return _wire(
                await self._production.handler.sync_reporting_status(
                    request, context, cancelled=cancelled
                )
            )
        return await self._lifecycle.call(
            lambda: self._sync_reporting_status(request, context, cancelled=cancelled)
        )

    async def _sync_reporting_status(
        self,
        request: Any,
        context: Any | None,
        *,
        cancelled: Callable[[], bool] | None = None,
    ) -> dict[str, Any]:
        if not self._consumer_status_enabled:
            raise ReliableReportingConfigurationError("consumer status ingest is disabled")
        caller = await self.caller_for(request, context)
        await self._require_grant(request, context, caller, "sync_reporting_status")
        return await ConsumerStatusIngest(self.store, enabled=True, clock=self._clock).handle(
            _wire(request),
            account_id=caller.account_id,
            consumer_id=caller.consumer_id,
            cancelled=cancelled,
        )

    async def sync_reporting_receipts(
        self, request: Any, context: Any | None = None
    ) -> dict[str, Any]:
        if self._production is not None:
            return _wire(await self._production.handler.sync_reporting_receipts(request, context))
        return await self._lifecycle.call(lambda: self._sync_reporting_receipts(request, context))

    async def _sync_reporting_receipts(self, request: Any, context: Any | None) -> dict[str, Any]:
        if self._receipt_handler is None:
            raise ReliableReportingConfigurationError("reporting receipt handling is disabled")
        caller = await self.caller_for(request, context)
        await self._require_grant(request, context, caller, "sync_reporting_receipts")
        return await self._receipt_handler.handle(
            _wire(request), account_id=caller.account_id, consumer_id=caller.consumer_id
        )

    async def get_revision_content(
        self, request: Any, context: Any | None = None
    ) -> dict[str, Any]:
        if self._production is not None:
            return _wire(await self._production.handler.get_media_buy_delivery(request, context))
        return await self._lifecycle.call(lambda: self._get_revision_content(request, context))

    async def _get_revision_content(self, request: Any, context: Any | None) -> dict[str, Any]:
        payload = _wire(request)
        revision_id = payload.get("reporting_revision_id")
        if not revision_id:
            raise LedgerConflictError(
                "MISSING_REVISION_ID", "an exact revision read requires reporting_revision_id"
            )
        caller = await self.caller_for(request, context)
        await self._require_grant(request, context, caller, "get_media_buy_delivery")
        cursor = (payload.get("pagination") or {}).get("cursor")
        limit = int((payload.get("pagination") or {}).get("limit") or 500)
        if limit < 1 or limit > 1000:
            raise LedgerConflictError(
                "INVALID_PAGE_SIZE", "pagination.limit must be between 1 and 1000"
            )
        if cursor:
            selected = decode_cursor(cursor).get("revision")
            if selected != revision_id:
                raise LedgerConflictError(
                    "CURSOR_REVISION_MISMATCH",
                    "this cursor belongs to a different reporting revision",
                )
        from adcp.reporting.ledger.status import revision_for_delivery

        revision = await revision_for_delivery(
            self.store,
            caller=caller,
            reporting_revision_id=revision_id,
        )
        page = await self._read_owed_rows(caller, revision_id, cursor=cursor, limit=limit)
        period = revision["period"]
        response: dict[str, Any] = {
            "status": "completed",
            "reporting_period": {"start": period["start"], "end": period["end"]},
            "media_buy_deliveries": [],
            "reporting_revision_binding": {
                "reporting_revision_id": revision_id,
                "row_count": revision["row_count"],
                "control_totals": revision["control_totals"],
                "content_sha256": revision["revision_content_sha256"],
            },
            "reporting_revision": revision,
            "reporting_rows": [dict(row) for row in page.rows],
            "pagination": {
                "total_count": page.total_count,
                "has_more": page.has_more,
                **({"cursor": page.cursor} if page.cursor else {}),
            },
        }
        if "context" in payload:
            response["context"] = payload["context"]
        return response

    async def _read_owed_rows(
        self, caller: ReportingStatusCaller, revision_id: str, *, cursor: str | None, limit: int
    ) -> Any:
        """One page of an owed revision's rows, never rows that fail its binding.

        Content that is missing or does not reproduce the binding raises a
        row-store error, which an installed route answers ``SERVICE_UNAVAILABLE``,
        and is recorded so status reads open ``REVISION_UNREADABLE``. A walk is
        verified against ``revision_content_sha256`` when it starts; every page
        is checked against the committed row count.
        """
        from adcp.reporting.ledger.revision_content import (
            check_revision_page,
            record_unreadable_content,
            require_readable_revision,
            verify_revision_content,
        )

        record = await self.store.get_revision(
            account_id=caller.account_id, reporting_revision_id=revision_id
        )
        if record is None:
            raise LedgerConflictError(
                "REFERENCE_NOT_FOUND",
                "no such revision is available to this caller",
                field="reporting_revision_id",
            )
        require_readable_revision(record)
        try:
            page = await self.store.read_revision_rows(
                account_id=caller.account_id,
                reporting_revision_id=revision_id,
                cursor=cursor,
                limit=limit,
            )
            if cursor is None:
                await verify_revision_content(self.store, record, page)
            else:
                check_revision_page(record, page)
        except ReportingRowStoreError as error:
            await record_unreadable_content(self.store, record, error)
            raise
        return page

    def capability_block(self, *, adcp_version: str | None = None) -> dict[str, Any]:
        """Project only components and offerings this service actually installed.

        ``adcp_version`` is the release the response is served at; it decides
        which reporting-subscription fields appear when subscriptions are served,
        and leaves out offerings whose report definition that release cannot
        accept (a ``1.2`` definition below AdCP 3.3). With no offering left the
        block is empty and no reporting capability is advertised.
        """
        if self._agent_offerings is not None:
            raise ReliableReportingConfigurationError(
                "agent offerings require inject_agent_capabilities"
            )
        self._compose_managed()
        block = self._served_offerings(self._capability_block(), adcp_version)
        if self._subscriptions is None or not block:
            return block
        from adcp.reporting.service_subscriptions import subscription_capability_block

        try:
            return subscription_capability_block(
                block, self._subscriptions, adcp_version=adcp_version
            )
        except (KeyError, ValueError) as error:
            raise ReliableReportingConfigurationError(str(error)) from None

    def _served_offerings(self, block: dict[str, Any], adcp_version: str | None) -> dict[str, Any]:
        """``block`` without the offerings a caller at ``adcp_version`` cannot accept."""
        self._record_production_definitions()
        return served_reporting_delivery(block, self._definition_versions, adcp_version)

    def _record_production_definitions(self) -> None:
        """Take the versions production verifiers read from definition bytes.

        A declaration the bytes contradict raises; ``validate()`` runs this.
        """
        if self._production is not None:
            if self._production.definition_versions is self._definition_versions:
                return
            for sha256, version in self._production.definition_versions.known().items():
                self._definition_versions.record(
                    sha256, version, source="its production verifier's definition bytes"
                )
        elif self._production_options is not None:
            self._definition_versions.record_verified(
                self._production_options.registry,
                (item.verification_key for item in self._production_options.offerings),
            )

    def _refuse_unservable_pin(self, platform: Any) -> None:
        """Refuse a server pinned below AdCP 3.3 that advertises a 3.3-only offering.

        Every caller of such a server is below 3.3, so the offering could never
        be served. A production graph checks its own pin when it is built.
        """
        from adcp.reporting.definition_versions import caller_accepts_1_2
        from adcp.server.version_policy import handler_adcp_version_pin

        pin = handler_adcp_version_pin(platform)
        if pin is None or caller_accepts_1_2(pin) or self._production is not None:
            return
        self._record_production_definitions()
        offerings = self._capability_block().get("offerings") or []
        unservable = sorted(
            str(offering.get("offering_id"))
            for offering in offerings
            if isinstance(offering, Mapping) and not self._definition_versions.serves(offering, pin)
        )
        if unservable:
            raise ReliableReportingConfigurationError(
                f"the server is pinned to AdCP {pin}, whose callers accept only 1.0 and 1.1 "
                f"report definitions; offerings {unservable} serve AdCP 3.3 callers only"
            )

    def _warn_undeclared_definitions(
        self, offerings: Sequence[Mapping[str, Any]] | None = None
    ) -> None:
        """Name, once each, advertised offerings whose definition version is unknown.

        Runs at validation, after startup recovery, and for each newly bound
        account context, so offerings first seen there are named too.
        """
        if offerings is None:
            try:
                block = self._capability_block()
            # The warning is advisory: an offering that cannot be projected is
            # reported where the block is served, never by failing startup.
            except Exception:  # noqa: BLE001
                return
            listed = block.get("offerings") if isinstance(block, Mapping) else None
            offerings = [item for item in listed or () if isinstance(item, Mapping)]
        self._warned_definitions.update(
            self._definition_versions.warn_undeclared(offerings, skip=self._warned_definitions)
        )

    def _capability_block(self) -> dict[str, Any]:
        if self._production is not None:
            return dict(self._production._declared_capabilities()["reporting_delivery"])
        if self._production_options is not None:
            return self._production_options._capability_block(
                store=self.store,
                sources=self.sources,
                escalation=self._escalation,
                consumer_status_enabled=self._consumer_status_enabled,
            )
        offerings: dict[str, dict[str, Any]] = {}
        declarations = [
            item
            for name in self.sources.names
            for item in self.sources.get(name).capability_offerings
        ]
        declarations.extend(
            binding.context.capability_offering
            for binding in self._bindings.values()
            if binding.context.source_capabilities is None
        )
        for declaration in declarations:
            offering = ReportingDeliveryOffering.model_validate(_thaw(declaration)).model_dump(
                mode="json", exclude_none=True
            )
            offering_id = str(offering["offering_id"])
            existing = offerings.get(offering_id)
            if existing is not None and existing != offering:
                raise ReliableReportingConfigurationError(
                    f"capability offering {offering_id!r} has conflicting declarations"
                )
            offerings[offering_id] = offering
        if not offerings:
            return {}
        configurations = [binding.configuration for binding in self._bindings.values()]
        payload = _advertised_reporting_delivery(
            escalation=self._escalation,
            consumer_status_task=self._consumer_status_enabled,
            offerings=[offerings[key] for key in sorted(offerings)],
            automated_recovery_window=max(
                (item.automated_recovery_window for item in configurations),
                default=self._automated_recovery_window,
            ),
            status_retention_days=min(
                (item.status_retention_days for item in configurations),
                default=self._status_retention_days,
            ),
        )
        # The service owns these installed-component declarations; they are not
        # caller-provided producer extensions.
        payload["managed_delivery"] = self._materialization_worker is not None
        payload["reconciled_billing"] = self._reconciled_billing
        if self._reconciled_billing:
            payload["receipt_task"] = "sync_reporting_receipts"
        return payload

    def _served_base_block(
        self, payload: dict[str, Any], adcp_version: str | None
    ) -> dict[str, Any]:
        """Filter a reporting block the base response declared on its own.

        When this service contributes no block for ``adcp_version`` (none
        installed, or every one withheld), a block the application or its
        ``DecisioningCapabilities`` declared still reaches the buyer, so its
        offerings get the same version rule; with none left, the block and its
        experimental feature are removed.
        """
        media_buy = payload.get("media_buy")
        existing = media_buy.get("reporting_delivery") if isinstance(media_buy, Mapping) else None
        if not isinstance(existing, Mapping):
            return payload
        self._record_production_definitions()
        served = served_reporting_delivery(existing, self._definition_versions, adcp_version)
        if served == dict(existing):
            return payload
        media_buy = dict(media_buy) if isinstance(media_buy, Mapping) else {}
        if served:
            media_buy["reporting_delivery"] = served
        else:
            media_buy.pop("reporting_delivery", None)
            experimental = payload.get("experimental_features")
            if isinstance(experimental, list):
                payload["experimental_features"] = [
                    item for item in experimental if item != "media_buy.reporting_delivery"
                ]
        payload["media_buy"] = media_buy
        return payload

    async def _agent_catalog(
        self, agent_id: str
    ) -> tuple[list[dict[str, Any]], _AgentDefinitionVersions]:
        if not agent_id or self._agent_offerings is None:
            raise ReliableReportingConfigurationError("serving agent identity is required")
        declared = await _resolve(self._agent_offerings(agent_id))
        versions = self._agent_versions(agent_id)
        if self._agent_definition_versions_resolver is not None:
            definitions = await _resolve(self._agent_definition_versions_resolver(agent_id))
            for digest, version in definitions.items():
                if version not in ("1.0", "1.1", "1.2"):
                    raise ReliableReportingConfigurationError("invalid report definition version")
                versions.record(digest, version, source="the agent catalog")
        offerings: dict[str, dict[str, Any]] = {}
        for item in declared:
            value = ReportingDeliveryOffering.model_validate(_wire(item)).model_dump(
                mode="json", exclude_none=True
            )
            offering_id = value["offering_id"]
            if value.get("method") is not None and self._materialization_worker is None:
                raise ReliableReportingConfigurationError(
                    "managed delivery offering requires a materialization worker"
                )
            if value["reconciliation_mode"] == "consumer_receipt" and not self._reconciled_billing:
                raise ReliableReportingConfigurationError(
                    "receipt offering requires reconciled billing"
                )
            if offering_id in offerings and offerings[offering_id] != value:
                raise ReliableReportingConfigurationError(
                    f"capability offering {offering_id!r} has conflicting declarations"
                )
            offerings[offering_id] = value
        ordered = [offerings[key] for key in sorted(offerings)]
        registered = [
            item
            for item in ordered
            if item in versions._registered
            and versions.version(item.get("report_definition_sha256")) is None
        ]
        dynamic = [item for item in ordered if item not in versions._registered]
        self._warn_undeclared_definitions(registered)
        self._warned_definitions.update(
            versions.warn_undeclared(dynamic, skip=self._warned_definitions)
        )
        return ordered, versions

    def _agent_versions(self, agent_id: str) -> _AgentDefinitionVersions:
        registered = [
            _thaw(item)
            for name in self.sources.names
            for item in self.sources.get(name).capability_offerings
        ]
        registered.extend(
            _thaw(binding.context.capability_offering)
            for binding in (*self._bindings.values(), *self._pending_bindings.values())
            if binding.context.source_capabilities is None
            and binding.context.serving_agent_id == agent_id
        )
        return _AgentDefinitionVersions(self._definition_versions, registered)

    async def _check_agent_offering(
        self,
        configuration: ReportingConfiguration,
        agent_id: str | None,
        context: ReportingAccountContext,
        adcp_version: str | None,
    ) -> None:
        if not agent_id or context.serving_agent_id != agent_id:
            raise ReliableReportingConfigurationError("serving agent identity does not match")
        public = ReportingDeliveryOffering.model_validate(
            _thaw(context.capability_offering)
        ).model_dump(mode="json", exclude_none=True)
        offerings, versions = await self._agent_catalog(agent_id)
        if public not in offerings:
            raise ReliableReportingConfigurationError(
                "offering is not advertised by the serving agent"
            )
        self._refuse_unserved_offering(configuration, public, adcp_version, versions=versions)

    async def agent_capabilities_version(
        self, agent_id: str, *, base_version: str | None = None
    ) -> str:
        """Return the current agent revision for use in capability notifications."""
        offerings, versions = await self._agent_catalog(agent_id)
        return self._agent_capabilities_version(
            agent_id, self._agent_reporting_block(offerings), base_version, versions
        )

    def _agent_capabilities_version(
        self,
        agent_id: str,
        block: dict[str, Any],
        base_version: str | None,
        versions: _AgentDefinitionVersions,
    ) -> str:
        definitions = [
            {
                "offering_id": item["offering_id"],
                "digest": item["report_definition_sha256"],
                "version": versions.version(item["report_definition_sha256"]),
                "served_before_3_3": versions.serves(item, "3.2.1"),
            }
            for item in block.get("offerings", ())
        ]
        return canonical_json_sha256_v1(
            {
                "agent_id": agent_id,
                "base_version": base_version,
                "reporting": block,
                "definitions": definitions,
            }
        )

    def _agent_reporting_block(self, offerings: list[dict[str, Any]]) -> dict[str, Any]:
        if not offerings:
            return {}
        block = _advertised_reporting_delivery(
            escalation=self._escalation,
            consumer_status_task=self._consumer_status_enabled,
            offerings=offerings,
            automated_recovery_window=self._automated_recovery_window,
            status_retention_days=self._status_retention_days,
        )
        block["managed_delivery"] = self._materialization_worker is not None
        block["reconciled_billing"] = self._reconciled_billing
        if self._reconciled_billing:
            block["receipt_task"] = "sync_reporting_receipts"
        return block

    async def inject_agent_capabilities(
        self, response: Any, *, agent_id: str | None, adcp_version: str | None = None
    ) -> dict[str, Any]:
        """Project the current reporting offerings of one serving agent."""
        if self._agent_offerings is None:
            return self.inject_capabilities(response, adcp_version=adcp_version)
        if not agent_id:
            raise ReliableReportingConfigurationError("serving agent identity is required")
        offerings, versions = await self._agent_catalog(agent_id)
        full_block = self._agent_reporting_block(offerings)
        block = served_reporting_delivery(full_block, versions, adcp_version)
        payload = _wire(response)
        media_buy = dict(payload.get("media_buy") or {})
        if block:
            media_buy["reporting_delivery"] = block
            payload["supported_protocols"] = list(
                dict.fromkeys([*(payload.get("supported_protocols") or []), "media_buy"])
            )
            payload["experimental_features"] = list(
                dict.fromkeys(
                    [*(payload.get("experimental_features") or []), "media_buy.reporting_delivery"]
                )
            )
        else:
            media_buy.pop("reporting_delivery", None)
            payload["experimental_features"] = [
                item
                for item in payload.get("experimental_features", ())
                if item != "media_buy.reporting_delivery"
            ]
        if media_buy:
            payload["media_buy"] = media_buy
        else:
            payload.pop("media_buy", None)
        adcp = dict(payload.get("adcp") or {})
        changes = dict(adcp.get("capability_changes") or {})
        previous = changes.pop("capabilities_version", None)
        adcp["capability_changes"] = changes
        payload["adcp"] = adcp
        changes["capabilities_version"] = self._agent_capabilities_version(
            agent_id, full_block, previous, versions
        )
        return payload

    async def inject_context_capabilities(
        self, response: Any, context: Any | None
    ) -> dict[str, Any]:
        """Project reporting capabilities using the adopter's trusted serving-agent identity."""
        if self._serving_agent is None:
            raise ReliableReportingConfigurationError("agent offerings require serving_agent")
        agent_id = await _resolve(self._serving_agent(context))
        if not isinstance(agent_id, str) or not agent_id:
            raise ReliableReportingConfigurationError(
                "serving_agent must resolve an agent identity"
            )
        return await self.inject_agent_capabilities(
            response,
            agent_id=agent_id,
            adcp_version=getattr(context, "resolved_adcp_version", None),
        )

    def inject_capabilities(
        self,
        response: Any,
        *,
        adcp_version: str | None = None,
    ) -> dict[str, Any]:
        """Merge the truthful reporting block into a base capability response."""
        payload = _wire(response)
        block = self.capability_block(adcp_version=adcp_version)
        if not block:
            return self._served_base_block(payload, adcp_version)
        media_buy = dict(payload.get("media_buy") or {})
        media_buy["reporting_delivery"] = block
        payload["media_buy"] = media_buy
        protocols = [str(item) for item in payload.get("supported_protocols") or []]
        if "media_buy" not in protocols:
            protocols.append("media_buy")
        payload["supported_protocols"] = protocols
        experimental = [str(item) for item in payload.get("experimental_features") or []]
        if "media_buy.reporting_delivery" not in experimental:
            experimental.append("media_buy.reporting_delivery")
        payload["experimental_features"] = experimental
        if self._subscriptions is not None:
            from adcp.reporting.service_subscriptions import (
                advertise_subscriptions,
                serves_subscriptions,
            )

            if self._managed is not None:
                # Subscriptions are served from 3.3; without supported_versions
                # a buyer negotiates down from major_versions and never reaches
                # them (adcp-client-python#1771). Advertise the releases this
                # SDK serves unless the seller states its own.
                adcp = dict(payload.get("adcp") or {})
                if not adcp.get("supported_versions"):
                    from adcp._version import (
                        get_supported_adcp_versions,
                        resolve_adcp_version_alias,
                    )

                    # Leave out compatibility aliases that never reach
                    # subscriptions (3.2-rc.7), never the packaged release,
                    # which can itself be a candidate (3.3), nor an
                    # alias of it that buyers still pin.
                    adcp["supported_versions"] = [
                        item
                        for item in get_supported_adcp_versions()
                        if resolve_adcp_version_alias(item) == item or serves_subscriptions(item)
                    ]
                    payload["adcp"] = adcp
            if self._managed is not None and serves_subscriptions(adcp_version):
                payload = self._managed.advertise_principal(payload)
            try:
                payload = advertise_subscriptions(
                    payload, self._subscriptions, adcp_version=adcp_version
                )
            except ValueError as error:
                raise ReliableReportingConfigurationError(str(error)) from None
        return payload

    def install(self, platform: Any) -> Any:
        """Install reporting on an ADCPHandler or a DecisioningPlatform.

        Core decisioning installations retain the platform's account resolution,
        dispatcher and boot-time idempotency checks. Pass the returned platform
        to ``adcp.decisioning.serve`` as usual. Managed production graphs still
        bind an ADCPHandler and return their exact production handler; use
        ``create_adcp_server_from_platform`` first for that composition.
        """
        self._compose_managed()
        self._compose_production()
        self._refuse_unservable_pin(platform)
        if self._production is not None:
            if self._managed is not None:
                # The production handler delegates ordinary tasks to the
                # application, so the principal tasks and write triggers
                # are installed there.
                platform = self._install_principal_tasks(platform)
                self._managed.bind_platform(platform, decisioning=False)
            self._production.handler.bind_application(platform)
            return self._production.handler
        from adcp.server import ADCPHandler
        from adcp.server.mcp_tools import get_tools_for_handler

        decisioning = not isinstance(platform, ADCPHandler)
        if self._managed is not None:
            self._managed.bind_platform(platform, decisioning=decisioning)
        if decisioning:
            from adcp.decisioning.platform import DecisioningPlatform

            if not isinstance(platform, DecisioningPlatform):
                raise ReliableReportingConfigurationError(
                    "install() requires an ADCPHandler or DecisioningPlatform instance"
                )
        if getattr(platform, "_reliable_reporting_service", None) is self:
            return platform
        if getattr(platform, "_reliable_reporting_service", None) is not None:
            raise ReliableReportingConfigurationError(
                "this platform already has another ReliableReportingService installed"
            )
        original = type(platform)
        existing_tools = (
            set()
            if decisioning
            else {item["name"] for item in get_tools_for_handler(platform, _include_schemas=False)}
        )
        tools = set(existing_tools)
        tools.update(self.reporting_tools)

        service = self

        class ReportingInstallMixin:
            async def get_reporting_status(self, params: Any, context: Any | None = None) -> Any:
                return await installed_reporting_call(
                    "get_reporting_status",
                    lambda: service.get_reporting_status(params, context),
                    decisioning=decisioning,
                )

            async def sync_reporting_status(self, params: Any, context: Any | None = None) -> Any:
                if not service._consumer_status_enabled:
                    return await _resolve(
                        getattr(super(), "sync_reporting_status")(params, context)
                    )
                return await installed_reporting_call(
                    "sync_reporting_status",
                    lambda: service.sync_reporting_status(params, context),
                    decisioning=decisioning,
                )

            async def sync_reporting_receipts(self, params: Any, context: Any | None = None) -> Any:
                if service._receipt_handler is None:
                    return await _resolve(
                        getattr(super(), "sync_reporting_receipts")(params, context)
                    )
                return await installed_reporting_call(
                    "sync_reporting_receipts",
                    lambda: service.sync_reporting_receipts(params, context),
                    decisioning=decisioning,
                )

            async def _get_reporting_revision_content(
                self, params: Any, context: Any | None = None
            ) -> Any:
                return await installed_reporting_call(
                    "get_media_buy_delivery",
                    lambda: service.get_revision_content(params, context),
                    decisioning=decisioning,
                )

        attrs: dict[str, Any] = {"__module__": original.__module__}
        if not decisioning:

            async def get_adcp_capabilities(
                instance: Any, params: Any, context: Any | None = None
            ) -> Any:
                result = await _resolve(original.get_adcp_capabilities(instance, params, context))
                if service._agent_offerings is not None:
                    if service._capability_projection == "manual":
                        return result
                    return await service.inject_context_capabilities(result, context)
                return service.inject_capabilities(
                    result,
                    adcp_version=getattr(context, "resolved_adcp_version", None),
                )

            async def get_media_buy_delivery(
                instance: Any, params: Any, context: Any | None = None
            ) -> Any:
                if not _wire(params).get("reporting_revision_id"):
                    return await _resolve(
                        original.get_media_buy_delivery(instance, params, context)
                    )
                return await installed_reporting_call(
                    "get_media_buy_delivery",
                    lambda: service.get_revision_content(params, context),
                    decisioning=decisioning,
                )

            attrs.update(
                advertised_tools=tools,
                get_adcp_capabilities=get_adcp_capabilities,
                get_media_buy_delivery=get_media_buy_delivery,
            )
            if self._managed is not None:
                attrs.update(self._principal_task_methods(original))
        reporting_methods = {
            "get_adcp_capabilities",
            "get_reporting_status",
            "sync_reporting_status",
            "sync_reporting_receipts",
            "get_media_buy_delivery",
            *(_MANAGED_TASKS if self._managed is not None and not decisioning else ()),
        }
        for name in existing_tools:
            if name in reporting_methods or name in attrs:
                continue
            method = getattr(original, name, None)
            if method is None:
                continue

            def passthrough(
                method_name: str, original_method: Callable[..., Any]
            ) -> Callable[..., Any]:
                async def delegated(instance: Any, *args: Any, **kwargs: Any) -> Any:
                    return await _resolve(original_method(instance, *args, **kwargs))

                delegated.__name__ = method_name
                delegated.__qualname__ = f"ReliableReporting{original.__name__}.{method_name}"
                return delegated

            attrs[name] = passthrough(name, method)

        # Registrations outlive services, and one service can install several sellers.
        installed_name = f"ReliableReporting{original.__name__}_{uuid4().hex}"
        installed = type(
            installed_name,
            (ReportingInstallMixin, original),
            attrs,
        )
        try:
            platform.__class__ = installed
        except TypeError:
            # CPython rejects some otherwise ordinary multiple-inheritance
            # layout changes. The documented API returns the installed
            # platform, so preserve the instance state in a replacement.
            state = getattr(platform, "__dict__", None)
            if state is None:
                raise ReliableReportingConfigurationError(
                    "install() requires an ordinary mutable platform instance; slot-only/native "
                    "instances should wire the service handler methods explicitly"
                ) from None
            replacement: Any = object.__new__(installed)
            replacement.__dict__.update(state)
            platform = replacement
        setattr(platform, "_reliable_reporting_service", self)
        return platform

    def _principal_task_methods(self, original: type) -> dict[str, Any]:
        """``get_principal``/``sync_principal`` and the write triggers for an ADCPHandler."""
        service = self

        async def get_principal(instance: Any, params: Any, context: Any | None = None) -> Any:
            return await installed_reporting_call(
                "get_principal", lambda: service.get_principal(params, context)
            )

        async def sync_principal(instance: Any, params: Any, context: Any | None = None) -> Any:
            return await installed_reporting_call(
                "sync_principal", lambda: service.sync_principal(params, context)
            )

        from adcp.server import ADCPHandler

        def triggered(name: str) -> Callable[..., Any] | None:
            method = getattr(original, name, None)
            # Only tasks the application implements: wrapping the base
            # not-supported default would advertise a task nobody serves.
            if method is None or method is getattr(ADCPHandler, name, None):
                return None

            async def write(instance: Any, params: Any, context: Any | None = None) -> Any:
                result = await _resolve(method(instance, params, context))
                if name in {"sync_accounts", "list_accounts"}:
                    result = await service._project_accounts(result, context)
                if name != "list_accounts":
                    await service._subscription_write(_written_account(params, context), context)
                return result

            write.__name__ = name
            write.__qualname__ = f"ReliableReporting{original.__name__}.{name}"
            return write

        methods: dict[str, Any] = {
            "get_principal": get_principal,
            "sync_principal": sync_principal,
        }
        for name in ("list_accounts", "sync_accounts", "create_media_buy", "update_media_buy"):
            wrapped = triggered(name)
            if wrapped is not None:
                methods[name] = wrapped
        return methods

    def _install_principal_tasks(self, application: Any) -> Any:
        """Install the managed principal tasks on a production application handler."""
        from adcp.server import ADCPHandler

        if not isinstance(application, ADCPHandler):
            raise ReliableReportingConfigurationError(
                "production installs bind an ADCPHandler application"
            )
        original = type(application)
        attrs = {"__module__": original.__module__, **self._principal_task_methods(original)}
        installed = type(f"ReliableReportingPrincipal{original.__name__}", (original,), attrs)
        try:
            application.__class__ = installed
        except TypeError:
            raise ReliableReportingConfigurationError(
                "install() requires an ordinary mutable application instance"
            ) from None
        return application

    @property
    def reporting_tools(self) -> frozenset[str]:
        """Core task implementations mounted by ``install`` (independent of readiness)."""
        tasks = {"get_reporting_status", "get_media_buy_delivery"}
        if self._managed is not None:
            tasks.update(_MANAGED_TASKS)
        if self._consumer_status_enabled:
            tasks.add("sync_reporting_status")
        if self._receipt_handler is not None:
            tasks.add("sync_reporting_receipts")
        return frozenset(tasks)
