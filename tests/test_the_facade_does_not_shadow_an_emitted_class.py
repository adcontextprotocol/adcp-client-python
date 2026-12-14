"""An identifier an emitted class owns is not renamed onto a different class -- UNDECIDED.

**WHAT GOES WRONG, AND IT IS SILENT.** ``adcp.types`` binds every public identifier from
one of two naming paths, and before THE RESOLUTION the two never consulted each other:

* the compiler names a class from its schema node (§4), so the class's ``__name__`` is the
  identifier a consumer expects to import it by;
* the join maps an identifier UPSTREAM published onto whichever class of ours answers for
  the document upstream's class came from, and the facade writes that as an import alias.

Where one string is reached by both paths for DIFFERENT subjects, the facade serves the
alias and the class that owns the name is bound to nothing. A consumer writing
``from adcp.types import X`` gets a class that is not named ``X``, and the one that is
named ``X`` has no public identifier at all. Nothing raises and no count moves.

**THE RESOLUTION DECIDES THESE NOW, AND THIS FILE GRADES THE DECISION RATHER THAN MAKING
ONE.** ``survey/identifier-resolution.tsv`` applies the owner's precedence (2026-11-23,
``survey/name_conflicts.py``): an OWED upstream identifier wins the word and the emitted
class YIELDS -- it stays reachable at its domain path, and the row records the discharge
(a ``title`` at the class's own node, stated by ``patches/identifier-yield``) in its
``pending`` column.  That is the design brief's option (a): the identifier resolves to the
OWED target now, and the yield is dischargeable rather than permanent.  So a renamed
identifier has exactly two legal states, and anything else is red here:

* **a PENDING YIELD** -- its row's verdict is ``OWED-WINS-EMITTED-YIELDS`` with evidence
  and a ``pending`` naming the patch set, and it is pinned in :data:`SHADOWED`;
* **a RECORDED COINCIDENCE** -- several emitted inner shapes share the ``__name__``, no
  single class was ever the word's claimant (design §6.2: the multi-owner population), its
  row's verdict is ``INNER-COINCIDENCE``, and it is pinned in :data:`COINCIDENT`.

**THE MEASURED HISTORY.** The set was first recorded at 17 (keyed on the module binding,
not the class's own ``__name__``), re-measured at 24 keyed correctly, and the resolution
split those 24: **11 pending yields** (single-owner nodes, each owed one title) and **13
recorded coincidences** (multi-owner names -- seven documents state an untitled ``scope``,
149 classes are named ``Item`` -- where no title patch is a defensible ask and no class
was the flat word's claimant).  ``GetProductsSubmittedResponse`` was the 25th and is
discharged: ``patches/9302`` titles its branch, so the word resolves with no contest.

:data:`SHADOWED` **may only shrink, and each exit is a landed title patch**: apply
``patches/identifier-yield`` (re-emission, re-join, ``python -m survey resolution
--write``), the class takes its document-stated name, the collision ceases to exist, and
the entry is deleted here in the same change.  A NEW yield cannot arrive silently: it
needs an ``OWED-WINS-EMITTED-YIELDS`` row (a deliberate re-resolution, reviewed as
transitions) AND an entry here, and the bijection test holds the two to each other.
"""

from __future__ import annotations

import importlib
import pathlib
import pkgutil
import sys

from pydantic import BaseModel

import adcp.types as types
import adcp.types._schemas as schemas

REPO = pathlib.Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

#: THE PENDING YIELDS: identifiers an emitted class owns where the OWED upstream word won
#: and the class yielded.  Each value is what the facade delivers (upstream's subject).
#: Read the first row as: a class of ours is named ``Action``, upstream publishes
#: ``Action`` for the creative-action enumeration, so ``adcp.types.Action`` is our
#: ``CreativeAction`` and our class is reachable at its domain path only -- until
#: ``patches/identifier-yield`` states the title its node is owed.
#:
#: Pinned to the table: every entry's row is ``OWED-WINS-EMITTED-YIELDS`` with a
#: ``pending`` naming the patch set, and every such row has an entry (the bijection test).
SHADOWED: dict[str, str] = {
    "Action": "CreativeAction",
    "AuthorizedAgents": "AuthorizedAgentsItem",
    "ByPackageItem": "MediaBuyDeliveriesItemByPackageItem",
    "Components": "FormatOptionRef",
    "Creative": "CreativesItem",
    "HistoryItem": "ObjTimestampTypeData",
    "Identity": "IdentitiesItem",
    "Logo": "LogosItem",
    "Method": "HTTPMethod",
    "PublisherProperties": "PublisherPropertySelector",
    "Results": "GetMediaBuyDeliveryResponse",
}

#: THE RECORDED COINCIDENCES: identifiers SEVERAL emitted inner shapes are named by, where
#: the word's server is legitimate under the precedence and the inner classes were never
#: claimants (design §6.2's multi-owner population; each keeps its unambiguous domain
#: path).  ``Budget``/``Item``/``Scope``/``SizesItem`` serve a document-stated
#: ``Annotated`` alias bound under exactly that word in its emitted module; the rest serve
#: an OWED alias or the compiler's own export.  No title patch is owed -- patching 149
#: ``Item`` nodes to launder a repr is not a defensible ask -- so these are an
#: ARRANGEMENT, recorded per row as ``INNER-COINCIDENCE``, not a repair queue.
COINCIDENT: dict[str, str] = {
    "Asset": "AssetsItem",
    "Audience": "Item",
    "Budget": "Annotated",
    "Item": "Annotated",
    "Location": "ObjLatLng",
    "Metric": "MetricsItem",
    "Pagination": "ObjMaxResultsCursor",
    "Payload": "ProductPricedProductPayload",
    "Scope": "Annotated",
    "Setup": "AccountActivationSteps",
    "SizesItem": "Annotated",
    "Subject": "Item",
    "Value": "ObjIdPathModifiers",
}


def _emitted_by_name() -> dict[str, list[type[BaseModel]]]:
    """Every class the compiler emitted, grouped by its own ``__name__``.

    Keyed on the class's DECLARING module (``__module__`` equals the module walked) so a
    re-export is not counted as a second class, and on the presence of ``__adcp_schema__``
    so a hand-written class in the tree is not read as emitted.

    **AND KEYED ON ``obj.__name__``, NOT ON THE NAME THE MODULE BINDS IT UNDER.** The first
    reading of this walked ``vars(module).items()`` and keyed on the binding, which is not
    the class's name: the emitted modules carry alias bindings of their own, so
    ``build_creative_response.BuildCreativeResponse2`` IS ``BuildCreativeMultiSuccess``
    under a second name. Keyed on the binding, every such alias read as a class owning an
    identifier it does not own.
    """
    found: dict[str, list[type[BaseModel]]] = {}
    for module in pkgutil.walk_packages(schemas.__path__, prefix=f"{schemas.__name__}."):
        try:
            held = importlib.import_module(module.name)
        except ImportError:  # a removed-schema shim that raises on import
            continue
        for obj in vars(held).values():
            if (
                isinstance(obj, type)
                and getattr(obj, "__module__", "") == module.name
                and getattr(obj, "__adcp_schema__", None) is not None
            ):
                found.setdefault(obj.__name__, []).append(obj)
    return found


def shadowed() -> dict[str, str]:
    """``identifier -> what the facade serves``, where that is NOT named the identifier.

    **THE NAME TEST AND NOT MERELY OBJECT IDENTITY, because two emitted classes sharing a
    name is an ordinary collision and not this defect.** Asked by identity alone this
    reports more, and three of the extras -- ``Agent``, ``AudienceSource`` and ``Source``
    -- are an identifier served by a DIFFERENT class that is also named that.
    The facade has to pick one, the other stays reachable at its domain path, and
    ``tests/test_lazy_types.py``'s ``DOMAIN_ONLY`` already records that arrangement as
    legitimate.

    What misleads a consumer is narrower: ``adcp.types.X`` resolving to something that is
    not named ``X`` at all, so the identifier reads as one subject and delivers another.
    This is the RAW measurement; the resolution table and the two pins above say which of
    its rows are decided arrangements and which are pending repairs.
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


def _table_rows() -> dict[str, object]:
    """The committed resolution table's ``adcp.types`` rows, by identifier."""
    from survey import resolution

    committed = resolution.parse(resolution.TABLE.read_text())
    return {row.identifier: row for row in committed.rows if row.namespace == "adcp.types"}


def test_every_renamed_identifier_is_decided() -> None:
    """A renamed identifier with neither a pin nor a verdict is a theft, and it is red.

    The two legal states are a PENDING YIELD (``SHADOWED``) and a RECORDED COINCIDENCE
    (``COINCIDENT``); a fresh entry reaches a consumer as a public word that reads as one
    subject and delivers another, which ``rebuild-plan.md`` §4 calls the worst available
    outcome.
    """
    found = shadowed()
    fresh = sorted(set(found) - set(SHADOWED) - set(COINCIDENT))

    assert not fresh, (
        f"{len(fresh)} identifier(s) an emitted class owns are renamed by the facade onto "
        f"a different class with NO decision recorded: "
        + ", ".join(f"{name} -> {found[name]}" for name in fresh)
        + ". The resolution decides contested identifiers (survey/identifier-resolution.tsv): "
        "either the word is OWED and the class yields -- an OWED-WINS-EMITTED-YIELDS row "
        "with a pending title in patches/identifier-yield, plus a SHADOWED entry here -- "
        "or several inner shapes coincide on the name and no class was the claimant, an "
        "INNER-COINCIDENCE row plus a COINCIDENT entry. Run `python -m survey resolution "
        "--write`, review the transitions, and record the decision in both places. A patch "
        "that adds a `title` mints a public name: check it against the join tables first."
    )


def test_the_recorded_sets_only_shrink() -> None:
    """An entry the surface has repaired must leave its pin, which is how it ratchets.

    For ``SHADOWED`` the repair is a landed title patch (the class takes its
    document-stated name and the collision ceases to exist); for ``COINCIDENT`` it is the
    coincidence dissolving (an owner renamed or removed).  Either way the row describes
    nothing and carrying it would let the next regression hide behind it.
    """
    found = shadowed()
    stale = sorted((set(SHADOWED) | set(COINCIDENT)) - set(found))

    assert not stale, (
        f"{len(stale)} pinned entrie(s) no longer describe the surface and must be "
        f"deleted -- the pins may only shrink: {stale}. If a title patch landed, re-run "
        "`python -m survey resolution --write` in the same change so the row leaves the "
        "table too."
    )


def test_the_recorded_target_is_the_class_still_served() -> None:
    """The recorded value is held to the surface, so a row cannot quietly go stale."""
    found = shadowed()
    pinned = {**COINCIDENT, **SHADOWED}
    moved = {
        name: (pinned[name], found[name])
        for name in set(pinned) & set(found)
        if pinned[name] != found[name]
    }

    assert not moved, (
        "a pin records a target the facade no longer serves, so the row describes a "
        f"binding that has moved: {moved}"
    )


def test_every_pending_yield_is_decided_in_the_table() -> None:
    """``SHADOWED`` and the table's ``OWED-WINS-EMITTED-YIELDS`` rows are the SAME set.

    Both directions, so neither can grow or shrink without the other: a pin with no row is
    a decision nobody made, and a row with no pin is a repair queue nobody is watching.
    And each row must carry its discharge -- a ``pending`` naming
    ``patches/identifier-yield`` -- and evidence naming a document, because a verdict
    justified by nothing outlives nothing (CLAUDE.md's circular-verdict rule).
    """
    rows = _table_rows()
    yields = {name for name, row in rows.items() if row.verdict == "OWED-WINS-EMITTED-YIELDS"}

    assert yields == set(SHADOWED), (
        "the table's OWED-WINS-EMITTED-YIELDS rows and SHADOWED disagree -- "
        f"rows without a pin: {sorted(yields - set(SHADOWED))}; "
        f"pins without a row: {sorted(set(SHADOWED) - yields)}. "
        "Re-run `python -m survey resolution --write` and re-pin in the same change."
    )
    undischargeable = sorted(
        name
        for name in yields
        if "patches/identifier-yield" not in rows[name].pending or not rows[name].evidence
    )
    assert not undischargeable, (
        f"{len(undischargeable)} yield row(s) carry no discharge or no evidence, so the "
        f"yield is permanent instead of pending: {undischargeable}. Each row's pending "
        "must name the title patches/identifier-yield states for its node."
    )


def test_every_coincidence_is_recorded_in_the_table() -> None:
    """Each ``COINCIDENT`` pin is an ``INNER-COINCIDENCE`` row, or an unadvertised word.

    ``Value`` is the unadvertised case: no producer's ``__all__`` carries it, the lookup
    chain serves it as a consulted legacy word, and its coincidence (nine owners) is
    recorded on the ``adcp.types.legacy_names`` row's claims.  Every advertised pin must
    have its verdict in the table, so the pin and the artifact cannot drift apart.
    """
    rows = _table_rows()
    advertised = set(types.__all__)
    wrong = {}
    for name in COINCIDENT:
        row = rows.get(name)
        if row is None:
            if name in advertised:
                wrong[name] = "advertised but no adcp.types row"
            continue
        if row.verdict != "INNER-COINCIDENCE":
            wrong[name] = f"row verdict is {row.verdict}"

    assert not wrong, (
        f"{len(wrong)} COINCIDENT pin(s) are not what the table records: {wrong}. "
        "The pin is a reading of the table, so re-run `python -m survey resolution "
        "--write` and reconcile both in the same change."
    )
