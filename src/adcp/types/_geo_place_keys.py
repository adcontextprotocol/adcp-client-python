"""String keys for geographic place-system maps, independent of model import order."""

from __future__ import annotations

from typing import Annotated, cast

from pydantic import AfterValidator, AnyUrl, TypeAdapter, UrlConstraints
from typing_extensions import TypeForm

from adcp._deferred_adapters import deferred_adapter

#: **WHAT THIS MODULE PUBLISHES, AS A LITERAL** -- ``codegen/facade.producers`` enumerates a
#: publisher by this declaration and nothing else, so a module that binds public names and
#: states no ``__all__`` is advertised by no one.  ``_restored.py`` derived this list at
#: RUNTIME until 2026-11-22; with that module deleted the derivation had to become a
#: declaration, which is the owner's own "generate, don't derive" one level down.
__all__ = [
    "GeoPlaceSystemKey",
]

_REGISTERED_SYSTEMS = frozenset({"geonames", "google_ads", "microsoft_ads"})


@deferred_adapter
def _https_system_adapter() -> TypeAdapter[AnyUrl]:
    return TypeAdapter(
        cast(
            TypeForm[AnyUrl],
            Annotated[AnyUrl, UrlConstraints(allowed_schemes=["https"], host_required=True)],
        )
    )


def _validate_geo_system_key(value: str) -> str:
    """Validate the namespace and preserve its exact opaque wire spelling."""
    if value not in _REGISTERED_SYSTEMS:
        # URL parsing normalizes schemes, but the schema's ^https:// pattern
        # applies to the original opaque identifier, before any normalization.
        if not value.startswith("https://"):
            raise ValueError("geographic place system URLs must start with https://")
        _https_system_adapter().validate_python(value)
    return value


GeoPlaceSystemKey = Annotated[str, AfterValidator(_validate_geo_system_key)]
