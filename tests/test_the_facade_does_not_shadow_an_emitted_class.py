"""An identifier an emitted class owns is not renamed onto a different class.

**WHAT GOES WRONG, AND IT IS SILENT.** ``adcp.types`` binds every public identifier from
one of two naming paths, and the two never consult each other:

* the compiler names a class from its schema node (§4), so the class's ``__name__`` is the
  identifier a consumer expects to import it by;
* the join maps an identifier UPSTREAM published onto whichever class of ours answers for
  the document upstream's class came from, and the facade writes that as an import alias
  (``_SPELLED`` in the generated ``adcp/types/__init__.py``).

Where one string is reached by both paths for DIFFERENT subjects, the facade serves the
alias and the class that owns the name is bound to nothing. A consumer writing
``from adcp.types import X`` gets a class that is not named ``X``, and the one that is
named ``X`` has no public identifier at all. Nothing raises, no count moves, and
``rebuild-plan.md`` §4 calls this the worst available outcome -- a public word that changed
meaning while staying importable.

**NEITHER SIDE IS WRONG WHERE IT FIRED.** Measured on
``GetProductsSubmittedResponse``: the join matched it ``document+word-recased`` onto our
class for ``media-buy/get-products-async-response-submitted.json``, which is exactly what
upstream's identifier meant, so the alias is right. §4 then named
``media-buy/get-products-response.json#/oneOf/4`` the same string, because
``patches/9302`` -- ours -- gave that branch that title, and the unpatched document has no
``oneOf`` at all. Both namings are correct in isolation. The collision is the thing nobody
checks.

**AND NO EXISTING COLUMN SEPARATES THEM.** The join's ``identity`` reads ``differs`` for
10,774 of about 20,000 rows, so it is the common case rather than a warning, and the
identifiers below are spread over EIGHT of the join's ``how`` strategies
(``document+ordinal``, ``document+word``, ``asserted``, ``document+items-pointer`` and
more). So the check cannot be inferred from the table and has to be this one: is the
identifier already some emitted class's own ``__name__``?

It belongs at the facade and not at the join, because the join reads upstream's documents
and does not hold the full set of emitted class names when it runs. The facade is the only
step with both lists.

:data:`SHADOWED` records what was true when this was written. **It may only shrink.** The
repair for an entry is a decision this test does not make -- the emitted class keeps its
name and the upstream identifier takes a lengthened spelling, or the reverse -- so the set
is carried rather than asserted away.
"""

from __future__ import annotations

import importlib
import pkgutil

from pydantic import BaseModel

import adcp.types as types
import adcp.types._schemas as schemas

#: Identifiers an emitted class owns that ``adcp.types`` serves as something else.
#:
#: Each value is what the facade actually delivers. Read the first row as: a class of ours
#: is named ``Action``, and ``adcp.types.Action`` is our ``CreativeAction``.
#:
#: **SEVENTEEN, in two kinds.** Eleven are renamed onto a DIFFERENT EMITTED CLASS through
#: the facade's ``_SPELLED`` table, of which four cross documents and are the sharpest form
#: -- ``GetProductsSubmittedResponse``, ``Logo``, ``PublisherProperties`` and ``Results`` --
#: while ``BuildCreativeResponse2``/``3``/``4`` are upstream's ordinals landing on branches
#: one position from the ones they name. The remaining six (``Budget``, ``Category``,
#: ``Countries``, ``Item``, ``Scope``, ``SizesItem``) are served as a ``typing.Annotated``
#: alias, so the identifier delivers no class at all while an emitted class holds the name.
SHADOWED: dict[str, str] = {
    "Action": "CreativeAction",
    "AuthorizedAgents": "AuthorizedAgentsItem",
    "Budget": "Annotated",
    "BuildCreativeResponse2": "BuildCreativeError",
    "BuildCreativeResponse3": "BuildCreativeMultiSuccess",
    "BuildCreativeResponse4": "BuildCreativeVariantSuccess",
    "Category": "Annotated",
    "Countries": "Annotated",
    "GetProductsSubmittedResponse": "GetProductsSubmitted",
    "Item": "Annotated",
    "Logo": "LogosItem",
    "Method": "HTTPMethod",
    "PublisherProperties": "PublisherPropertySelector",
    "Renders": "RendersItem",
    "Results": "GetMediaBuyDeliveryResponse",
    "Scope": "Annotated",
    "SizesItem": "Annotated",
}


def _emitted_by_name() -> dict[str, list[type[BaseModel]]]:
    """Every class the compiler emitted, grouped by its own ``__name__``.

    Keyed on the class's DECLARING module (``__module__`` equals the module walked) so a
    re-export is not counted as a second class, and on the presence of ``__adcp_schema__``
    so a hand-written class in the tree is not read as emitted.
    """
    found: dict[str, list[type[BaseModel]]] = {}
    for module in pkgutil.walk_packages(schemas.__path__, prefix=f"{schemas.__name__}."):
        try:
            held = importlib.import_module(module.name)
        except ImportError:  # a removed-schema shim that raises on import
            continue
        for name, obj in vars(held).items():
            if (
                isinstance(obj, type)
                and getattr(obj, "__module__", "") == module.name
                and getattr(obj, "__adcp_schema__", None) is not None
            ):
                found.setdefault(name, []).append(obj)
    return found


def shadowed() -> dict[str, str]:
    """``identifier -> what the facade serves``, where that is NOT named the identifier.

    **THE NAME TEST AND NOT MERELY OBJECT IDENTITY, because two emitted classes sharing a
    name is an ordinary collision and not this defect.** Asked by identity alone this
    reports 21, and four of them -- ``Agent``, ``AudienceSource``, ``Exclusivity`` and
    ``Source`` -- are an identifier served by a DIFFERENT class that is also named that.
    The facade has to pick one, the other stays reachable at its domain path, and
    ``tests/test_lazy_types.py``'s ``DOMAIN_ONLY`` already records that arrangement as
    legitimate.

    What misleads a consumer is narrower: ``adcp.types.X`` resolving to something that is
    not named ``X`` at all, so the identifier reads as one subject and delivers another.
    """
    out: dict[str, str] = {}
    for name, owners in _emitted_by_name().items():
        served = getattr(types, name, None)
        if served is None or any(served is owner for owner in owners):
            continue
        serves_as = getattr(served, "__name__", type(served).__name__)
        if serves_as != name:
            out[name] = serves_as
    return out


def test_no_emitted_class_name_is_renamed_onto_a_different_class() -> None:
    """A new shadowed identifier fails here rather than reaching a consumer."""
    found = shadowed()
    fresh = sorted(set(found) - set(SHADOWED))

    assert not fresh, (
        f"{len(fresh)} identifier(s) an emitted class owns are renamed by the facade onto "
        f"a different class, so the owner is bound to nothing and "
        f"`from adcp.types import <name>` returns something else: "
        + ", ".join(f"{name} -> {found[name]}" for name in fresh)
        + ". Either give the emitted class its name back and lengthen the upstream "
        "spelling, or record the entry in SHADOWED with the decision. A patch that adds "
        "a `title` mints a public name: check it against the join table before adding it."
    )


def test_the_shadowed_set_only_shrinks() -> None:
    """An entry the surface has repaired must leave the set, which is how it ratchets."""
    found = shadowed()
    stale = sorted(set(SHADOWED) - set(found))

    assert not stale, (
        f"{len(stale)} entries of SHADOWED no longer describe the surface and must be "
        f"deleted -- the set may only shrink: {stale}"
    )


def test_the_recorded_target_is_the_class_still_served() -> None:
    """The recorded value is held to the surface, so a row cannot quietly go stale."""
    found = shadowed()
    moved = {
        name: (SHADOWED[name], found[name])
        for name in set(SHADOWED) & set(found)
        if SHADOWED[name] != found[name]
    }

    assert not moved, (
        "SHADOWED records a target the facade no longer serves, so the row describes a "
        f"binding that has moved: {moved}"
    )
