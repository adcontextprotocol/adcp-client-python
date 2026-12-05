"""Adopter pattern: narrow a response's wire ``status`` in a subclass (#2012).

SDK 10 types ``status`` on the media-buy success arms
(``CreateMediaBuyResponse1``, ``UpdateMediaBuyResponse1`` and their
``*SuccessResponse`` / ``Legacy*`` names) as the generated wire enum, where
SDK 9 had ``Literal['completed']``. A subclass that re-declares
``status: Literal['completed']`` no longer type-checks: a string literal is not
a member of the enum. Narrow with an enum-member literal of
``ProtocolTaskStatus`` instead. ``adcp.TaskStatus`` is the client-side
``TaskResult`` enum and is the wrong type here.
"""

from __future__ import annotations

from typing import Literal

from typing_extensions import assert_type

from adcp import TaskResult, TaskStatus
from adcp.types import (
    CreateMediaBuyResponse1,
    CreateMediaBuySuccessResponse,
    GeneratedTaskStatus,
    ProtocolTaskStatus,
    UpdateMediaBuySuccessResponse,
)


class CompletedCreateMediaBuy(CreateMediaBuySuccessResponse):
    status: Literal[ProtocolTaskStatus.completed] = ProtocolTaskStatus.completed


class CompletedUpdateMediaBuy(UpdateMediaBuySuccessResponse):
    status: Literal[ProtocolTaskStatus.completed] = ProtocolTaskStatus.completed


def wire_status(response: CreateMediaBuyResponse1) -> ProtocolTaskStatus:
    assert_type(response.status, ProtocolTaskStatus)
    return response.status


def same_enum(status: GeneratedTaskStatus) -> ProtocolTaskStatus:
    # ``ProtocolTaskStatus`` is the stable name of ``GeneratedTaskStatus``.
    return status


def client_status(result: TaskResult[object]) -> bool:
    # ``TaskResult.status`` is the client-side enum, not the wire enum.
    return result.status is TaskStatus.NEEDS_INPUT
