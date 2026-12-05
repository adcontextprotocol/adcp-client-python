"""``ProtocolTaskStatus`` names the wire task-status enum unambiguously (#2012)."""

from __future__ import annotations

import adcp
import adcp.types
from adcp.types.domains.enums.task_status import TaskStatus as WireTaskStatus


def test_protocol_task_status_is_the_generated_wire_enum() -> None:
    assert adcp.types.ProtocolTaskStatus is WireTaskStatus
    assert adcp.types.ProtocolTaskStatus is adcp.types.GeneratedTaskStatus
    assert adcp.ProtocolTaskStatus is adcp.types.ProtocolTaskStatus
    assert "ProtocolTaskStatus" in adcp.types.__all__
    assert "ProtocolTaskStatus" in adcp.__all__


def test_media_buy_success_status_is_typed_by_the_wire_enum() -> None:
    for model in (
        adcp.types.CreateMediaBuyResponse1,
        adcp.types.CreateMediaBuySuccessResponse,
        adcp.types.UpdateMediaBuyResponse1,
        adcp.types.UpdateMediaBuySuccessResponse,
    ):
        assert model.model_fields["status"].annotation is adcp.types.ProtocolTaskStatus


def test_client_task_status_is_a_different_enum() -> None:
    assert adcp.TaskStatus is not adcp.types.ProtocolTaskStatus
    assert {m.value for m in adcp.TaskStatus} == {
        "completed",
        "submitted",
        "needs_input",
        "failed",
        "working",
    }
    assert "input-required" in {m.value for m in adcp.types.ProtocolTaskStatus}
