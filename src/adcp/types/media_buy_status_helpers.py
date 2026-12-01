"""Shared helpers for media-buy lifecycle status compatibility.

The sync create/update media-buy response arms accept legacy constructor and
handler payloads where ``status`` carried lifecycle state. ``completed`` is a
valid lifecycle enum value, but it is also the 3.1 task-envelope success status,
so the SDK only infers lifecycle status from the unambiguous subset below.
"""

from __future__ import annotations

from typing import Any

#: **WHAT THIS MODULE PUBLISHES, AS A LITERAL** -- ``codegen/facade.producers`` enumerates a
#: publisher by this declaration and nothing else, so a module that binds public names and
#: states no ``__all__`` is advertised by no one.  ``_restored.py`` derived this list at
#: RUNTIME until 2026-11-22; with that module deleted the derivation had to become a
#: declaration, which is the owner's own "generate, don't derive" one level down.
__all__ = [
    "MEDIA_BUY_LEGACY_STATUS_VALUES",
    "unwrap_enum_value",
]

MEDIA_BUY_LEGACY_STATUS_VALUES = frozenset(
    {
        "active",
        "canceled",
        "paused",
        "pending_creatives",
        "pending_start",
        "rejected",
    }
)


def unwrap_enum_value(value: Any) -> Any:
    return getattr(value, "value", value)
