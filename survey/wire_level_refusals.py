"""WHICH FAILING TESTS PUT AN INVALID PAYLOAD THROUGH A TYPED MODEL, THEN GRADE A RESPONSE?

    PYTHONPATH=.:src ./.venv/bin/python -m survey wire_level_refusals \
        --report test-results/runs/<run>-sdk.json

**THE OWNER, 2026-12-12, on a test this pattern explains:** *"the test is written incorrectly,
meaning it tries to send some payload and verify the response with a class that cannot hold
the invalid payload."*

A typed request class refuses an invalid payload AT CONSTRUCTION, which is what it is for. So a
test that builds one to check a server's rejection never reaches a server: it grades a
constructor, the assertion on the error response is unreachable, and the red says nothing about
the behaviour the test names. To grade a refusal the payload goes in at the WIRE level -- a
dict through the transport -- where a handler can answer with a structured protocol error.

**AND THE TEST IS NOT ALWAYS THE PARTY AT FAULT, which the first reading of this missed and
which is why it reports WHERE the refusal was raised.**  Measured over the 158-red run: of the
five rows the conjunction that follows selects, ALL FIVE handed a plain dict to
``PrincipalService.sync_principal`` -- the wire form -- and the construction happened inside
``src/adcp/server/principal.py``, which accepts a ``Mapping`` and called ``model_validate``
uncaught three lines before its own ``INVALID_REQUEST`` clause. Those tests were right and the
service owed a structured refusal. So a row is a question about WHOSE construction it was, and
``raised_in`` answers it from the deepest frame the traceback names.

**WHY THIS IS AN INSTRUMENT AND NOT A GREP.**  The signature is a CONJUNCTION of two facts that
live in different places, and either one alone is a different thing:

* the failure is a construction-time refusal -- a ``ValidationError`` naming a model, raised
  from the test body rather than asserted by it;
* and the test's own source grades a protocol RESPONSE -- it reads an error code, an ``errors``
  list or an ``AdcpError``, rather than wrapping the construction in ``pytest.raises``.

A test that wraps the construction in ``pytest.raises(ValidationError)`` is CORRECT and must not
be counted: it grades the class, which is the class's job. A test whose assertion never runs
because the constructor raised first is the subject here.  So the reading joins pytest's own
JSON report to the test's AST, and neither half is a text search over the suite.

Reads the report and the test sources and nothing else. Writes
``test-results/wire-level-refusals/{rows.tsv,report.txt}``, so a figure quoted from it can be
re-read and two runs can be diffed.
"""

from __future__ import annotations

import argparse
import ast
import collections
import json
import pathlib
import re

#: Where this writes, beside every other instrument's artifacts.
OUT = pathlib.Path("test-results") / "wire-level-refusals"

#: A construction-time refusal names the model it refused for, which is how this tells one from
#: a refusal the test asked for.  Pydantic spells it ``N validation error(s) for <Model>``.
REFUSED = re.compile(r"validation error[s]? for (\w+)")

#: The words a test uses when it grades a protocol RESPONSE rather than a constructor.  An
#: assertion on any of these is the half that makes the construction-time refusal a defect in
#: the test rather than its subject.
GRADES_A_RESPONSE = (
    "error_code",
    "INVALID_REQUEST",
    "AdcpError",
    "adcp_error",
    ".errors",
    "errors[",
    "is_error",
)

#: A test that ASKS for the refusal is correct and is excluded by name.  ``except ValidationError``
#: belongs here beside ``pytest.raises``: a test that catches the refusal and grades the error LIST
#: it carries is reading the constructor deliberately, and the first reading of this missed that --
#: ``tests/test_error_narrowing.py`` catches the refusal to grade ``narrow_union_errors`` over it,
#: and was reported as the pattern on the strength of its ``.errors`` call alone.
ASKS_FOR_IT = (
    "pytest.raises",
    "assertRaises",
    "with raises(",
    "except ValidationError",
    "except pydantic.ValidationError",
)

#: Every repository frame a traceback names, in order, so the LAST one says who constructed the
#: model: a frame under ``tests/`` is the test's own construction, and one under ``src/`` is a
#: library that accepted a wire payload and owes a structured refusal instead.
FRAME = re.compile(r"^(src/adcp/[\w/]+\.py|tests/[\w/]+\.py):\d+", re.M)


def failing(report: pathlib.Path) -> list[tuple[str, str]]:
    """``(nodeid, failure text)`` for every test the run reports as failed."""
    data = json.loads(report.read_text())
    out = []
    for test in data.get("tests", []):
        if test.get("outcome") != "failed":
            continue
        call = test.get("call") or {}
        text = str(call.get("longrepr") or call.get("crash") or "")
        out.append((test.get("nodeid", ""), text))
    return out


def body(nodeid: str) -> str:
    """The source of the test function a nodeid names, or ``""``.

    Read through the AST rather than by line slicing, so a decorator, a parametrize list or a
    nested helper belongs to the function the nodeid actually names.
    """
    path = nodeid.split("::", 1)[0]
    name = nodeid.split("::")[-1].split("[")[0]
    file = pathlib.Path(path)
    if not file.is_file():
        return ""
    try:
        tree = ast.parse(file.read_text())
    except SyntaxError:
        return ""
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name:
            return ast.get_source_segment(file.read_text(), node) or ""
    return ""


def rows(report: pathlib.Path) -> list[dict[str, str]]:
    """One row per failing test, with the two halves of the signature answered separately."""
    out = []
    for nodeid, text in failing(report):
        model = REFUSED.search(text)
        src = body(nodeid)
        frames = FRAME.findall(text)
        out.append(
            {
                "nodeid": nodeid,
                "refused_model": model.group(1) if model else "",
                "raised_in": (frames[-1].split("/")[0] if frames else ""),
                "grades_a_response": ",".join(w for w in GRADES_A_RESPONSE if w in src),
                "asks_for_the_refusal": ",".join(w for w in ASKS_FOR_IT if w in src),
            }
        )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, help="pytest's own --json-report file")
    args = parser.parse_args(argv)

    found = rows(pathlib.Path(args.report))
    pattern = [
        r
        for r in found
        if r["refused_model"] and r["grades_a_response"] and not r["asks_for_the_refusal"]
    ]
    correct = [r for r in found if r["refused_model"] and r["asks_for_the_refusal"]]
    other = [r for r in found if not r["refused_model"]]

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "rows.tsv").open("w") as fh:
        fh.write("nodeid\trefused_model\traised_in\tgrades_a_response\tasks_for_the_refusal\n")
        for r in found:
            fh.write(
                f"{r['nodeid']}\t{r['refused_model']}\t{r['raised_in']}"
                f"\t{r['grades_a_response']}\t{r['asks_for_the_refusal']}\n"
            )

    by_file = collections.Counter(r["nodeid"].split("::")[0] for r in pattern)
    lines = [
        f"failing tests in the report                        {len(found)}",
        f"  refused at CONSTRUCTION by a typed model         {len(found) - len(other)}",
        f"    and the test grades a RESPONSE instead         {len(pattern)}",
        f"      the TEST constructed the model               "
        f"{sum(1 for r in pattern if r['raised_in'] == 'tests')}  <- the test's defect",
        f"      a LIBRARY did, from a wire payload            "
        f"{sum(1 for r in pattern if r['raised_in'] == 'src')}  <- it owes a refusal",
        f"    and the test ASKED for the refusal             {len(correct)}  (correct, excluded)",
        f"  failing for another reason                       {len(other)}",
        "",
        "the pattern, by file:",
        *(f"  {n:4}  {f}" for f, n in by_file.most_common()),
        "",
        "models whose construction refused:",
        *(
            f"  {n:4}  {m}"
            for m, n in collections.Counter(
                r["refused_model"] for r in pattern
            ).most_common(10)
        ),
    ]
    report = "\n".join(lines)
    (OUT / "report.txt").write_text(report + "\n")
    print(report)
    print(f"\nartifacts: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
