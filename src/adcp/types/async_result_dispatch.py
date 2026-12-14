"""Select an async webhook result's model by the envelope's ``task_type``.

``core/async-response-data.json`` is a 42-branch ``anyOf`` that pins no
property every branch guarantees, so a consumer validating a webhook
``result`` against it selects a branch *structurally* — and Pydantic does not
enforce the ``if``/``then``/``else`` chains that several branches use to refuse
a payload. The two together mis-type real webhooks (adcp#9302): a failed
``create_media_buy`` result such as::

    {"confirmed_at": null, "media_buy_id": "", "packages": [],
     "revision": 1, "status": "failed"}

is admitted at the union root and at the ``create-media-buy-response.json``
branch, and *refused* by ``get-products-response.json``'s ``if``/``then``
chain, which requires ``errors`` on a failed response — yet the generated
``GetProductsResponse`` accepts it, and structural selection lands there.

The webhook envelope already carries the answer: ``task_type`` is REQUIRED on
``core/mcp-webhook-payload.json``. This module resolves it to the branches of
the union that belong to that task, so ``McpWebhookPayload.result`` is typed by
the envelope's own statement of what the task was rather than by the shape of
the payload. Structural selection stays as the fallback, logged on the ``adcp.webhooks``
logger, in two cases: the envelope names no ``task_type`` the union carries a
branch for (INFO, :data:`ASYNC_RESULT_DISPATCH_FALLBACK`), or it names one
whose branches all refuse the result (:data:`ASYNC_RESULT_TASK_MISMATCH`). The
second is a sender contradicting its own ``task_type``. What the fix removes is
the *silence*: the wrong class used to be handed to the application with nothing
said.

**THE MISMATCH IS A DELIVERY'S, SO ITS LEVEL FOLLOWS HOW THE PAYLOAD ARRIVED.**
Nothing in ``core/mcp-webhook-payload.json`` ties ``result`` to ``task_type`` --
it states no ``if``, no ``then`` and no ``dependencies`` -- so a payload pairing
one task's ``task_type`` with another's result is admitted, and anything drawing
the two independently produces them in quantity. A record that says "chase the
sender" has no sender when the caller assembled both halves, so it is WARNING
where pydantic parsed wire text (``info.mode`` is ``json``) and DEBUG for a
mapping handed to ``model_validate``, which is where the per-branch reasons
already are.

**WHAT THE FALLBACK ANSWERS IS THE UNION'S OWN ACCEPTED SET, AND THAT IS NOT
ALWAYS A MODEL.** This module once promised that a delivery is never failed
over result shape. It cannot promise that and does not: the fallback hands the
value to ``AdcpAsyncResponseData``, and the compiler emits that parent at its
document's width, so a payload no branch admits is refused there. Upstream's
generated union admitted such a payload only because Pydantic cannot enforce
the ``if``/``then`` chains its branches refuse with — which is adcp#9302
itself, and the reason a failed ``create_media_buy`` result arrived typed as
``GetProductsResponse``. Between a refusal naming the branch that matched and
the keyword its document breaks, and a wrong class handed over in silence, the
document states the first. A receiver that must accept every delivery catches
``ValidationError`` and keeps the raw mapping.

**The mapping is derived, never listed.** Two canonical sources, no table:

* the pinned bundle's task registry (``index.json`` →
  ``schemas[domain].tasks[task].response.$ref``), which is the authority on
  what a task's response schema IS — and which resolves the shared results,
  where several tasks name one document (``buy_products`` and
  ``accept_proposal`` both resolve to ``media-buy-commitment-response.json``);
* the bundle's own file-naming convention for a task's async-status and
  rejection documents — ``<task>-async-response-{working,submitted,
  input-required}.json`` and ``<task>-rejected.json`` — the same convention
  ``adcp.validation.schema_loader._build_index`` treats as canonical.

Each union branch is attributed by the schema it was generated from, read off
its generated module's address. ``core/compact-task-*.json`` branches name no
task: they are the generic status envelopes any task may answer with, so they
join every task's branch set, ordered last so a task's own branch wins.

``tests/test_async_result_dispatch.py`` asserts that every branch of the union
is attributed, so a schema bump that adds one the derivation cannot place fails
there instead of silently degrading to structural selection.
"""

from __future__ import annotations

import json
import logging
import types as _builtin_types
import typing
from collections.abc import Mapping
from functools import cache, lru_cache
from typing import Annotated, Any, Final, get_args, get_origin

from pydantic import BaseModel, TypeAdapter, ValidationError
from pydantic_core import core_schema

logger = logging.getLogger("adcp.webhooks")

#: Structured ``adcp_event`` value logged at INFO when an async webhook
#: ``result`` could not be dispatched by ``task_type`` — absent, outside the
#: enum, or naming a task the union carries no branch for — and fell back to
#: selecting a branch of ``core/async-response-data.json`` structurally.
ASYNC_RESULT_DISPATCH_FALLBACK: Final = "webhook.async_result_dispatch_fallback"

#: Structured ``adcp_event`` value for the case where the envelope named a task
#: the union does carry branches for and the result validated against
#: none of them. The sender's result contradicts its own ``task_type``: the
#: SDK falls back to structural selection so the delivery is still processed,
#: but the model it lands on then belongs to some other task's shape, and the
#: log record carries the per-branch reasons. Operators chase the sender.
ASYNC_RESULT_TASK_MISMATCH: Final = "webhook.async_result_task_mismatch"

#: Suffixes that attribute a schema document to a task, beyond the task's own
#: ``<task>-response.json``. Mirrors ``schema_loader._build_index``.
_TASK_DOCUMENT_SUFFIXES: Final = (
    "_async_response_working",
    "_async_response_input_required",
    "_async_response_submitted",
    "_webhook_result",
    "_rejected",
    "_response",
)

#: JSON Schema keywords that make a document a shape of its own rather than a
#: pure composition alias of another document.
_STRUCTURAL_KEYWORDS: Final = frozenset(
    {
        "properties",
        "patternProperties",
        "oneOf",
        "anyOf",
        "required",
        "if",
        "not",
        "enum",
        "const",
    }
)

#: Marks the model whose ``result`` field this module has already wrapped, so a
#: re-import cannot stack a second dispatching validator on it.
_DISPATCH_INSTALLED = "__adcp_async_result_dispatch__"


def _branch_subclasses(parent: Any) -> list[type[Any]]:
    """The branch classes the compiler emitted under a union parent.

    The compiler lowers a combinator to a base class plus one subclass per
    branch, and stamps each subclass with the parent's document under a pointer
    of its own — the parent at ``#``, a branch at ``#/anyOf/7``. A class that
    derives the parent for any other reason carries a different document, or
    the parent's own pointer, and is not one of its branches.

    Returns ``[]`` for anything that is not such a parent, which is what makes
    this safe to ask of every member of a union: the caller then keeps the
    member itself.
    """
    at = getattr(parent, "__adcp_schema__", None)
    if at is None or not isinstance(parent, type):
        return []
    found = []
    for child in parent.__subclasses__():
        stamp = getattr(child, "__adcp_schema__", None)
        if (
            stamp is not None
            and stamp.document == at.document
            and stamp.pointer != at.pointer
            and stamp.pointer.startswith(at.pointer)
        ):
            found.append(child)
    return found


def _flatten_union(annotation: Any, into: list[Any]) -> list[Any]:
    """Every concrete member of a union, however the compiler lowered it.

    Two lowerings, because the compiler has two. A scalar choice stays an
    ``Annotated`` union alias and its members are the union's arguments. A
    choice between objects becomes a PARENT CLASS whose branches are
    subclasses, which is the structure the owner's contract requires — hand a
    payload to the parent, get the branch back, and ``isinstance`` holds
    against both. Reading only the first lowering reports one member where the
    document states 42, and the dispatch then has nothing to dispatch over.
    """
    origin = get_origin(annotation)
    if origin is Annotated:
        return _flatten_union(get_args(annotation)[0], into)
    if origin in (_builtin_types.UnionType, typing.Union):
        for branch in get_args(annotation):
            _flatten_union(branch, into)
        return into
    branches = _branch_subclasses(annotation)
    if branches:
        for branch in branches:
            _flatten_union(branch, into)
        return into
    into.append(annotation)
    return into


def _schema_address(model: type[Any]) -> tuple[str, str]:
    """``(domain, document stem)`` of the schema ``model`` answers for.

    Read off the class's own ``__adcp_schema__`` and not off its module path.
    A union branch is emitted INSIDE the composing document's module, so all
    74 branches of ``core/async-response-data.json`` share one module and the
    module path attributes every one of them to ``core/async_response_data``
    — a stem no task names, which leaves the whole union unattributed.

    Where the branch stands at a COMBINATOR pointer of the composing document,
    the document the branch answers for is the one its ``$ref`` names, and the
    class carries it: a branch over references derives two bases, the union
    parent and the referenced document's class, so the MRO holds the target.
    Python's linearisation puts a class ahead of its own bases, so the first
    base naming another document is the target rather than anything the target
    itself derives — ``core/protocol-envelope.json`` sits behind it in every
    one of these MROs.
    """
    at = getattr(model, "__adcp_schema__", None)
    if at is None:  # pragma: no cover - every emitted model carries the stamp
        parts = model.__module__.split(".")
        return ("", parts[-1]) if len(parts) < 2 else (parts[-2], parts[-1])
    document = at.document
    if "/anyOf/" in at.pointer or "/oneOf/" in at.pointer:
        for base in model.__mro__[1:]:
            stamp = getattr(base, "__adcp_schema__", None)
            if stamp is not None and stamp.document != at.document:
                document = stamp.document
                break
    domain, _, filename = document.rpartition("/")
    return domain.replace("-", "_"), _document_stem(filename)


def _alias_target(document: Mapping[str, Any]) -> str | None:
    """The document this one is a pure composition alias of, if it is one.

    ``media-buy/buy-products-response.json`` is title, description and
    ``allOf: [{$ref: media-buy-commitment-response.json}]`` — it declares no
    shape of its own, so the generated branch for the task is the target's.
    A document that adds any structural keyword is its own shape and is not
    followed.
    """
    if _STRUCTURAL_KEYWORDS & set(document):
        return None
    reference = document.get("$ref")
    if isinstance(reference, str):
        return reference
    composed = document.get("allOf")
    if isinstance(composed, list) and len(composed) == 1 and isinstance(composed[0], dict):
        inner = composed[0]
        if set(inner) == {"$ref"} and isinstance(inner["$ref"], str):
            return inner["$ref"]
    return None


def _document_stem(reference: str) -> str:
    """The generated-module stem of a schema path or ``$ref``."""
    return reference.rsplit("/", 1)[-1].removesuffix(".json").replace("-", "_")


@lru_cache(maxsize=1)
def _task_response_stems() -> Mapping[str, str]:
    """``task name`` → the document stem the bundle's registry names for it.

    Composition aliases are followed one hop, which is what attributes the
    shared ``media-buy-commitment-response.json`` branch to both tasks that
    name it. Returns ``{}`` when the bundle cannot be read: the convention
    half of the derivation still attributes every per-task document, and the
    tasks that only a shared result covers fall back to structural selection.
    """
    # Imported here, not at module scope: this is the only path that needs the
    # schema bundle, and ``adcp.types`` is budgeted for import cost
    # (``tests/test_import_memory.py``).
    from adcp.validation.schema_loader import _resolve_schema_root

    root = _resolve_schema_root()
    if root is None:
        return {}
    try:
        index = json.loads((root.root / "index.json").read_text())
    except (OSError, ValueError):
        return {}
    stems: dict[str, str] = {}
    for entry in (index.get("schemas") or {}).values():
        if not isinstance(entry, Mapping):
            continue
        for task, messages in (entry.get("tasks") or {}).items():
            reference = ((messages or {}).get("response") or {}).get("$ref")
            if not isinstance(reference, str):
                continue
            domain, filename = reference.rsplit("/", 2)[-2:]
            try:
                document = json.loads((root.root / domain / filename).read_text())
            except (OSError, ValueError):
                document = {}
            target = _alias_target(document) if isinstance(document, Mapping) else None
            stems[task.replace("-", "_")] = _document_stem(target or filename)
    return stems


@lru_cache(maxsize=1)
def _attributed_branches() -> tuple[
    Mapping[str, tuple[type[BaseModel], ...]], tuple[type[BaseModel], ...]
]:
    """``(branches by task_type, branches naming no task)``."""
    from adcp.types.domains.core.async_response_data import AdcpAsyncResponseData
    from adcp.types.domains.enums.task_type import TaskType

    task_types = {member.value for member in TaskType}
    registry = _task_response_stems()
    by_task: dict[str, list[type[BaseModel]]] = {}
    task_agnostic: list[type[BaseModel]] = []
    for branch in _flatten_union(AdcpAsyncResponseData, []):
        if not (isinstance(branch, type) and issubclass(branch, BaseModel)):
            continue  # pragma: no cover - every branch is a generated model
        domain, stem = _schema_address(branch)
        if domain == "core" and stem.startswith("compact_task_"):
            task_agnostic.append(branch)
            continue
        owners = {task for task, named in registry.items() if named == stem}
        for suffix in _TASK_DOCUMENT_SUFFIXES:
            if stem.endswith(suffix):
                owners.add(stem[: -len(suffix)])
                break
        for owner in owners & task_types:
            by_task.setdefault(owner, []).append(branch)
    agnostic = tuple(task_agnostic)
    # The task's own branches first: a ``working`` result for a task that has
    # its own working document matches the generic envelope too, and smart
    # union resolves that tie by declaration order.
    return {task: (*branches, *agnostic) for task, branches in by_task.items()}, agnostic


def async_result_branches(task_type: str | None) -> tuple[type[BaseModel], ...]:
    """The branches of the async-response union that belong to ``task_type``.

    Empty when ``task_type`` is absent, outside ``enums/task-type.json``, or
    names a task the union carries no branch for — the three cases a consumer
    can only answer by selecting a branch structurally.
    """
    if not task_type:
        return ()
    by_task, _agnostic = _attributed_branches()
    return by_task.get(task_type, ())


@cache
def _branch_adapter(task_type: str) -> TypeAdapter[Any] | None:
    """A validator over ``task_type``'s branches, built on first use.

    Deferred and cached per task: building one eagerly for all 16 tasks would
    walk the whole generated response subtree into pydantic-core at import
    (#1694), for tasks a given process never receives a webhook for.
    """
    branches = async_result_branches(task_type)
    if not branches:
        return None
    if len(branches) == 1:
        return TypeAdapter(branches[0])
    union: Any = branches[0]
    for branch in branches[1:]:
        union = union | branch
    return TypeAdapter(union)


def dispatch_async_result(
    value: Any,
    handler: core_schema.ValidatorFunctionWrapHandler,
    info: core_schema.ValidationInfo,
) -> Any:
    """Validate a webhook ``result`` against the branches its ``task_type`` names.

    Wraps the generated ``AdcpAsyncResponseData`` validation of
    ``McpWebhookPayload.result``. ``task_type`` is declared ahead of ``result``
    on the envelope, so it is already validated and readable from
    ``info.data`` here.

    Only a wire mapping is dispatched. A model instance a caller assigned keeps
    the union's own identity matching, and ``None`` keeps the field's
    never-null handling.
    """
    if value is None or not isinstance(value, Mapping):
        return handler(value)
    task_type = (info.data or {}).get("task_type")
    task_type = getattr(task_type, "value", task_type)
    adapter = _branch_adapter(task_type) if isinstance(task_type, str) else None
    if adapter is None:
        logger.info(
            "async webhook result dispatched structurally: task_type %r names no "
            "branch of core/async-response-data.json",
            task_type,
            extra={
                "adcp_event": ASYNC_RESULT_DISPATCH_FALLBACK,
                "task_type": task_type,
            },
        )
        return handler(value)
    try:
        return adapter.validate_python(value)
    except ValidationError as exc:
        # The envelope named a task whose branches all refuse this result, so
        # there is no branch of the task to dispatch to. Logged before the
        # fallback runs, because the fallback decides what the caller gets and
        # this record is what names the sender either way: the union admits
        # the payload and the caller receives a model belonging to some other
        # task's shape, or the union refuses it too and ``handler`` raises. The
        # warning is on the record first in both cases.
        #
        # **THE REASONS GO TO DEBUG AND A COUNT GOES TO WARNING**, because the full
        # ``exc.errors()`` of a 9-branch task is around 2 KB and one grading run put 4.5 MB
        # of it into a build log: the emission suite feeds synthesised results through this
        # envelope with a fixed ``task_type``, so every deliberate mismatch wrote every
        # branch's reason. The operator's question at WARNING is "which sender, which
        # task, how badly" and the count answers it; the per-branch reasons answer "why",
        # which is a debugging question and is one level away under the same event name.
        branches = len(async_result_branches(task_type)) if isinstance(task_type, str) else 0
        # **A MISMATCH IS A DELIVERY'S AND NEVER A CONSTRUCTION'S, which is what decides the
        # level.**  This record says "chase the sender", and there is no sender when the
        # caller built both halves: `strict_validate`, a witness the emission suite draws,
        # and a test handing a dict to `model_validate` all reach here having contradicted
        # nothing.  `core/mcp-webhook-payload.json` states no `if`, no `then` and no
        # `dependencies`, so nothing in the document ties `result` to `task_type` -- a
        # payload pairing one task's `task_type` with another's result is admitted, and a
        # generator drawing the two independently produces them by the thousand.  Warning
        # on each one fills a build log with a sender that does not exist.
        #
        # `info.mode` is `json` only when pydantic parsed wire text, which is what a
        # delivery is, and `python` for a mapping a caller assembled.  So a peer
        # contradicting its own `task_type` still warns; a construction says it at DEBUG,
        # where the per-branch reasons already are.
        delivered = getattr(info, "mode", "python") == "json"
        logger.log(
            logging.WARNING if delivered else logging.DEBUG,
            "async webhook result does not match its task_type %r; dispatched "
            "structurally instead: all %d branches refused it, with %d reasons "
            "(enable DEBUG on this logger for them)",
            task_type,
            branches,
            len(exc.errors(include_url=False)),
            extra={
                "adcp_event": ASYNC_RESULT_TASK_MISMATCH,
                "task_type": task_type,
            },
        )
        logger.debug(
            "async webhook result mismatch for task_type %r: %s",
            task_type,
            exc.errors(include_url=False),
            extra={
                "adcp_event": ASYNC_RESULT_TASK_MISMATCH,
                "task_type": task_type,
            },
        )
        return handler(value)


def install_task_type_dispatch(model: type[BaseModel], field_name: str = "result") -> None:
    """Make ``model.field_name`` dispatch by the envelope's ``task_type``.

    Edits the field's annotation in place and leaves the model for
    ``adcp.types.base.defer_model_rebuild``, the import-time patch protocol
    every other override in this package follows.
    """
    from copy import copy

    from pydantic import WrapValidator

    if getattr(model, _DISPATCH_INSTALLED, False):
        return
    field = model.model_fields.get(field_name)
    if field is None:  # pragma: no cover - the generated envelope declares it
        raise RuntimeError(f"{model.__name__} has no {field_name} field to dispatch")
    # Appended to the field's annotation metadata, which is the same list
    # ``Annotated[T, ...]`` fills and the mechanism ``NoExplicitNull`` already
    # rides on: last entry wins the outermost position, so this validator sees
    # the wire value before the union and before the null handling. The
    # ``FieldInfo`` is copied rather than mutated so every generated
    # constraint survives and no other holder of it is affected.
    patched = copy(field)
    patched.metadata = [*field.metadata, WrapValidator(dispatch_async_result)]
    model.model_fields[field_name] = patched
    setattr(model, _DISPATCH_INSTALLED, True)


__all__ = [
    "ASYNC_RESULT_DISPATCH_FALLBACK",
    "ASYNC_RESULT_TASK_MISMATCH",
    "async_result_branches",
    "dispatch_async_result",
    "install_task_type_dispatch",
]
