"""The grade itself, as a pytest run -- one test per DOCUMENT, so xdist spreads it.

**WHY THIS EXISTS AND WHAT IT REPLACES.**  ``./verify`` grades all 2,609 pairs in one
process in ~430 s and writes ``verdicts.tsv`` beside ``verify.json``;
``test_the_verdicts_are_green.py`` then READS that artifact and fails per not-pass row.
Three steps with a human between them -- and the scaffolding that keeps them honest
(``.gitattributes merge=ours``, the recorded provenance head, the freshness clause, the
"re-take the measurement" commits) exists ONLY because the grade is a file rather than a
test run.

The cost is what forced that shape, and the cost is addressable.  Measured on this tree:

    harness.pairs                4.3 s     (2,609 pairs over 1,020 documents)
    catalogue.admitted_identities 5.7 s
    bundle.portable              0.1 s
    ---------------------------------
    setup                       10.1 s     of ~430 s

So 98% of the grade is the per-pair loop and 2% is setup a worker can pay once.  That is
exactly the shape ``pytest -n auto --dist loadgroup`` wants.

**THE PRE-CACHED PAYLOAD IS WHY THE FIXTURE IS SESSION-SCOPED.**
:class:`codegen.verify.witness.Construction` memoises every built value in ``_memo``,
keyed ``(document, pointer, stack)`` -- and its own docstring says why that is not an
optimisation: *"One answer per node per document, keyed on the pointer, is what makes the
cost linear, the budget unnecessary and the cycle closed."*  A per-test Construction would
rebuild every shared subtree once per document and the cost would stop being linear.  One
per worker, warmed across every document that worker grades, is the whole point.

``records`` likewise holds EVERY document and not the worker's share: a pair in one
document reaches another through a ``$ref``, so a partial record set would answer
``no_witness`` for a reason that is the harness's and not the document's.

**ONE DERIVATION, TWO CALLERS.**  ``codegen.__main__.graded_rows`` is the per-pair step;
``grade`` calls it with no filter and writes the artifact, this module calls it once per
document.  Neither is a copy of the other, so they cannot drift -- and the claim is
asserted by diffing ``verdicts.tsv`` across the extraction rather than by this sentence.

**ABSENT IS NOT A PASS**, which is the one thing a reader of this file must not forget.
A row whose check never ran is reported here as a failure of coverage, not skipped: the
verdict table's own header says *"absent is NOT a pass -- it is the check that was never
put to this pair"*, and five separate repairs in this project's history lowered the
not-pass count by moving pairs into ``absent``.

**AND ``vacuous`` IS NOT ``absent``, WHICH IS THE OTHER THING** (``adcp-client-python-8cz3``).
A fourth state joined :data:`codegen.harness.VACUOUS` because ``absent:no_payload`` held
two facts at once -- *this instrument found no payload the document refuses* and *the
document refuses nothing, so there is none* -- and the sentence above is about the first
only.  The second is reading 1's second clause as a universal over an EMPTY set, so it
holds, and a gate that reddened on it was asking four documents a question none of them
poses.  The test below therefore compares each contract cell against
:func:`codegen.harness.satisfies` rather than against the literal ``pass``, and the set
that function reads is declared in the harness beside the states themselves -- a literal
here would be a second copy of that module's verdict vocabulary, and the state that
joined it next would arrive as a failure of the pair instead of as the state it is.
"""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import fresh  # noqa: F401  -- binds the generated half before anything imports it
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _setup() -> tuple[Any, Any, Any, Any]:
    """``(found, identity_of, construction, formats)`` -- the grade's own 10.1 s of setup.

    Built exactly as ``codegen.__main__.grade`` builds it, through the same calls, so a
    document graded here is graded against the same records, identities and construction
    the artifact-writing path uses.
    """
    from codegen import bundle, catalogue, harness, patch
    from codegen.emit import PACKAGE
    from codegen.verify import witness

    #: EVERY call below is ``grade``'s own, with its own arguments.  Two of them were
    #: wrong in the first draft and the per-document rows disagreed with the artifact at
    #: once: ``bundle.read`` where ``grade`` uses ``bundle.record(bundle_dir, document,
    #: known)``, and ``harness.pairs(schemas)`` without the ``path=`` that binds THIS
    #: tree.  A setup that is merely similar grades a different thing.
    # **THE ONE DECLARATION OF THE BUNDLE, NOT A PATH OF THIS MODULE'S OWN.**  This line
    # held `patch.for_build(ROOT / "schemas" / "cache" / "3.2")` -- a FOURTH live pin, built
    # inside a fixture where `test_the_bundle_a_module_reads` cannot see it (that census walks
    # module namespaces, and a bundle built in a function is invisible to it).  It was green
    # only while the committed tree and the pin were wrong TOGETHER; once the tree became 3.3
    # every pair ERRORed with `FileNotFoundError` on a document 3.2 does not hold, and this one
    # line was 2,918 of the emission suite's 3,150 red nodes -- exactly the graded-pair count.
    #
    # `fresh.BUNDLE` IS `patch.for_build(fresh.PUBLISHED)`, the derivation `codegen/__main__.py`
    # and `./check` both read, so this module and a run range over ONE input.
    bundle_dir = fresh.BUNDLE
    tree = ROOT / "src" / "adcp" / "types" / "_schemas"
    schemas = importlib.import_module(PACKAGE)
    found, _unimportable = harness.pairs(schemas, path=[str(tree.resolve())])
    identities = catalogue.admitted_identities(bundle_dir, stated=harness.stated_instances)

    def identity_of(document: str, pointer: str) -> dict:
        return {"document": document, "pointer": pointer, "admits": identities[document]}

    known = set(bundle.portable(bundle_dir))
    records = {}
    for document in sorted({p.ref.document for p in found}):
        record = bundle.record(bundle_dir, document, known)
        if isinstance(record, dict):
            records[document] = record
    return found, identity_of, witness.Construction(records), harness.FORMAT_STRATEGIES


@pytest.fixture(scope="session")
def setup() -> tuple[Any, Any, Any, Any]:
    """The setup, once per WORKER -- see this module's docstring on ``_memo``."""
    return _setup()


def _pair_ids() -> list[tuple[int, str]]:
    """``(index into found, "document#pointer")`` for every pair, for ``parametrize``.

    **PER PAIR AND NOT PER DOCUMENT, because a group cannot split the document that is
    the long pole.**  Per-document groups took the grade from 430 s to 134 s and then
    stopped: only 10 of 16 workers did any work, because the tail is a single document
    whose own pairs are the expensive ones.  Measured, the heaviest hold
    ``protocol/get-adcp-capabilities-response.json`` 86 pairs, ``brand.json`` 68,
    ``core/format.json`` 56, ``core/async-response-data.json`` 47 -- so the work that
    could not be spread is concentrated in a handful of documents and splitting THEM is
    the remaining win.

    The index is the selector and the ``document#pointer`` is the id a reader sees.
    ``harness.pairs`` returns a stable order, so an index means the same pair on every
    worker; nothing is keyed on it beyond this call.

    THE COST OF SPLITTING is memo locality: ``Construction._memo`` is per WORKER, so
    pairs of one document landing on different workers rebuild that document's shared
    subtrees once per worker.  Whether that costs more than the balance buys is a
    measurement and not a guess -- if the wall clock rises, per-document was right and
    this goes back.
    """
    from codegen import harness
    from codegen.emit import PACKAGE

    found, _ = harness.pairs(importlib.import_module(PACKAGE))
    #: The CLASS is in the id because a pointer is not unique: §4 emits one class per
    #: SUBJECT and a union's base and branches all stamp the same node, so
    #: ``core/creative-representation.json#/allOf/0`` names both
    #: ``CreativeRepresentationFormatId`` and ``...FormatKind``.  Without it pytest
    #: disambiguates by appending ``_0``, which made the failing set differ from the
    #: artifact's by one row and said nothing about why.
    return [
        (i, f"{p.ref.document}{p.ref.pointer} {getattr(p.model, '__name__', '?')}")
        for i, p in enumerate(found)
    ]


def pytest_generate_tests(metafunc: Any) -> None:
    """Parametrise at COLLECTION and not at import.

    Called once per worker, after ``conftest`` has bound the fresh tree -- which is the
    whole reason it is a hook: a module-scope ``_documents()`` runs during IMPORT, binds
    ``adcp.types._schemas`` before ``fresh._bound()`` has had its say, and the suite
    refuses to collect at all with "the generated half of adcp.types is already bound
    outside the fresh tree".  Measured: the module would not collect, and the gate beside
    it collected fine, which is what said the fault was here and not environmental.
    """
    if "pair_index" in metafunc.fixturenames:
        #: No ``xdist_group``: every pair is independent, so ``--dist load`` may place
        #: each one anywhere.  A group per document was the previous shape and is what
        #: pinned a document's pairs to one worker.
        metafunc.parametrize(
            "pair_index",
            [pytest.param(i, id=name) for i, name in _pair_ids()],
        )


#: **THE THREE CHECKS THAT ARE THE CONTRACT**, in the owner's words (2026-11-17):
#: *"All we need to make sure is that schema valid and schema invalid payload are being
#: validated by the emitted Python classes and that valid Python class instantiated and
#: filled produces the valid JSON serialization when it is being dumped. That's it."*
#:
#: So the gate is three assertions per pair and not six:
#:
#:     accepts   a payload the DOCUMENT admits, the class admits
#:     refuses   a payload the DOCUMENT refuses, the class refuses
#:     dump      an instance's dump is valid against the document
#:
#: **AND ROUND-TRIP BYTE-IDENTITY IS EXPLICITLY NOT THE TEST**, also his words -- *"we do
#: not test round trip without changing bytes because that would be impossible to meet"*.
#: `dump` asserts the dump is document-VALID, which is a different and achievable claim.
#:
#: `widening`, `undeclared` and `admits` are the approximation bookkeeping -- they grade
#: whether a DECLARATION matches the direction a class differs from its document. They
#: are measured and reported by :func:`test_this_pair_has_no_undeclared_approximation`
#: below, which is deliberately NOT this gate: a pair can satisfy the contract above
#: while its declaration is mislabelled, and conflating the two is how 19 bookkeeping
#: rows came to be quoted as emission defects.
#:
#: **A CELL SATISFIES ONE OF THESE WHEN ITS STATE IS IN :data:`codegen.harness.SATISFYING`,
#: WHICH IS TWO STATES AND NOT ONE** -- `pass`, and `vacuous` for the clause whose set of
#: values is empty (this module's docstring carries the reason). `absent` is in neither,
#: which is the whole of the sentence above it.
CONTRACT = ("accepts", "refuses", "dump")

#: The approximation bookkeeping, graded apart from the contract.
BOOKKEEPING = ("widening", "undeclared", "admits")


def _cells(row: str) -> dict[str, str]:
    """A row's cells, keyed by :data:`harness.COLUMNS` -- the ONE declaration of the
    row's shape, which is also what writes the TSV header.

    **NOT a `split("=")`**, which is what stood here and dropped every BARE column:
    `document`, `pointer`, `class` and `note` carry no `key=` prefix, so the failure
    message said `?` for the site and omitted the note entirely -- the two things a
    reader needs. The note is the harness's own sentence about what the class did, and
    leaving it out of the artifact is why every question about these failures turned into
    a hand-written probe against the schemas. The artifact must carry the answer.

    Positions come from `COLUMNS` and the values are taken as-is, so a column added
    there appears here without a second list to keep in step.
    """
    from codegen import harness

    fields = row.split("\t")
    return {
        name: fields[i] for i, name in enumerate(harness.COLUMNS) if i < len(fields)
    }


def test_this_pair_meets_the_contract(pair_index: int, setup: Any) -> None:
    """A document-valid payload is accepted, a document-invalid one refused, the dump valid.

    :data:`CONTRACT`'s three checks, and **absent is not a pass** -- a check never put to
    this pair is a fact about the draw and not evidence about the class, which is what
    `verdicts.tsv`'s own header says.  **A ``vacuous`` cell IS satisfied** and is not a
    pass either: this module's docstring carries the two facts ``absent:no_payload`` used
    to hold and why only one of them is a gap.

    One test per PAIR, so ``pytest -n auto`` may place any pair on any worker.
    """
    from codegen import harness
    from codegen.__main__ import graded_rows

    found, identity_of, construction, formats = setup
    rows = graded_rows(
        [found[pair_index]],
        identity_of=identity_of,
        construction=construction,
        formats=formats,
    )
    bad = []
    for row in rows:
        cells = _cells(row)
        for check in CONTRACT:
            #: The cell is `<check>=<verdict>` and the VERDICT is what is graded, so the
            #: prefix is stripped before the state is read.  Comparing the whole cell to
            #: the check's NAME is the mistake that made every one of 2,609 pairs fail on
            #: this gate's first run -- a hand-rolled reader being wrong in the commit
            #: that exists to stop hand-rolling readers -- and reading the state with a
            #: `split` HERE would be the same defect once more: `harness.satisfies` is
            #: the module's own reading of its own vocabulary, so a state added there
            #: cannot reach this gate as a verdict this file never heard of.
            cell = cells.get(check, "")
            verdict = cell.split("=", 1)[1] if cell.startswith(f"{check}=") else ""
            if not harness.satisfies(verdict):
                where = f"{cells.get('document', '?')}{cells.get('pointer', '')}"
                note = (cells.get("note") or "").strip()
                bad.append(f"{where} [{cells.get(check)}] {note}")
    assert not bad, f"{len(bad)} contract failures:\n" + "\n".join("  " + b[:700] for b in bad[:10])


def test_this_pair_has_no_undeclared_approximation(pair_index: int, setup: Any) -> None:
    """:data:`BOOKKEEPING`, graded APART from the contract and for a different reason.

    These three ask whether a class that differs from its document carries a DECLARATION
    saying so, and in which direction. A failure here is a mislabelled or missing
    declaration, not a payload the class gets wrong -- so it must not be able to redden
    the contract gate, and the contract gate must not be able to hide it.
    """
    from codegen.__main__ import graded_rows

    found, identity_of, construction, formats = setup
    rows = graded_rows(
        [found[pair_index]],
        identity_of=identity_of,
        construction=construction,
        formats=formats,
    )
    bad = []
    for row in rows:
        cells = _cells(row)
        for check in BOOKKEEPING:
            #: **ONLY AN EXPLICIT `fail`**, because `absent` is the CORRECT state here
            #: and not a gap: `widening=absent:no_declarations` is what a pair with no
            #: declarations must say, so counting absent would redden 2,468 of 2,609
            #: pairs for being ordinary. That is the opposite of :data:`CONTRACT`, where
            #: a check never put to the pair is no evidence about the class and so is
            #: not a pass. Verified against the artifact: 22 pairs fail here, 14 fail
            #: the contract.
            if (cells.get(check) or "").startswith(f"{check}=fail"):
                where = f"{cells.get('document', '?')}{cells.get('pointer', '')}"
                note = (cells.get("note") or "").strip()
                bad.append(f"{where} [{cells.get(check)}] {note}")
    assert not bad, f"{len(bad)} bookkeeping failures:\n" + "\n".join(
        "  " + b[:700] for b in bad[:10]
    )
