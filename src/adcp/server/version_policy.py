"""Per-server selection of installed AdCP wire contracts."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from adcp._version import (
    _ADCP_VERSION_ALIASES,
    ADCP_MAJOR_VERSION,
    normalize_to_release_precision,
    parse_adcp_major_version,
    resolve_adcp_version_alias,
)
from adcp.exceptions import ConfigurationError
from adcp.validation.envelope import SUPPORTED_WIRE_VERSIONS, served_version_aliases
from adcp.validation.schema_loader import list_validator_keys

VersionAliases = Mapping[str, str]
"""``serve(version_aliases=...)``: extra wire version -> the release served for it."""


class ServedVersions(tuple[str, ...]):
    """A server's frozen served-version selection and its wire aliases.

    It is the tuple of wire versions the server accepts, alias keys
    included, so it travels wherever ``supported_versions`` does. The
    server's own alias map is :attr:`aliases`. :attr:`explicit` is ``False``
    when the adopter passed ``version_aliases`` without ``supported_versions``:
    the server then serves the SDK default set plus the aliases, and keeps
    the default behavior wherever an explicit selection changes it (the
    handler's release and the advertised version list).

    Build it with :func:`resolve_supported_versions`; the constructor does
    not validate.
    """

    _aliases: tuple[tuple[str, str], ...]
    explicit: bool

    def __new__(
        cls,
        versions: Iterable[str],
        *,
        aliases: Mapping[str, str] | None = None,
        explicit: bool = True,
    ) -> ServedVersions:
        self = super().__new__(cls, versions)
        self._aliases = tuple((aliases or {}).items())
        self.explicit = explicit
        return self

    @property
    def aliases(self) -> dict[str, str]:
        """This server's ``version_aliases`` (a copy): alias -> target release."""
        return dict(self._aliases)

    def __repr__(self) -> str:
        return (
            f"ServedVersions({tuple(self)!r}, aliases={self.aliases!r}, "
            f"explicit={self.explicit!r})"
        )


def explicit_selection(supported_versions: Sequence[str] | None) -> Sequence[str] | None:
    """The adopter's explicit selection, or ``None`` for the SDK default set.

    A :class:`ServedVersions` built only from ``version_aliases`` is the
    default set plus aliases; code whose behavior depends on an explicit
    choice (the handler's release, the advertised version list) treats it
    as no selection.
    """
    if isinstance(supported_versions, ServedVersions) and not supported_versions.explicit:
        return None
    return supported_versions


def served_versions_list(supported_versions: Sequence[str] | None) -> list[str]:
    """Every wire version the server accepts, aliases included.

    This is what ``VERSION_UNSUPPORTED`` reports in ``details.supported_versions``.
    """
    return list(SUPPORTED_WIRE_VERSIONS if supported_versions is None else supported_versions)


def default_adcp_version(
    adcp_version: str | None, supported_versions: Sequence[str] | None
) -> str | None:
    """The pin to resolve when a server restricts ``supported_versions``.

    An explicit ``adcp_version`` is returned as given. Otherwise, when the
    adopter lists the wire versions the server serves, the newest listed
    release is the pin: a server restricted to ``["3.2"]`` serves 3.2 even
    while the SDK's own default pin is a newer line. ``None`` keeps the SDK
    default when nothing is restricted.
    """
    supported_versions = explicit_selection(supported_versions)
    if adcp_version is not None or not supported_versions:
        return adcp_version
    from adcp._version import is_adcp_version_at_least, resolve_adcp_version

    newest: str | None = None
    for version in supported_versions:
        try:
            # Only a release this SDK can run on is a candidate: a
            # legacy-only selection (``["2.5"]``) keeps the SDK default.
            release = resolve_adcp_version(version)
        except ConfigurationError:
            continue
        if newest is None or is_adcp_version_at_least(release, newest):
            newest = release
    return newest


def handler_adcp_version_pin(handler: Any, explicit_version: str | None = None) -> str | None:
    """The trusted server pin: an explicit argument, else the handler's own.

    A handler declares its pin through ``get_adcp_version()`` or a
    ``_adcp_version`` attribute. ``None`` means the server has no pin of its
    own and inherits the SDK default.
    """
    if explicit_version is not None:
        return explicit_version
    if handler is None:
        return None
    getter = getattr(handler, "get_adcp_version", None)
    if callable(getter):
        try:
            candidate = getter()
        except Exception:
            candidate = None
        if isinstance(candidate, str):
            return candidate
    candidate = getattr(handler, "_adcp_version", None)
    return candidate if isinstance(candidate, str) else None


def resolve_application_adcp_version(
    handler: Any = None,
    *,
    adcp_version: str | None = None,
    supported_versions: Sequence[str] | None = None,
) -> str:
    """The release a server's handlers run on.

    Every dispatch path converts requests *to* this version before the
    handler runs and responses *from* it before they reach the buyer. It is
    the server's ``adcp_version`` pin when it has one, else the newest
    release in its ``supported_versions``, else the release packaged with
    the SDK. A handler composed by Decisioning carries both settings, so
    transports built on it agree without repeating them.

    Raises :class:`adcp.exceptions.ConfigurationError` when the pin is not
    a release this SDK can speak.
    """
    from adcp._version import resolve_adcp_version

    pin = handler_adcp_version_pin(handler, adcp_version)
    if supported_versions is None:
        supported_versions = getattr(handler, "_supported_adcp_versions", None)
    pin = default_adcp_version(pin, supported_versions)
    try:
        return resolve_adcp_version(pin)
    except ConfigurationError:
        # A frozen historical prerelease mount (``3.2.0-rc.1``) runs on that
        # exact bundle; it is served natively and never converted.
        if pin is not None:
            try:
                release = resolve_adcp_version_alias(normalize_to_release_precision(pin))
            except ValueError:
                raise ConfigurationError(f"adcp_version={pin!r} is not a valid version") from None
            if "-" in release and list_validator_keys(version=release):
                return release
        raise


def resolve_supported_versions(
    supported_versions: Sequence[str] | None,
    *,
    handler: Any = None,
    adcp_version: str | None = None,
    version_aliases: VersionAliases | None = None,
) -> tuple[str, ...] | None:
    """Freeze an explicit selection, checking routing, bundles and trusted pin.

    A handler created by Decisioning composition carries its selection to
    subsequent transport factories. Ordinary handlers retain the SDK defaults
    when no selection is supplied. The handler is never mutated here.

    ``version_aliases`` maps extra wire versions to a release this server
    serves (``{"3.3-rc.3": "3.3"}``). The result is then a
    :class:`ServedVersions` listing the selection (or the SDK default set)
    followed by the alias keys. A request claiming an alias is routed,
    validated and handled as its target release. Each key must be a
    release-precision prerelease of its target's own release line
    (``3.3-rc.3`` for ``3.3``) that the SDK does not already serve
    natively; each target must be a native 3.x release in the selection.
    A built-in alias may be restated with its own target.

    Passing a :class:`ServedVersions` back returns it unchanged, or merged
    with any further ``version_aliases``.
    """
    if supported_versions is None:
        supported_versions = getattr(handler, "_supported_adcp_versions", None)
    inherited: dict[str, str] = {}
    selection: tuple[str, ...] | None = None
    if isinstance(supported_versions, ServedVersions):
        if not version_aliases:
            return supported_versions
        inherited = supported_versions.aliases
        if supported_versions.explicit:
            selection = tuple(supported_versions)
    elif supported_versions is not None:
        if isinstance(supported_versions, (str, bytes)) or not isinstance(
            supported_versions, Sequence
        ):
            raise ConfigurationError(
                "supported_versions must be a non-empty sequence of wire versions"
            )
        selection = tuple(supported_versions)
        if not selection or any(not isinstance(version, str) for version in selection):
            raise ConfigurationError(
                "supported_versions must be a non-empty sequence of wire versions"
            )
        selection = tuple(dict.fromkeys(selection))
    added = _check_alias_mapping(version_aliases) if version_aliases else {}
    # Restating a built-in alias with its own target selects it natively.
    builtin = [alias for alias in added if alias in _ADCP_VERSION_ALIASES]
    aliases = {**inherited, **{key: value for key, value in added.items() if key not in builtin}}
    if selection is not None:
        selection = (*selection, *(alias for alias in builtin if alias not in selection))
    if not aliases:
        if selection is None:
            return None
        _check_native_selection(selection)
        _check_pin_in_selection(selection, adcp_version, aliases=None)
        return selection
    # An alias key listed in supported_versions is served through its alias.
    base = None if selection is None else tuple(v for v in selection if v not in aliases)
    return _build_served_versions(base, aliases, adcp_version=adcp_version, order=selection)


def _check_native_selection(versions: tuple[str, ...]) -> None:
    unsupported = [version for version in versions if version not in SUPPORTED_WIRE_VERSIONS]
    if unsupported:
        raise ConfigurationError(
            f"supported_versions contains unsupported wire versions {unsupported!r}; "
            f"choose from {list(SUPPORTED_WIRE_VERSIONS)!r}, or serve another wire "
            "version as an alias of one of them with version_aliases="
        )
    unavailable = []
    for version in versions:
        keys = list_validator_keys(version=version)
        if not any(key.endswith("::request") for key in keys) or not any(
            key.endswith("::sync") for key in keys
        ):
            unavailable.append(version)
    if unavailable:
        raise ConfigurationError(
            f"supported_versions requires installed schema bundles for {unavailable!r}"
        )


def _check_pin_in_selection(
    versions: tuple[str, ...], adcp_version: str | None, *, aliases: Mapping[str, str] | None
) -> None:
    if adcp_version is None:
        return
    try:
        pin = resolve_adcp_version_alias(normalize_to_release_precision(adcp_version), aliases)
    except ValueError as exc:
        raise ConfigurationError(f"adcp_version={adcp_version!r} is not a valid version") from exc
    if pin not in {resolve_adcp_version_alias(version, aliases) for version in versions}:
        raise ConfigurationError(
            f"adcp_version={adcp_version!r} is outside supported_versions={list(versions)!r}"
        )


def _check_alias_mapping(version_aliases: VersionAliases) -> dict[str, str]:
    """Shape-check ``version_aliases``; targets are checked against the selection."""
    if not isinstance(version_aliases, Mapping):
        raise ConfigurationError(
            "version_aliases must be a mapping of wire version to served release, "
            'e.g. {"3.3-rc.3": "3.3"}'
        )
    from adcp.compat.legacy import LEGACY_ADAPTER_VERSIONS

    checked: dict[str, str] = {}
    for alias, target in version_aliases.items():
        if not isinstance(alias, str) or not isinstance(target, str):
            raise ConfigurationError("version_aliases keys and values must be strings")
        try:
            normalized = normalize_to_release_precision(alias)
            major = parse_adcp_major_version(alias)
        except ValueError:
            raise ConfigurationError(
                f"version_aliases key {alias!r} is not a valid AdCP version"
            ) from None
        if normalized != alias:
            raise ConfigurationError(
                f"version_aliases key {alias!r} must be release precision ({normalized!r}): "
                "buyers' claims are normalized to release precision before lookup"
            )
        if major != ADCP_MAJOR_VERSION:
            raise ConfigurationError(
                f"version_aliases key {alias!r} targets major {major}; this SDK serves "
                f"AdCP {ADCP_MAJOR_VERSION}.x and cannot alias another major"
            )
        builtin = _ADCP_VERSION_ALIASES.get(alias)
        if builtin is not None and builtin != target:
            raise ConfigurationError(
                f"version_aliases key {alias!r} is a built-in alias of {builtin!r}; "
                f"it cannot be served as {target!r}"
            )
        if builtin is None and (
            alias in SUPPORTED_WIRE_VERSIONS or alias in LEGACY_ADAPTER_VERSIONS
        ):
            raise ConfigurationError(
                f"version_aliases key {alias!r} is a release this SDK serves natively; "
                "select it with supported_versions instead"
            )
        release_line = target.split("-", 1)[0]
        if "-" not in alias or alias.split("-", 1)[0] != release_line:
            # A stable key (3.4) or another line's prerelease (3.3-beta.1 for
            # 3.2) would advertise a release the server does not serve and
            # break the spec's downshift to the highest supported release.
            raise ConfigurationError(
                f"version_aliases key {alias!r} must be a prerelease of its target's "
                f"release line, e.g. {release_line + '-rc.1'!r} for {target!r}"
            )
        checked[alias] = target
    return checked


def _build_served_versions(
    base: tuple[str, ...] | None,
    aliases: dict[str, str],
    *,
    adcp_version: str | None,
    order: tuple[str, ...] | None = None,
) -> ServedVersions:
    """Combine a native selection (``None``: the SDK default) with its aliases."""
    from adcp.compat.legacy import LEGACY_ADAPTER_VERSIONS

    explicit = base is not None
    if base is not None:
        if not base:
            raise ConfigurationError(
                "supported_versions must list at least one natively served release "
                "besides its version_aliases keys"
            )
        _check_native_selection(base)
    native = base if base is not None else SUPPORTED_WIRE_VERSIONS
    targets = [
        version
        for version in native
        if version not in LEGACY_ADAPTER_VERSIONS
        and resolve_adcp_version_alias(version) == version
        and version not in aliases
    ]
    for alias, target in aliases.items():
        if target not in targets:
            raise ConfigurationError(
                f"version_aliases maps {alias!r} to {target!r}, which this server does not "
                f"serve natively; choose a target from {targets!r}"
            )
    served = list(order if order is not None else native)
    served.extend(alias for alias in aliases if alias not in served)
    selection = ServedVersions(served, aliases=aliases, explicit=explicit)
    if explicit:
        _check_pin_in_selection(tuple(selection), adcp_version, aliases=aliases)
    return selection


def enforce_selected_version(
    operation: str,
    payload: dict[str, Any],
    supported_versions: tuple[str, ...] | None,
    *,
    default: str | None,
) -> str | None:
    """Gate SDK tools which dispatch outside the general task caller."""
    if supported_versions is None:
        return None
    from adcp._version import resolve_adcp_version
    from adcp.exceptions import ADCPTaskError
    from adcp.types import Error
    from adcp.validation.envelope import UnsupportedVersionError, detect_wire_version

    aliases = served_version_aliases(supported_versions)
    try:
        version = detect_wire_version(payload, supported=supported_versions)
        version = version or default or resolve_adcp_version(None)
        version = resolve_adcp_version_alias(normalize_to_release_precision(version), aliases)
        if version not in {
            resolve_adcp_version_alias(value, aliases) for value in supported_versions
        }:
            raise UnsupportedVersionError(version, supported_versions)
    except UnsupportedVersionError as exc:
        raise ADCPTaskError(
            operation=operation,
            errors=[
                Error(
                    code="VERSION_UNSUPPORTED",
                    message=str(exc),
                    details={
                        "claimed_version": exc.wire_value,
                        "supported_versions": served_versions_list(supported_versions),
                    },
                )
            ],
        ) from exc
    return version


def project_supported_versions(
    response: dict[str, Any], supported_versions: tuple[str, ...] | None
) -> dict[str, Any]:
    """Copy capability metadata to match this server's accepted wire versions.

    An explicit selection replaces ``adcp.supported_versions`` (aliases
    included). Aliases served on the SDK default set are appended to the
    handler's own list, each only while its target is advertised.
    """
    if supported_versions is None:
        return response
    if explicit_selection(supported_versions) is None:
        adcp_block = response.get("adcp")
        if not isinstance(adcp_block, dict):
            return response
        advertised = adcp_block.get("supported_versions")
        if not isinstance(advertised, list):
            return response
        extra = [
            alias
            for alias, target in served_version_aliases(supported_versions).items()
            if target in advertised and alias not in advertised
        ]
        if not extra:
            return response
        projected = dict(response)
        projected["adcp"] = {**adcp_block, "supported_versions": [*advertised, *extra]}
        return projected
    projected = dict(response)
    adcp = dict(response.get("adcp") or {})
    adcp["supported_versions"] = list(supported_versions)
    adcp["major_versions"] = sorted(
        {int(version.split(".", 1)[0]) for version in supported_versions}
    )
    projected["adcp"] = adcp
    return projected
