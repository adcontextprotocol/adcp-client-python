from __future__ import annotations

"""Base model for structural AdCP application types and wire serialization.

Generated Pydantic models provide typed construction, common field
constraints, and spec-shaped serialization. Complete protocol conformance is
defined by the bundled canonical JSON Schemas; validate at wire boundaries
with :mod:`adcp.validation`. In particular, code generation cannot represent
every JSON Schema conditional or ``x-adcp-validation`` behavioral rule.
"""

import copy
import os
from collections.abc import Callable
from typing import TYPE_CHECKING, Annotated, Any, Final, Generic, Literal, TypeVar, cast

from pydantic import (
    AfterValidator,
    AnyUrl,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    GetCoreSchemaHandler,
    GetJsonSchemaHandler,
    RootModel,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    StrictInt,
    StrictStr,
    TypeAdapter,
    WithJsonSchema,
    model_serializer,
)
from pydantic._internal._mock_val_ser import MockValSer, set_model_mocks
from pydantic.fields import FieldInfo
from pydantic_core import PydanticSerializationError, PydanticUndefined, core_schema

from adcp._deferred_adapters import deferred_adapter
from adcp.types._geo_place_keys import GeoPlaceSystemKey as GeoPlaceSystemKey
from adcp.types._scalar import as_json_schema_integer

# Re-exported for the generated modules, beside ``WireUrl`` (#1384): the
# wire-preserving types ``scripts/post_generate_fixes.py`` points format fields
# at. To a type checker each IS the pydantic type it replaces -- a generated
# ``last_updated`` reads as ``datetime``, a ``url`` as ``AnyUrl`` -- so an
# adopter's ``assert_type``, assignment or constructor call type-checks exactly
# as it did; at runtime the value is the subclass that remembers its wire text.
# ``wire_text`` is the typed way to read that text.
from adcp.types._wire import WireEmail as WireEmail
from adcp.types._wire import wire_text as wire_text

#: **WHAT THIS MODULE PUBLISHES, AS A LITERAL** -- ``codegen/facade.producers`` enumerates a
#: publisher by this declaration and nothing else, so a module that binds public names and
#: states no ``__all__`` is advertised by no one.  ``_restored.py`` derived this list at
#: RUNTIME until 2026-11-22; with that module deleted the derivation had to become a
#: declaration, which is the owner's own "generate, don't derive" one level down.
__all__ = [
    "AdCPBaseModel",
    "AdCPRootModel",
    "AdcpRequest",
    "AdcpResponse",
    "GeoPlaceSystemKey",
    "MessageFormatter",
    "NoExplicitNull",
    "RegistryBaseModel",
    "SchemaInt",
    "WireEmail",
    "WireUrl",
    "defer_model_rebuild",
    "inherit_field",
    "is_no_explicit_null",
    "wire_text",
]

if TYPE_CHECKING:
    import uuid as _uuid
    from typing import TypeAlias

    from pydantic import AwareDatetime as _AwareDatetime

    WireDatetime: TypeAlias = _AwareDatetime
    WireAnyUrl: TypeAlias = AnyUrl
    WireUuid: TypeAlias = _uuid.UUID
else:
    from adcp.types._wire import WireAnyUrl as WireAnyUrl
    from adcp.types._wire import WireDatetime as WireDatetime
    from adcp.types._wire import WireUuid as WireUuid

if TYPE_CHECKING:
    from typing_extensions import Self

    # Annotation-only: resolving these at runtime would import the generated tree, which
    # imports this module. ``from __future__ import annotations`` keeps them as strings.
    # Taken by their public domain path rather than out of ``_generated``: the domain
    # modules mirror the schema tree, so these names do not renumber on a regeneration
    # the way the generated module's do. A ``TYPE_CHECKING`` block never executes, so
    # the layering rule costs nothing here.
    from adcp.types.domains.core.account_ref import AccountReference1, AccountReference2
    from adcp.types.domains.core.canonical_account_ref import CanonicalAccountReference
    from adcp.types.domains.core.context import ContextObject
    from adcp.types.domains.core.error import Error
    from adcp.types.domains.core.push_notification_config import PushNotificationConfig
    from adcp.types.domains.enums.task_status import TaskStatus

# Type alias to shorten long type annotations
MessageFormatter = Callable[[Any], str]


def _resolve_extra_policy() -> Literal["allow", "forbid"]:
    """Choose the ``extra`` policy for :class:`AdCPBaseModel`.

    ``allow`` (default) KEEPS an unknown field, which is what the document a class carries
    no ``additionalProperties`` for already admits.

    **DRAFT-07's OWN DEFAULT IS THAT AN UNDECLARED KEY IS ADMITTED**, measured rather than
    read: ``Draft7Validator({"type": "object", "properties": {"a": …}})`` accepts
    ``{"a": "x", "b": 1}``. Section 2's row says ``extra`` follows the schema and nothing
    else, so a document stating nothing follows draft-07 and admits the key.

    The previous default was ``ignore``, which SILENTLY DROPS it. Measured over the emitted
    tree: 2,141 of 2,640 classes carry ``allow`` because their document states
    ``additionalProperties: true``, 106 carry ``forbid`` from a stated ``false``, and **381
    fell through to this default** -- every one of them a document that states nothing and
    therefore admits the key its class was discarding. A class that parses a key and drops
    it on the dump is narrower than its document on the round trip, which reading 1 forbids,
    and it is the worst kind of narrow: a buyer relaying a payload from a newer peer loses a
    field with nothing raised.

    ``forbid`` raises on unknown fields so CI catches the silent-drop
    case that production-safe defaults obscure. Most useful during
    upgrades: right after a major spec revision, run tests with
    ``ADCP_STRICT_VALIDATION=1`` to surface every place the upgrade
    dropped a renamed field, then ship with the flag unset for the
    forward-compat default.

    Values accepted: ``"1"``, ``"true"``, ``"yes"``, ``"on"`` (any
    case). Anything else — including empty string and ``"0"`` — keeps
    the ``ignore`` default.
    """
    raw = os.environ.get("ADCP_STRICT_VALIDATION", "").strip().lower()
    return "forbid" if raw in {"1", "true", "yes", "on"} else "allow"


_EXTRA_POLICY: Literal["allow", "forbid"] = _resolve_extra_policy()


_RootT = TypeVar("_RootT")


class AdCPRootModel(RootModel[_RootT], Generic[_RootT]):
    """``RootModel`` under the SDK's deferred-build policy.

    ``class X(RootModel[A | B])`` parametrizes a concrete class at the
    ``RootModel[...]`` expression, and that class carries pydantic's default
    config: its validator for the whole union is built right there, before
    ``X`` and any config ``X`` declares exist. For a composing root such as
    ``adagents.AdcpAgentsAuthorization`` that walked most of its domain into
    pydantic-core at import (#1694). Parametrizing this class instead inherits
    ``defer_build=True`` into ``AdCPRootModel[A | B]`` and into ``X``, so the
    build waits for first use like every other generated model's.
    ``scripts/post_generate_fixes.defer_rootmodel_builds`` points every
    generated composing root here; a value root is a scalar subclass instead
    (``adcp.types._scalar``).
    """

    model_config = ConfigDict(defer_build=True)

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        super().__pydantic_init_subclass__(**kwargs)
        _install_deferred_valsers(cls)


def _build_deferred_serializers(value: Any, seen: set[int]) -> None:
    """Force lazy core-schema builds for every model instance in a graph.

    With ``defer_build=True`` a model class used only as a nested field keeps a
    placeholder serializer until it is first built. ``serialize_as_any=True``
    (set by :meth:`AdCPBaseModel.model_dump`) makes pydantic-core dispatch
    serialization to each nested instance's *own* class serializer, a path that
    does not trigger the lazy build. This walks the instance graph and rebuilds
    any class whose core schema is still deferred, so only the model classes
    that actually appear in serialized payloads get built — preserving the
    import-time memory saving while keeping serialization correct.
    """
    if isinstance(value, BaseModel):
        ident = id(value)
        if ident in seen:
            return
        seen.add(ident)
        cls = type(value)
        if not cls.__pydantic_complete__:
            cls.model_rebuild(force=False)
        for field_value in value.__dict__.values():
            _build_deferred_serializers(field_value, seen)
    elif isinstance(value, (list, tuple, set, frozenset)):
        for item in value:
            _build_deferred_serializers(item, seen)
    elif isinstance(value, dict):
        for item in value.values():
            _build_deferred_serializers(item, seen)


class _DeferredValSer(MockValSer[Any]):
    """pydantic's rebuild-on-access placeholder, extended to instance attribute access.

    ``MockValSer`` rebuilds the model when one of its *methods* is accessed,
    which covers ``Model(...)`` and ``instance.model_dump()``. pydantic-core
    reaches a serializer another way: when it serializes a model instance it
    meets by inference — an ``Any``-typed field, ``serialize_as_any``, a
    plain-pydantic parent — it reads ``instance.__pydantic_serializer__`` and
    downcasts, which a placeholder fails with ``TypeError: 'MockValSer' object
    is not an instance of 'SchemaSerializer'`` (#1310, #1339). A placeholder
    that is also a descriptor builds the model on that instance-level read and
    hands back the real object. Class-level reads still return the placeholder,
    which is what pydantic's own ``isinstance(..., MockValSer)`` checks expect.
    """

    __slots__ = ("_attr",)

    def __init__(self, mock: MockValSer[Any], attr: str) -> None:
        super().__init__(
            mock._error_message,
            code=mock._code,
            val_or_ser="validator" if attr == "__pydantic_validator__" else "serializer",
            attempt_rebuild=mock._attempt_rebuild,
        )
        self._attr = attr

    def __get__(self, instance: object, owner: type[BaseModel] | None = None) -> Any:
        if instance is None or owner is None:
            return self
        # An empty parent namespace: the model's own module and
        # ``__pydantic_parent_namespace__`` resolve everything a generated or
        # adopter class declares at module level. A class that still needs the
        # caller's locals keeps the placeholder, and pydantic's frame-walking
        # rebuild runs on the next method access as before.
        if owner.model_rebuild(raise_errors=False, _parent_namespace_depth=0) is False:
            return self
        return getattr(owner, self._attr)


def _install_deferred_valsers(cls: type[BaseModel]) -> None:
    """Swap pydantic's placeholders on ``cls`` for ones that build on instance access."""
    for attr in ("__pydantic_validator__", "__pydantic_serializer__"):
        mock = cls.__dict__.get(attr)
        if isinstance(mock, MockValSer) and not isinstance(mock, _DeferredValSer):
            setattr(cls, attr, _DeferredValSer(mock, attr))


def defer_model_rebuild(model: type[BaseModel]) -> None:
    """Discard ``model``'s built core schema so pydantic rebuilds it on first use.

    The import-time patchers (``_ergonomic``, ``_forward_compat``,
    ``canonical_creative``) edit ``model_fields`` in place and then need the
    core schema re-derived. ``model_rebuild(force=True)`` does that
    immediately: it walks the model's whole nested subtree into a fresh
    pydantic-core validator and serializer, and pydantic does not share the
    schemas of nested ``defer_build`` models between parents, so each forced
    rebuild of a request or response root costs tens of MiB and hundreds of
    milliseconds — at import, for models the process may never use (#1694).

    This helper instead puts the model back into the state ``defer_build=True``
    leaves a freshly declared class in: the built artefacts are replaced by
    pydantic's rebuild-on-access placeholders, and the next validation,
    serialization or schema request builds the schema from the patched fields.
    The outcome is identical to a forced rebuild; only the moment differs.
    :func:`adcp.testing.build_all_models` still realizes every model eagerly
    for callers (freezegun) that need the build to happen before patching
    ``datetime``.

    The placeholders are pydantic's own (``pydantic._internal._mock_val_ser``);
    the pinned ``pydantic<2.14`` range is what makes relying on them safe, and
    ``tests/test_lazy_rebuild.py`` grades the contract.
    """
    model.__pydantic_complete__ = False
    for attr in ("__pydantic_core_schema__", "__pydantic_validator__", "__pydantic_serializer__"):
        if attr in model.__dict__ and not isinstance(getattr(model, attr), MockValSer):
            delattr(model, attr)
    set_model_mocks(model)
    _install_deferred_valsers(model)


def _pluralize(count: int, singular: str, plural: str | None = None) -> str:
    """Return singular or plural form based on count."""
    if count == 1:
        return singular
    return plural if plural else f"{singular}s"


# Registry of human-readable message formatters for response types.
# Key is UPSTREAM'S published class name -- the word this module was written
# against -- and the value is a callable that takes the instance and returns a
# message. The word is kept as the key because it is the only thing a formatter
# written here can state about its own target; what resolves it to a class is
# the alias table, below.
_RESPONSE_MESSAGE_REGISTRY: dict[str, MessageFormatter] = {}

#: The same formatters, keyed by SUBJECT instead of by spelling: the
#: :class:`~adcp.types._base.SchemaRef` of the class each of upstream's words
#: resolves to. ``None`` until :func:`_subject_message_registry` builds it.
_SUBJECT_MESSAGE_REGISTRY: dict[Any, MessageFormatter] | None = None

#: Words of upstream's that resolved to no class of ours carrying a subject.
#: **A NON-EMPTY ENTRY HERE IS A FINDING, not a gap to paper over**: it is
#: either a formatter for a type we do not emit, or a word the alias table
#: DECLINED as ambiguous (``legacy_names.__adcp_ambiguous__``), and both want
#: reading rather than a hand-written row. Empty on this trunk: all 19 of
#: upstream's words resolve, and each to a distinct document and pointer.
_WORDS_WITH_NO_SUBJECT: tuple[str, ...] = ()


def _register_response_message(cls_name: str) -> Callable[[MessageFormatter], MessageFormatter]:
    """Decorator to register a message formatter for a response type."""

    def decorator(func: MessageFormatter) -> MessageFormatter:
        _RESPONSE_MESSAGE_REGISTRY[cls_name] = func
        return func

    return decorator


def _subject_message_registry() -> dict[Any, MessageFormatter]:
    """:data:`_RESPONSE_MESSAGE_REGISTRY` re-keyed on the SUBJECT, built once.

    **A NAME IS A SPELLING; A SUBJECT IS THE IDENTITY, AND THE RELATION BETWEEN
    THE TWO IS N:1.** Upstream emits a class per POSITION and names it from
    there -- ``CreateMediaBuyResponse1`` is "the first arm of that document's
    ``oneOf``" -- while this repository emits one class per SUBJECT and names it
    from the subject's own document, arriving at ``CreateMediaBuySuccess``. So a
    registry keyed on ``__class__.__name__`` asks for one of upstream's
    spellings and is answered by an object of ours that has a different one, and
    every formatter misses: ``tests/test_response_str.py`` read
    ``"CreateMediaBuySuccess response"`` where the document's own subject has a
    message registered for it.

    **THE RELATION IS ALREADY HELD AND IS NOT RE-DERIVED HERE.**
    ``survey/name_table.py`` resolved every one of upstream's published words to
    the class of ours denoting the same subject by rule, and
    ``survey/emit_legacy_names.py`` emitted those rows as the alias layer that
    ``adcp.types`` consults. Asking the public surface for upstream's word is
    therefore asking the table, and it costs no second list: a word this module
    registers that the table repoints on the next schema bump follows the table
    rather than going stale in silence. A hand-written map from our names to
    formatters is the thing the table exists to replace.

    Keyed on ``__adcp_schema__`` -- document plus JSON pointer -- rather than on
    the resolved class's ``__name__``, because our generated names are
    generator-derived too and a numbered one can renumber on a schema bump,
    whereas the document and pointer ARE the subject. Any class denoting that
    subject is then answered, whatever either side spells it.
    """
    global _SUBJECT_MESSAGE_REGISTRY, _WORDS_WITH_NO_SUBJECT
    if _SUBJECT_MESSAGE_REGISTRY is not None:
        return _SUBJECT_MESSAGE_REGISTRY

    import importlib

    # The PUBLIC facade, deferred to first use: this module is what the whole
    # generated tree derives from, so a module-level import of the surface is a
    # cycle. ``adcp.types._generated`` is the forbidden namespace
    # (``tests/test_import_layering.py``) and is not what is asked here --
    # ``adcp.types`` reads the generated owner table and then consults
    # ``_adapter``, the flat surface, ``legacy_names`` and ``aliases`` in that
    # order (``adcp.types._lookup.CONSULTED``), which is the alias table whole.
    # The two layers this comment used to name, ``compat`` and ``_restored``,
    # were deleted at ``ea2a58cf1``.
    surface = importlib.import_module("adcp.types")

    index: dict[Any, MessageFormatter] = {}
    without: list[str] = []
    for word, formatter in _RESPONSE_MESSAGE_REGISTRY.items():
        ours = getattr(surface, word, None)
        # ``isinstance(ours, type)``: a row of the table may point at an
        # ``Annotated[...]`` union rather than a class, and a type expression
        # states no subject.
        subject = getattr(ours, "__adcp_schema__", None) if isinstance(ours, type) else None
        if subject is None:
            without.append(word)
            continue
        index.setdefault(subject, formatter)

    # **AN INDEX BUILT BEFORE THE SURFACE EXISTS IS NOT CACHED.** ``model_summary``
    # can be reached while ``adcp.types`` is itself mid-import, in which case
    # ``import_module`` hands back the half-initialised module and every word
    # reads as unresolved. Caching that would make the miss permanent, so the
    # build is only kept once the surface has answered for something.
    if index:
        _SUBJECT_MESSAGE_REGISTRY = index
        _WORDS_WITH_NO_SUBJECT = tuple(without)
    return index


# Response message formatters
@_register_response_message("GetProductsResponse")
def _get_products_message(self: Any) -> str:
    products = getattr(self, "products", None)
    if products is None or len(products) == 0:
        return "No products matched your requirements."
    count = len(products)
    return f"Found {count} {_pluralize(count, 'product')} matching your requirements."


@_register_response_message("ListCreativeFormatsResponse")
def _list_creative_formats_message(self: Any) -> str:
    formats = getattr(self, "formats", None)
    if formats is None:
        return "No creative formats found."
    count = len(formats)
    return f"Found {count} supported creative {_pluralize(count, 'format')}."


@_register_response_message("GetSignalsResponse")
def _get_signals_message(self: Any) -> str:
    signals = getattr(self, "signals", None)
    if signals is None:
        return "No signals found."
    count = len(signals)
    return f"Found {count} {_pluralize(count, 'signal')} available for targeting."


@_register_response_message("ListCreativesResponse")
def _list_creatives_message(self: Any) -> str:
    creatives = getattr(self, "creatives", None)
    if creatives is None:
        return "No creatives found."
    count = len(creatives)
    return f"Found {count} {_pluralize(count, 'creative')} in the system."


@_register_response_message("CreateMediaBuyResponse1")
def _create_media_buy_success_message(self: Any) -> str:
    media_buy_id = getattr(self, "media_buy_id", None)
    packages = getattr(self, "packages", None)
    package_count = len(packages) if packages else 0
    return (
        f"Media buy {media_buy_id} created with "
        f"{package_count} {_pluralize(package_count, 'package')}."
    )


@_register_response_message("CreateMediaBuyResponse2")
def _create_media_buy_error_message(self: Any) -> str:
    errors = getattr(self, "errors", None)
    error_count = len(errors) if errors else 0
    return f"Media buy creation failed with {error_count} {_pluralize(error_count, 'error')}."


@_register_response_message("UpdateMediaBuyResponse1")
def _update_media_buy_success_message(self: Any) -> str:
    media_buy_id = getattr(self, "media_buy_id", None)
    return f"Media buy {media_buy_id} updated successfully."


@_register_response_message("UpdateMediaBuyResponse2")
def _update_media_buy_error_message(self: Any) -> str:
    errors = getattr(self, "errors", None)
    error_count = len(errors) if errors else 0
    return f"Media buy update failed with {error_count} {_pluralize(error_count, 'error')}."


@_register_response_message("SyncCreativesResponse1")
def _sync_creatives_success_message(self: Any) -> str:
    creatives = getattr(self, "creatives", None)
    creative_count = len(creatives) if creatives else 0
    return f"Synced {creative_count} {_pluralize(creative_count, 'creative')} successfully."


@_register_response_message("SyncCreativesResponse2")
def _sync_creatives_error_message(self: Any) -> str:
    errors = getattr(self, "errors", None)
    error_count = len(errors) if errors else 0
    return f"Creative sync failed with {error_count} {_pluralize(error_count, 'error')}."


@_register_response_message("ActivateSignalResponse1")
def _activate_signal_success_message(self: Any) -> str:
    return "Signal activated successfully."


@_register_response_message("ActivateSignalResponse2")
def _activate_signal_error_message(self: Any) -> str:
    errors = getattr(self, "errors", None)
    error_count = len(errors) if errors else 0
    return f"Signal activation failed with {error_count} {_pluralize(error_count, 'error')}."


@_register_response_message("PreviewCreativeResponse1")
def _preview_creative_single_message(self: Any) -> str:
    previews = getattr(self, "previews", None)
    preview_count = len(previews) if previews else 0
    return f"Generated {preview_count} {_pluralize(preview_count, 'preview')}."


@_register_response_message("PreviewCreativeResponse2")
def _preview_creative_batch_message(self: Any) -> str:
    results = getattr(self, "results", None)
    result_count = len(results) if results else 0
    return f"Generated previews for {result_count} {_pluralize(result_count, 'manifest')}."


@_register_response_message("BuildCreativeResponse1")
def _build_creative_success_message(self: Any) -> str:
    return "Creative built successfully."


@_register_response_message("BuildCreativeResponse2")
def _build_creative_error_message(self: Any) -> str:
    errors = getattr(self, "errors", None)
    error_count = len(errors) if errors else 0
    return f"Creative build failed with {error_count} {_pluralize(error_count, 'error')}."


@_register_response_message("GetMediaBuyDeliveryResponse")
def _get_media_buy_delivery_message(self: Any) -> str:
    deliveries = getattr(self, "media_buy_deliveries", None)
    if deliveries is None:
        return "No delivery data available."
    count = len(deliveries)
    return f"Retrieved delivery data for {count} media {_pluralize(count, 'buy', 'buys')}."


@_register_response_message("ProvidePerformanceFeedbackResponse1")
def _provide_performance_feedback_success_message(self: Any) -> str:
    return "Performance feedback recorded successfully."


@_register_response_message("ProvidePerformanceFeedbackResponse2")
def _provide_performance_feedback_error_message(self: Any) -> str:
    errors = getattr(self, "errors", None)
    error_count = len(errors) if errors else 0
    return (
        f"Performance feedback recording failed with "
        f"{error_count} {_pluralize(error_count, 'error')}."
    )


#: The annotation for a schema's ``type: integer``. Accepts an ``int`` and a
#: float with no fractional part; refuses a fractional float, a bool and a
#: numeric string, which is exactly what the bundled validator does for the
#: same field. The generator marks every such field and
#: ``scripts/post_generate_fixes.py`` points the marker here.
SchemaInt = Annotated[StrictInt, BeforeValidator(as_json_schema_integer)]


def _require_absolute_url(value: str) -> str:
    """Validate ``value`` as a URL and return it unchanged.

    ``AnyUrl`` normalizes what it parses — ``https://creative.adcontextprotocol.org``
    comes back with a trailing slash — and a format reference's ``agent_url``
    is hashed byte for byte into the ``migrated_…`` option ID (#1384). The
    wire string is the identity, so it is validated with the same parser the
    other ``format: uri`` fields use and then kept as sent.
    """
    _url_adapter().validate_python(value)
    return value


@deferred_adapter
def _url_adapter() -> TypeAdapter[AnyUrl]:
    return TypeAdapter(AnyUrl)


#: A ``format: uri`` string whose bytes are part of an identity. Validated as a
#: URL, carried as the ``str`` the wire delivered. ``scripts/post_generate_fixes.py``
#: points the format-reference ``agent_url`` here. Its siblings for a field that
#: keeps the parsed type -- :class:`WireAnyUrl`, :class:`WireDatetime`,
#: :class:`WireUuid` -- and the ``str``-typed :data:`WireEmail` live in
#: :mod:`adcp.types._wire` and are re-exported here for the generated modules.
WireUrl = Annotated[
    StrictStr,
    AfterValidator(_require_absolute_url),
    WithJsonSchema({"type": "string", "format": "uri"}),
]


def _without_nullable(schema: Any) -> core_schema.CoreSchema:
    """The schema with its ``nullable`` wrapper removed, if it has one.

    The wrapper is usually outermost. A field another annotation already
    rebuilt — the targeting-overlay bridge builds its own ``json_or_python``
    with validator functions around the type — carries it further in, and
    only the JSON side of such a schema matters here.
    """
    kind = schema["type"]
    if kind == "nullable":
        return cast(core_schema.CoreSchema, schema["schema"])
    if kind == "json-or-python":
        return cast(
            core_schema.CoreSchema,
            {**schema, "json_schema": _without_nullable(schema["json_schema"])},
        )
    if kind in ("function-before", "function-after", "function-wrap", "json", "default"):
        stripped = {**schema, "schema": _without_nullable(schema["schema"])}
        # A validator function may publish a separate input schema; the JSON
        # Schema is generated from that one when it is present.
        if "json_schema_input_schema" in stripped:
            stripped["json_schema_input_schema"] = _without_nullable(
                stripped["json_schema_input_schema"]
            )
        return cast(core_schema.CoreSchema, stripped)
    return cast(core_schema.CoreSchema, schema)


def _is_none(value: Any) -> bool:
    """``exclude_if`` for a :data:`NoExplicitNull` field: ``None`` is "not supplied"."""
    return value is None


class _RefuseJsonNull:
    """The validation half of :data:`NoExplicitNull`: a JSON ``null`` is refused.

    Builds a ``json_or_python`` core schema: the JSON side is the type without
    its null arm, so a document carrying ``null`` fails with the type's own
    error (``list_type``, ``model_type``, ...) exactly as a required field
    would, and ``model_json_schema()`` publishes no null arm; the Python side
    keeps ``T | None``, so ``Model(field=None)`` and ``model_validate`` on a
    dict still read ``None`` as the SDK's spelling of "not supplied". The
    ``= None`` default is not validated, so omission reads back as ``None``
    either way. No Python function sits in the validation path, so nested
    validation keeps pydantic's native JSON handling (duplicate-key
    diagnostics, error order).

    ``ADCP_STRICT_VALIDATION`` — the switch that also forbids unknown
    fields — makes the Python side refuse ``None`` too, for suites that want
    to catch a caller spelling absence as an explicit ``None``.
    """

    __slots__ = ()

    def __get_pydantic_core_schema__(
        self, source: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        nullable = handler(source)
        strict = _without_nullable(nullable)
        return core_schema.json_or_python_schema(
            json_schema=strict,
            python_schema=strict if _EXTRA_POLICY == "forbid" else nullable,
        )

    def __repr__(self) -> str:
        return "NoExplicitNull"

    # One marker, however a ``FieldInfo`` carrying it is copied: a canonical
    # redeclaration takes ``copy.deepcopy`` of the generated field
    # (``canonical_creative._inherit``), and a test asks ``NoExplicitNull in
    # field.metadata``.
    def __copy__(self) -> _RefuseJsonNull:
        return self

    def __deepcopy__(self, memo: dict[int, Any]) -> _RefuseJsonNull:
        return self

    def __reduce__(self) -> str:
        return "_REFUSE_JSON_NULL"

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _RefuseJsonNull)

    def __hash__(self) -> int:
        return hash(_RefuseJsonNull)


_REFUSE_JSON_NULL = _RefuseJsonNull()


#: Marks an optional property whose schema does not admit ``null``: omit it or
#: supply a value. A JSON ``null`` is refused on input, and a ``None`` is left
#: off the output from any parent.
#:
#: A JSON Schema property outside ``required`` whose type does not admit
#: ``null`` permits exactly one way of not supplying it — leaving it out. The
#: generator renders every optional property as ``T | None = None``, and that
#: annotation is the right Python surface: the attribute reads as ``None`` when
#: the property was omitted. What the annotation got wrong was *input*: it also
#: admitted an explicit ``null``, which the schema — and the SDK's own
#: JSON-Schema arm, :func:`adcp.validation.validate_request` — rejects. This
#: marker closes that gap without changing the annotation.
#:
#: The marker has two halves, because the two jobs live at different levels of
#: pydantic:
#:
#: * **Validation** (:class:`_RefuseJsonNull`, carried in ``metadata``): the
#:   JSON side of the field's core schema has no null arm, so a document
#:   carrying ``null`` is refused and the published JSON Schema states what the
#:   bundled schema states. A Python ``None`` stays accepted.
#: * **Serialization** (the ``FieldInfo`` itself, ``exclude_if=_is_none``): a
#:   ``None`` is left off the output *by the field*, in pydantic-core, whoever
#:   drives the dump. ``AdCPBaseModel.model_dump`` defaults
#:   ``exclude_none=True``, but a plain pydantic parent's serializer never calls
#:   that override, so before #1587 a nested AdCP model wrote ``"ext": null``
#:   that the same model then refused to read back. The per-field exclusion is
#:   what makes ``model_validate_json(model_dump_json())`` round-trip from any
#:   parent: a direct field, a list, a dict, a ``RootModel`` over a union. It
#:   also applies under an explicit ``exclude_none=False``, which is always
#:   safe: ``null`` is never a valid value for a marked property, so there is
#:   nothing to keep. A property whose schema *does* admit ``null`` is generated
#:   without the marker and keeps emitting ``null`` under ``exclude_none=False``.
#:
#: Pydantic merges a ``FieldInfo`` found in ``Annotated`` metadata into the
#: field (``exclude_if`` lands on the field, the inner marker lands in
#: ``field.metadata``), so one ``NoExplicitNull`` beside the generated
#: ``Field(...)`` is all a field needs, and ``copy.deepcopy`` of the merged
#: ``FieldInfo`` (``canonical_creative._inherit``) carries both halves. The
#: marker itself is therefore never in ``field.metadata``; ask
#: :func:`is_no_explicit_null`, which reads the exclusion by identity. Not a
#: subclass: pydantic declares ``FieldInfo`` final.
#:
#: The generator marks every such property from the schema
#: (``scripts/generate_types.py``, ``mark_no_explicit_null_properties``) and
#: ``scripts/post_generate_fixes.py`` points the mark here. See #1547 and #1587.
NoExplicitNull: Final[FieldInfo] = FieldInfo(exclude_if=_is_none)
NoExplicitNull.metadata.append(_REFUSE_JSON_NULL)


def inherit_field(source: type[BaseModel], name: str, *, required: bool = False) -> Any:
    """A copy of ``source``'s ``name`` field, for a redeclaration that retypes it.

    A hand-written subclass that narrows an inherited field's *annotation*
    (``list[Format]`` for the generated ``list[FormatOption]``) still wants
    everything else the generated field carries: its description, its
    constraints (``min_length``, ``max_length``), its default, and the
    never-null marker (:data:`NoExplicitNull`) that leaves an unset ``None``
    off the wire from any parent (#1591). A bare ``Field(...)`` on the
    redeclaration silently drops all of them -- which is how a nested dump of
    a canonical ``Product`` came to write ``"placements": null`` (#1620), the
    same class of defect as #1548 and #1579.

    Assign the result on the right-hand side of the annotated redeclaration.
    ``required=True`` drops the default and the never-null marker, for a
    subclass that makes an optional generated field mandatory: a required
    field has no "omitted" for the marker to spell. The return type is
    ``Any`` because a ``FieldInfo`` is what pydantic expects there -- the same
    reason ``Field()`` itself is ``Any``.
    """
    field = copy.deepcopy(source.model_fields[name])
    if required:
        field.default = PydanticUndefined
        field.default_factory = None
        # The marker belongs to an optional property (omit it, or supply a
        # value); a required field has no "omitted" to spell, and the tree-wide
        # invariant is that every marked field is optional.
        #
        # **BOTH SPELLINGS, because the emitted one is a different object.**  Upstream's
        # marker is `NoExplicitNull` and its validation half is `_REFUSE_JSON_NULL`; the
        # emitted tree's surviving marker is `adcp.types._base.OmittedWhenNone`, which
        # states that the property's DOCUMENT admits an explicit `null`.  On a field this
        # call has just made required that statement no longer reaches a dump --
        # `_the_absence_rule` keeps a required field's `null` whatever its type admits --
        # and left on, it would make `omits_none` true of a required field, putting it in
        # BOTH halves of the partition `omits_null` and `omits_none` draw over the OPTIONAL
        # fields.
        from adcp.types._base import _TheDocumentAdmitsANull

        field.metadata = [
            item
            for item in field.metadata
            if item is not _REFUSE_JSON_NULL
            and not isinstance(item, _TheDocumentAdmitsANull)
        ]
        if field.exclude_if is NoExplicitNull.exclude_if:
            field.exclude_if = None
    return field


def is_no_explicit_null(field: FieldInfo) -> bool:
    """Whether ``field`` carries the no-explicit-null marker -- EITHER SPELLING OF IT.

    Identity, not equality: the marker is merged into the field, so what the
    field keeps is its ``exclude_if`` (and, in ``metadata``, its validation
    half). A redeclaration that copies the generated ``FieldInfo`` keeps both.

    **TWO IDENTITIES BECAUSE THERE ARE TWO NAMES FOR ONE MARKER, and this predicate is
    the one place that has to know it.**  This module is upstream's and declares
    :data:`NoExplicitNull`; the EMITTER writes
    the emitted tree's ``OmittedNotNull`` -- a marker since REMOVED (see below) -- and while
    both existed they were the same marker in substance: a JSON ``null`` refused, a Python
    ``None`` read as absence, a ``None`` left off the dump, and no null arm published.  What
    differed was the ``exclude_if`` FUNCTION OBJECT each carried, and identity is what this
    predicate compared.

    **Measured: asked of an emitted field, this answered False for every one of them.**
    ``PaginationRequest.model_fields["cursor"]`` carries the marker --
    ``adcp.types._base.omits_null`` says so -- and this said it did not, because it was
    asking for the other spelling's object.  That is 42 failures in upstream's own
    ``tests/test_no_explicit_null.py``, every one of the shape
    ``assert False where False = is_no_explicit_null(FieldInfo(...))``: the CONTRACT those
    tests exist to assert holds at all 27,701 census positions, and the question "is the
    marker present" was the only thing failing.

    So the answer is a membership test over both, and neither is privileged: a field
    upstream's own restored code annotates carries theirs, and every emitted field carries
    ours.  A predicate that recognised one would be right about half the tree and silent
    about the other half -- and SILENT is what it was.

    **IT IS THE THIRD READER OF THE COLLAPSED IDENTITY AND IT IS STILL WRONG, DELIBERATELY
    AND UNDER A BLOCKED DECISION** (``adcp-client-python-hsht``).  The exclusion it tests is
    carried by :data:`adcp.types._base.OmittedWhenNone` too -- the SERIALISATION half alone,
    for an optional property whose document ADMITS ``null`` -- so this answers "refuses
    ``null``" for 68 properties whose documents admit one, 37 of them
    ``core/targeting-input.json``'s.  :func:`adcp.types._base.omits_null` and
    :func:`adcp.types._base.omits_none` are the corrected pair and read BOTH halves; this
    one is not corrected with them, because correcting it is not a repair on its own:

    ``tests/test_targeting_overlay_compat.py`` branches on this predicate, and the branch it
    does not currently take asserts the OPPOSITE of what its neighbour asserts for the same
    class, the same property and the same flags --
    ``test_bridge_serialization_keeps_objects_on_the_wire``'s ``else`` says a supplied
    ``null`` is KEPT under ``exclude_none=False`` and
    ``test_raw_dict_keeps_input_materialization`` says it is OMITTED "whatever
    ``exclude_none`` says".  The two coexist only because this predicate never answers
    ``False``, which makes that ``else`` dead code.  Correcting the predicate makes it live,
    and which of the two assertions is right is ``hsht``'s own closing question: *does "None
    is absence" hold for a document that explicitly distinguishes ``null`` from omission?*
    That is the owner's, so this stays as it is and the question is reported rather than
    answered by a predicate change.

    **AND THE EMITTED SPELLING IS NOW DERIVED, BECAUSE THE MARKER IT TESTED IS GONE.**
    The emitted tree's ``OmittedNotNull`` was removed -- its wire rule is
    :func:`_the_absence_rule`'s, stated once per model, and its refusal of a JSON ``null``
    is ``strict_validate``'s -- so there is no second ``exclude_if`` object left to compare.
    The question this predicate answers is unchanged: *does the dump leave a ``None`` off
    this field*, which is true of an optional field however the rule reaches it.

    **THE ANSWERS ARE THE SAME ANSWERS, which is what keeps `hsht` closed.**  The old test
    was ``exclude_if in (NoExplicitNull, OmittedNotNull)``, and because the two emitted
    markers SHARED one exclusion object that was true of every optional emitted field --
    including the 171 whose documents admit a ``null``, which the docstring above records as
    deliberately wrong under a blocked decision.  ``not field.is_required()`` reproduces
    that set exactly, so the dead ``else`` in ``tests/test_targeting_overlay_compat.py``
    stays dead and ``hsht``'s closing question -- *does "None is absence" hold for a
    document that explicitly distinguishes ``null`` from omission?* -- is still the owner's
    to answer rather than something a predicate change decides.  :func:`omits_none` is the
    corrected reading for a caller who wants it.

    The explicit disjunct stays for upstream's own marker: a restored module may annotate a
    REQUIRED field with :data:`NoExplicitNull` (``inherit_field`` strips it when it makes a
    field required, but a hand-written annotation need not), and such a field does leave its
    ``None`` off by its own exclusion.
    """
    return not field.is_required() or field.exclude_if is NoExplicitNull.exclude_if


def _without_a_null_arm(node: dict[str, Any]) -> dict[str, Any]:
    """``node`` with the ``{"type": "null"}`` branch the OPTIONAL rendering added taken off.

    :meth:`AdCPBaseModel.__get_pydantic_json_schema__`'s one edit, in JSON Schema's own
    spelling: pydantic renders a ``T | None`` field as ``anyOf: [<T>, {"type": "null"}]``
    and carries the property's other keywords -- ``title``, ``description``, ``default`` --
    as siblings of the ``anyOf``.  Striking the arm leaves ONE branch, which is then merged
    up into those siblings so the published node reads as the document's own type with its
    own annotations, exactly as the struck core schema used to render it.

    **IT STRIKES ONLY WHERE THE ARM IS THE RENDERING'S AND THE REMAINDER IS UNAMBIGUOUS**,
    which is the same bound the core-schema striker it replaces was careful about: an
    ``anyOf`` whose non-null branches number anything but one is a union the DOCUMENT
    states, and collapsing it would publish a type the document does not. Those are
    returned untouched with the arm removed and the ``anyOf`` kept, so a two-branch
    document union does not become a one-branch one.

    **A SIBLING THE REMAINING BRANCH ALSO STATES WINS FROM THE SIBLING, and the other order
    was a measured defect.**  The siblings are the PROPERTY's own annotations -- its
    ``description``, its ``title``, its ``deprecated`` -- and the branch is the TYPE's, so at
    a property that references an object both of which carry a ``description`` the
    property's is the one the document states THERE.  Measured over the whole surface
    (``python -m survey absence_rule --dump``, diffed against trunk):
    ``GetAccountFinancialsResponse.context`` published the referenced ``ContextObject``'s
    generic *"Opaque correlation data that is echoed unchanged in responses"* in place of its
    own *"Per-request opaque caller-supplied correlation object echoed unchanged in the
    response"*, at 462 properties, because this merge had the branch overriding the
    siblings.
    """
    branches = node.get("anyOf")
    if not isinstance(branches, list) or not any(
        isinstance(b, dict) and b.get("type") == "null" for b in branches
    ):
        return node
    kept = [b for b in branches if not (isinstance(b, dict) and b.get("type") == "null")]
    siblings = {k: v for k, v in node.items() if k != "anyOf"}
    if len(kept) != 1 or not isinstance(kept[0], dict):
        return {**siblings, "anyOf": kept} if kept else siblings
    return {**kept[0], **siblings}


def _keep_opaque_nulls(
    value: dict[str, Any], extra: dict[str, Any], info: SerializationInfo
) -> dict[str, Any]:
    """Put back the ``null`` values ``exclude_none`` dropped from an opaque object.

    A model that declares no fields and allows extras is an opaque JSON object:
    ``core/context.json`` (``ContextObject``), which every response echoes
    unchanged, and ``core/ext.json``. ``exclude_none`` -- the
    :meth:`AdCPBaseModel.model_dump` default -- exists to leave *unset
    optional fields* off the wire, but it also dropped the object's own
    ``null`` values, so a buyer's ``{"a": null, "b": 1}`` came back as
    ``{"b": 1}``. An opaque object has no unset fields, so every key it holds
    is data. Keys the caller excluded by name stay excluded; nested values are
    plain JSON, which pydantic already dumps with their nulls.

    **THE DECLARED FIELDS ARE PASSED THROUGH AND NOT REBUILT, which is what lets this run
    for a model that has BOTH fields and extras.**  It used to return a dict assembled from
    ``extra`` alone, which is lossless only for a model whose every key IS an extra -- the
    fieldless opaque object it was written for, and the only shape that reached it while
    ``exclude_none`` was something a caller had to pass.  With the absence rule moved to
    the model, :meth:`AdCPBaseModel.model_dump` defaults ``exclude_none=True`` again, so a
    model that declares fields AND allows extras now reaches this on every plain dump --
    and the old assembly would have returned ONLY its extras, dropping every declared field
    from the payload.

    The extras keep ``extra``'s own order and the declared keys keep theirs, so a fieldless
    object's output is byte-identical to what the assembly produced.
    """
    include, exclude = info.include, info.exclude
    kept: dict[str, Any] = {key: item for key, item in value.items() if key not in extra}
    for key, item in extra.items():
        if key in value:
            kept[key] = value[key]
        elif (
            item is None
            and (include is None or key in include)
            and (exclude is None or key not in exclude)
        ):
            kept[key] = None
    return kept


#: The context key :meth:`AdCPBaseModel.model_dump` sets when the CALLER asked for nulls,
#: read by :func:`_restore_supplied_nulls` at every depth.
#:
#: **A CONTEXT AND NOT A FLAG, because the flag is invisible.**  Pydantic's own default for
#: ``exclude_none`` is ``False``, so ``info.exclude_none`` reads ``False`` for a plain
#: ``model_dump()`` AND for a deliberate ``model_dump(exclude_none=False)`` -- the two
#: dumps §2's row and ``OmittedWhenNone``'s contract have to separate.  Only the METHOD can
#: see the difference, because only the method sees ``kwargs``, and only a serializer runs
#: at depth.  ``context`` is the one channel that carries a fact from the first to the
#: second: ``model_dump(context=...)`` is handed to every nested model's serializer as
#: ``info.context``.
#:
#: Namespaced, and merged into a caller's own context rather than replacing it: the context
#: is the adopter's channel too (``docs/extending-types.md``), and a dump that discarded
#: theirs to carry ours would break a custom serializer to fix a null.
_SUPPLIED_NULLS: Final = "adcp.keep_supplied_nulls"


def _asking_for_nulls(kwargs: dict[str, Any]) -> dict[str, Any]:
    """``kwargs`` with :data:`_SUPPLIED_NULLS` set where the caller asked for nulls.

    The PRESENCE of ``exclude_none=False`` and not its value, for the reason
    :data:`_SUPPLIED_NULLS` gives.  ``exclude_none=True`` is a veto and sets nothing;
    absent is the default dump and sets nothing.
    """
    if kwargs.get("exclude_none", True) is not False:
        return kwargs
    context = kwargs.get("context")
    kwargs["context"] = {
        **(context if isinstance(context, dict) else {}),
        _SUPPLIED_NULLS: True,
    }
    return kwargs


#: ``{model class: (the required fields, the optional fields)}``, each as a tuple of
#: ``(attribute name, alias or None)`` -- :func:`_the_absence_rule`'s only lookup.
#:
#: **ONE ENTRY PER MODEL, WHICH IS THE WHOLE POINT OF THE RULE LIVING HERE.**  What this
#: replaces is 7,720 ``FieldInfo`` markers each carrying ``exclude_if=<python callable>``,
#: which pydantic-core invoked PER FIELD PER DUMP.  Requiredness does not vary between two
#: dumps of one class, so it is computed once and read thereafter.
#:
#: **FILLED LAZILY AND NOT AT ``__pydantic_init_subclass__``, because the fields are not
#: final then.**  ``_ergonomic``, ``_forward_compat``, ``canonical_creative`` and ``aliases``
#: all edit ``model_fields`` AT IMPORT (see CLAUDE.md's note on deferring their rebuild), so
#: a table built when the class body finished would describe fields that have since been
#: retyped, re-defaulted or made required.  Every one of those patchers runs at import and
#: every dump happens after it, so first-dump is the earliest point the answer is stable.
_ABSENCE_RULE: Final[dict[type, tuple[tuple[tuple[str, str | None], ...], ...]]] = {}


def _the_absence_rule(
    model: BaseModel, value: dict[str, Any], info: SerializationInfo
) -> dict[str, Any]:
    """§2's dump row, applied ONCE PER MODEL: *the dump omits ``None`` UNLESS the document
    requires the property*.

    **WHAT THIS REPLACES, AND WHY A COUNT OF MARKERS WAS THE WRONG SHAPE.**  The rule used
    to be carried by a marker on every optional field in the tree --
    the emitted tree's ``OmittedNotNull``, 7,720 occurrences across 663 modules -- whose
    serialisation half was ``exclude_if=<a Python function>``.  Measured on
    ``get_media_buy_delivery_response.MediaBuyDeliveriesItemByPackageItem`` (134 fields, 129
    of them marked, 15,000 dumps): **6.95 us for the per-field callables against 3.69 us for
    pydantic's native path at byte-identical output**, a 1.88x tax on a rule that is one
    sentence about the model.  The owner's ruling, 2026-11-20: *"we should not use omitted
    not null because it degrades the developer experience and instead we are using strict
    validate for these and similar purposes."*

    **THE RULE IS UNCHANGED AND ONLY ITS CARRIER MOVED.**  Requiredness is the key, exactly
    as the markers' own emitter decided it (``codegen.render._field``, where the two markers'
    union is ``not decided.required`` and nothing else), and ``is_required()`` is a faithful
    reading of the DOCUMENT's ``required`` over this tree -- measured, not assumed:
    ``python -m survey absence_rule --required`` grades published ``required`` against it
    over 19,053 fields and reports 19,053 agreeing.

    **IT FIXES UP IN WHICHEVER DIRECTION PYDANTIC WENT, which is what makes it correct
    rather than merely fast.**  ``exclude_none`` is a dump-wide flag this method cannot
    assume, because a dump driven from a plain ``BaseModel`` parent, or from pydantic-core
    serialising this model as a nested value, never passes through
    :meth:`AdCPBaseModel.model_dump`:

        info.exclude_none is True   pydantic dropped EVERY None  -> put back the REQUIRED ones
        info.exclude_none is False  pydantic kept EVERY None     -> take off the OPTIONAL ones

    Both branches state the same rule, so the OUTPUT does not depend on which path was
    taken and only the speed does.  :meth:`AdCPBaseModel.model_dump` defaults the flag to
    ``True`` so the common dump takes the native path and this loop has almost nothing to
    do; a caller who passes ``exclude_none=False`` gets the slower branch and the same
    bytes.

    **THE ``True`` BRANCH IS WHY THE NATIVE PATH IS SAFE AT ALL.**  ``exclude_none=True``
    alone drops a ``None`` by MODEL, so a property the document REQUIRES has no way to keep
    one -- the defect that moved the rule onto the fields in the first place: eight pairs
    dumped a payload their own document refuses on ``required``, ``OptionsItem({"value":
    None})`` dumping ``{}`` against ``required: ["value"]``, ``WarningsItem`` losing
    ``field``, ``ReplaceTargetingValue`` losing ``applied``.  A required key cannot be
    absent, which is what ``required`` means.  This restores exactly those, which is a loop
    over the required fields and is empty for most models.

    **EXTRAS ARE NOT TOUCHED BY EITHER BRANCH.**  An extra has no field, so it has no
    requiredness and this rule says nothing about it -- and the ``None`` in it came from the
    payload rather than from this SDK's spelling of absence.  Under the native path pydantic
    drops those too, which is :func:`_keep_opaque_nulls`' subject and not this one's; the
    serializer calls both.

    ``include``/``exclude``/``by_alias`` are honoured the way
    :func:`_restore_supplied_nulls` honours them -- a field the caller excluded by name
    stays excluded, a field ``Field(exclude=True)`` removed is never restored, and the key is
    the wire spelling under ``by_alias`` -- because this runs beside that function on the
    same dict and the two must not disagree about a key.

    ``__dict__`` and not ``getattr``, for :func:`adcp.types._runtime.supplied`'s measured
    reason: §6's ``deprecated`` row renders ``Field(deprecated=True)``, pydantic implements
    it as a descriptor that warns on ATTRIBUTE ACCESS, and this SDK walking its own fields
    raised 64,261 ``DeprecationWarning``s in one grade run.
    """
    cls = type(model)
    known = _ABSENCE_RULE.get(cls)
    if known is None:
        fields = cls.model_fields
        known = (
            tuple(
                (name, field.alias)
                for name, field in fields.items()
                if field.is_required() and not field.exclude
            ),
            tuple(
                (name, field.alias)
                for name, field in fields.items()
                if not field.is_required() and not field.exclude
            ),
        )
        _ABSENCE_RULE[cls] = known
    required, optional = known
    include, exclude = info.include, info.exclude

    if info.exclude_none:
        for name, alias in required:
            if model.__dict__.get(name, False) is not None:
                continue
            if (include is not None and name not in include) or (
                exclude is not None and name in exclude
            ):
                continue
            value.setdefault(alias if alias and info.by_alias else name, None)
        return value

    for name, alias in optional:
        key = alias if alias and info.by_alias else name
        if key in value and value[key] is None:
            del value[key]
    return value


def _restore_supplied_nulls(
    model: BaseModel, value: dict[str, Any], info: SerializationInfo
) -> dict[str, Any]:
    """Put back an explicit ``null`` the document admits, where the caller asked for nulls.

    **THE ONE THING ``exclude_if`` CANNOT EXPRESS, and the reason this is a step after the
    handler rather than a third marker.**  :data:`adcp.types._base.OmittedWhenNone` sits on
    an optional property whose document ADMITS ``null``, and it owes two things that pull
    opposite ways: §2's dump row omits a ``None`` there, because serialisation keys on
    ``required`` and the property is not required -- and the document gives an explicit
    ``null`` its own meaning, which ``core/targeting-input.json`` states outright: *"Each
    known dimension has three states: omission inherits the product default on create or
    leaves the stored dimension unchanged on update; null explicitly suppresses"*.  Three
    states; ``exclude_if`` is handed the ``None`` and nothing else, so it cannot tell the
    second from the third.

    **THE DISCRIMINATOR IS THE CALLER'S OWN ``exclude_none=False``**, carried down as
    :data:`_SUPPLIED_NULLS` because the flag itself is invisible here (that constant says
    why).  So:

        the caller passed exclude_none=False   ->  a SUPPLIED null is KEPT
        a plain dump, or exclude_none=True     ->  omitted, as before

    ``tests/test_targeting_overlay_compat.py`` is what states this rather than a preference,
    and it states it as a pair: for a property whose document REFUSES ``null`` a ``None`` is
    left off *"even under ``exclude_none=False``"*, and for one whose document ADMITS it the
    mutation input keeps it.  Both halves now hold, where before the split the predicate the
    test branches on answered the same thing for both and only the first half was reachable.
    ``OmittedWhenNone``'s own words for the same contract: a property whose document admits
    ``null`` *"keeps every ``null`` it ever wrote"*.

    A dump the caller did not narrow is unchanged, which is §2's row: *"an optional one is
    omitted whatever its type admits"*.  The two callers that need the three states ask for
    nulls already and say why in their own words --
    :meth:`AdCPBaseModel.model_dump_as_received` ("keeps an explicit ``null`` on a property
    whose schema admits one") and ``decisioning.handler._to_store_dict``'s ``patch`` shape
    ("Explicit nulls survive where the schema admits ``null`` ... but fields the caller
    never mentioned are *dropped*") -- and neither got it, because the omission had moved to
    the field where no dump flag reaches.

    ``model_fields_set`` is the second half of the rule: a property the caller never
    mentioned is absence under every reading, so an UNSET ``None`` is never restored
    whatever the flags, and restoring it would invent the one command the document
    distinguishes.

    ``omits_none`` and never ``omits_null``: the first is the property whose document admits
    a ``null``, the second the property whose document refuses one, and the two were ONE
    predicate until the markers became two objects (``adcp-client-python-hsht``).  A
    required property carries no marker at all, keeps its ``null`` through pydantic itself
    and is already in ``value`` -- which is why ``setdefault`` is the write and not an
    assignment, and why a field the caller excluded by name stays excluded.

    ``__dict__`` and not ``getattr``, for ``_runtime.supplied``'s measured reason: §6's
    ``deprecated`` row renders ``Field(deprecated=True)``, pydantic implements it as a
    descriptor that warns on ATTRIBUTE ACCESS, and this SDK walking its own fields raised
    64,261 ``DeprecationWarning``s in one grade run.
    """
    context = info.context
    if not isinstance(context, dict) or not context.get(_SUPPLIED_NULLS):
        return value
    from adcp.types._base import omits_none

    include, exclude = info.include, info.exclude
    fields = type(model).model_fields
    for name in model.__pydantic_fields_set__:
        declared = fields.get(name)
        if declared is None or not omits_none(declared):
            continue
        if model.__dict__.get(name, False) is not None:
            continue
        if (include is not None and name not in include) or (
            exclude is not None and name in exclude
        ):
            continue
        value.setdefault(declared.alias if declared.alias and info.by_alias else name, None)
    return value


class AdCPBaseModel(BaseModel):
    """Base model for AdCP types with spec-compliant serialization.

    Defaults to ``extra='ignore'`` so unknown fields from newer spec
    versions are silently dropped rather than causing validation
    errors. Generated types whose schemas set
    ``additionalProperties: true`` override this with ``extra='allow'``
    in their own ``model_config``.

    Set ``ADCP_STRICT_VALIDATION=1`` in the environment (``"1"``,
    ``"true"``, ``"yes"``, ``"on"`` are accepted) to flip the default
    to ``extra='forbid'``. Use this during spec upgrades to catch
    silently-dropped renamed fields in tests. See :func:`_resolve_extra_policy`.

    .. important::
       The env var is resolved **once at module import time**. Set it
       in your shell or CI environment **before** ``import adcp`` runs
       — mutating ``os.environ["ADCP_STRICT_VALIDATION"]`` after the
       first ``adcp`` import has no effect on already-imported model
       classes (they captured the policy at class-body evaluation).

    Consumers who want per-model strict validation can override
    ``model_config`` on their subclass.
    """

    # ``defer_build=True`` skips building each model's pydantic-core
    # validator/serializer at class-definition time. With ~700 generated model
    # modules, eager builds dominate ``import adcp`` memory; deferring means each
    # model's core schema is built lazily on first validate/serialize, so only
    # the handful of models actually used are paid for.
    #
    # ``serialize_by_alias`` and ``validate_by_name`` are #1615: A DUMP MUST WRITE A KEY
    # THE SCHEMA ADMITS, and for an aliased field the Python name is never one. The
    # compiler aliases a wire key that is not a Python identifier, and measured over the
    # emitted tree that is **31 fields of 2,643 classes, 7 distinct pairs** -- ``schema_``
    # -> ``$schema`` (19), ``pass_`` -> ``pass``, ``from_`` -> ``from``, ``id`` ->
    # ``$id``, ``f_2xl`` -> ``2xl``, ``media_buy`` -> ``media-buy``, ``truncation`` ->
    # ``_truncation``. There is no camel-case or stylistic aliasing in the set, so every
    # one of the 31 is a key the document states one way and Python can spell only
    # another: a default dump without the alias emitted ``field_schema``, which no
    # document admits anywhere.
    #
    # On the CONFIG and not as ``model_dump(by_alias=True)``, which is where this was
    # missing from. ``model_dump_as_received`` sets the kwarg and the plain ``model_dump``
    # never did, so the SDK's own wire paths were correct and an adopter dumping a model
    # themselves was not -- which is the whole of what #1615 reports. A config entry also
    # reaches ``model_dump_json`` and every nested model without either having to
    # re-set it, and an explicit ``by_alias=False`` from a caller still wins.
    #
    # ``validate_by_name`` keeps the Python spelling accepted on the way IN.
    # ``validate_by_alias`` defaults true, so both spellings construct and neither
    # becomes the only one -- an adopter holding ``{"schema_": ...}`` from an earlier SDK
    # is not broken by the dump changing.
    model_config = ConfigDict(
        extra=_EXTRA_POLICY,
        defer_build=True,
        serialize_by_alias=True,
        validate_by_name=True,
    )

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        super().__pydantic_init_subclass__(**kwargs)
        # The deferred build's placeholders, made to build on instance access
        # as well (see ``_DeferredValSer``). A subclass that overrides this
        # hook must call ``super()``.
        _install_deferred_valsers(cls)

    @classmethod
    def __get_pydantic_json_schema__(
        cls, core_schema_: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> Any:
        """**THE PUBLISHED CONTRACT: an optional property is published AS ITS DOCUMENT TYPES
        IT, with no ``null`` arm.**  One hook per model, replacing 7,720 per-field markers.

        **THIS IS THE THIRD HALF OF ``OmittedNotNull`` AND THE ONLY ONE THAT SURVIVES AS
        BEHAVIOUR.**  That marker's validation half was a ``json_or_python`` core schema
        whose JSON branch had the null arm struck, and pydantic derives
        ``model_json_schema()`` from exactly that branch -- so the marker silently decided
        the PUBLISHED type as well as what ``model_validate_json`` accepted.  Deleting it
        republishes every optional non-nullable property as ``anyOf: [T, null]``:
        **measured, 13,717 fields over 1,834 models, +98,356 bytes**
        (``python -m survey absence_rule --published``).

        **AND THAT HALF IS NOT THE ONE THE REMOVAL WAS ABOUT.**  The owner's reasons are
        developer experience and speed, and a published schema is neither an annotation a
        developer reads nor a callable a dump invokes -- this runs only when something asks
        for the rendering.  What it protects is stated by
        ``tests_emit/test_a_none_is_absence_and_a_null_is_not.py``'s own clause: *"what a
        consumer's codegen and every schema comparison read is this rendering, so a null arm
        appearing here would be the model publishing a fact its document does not state"*.
        ``adcp.server.mcp_tools`` puts these documents on the MCP wire as tool definitions,
        where an advertised ``null`` arm tells an agent it may send a value the document
        refuses -- and ``tests/test_discovery_payload_size.py`` grades their size against a
        buyer's response budget the whole surface already nearly fills.

        So the ACCEPTED SET widens (``strict_validate`` carries the refusal now, which is
        the ruling) and the PUBLISHED set does not move.  The two are different questions
        and only the first was delegated.

        :func:`adcp.types._base.omits_null` decides which properties, so this reads the same
        derived predicate every other reader does and no list is maintained here.  The hook
        never raises: a model whose rendering cannot be resolved is published unchanged,
        because a published schema that is slightly wide is recoverable and an exception
        from ``model_json_schema()`` is not.
        """
        schema = handler(core_schema_)
        try:
            resolved = handler.resolve_ref_schema(schema)
            properties = resolved.get("properties")
            if not isinstance(properties, dict):
                return schema
            from adcp.types._base import omits_null

            for name, field in cls.model_fields.items():
                if not omits_null(field):
                    continue
                for key in (field.alias, name):
                    node = properties.get(key) if key else None
                    if isinstance(node, dict):
                        properties[key] = _without_a_null_arm(node)
        except Exception:  # pragma: no cover - a rendering this cannot resolve
            return schema
        return schema

    # Pydantic derives serialization JSON Schema from the model fields only when
    # this serializer's return is unannotated. Even ``-> Any`` erases the shape.
    @model_serializer(mode="wrap")
    def _notification_config_wire_defaults(  # type: ignore[no-untyped-def]
        self, handler: SerializerFunctionWrapHandler, info: SerializationInfo
    ):
        """Retain the unrelated product default only for product subscriptions.

        Reporting capability defaults and tier validation live in their own
        generated models; this wrapper does not mask reporting attributes.

        Also keeps an opaque object's ``null`` values (see
        :func:`_keep_opaque_nulls`) and, on a dump narrowed to what the caller
        SUPPLIED, an explicit ``null`` the document admits (see
        :func:`_restore_supplied_nulls`).

        **The restoration is HERE and not in :meth:`model_dump` because a
        serializer is what fires at every nesting depth.**  Put on the method, it
        reached a top-level ``frequency_cap`` and not the
        ``packages[0].targeting_overlay.geo_countries`` one field below it:
        pydantic-core serialises a nested model through its serializer and never
        through its Python ``model_dump``, which is the same reason
        ``_keep_opaque_nulls`` is called from here.
        """
        value = handler(self)
        if not isinstance(value, dict):
            return value
        extra = self.__pydantic_extra__
        if extra and info.exclude_none:
            # **EVERY MODEL WITH EXTRAS AND NOT ONLY THE FIELDLESS ONE**, which widened when
            # the absence rule moved here.  ``exclude_none`` used to be something only a
            # CALLER passed, so the one shape that met it was the opaque object; now
            # :meth:`model_dump` defaults it to ``True``, so a model that declares fields
            # AND allows extras meets it on every plain dump -- and its extras' ``null``s
            # are the payload's own, which no rule of §2 says to drop.
            value = _keep_opaque_nulls(value, extra, info)
        value = _the_absence_rule(self, value, info)
        value = _restore_supplied_nulls(self, value, info)
        # Bundled schemas can rename or inline the same wire shape. Match its
        # declared fields rather than generated class/module names; supplied
        # values still come exclusively from this instance's fields-set.
        fields = type(self).model_fields
        if {"subscriber_id", "url", "event_types", "product_payload_view"} <= fields.keys():
            events = getattr(self, "event_types", ())
            if "product_payload_view" not in self.model_fields_set and not any(
                str(getattr(e, "value", e)).startswith("product.") for e in events
            ):
                value.pop("product_payload_view", None)
        return value

    def model_dump(self, **kwargs: Any) -> dict[str, Any]:
        # ``serialize_as_any=True`` makes Pydantic dispatch on the runtime type of
        # nested values rather than the declared schema, so subclass
        # ``@model_serializer`` overrides fire from a base-typed parent field. Combined
        # with ``Field(exclude=True)`` on internal fields (which already works at every
        # nesting depth), this removes the parent-side ``model_dump`` boilerplate that
        # adopters previously needed to write per response type. See
        # docs/extending-types.md.
        # **THE `None` OMISSION IS THE MODEL'S AND NOT THE FIELD'S** (§2 "`None` is absence
        # and `null` is a value", the dump row and its one exception), carried by
        # `_the_absence_rule` in the serializer above -- which is where its reasoning and
        # its measurements live.
        #
        # `exclude_none=True` is set here so the COMMON dump takes pydantic's native Rust
        # path: it never builds the `None` entries the rule would have to take off again,
        # which is the 6.95 us -> 3.69 us the removal of 7,720 per-field `exclude_if`
        # callables bought. On its own this flag drops a `None` by MODEL, so a property the
        # document REQUIRES would have no way to keep one -- the defect that once moved the
        # rule onto the fields: eight pairs dumped a payload their own document refuses on
        # `required`, `OptionsItem({"value": None})` dumping `{}` against
        # `required: ["value"]`, `WarningsItem` losing `field`, `ReplaceTargetingValue`
        # losing `applied`. `_the_absence_rule` puts exactly those back, at every nesting
        # depth, because a serializer is what fires at depth and this method is not.
        #
        # `setdefault` and not an assignment: a caller who passes `exclude_none=False` is
        # asking for the other branch of the same rule and gets the same bytes more slowly
        # (and, through `_asking_for_nulls`, keeps a SUPPLIED null the document admits).
        if "serialize_as_any" not in kwargs:
            kwargs["serialize_as_any"] = True
        kwargs.setdefault("exclude_none", True)
        try:
            return super().model_dump(**kwargs)
        except (TypeError, PydanticSerializationError) as exc:
            if "MockValSer" not in str(exc):
                raise
            _build_deferred_serializers(self, set())
            return super().model_dump(**kwargs)

    def model_dump_as_received(self, **kwargs: Any) -> dict[str, Any]:
        """The document this model was parsed from, as JSON values.

        ``model_dump(mode="json")`` emits every field, so a property the wire
        omitted comes back carrying the schema default the generator wrote
        into the field (``sandbox: false``, ``timezone: "inventory_local"``),
        and an explicit ``null`` the schema admits is dropped by
        ``exclude_none``. A reader treats those as the same document; a
        digest does not. ``core/canonical-proposal.json`` binds
        ``terms_digest`` to the JCS form of ``commercial_terms`` *as declared*,
        and a buyer recomputing it over a default dump gets a mismatch whenever
        the seller left a defaulted property out (#1613).

        This dump leaves off every field the document did not set
        (``exclude_unset``), keeps an explicit ``null`` on a property whose
        schema admits one (``exclude_none=False``; a property the schema
        refuses ``null`` on is left off by its own :data:`NoExplicitNull`
        exclusion either way), and writes wire names (``by_alias``). With the
        wire-preserving scalar types (:mod:`adcp.types._wire`), a schema-valid
        document that reached the model round-trips byte-for-byte under RFC
        8785 -- except for a property the model never held, which
        ``extra='ignore'`` dropped on input (#1614).
        ``tests/conformance/test_wire_round_trip.py`` holds every digest- and
        echo-covered schema to that, with no allowlist.

        For a model built in Python the result is exactly the fields the
        caller set, in the deterministic forms the wire types document.
        """
        kwargs.setdefault("mode", "json")
        kwargs.setdefault("exclude_unset", True)
        kwargs.setdefault("exclude_none", False)
        kwargs.setdefault("by_alias", True)
        # **THE RESTORATION IS THIS METHOD'S AND NOT ``model_dump``'S**, which is narrower
        # than it looks and is the whole of what `adcp-client-python-hsht` leaves open.
        # This dump's contract is the document it was PARSED FROM -- a digest over
        # `commercial_terms` *as declared* (#1613) -- so a `null` the wire sent and the
        # document admits has to survive it or the digest is computed over a different
        # document.  A plain `model_dump` keeps §2's dump row untouched: the two tests in
        # `tests/test_targeting_overlay_compat.py` disagree about what an
        # `exclude_none=False` dump owes there (see `is_no_explicit_null`), and widening
        # the restoration to every caller would pick a side of a question that is the
        # owner's.
        return self.model_dump(**_asking_for_nulls(kwargs))

    def model_dump_json(self, **kwargs: Any) -> str:
        # §2's dump row, by MODEL and not by field -- see `model_dump` above, whose
        # `exclude_none` default this matches so the two dumps cannot write different
        # payloads for one instance.
        if "serialize_as_any" not in kwargs:
            kwargs["serialize_as_any"] = True
        kwargs.setdefault("exclude_none", True)
        try:
            return super().model_dump_json(**kwargs)
        except (TypeError, PydanticSerializationError) as exc:
            if "MockValSer" not in str(exc):
                raise
            _build_deferred_serializers(self, set())
            return super().model_dump_json(**kwargs)

    def model_summary(self) -> str:
        """Human-readable summary for protocol responses.

        Returns a standardized human-readable message suitable for MCP tool
        results, A2A task communications, and REST API responses.

        **THE FORMATTER IS FOUND BY SUBJECT AND NOT BY SPELLING.** The registry's
        keys are upstream's published class names and the object answering here
        is ours, named from its own document, so the subject is asked first:
        :func:`_subject_message_registry` resolves each of upstream's words
        through the alias table once and keys the formatters on
        ``__adcp_schema__``. The class-name lookup is kept behind it for an
        object that states no subject -- one of upstream's own hand-written
        classes, or a model built outside the generated tree -- which is the
        behaviour this module shipped with.

        For types without a registered formatter, returns a generic message with
        the class name. **That fallback is CORRECT and is not a miss**: a type
        with no formatter registered for it has no message to give, and the
        generic form is what upstream answers.
        """
        subject = getattr(self, "__adcp_schema__", None)
        if subject is not None:
            formatter = _subject_message_registry().get(subject)
            if formatter:
                return formatter(self)
        formatter = _RESPONSE_MESSAGE_REGISTRY.get(self.__class__.__name__)
        if formatter:
            return formatter(self)
        return f"{self.__class__.__name__} response"


class RegistryBaseModel(BaseModel):
    """Base model for registry API types.

    Uses ``extra='allow'`` so that new fields from the registry API
    are preserved rather than dropped. This differs from AdCPBaseModel
    which defaults to ``extra='ignore'`` for protocol types.
    """

    model_config = ConfigDict(extra="allow")


def _version_envelope() -> type[BaseModel]:
    """The generated ``AdcpVersionEnvelope`` class, imported on first use.

    Deferred because every generated module imports this one: a module-level import
    of the generated tree here would be a cycle.
    """
    from adcp.types.domains.core.version_envelope import AdcpVersionEnvelope

    return AdcpVersionEnvelope


def _protocol_envelope() -> type[BaseModel]:
    """The generated ``ProtocolEnvelope`` class, imported on first use (see above)."""
    from adcp.types.domains.core.protocol_envelope import ProtocolEnvelope

    return ProtocolEnvelope


class _AdcpMessage:
    """What an AdCP task request and an AdCP task response have in common.

    A MARKER: it declares no fields and is not a ``BaseModel``. A field here would land
    on every task message's wire type -- ``adcp_version`` would appear on
    ``ValidateInputRequest``, whose schema declares no version fields at all, inventing
    a spec field. So the version pins are read through accessors, which answer from the
    instance dict and return ``None`` for a tool that declares nothing.

    METHODS, not properties: pydantic does not let a model field shadow a property of
    the same name. The value is stored and ``model_dump`` shows it, but attribute access
    returns the property -- so every tool that declares a ``context`` would read ``None``,
    silently. The production precedent for the whole shape is the Prebid Sales Agent's
    ``BuyerRequest`` mixin (``src/core/schemas/_base.py``).

    The three field classifiers answer "which stratum does this field belong to" from
    the MRO rather than a per-class table: fields stay flat, exactly as on the wire, and
    provenance is which ancestor declared them. A class with no envelope ancestry
    answers the empty set -- degraded, but it cannot be wrong, and the answer changes by
    itself when the schema starts composing the envelope.
    """

    if TYPE_CHECKING:
        # DECLARED, not inherited. Every concrete AdCP message class is a pydantic model
        # by construction of the marker-insertion pass, so these members always exist --
        # and declaring them is what makes ``type[AdcpRequest]`` usable in a typed
        # registry without a cast. Inheriting ``BaseModel`` to say the same thing would
        # make the marker a model in its own right, which is exactly what it must not be.
        @classmethod
        def model_validate(cls, obj: Any, **kwargs: Any) -> Self: ...

        def model_dump(self, **kwargs: Any) -> dict[str, Any]: ...

        def model_dump_json(self, **kwargs: Any) -> str: ...

    @classmethod
    def _stratum_fields(cls, ancestor: type[BaseModel]) -> frozenset[str]:
        """The fields this class declares that ``ancestor`` also declares.

        Empty unless this class actually descends from ``ancestor``: a schema that
        inlines ``adcp_version`` rather than composing the envelope shares the name but
        not the stratum, and the intersection alone would read it as composed.
        """
        if not issubclass(cls, ancestor):
            return frozenset()
        own = cast("type[BaseModel]", cls)
        return frozenset(own.model_fields) & frozenset(ancestor.model_fields)

    @classmethod
    def version_fields(cls) -> frozenset[str]:
        """The version-envelope fields on this message (empty without the ancestry)."""
        return cls._stratum_fields(_version_envelope())

    @classmethod
    def protocol_fields(cls) -> frozenset[str]:
        """The protocol-envelope fields on this message (empty without the ancestry).

        A ``status`` an arm narrows to a ``Literal`` is still the envelope's ``status``,
        and a body-level ``context`` is still the envelope's ``context`` -- the spec says
        the envelope declaration is authoritative -- so matching by name is the tie-break,
        not an approximation of one. ``errors[]`` is a different field from ``adcp_error``
        by design and stays payload.
        """
        return cls._stratum_fields(_protocol_envelope())

    @classmethod
    def payload_fields(cls) -> frozenset[str]:
        """The tool's own fields: everything neither envelope declared.

        Excludes the version pins, which ARE payload on the wire ("this envelope is part
        of the payload itself"), because a caller composing a DataPart or an audit record
        wants tool arguments only. A caller who wants both unions the two sets.
        """
        own = cast("type[BaseModel]", cls)
        return frozenset(own.model_fields) - cls.version_fields() - cls.protocol_fields()


class AdcpRequest(_AdcpMessage):
    """The request message of a task in the pinned bundle's task registry.

    A consumer holding one can resolve its account, decide at-most-once, echo its
    context and negotiate version -- the whole transport-boundary job -- before knowing
    which tool it is. ``issubclass(model, AdcpRequest)`` is the registration-time proof
    that a model is spec-derived rather than a hand-written parallel: a field test passes
    for a forged model, descent does not.

    Each accessor returns the field's value, or ``None`` when this tool's schema declares
    no such field. Only 49 of the 87 request schemas declare an ``account`` and only 43 an
    ``idempotency_key``, so asking the request is what replaces
    ``getattr(req, "account", None)`` against ``Any`` at the boundary.
    """

    def get_account(
        self,
    ) -> AccountReference1 | AccountReference2 | CanonicalAccountReference | None:
        """The account this request names, or None when its schema declares none.

        The union is what the generated ``account`` fields actually hold, measured: 44
        request classes type it as the two ``core/account-ref.json`` arms directly (the
        ``AccountReference`` RootModel is unwrapped at the field by
        ``expose_account_reference_union_fields``, so naming the wrapper here would be a
        type no value ever has), and 8 as the ``CanonicalAccountReference`` root. The one
        inline declarer, ``compliance/comply-test-controller-request.json``, answers with
        its own generated ``Account`` through the same instance-dict read.
        """
        return self.__dict__.get("account")

    def get_idempotency_key(self) -> str | None:
        """The at-most-once key this request carries, or None when its schema declares none.

        Presence is the honest structural signal for write-versus-read: a read is
        idempotent by construction and takes no key. ``x-mutates-state`` is not a
        substitute -- it covers 44 of 87 schemas and contradicts the key in both
        directions on 2 schemas each way.
        """
        return self.__dict__.get("idempotency_key")

    def get_context(self) -> ContextObject | None:
        """The buyer's opaque ``context``, echoed unchanged onto whatever leaves."""
        return self.__dict__.get("context")

    def get_push_notification_config(self) -> PushNotificationConfig | None:
        """The webhook configuration this request asks for, or None (19 of 87 declare it)."""
        return self.__dict__.get("push_notification_config")

    def get_adcp_version(self) -> str | None:
        """The release this buyer pins, or None when it pinned none.

        Answers from the instance dict, so it still answers for a schema that inlines the
        field without composing the envelope -- the one case ``version_fields()`` reports
        empty.
        """
        return self.__dict__.get("adcp_version")

    def get_adcp_major_version(self) -> int | None:
        """The major this buyer pins (deprecated through 3.x), or None."""
        return self.__dict__.get("adcp_major_version")


class AdcpResponse(_AdcpMessage):
    """The response message of a task in the pinned bundle's task registry.

    A consumer holding one can route on task state, pick up an async ``task_id``, split
    envelope from payload and log uniformly, before knowing which tool answered. Which
    makes one generic poll-to-terminal loop possible for all 77 tasks, where today each
    arm has no common type at all.
    """

    def get_status(self) -> TaskStatus | None:
        """The AdCP task state the seller asserted, or None.

        None only for the 10 task responses whose schemas do not compose
        ``core/protocol-envelope.json``, against the envelope's own "REQUIRED on every
        task response envelope" -- a residue this SDK cannot invent its way out of.
        """
        return self.__dict__.get("status")

    def get_task_id(self) -> str | None:
        """The async operation identifier, present when the task needs polling."""
        return self.__dict__.get("task_id")

    def get_context(self) -> ContextObject | None:
        """The caller's ``context``, echoed back byte-for-byte."""
        return self.__dict__.get("context")

    def get_adcp_error(self) -> Error | None:
        """The envelope-level typed error for a fatal task failure, or None.

        The payload's ``errors[]`` array is a different field by design and is read from
        the concrete arm; the two MUST be treated as distinct by name.
        """
        return self.__dict__.get("adcp_error")

    def get_message(self) -> str | None:
        """The human-readable summary of the result, or None."""
        return self.__dict__.get("message")

    def get_replayed(self) -> bool | None:
        """True when this answer came from the idempotency cache.

        ``False`` when the response declares the field and was executed fresh, ``None``
        when the tool's schema does not declare it -- absence stays distinguishable from
        a negative answer.
        """
        return self.__dict__.get("replayed")
