"""An async webhook result is typed by ``task_type``, not by its shape (adcp#9302).

Two defects, reported together against AdCP 3.3.0-rc.3 and SDK 10.0.0rc9, both
reproduced here with the reporter's fixture — a failed ``create_media_buy``
result:

1. **Wrong dispatch.** ``McpWebhookPayload.result`` was validated against the
   42-branch ``core/async-response-data.json`` union, which pins no property
   every branch guarantees. Selection was structural, and it landed on
   ``GetProductsResponse`` (``#/anyOf/0``) — a branch whose own document
   *refuses* the payload through an ``if``/``then``/``else`` chain requiring
   ``errors`` on a failed response, which ``model_validate`` cannot enforce.
   The envelope already carries ``task_type``, so there is no need to guess.

2. **Model stricter than its schema.** ``create-media-buy-response.json``
   ADMITS the payload at its success arm: that arm declares no ``status`` of
   its own, so the only constraint on it is the root
   ``allOf`` → ``core/protocol-envelope.json``, whose ``status`` is the whole
   ``TaskStatus`` enum. The generated ``CreateMediaBuyResponse1`` pinned
   ``status`` to ``Literal['completed']`` and REFUSED it.

The schema itself is not changed here — the union's rework is milestoned 4.0 in
the adcp repo.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from adcp.types import McpWebhookPayload
from adcp.types.async_result_dispatch import (
    ASYNC_RESULT_DISPATCH_FALLBACK,
    ASYNC_RESULT_TASK_MISMATCH,
    _attributed_branches,
    _branch_adapter,
    _task_response_stems,
    async_result_branches,
)
from adcp.types.domains.enums.task_status import TaskStatus
from adcp.types.domains.enums.task_type import TaskType
from adcp.validation.schema_loader import get_bundle_adcp_version
from adcp.validation.schema_validator import format_issues, validate_response

#: The reporter's payload, verbatim from adcp#9302.
FAILED_CREATE_MEDIA_BUY = {
    "confirmed_at": None,
    "media_buy_id": "",
    "packages": [],
    "revision": 1,
    "status": "failed",
}

#: A second task type, so the dispatch is shown to be general and not a
#: special case for ``create_media_buy``.
FAILED_SYNC_CREATIVES = {
    "status": "failed",
    "errors": [{"code": "INVALID_INPUT", "message": "creative rejected"}],
}


def _envelope(task_type: str, result: object, *, status: str = "failed") -> dict[str, object]:
    """A minimal conformant ``core/mcp-webhook-payload.json`` around ``result``."""
    return {
        "idempotency_key": "whk_9302000000000000",
        "operation_id": "op_9302",
        "task_id": "task_9302",
        "task_type": task_type,
        "status": status,
        "timestamp": "2026-12-03T00:00:00Z",
        "result": result,
    }


def test_the_bundle_under_test_is_the_reported_one() -> None:
    """Guard the premise: both defects were reported against 3.3.0-rc.3, and
    3.3.0 GA keeps the undiscriminated async-response union, so the
    regressions below run against the GA bundle."""
    assert get_bundle_adcp_version() == "3.3.0"


# ---------------------------------------------------------------------------
# (1) dispatch by task_type
# ---------------------------------------------------------------------------


def test_failed_create_media_buy_result_is_typed_as_create_media_buy() -> None:
    """The reporter's fixture: ``task_type`` decides, not first structural match."""
    payload = McpWebhookPayload.model_validate(
        _envelope("create_media_buy", FAILED_CREATE_MEDIA_BUY)
    )
    assert type(payload.result).__name__ == "CreateMediaBuyResponse1"
    assert payload.result is not None
    # The branch the structural union used to pick, named so the regression is
    # legible when it comes back.
    assert "GetProducts" not in type(payload.result).__name__
    assert payload.result.media_buy_id == ""
    assert payload.result.revision == 1
    assert payload.result.confirmed_at is None
    assert payload.result.status == "failed"


def test_a_second_task_type_dispatches_to_its_own_branch() -> None:
    """The same envelope shape, a different task, a different branch."""
    payload = McpWebhookPayload.model_validate(_envelope("sync_creatives", FAILED_SYNC_CREATIVES))
    assert type(payload.result).__name__.startswith("SyncCreatives")


def test_one_payload_two_task_types_two_models() -> None:
    """The decisive case: the same bytes type differently per ``task_type``.

    Structural selection cannot do this — it reads only the payload.
    """
    shared = {"status": "failed", "errors": [{"code": "X", "message": "boom"}]}
    as_products = McpWebhookPayload.model_validate(_envelope("get_products", shared))
    as_catalogs = McpWebhookPayload.model_validate(_envelope("sync_catalogs", shared))
    assert type(as_products.result).__name__.startswith("GetProducts")
    assert type(as_catalogs.result).__name__.startswith("SyncCatalogs")


def test_a_working_result_prefers_its_task_branch_over_the_generic_envelope() -> None:
    """``core/compact-task-*`` branches name no task, so a task's own wins."""
    payload = McpWebhookPayload.model_validate(
        _envelope(
            "create_media_buy",
            {"status": "working", "current_step": "reserving inventory"},
            status="working",
        )
    )
    assert type(payload.result).__name__ == "CreateMediaBuyWorking"


def test_a_task_type_the_union_does_not_carry_falls_back_and_says_so(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Structural selection survives only where the union offers no branch."""
    assert async_result_branches("log_event") == ()
    with caplog.at_level(logging.INFO, logger="adcp.webhooks"):
        payload = McpWebhookPayload.model_validate(
            _envelope("log_event", {"status": "completed"}, status="completed")
        )
    assert payload.result is not None
    events = [getattr(record, "adcp_event", None) for record in caplog.records]
    assert ASYNC_RESULT_DISPATCH_FALLBACK in events


def test_a_result_that_contradicts_its_task_type_is_typed_structurally_and_warned(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A sender whose result matches none of its task's branches is reported.

    There is no branch to dispatch to, so the value is still typed
    structurally — the union is explicitly not the authority for a terminal
    result, and refusing the delivery over result shape would tighten what the
    receiver accepts well beyond this defect. What changes is that the
    condition is no longer silent: the structural class the application ends
    up with belongs to another task's shape, and the log says exactly that.
    """
    truncated = {"status": "completed", "media_buy_id": "mb-1"}
    # Guard the premise: this is not a conformant create_media_buy result.
    assert not validate_response("create_media_buy", truncated).valid
    with caplog.at_level(logging.WARNING, logger="adcp.webhooks"):
        payload = McpWebhookPayload.model_validate(_envelope("create_media_buy", truncated))
    assert payload.result is not None
    mismatches = [
        record
        for record in caplog.records
        if getattr(record, "adcp_event", None) == ASYNC_RESULT_TASK_MISMATCH
    ]
    assert mismatches, [getattr(r, "adcp_event", None) for r in caplog.records]
    assert mismatches[0].levelno == logging.WARNING
    assert getattr(mismatches[0], "task_type", None) == "create_media_buy"


# ---------------------------------------------------------------------------
# (2) the model accepts what its task schema accepts
# ---------------------------------------------------------------------------

#: Payloads the ``create_media_buy`` document admits or refuses. Each is run
#: through the bundled JSON Schema and the generated model, and the two are
#: required to agree in the direction this fix is about: whatever the schema
#: admits, the model must admit.
_CREATE_MEDIA_BUY_PAYLOADS = (
    FAILED_CREATE_MEDIA_BUY,
    {**FAILED_CREATE_MEDIA_BUY, "status": "completed"},
    {**FAILED_CREATE_MEDIA_BUY, "status": "canceled"},
    {**FAILED_CREATE_MEDIA_BUY, "status": "rejected"},
    {
        "media_buy_id": "mb_1",
        "confirmed_at": "2026-12-03T00:00:00Z",
        "revision": 2,
        "packages": [],
        "status": "completed",
    },
    {"status": "failed", "errors": [{"code": "INVALID_INPUT", "message": "no"}]},
    {"status": "submitted", "task_id": "task_1"},
)


def _schema_admits(payload: dict[str, object]) -> tuple[bool, str]:
    outcome = validate_response("create_media_buy", payload)
    return outcome.valid, "" if outcome.valid else format_issues(outcome.issues, 5)


def _model_admits(payload: dict[str, object]) -> tuple[bool, str]:
    try:
        McpWebhookPayload.model_validate(
            _envelope(
                "create_media_buy",
                payload,
                status=str(payload.get("status", "completed")),
            )
        )
    except Exception as exc:  # noqa: BLE001 - the reason is the assertion message
        return False, str(exc)
    return True, ""


def test_the_reported_fixture_is_admitted_by_both_schema_and_model() -> None:
    """The exact disagreement from the issue, stated as one assertion."""
    schema_ok, schema_why = _schema_admits(FAILED_CREATE_MEDIA_BUY)
    model_ok, model_why = _model_admits(FAILED_CREATE_MEDIA_BUY)
    assert schema_ok, f"create-media-buy-response.json refused the fixture: {schema_why}"
    assert model_ok, f"the generated model refused a schema-valid fixture: {model_why}"


@pytest.mark.parametrize("payload", _CREATE_MEDIA_BUY_PAYLOADS)
def test_the_model_admits_whatever_its_task_schema_admits(payload: dict[str, object]) -> None:
    """One direction only: the model may be looser, never stricter.

    The document refuses shapes Pydantic cannot express (``oneOf`` exclusivity,
    ``not``, ``if``/``then``), so schema-refuses does not imply
    model-refuses. Model-refuses-while-schema-admits is the bug.
    """
    schema_ok, _ = _schema_admits(payload)
    model_ok, model_why = _model_admits(payload)
    if schema_ok:
        assert model_ok, (
            f"create-media-buy-response.json admits {payload!r} but the generated "
            f"model refused it: {model_why}"
        )


#: The required members of each sync media-buy success arm, so the arm can be
#: instantiated while only ``status`` varies.
_MINIMAL_SUCCESS_ARM = {
    "CreateMediaBuyResponse1": {
        "media_buy_id": "mb_1",
        "confirmed_at": None,
        "revision": 1,
        "packages": [],
    },
    "UpdateMediaBuyResponse1": {"media_buy_id": "mb_1", "revision": 1},
}


def test_the_success_branch_carries_the_envelope_status_not_a_pinned_literal() -> None:
    """The root cause of (2), pinned where it was introduced.

    3.2 removed ``status`` from this arm (adcp#4906); the SDK keeps declaring
    it for negotiated 3.0/3.1 compatibility, and must declare it at the
    envelope's own width. The default stays ``completed`` so status-free
    construction and the legacy-status normalizer are unchanged.
    """
    from adcp.types.domains.media_buy.create_media_buy_response import CreateMediaBuyResponse1
    from adcp.types.domains.media_buy.update_media_buy_response import UpdateMediaBuyResponse1

    for model in (CreateMediaBuyResponse1, UpdateMediaBuyResponse1):
        required = _MINIMAL_SUCCESS_ARM[model.__name__]
        assert model.model_validate(dict(required)).status == TaskStatus.completed
        # ``canceled`` and ``rejected`` are also media-buy lifecycle values and
        # stay routed to ``media_buy_status`` by the legacy normalizer, so the
        # widening is shown with the task states that are not.
        for status in ("failed", "working", "auth-required"):
            parsed = model.model_validate({**required, "status": status})
            assert parsed.status == status, (model.__name__, status)


# ---------------------------------------------------------------------------
# the derivation covers the whole union
# ---------------------------------------------------------------------------


def test_every_branch_of_the_union_is_attributed() -> None:
    """A schema bump that adds an unplaceable branch fails here.

    The mapping is derived from the bundle's task registry plus its document
    naming convention, so a new branch is picked up without an edit — unless
    it is neither, in which case its task silently loses the dispatch. That is
    what this ratchet refuses.
    """
    import types as builtin_types
    import typing
    from typing import Annotated, get_args, get_origin

    from adcp.types.domains.core.async_response_data import AdcpAsyncResponseData

    def flatten(annotation: object, into: list[object]) -> list[object]:
        origin = get_origin(annotation)
        if origin is Annotated:
            return flatten(get_args(annotation)[0], into)
        if origin in (builtin_types.UnionType, typing.Union):
            for arm in get_args(annotation):
                flatten(arm, into)
            return into
        into.append(annotation)
        return into

    by_task, agnostic = _attributed_branches()
    attributed = {branch for branches in by_task.values() for branch in branches}
    attributed.update(agnostic)
    unattributed = [
        getattr(branch, "__name__", repr(branch))
        for branch in flatten(AdcpAsyncResponseData, [])
        if branch not in attributed
    ]
    assert not unattributed, (
        "core/async-response-data.json branches no task_type claims: " f"{sorted(unattributed)}"
    )


def test_a_shared_result_document_is_attributed_to_every_task_that_names_it() -> None:
    """``buy_products`` and ``accept_proposal`` both resolve to one document.

    ``media-buy/buy-products-response.json`` is a pure ``allOf`` alias of
    ``media-buy-commitment-response.json``, so the branch cannot be attributed
    by its own filename — only the bundle's task registry places it.
    """
    for task in ("buy_products", "accept_proposal"):
        names = {branch.__name__ for branch in async_result_branches(task)}
        assert any(name.startswith("MediaBuyCommitmentResponse") for name in names), task


def _reset_dispatch_caches() -> None:
    """Drop every memo the dispatch builds on first use.

    The derivation and each task's validator are cached for the process, so a
    test that changes what the bundle looks like has to clear them going in
    and coming back out — otherwise it either reads the real mapping or
    leaves the degraded one behind for whatever runs next.
    """
    for cached in (_task_response_stems, _attributed_branches, _branch_adapter):
        cached.cache_clear()


def test_an_unreadable_bundle_index_degrades_to_the_naming_convention(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Losing the registry costs only the tasks the convention cannot name.

    The registry half of the derivation exists for one thing: shared results,
    where several tasks name one document. The naming-convention half needs no
    bundle at all. So a bundle whose ``index.json`` cannot be read must leave
    the other 14 task types dispatching and drop only ``buy_products`` and
    ``accept_proposal`` — the two that resolve to
    ``media-buy-commitment-response.json`` — to structural selection, with the
    fallback on the record rather than silent.
    """
    from adcp.validation import schema_loader

    # ``tmp_path`` holds no ``index.json``, so the registry read raises
    # ``FileNotFoundError`` and that half of the derivation yields nothing.
    monkeypatch.setattr(
        schema_loader,
        "_resolve_schema_root",
        lambda *_args, **_kwargs: schema_loader._SchemaRoot(tmp_path),
    )
    _reset_dispatch_caches()
    try:
        assert not (tmp_path / "index.json").exists()
        assert _task_response_stems() == {}

        # The convention half is untouched: a task whose own document carries
        # its name still dispatches.
        assert any(
            branch.__name__ == "CreateMediaBuyResponse1"
            for branch in async_result_branches("create_media_buy")
        )
        payload = McpWebhookPayload.model_validate(
            _envelope("create_media_buy", FAILED_CREATE_MEDIA_BUY)
        )
        assert type(payload.result).__name__ == "CreateMediaBuyResponse1"

        # The shared-result tasks are the ones that lose their dispatch.
        for task in ("buy_products", "accept_proposal"):
            assert async_result_branches(task) == (), task

        with caplog.at_level(logging.INFO, logger="adcp.webhooks"):
            fell_back = McpWebhookPayload.model_validate(
                _envelope("buy_products", FAILED_SYNC_CREATIVES)
            )
        assert fell_back.result is not None
        fallbacks = [
            record
            for record in caplog.records
            if getattr(record, "adcp_event", None) == ASYNC_RESULT_DISPATCH_FALLBACK
        ]
        assert fallbacks, [getattr(r, "adcp_event", None) for r in caplog.records]
        assert fallbacks[0].levelno == logging.INFO
        assert getattr(fallbacks[0], "task_type", None) == "buy_products"
    finally:
        # Put the real bundle back BEFORE dropping the memos: ``monkeypatch``
        # unwinds only after the test returns, so clearing them first would
        # just re-derive the degraded mapping and leave it for the next test.
        monkeypatch.undo()
        _reset_dispatch_caches()

    # Cleared against the real bundle, the registry half resolves again.
    assert async_result_branches("buy_products")


def test_the_task_types_the_union_covers_all_name_real_tasks() -> None:
    """Nothing is attributed to a value outside ``enums/task-type.json``."""
    by_task, _agnostic = _attributed_branches()
    assert set(by_task) <= {member.value for member in TaskType}
    # The union is not empty of tasks: a derivation that silently resolved
    # nothing would pass every assertion above but dispatch nothing.
    assert len(by_task) >= 16
