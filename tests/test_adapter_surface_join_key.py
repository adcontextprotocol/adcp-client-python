"""THE JOIN KEY ITSELF, graded: a content key is version-bound and the NODE is not.

**WHAT THIS FILE IS FOR.**  ``survey/adapter_surface.py`` joins upstream ``adcp`` 9.6.1's
published names to the classes this tree emits, and six of its thirteen keys select their
candidate by CONTENT -- ``document+identity`` and ``word+identity`` on signature equality,
``document+pointer-identity`` and ``document+pointer-structure`` on a node's schema and
shape, ``document+ordinal`` on a numbered family agreeing arm for arm, ``document+consts``
on the values a branch pins.  Upstream's tree compiled bundle 3.2 and this one emits 3.3, so
**every one of those six is comparing two emissions of two different documents and a bundle
content change invalidates it by construction.**  Measured at the 3.2 -> 3.3 bump: 278 rows
stopped binding and 224 of them had bound by one of the six.  ``media-buy/product-fields.json``
gained two enum members, ``ProductResponseField`` stopped binding, and
``src/adcp/decisioning/_get_products_helpers.py`` -- which imports it -- took 1,111 of the
SDK suite's failures with it.

So the three clauses below grade the repair rather than the rows:

1. :meth:`survey.adapter_surface.Join.repin` transports a prior binding through
   ``(document, pointer)`` and REFUSES where the node does not decide -- the three refusals
   ``survey/repin_applied_decisions.py`` already states for the sibling table;
2. the committed table's re-pinned rows name targets that resolve, which is the staleness
   failure mode of this table applied to the new key;
3. the join refuses a bundle BEHIND the emission, which is the state the 244 were measured
   in and which nothing detected.

**IT IMPORTS NOTHING FROM ``adcp.types``, deliberately.**  ``survey/adapter_surface.corpus``
reads every path under ``tests/`` as a consumer whose module-scope ``adcp.types`` imports are
DEMAND on the very surface this join writes, so a module-scope import here would add a row to
the table this file grades.  The conventional home for a gate of ours is ``tests_emit/``,
beside ``test_the_adapter_table_is_not_stale.py``.
"""

from __future__ import annotations

import ast
import importlib
import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from survey import adapter_surface as a  # noqa: E402 -- after the path insert above

TABLE = REPO / "survey" / "adapter-surface-9.6.1.tsv"

#: The six keys whose candidate is selected by the CONTENT of a node, which is what a bundle
#: bump moves.  Named here as data so a key added later is a visible omission from this list
#: rather than a silent hole in the clause below.
CONTENT_KEYS = (
    "document+identity",
    "word+identity",
    "document+pointer-identity",
    "document+pointer-structure",
    "document+ordinal",
    "document+consts",
)


def _dump(side: str, declarations: dict[str, object]) -> dict[str, object]:
    """A dump in the shape the join asserts, with nothing in it but the given declarations."""
    return {
        "side": side,
        "version": "9.6.1",
        "relaxations": dict.fromkeys(a.RELAX, True),
        "declarations": declarations,
    }


def _theirs(sig: str) -> dict[str, object]:
    """One declaration of upstream's, in their generated module for one document."""
    module = a.THEIR_GEN + ".zz.probe"
    return _dump(
        "upstream",
        {
            f"{module}.ZZProbe": {
                "names": ["ZZProbe"],
                "modules": [module],
                "method": "enum",
                "note": "",
                "sig": sig,
                "schema": '{"root":{"enum":["a","b"]}}',
                "deliberate": True,
            }
        },
    )


def _ours(entries: dict[str, tuple[str, str | None]]) -> dict[str, object]:
    """Declarations of ours in ``_schemas/zz/probe.py``: word -> ``(sig, pointer or None)``."""
    module = a.OUR_GEN + ".zz.probe"
    return _dump(
        "ours",
        {
            f"{module}.{word}": {
                "word": word,
                "module": module,
                "method": "enum",
                "note": "",
                "ref": ["zz/probe.json", pointer] if pointer else None,
                "sig": sig,
                "schema": "",
                "branches": [],
                "public": [],
            }
            for word, (sig, pointer) in entries.items()
        },
    )


def _join(now: dict[str, object], was: dict[str, object] | None) -> a.Join:
    """The current ladder, with the prior one attached.  No bundle: the pointer keys stay
    silent, which is what isolates the clause under test to ``document+identity`` and the
    node re-pin."""
    theirs = _theirs("UPSTREAM-SIG")
    prior = None
    if was is not None:
        prior = a.Join(was, theirs, None, None, is_prior=True)
    return a.Join(now, theirs, None, None, prior=prior)


def test_a_content_key_does_not_survive_a_bundle_bump_and_the_node_does() -> None:
    """The founding measurement, in miniature.

    Upstream's signature is the PRIOR emission's and not this one's -- which is what a bundle
    content change does to a 38-member enum that becomes a 40-member one.  So
    ``document+identity`` finds nothing here and would have found the class in the prior
    emission, and the re-pin is what carries the answer across.
    """
    was = _ours({"Item": ("UPSTREAM-SIG", "#/items")})
    now = _ours({"Item": ("MOVED-BY-THE-BUMP", "#/items")})

    alone = _join(now, None)
    assert alone.resolve(a.THEIR_GEN + ".zz.probe", "ZZProbe")["verdict"] != "BOUND"

    repinned = _join(now, was).resolve(a.THEIR_GEN + ".zz.probe", "ZZProbe")
    assert repinned["verdict"] == "BOUND"
    assert repinned["how"] == "repin(document+identity)"
    assert repinned["target"] == [a.OUR_GEN + ".zz.probe.Item"]


def test_the_re_pin_refuses_a_position_this_emission_no_longer_declares() -> None:
    """``CLAUDE.md``'s ``CLOSED, WITH THE DOCUMENT NAMED`` row, which is the owner's call and
    not a key's."""
    was = _ours({"Item": ("UPSTREAM-SIG", "#/items")})
    now = _ours({"Item": ("MOVED-BY-THE-BUMP", "#/properties/somewhere_else")})
    row = _join(now, was).resolve(a.THEIR_GEN + ".zz.probe", "ZZProbe")
    assert row["verdict"] != "BOUND"
    assert row["repin_refused_kind"] == a.REPIN_GONE


def test_the_re_pin_refuses_a_position_that_now_declares_several() -> None:
    """``MAP IT ONE TO MANY``, which needs the row to say which is which."""
    was = _ours({"Item": ("UPSTREAM-SIG", "#/items")})
    now = _ours(
        {
            "Item": ("MOVED-BY-THE-BUMP", "#/items"),
            "ItemTwo": ("ALSO-MOVED", "#/items"),
        }
    )
    row = _join(now, was).resolve(a.THEIR_GEN + ".zz.probe", "ZZProbe")
    assert row["verdict"] != "BOUND"
    assert row["repin_refused_kind"] == a.REPIN_MANY


def test_the_re_pin_refuses_where_the_emitter_recorded_no_node_for_several_inner_classes() -> (
    None
):
    """The emitter gap, and its uniqueness gate.

    The emitter writes ``__adcp_schema__`` on a document's ROOT and not on an inner
    ``StrEnum``, so 894 of the 3,818 declarations of the 3.3 emission record no node.  Where
    a document's module holds exactly ONE such declaration on each side the subject is still
    determined -- "the inner node of this document whose position the emitter did not
    record" names one thing -- and where it holds several it does not, and the row is refused.
    """
    was = _ours({"Root": ("ROOT", "#"), "Item": ("UPSTREAM-SIG", None)})
    one = _ours({"Root": ("ROOT", "#"), "Item": ("MOVED-BY-THE-BUMP", None)})
    assert _join(one, was).resolve(a.THEIR_GEN + ".zz.probe", "ZZProbe")["how"] == (
        "repin(document+identity)"
    )

    several = _ours(
        {
            "Root": ("ROOT", "#"),
            "Item": ("MOVED-BY-THE-BUMP", None),
            "Other": ("ANOTHER", None),
        }
    )
    row = _join(several, was).resolve(a.THEIR_GEN + ".zz.probe", "ZZProbe")
    assert row["verdict"] != "BOUND"
    assert row["repin_refused_kind"] == a.REPIN_NO_NODE


def test_the_join_refuses_a_bundle_behind_the_emission() -> None:
    """The gate that was missing while 244 names read as broken.

    Nothing records which bundle an emission was compiled from, so the test is the OURS
    dump's own references: a document some declaration of ours names must be a document the
    bundle holds.  A bundle AHEAD of the emission passes, because that state already has a
    verdict (``DOCUMENT-WE-DO-NOT-COMPILE``); a bundle BEHIND it is the silent one.
    """
    now = _ours({"Item": ("SIG", "#/items")})
    with pytest.raises(SystemExit, match="not in"):
        a.Join(now, _theirs("SIG"), REPO / "schemas" / "cache" / "3.3", None)


@pytest.mark.skipif(not TABLE.exists(), reason="the committed table is the subject")
def test_every_re_pinned_row_of_the_committed_table_still_resolves() -> None:
    """**A ROW BOUND BY A DERIVATION GOES STALE LIKE ANY OTHER, and nothing said so.**

    ``docs/adapter-surface-pipeline.md``: "the table describes the emission at the commit
    where the join ran.  Change the emission and the table goes stale, silently."  That is
    the whole failure mode of this artifact, and a ``repin(...)`` row is the newest way to
    acquire it -- its target is a class of the CURRENT emission chosen through the PRIOR
    one's node, so a re-emission that moves the class leaves the row naming a word that is
    gone.  ``BOUND`` would not move: the row is still bound, to nothing.
    """
    rows = a.read_table(TABLE)
    repinned = {
        key: row for key, row in rows.items() if "repin(" in (row.get("how") or "")
    }
    assert repinned, "the committed table records no re-pinned row, so this clause is vacuous"
    unresolved = []
    for key, row in sorted(repinned.items()):
        for target in ast.literal_eval(row["target"] or "[]"):
            module, _, word = str(target).rpartition(".")
            try:
                held = importlib.import_module(module)
            except Exception as exc:  # noqa: BLE001 -- the payload is the report
                unresolved.append(f"{key[0]}.{key[1]} -> {target}: {type(exc).__name__} {exc}")
                continue
            if not hasattr(held, word):
                unresolved.append(f"{key[0]}.{key[1]} -> {target}: the module has no {word!r}")
    assert not unresolved, (
        f"{len(unresolved)} of {len(repinned)} re-pinned rows name a target that is gone, so "
        "the table is older than the emission it describes -- re-run the three phases of "
        "docs/adapter-surface-pipeline.md rather than editing a row:\n  "
        + "\n  ".join(unresolved[:10])
    )


@pytest.mark.skipif(not TABLE.exists(), reason="the committed table is the subject")
def test_a_refusal_and_a_binding_are_not_both_recorded_for_one_row() -> None:
    """The artifact's own consistency: ``repin_refused`` is why the node did NOT decide, so a
    row carrying one may not also carry a key that says it did."""
    rows = a.read_table(TABLE)
    both = [
        f"{m}.{n}"
        for (m, n), row in rows.items()
        if row.get("repin_refused") and "repin(" in (row.get("how") or "")
    ]
    assert not both, both


@pytest.mark.skipif(not TABLE.exists(), reason="the committed table is the subject")
def test_the_content_keys_are_still_the_six_this_file_names() -> None:
    """A key added to the ladder is a key this file has not been asked about.

    The clauses above grade ONE repair -- a content key transported through a node -- and the
    list of content keys is the repair's own scope.  A table binding by a seventh key whose
    name is not in :data:`CONTENT_KEYS` is not a failure; it is a row this file cannot speak
    for, and saying so here is cheaper than discovering it at the next bundle bump.
    """
    seen = {
        (row.get("how") or "").replace("repin(", "").replace(")", "").split(" -> ")[-1]
        for row in a.read_table(TABLE).values()
    }
    unknown = sorted(
        k
        for k in seen
        if k
        and k not in CONTENT_KEYS
        and k
        not in {
            "document+word",
            "document+word-recased",
            "document+root-prefix",
            "document+items-pointer",
            "document+pointer-constraint",
            "restored-module+word",
            "word-unique",
            "foreign",
            "asserted",
            "upstream-source+document-root",
            "upstream-source+union",
        }
    )
    assert not unknown, (
        "the ladder has keys this file's CONTENT_KEYS does not account for, so nothing says "
        f"whether they survive a bundle bump: {unknown}"
    )
