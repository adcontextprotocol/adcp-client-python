"""extend_hold in refine_proposals: preflight, verification, seller batch (#1904).

AdCP 3.3 (experimental ``media_buy.hold_extension``):

- ``media-buy/proposal-refinement.json``: extend_hold MUST target a committed,
  unexpired proposal that holds inventory, carries no revision fields, and
  creates a committed successor with the same terms and a later expires_at,
  with the source's hold_policy and hold_placed_at carried forward.
- ``media-buy/refine-proposals-request.json``: a batch containing extend_hold
  contains only extend_hold entries and is atomic.
- ``media-buy/refine-proposals-response.json``: outcome ``finalized`` reports
  a successful extend_hold.
- ``enums/proposal-refinement-reason.json``: ``hold_unavailable`` and
  ``batch_aborted`` apply to extend_hold.
- ``get_adcp_capabilities`` ``media_buy.proposal_refinement.hold_extension``
  gates the action; buyers MUST NOT send it unless it is true.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

import pytest

from adcp.decisioning import (
    AdcpError,
    DecisioningCapabilities,
    DecisioningPlatform,
    InMemoryTaskRegistry,
    SingletonAccounts,
    execute_refinement_batch,
    preflight_refinement_batch_or_raise,
    validate_extend_hold_source_states_or_raise,
)
from adcp.decisioning.capabilities import MediaBuy
from adcp.decisioning.handler import PlatformHandler
from adcp.decisioning.proposal_store import ProposalState
from adcp.negotiation import (
    compute_terms_digest,
    preflight_refine_proposals,
    verify_refine_proposals_response,
)
from adcp.server import ToolContext
from adcp.types import RefineProposalsRequest

NOW = datetime(2026, 9, 1, tzinfo=timezone.utc)
CAPABILITY = {"supported_dimensions": [], "hold_extension": True}
POLICY = {"available": True, "extendable": True, "max_total_duration": "P10D"}


def _terms(amount: float = 100) -> dict[str, Any]:
    return {
        "brand": {"domain": "buyer.example"},
        "purchases": [
            {
                "product_id": "p1",
                "pricing_option_id": "po-1",
                "impressions": 20_000,
                "pricing": {
                    "pricing_option_id": "po-1",
                    "pricing_model": "cpm",
                    "currency": "USD",
                    "fixed_price": 5,
                },
            }
        ],
        "total_budget": {"amount": amount, "currency": "USD"},
        "start_time": "2026-10-01T00:00:00Z",
        "end_time": "2026-10-31T00:00:00Z",
    }


def _committed(
    proposal_id: str,
    *,
    expires_at: str,
    parent: str | None = None,
    policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    terms = _terms()
    proposal: dict[str, Any] = {
        "proposal_id": proposal_id,
        "proposal_kind": "new_media_buy",
        "proposal_status": "committed",
        "name": "October plan",
        "expires_at": expires_at,
        "commercial_terms": terms,
        "terms_digest": compute_terms_digest(terms),
    }
    if parent is not None:
        proposal["parent_proposal_id"] = parent
    if policy is not None:
        proposal["hold_policy"] = deepcopy(policy)
        proposal["hold_placed_at"] = "2026-08-30T00:00:00Z"
    return proposal


def _source(proposal_id: str = "held-1", **kwargs: Any) -> dict[str, Any]:
    return _committed(proposal_id, expires_at="2026-09-03T00:00:00Z", **kwargs)


def _successor(source_id: str = "held-1", **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("expires_at", "2026-09-06T00:00:00Z")
    return _committed(f"extended-{source_id}", parent=source_id, **kwargs)


def _request(*actions: str) -> dict[str, Any]:
    return {
        "idempotency_key": "extend-hold-request-0001",
        "refinements": [
            {"proposal_id": f"held-{index}", "action": action}
            for index, action in enumerate(actions or ("extend_hold",), start=1)
        ],
    }


def _response(*proposals: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "completed",
        "results": [
            {
                "source_proposal_id": proposal["parent_proposal_id"],
                "outcome": "finalized",
                "proposal": proposal,
            }
            for proposal in proposals
        ],
        "products": [],
    }


def _codes(result: Any) -> set[str]:
    return {issue.code for issue in result.issues}


# --- Buyer preflight --------------------------------------------------------


@pytest.mark.parametrize("capability", [CAPABILITY, None])
def test_preflight_accepts_an_extend_hold_batch(capability: dict[str, Any] | None) -> None:
    result = preflight_refine_proposals(_request("extend_hold", "extend_hold"), capability)
    assert result.valid, result.issues


@pytest.mark.parametrize(
    "capability",
    [{"supported_dimensions": []}, {"supported_dimensions": [], "hold_extension": False}],
)
def test_preflight_gates_extend_hold_on_the_declared_capability(
    capability: dict[str, Any],
) -> None:
    result = preflight_refine_proposals(_request(), capability)
    assert [(issue.code, issue.pointer) for issue in result.issues] == [
        ("unsupported_action", "/refinements/0/action")
    ]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("ask", "Please hold longer."),
        ("change_kind", "cancellation"),
        ("constraints", {"total_budget": {"max": 50, "currency": "USD"}}),
        ("alternatives", {"count": 2}),
    ],
)
def test_preflight_forbids_revision_fields_on_extend_hold(field: str, value: Any) -> None:
    request = _request()
    request["refinements"][0][field] = value
    issues = preflight_refine_proposals(request, None).issues
    assert ("invalid_request_schema", f"/refinements/0/{field}") in {
        (issue.code, issue.pointer) for issue in issues
    }


@pytest.mark.parametrize(
    ("actions", "expected"),
    [
        (("extend_hold", "revise"), {"mixed_extend_hold_batch"}),
        (("extend_hold", "finalize"), {"mixed_extend_hold_batch", "mixed_finalize_batch"}),
    ],
)
def test_preflight_refuses_a_mixed_extend_hold_batch(
    actions: tuple[str, ...], expected: set[str]
) -> None:
    request = _request(*actions)
    for refinement in request["refinements"]:
        if refinement["action"] == "revise":
            refinement["ask"] = "Please revise."
    assert expected <= _codes(preflight_refine_proposals(request, None))


# --- Buyer verification -----------------------------------------------------


def _verify(
    response: dict[str, Any],
    sources: dict[str, Any],
    request: dict[str, Any] | None = None,
) -> Any:
    return verify_refine_proposals_response(
        request or _request(),
        response,
        proposal_refinement=CAPABILITY,
        source_proposals=sources,
        now=NOW,
    )


def test_successful_extension_verifies_against_a_committed_source() -> None:
    result = _verify(_response(_successor()), {"held-1": _source()})
    assert result.valid, result.issues


def test_successful_extension_within_the_declared_hold_policy() -> None:
    result = _verify(_response(_successor(policy=POLICY)), {"held-1": _source(policy=POLICY)})
    assert result.valid, result.issues


def test_extension_requires_a_committed_source() -> None:
    draft = _source()
    draft["proposal_status"] = "draft"
    del draft["expires_at"]
    assert "source_proposal_state" in _codes(_verify(_response(_successor()), {"held-1": draft}))


def test_extension_requires_the_source_proposal() -> None:
    assert "source_proposal_required" in _codes(_verify(_response(_successor()), {}))


@pytest.mark.parametrize("expires_at", ["2026-09-03T00:00:00Z", "2026-09-02T00:00:00Z"])
def test_extension_requires_a_later_expires_at(expires_at: str) -> None:
    result = _verify(_response(_successor(expires_at=expires_at)), {"held-1": _source()})
    assert "hold_not_extended" in _codes(result)


def test_extension_must_not_change_terms() -> None:
    successor = _successor()
    successor["commercial_terms"] = _terms(amount=120)
    successor["terms_digest"] = compute_terms_digest(successor["commercial_terms"])
    result = _verify(_response(successor), {"held-1": _source()})
    assert "extend_hold_terms_changed" in _codes(result)


def test_extension_lineage_names_the_source() -> None:
    successor = _successor()
    successor["parent_proposal_id"] = "other"
    response = _response(successor)
    response["results"][0]["source_proposal_id"] = "held-1"
    assert "lineage" in _codes(_verify(response, {"held-1": _source()}))


@pytest.mark.parametrize(
    ("source_policy", "successor_update", "code"),
    [
        ({**POLICY, "extendable": False}, {}, "hold_not_extendable"),
        (
            {"available": True, "max_duration": "P3D"},
            {},
            "hold_not_extendable",
        ),
        (POLICY, {"hold_policy": {**POLICY, "max_total_duration": "P20D"}}, "hold_policy_changed"),
        (POLICY, {"hold_placed_at": "2026-09-01T00:00:00Z"}, "hold_placed_at_changed"),
        (POLICY, {"expires_at": "2026-09-10T00:00:01Z"}, "hold_policy_exceeded"),
    ],
)
def test_extension_stays_within_the_declared_hold_policy(
    source_policy: dict[str, Any], successor_update: dict[str, Any], code: str
) -> None:
    successor = _successor(policy=source_policy)
    successor.update(successor_update)
    result = _verify(_response(successor), {"held-1": _source(policy=source_policy)})
    assert code in _codes(result)


def test_extension_up_to_the_max_total_duration_is_valid() -> None:
    """hold_placed_at 2026-08-30 plus P10D is 2026-09-09T00:00:00Z, inclusive."""
    successor = _successor(policy=POLICY, expires_at="2026-09-09T00:00:00Z")
    result = _verify(_response(successor), {"held-1": _source(policy=POLICY)})
    assert result.valid, result.issues
    late = _successor(policy=POLICY, expires_at="2026-09-09T00:00:01Z")
    late_result = _verify(_response(late), {"held-1": _source(policy=POLICY)})
    assert "hold_policy_exceeded" in _codes(late_result)


def test_extension_cannot_report_a_revision() -> None:
    response = _response(_successor())
    response["results"][0]["outcome"] = "revised"
    assert "action_outcome_mismatch" in _codes(_verify(response, {"held-1": _source()}))


def test_declined_extension_and_aborted_sibling_are_valid() -> None:
    response = {
        "status": "completed",
        "results": [
            {
                "source_proposal_id": "held-1",
                "outcome": "unable",
                "reason_code": "hold_unavailable",
                "reason": "The hold cannot be extended past its policy limit.",
            },
            {
                "source_proposal_id": "held-2",
                "outcome": "unable",
                "reason_code": "batch_aborted",
                "reason": "A sibling extension failed.",
            },
        ],
        "products": [],
    }
    result = _verify(response, {}, _request("extend_hold", "extend_hold"))
    assert result.valid, result.issues


def test_hold_reasons_stay_invalid_for_revise() -> None:
    request = _request("revise")
    request["refinements"][0]["ask"] = "Please revise."
    response = {
        "status": "completed",
        "results": [
            {
                "source_proposal_id": "held-1",
                "outcome": "unable",
                "reason_code": "hold_unavailable",
                "reason": "no",
            }
        ],
        "products": [],
    }
    assert "reason_mismatch" in _codes(_verify(response, {}, request))


def test_finalize_still_requires_a_draft_source() -> None:
    request = _request("finalize")
    successor = _successor()
    assert "source_proposal_state" in _codes(
        _verify(_response(successor), {"held-1": _source()}, request)
    )


# --- Seller -----------------------------------------------------------------


def test_seller_preflight_refuses_extend_hold_without_its_capability() -> None:
    for capability in (None, {"supported_dimensions": []}):
        with pytest.raises(AdcpError) as exc_info:
            preflight_refinement_batch_or_raise(_request(), capability)
        assert exc_info.value.code == "VALIDATION_ERROR"
        assert exc_info.value.details["issues"][0]["code"] == "unsupported_action"
    preflight_refinement_batch_or_raise(_request(), CAPABILITY)


def _transaction(events: list[str]) -> Any:
    @asynccontextmanager
    async def transaction(_request: Any, _context: Any) -> Any:
        events.append("begin")
        try:
            yield
        except Exception:
            events.append("rollback")
            raise
        else:
            events.append("commit")

    return transaction


@pytest.mark.asyncio
async def test_extend_hold_batch_requires_an_atomic_transaction() -> None:
    called = False

    async def process(_refinement: Any, _context: Any) -> dict[str, Any]:
        nonlocal called
        called = True
        return {"outcome": "finalized", "proposal": _successor()}

    with pytest.raises(AdcpError, match="extend_hold requires an atomic") as exc_info:
        await execute_refinement_batch(
            _request(), CAPABILITY, process, source_proposals={"held-1": _source()}, now=NOW
        )
    assert exc_info.value.code == "UNSUPPORTED_FEATURE"
    assert not called


@pytest.mark.asyncio
async def test_extend_hold_batch_commits_after_verification() -> None:
    events: list[str] = []

    async def process(refinement: dict[str, Any], _context: Any) -> dict[str, Any]:
        events.append("extend")
        successor = _successor(refinement["proposal_id"])
        del successor["parent_proposal_id"]
        return {"outcome": "finalized", "proposal": successor}

    response = await execute_refinement_batch(
        _request(),
        CAPABILITY,
        process,
        finalize_transaction=_transaction(events),
        source_proposals={"held-1": _source()},
        now=NOW,
    )
    assert response["results"][0]["proposal"]["parent_proposal_id"] == "held-1"
    assert events == ["begin", "extend", "commit"]


@pytest.mark.asyncio
async def test_failed_extension_rolls_back_and_aborts_siblings() -> None:
    events: list[str] = []

    async def process(refinement: dict[str, Any], _context: Any) -> dict[str, Any]:
        if refinement["proposal_id"] == "held-2":
            return {
                "outcome": "unable",
                "reason_code": "hold_unavailable",
                "reason": "Extension limit reached.",
            }
        return {"outcome": "finalized", "proposal": _successor(refinement["proposal_id"])}

    response = await execute_refinement_batch(
        _request("extend_hold", "extend_hold"),
        CAPABILITY,
        process,
        finalize_transaction=_transaction(events),
        source_proposals={"held-1": _source(), "held-2": _source("held-2")},
        now=NOW,
    )
    assert [item["reason_code"] for item in response["results"]] == [
        "batch_aborted",
        "hold_unavailable",
    ]
    assert "extend_hold batch" in response["results"][0]["reason"]
    assert events == ["begin", "rollback"]


def _draft_source() -> dict[str, Any]:
    source = _source()
    source["proposal_status"] = "draft"
    return source


def _expired_source() -> dict[str, Any]:
    return _committed("held-1", expires_at="2026-08-31T00:00:00Z")


def _holdless_source() -> dict[str, Any]:
    source = _source()
    source["hold_policy"] = {"available": False}
    return source


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("source", "code"),
    [
        (_draft_source(), "INVALID_STATE"),
        (_expired_source(), "PROPOSAL_EXPIRED"),
        (_holdless_source(), "INVALID_STATE"),
    ],
)
async def test_extend_hold_rejects_an_ineligible_source_before_policy(
    source: dict[str, Any], code: str
) -> None:
    called = False

    async def process(_refinement: Any, _context: Any) -> dict[str, Any]:
        nonlocal called
        called = True
        return {"outcome": "finalized", "proposal": _successor()}

    with pytest.raises(AdcpError) as exc_info:
        await execute_refinement_batch(
            _request(),
            CAPABILITY,
            process,
            finalize_transaction=_transaction([]),
            source_proposals={"held-1": source},
            now=NOW,
        )
    assert exc_info.value.code == code
    assert exc_info.value.field == "refinements.0.proposal_id"
    assert not called
    with pytest.raises(AdcpError):
        validate_extend_hold_source_states_or_raise(_request(), {"held-1": source}, now=NOW)


def test_extend_hold_source_check_ignores_other_actions() -> None:
    validate_extend_hold_source_states_or_raise(
        _request("finalize"), {"held-1": _draft_source()}, now=NOW
    )


@pytest.mark.asyncio
async def test_platform_handler_uses_authoritative_store_state_for_extend_hold() -> None:
    class Store:
        def get(self, proposal_id: str, *, expected_account_id: str) -> Any:
            return SimpleNamespace(state=ProposalState.DRAFT, proposal_payload=_source())

    class Platform(DecisioningPlatform):
        capabilities = DecisioningCapabilities(
            media_buy=MediaBuy.model_validate({"proposal_refinement": CAPABILITY})
        )
        accounts = SingletonAccounts(
            account_id="seller", metadata_factory=lambda: {"tenant_id": "tenant"}
        )
        called = False

        def proposal_store_for_tenant(self, tenant_id: str) -> Store:
            return Store()

        def refine_proposals(self, req: Any, ctx: Any) -> Any:
            self.called = True
            raise AssertionError("a draft source must be rejected before the callback")

    platform = Platform()
    with ThreadPoolExecutor(max_workers=1) as executor:
        handler = PlatformHandler(platform, executor=executor, registry=InMemoryTaskRegistry())
        with pytest.raises(AdcpError) as exc_info:
            await handler.refine_proposals(
                RefineProposalsRequest.model_validate(_request()), ToolContext()
            )

    assert exc_info.value.code == "INVALID_STATE"
    assert not platform.called
