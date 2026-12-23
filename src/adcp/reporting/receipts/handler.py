"""One authenticated composition path for direct MCP/A2A and hydrated contexts."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from adcp._version import is_adcp_version_at_least, resolve_adcp_version
from adcp.decisioning.context import AuthInfo, RequestContext
from adcp.decisioning.registry import BuyerAgent, BuyerAgentRegistry, HttpSigCredential
from adcp.decisioning.types import AdcpError
from adcp.exceptions import ADCPTaskError, ConfigurationError
from adcp.reporting._errors import ReliableReportingConfigurationError, with_reporting_recovery
from adcp.reporting.ledger.delivery_models import ReportingDeliveryPrincipal
from adcp.reporting.ledger.notification_models import ReportingNotificationError
from adcp.reporting.outbox.identity import canonical_consumer, resolve_reporting_consumer
from adcp.reporting.receipts._diagnostics import _storage_failure
from adcp.reporting.receipts.errors import ReportingReceiptError
from adcp.reporting.receipts.store import ReportingReceiptBatchStore
from adcp.reporting.receipts.wire import TASK, validate_receipt_request
from adcp.reporting.service_lifecycle import ReliableReportingUnavailableError
from adcp.server.base import ADCPHandler, NotImplementedResponse, ToolContext
from adcp.types import Error, GetReportingStatusRequest, SyncReportingReceiptsRequest

ReceiptAccountResolver = Callable[[dict[str, Any], ToolContext, str], Awaitable[str]]
"""Resolve AND reauthorize the exact account reference for this consumer on every call.

Return the canonical storage account ID, never a RequestContext cache key. A
natural-key account reference is resolved by this same application ACL boundary.
Raises ReportingReceiptError('UNAUTHORIZED') for unknown or denied accounts.
"""


async def _consumer(context: ToolContext, registry: BuyerAgentRegistry | None) -> str:
    identities: set[str] = set()
    auths: list[AuthInfo] = []
    agents: list[BuyerAgent] = []
    auth_value = getattr(context, "auth_info", None)
    if auth_value is not None:
        if not isinstance(auth_value, AuthInfo):
            raise ReportingReceiptError("UNAUTHORIZED")
        auths.append(auth_value)
    agent_value = getattr(context, "buyer_agent", None)
    if agent_value is not None:
        if not isinstance(agent_value, BuyerAgent):
            raise ReportingReceiptError("UNAUTHORIZED")
        agents.append(agent_value)
    auth_principal = getattr(context, "auth_principal", None)
    if auth_principal is not None:
        identities.add(canonical_consumer(auth_principal))
    # caller_identity is deliberately never inspected on RequestContext.
    if not isinstance(context, RequestContext) and context.caller_identity is not None:
        identities.add(canonical_consumer(context.caller_identity))
    for key in ("adcp.auth_info", "auth_info"):
        auth = context.metadata.get(key)
        if auth is not None:
            if not isinstance(auth, AuthInfo):
                raise ReportingReceiptError("UNAUTHORIZED")
            auths.append(auth)
    agent = context.metadata.get("adcp.buyer_agent")
    if agent is not None:
        if not isinstance(agent, BuyerAgent):
            raise ReportingReceiptError("UNAUTHORIZED")
        agents.append(agent)
    if registry is not None:
        if not auths:
            raise ReportingReceiptError("UNAUTHORIZED")
        for auth in auths:
            credential = auth.credential
            if credential is None:
                raise ReportingReceiptError("UNAUTHORIZED")
            resolved = (
                await registry.resolve_by_agent_url(credential.agent_url)
                if isinstance(credential, HttpSigCredential)
                else await registry.resolve_by_credential(credential)
            )
            if resolved is None:
                raise ReportingReceiptError("UNAUTHORIZED")
            agents.append(resolved)
    for agent in agents:
        if agent.status != "active":
            raise ReportingReceiptError("UNAUTHORIZED")
        identities.add(resolve_reporting_consumer(auth_info=None, agent=agent))
    for auth in auths:
        # A credential-only API/OAuth AuthInfo is allowed when a registry or
        # trusted hydrated agent supplied the consumer. It is never an alias.
        if (
            auth.principal is not None
            or auth.agent_url is not None
            or isinstance(auth.credential, HttpSigCredential)
        ):
            identities.add(resolve_reporting_consumer(auth_info=auth))
    if len(identities) != 1:
        raise ReportingReceiptError("UNAUTHORIZED")
    return identities.pop()


def _denies_account(error: Exception) -> bool:
    from adcp.reporting.feed.errors import ReportingFeedError

    if isinstance(error, AdcpError):
        return error.recovery != "transient"
    if isinstance(error, (ReportingReceiptError, ReportingFeedError)):
        return not error.code.endswith("STORAGE_UNAVAILABLE")
    if isinstance(error, PermissionError):
        return error.errno is None
    return isinstance(error, (ReportingNotificationError, LookupError, ValueError, TypeError))


class ReportingReceiptHandler(ADCPHandler[ToolContext]):
    """Mount receipts and the optional frozen feed; tier activation is separately gated.

    ``resolve_account`` is an application ACL, called even for a completed
    batch. ``buyer_agents`` optionally re-resolves API/OAuth/signed commercial
    identity on every call. Neither transport tenancy nor body fields supply
    the consumer. Authentication middleware must populate trusted context.
    """

    advertised_tools = {TASK, "get_reporting_status"}

    def __init__(
        self,
        store: ReportingReceiptBatchStore,
        *,
        resolve_account: ReceiptAccountResolver,
        buyer_agents: BuyerAgentRegistry | None = None,
        consumer_status_enabled: bool = False,
        adcp_version: str | None = None,
    ) -> None:
        super().__init__()
        if not isinstance(store, ReportingReceiptBatchStore):
            raise TypeError("receipt ingress requires an atomic ReportingReceiptBatchStore")
        self.receipt_store = store
        self._receipt_account_resolver = resolve_account
        self._receipt_registry = buyer_agents
        from adcp.reporting.feed.store import ReportingFeedStore

        self.reporting_feed_store: ReportingFeedStore | None = (
            store if isinstance(store, ReportingFeedStore) else None
        )
        self._feed_consumer_status_enabled = consumer_status_enabled
        self._adcp_version = resolve_adcp_version(adcp_version)
        if not is_adcp_version_at_least(self._adcp_version, "3.2-rc.6"):
            raise ConfigurationError(
                "reporting mounts require a supported AdCP 3.2 reporting contract; "
                "use 3.2 or omit the pin for the packaged default"
            )

    async def _resolve_principal(
        self, reference: Any, context: ToolContext
    ) -> ReportingDeliveryPrincipal:
        try:
            consumer = await _consumer(context, self._receipt_registry)
            account = await self._receipt_account_resolver(dict(reference), context, consumer)
            if isinstance(context, RequestContext) and context.account.id != account:
                raise ReportingReceiptError("UNAUTHORIZED")
            return ReportingDeliveryPrincipal(account, consumer)
        except (ReliableReportingConfigurationError, ReliableReportingUnavailableError):
            raise
        except Exception as error:
            if not _denies_account(error):
                raise
        raise ReportingReceiptError("UNAUTHORIZED")

    async def _checked_principal(
        self, reference: Any, context: ToolContext
    ) -> ReportingDeliveryPrincipal | None:
        try:
            return await self._resolve_principal(reference, context)
        except (ReliableReportingConfigurationError, ReliableReportingUnavailableError):
            raise
        except Exception as error:
            if isinstance(error, ReportingReceiptError) and error.code == "UNAUTHORIZED":
                raise
            return None

    def get_adcp_version(self) -> str:
        """Select rendering and advertised MCP/A2A schemas for this mount."""
        return self._adcp_version

    def advertised_tools_for_instance(self) -> set[str]:
        return {TASK, "get_reporting_status"} if self.reporting_feed_store is not None else {TASK}

    async def get_reporting_status(
        self,
        params: GetReportingStatusRequest | dict[str, Any],
        context: ToolContext | None = None,
    ) -> dict[str, Any] | NotImplementedResponse:
        """One authenticated mount; the optional store freezes periods walks."""
        from adcp.reporting.feed.errors import ReportingFeedError
        from adcp.reporting.feed.request import FeedRequest
        from adcp.reporting.ledger.status import ReportingStatusCaller, ReportingStatusHandler
        from adcp.reporting.ledger.store import (
            LedgerConflictError,
            ReportingLedgerStore,
            ReportingRestartRequiredError,
        )

        if self.reporting_feed_store is None:
            return self._not_supported("get_reporting_status")
        request = (
            dict(params)
            if isinstance(params, dict)
            else params.model_dump(mode="json", exclude_unset=True)
        )
        if context is not None and context.resolved_adcp_version is not None:
            request["adcp_version"] = context.resolved_adcp_version
        else:
            request.setdefault("adcp_version", self.get_adcp_version())
        try:
            if request.get("view") == "periods":
                FeedRequest.parse(request)

            async def authorize() -> ReportingDeliveryPrincipal:
                if context is None:
                    raise ReportingFeedError("UNAUTHORIZED")
                try:
                    principal = await self._checked_principal(request.get("account"), context)
                except ReportingReceiptError:
                    raise ReportingFeedError("UNAUTHORIZED") from None
                if principal is None:
                    raise ReportingFeedError("REPORTING_FEED_STORAGE_UNAVAILABLE")
                return principal

            caller = await authorize()

            async def reauthorize() -> None:
                # A still-authorized alias must not change which account or
                # canonical consumer owns the already captured boundary.
                if await authorize() != caller:
                    raise ReportingFeedError("UNAUTHORIZED")

            if request.get("view") == "periods":
                response = await self.reporting_feed_store.read_reporting_feed(
                    request,
                    caller=caller,
                    consumer_status_enabled=self._feed_consumer_status_enabled,
                    reauthorize=reauthorize,
                )
                await reauthorize()
                return response
            pagination = request.get("pagination")
            positions = (
                request.get("changes_after"),
                pagination.get("cursor") if isinstance(pagination, dict) else None,
            )
            if any(isinstance(p, str) and p.startswith("rpf1.") for p in positions):
                # A view change cannot send a frozen position to the mutable
                # legacy projector. Leave ordinary Core requests compatible.
                raise ReportingFeedError("INVALID_CHECKPOINT")
            if isinstance(self.receipt_store, ReportingLedgerStore):
                try:
                    from adcp.reporting.projection.wire import ReportingTierStatusStore

                    if isinstance(self.receipt_store, ReportingTierStatusStore):
                        response = await self.receipt_store.read_tier_status(
                            request,
                            caller=caller,
                            consumer_status_enabled=self._feed_consumer_status_enabled,
                        )
                    else:
                        response = await ReportingStatusHandler(
                            self.receipt_store,
                            consumer_status_enabled=self._feed_consumer_status_enabled,
                        ).handle(
                            request,
                            caller=ReportingStatusCaller(caller.account_id, caller.consumer_id),
                        )
                    await reauthorize()
                    return response
                except LedgerConflictError as error:
                    # Only the legacy Core projector exposes its established
                    # domain errors. ACL/provider/feed failures stay redacted.
                    code, message = error.code, str(error)
            else:
                return self._not_supported("get_reporting_status")
        except ReportingRestartRequiredError:
            raise
        except ReportingFeedError as error:
            code, message = error.code, str(error)
        except Exception:
            unavailable = ReportingFeedError("REPORTING_FEED_STORAGE_UNAVAILABLE")
            code, message = unavailable.code, str(unavailable)
        refusal = with_reporting_recovery(Error(code=code, message=message))
        raise ADCPTaskError(operation="get_reporting_status", errors=[refusal])

    async def sync_reporting_receipts(
        self,
        params: SyncReportingReceiptsRequest | dict[str, Any],
        context: ToolContext | None = None,
    ) -> dict[str, Any]:
        request = (
            params
            if isinstance(params, dict)
            else params.model_dump(mode="json", exclude_unset=True)
        )
        try:
            validate_receipt_request(request)
            if context is None:
                raise ReportingReceiptError("UNAUTHORIZED")
            caller = await self._resolve_principal(request["account"], context)
            return await self.receipt_store.ingest_receipt_batch(request, caller=caller)
        except ReportingReceiptError as error:
            code, message = error.code, str(error)
        except Exception as error:
            _storage_failure(error, boundary="handler")
            unavailable = ReportingReceiptError("RECEIPT_STORAGE_UNAVAILABLE")
            code, message = unavailable.code, str(unavailable)
        # Leave the exception scope before translating. Credential/ACL adapters
        # may raise provider errors; only safe origin coordinates were logged.
        refusal = with_reporting_recovery(Error(code=code, message=message))
        raise ADCPTaskError(operation=TASK, errors=[refusal])
