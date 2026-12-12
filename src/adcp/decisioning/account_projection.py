"""Wire-emit projections for AdCP v3 :class:`Account` payloads.

This module ships two layers of projection:

1. **Pydantic-model helpers** — :func:`project_account_for_response`
   and :func:`project_business_entity_for_response` operate on the
   codegen'd wire :class:`adcp.types.Account` / :class:`BusinessEntity`
   models. Adopters that already hold a wire-shaped Pydantic model
   (e.g. echoing through a translator) call these to strip the
   write-only :attr:`BusinessEntity.bank` before serializing.

2. **Framework dataclass helpers** — :func:`to_wire_account`,
   :func:`to_wire_sync_accounts_row`, and
   :func:`to_wire_sync_governance_row` project the framework's
   internal :class:`adcp.decisioning.Account[TMeta]` /
   :class:`SyncAccountsResultRow` / :class:`SyncGovernanceResultRow`
   shapes to plain dicts ready for JSON serialization. These run on
   every emit path the framework controls; adopters typically don't
   call them directly.

The AdCP v3 spec marks write-only paths that the framework MUST
strip on every response:

* :attr:`BusinessEntity.bank` — bank coordinates flow buyer→seller in
  ``sync_accounts`` requests but MUST NOT appear in any response
  payload.
* :attr:`GovernanceAgent.authentication.credentials` — bearer
  credentials the seller persists for outbound ``check_governance``
  calls but MUST NOT echo to the buyer or land in the idempotency
  replay cache.
* :attr:`Account.destination_billing_entity` — the staged billing
  identity for an operator-domain handoff. The buyer sends it on a
  ``sync_accounts`` request; it MUST NOT appear in any account read
  model (``list_accounts`` rows, ``account_requests[]``,
  ``request_account``, ``sync_accounts`` results, embedded accounts).

The framework's own :class:`adcp.decisioning.Account` also carries two
framework-internal fields that are never wire fields:
``metadata`` (adopter state — upstream adapters, OAuth tokens, network
ids) and ``auth_info`` (the verified principal). :func:`to_wire_account`
omits them by construction; the scrubber drops them from every account
position (see :data:`_FRAMEWORK_INTERNAL_ACCOUNT_KEYS`) so a store that
returns plain dicts, or a handler that spreads the internal object, does
not serve them either.

The schemas describe both rules in docstrings; neither is structurally
enforced by Pydantic. The helpers here ARE the structural enforcement.
Defense-in-depth: even when an adopter returns a loosely-typed row
that smuggles a ``credentials`` field through ``cast`` / ``Any``, the
projection drops it.

Why a separate function instead of a Pydantic ``field_serializer``?
The framework's typed wire models are auto-generated from the spec
schema — patching them in-place would drift on every regen. Keeping
projection in adopter-callable / framework-internal helpers means the
wire shape stays exactly what the spec defines while the strips run
at the emit boundary.

Quickstart::

    from adcp.types import Account
    from adcp.decisioning import project_account_for_response

    # Adopter persists `account` with billing_entity.bank populated
    # for invoicing. On the response path:
    response_payload = project_account_for_response(account).model_dump(
        mode="json", exclude_none=True,
    )
    # `response_payload['billing_entity']` no longer carries 'bank'.
"""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any

from adcp.error_sanitization import sanitize_account_authorization, sanitize_error_details

if TYPE_CHECKING:
    from adcp.decisioning.types import (
        Account as DecisioningAccount,
    )
    from adcp.decisioning.types import (
        SyncAccountsResultRow,
        SyncGovernanceResultRow,
    )
    from adcp.types import Account, BusinessEntity


def project_account_for_response(account: Account) -> Account:
    """Return a copy of ``account`` safe to serialize on a response.

    Strips :attr:`Account.billing_entity.bank` — the AdCP v3 spec
    marks bank details as write-only. Adopters that persist the full
    :class:`BusinessEntity` (with bank populated for invoicing) MUST
    project through this helper before serializing on any response.
    Also clears :attr:`Account.destination_billing_entity`, a
    request-only staging field that MUST NOT appear in account read
    models, and drops the framework-internal ``metadata`` /
    ``auth_info`` keys when they ride the model as ``extra='allow'``
    extras (neither is a wire ``Account`` field).

    Returns an unchanged copy when neither field needs stripping —
    defensive copy via ``model_copy()`` so callers can mutate the
    returned object freely without touching the caller's input.

    The original ``account`` object is not modified.
    """
    update: dict[str, Any] = {}
    # **`destination_billing_entity` IS NOT A FIELD OF THIS MODEL AND CANNOT BE READ AS ONE.**
    # `core/account.json` states the property as `{"not": {}}` -- a node that admits no value
    # -- beside a root `not: {"required": ["destination_billing_entity"]}`, and its own
    # description says *"Request-only staging field. It MUST NOT appear in account read
    # models."* So the compiler omits it, `account.destination_billing_entity` raises
    # `AttributeError`, and the clause that used to clear it took 8 of this module's tests
    # with it. The field is emitted where the document does state it: `AccountsItem` at
    # `account/sync-accounts-request.json#/properties/accounts/items`, with its two branches.
    #
    # It is stripped as a KEY rather than read as an attribute, which holds under either
    # extra policy: with `ignore` the value never survives validation, and with `allow` it
    # lands in `__pydantic_extra__`, where this is the only thing that removes it.
    if account.billing_entity is not None and account.billing_entity.bank is not None:
        update["billing_entity"] = account.billing_entity.model_copy(update={"bank": None})
    projected = account.model_copy(update=update) if update else account.model_copy()
    extra = projected.__pydantic_extra__
    if extra and not _NEVER_ON_A_READ_MODEL.isdisjoint(extra):
        projected.__pydantic_extra__ = {
            k: v for k, v in extra.items() if k not in _NEVER_ON_A_READ_MODEL
        }
    return projected


def project_business_entity_for_response(entity: BusinessEntity) -> BusinessEntity:
    """Return a copy of ``entity`` with ``bank`` cleared.

    Same posture as :func:`project_account_for_response` but
    operating on a :class:`BusinessEntity` directly — useful for
    adopters serializing standalone billing-entity payloads (admin
    APIs, brand-rights flows) that don't go through the
    :class:`Account` envelope.

    The original ``entity`` is not modified.
    """
    if entity.bank is None:
        return entity.model_copy()
    return entity.model_copy(update={"bank": None})


# ---------------------------------------------------------------------------
# Framework-dataclass → wire-dict projections
# ---------------------------------------------------------------------------


def _project_billing_entity(entity: Any) -> dict[str, Any] | None:
    """Project a :class:`BusinessEntity` to a wire dict, stripping
    ``bank`` per the schema's write-only constraint.

    Returns ``None`` when the entity carries only ``bank`` (no other
    fields). The wire schema requires ``legal_name`` on every emitted
    entity; a bank-only input would project to an empty dict that
    fails downstream validation, so the caller skips emission entirely
    in that case.

    Accepts any object with ``model_dump`` (Pydantic) OR a plain dict
    so adopters returning either shape on
    :class:`SyncAccountsResultRow` work without coercion.
    """
    if entity is None:
        return None
    if hasattr(entity, "model_dump"):
        dumped = entity.model_dump(mode="json", exclude_none=True)
    elif isinstance(entity, dict):
        dumped = {k: v for k, v in entity.items() if v is not None}
    else:
        return None
    dumped.pop("bank", None)
    return dumped if dumped else None


def _project_governance_agent(agent: Any) -> dict[str, Any] | None:
    """Project one ``governance_agents[i]`` to a wire dict carrying
    only the buyer-visible fields.

    The wire schema for response payloads exposes ``url`` and
    ``categories`` only — :attr:`GovernanceAgent.authentication`
    (bearing the write-only credentials) is stripped.

    Defense-in-depth: even if an adopter returns a loosely-typed
    record with an ``authentication`` key (Python type hints aren't
    enforced at runtime), the projection drops it. Same posture as
    the JS-side ``projectGovernanceAgent``.

    Returns ``None`` for unknown shapes so callers can drop the entry
    rather than emit ``{}`` onto the wire (silent corruption).
    """
    if hasattr(agent, "model_dump"):
        dumped = agent.model_dump(mode="json", exclude_none=True)
    elif isinstance(agent, dict):
        dumped = {k: v for k, v in agent.items() if v is not None}
    else:
        return None
    out: dict[str, Any] = {}
    if "url" in dumped:
        out["url"] = dumped["url"]
    if "categories" in dumped and dumped["categories"] is not None:
        out["categories"] = dumped["categories"]
    return out if out else None


def _maybe_dump(value: Any) -> Any:
    """Dump a Pydantic model to JSON-mode dict; pass through dicts /
    primitives unchanged. Used by the wire-emit projections to handle
    adopters that return either typed Pydantic models or plain
    dicts."""
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", exclude_none=True)
    return value


def _project_account_authorization(value: Any) -> dict[str, Any] | None:
    """Project account authorization to its public metadata allowlist."""
    return sanitize_account_authorization(value)


def _enum_value(value: Any) -> Any:
    """Return ``value.value`` for Enum-like inputs, else the value
    unchanged. Used to project codegen'd enum types AND adopter-supplied
    string literals to the same wire string shape."""
    if hasattr(value, "value"):
        return value.value
    return value


def to_wire_account(account: DecisioningAccount[Any]) -> dict[str, Any]:
    """Project a framework :class:`Account[TMeta]` to the wire
    ``Account`` shape.

    Strips ``metadata`` and ``auth_info`` (framework-internal — never
    on the wire); renames ``id`` → ``account_id``; passes through
    wire-shaped optional fields. Strips ``billing_entity.bank``
    per the schema's write-only constraint.

    For ``governance_agents``, strips ``authentication`` from every
    element (defense-in-depth — TypeScript erasure means Python type
    hints can't enforce credentials-out at runtime, so the projection
    is explicit at every emit boundary).

    Used by the framework when emitting any response that surfaces an
    :class:`Account`. Adopters never call this directly — they return
    :class:`Account[TMeta]` from :meth:`AccountStore.resolve` /
    :meth:`AccountStore.list` and the framework projects.
    """
    wire: dict[str, Any] = {
        "account_id": account.id,
        "name": account.name,
        "status": account.status,
    }
    projected_entity = _project_billing_entity(account.billing_entity)
    if projected_entity is not None:
        wire["billing_entity"] = projected_entity
    if account.setup is not None:
        wire["setup"] = _maybe_dump(account.setup)
    if account.governance_agents is not None:
        projected_agents = [
            p
            for p in (_project_governance_agent(a) for a in account.governance_agents)
            if p is not None
        ]
        wire["governance_agents"] = projected_agents
    if account.account_scope is not None:
        scope = account.account_scope
        wire["account_scope"] = _enum_value(scope)
    if account.payment_terms is not None:
        terms = account.payment_terms
        wire["payment_terms"] = _enum_value(terms)
    if account.credit_limit is not None:
        wire["credit_limit"] = _maybe_dump(account.credit_limit)
    if account.rate_card is not None:
        wire["rate_card"] = account.rate_card
    if account.reporting_bucket is not None:
        wire["reporting_bucket"] = _maybe_dump(account.reporting_bucket)
    if account.authorization is not None:
        authorization = _project_account_authorization(account.authorization)
        if authorization is not None:
            wire["authorization"] = authorization
    if account.timezone is not None:
        wire["timezone"] = account.timezone
    if account.operator is not None:
        wire["operator"] = account.operator
    revision = getattr(account, "revision", None)
    if revision is not None:
        wire["revision"] = revision
    return wire


def to_wire_sync_accounts_row(row: SyncAccountsResultRow) -> dict[str, Any]:
    """Project a :class:`SyncAccountsResultRow` to the wire shape
    returned by ``sync_accounts``.

    Applies the same ``billing_entity.bank`` strip as
    :func:`to_wire_account` — the wire schema marks bank coordinates
    write-only on EVERY response, not just ``list_accounts``.
    Adopters returning a row that spreads a DB record carrying
    ``bank`` (e.g., ``{**db.findByBrand(r.brand), 'action':
    'updated'}``) have it stripped before emit.

    Used by the framework when emitting ``sync_accounts`` responses.
    Adopters never call this directly — they return
    ``list[SyncAccountsResultRow]`` from
    :meth:`AccountStore.upsert` and the framework projects.
    """
    action = row.action
    status = row.status
    wire: dict[str, Any] = {
        "brand": _maybe_dump(row.brand),
        "operator": row.operator,
        "action": _enum_value(action),
        "status": _enum_value(status),
    }
    if row.account_id is not None:
        wire["account_id"] = row.account_id
    if row.name is not None:
        wire["name"] = row.name
    if row.billing is not None:
        wire["billing"] = row.billing
    projected_entity = _project_billing_entity(row.billing_entity)
    if projected_entity is not None:
        wire["billing_entity"] = projected_entity
    if row.account_scope is not None:
        scope = row.account_scope
        wire["account_scope"] = _enum_value(scope)
    if row.setup is not None:
        wire["setup"] = _maybe_dump(row.setup)
    if row.rate_card is not None:
        wire["rate_card"] = row.rate_card
    if row.payment_terms is not None:
        terms = row.payment_terms
        wire["payment_terms"] = _enum_value(terms)
    if row.credit_limit is not None:
        wire["credit_limit"] = _maybe_dump(row.credit_limit)
    if row.errors is not None:
        wire["errors"] = list(row.errors)
    if row.warnings is not None:
        wire["warnings"] = list(row.warnings)
    if row.sandbox is not None:
        wire["sandbox"] = row.sandbox
    return wire


def to_wire_sync_governance_row(row: SyncGovernanceResultRow) -> dict[str, Any]:
    """Project a :class:`SyncGovernanceResultRow` to the wire shape
    returned by ``sync_governance``.

    Critically: each ``governance_agents[i]`` is reduced to
    ``{url, categories?}`` only — the spec marks
    ``authentication.credentials`` write-only (the buyer sends the
    bearer; the seller persists it for outbound ``check_governance``
    calls but MUST NOT echo it back). The natural ``{**entry_agent}``
    echo idiom would compile silently against a loose return type
    and ship credentials over the wire AND into the idempotency
    replay cache, arming the buyer (and any subsequent caller hitting
    the same key) to impersonate the seller against the governance
    agent.

    Defense-in-depth: this dispatcher-level strip runs even when an
    adopter returns a loosely-typed row that spreads the input
    governance-agent record verbatim. Same posture as the JS-side
    ``toWireSyncGovernanceRow``.
    """
    wire: dict[str, Any] = {
        "account": _maybe_dump(row.account),
        "status": _enum_value(row.status),
    }
    if row.governance_agents is not None:
        wire["governance_agents"] = [
            p
            for p in (_project_governance_agent(a) for a in row.governance_agents)
            if p is not None
        ]
    if row.errors is not None:
        wire["errors"] = list(row.errors)
    return wire


# ---------------------------------------------------------------------------
# Defense-in-depth scrubber — runs at every wire-emit boundary
# ---------------------------------------------------------------------------


#: Methods whose response payload may carry credential-shaped fields.
#: The dispatcher gates the recursive scrubber on this set so unrelated
#: tools (``get_products``, ``get_signals``) skip the walk entirely —
#: the scrubber is O(n) in result size and not free for large catalogs.
#:
#: This set is intentionally broad: any tool whose response surfaces
#: an ``Account`` envelope (``billing_entity``, ``governance_agents``)
#: or a joined record carrying those keys belongs here.
CREDENTIAL_BEARING_METHODS: frozenset[str] = frozenset(
    {
        "list_accounts",
        "request_account",
        "sync_accounts",
        "sync_governance",
        "create_media_buy",
        "update_media_buy",
        "get_media_buys",
        "sync_creatives",
        "list_creatives",
    }
)


#: Fields of the framework's internal :class:`adcp.decisioning.Account`
#: that are never wire fields: ``metadata`` (adopter state, which can hold
#: upstream adapters and OAuth tokens) and ``auth_info`` (the verified
#: principal). :func:`to_wire_account` omits them; the scrubber drops them
#: from account positions only (an ``account`` object, an ``accounts[]``
#: row), because ``metadata`` IS a wire field elsewhere on scrubbed
#: responses (``list_creatives`` ``creatives[].pricing_options[].metadata``).
#: No AdCP ``Account``, account-with-authorization, ``sync_accounts`` or
#: ``sync_governance`` row schema defines either key.
_FRAMEWORK_INTERNAL_ACCOUNT_KEYS: frozenset[str] = frozenset({"metadata", "auth_info"})

#: Every key :func:`project_account_for_response` removes from an account's extras, whatever
#: carried it there. The two framework-internal keys ride the model as extras and are no wire
#: field of an ``Account``; ``destination_billing_entity`` is a wire field of the REQUEST
#: models and one `core/account.json` forbids on a read model in two keywords at once.
_NEVER_ON_A_READ_MODEL: frozenset[str] = _FRAMEWORK_INTERNAL_ACCOUNT_KEYS | {
    "destination_billing_entity"
}


def _drop_framework_internal_account_keys(value: Any) -> Any:
    """Drop :data:`_FRAMEWORK_INTERNAL_ACCOUNT_KEYS` from an account-position dict."""
    if isinstance(value, dict) and not _FRAMEWORK_INTERNAL_ACCOUNT_KEYS.isdisjoint(value):
        return {k: v for k, v in value.items() if k not in _FRAMEWORK_INTERNAL_ACCOUNT_KEYS}
    return value


def _scrub_dict(value: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of ``value`` with credential-shaped fields stripped.

    Strips:

    * ``governance_agents[i].authentication`` — write-only credential.
    * ``billing_entity.bank`` — write-only bank coordinates.
    * ``notification_configs[i].authentication.credentials`` — legacy
      webhook bearer/HMAC secret.
    * ``destination_billing_entity`` — request-only handoff staging
      field; dropped wholesale (non-bank fields included) because it
      MUST NOT appear in any account read model.
    * ``metadata`` / ``auth_info`` on an ``account`` object or an
      ``accounts[]`` row — framework-internal :class:`Account` fields
      (:data:`_FRAMEWORK_INTERNAL_ACCOUNT_KEYS`), never wire fields.
      Positional, not by bare name: ``metadata`` is a wire field
      elsewhere.

    Walks recursively into nested dicts and lists. Returns a NEW dict —
    the input is not mutated, so callers (idempotency replay cache,
    middleware) can rely on input stability.
    """
    out: dict[str, Any] = {}
    for key, sub in value.items():
        if key == "destination_billing_entity":
            continue
        if key == "governance_agents" and isinstance(sub, list):
            out[key] = [
                (
                    _scrub_governance_agent_dict(_scrub_value(a))
                    if isinstance(_scrub_value(a), dict)
                    else _scrub_value(a)
                )
                for a in sub
            ]
        elif key == "notification_configs" and isinstance(sub, list):
            out[key] = [
                (
                    _scrub_notification_config_dict(_scrub_value(config))
                    if isinstance(_scrub_value(config), dict)
                    else _scrub_value(config)
                )
                for config in sub
            ]
        elif key in {"billing_entity", "invoice_recipient"}:
            projected = _scrub_value(sub)
            if isinstance(projected, dict):
                out[key] = {k: v for k, v in projected.items() if k != "bank"}
            else:
                out[key] = projected
        elif key == "authorization":
            authorization = _project_account_authorization(sub)
            if authorization is not None:
                out[key] = authorization
        elif key == "errors" and isinstance(sub, list):
            normalized_errors = [_scrub_value(error) for error in sub]
            out[key] = [
                _scrub_error_dict(error) if isinstance(error, dict) else error
                for error in normalized_errors
            ]
        elif key == "account":
            out[key] = _drop_framework_internal_account_keys(_scrub_value(sub))
        elif key == "accounts" and isinstance(sub, list):
            out[key] = [_drop_framework_internal_account_keys(_scrub_value(a)) for a in sub]
        elif key == "adcp_error":
            normalized_error = _scrub_value(sub)
            out[key] = (
                _scrub_error_dict(normalized_error)
                if isinstance(normalized_error, dict)
                else normalized_error
            )
        else:
            out[key] = _scrub_value(sub)
    return out


def _scrub_notification_config_dict(config: dict[str, Any]) -> dict[str, Any]:
    """Strip legacy webhook credentials while preserving the auth scheme."""
    out = {key: _scrub_value(value) for key, value in config.items()}
    authentication = out.get("authentication")
    if isinstance(authentication, dict):
        out["authentication"] = {
            key: value for key, value in authentication.items() if key != "credentials"
        }
    return out


def _scrub_error_dict(error: dict[str, Any]) -> dict[str, Any]:
    """Strip private fields from code-specific error details."""
    out = {k: _scrub_value(v) for k, v in error.items() if k != "details"}
    code = error.get("code")
    details = error.get("details")
    if isinstance(code, str) and details:
        sanitized = sanitize_error_details(code, details)
        if sanitized:
            out["details"] = sanitized
    return out


def _scrub_governance_agent_dict(agent: dict[str, Any]) -> dict[str, Any]:
    """Strip ``authentication`` from a governance-agent dict and recurse
    into the remaining fields."""
    return {k: _scrub_value(v) for k, v in agent.items() if k != "authentication"}


def _scrub_value(value: Any) -> Any:
    """Recurse into dicts / lists; return primitives unchanged."""
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    if isinstance(value, dict):
        return _scrub_dict(value)
    if isinstance(value, list):
        return [_scrub_value(v) for v in value]
    return value


def strip_credentials_from_wire_result(method_name: str, result: Any) -> Any:
    """Strip write-only credential fields from a wire-shape result.

    Defense-in-depth boundary called by the dispatcher on every
    response that may surface an :class:`Account` envelope. Removes
    ``governance_agents[i].authentication``, ``billing_entity.bank``,
    the request-only ``destination_billing_entity`` and the
    framework-internal account ``metadata`` / ``auth_info`` recursively — the
    same fields the typed projections
    (:func:`to_wire_account`, :func:`to_wire_sync_governance_row`)
    strip when the adopter returns the framework's typed dataclasses.

    Adopters returning a loose dict (or a Pydantic model with
    ``extra='allow'``) bypass the typed projections; this scrubber
    catches them. Adopters returning the typed dataclasses get
    double-stripped — the second pass is a no-op since the typed
    projections already removed the fields.

    Method gate: the scrubber is O(n) in result size; we only run it
    on methods in :data:`CREDENTIAL_BEARING_METHODS`. Non-account
    methods (``get_products``, ``get_signals``, ``activate_signal``)
    skip the walk entirely and pass through unchanged.

    The input is not mutated — returns a new value.
    """
    if method_name not in CREDENTIAL_BEARING_METHODS:
        return result
    if isinstance(result, dict):
        scrubbed = _scrub_dict(result)
        # Canonical response builders retain exact legacy routes only in
        # private same-process sidecars. Preserve that private state while
        # still returning a non-mutating credential-scrubbed mapping; dropping
        # it here would force the later wire boundary to reverse-guess.
        if getattr(result, "_canonical_sources", None):
            preserved = copy.copy(result)
            preserved.clear()
            preserved.update(scrubbed)
            return preserved
        return scrubbed
    if isinstance(result, list):
        return [_scrub_value(v) for v in result]
    if hasattr(result, "model_dump"):
        # Preserve the concrete response model: handler callers rely on
        # typed attributes (including nested package/creative models) even
        # though credential-bearing values still need a defensive scrub
        # before persistence/webhook emission. Update only top-level fields
        # whose serialized value actually changed: replacing every field with
        # its dumped form loses nested model identity, while revalidating the
        # whole response can normalize buyer-supplied lexical values (such as
        # adding a trailing slash to an agent URL).
        dumped = result.model_dump(mode="python")
        scrubbed = _scrub_dict(dumped)
        updates = {key: value for key, value in scrubbed.items() if value != dumped.get(key)}
        model_copy = getattr(result, "model_copy", None)
        if callable(model_copy):
            return model_copy(update=updates)
        return scrubbed
    return result


__all__ = [
    "CREDENTIAL_BEARING_METHODS",
    "project_account_for_response",
    "project_business_entity_for_response",
    "strip_credentials_from_wire_result",
    "to_wire_account",
    "to_wire_sync_accounts_row",
    "to_wire_sync_governance_row",
]
