"""Shared pre-validation hook types, composition, and application.

Single source of truth for the per-tool pre-validation hook machinery used by
both the MCP and A2A transports. :mod:`adcp.server.spec_compat` re-exports the
public names (``PreValidationHook``, ``PreValidationHookChain``,
``PreValidationHooks``, ``compose_pre_validation_hooks``) for backward
compatibility, so adopters can keep importing them from either module.

Structured rejection types are loaded only on failure, after application
imports settle, to keep this module at the bottom of the server import layering.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypeAlias

PreValidationHook: TypeAlias = Callable[[str, dict[str, Any]], dict[str, Any]]
"""Callable shape for a pre-validation hook."""

PreValidationHookChain: TypeAlias = PreValidationHook | Sequence[PreValidationHook]
"""One hook or an ordered sequence of hooks for a single tool."""

PreValidationHooks: TypeAlias = dict[str, PreValidationHookChain]
"""Type alias for the ``pre_validation_hooks`` parameter of ``serve()``.

Keys are tool names. The :data:`GLOBAL_PRE_VALIDATION_HOOK_KEY` key (``"*"``)
holds cross-cutting hooks that run for every tool, before that tool's own.
"""

GLOBAL_PRE_VALIDATION_HOOK_KEY = "*"
"""``pre_validation_hooks`` key whose hooks run for every tool.

Its chain runs first, then the tool's own chain, so a cross-cutting rewrite
(version bridging, unknown-field policy) is in place before tool-specific
hooks see the args, and a tool added later is covered without being listed.
The ``"*"`` chain never applies to ``comply_test_controller``: the
compliance controller is a test surface whose scenario payloads a production
rewrite must not touch. The SDK's managed controller (``test_controller=``)
runs no pre-validation hooks at all.
"""

_GLOBAL_HOOK_EXEMPT_TOOLS = frozenset({"comply_test_controller"})

__all__ = [
    "GLOBAL_PRE_VALIDATION_HOOK_KEY",
    "PreValidationHook",
    "PreValidationHookChain",
    "PreValidationHookError",
    "PreValidationHooks",
    "compose_pre_validation_hooks",
    "pre_validation_hooks_for_tool",
]


class PreValidationHookError(Exception):
    """A single hook in an ordered pre-validation chain failed.

    Carries the zero-based ``index`` of the failing hook within its chain and
    the resolved ``hook_name`` so the dispatcher can surface both in the
    ``INVALID_REQUEST`` message — naming the exact callable instead of a
    generic "pre_validation_hook raised ...".
    """

    def __init__(self, *, index: int, hook_name: str, message: str) -> None:
        self.index = index
        self.hook_name = hook_name
        super().__init__(f"pre_validation_hook[{index}] {hook_name} {message}")


def _hook_name(hook: PreValidationHook) -> str:
    """Best-effort human name for a hook (function ``__name__`` or class name)."""
    name = getattr(hook, "__name__", None)
    if isinstance(name, str) and name:
        return name
    return hook.__class__.__name__


def _flatten_pre_validation_hooks(
    hooks: PreValidationHookChain | None,
) -> tuple[PreValidationHook, ...]:
    """Normalize ``None`` / one hook / a sequence into a flat hook tuple."""
    if hooks is None:
        return ()
    if callable(hooks):
        return (hooks,)
    flattened = tuple(hooks)
    for hook in flattened:
        if not callable(hook):
            raise TypeError("pre-validation hook chains must contain callables")
    return flattened


def pre_validation_hooks_for_tool(
    hooks: Mapping[str, PreValidationHookChain] | None,
    tool_name: str,
) -> tuple[PreValidationHook, ...]:
    """The ordered hook chain that runs for ``tool_name``.

    The ``"*"`` chain runs first, then the tool's own chain.
    ``comply_test_controller`` gets only its own chain.
    """
    if not hooks:
        return ()
    global_chain = (
        ()
        if tool_name in _GLOBAL_HOOK_EXEMPT_TOOLS
        else _flatten_pre_validation_hooks(hooks.get(GLOBAL_PRE_VALIDATION_HOOK_KEY))
    )
    return (*global_chain, *_flatten_pre_validation_hooks(hooks.get(tool_name)))


def _apply_pre_validation_hooks(
    hooks: tuple[PreValidationHook, ...],
    tool_name: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    """Run an ordered hook chain, threading each hook's output into the next.

    Each hook receives a shallow copy of the running params dict. Deliberate
    ``AdcpError`` / ``ADCPTaskError`` rejections propagate unchanged. Other
    exceptions and non-dict returns become :class:`PreValidationHookError`
    naming the chain index and callable.
    """
    next_params = params
    for index, hook in enumerate(hooks):
        hook_name = _hook_name(hook)
        try:
            next_params = hook(tool_name, dict(next_params))
        except Exception as exc:
            from adcp.decisioning.types import AdcpError
            from adcp.exceptions import ADCPTaskError

            if isinstance(exc, (AdcpError, ADCPTaskError)):
                raise
            raise PreValidationHookError(
                index=index,
                hook_name=hook_name,
                message=f"raised {type(exc).__name__}: {exc}",
            ) from exc
        if not isinstance(next_params, dict):
            raise PreValidationHookError(
                index=index,
                hook_name=hook_name,
                message=f"returned {type(next_params).__name__}, expected dict",
            )
    return next_params


def compose_pre_validation_hooks(
    *hook_maps: Mapping[str, PreValidationHookChain] | None,
) -> dict[str, tuple[PreValidationHook, ...]]:
    """Compose ordered pre-validation hook maps.

    Later maps append to earlier maps for overlapping tool names (the
    ``"*"`` key included). Each tool's hooks run left-to-right, feeding the
    returned args from one hook into the next; ``"*"`` hooks run before a
    tool's own.
    """
    composed: dict[str, list[PreValidationHook]] = {}
    for hook_map in hook_maps:
        if hook_map is None:
            continue
        for tool_name, chain in hook_map.items():
            composed.setdefault(tool_name, []).extend(_flatten_pre_validation_hooks(chain))
    return {tool_name: tuple(hooks) for tool_name, hooks in composed.items()}
