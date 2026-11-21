"""The hand-written names the compat surface links to, declared in ONE place.

**STEP 2 HAS ONE INPUT AND THIS IS WHERE ITS EXCEPTIONS LIVE.** The owner's design is two
steps and two lists: codegen emits types and writes its own list, and one generator reads
``survey/adapter-surface-9.6.1.tsv`` and writes the compat aliases. That table joins class
SIGNATURES, so it has no row shape for a ``frozenset``, a function or a metaclass -- and
five public words are exactly those. The owner's ruling of 2026-11-21: *"move those to the
other path and that allows us to include them into the compat surface, linking to them."*

So the generated compat module links to THIS module for five words and to the emitted tree
for everything else. Step 2 keeps one declared input; the five are a link target rather
than a second input.

**WHY FIVE AND NOT EIGHT.**  ``docs/plan/the-eight-hand-written-names.md`` measures all
eight by importing them and asks the owner's question -- not who imports a name but whether
the emission already provides its subject. Three do and have migrated:
``MEDIA_BUY_LEGACY_STATUS_VALUES`` is ``MediaBuyStatus`` minus ``completed``,
``AccountResponse`` is emitted ``Account`` and ``BusinessEntityResponse`` is emitted
``BusinessEntity`` -- each of the latter two subclasses its base and adds zero fields and
zero methods, so the word is a second name for one subject and belongs in the table like
any other alias.

The five here are the ones no emission provides, and each for a stated reason:

``BrandSource``
    an ``Enum`` VENDORED from ``schemas/registry-openapi.yaml`` through
    ``scripts/generate_registry_types.py`` -- an OpenAPI spec and not a document of the
    JSON-Schema bundle this compiler compiles, so the emission cannot provide it by
    construction. A link is not an emission, so the owner's course of emitting only from
    the core schema is not broken; the exposure is recorded in that document, including
    that the vendored module offers 155 names and this is one of them.
``SchemaVariant``
    a metaclass. Not a schema subject at all.
``to_account_response``
    a conversion, ``(Account) -> AccountResponse``. No emission provides a function.
``project_geo_postal_areas``
    a version-aware projection, ``(GeoPostalAreas, version) -> dict``.
``unwrap_enum_value``
    a helper, ``(Any) -> Any``.

**RE-EXPORTS AND NEVER DECLARATIONS.** Every line below is ``X as X``, which is PEP 484's
explicit re-export, so the object reached here IS the object its home module declares and
``isinstance`` holds across both spellings. Nothing is declared twice and no second type is
minted: this module is an ADDRESS, which is the whole of what the compat surface needs from
it.

**AND NOTHING HERE IS DERIVED AT RUNTIME.** ``src/adcp/types/_restored.py`` held these
words behind ``__getattr__``, a memoized ``_surface()`` and a ``_forget_surface()`` memo
buster -- the pattern commit ``8570796dd`` deleted for ``__all__`` on the owner's ruling
*"Generate, don't derive"*, surviving in a second place that fix did not reach. The owner,
2026-11-21: *"There is no runtime bootstrapping at all. you just normally read, normally
import, normally read, there is no magic there."* So this is five import lines and a
literal ``__all__``.
"""

from __future__ import annotations

from adcp.types.media_buy_status_helpers import unwrap_enum_value as unwrap_enum_value
from adcp.types.projections import project_geo_postal_areas as project_geo_postal_areas
from adcp.types.projections import to_account_response as to_account_response
from adcp.types.registry import BrandSource as BrandSource
from adcp.types.variants import SchemaVariant as SchemaVariant

__all__ = [
    "BrandSource",
    "SchemaVariant",
    "project_geo_postal_areas",
    "to_account_response",
    "unwrap_enum_value",
]
