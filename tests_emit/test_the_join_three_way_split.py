"""The three-way split of a document our tree declares nothing at (5wr6).

``adcp-client-python-5wr6``, the half ``0ae14904a`` named when it retired the declarations:
"the remaining one being the 241 verdict that needs the join to emit a three-way split".
A row whose upstream declaration sits at a document this bundle holds, while our tree
declares nothing at that document, is ONE OF THREE THINGS and the old verdict spelled all
of them ``DOCUMENT-WE-DO-NOT-COMPILE`` -- "a document states the subject and this tree does
not compile it" -- which the staleness gate maps to EMITTER_DEFECT:

* **the document is NOT in our bundle at all** -- upstream's module named a document path
  this bundle never carried (``brand_discovery``, ``manifest_schema``, upstream's aggregate
  ``core``/``media_buy`` modules).  No document of OURS states the subject, which is
  CLOSED and not a defect in our emitter.  Measured over the committed table: 180 of the
  241.
* **the document is a DEDUP TWIN** -- the bundle holds the document twice and §4's dedup
  declares the equal node ONCE, at the first document in document order, with the twin's
  module re-exporting it.  Measured: the 33 byte-identical
  ``core/async-response-refs/...`` payloads against their ``media-buy/...`` twins, 61 of
  the 241.  The subject IS compiled and published under the same word one document over,
  so the row BINDS through the twin rather than reporting an emitter defect.
* **the document is genuinely uncompilable** -- in the bundle, nothing declared at it, no
  equal twin: the one verdict that is an EMITTER DEFECT, which is what
  ``DOCUMENT-WE-DO-NOT-COMPILE`` keeps meaning, and the staleness gate's bound of 1 holds.

**THE TWIN IS DERIVED FROM THE BUNDLE AND NEVER FROM THE TREE.**  Reading the emitted
module's re-export to find it would be the circular verdict the ``BOUND-WITHOUT-A-KEY``
rule exists to prevent -- the artifact the join generates, justifying the join.  Two
documents whose ROOTS are equal are one subject stated twice; that is a fact about the
bundle, and it outlives the layer this join writes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "survey"))

import adapter_surface as join_mod  # noqa: E402

#: The two dump keys the forged joins below use.  Dotted exactly as the real dumps are:
#: ours keyed by the declaration's module path, theirs by their declaring module.
OUR_KEY = (
    "adcp.types._schemas.media_buy.get_products_async_response_input_required."
    "GetProductsInputRequired"
)
THEIR_KEY = (
    "adcp.types.domains.core.async_response_refs.media_buy."
    "get_products_async_response_input_required.GetProductsInputRequired"
)

#: One document, stated twice: the payload the bundle holds at ``media-buy/`` and the
#: byte-identical twin it holds under ``core/async-response-refs/media-buy/``.
DOCUMENT = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "Get Products - Input Required",
    "type": "object",
    "properties": {"reason": {"type": "string", "enum": ["CLARIFICATION_NEEDED"]}},
    "required": ["reason"],
}

#: The canonical dump spelling of that document, as `structural_signature` writes it.
CANON = json.dumps({"root": DOCUMENT}, sort_keys=True, separators=(",", ":"))


def _bundle(tmp_path: Path, *, twin: bool) -> Path:
    """A one- or two-document bundle: the canonical, and its equal twin where asked."""
    bundle = tmp_path / "bundle"
    (bundle / "media-buy").mkdir(parents=True, exist_ok=True)
    (bundle / "media-buy" / "get-products-async-response-input-required.json").write_text(
        json.dumps(DOCUMENT)
    )
    if twin:
        target = bundle / "core" / "async-response-refs" / "media-buy"
        target.mkdir(parents=True, exist_ok=True)
        (
            target / "get-products-async-response-input-required.json"
        ).write_text(json.dumps(DOCUMENT))
    return bundle


def _ours() -> dict:
    return {
        "version": "ours",
        "relaxations": dict.fromkeys(join_mod.RELAX, True),
        "declarations": {
            OUR_KEY: {
                "module": "adcp.types._schemas.media_buy."
                "get_products_async_response_input_required",
                "word": "GetProductsInputRequired",
                "sig": "S",
                "method": "model",
                "public": [["adcp.types.media_buy", "GetProductsInputRequired"]],
                "schema": CANON,
            }
        },
    }


def _theirs() -> dict:
    return {
        "version": "9.6.1",
        "relaxations": dict.fromkeys(join_mod.RELAX, True),
        "declarations": {
            THEIR_KEY: {
                "modules": [
                    "adcp.types.domains.core.async_response_refs.media_buy."
                    "get_products_async_response_input_required"
                ],
                "names": ["GetProductsInputRequired"],
                "sig": "S",
                "method": "model",
                "deliberate": True,
                "schema": CANON,
            }
        },
    }


def test_a_dedup_twin_binds_through_the_twin(tmp_path: Path) -> None:
    """The 61: the keys are asked against the TWIN'S declarations, and the row binds.

    Our tree declares nothing at the twin's document -- §4's dedup moved the declaration to
    the canonical -- so the row would have answered ``DOCUMENT-WE-DO-NOT-COMPILE`` and been
    counted an emitter defect.  With the split, the twin's declarations feed the keys, the
    row binds to the class our tree already publishes under the same word, and the table
    records which document carried the subject.
    """
    join = join_mod.Join(_ours(), _theirs(), _bundle(tmp_path, twin=True))
    row = join.resolve("adcp.types.aliases", "GetProductsInputRequired")

    assert row["verdict"] == "BOUND", row
    assert row["document_via_twin"] == (
        "media_buy.get_products_async_response_input_required"
    ), row
    assert row["target"] == [OUR_KEY], row
    assert row["public"] == [["adcp.types.media_buy", "GetProductsInputRequired"]], row


def test_a_document_the_bundle_does_not_hold_is_closed_not_a_defect(tmp_path: Path) -> None:
    """The 180: upstream's module names a document path our bundle never carried.

    ``brand_discovery`` is the measured case -- 69 rows -- and the honest answer is
    CLAUDE.md's "no document states the subject any more", which the staleness gate maps to
    CLOSED.  The old spelling called it an emitter defect, which is a report about a
    document we do not HAVE.
    """
    join = join_mod.Join(_ours(), _theirs(), _bundle(tmp_path, twin=True))
    row = join.resolve("adcp.types.aliases", "GetProductsInputRequired")
    assert row["verdict"] == "BOUND", row

    # Their declaring module names a document our bundle does not carry at all.
    absent = _theirs()
    absent["declarations"] = {
        "adcp.types.domains.brand_discovery.Brand": {
            "modules": ["adcp.types.domains.brand_discovery"],
            "names": ["Brand"],
            "sig": "S2",
            "method": "model",
            "deliberate": True,
            "schema": CANON,
        }
    }
    join = join_mod.Join(_ours(), absent, _bundle(tmp_path, twin=True))
    row = join.resolve("adcp.types.aliases", "Brand")
    assert row["verdict"] == "DOCUMENT-NOT-IN-OUR-BUNDLE", row
    assert row["document"] == "brand_discovery", row


def test_a_document_we_genuinely_do_not_compile_stays_the_defect(tmp_path: Path) -> None:
    """The one: in the bundle, nothing declared, no equal twin -- the emitter's.

    A document our bundle holds, whose root no other document equals and at which our tree
    declares nothing, is exactly what ``DOCUMENT-WE-DO-NOT-COMPILE`` says and what the
    staleness gate's EMITTER_DEFECT bound of 1 is for.  The split must not launder it.
    """
    theirs = _theirs()
    theirs["declarations"] = {
        "adcp.types.domains.media_buy.get_products_async_response_input_required."
        "GetProductsInputRequired": {
            "modules": ["adcp.types.domains.media_buy.get_products_async_response_input_required"],
            "names": ["GetProductsInputRequired"],
            "sig": "S",
            "method": "model",
            "deliberate": True,
            "schema": CANON,
        }
    }
    # The bundle holds the document and our tree declares at it: the keys fire, the row
    # binds, and the split has no work to do -- the clause that keeps the split from
    # laundering a binding the join already had.
    join = join_mod.Join(_ours(), theirs, _bundle(tmp_path, twin=True))
    row = join.resolve("adcp.types.aliases", "GetProductsInputRequired")
    assert row["verdict"] == "BOUND", row

    # And with no declaration of ours anywhere, no twin that declares, and no live
    # binding to keep, the verdict is the defect one.  The word is one the live tree does
    # not bind and the module one it does not answer for, which is the only shape that
    # reaches the verdict honestly -- the committed table carries ZERO such rows today.
    ours = _ours()
    ours["declarations"] = {}
    forged = _theirs()
    forged["declarations"] = {
        THEIR_KEY: {
            **_theirs()["declarations"][THEIR_KEY],
            "names": ["UnusualName"],
        }
    }
    join = join_mod.Join(ours, forged, _bundle(tmp_path, twin=True))
    row = join.resolve(
        "adcp.types.domains.core.async_response_refs.media_buy."
        "get_products_async_response_input_required",
        "UnusualName",
    )
    assert row["verdict"] == "DOCUMENT-WE-DO-NOT-COMPILE", row
