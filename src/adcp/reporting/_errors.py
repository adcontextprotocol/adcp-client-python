"""One buyer error policy for installed Core and managed reporting routes."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from typing import Literal, TypeVar

from adcp.exceptions import ADCPTaskError
from adcp.reporting.ledger.row_storage_errors import ReportingRowStoreError
from adcp.reporting.ledger.store import LedgerConflictError
from adcp.reporting.service_lifecycle import ReliableReportingUnavailableError
from adcp.server.helpers import STANDARD_ERROR_CODES, adcp_error
from adcp.types import Error

_T = TypeVar("_T")

# Reporting extensions have local meanings. Normative SDK codes always take
# precedence; unlisted extension/invariant failures retain terminal recovery.
# Transient covers seller-side state the seller still owes the buyer: a pending
# status lifecycle, and retained history that is not yet materialized or awaits
# repair. The buyer's request is valid and an identical retry succeeds once the
# seller catches up, as for unreadable revision rows (SERVICE_UNAVAILABLE).
_REPORTING_CORRECTABLE = frozenset(
    {
        "CURSOR_REVISION_MISMATCH",
        "CURSOR_SNAPSHOT_MISMATCH",
        "INVALID_CHECKPOINT",
        "INVALID_CURSOR",
        "INVALID_PAGE_SIZE",
        "INVALID_PERIOD",
        "INVALID_STATUS_PERIOD",
        "INVALID_STATUS_TIME",
        "INVALID_VIEW",
        "MISSING_REVISION_ID",
        "EMPTY_BATCH",
        "UNKNOWN_CONFIGURATION_GENERATION",
        "CONFIGURATION_GENERATION_IMMUTABLE",
        "CONFIGURATION_GENERATION_MISMATCH",
        "REPORT_DEFINITION_MISMATCH",
        "OBLIGATION_IDENTITY_MISMATCH",
        "SELLER_SNAPSHOT_EVIDENCE_INCOMPLETE",
        "STATUS_NOT_DUE",
        "STATUS_SUPERSEDES_REQUIRED",
        "STATUS_SUPERSEDES_STALE",
        "REVISION_NOT_CURRENTLY_REQUIRED",
        "REPORTING_FEED_VERSION_MISMATCH",
    }
)
_REPORTING_TRANSIENT = frozenset(
    {
        "REPORTING_CONFIGURATION_UNAVAILABLE",
        "REPORTING_STATUS_UNAVAILABLE",
        "REPORTING_CONTENT_UNAVAILABLE",
        "REPORTING_FEED_STORAGE_UNAVAILABLE",
        "RECEIPT_STORAGE_UNAVAILABLE",
        "STATUS_PROJECTION_UNAVAILABLE",
        "HISTORY_UNAVAILABLE",
    }
)


#: Seller configuration codes from the spec's ``error-codes.json`` (adcp#8616).
#: Each is correctable by the seller, and its message names the key or command.
SELLER_CONFIGURATION_CODES = frozenset(
    {
        "REPORTING_STORAGE_NOT_DURABLE",
        "REPORTING_SCHEMA_BEHIND",
        "SUBSCRIPTIONS_REQUIRE_STANDARD_DIMENSIONS",
        "SUBSCRIPTIONS_REQUIRE_ACCOUNT_ID_KEY",
        "SUBSCRIPTION_ROSTER_UNAVAILABLE",
    }
)


class AccountCheckUnavailableError(Exception):
    pass


class ReliableReportingConfigurationError(ValueError):
    """A composition failure, missing caller, or invalid buyer configuration.

    Composition failures default to terminal INTERNAL_ERROR. Only explicit
    request-time failures may ask the buyer to correct authentication/input.

    ``code`` is set for the seller configuration codes of the cross-SDK
    vocabulary (``REPORTING_STORAGE_NOT_DURABLE``, ``REPORTING_SCHEMA_BEHIND``,
    ``SUBSCRIPTIONS_REQUIRE_STANDARD_DIMENSIONS``,
    ``SUBSCRIPTIONS_REQUIRE_ACCOUNT_ID_KEY``, ``SUBSCRIPTION_ROSTER_UNAVAILABLE``);
    those carry ``recovery="correctable"`` and a message whose last sentence is
    the fix; ``config_field`` names the configuration key to change, and
    ``context`` carries the code's ``error-codes.json`` context (for
    ``SUBSCRIPTIONS_REQUIRE_ACCOUNT_ID_KEY``, ``offering_id`` and ``missing``).
    ``dispatched`` is always ``None``: a configuration check sends nothing.
    """

    dispatched = None

    def __init__(
        self,
        message: str,
        *,
        kind: Literal["misconfiguration", "auth_required", "invalid_request"] = "misconfiguration",
        code: str | None = None,
        config_field: str | None = None,
        context: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        if code is not None and code not in SELLER_CONFIGURATION_CODES:
            raise ValueError(f"unknown seller configuration code {code!r}")
        self.kind = kind
        self.code = code
        #: The configuration key to change (the TypeScript SDK's ``configField``).
        self.config_field = config_field
        #: The code's ``error-codes.json`` context, when it defines one.
        self.context: dict[str, str] = dict(context or {})
        self.recovery: Literal["correctable", "terminal"] | None = (
            "correctable" if code is not None else None
        )


def reporting_error(
    code: str,
    message: str,
    *,
    field: str | None = None,
    details: Mapping[str, str | int | float | bool | None] | None = None,
) -> Error:
    """Preserve the domain code and use the SDK's normative recovery defaults."""
    if code == "REVISION_NOT_FOUND":
        # A store-internal code for an unknown or retired revision. The protocol's
        # nondisclosing answer is the standard reference error, naming the
        # reporting_revision_id it could not resolve (AdCP 3.3).
        code = "REFERENCE_NOT_FOUND"
        message = "Reporting revision not found"
        field = "reporting_revision_id"
    elif code == "LOOKUP_UNAVAILABLE":
        # A buyer-supplied reporting reference that does not resolve for this
        # caller. Typed parameters without a dedicated code use the standard,
        # nondisclosing reference error with a generic message.
        code = "REFERENCE_NOT_FOUND"
        message = "Reporting reference not found"
    recovery = None
    if code not in STANDARD_ERROR_CODES:
        if code in _REPORTING_CORRECTABLE:
            recovery = "correctable"
        elif code in _REPORTING_TRANSIENT:
            recovery = "transient"
    return Error.model_validate(
        adcp_error(
            code,
            message,
            recovery=recovery,
            field=field,
            details=dict(details) if details is not None else None,
        )["errors"][0]
    )


def with_reporting_recovery(error: Error) -> Error:
    return Error.model_validate(
        {
            **error.model_dump(exclude_none=True),
            "recovery": reporting_error(error.code, error.message).recovery,
        }
    )


async def installed_reporting_call(
    task: str, call: Callable[[], Awaitable[_T]], *, decisioning: bool = False
) -> _T:
    """Translate at admission, including lifecycle refusals before handler entry."""
    from adcp.reporting.receipts.errors import ReportingReceiptError

    try:
        return await call()
    except ReliableReportingUnavailableError as error:
        wire = reporting_error(
            "SERVICE_UNAVAILABLE", "Reporting service is temporarily unavailable"
        )
        cause: Exception = error
    except ReportingRowStoreError as error:
        # Rows missing or failing their binding inside the retention window: the
        # seller still owes them, so never not-found and never unverified rows.
        wire = reporting_error(
            "SERVICE_UNAVAILABLE", "Reporting revision rows are temporarily unavailable"
        )
        cause = error
    except LedgerConflictError as error:
        wire = reporting_error(
            error.code,
            str(error),
            field=getattr(error, "field", None),
            details=getattr(error, "details", None),
        )
        cause = error
    except ReportingReceiptError as error:
        wire = reporting_error(error.code, str(error))
        cause = error
    except ReliableReportingConfigurationError as error:
        code, message = {
            "misconfiguration": ("INTERNAL_ERROR", "Reporting service configuration failed"),
            "auth_required": ("AUTH_REQUIRED", "Authenticated reporting caller is required"),
            "invalid_request": ("INVALID_REQUEST", str(error)),
        }[error.kind]
        wire = reporting_error(code, message)
        cause = error
    except ADCPTaskError as error:
        # Existing production routes already redact ACL/storage errors. Apply
        # the same code policy without dropping their structured metadata.
        errors = [
            with_reporting_recovery(item) if isinstance(item, Error) else item
            for item in error.errors
        ]
        if not decisioning:
            raise ADCPTaskError(operation=task, errors=errors) from error
        wire = errors[0]
        if isinstance(wire, Mapping):
            wire = Error.model_validate(wire)
        if wire.recovery is None:
            wire = reporting_error(wire.code, wire.message, field=wire.field, details=wire.details)
        cause = error
    if decisioning:
        from adcp.decisioning import AdcpError

        assert wire.recovery is not None
        raise AdcpError(
            wire.code,
            message=wire.message,
            recovery=wire.recovery.value,
            field=wire.field,
            details=dict(wire.details) if wire.details else None,
        ) from cause
    raise ADCPTaskError(operation=task, errors=[wire]) from cause
