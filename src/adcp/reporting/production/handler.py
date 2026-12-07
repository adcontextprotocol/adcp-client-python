"""Authenticated production routes with private, revision-bound exact reads."""

from __future__ import annotations

import hashlib
import inspect
import logging
from collections.abc import Callable, Mapping
from functools import wraps
from typing import TYPE_CHECKING, Any, TypeVar, cast

from adcp._redaction import refused_at
from adcp.decisioning.context import RequestContext
from adcp.exceptions import ADCPTaskError
from adcp.reporting._errors import (
    ReliableReportingConfigurationError,
    installed_reporting_call,
    reporting_error,
)
from adcp.reporting.canonical_json import canonical_json_utf8_v1
from adcp.reporting.ledger.consumer_status import ConsumerStatusIngest
from adcp.reporting.ledger.delivery_models import ReportingDeliveryPrincipal
from adcp.reporting.ledger.models import ReportingRevisionRecord
from adcp.reporting.ledger.notification_models import ReportingNotificationError
from adcp.reporting.ledger.revision_content import (
    check_revision_page,
    record_unreadable_content,
    require_readable_revision,
)
from adcp.reporting.ledger.row_storage_errors import ReportingRowStoreError
from adcp.reporting.ledger.store import LedgerConflictError, decode_cursor, encode_cursor
from adcp.reporting.receipts.errors import ReportingReceiptError
from adcp.reporting.receipts.handler import (
    ReceiptAccountResolver,
    ReportingReceiptHandler,
    _consumer,
)
from adcp.reporting.service_lifecycle import (
    ReliableReportingState,
    ReliableReportingUnavailableError,
)
from adcp.server.base import ADCPHandler, NotImplementedResponse, ToolContext
from adcp.server.mcp_tools import ADCP_TOOL_DEFINITIONS, get_tools_for_handler
from adcp.server.responses import capabilities_response
from adcp.types import (
    GetAdcpCapabilitiesRequest,
    GetMediaBuyDeliveryRequest,
    GetReportingStatusRequest,
    SyncAccountsRequest,
    SyncReportingReceiptsRequest,
    SyncReportingStatusRequest,
)

#: Where a swallowed cause is reported; see ``adcp._redaction.refused_at``.
logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from adcp.decisioning.registry import BuyerAgentRegistry
    from adcp.reporting.production.service import ReportingProductionSupport


def _request(value: Any) -> dict[str, Any]:
    return (
        dict(value)
        if isinstance(value, dict)
        else dict(value.model_dump(mode="json", exclude_unset=True))
    )


def _task_error(
    task: str,
    code: str,
    message: str,
    *,
    field: str | None = None,
    details: Mapping[str, str | int | float | bool | None] | None = None,
) -> ADCPTaskError:
    return ADCPTaskError(
        operation=task, errors=[reporting_error(code, message, field=field, details=details)]
    )


_Method = TypeVar("_Method", bound=Callable[..., Any])
_REPORTING_TASKS = {
    "get_adcp_capabilities",
    "get_reporting_status",
    "get_media_buy_delivery",
    "sync_accounts",
    "sync_reporting_receipts",
    "sync_reporting_status",
}
_APPLICATION_TASKS = {tool["name"] for tool in ADCP_TOOL_DEFINITIONS} - _REPORTING_TASKS
_APPLICATION_METHODS = {
    "build_creative": "build_creative_legacy",
    "preview_creative": "preview_creative_legacy",
    "list_creative_formats": "list_creative_formats_legacy",
}


def _admitted(method: _Method) -> _Method:
    @wraps(method)
    async def call(self: ReportingProductionHandler, *args: Any, **kwargs: Any) -> Any:
        lifecycle = self.production._service_lifecycle
        aggregate = (
            method.__name__ == "get_media_buy_delivery"
            and "reporting_revision_id" not in _request(args[0] if args else kwargs["params"])
        )
        if aggregate:
            return await method(self, *args, **kwargs)

        async def invoke() -> Any:
            support = self.production
            if support._closed or support._failed or support._task is None or support._task.done():
                state = (
                    ReliableReportingState.CLOSED
                    if support._closed
                    else (
                        ReliableReportingState.FAILED
                        if support._failed
                        else ReliableReportingState.NEW
                    )
                )
                raise ReliableReportingUnavailableError(state)
            try:
                support._assert_components()
            except ReportingNotificationError as error:
                raise ReliableReportingConfigurationError(
                    "production composition failed"
                ) from error
            context = args[1] if len(args) > 1 else kwargs.get("context")
            # A RequestContext's caller_identity is an account cache key. Only
            # transport auth/registry evidence establishes the reporting caller.
            present = context is not None and (
                any(
                    getattr(context, name, None) is not None
                    for name in (
                        "auth_info",
                        "auth_principal",
                        "buyer_agent",
                    )
                )
                or (
                    not isinstance(context, RequestContext)
                    and getattr(context, "caller_identity", None) is not None
                )
                or any(
                    context.metadata.get(key) is not None
                    for key in (
                        "adcp.auth_info",
                        "auth_info",
                        "adcp.buyer_agent",
                    )
                )
            )
            if not present:
                raise ReliableReportingConfigurationError("missing caller", kind="auth_required")
            return await method(self, *args, **kwargs)

        return await installed_reporting_call(
            method.__name__,
            lambda: invoke() if lifecycle is None else lifecycle.call(invoke),
        )

    return cast(_Method, call)


class ReportingProductionHandler(ReportingReceiptHandler):
    """Mount the same instance on MCP/A2A; the support owns its lifecycle."""

    advertised_tools = _REPORTING_TASKS | _APPLICATION_TASKS

    def __init__(
        self,
        production: ReportingProductionSupport,
        *,
        resolve_account: ReceiptAccountResolver,
        buyer_agents: BuyerAgentRegistry | None = None,
        adcp_version: str | None = None,
    ) -> None:
        self.production = production
        self._application: ADCPHandler[Any] | None = None
        self._application_tools: frozenset[str] = frozenset()
        super().__init__(
            production.store,
            resolve_account=resolve_account,
            buyer_agents=buyer_agents,
            consumer_status_enabled=production.projection.consumer_status_enabled,
            adcp_version=adcp_version,
        )

    def bind_application(self, application: ADCPHandler[Any]) -> None:
        """Delegate ordinary tasks before mounting this exact SDK handler.

        Reporting/configuration collisions are refused. Supply the typed B2
        configuration task separately; aggregate delivery and base capabilities
        may coexist and are dispatched explicitly by their protected methods.
        """
        if application is self or not isinstance(application, ADCPHandler):
            raise ValueError("application must be a separate ADCPHandler")
        if self._application is application:
            return
        if (
            self._application is not None
            or self.production._mounts
            or self.production._task is not None
        ):
            raise ValueError("application delegation must be fixed before mounting")
        names = {t["name"] for t in get_tools_for_handler(application, _include_schemas=False)}
        if names & (_REPORTING_TASKS - {"get_adcp_capabilities", "get_media_buy_delivery"}):
            raise ValueError("application reporting handlers conflict with production ownership")
        version = getattr(application, "get_adcp_version", None)
        if callable(version) and version() != self.get_adcp_version():
            raise ValueError("application and production protocol versions differ")
        self._application, self._application_tools = application, frozenset(names)

    async def _delegate(self, task: str, params: Any, context: ToolContext | None) -> Any:
        if self._application is None or task not in self._application_tools:
            return self._not_supported(task)
        result = getattr(self._application, _APPLICATION_METHODS.get(task, task))(params, context)
        return await result if inspect.isawaitable(result) else result

    def advertised_tools_for_instance(self) -> set[str]:
        names = {
            "get_adcp_capabilities",
            "get_reporting_status",
            "get_media_buy_delivery",
            "sync_accounts",
        }
        if any(o.reconciled for o in self.production.offerings):
            names.add("sync_reporting_receipts")
        if self._feed_consumer_status_enabled:
            names.add("sync_reporting_status")
        return names | set(self._application_tools & _APPLICATION_TASKS)

    async def _subscription_grant(
        self, task: str, request: dict[str, Any], context: ToolContext | None
    ) -> ReportingDeliveryPrincipal | None:
        """Check a reporting subscription's grant for ``task``; ``None`` when not served."""
        hooks = getattr(self.production, "subscription_hooks", None)
        if hooks is None or not isinstance(request.get("account"), dict):
            return None
        try:
            caller = await self._authorize(request, context)
            await hooks.require(caller, request, context, task)
        except (ReportingReceiptError, LedgerConflictError) as error:
            raise _task_error(
                task, error.code, str(error), field=getattr(error, "field", None)
            ) from None
        return caller

    @_admitted
    async def get_reporting_status(
        self,
        params: GetReportingStatusRequest | dict[str, Any],
        context: ToolContext | None = None,
    ) -> dict[str, Any] | NotImplementedResponse:
        request = _request(params)
        caller = await self._subscription_grant("get_reporting_status", request, context)
        response = await super().get_reporting_status(params, context)
        hooks = getattr(self.production, "subscription_hooks", None)
        if caller is None or hooks is None or not isinstance(response, dict):
            return response
        return cast(dict[str, Any], await hooks.coverage(response, caller, request, context))

    @_admitted
    async def sync_reporting_receipts(
        self,
        params: SyncReportingReceiptsRequest | dict[str, Any],
        context: ToolContext | None = None,
    ) -> dict[str, Any]:
        if not any(o.reconciled for o in self.production.offerings):
            raise _task_error(
                "sync_reporting_receipts", "NOT_SUPPORTED", "receipt task is unavailable"
            )
        await self._subscription_grant("sync_reporting_receipts", _request(params), context)
        return await super().sync_reporting_receipts(params, context)

    async def _authorize(
        self, request: dict[str, Any], context: ToolContext | None
    ) -> ReportingDeliveryPrincipal:
        try:
            if context is None or not isinstance(request.get("account"), dict):
                raise ReportingReceiptError("UNAUTHORIZED")
            consumer = await _consumer(context, self._receipt_registry)
            account = await self._receipt_account_resolver(
                dict(request["account"]), context, consumer
            )
            if isinstance(context, RequestContext) and context.account.id != account:
                raise ReportingReceiptError("UNAUTHORIZED")
            return ReportingDeliveryPrincipal(account, consumer)
        except (ReliableReportingConfigurationError, ReliableReportingUnavailableError):
            raise
        except Exception as error:
            # An auth boundary answers UNAUTHORIZED and never why, which is the right
            # posture; the FAULT class is still safe to name, and ``refused_at`` carries no
            # value for a non-pydantic error.
            logger.debug("delivery principal refused: %s", refused_at(error))
            raise ReportingReceiptError("UNAUTHORIZED") from None

    async def get_adcp_capabilities(
        self,
        params: GetAdcpCapabilitiesRequest | dict[str, Any],
        context: ToolContext | None = None,
    ) -> dict[str, Any]:
        response = capabilities_response(
            ["media_buy"],
            sandbox=False,
            idempotency={"supported": False},
            adcp_version=self.production._protocol_version,
            supported_versions=[self.production._protocol_version],
        )
        if self._application is not None and "get_adcp_capabilities" in self._application_tools:
            protocol = response["adcp"]
            result = await self._delegate("get_adcp_capabilities", params, context)
            base = {} if isinstance(result, NotImplementedResponse) else _request(result)
            if (base.get("media_buy") or {}).get("reporting_delivery") is not None:
                raise ValueError(
                    "application reporting capabilities conflict with production ownership"
                )
            response.update(base)
            response["adcp_version"] = self.production._protocol_version
            response["adcp"] = {
                **response["adcp"],
                "major_versions": protocol["major_versions"],
                "supported_versions": protocol["supported_versions"],
            }
            response["supported_protocols"] = list(
                dict.fromkeys([*base.get("supported_protocols", ()), "media_buy"])
            )
        response["account"] = self.production.configuration_task.account_capabilities()
        from adcp.reporting.definition_versions import served_reporting_delivery

        declaration = self.production._declared_capabilities()
        # A caller below AdCP 3.3 is not offered a 1.2 report definition.
        reporting = served_reporting_delivery(
            declaration["reporting_delivery"],
            self.production.definition_versions,
            context.resolved_adcp_version if context is not None else None,
        )
        if reporting:
            response["media_buy"] = {
                **response.get("media_buy", {}),
                "reporting_delivery": reporting,
            }
            response["experimental_features"] = list(
                dict.fromkeys(
                    [*response.get("experimental_features", ()), "media_buy.reporting_delivery"]
                )
            )
            if any(
                reporting.get(k)
                for k in ("ledger_notification", "status_notification", "readiness_notification")
            ):
                response["webhook_signing"] = declaration["webhook_signing"]
                response["identity"] = declaration["identity"]
        return response

    @_admitted
    async def sync_accounts(
        self,
        params: SyncAccountsRequest | dict[str, Any],
        context: ToolContext | None = None,
    ) -> dict[str, Any]:
        field: str | None = None
        details: Mapping[str, str | int | float | bool | None] | None = None
        try:
            self.production._assert_components()
            return await self.production.configuration_task.execute(
                self.production, _request(params), context
            )
        except LedgerConflictError as error:
            code, message = error.code, str(error)
            field, details = error.field, error.details
        except ReportingReceiptError as error:
            code, message = error.code, str(error)
        except (ReliableReportingConfigurationError, ReliableReportingUnavailableError):
            raise
        except Exception:
            code, message = (
                "REPORTING_CONFIGURATION_UNAVAILABLE",
                "reporting configuration is unavailable",
            )
        raise _task_error("sync_accounts", code, message, field=field, details=details)

    @_admitted
    async def sync_reporting_status(
        self,
        params: SyncReportingStatusRequest | dict[str, Any],
        context: ToolContext | None = None,
    ) -> dict[str, Any] | NotImplementedResponse:
        if not self._feed_consumer_status_enabled:
            return self._not_supported("sync_reporting_status")
        try:
            request = _request(params)
            caller = await self._authorize(request, context)
            hooks = getattr(self.production, "subscription_hooks", None)
            if hooks is not None:
                await hooks.require(caller, request, context, "sync_reporting_status")
            result = await ConsumerStatusIngest(self.production.store, enabled=True).handle(
                request,
                account_id=caller.account_id,
                consumer_id=caller.consumer_id,
            )
            if await self._authorize(request, context) != caller:
                raise ReportingReceiptError("UNAUTHORIZED")
            return result
        except (ReportingReceiptError, LedgerConflictError) as error:
            code, message = error.code, str(error)
        except (ReliableReportingConfigurationError, ReliableReportingUnavailableError):
            raise
        except Exception:
            code, message = "REPORTING_STATUS_UNAVAILABLE", "reporting status is unavailable"
        raise _task_error("sync_reporting_status", code, message)

    @_admitted
    async def get_media_buy_delivery(
        self,
        params: GetMediaBuyDeliveryRequest | dict[str, Any],
        context: ToolContext | None = None,
    ) -> dict[str, Any] | NotImplementedResponse:
        request = _request(params)
        if "reporting_revision_id" not in request:
            return cast(
                dict[str, Any] | NotImplementedResponse,
                await self._delegate("get_media_buy_delivery", params, context),
            )
        field: str | None = None
        owed: ReportingRevisionRecord | None = None
        try:
            from adcp.validation.schema_loader import get_named_validator

            validator = get_named_validator("media-buy/get-media-buy-delivery-request.json")
            if validator is None or next(validator.iter_errors(request), None) is not None:
                raise LedgerConflictError("INVALID_REQUEST", "exact revision request is invalid")
            caller = await self._authorize(request, context)
            hooks = getattr(self.production, "subscription_hooks", None)
            if hooks is not None:
                await hooks.require(caller, request, context, "get_media_buy_delivery")
            revision_id = request["reporting_revision_id"]
            status_request = {
                "account": request["account"],
                "view": "revision",
                "reporting_revision_id": revision_id,
            }
            # This is the actual private mounted status path, including exact
            # ownership/visibility and complete captured reconciliation checks.
            projected = await self.get_reporting_status(status_request, context)
            if not isinstance(projected, dict) or "revision" not in projected:
                raise LedgerConflictError(
                    "REFERENCE_NOT_FOUND",
                    "no such revision is available",
                    field="reporting_revision_id",
                )
            store = self.production.store
            revision = await store.get_revision(
                account_id=caller.account_id, reporting_revision_id=revision_id
            )
            if revision is None:
                raise LedgerConflictError(
                    "REFERENCE_NOT_FOUND",
                    "no such revision is available",
                    field="reporting_revision_id",
                )
            # A retained revision this seller still owes but cannot serve is never
            # not-found, and never rows that fail the binding.
            require_readable_revision(revision)
            owed = revision
            pagination = request.get("pagination") or {}
            limit = pagination.get("max_results", 50)
            if type(limit) is not int or not 1 <= limit <= 100:
                raise LedgerConflictError("INVALID_REQUEST", "exact revision page size is invalid")
            binding_hash = hashlib.sha256(
                canonical_json_utf8_v1(
                    {
                        "account": caller.account_id,
                        "consumer": caller.consumer_id,
                        "revision": revision_id,
                        "digest": revision.revision_content_sha256,
                        "count": revision.row_count,
                        "ownership": 2,
                        "limit": limit,
                    }
                )
            ).hexdigest()
            token = pagination.get("cursor")
            offset = 0
            if token is not None:
                if not isinstance(token, str) or not token.startswith("rpr2.") or len(token) > 2048:
                    raise LedgerConflictError(
                        "INVALID_CURSOR", "exact revision cursor is unavailable"
                    )
                cursor = decode_cursor(token[5:])
                if cursor.get("ownership") != 2:
                    raise ADCPTaskError(
                        "get_media_buy_delivery",
                        [
                            {
                                "code": "INVALID_CHECKPOINT",
                                "message": "Restart revision pagination without the legacy cursor.",
                                "recovery": "correctable",
                            }
                        ],
                    )
                if (
                    set(cursor) != {"v", "h", "p", "ownership"}
                    or cursor["v"] != 2
                    or cursor["ownership"] != 2
                    or cursor["h"] != binding_hash
                    or type(cursor["p"]) is not int
                    or not 0 <= cursor["p"] <= revision.row_count
                ):
                    raise LedgerConflictError(
                        "INVALID_CURSOR", "exact revision cursor is unavailable"
                    )
                offset = cursor["p"]
            page = await store.read_revision_rows(
                account_id=caller.account_id,
                reporting_revision_id=revision_id,
                limit=limit,
                cursor=(
                    encode_cursor({"ownership": 2, "revision": revision_id, "offset": offset})
                    if offset
                    else None
                ),
            )
            check_revision_page(revision, page)
            if await self._authorize(request, context) != caller:
                raise ReportingReceiptError("UNAUTHORIZED")
            after = await store.get_revision(
                account_id=caller.account_id, reporting_revision_id=revision_id
            )
            if after != revision:
                raise LedgerConflictError(
                    "REFERENCE_NOT_FOUND",
                    "no such revision is available",
                    field="reporting_revision_id",
                )
            wire = projected["revision"]
            totals = (
                [r.to_wire() for r in revision.managed_control_totals]
                if revision.managed_control_totals is not None
                else [{"name": n, "value": v} for n, v in revision.control_totals]
            )
            position: dict[str, Any] = {"total_count": page.total_count, "has_more": page.has_more}
            if page.has_more:
                position["cursor"] = "rpr2." + encode_cursor(
                    {"v": 2, "ownership": 2, "h": binding_hash, "p": offset + len(page.rows)}
                )
            result = {
                "status": "completed",
                "reporting_period": {
                    "start": wire["period"]["start"],
                    "end": wire["period"]["end"],
                },
                "media_buy_deliveries": [],
                "reporting_revision": wire,
                "reporting_revision_binding": {
                    "reporting_revision_id": revision_id,
                    "row_count": revision.row_count,
                    "control_totals": totals,
                    "content_sha256": revision.revision_content_sha256,
                },
                "reporting_rows": list(page.rows),
                "pagination": position,
            }
            if "ext" in projected:
                result["ext"] = projected["ext"]
            return result
        except ADCPTaskError:
            raise
        except (ReportingReceiptError, LedgerConflictError) as error:
            code, message = error.code, str(error)
            field = getattr(error, "field", None)
        except (ReliableReportingConfigurationError, ReliableReportingUnavailableError):
            raise
        except Exception as error:
            if isinstance(error, ReportingRowStoreError) or (
                isinstance(error, ReportingNotificationError)
                and error.code == "reporting_revision_content_unavailable"
            ):
                # Operator codes never reach a buyer, so a buyer cannot probe whether an
                # object exists. Rows that are missing or fail their binding inside the
                # retention window are SERVICE_UNAVAILABLE, never not-found, and the
                # loss is recorded so status reads open REVISION_UNREADABLE.
                if owed is not None:
                    await record_unreadable_content(self.production.store, owed, error)
                code = "SERVICE_UNAVAILABLE"
                message = "reporting revision rows are temporarily unavailable"
            else:
                code, message = "REPORTING_CONTENT_UNAVAILABLE", "reporting content is unavailable"
        raise _task_error("get_media_buy_delivery", code, message, field=field)


def _application_method(task: str) -> Callable[..., Any]:
    async def delegated(
        self: ReportingProductionHandler, params: Any, context: ToolContext | None = None
    ) -> Any:
        return await self._delegate(task, params, context)

    delegated.__name__ = task
    return delegated


# Concrete SDK methods on the exact handler class, never an adopter subclass.
# The per-instance inventory admits only tools actually implemented by the
# delegate. Protected production methods are excluded from this fixed set.
for _task in _APPLICATION_TASKS:
    setattr(
        ReportingProductionHandler,
        _APPLICATION_METHODS.get(_task, _task),
        _application_method(_task),
    )
