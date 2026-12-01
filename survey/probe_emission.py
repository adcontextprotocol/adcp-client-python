"""WHAT DID THE COMPILER EMIT FOR THIS PROBE DOCUMENT, and which witness does the class refuse?

**THE QUESTION NO INSTRUMENT ANSWERED, and it cost a diagnosis.** ``survey/union`` and
``survey/composites`` range over the BUNDLE: they answer "what class sits at this node of
3.2". ``survey/query`` resolves a bundle document to its class. None of them takes a
HAND-BUILT document, so when ``tests_emit/test_cells.py`` reports

    AssertionError: NARROWED: the document admits {'a': 'x'}, the class refuses it

over a probe written in the test file itself, there was nothing to call and nothing to
read. Running the test under ``pytest -l`` gets as far as ``adapter = TypeAdapter(Probe)``
-- the class is the right one, at the root pointer -- and then truncates ``out`` to a line,
so the emitted source is not in the artifact. That is the shape
``CLAUDE.md`` already names: *"the SERIALISER dropped the ``unreachable`` marker, so the
field the question needed was not in the artifact"*.

So this instrument compiles a probe through ``tests_emit.cells``'s OWN
:func:`~tests_emit.cells.compile_probe` -- the same function the cells run, including
``required_bundle.prepare_readable``'s registry and override documents -- and writes three
things per probe under ``test-results/probe-emission/``:

* ``<name>.py`` -- the emitted module source, the thing a reader actually needs;
* ``<name>.json`` -- the run's record: the root symbol and its pointer, every declared
  symbol, the approximations the run declared at the probe, and any refusals;
* ``index.tsv`` -- one row per (probe, witness) with the two verdicts side by side, which
  is §2's reading and the same pair :func:`tests_emit.test_cells._prove` asserts on.

**IT BINDS AND VALIDATES, rather than inspecting the rendered text.** The reason is the one
``cells.bind`` gives: *"a test that inspects the rendered text passes on a rendering that
does not run"*. The ``by_class`` column here is a real ``TypeAdapter.validate_python``
call against the executed class, and ``by_document`` is ``harness.conforms`` -- so a row
disagreeing with the test is this instrument's defect, not a second opinion.

**THE POPULATION IS THE PROBES THIS MODULE NAMES**, which are the four composition rules
``test_cells.py`` proves plus whatever ``--document`` adds. It is NOT the cell table: a
cell is a keyword at a position and ``test_cells.py`` already ranges over all of them,
writing its own verdicts. This instrument exists for the single probe you are holding.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

#: Where this writes, beside every other instrument's artifacts.  Never ``/tmp``: a figure
#: with no artifact is not a measurement, and two runs of this cannot be diffed from chat.
OUT = pathlib.Path("test-results/probe-emission")

#: ``tests_emit`` is a package but its modules import each other bare (``import fresh``),
#: so the directory itself has to be on the path before :func:`_cells` can import.
TESTS_EMIT = pathlib.Path(__file__).resolve().parents[1] / "tests_emit"

#: The two object branches every composition probe below is built from: same properties,
#: different ``required``.  Named once so the four probes differ ONLY in the combinator,
#: which is what makes a disagreement between two of them attributable to the combinator.
_A = {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]}
_B = {"type": "object", "properties": {"b": {"type": "string"}}, "required": ["b"]}

#: The witnesses, in the order ``test_cells.py`` names them: one per branch, one BOTH
#: branches admit -- which ``anyOf`` admits and ``oneOf`` does not, and is the whole of the
#: difference between those two cells -- and one neither admits.
WITNESSES = ({"a": "x"}, {"b": "y"}, {"a": "x", "b": "y"}, {})

#: The composition rules, keyed by the name of the test that proves each one.  A probe here
#: is BYTE-FOR-BYTE the document that test writes, or this instrument measures something
#: else and says it measured the test.
PROBES: dict[str, dict] = {
    "anyof": {"title": "Probe", "anyOf": [_A, _B]},
    "oneof": {"title": "Probe", "oneOf": [_A, _B]},
    "allof": {"title": "Probe", "allOf": [_A, _B]},
    "allof-restated": {
        "title": "Probe",
        "allOf": [_A, {"type": "object", "properties": {"a": {"maxLength": 3}}}],
    },
}


def _cells():  # type: ignore[no-untyped-def]
    """``tests_emit.cells``, with its own directory on the path.

    Imported inside a function and not at module scope: importing it builds nothing, but it
    pulls in ``fresh``, which mounts a cached tree, and an instrument that does that merely
    by being listed in ``python -m survey`` would charge every caller for it.
    """
    if str(TESTS_EMIT) not in sys.path:
        sys.path.insert(0, str(TESTS_EMIT))
    from tests_emit import cells

    return cells


def measure(cells, name: str, document: dict) -> dict:  # type: ignore[no-untyped-def]
    """One probe compiled, bound and asked about every witness.

    Returns the record written to ``<name>.json``.  A refusal is recorded rather than
    raised: a probe the compiler refuses is an answer to the question asked, and losing it
    to a traceback is how the eleven ``BuildFailure`` refusals stayed invisible behind
    ``compile_probe`` for as long as they did.
    """
    out, resolved = cells.compile_probe(document)
    record: dict = {
        "probe": name,
        "document": document,
        "refusals": {str(k): str(v) for k, v in out.refusals.items()},
        "declared": {
            pointer or "<root>": symbol
            for pointer, symbol in out.declared.get(cells.PROBE, {}).items()
        },
        "approximations": [str(a) for a in out.approximations.get(cells.PROBE, [])],
        "witnesses": [],
    }
    emitted = out.files.get(cells.PROBE.replace(".json", ".py"))
    record["emitted_module"] = cells.PROBE.replace(".json", ".py")
    if out.refusals:
        record["root_symbol"] = None
        return record, emitted

    record["root_symbol"] = cells.root_symbol(out)
    from pydantic import TypeAdapter

    from codegen import harness

    adapter = TypeAdapter(cells.bind(out, resolved))
    for witness in WITNESSES:
        try:
            adapter.validate_python(witness)
            by_class = True
            refusal = ""
        except Exception as error:  # any refusal is a refusal, and its text is the point
            by_class = False
            refusal = str(error).splitlines()[0] if str(error) else type(error).__name__
        by_document = harness.conforms(resolved, witness)
        record["witnesses"].append(
            {
                "witness": witness,
                "by_document": by_document,
                "by_class": by_class,
                # §2's two directions, named rather than left to the reader to derive: a
                # narrowing fails unconditionally and a widening passes only where the run
                # declared one, so the verdict column is what a caller acts on.
                "verdict": (
                    "NARROWED"
                    if by_document and not by_class
                    else "WIDENED"
                    if by_class and not by_document
                    else "AGREE"
                ),
                "class_refusal": refusal,
            }
        )
    return record, emitted


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__ or "")
    parser.add_argument(
        "--probe",
        action="append",
        choices=sorted(PROBES),
        help="a named composition probe; repeatable, default every one of them",
    )
    parser.add_argument(
        "--document",
        type=pathlib.Path,
        help="a JSON file holding one probe document, measured beside the named ones",
    )
    args = parser.parse_args(argv)

    chosen = {k: PROBES[k] for k in (args.probe or sorted(PROBES))}
    if args.document:
        chosen[args.document.stem] = json.loads(args.document.read_text())

    cells = _cells()
    OUT.mkdir(parents=True, exist_ok=True)
    rows: list[tuple[str, ...]] = []
    for name, document in chosen.items():
        record, emitted = measure(cells, name, document)
        (OUT / f"{name}.json").write_text(json.dumps(record, indent=1, default=str))
        if emitted is not None:
            (OUT / f"{name}.py").write_text(emitted)
        if record["refusals"]:
            rows.append((name, "<refused>", "", "", "REFUSED", str(record["refusals"])))
            print(f"{name:16} REFUSED {record['refusals']}")
            continue
        print(f"{name:16} root={record['root_symbol']}  declared={record['approximations']}")
        for seen in record["witnesses"]:
            rows.append(
                (
                    name,
                    json.dumps(seen["witness"]),
                    str(seen["by_document"]),
                    str(seen["by_class"]),
                    seen["verdict"],
                    seen["class_refusal"],
                )
            )
            print(
                f"  {json.dumps(seen['witness']):24}"
                f" document={str(seen['by_document']):5}"
                f" class={str(seen['by_class']):5}  {seen['verdict']}"
            )

    index = OUT / "index.tsv"
    index.write_text(
        "\n".join(
            ["\t".join(("probe", "witness", "by_document", "by_class", "verdict", "refusal"))]
            + ["\t".join(row) for row in rows]
        )
        + "\n"
    )
    print(f"\n{len(rows)} rows -> {index}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
