"""Group OUR OWN ``tests/`` suite's failures by CAUSE, and say which were red before.

    PYTHONPATH=.:src python -m survey sdk_suite_causes
    PYTHONPATH=.:src python -m survey sdk_suite_causes \
        --baseline <other>/test-results/sdk/report.json

Writes ``test-results/sdk-suite-causes/``.

**WHY A SECOND CAUSE INSTRUMENT.**  ``survey.causes`` answers the same shape of question
for a DIFFERENT suite and a different artifact: it reads ``<out>/junit/chunk-*.json``, the
per-chunk reports a drop-in run of UPSTREAM'S suite writes, and its fourteen rules are
quotations of what that suite says -- ``status`` omitted from a payload, a struck null
branch, the format family.  Our own suite is one ``--json-report`` file written by
``make test-fast`` at ``test-results/sdk/report.json``, it fails for different reasons, and
its 251 ERRORS are collection failures that ``survey.causes``'s reader cannot see at all
because they are not under ``tests`` in the report -- pytest-json-report files a collection
failure under ``collectors``.  Pointing ``survey.causes`` at this file raises
``no chunk reports under .../junit``; that is not a mis-invocation, it is a different
population.  ``survey.suite_attribution`` is further still: it reads a JUnit XML of
upstream's suite and attributes each failure to a bucket of upstream's own divergence.

**A CAUSE IS A NORMALISED SIGNATURE, DERIVED AND NEVER ASSIGNED.**  ``survey.causes``
partitions with an ordered rule list whose owners were known in advance.  Here nothing is
known in advance -- the whole question is what the 1,228 are -- so the grouping is
MECHANICAL: the report's own text is reduced to a signature by rules that strip what varies
(a parameter id, an address, a line number, a count) and keep what names the fault (the
exception type, the word that would not import, the model and the field a validator
refused).  Every failure gets a signature, so there is no residue to decide an owner for,
and a group is as large as the fault is -- not as large as a rule's author guessed.

**AND A COUNT IS NOT A SUBJECT COUNT, which is the reading this module exists to make
impossible.**  CLAUDE.md records a lane scoped to "7 emission failures" of which four
belonged elsewhere, and a run where 3,145 names were 3,145 BINDINGS over 2,401 classes.  So
each group carries THREE populations and they are printed side by side: ``failures`` (report
entries), ``tests`` (nodeids with their parameter id stripped, which is the test a reader
would open), and ``files``.  One signature over 137 failures in one file and one over 137 in
137 files are not the same finding.

**THE BASELINE JOIN IS WHAT SEPARATES "THE MERGE BROKE IT" FROM "NEVER GREEN".**  Given a
second report with ``--baseline``, every failing nodeid is looked up in it and the group
reports the split: ``was-green`` (ran and passed there), ``was-red`` (ran and failed there),
``absent`` (that run never collected it -- so it cannot have regressed, and cannot be called
pre-existing either).  That third column is the one a subtraction of two totals destroys;
``survey.causes``'s own docstring records the 1,468-test population change that was read as
"+887 passed, 221 newly failing" when it was neither.

**A COLLECTION ERROR'S NODEID IS A FILE AND NOT A TEST, which the join has to know or it
reports every one of them as ``absent``.**  pytest-json-report files a module that would not
import as ``tests/foo.py`` with no ``::``, and no baseline run has a TEST by that id -- so an
exact lookup answers "never collected" for 228 reds whose modules were entirely green before.
Measured on this pair, the first reading put 711 of one group's 1,109 in ``absent``, where
the module-prefix reading puts 696 of them in ``was-green``.  A collect error is therefore
resolved by PREFIX: green where the baseline passed any test under that file, red where it
failed one, absent only where the baseline knew the file at all.

**AND ``--mentions`` IS A SECOND, NON-PARTITIONING COUNT, because the two readings differ and
both get quoted.**  The table above signs each red with ONE signature, so a red whose
traceback names two faults is counted at the first.  ``--mentions <text>`` answers the other
question -- how many reds CONTAIN this string, whatever they are signed with -- and prints
three columns: ``anywhere`` (every phase's longrepr plus the captured ``stdout``, ``stderr``
and ``log``), ``in the longrepr`` (what a signature could have seen), and ``signed``.  A
brief quoting 1,121 where the table says 1,109 is usually this and not a disagreement about
the run.

**THE THIRD COLUMN IS ``SWALLOWED`` AND IT IS THE ONE WORTH HAVING.**  A red named in the
captured log and NOT in its own longrepr is a fault some layer caught and re-reported as
something else; no signature over the longrepr can reach it.  Measured on this run: seven
reds reading ``Error executing tool comply_test_controller`` and ``Artifact missing
DataPart`` are the ``ProductResponseField`` ImportError, caught by the A2A and MCP servers,
which is 7 failures that would otherwise have been triaged as their own subject.  The flag
prints their nodeids, because that is what a reader has to move.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
from typing import Any

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "test-results" / "sdk-suite-causes"
REPORT = REPO / "test-results" / "sdk" / "report.json"

#: ``pytest-xdist`` appends the worker's banner to every longrepr.  Removed for the reason
#: ``survey.causes._WORKER`` removes it: left in, it becomes the signature and names the
#: worker rather than the fault.  Matched without ``[`` so a greedy run cannot eat the next
#: banner's opening bracket and leave half of one behind.
_WORKER = re.compile(r"\[gw\d+\] \w+ -- Python [\d.]+ [^\s\[]+")

#: What a signature must not keep, because it varies between two failures of ONE fault.
_VARIES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"0x[0-9a-fA-F]{6,}"), "0xADDR"),
    (re.compile(r"\b\d{4}-\d{2}-\d{2}T[\d:.+\-]+"), "<ts>"),
    (re.compile(r"\b[0-9a-f]{12,}\b"), "<hex>"),
    (re.compile(r"\b\d+\b"), "N"),
    (re.compile(r"\s+"), " "),
)


def _flat(text: str) -> str:
    """``text`` with everything that varies between two failures of one fault removed."""
    for pattern, by in _VARIES:
        text = pattern.sub(by, text)
    return text.strip()


#: The ordered readings.  Each returns the signature it can name, or ``None``; the FIRST
#: that answers wins, so a failure has exactly one signature and the table partitions.
#: Ordered by how SPECIFIC the reading is -- an ``ImportError`` naming a word is a better
#: signature than "ImportError", and a pydantic refusal names its model and field before
#: the generic ``E``-line reading gets to call it ``ValidationError``.
_IMPORT_FROM = re.compile(r"cannot import name '([^']+)' from '([^']+)'")
_NO_MODULE = re.compile(r"No module named '([^']+)'")
_ATTR_MODULE = re.compile(r"module '([^']+)' has no attribute '([^']+)'")
_ATTR_OBJECT = re.compile(r"'([^']+)' object has no attribute '([^']+)'")
_VALIDATION = re.compile(r"\d+ validation errors? for (\w+)")
_KEYERROR = re.compile(r"KeyError: ([A-Za-z_][\w.]*)\(")
_FIXTURE = re.compile(r"fixture '([^']+)' not found")
_E_LINE = re.compile(r"^E\s+(.*\S)", re.M)
_EXC = re.compile(r"^E\s+(?:[\w.]+\.)?(\w*(?:Error|Exception|Warning))\b:?(.*)$", re.M)


def _validation_detail(text: str) -> str:
    """``Model.loc: type`` for a pydantic refusal -- the model, the position, the keyword.

    The FIRST error of the report and not every one: a refusal listing eight fields is one
    fault at the first, and keeping all eight makes every instance its own signature.
    """
    model = _VALIDATION.search(text)
    if not model:
        return ""
    where = re.search(
        r"^E?\s*([\w.\d\[\]]+)\n(?:E\s+)?\s*([^\[\n]{1,60})\[type=([\w_]+)",
        text,
        re.M,
    )
    if where:
        return f"{model.group(1)}.{where.group(1)}: {where.group(3)}"
    kind = re.search(r"\[type=([\w_]+)", text)
    return f"{model.group(1)}: {kind.group(1) if kind else '?'}"


def signature(nodeid: str, text: str) -> tuple[str, str]:
    """``(family, signature)`` for one failure -- a coarse bucket and the exact fault."""
    found = _IMPORT_FROM.search(text)
    if found:
        return "import", f"cannot import name '{found.group(1)}' from '{found.group(2)}'"
    found = _NO_MODULE.search(text)
    if found:
        return "import", f"No module named '{found.group(1)}'"
    found = _ATTR_MODULE.search(text)
    if found:
        return "attribute", f"module '{found.group(1)}' has no attribute '{found.group(2)}'"
    found = _FIXTURE.search(text)
    if found:
        return "fixture", f"fixture '{found.group(1)}' not found"
    detail = _validation_detail(text)
    if detail:
        return "validation", f"ValidationError {detail}"
    found = _KEYERROR.search(text)
    if found:
        return "keyerror", f"KeyError: {found.group(1)}(...)"
    found = _ATTR_OBJECT.search(text)
    if found:
        return "attribute", f"'{found.group(1)}' object has no attribute '{found.group(2)}'"
    # **THE LAST ``E``-LINE EXCEPTION AND NOT THE FIRST, which cost one wrong signature.**
    # ``asyncio.timeouts`` re-raises as ``TimeoutError from exc_val``, and the frame pytest
    # shows above it reads ``exc_type is exceptions.CancelledError`` -- a SOURCE line, but
    # one pytest prefixes with ``E`` inside the ``raise`` it is explaining.  Read first, ten
    # reds were signed ``CancelledError`` for a fault whose own last line says
    # ``E  TimeoutError``.  Last is also pytest's own convention: a chained report ends on
    # the exception that reached the runner.
    found = None
    for found in _EXC.finditer(text):
        pass
    if found:
        return found.group(1), _flat(f"{found.group(1)}: {found.group(2)}")[:160]
    found = _E_LINE.search(text)
    if found:
        line = found.group(1)
        return ("assert" if line.startswith("assert") else "other"), _flat(line)[:160]
    lines = [one.strip() for one in text.splitlines() if one.strip()]
    return "other", _flat(lines[-1])[:160] if lines else "(no longrepr)"


def _longrepr(entry: dict[str, Any]) -> str:
    """The FIRST phase's ``longrepr`` that has one, worker banners removed.

    ``setup`` as well as ``call``, because 251 of this run's reds are reported at setup or
    at collection and a reader of ``call`` alone sees an empty string for them.

    **The first phase and not all three concatenated**, which is where ``survey.causes``
    differs: a test that fails in ``call`` and then raises again in ``teardown`` has ONE
    fault to name, and the exception reading below takes the LAST ``E`` line -- so a
    concatenation would hand every such red its teardown's exception instead of its own.
    """
    for phase in ("call", "setup", "teardown"):
        at = entry.get(phase)
        if isinstance(at, dict) and at.get("longrepr"):
            return _WORKER.sub("", str(at["longrepr"]))
    return _WORKER.sub("", str(entry.get("longrepr") or ""))


def _everything(entry: dict[str, Any]) -> str:
    """EVERY phase's longrepr and every captured section, for ``--mentions`` alone.

    **A SWALLOW DEFEATS EVERY SIGNATURE, SO THE ONLY HONEST ANSWER IS A SECOND TEXT.**
    ``survey.causes`` records the same hazard from the other side: a broad ``except`` that
    re-raises a typed error hides the fault from a reader AND from the table.  Measured
    here: seven reds whose assertion reads ``Error executing tool comply_test_controller``
    or ``Artifact missing DataPart`` are the ``ProductResponseField`` ImportError, caught
    by the A2A and MCP servers and re-reported as a skill failure.  Their ``longrepr``
    cannot name it; their captured LOG does, because the server logs the traceback before
    swallowing it.

    So ``signature`` keeps reading the primary ``longrepr`` -- the signature must be what
    the test SAID -- and ``--mentions`` reads this, which is every phase plus ``stdout``,
    ``stderr`` and ``log``.  The two columns differing is the finding.
    """
    held: list[str] = []
    for phase in ("call", "setup", "teardown"):
        at = entry.get(phase)
        if not isinstance(at, dict):
            continue
        for key in ("longrepr", "stdout", "stderr", "log"):
            if at.get(key):
                held.append(str(at[key]))
    if entry.get("longrepr"):
        held.append(str(entry["longrepr"]))
    return _WORKER.sub("", "\n".join(held))


def read(report: pathlib.Path) -> tuple[
    collections.Counter[str],
    list[tuple[str, str, str, str]],
    set[str],
]:
    """``(outcomes, reds, nodeids that PASSED)`` from one ``--json-report`` file.

    A red is ``(nodeid, where, longrepr, everything)`` -- ``where`` is ``test`` or
    ``collect``, ``longrepr`` is what :func:`signature` reads, and ``everything`` is what
    ``--mentions`` reads (:func:`_everything`).  Two texts and not one, for the swallow.
    **Both halves, because the second is invisible in the first.**  pytest-json-report
    files a module that would not import under ``collectors`` and not under ``tests``, so a
    reader of ``tests`` alone sees this run's 1,228 failures and none of its 251 errors --
    and the 251 are the ones whose cause is a single missing word.

    The PASSED set is the third value for the reason ``survey.causes.read`` carries one: a
    regression is a test that RAN and PASSED before, and a skipped or newly-collected test
    is neither.
    """
    try:
        held = json.loads(report.read_text(encoding="utf-8"))
    except (OSError, ValueError) as why:
        raise SystemExit(f"{report} is not a readable --json-report file: {why}") from None

    outcomes: collections.Counter[str] = collections.Counter()
    reds: list[tuple[str, str, str, str]] = []
    passed: set[str] = set()
    for entry in held.get("tests", []):
        outcome = str(entry.get("outcome", "?"))
        outcomes[outcome] += 1
        nodeid = str(entry.get("nodeid", ""))
        if outcome in ("passed", "xpassed"):
            passed.add(nodeid)
        elif outcome in ("failed", "error"):
            reds.append((nodeid, "test", _longrepr(entry), _everything(entry)))
    for entry in held.get("collectors", []):
        if entry.get("outcome") != "failed":
            continue
        outcomes["collect-error"] += 1
        said = _WORKER.sub("", str(entry.get("longrepr") or ""))
        reds.append((str(entry.get("nodeid", "")), "collect", said, said))
    return outcomes, reds, passed


def _stem(nodeid: str) -> str:
    """The nodeid with its parameter id removed -- the TEST a reader would open."""
    return re.sub(r"\[.*\]$", "", nodeid)


class Group:
    """One signature's three populations and its baseline split."""

    def __init__(self, family: str, sig: str) -> None:
        self.family = family
        self.signature = sig
        self.failures = 0
        self.collect_errors = 0
        self.tests: set[str] = set()
        self.files: set[str] = set()
        self.was_green: set[str] = set()
        self.was_red: set[str] = set()
        self.absent: set[str] = set()
        self.examples: list[str] = []

    def add(self, nodeid: str, where: str) -> None:
        self.failures += 1
        if where == "collect":
            self.collect_errors += 1
        self.tests.add(_stem(nodeid))
        self.files.add(nodeid.split("::")[0])
        if len(self.examples) < 6:
            self.examples.append(nodeid)

    def grade(self, nodeid: str, where: str, was_green: set[str], was_red: set[str]) -> None:
        """Put ``nodeid`` in the baseline split -- by id for a test, by PREFIX for a file."""
        if where == "collect":
            under = nodeid + "::"
            if any(one.startswith(under) for one in was_green):
                self.was_green.add(nodeid)
            elif any(one.startswith(under) for one in was_red):
                self.was_red.add(nodeid)
            else:
                self.absent.add(nodeid)
        elif nodeid in was_green:
            self.was_green.add(nodeid)
        elif nodeid in was_red:
            self.was_red.add(nodeid)
        else:
            self.absent.add(nodeid)

    def row(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "signature": self.signature,
            "failures": self.failures,
            "collect_errors": self.collect_errors,
            "tests": len(self.tests),
            "files": len(self.files),
            "was_green": len(self.was_green),
            "was_red": len(self.was_red),
            "absent_from_baseline": len(self.absent),
            "example_files": sorted(self.files)[:6],
            "examples": self.examples,
        }


def group(reds: list[tuple[str, str, str, str]]) -> dict[tuple[str, str], Group]:
    """Every red under its signature.  One signature each, so this partitions."""
    groups: dict[tuple[str, str], Group] = {}
    for nodeid, where, text, _ in reds:
        family, sig = signature(nodeid, text)
        groups.setdefault((family, sig), Group(family, sig)).add(nodeid, where)
    return groups


def _main() -> int:
    parse = argparse.ArgumentParser(description=__doc__)
    parse.add_argument("--report", type=pathlib.Path, default=REPORT)
    parse.add_argument(
        "--baseline",
        type=pathlib.Path,
        help="another run's report.json, to split each group by what it did there",
    )
    parse.add_argument("--out", type=pathlib.Path, default=OUT)
    parse.add_argument("--top", type=int, default=60, help="groups to print")
    parse.add_argument(
        "--only",
        help="print the nodeids of the group whose signature contains this text",
    )
    parse.add_argument(
        "--mentions",
        action="append",
        default=[],
        metavar="TEXT",
        help="also count reds whose report text CONTAINS this, which does NOT partition",
    )
    parse.add_argument(
        "--show",
        action="append",
        default=[],
        metavar="TEXT",
        help="print the TAIL of one red's own longrepr per signature containing TEXT",
    )
    parse.add_argument("--show-lines", type=int, default=24)
    ns = parse.parse_args()
    # ABSOLUTE, because the artifact paths are reported relative to the repository and a
    # relative ``--out`` made that report raise after the files were already written.
    ns.out = ns.out if ns.out.is_absolute() else (pathlib.Path.cwd() / ns.out).resolve()

    outcomes, reds, _ = read(ns.report)
    groups = group(reds)

    # THE BASELINE SPLIT, over every nodeid and not over the printed examples.
    headline: dict[str, Any] = {}
    if ns.baseline:
        was_outcomes, was_reds, was_passed = read(ns.baseline)
        was_red_ids = {nodeid for nodeid, _, _, _ in was_reds}
        for nodeid, where, text, _ in reds:
            groups[signature(nodeid, text)].grade(nodeid, where, was_passed, was_red_ids)
        headline = {
            "baseline": str(ns.baseline),
            "baseline_passed": was_outcomes["passed"],
            "baseline_failed": was_outcomes["failed"] + was_outcomes["error"],
            "baseline_collect_errors": was_outcomes["collect-error"],
            "baseline_skipped": was_outcomes["skipped"],
        }

    print(f"== {ns.report}")
    for name in ("passed", "failed", "error", "collect-error", "skipped", "xfailed", "xpassed"):
        if outcomes[name]:
            print(f"   {outcomes[name]:6d}  {name}")
    print(f"   {len(reds):6d}  RED entries read (failed + error + collect-error)")
    print(f"   {len(groups):6d}  distinct signatures")
    if headline:
        print(f"\n== baseline {ns.baseline}")
        for key in ("baseline_passed", "baseline_failed", "baseline_collect_errors"):
            print(f"   {headline[key]:6d}  {key.removeprefix('baseline_')}")

    ranked = sorted(groups.values(), key=lambda one: (-one.failures, one.signature))
    width = 108
    head = f"{'fails':>6} {'tests':>6} {'files':>5} {'green':>6} {'red':>5} {'absnt':>6}"
    print(f"\n{head}  signature")
    for one in ranked[: ns.top]:
        print(
            f"{one.failures:6d} {len(one.tests):6d} {len(one.files):5d}"
            f" {len(one.was_green):6d} {len(one.was_red):5d} {len(one.absent):6d}"
            f"  {one.signature[:width]}"
        )
    if len(ranked) > ns.top:
        rest = sum(one.failures for one in ranked[ns.top :])
        print(f"{rest:6d} {'':34}  ... in {len(ranked) - ns.top} more signatures")

    # **THE NON-PARTITIONING COUNT, printed beside the partitioning one.**  A red signed
    # with another fault can still MENTION this text, so the two columns differ by design
    # and the difference is the thing to report rather than to resolve.
    mentions: list[dict[str, Any]] = []
    for text in ns.mentions:
        everywhere = {nodeid for nodeid, _, _, said in reds if text in said}
        in_longrepr = {nodeid for nodeid, _, said, _ in reds if text in said}
        signed = sum(one.failures for one in ranked if text in one.signature)
        mentions.append(
            {
                "text": text,
                "mentioned_anywhere": len(everywhere),
                "in_the_longrepr": len(in_longrepr),
                "signed_with_it": signed,
                "swallowed": sorted(everywhere - in_longrepr),
            }
        )
    if mentions:
        print("\n== mentions (does NOT partition: a red can mention several)")
        for row in mentions:
            print(
                f"   anywhere {row['mentioned_anywhere']:5d}  in the longrepr"
                f" {row['in_the_longrepr']:5d}  signed {row['signed_with_it']:5d}"
                f"  SWALLOWED {len(row['swallowed']):4d}   {row['text'][:60]}"
            )
            for nodeid in row["swallowed"][:12]:
                print(f"        swallowed by: {nodeid}")

    # **THE SIGNATURE IS A SUMMARY AND THE LONGREPR IS THE EVIDENCE.**  CLAUDE.md records
    # four readings where the instrument was right and the summary of a column was wrong,
    # so this prints the report's OWN TAIL -- the tail and not the head, because the
    # assertion and the exception are at the end and the fixture setup is at the start.
    # One red per signature: a signature's instances say the same thing by construction.
    if ns.show:
        seen: set[str] = set()
        for nodeid, where, text, _ in reds:
            family, sig = signature(nodeid, text)
            if sig in seen or not any(one in sig for one in ns.show):
                continue
            seen.add(sig)
            print(f"\n=== [{family}] {sig}\n--- {nodeid}  ({where})")
            for line in text.strip().splitlines()[-ns.show_lines :]:
                print(f"    {line[:200]}")

    if ns.only:
        for one in ranked:
            if ns.only in one.signature:
                print(f"\n== {one.signature}")
                for nodeid in sorted(one.tests):
                    print(f"   {nodeid}")

    ns.out.mkdir(parents=True, exist_ok=True)
    rows = [one.row() for one in ranked]
    (ns.out / "causes.json").write_text(
        json.dumps(
            {
                "report": str(ns.report),
                "outcomes": dict(outcomes),
                "red_entries": len(reds),
                "signatures": len(groups),
                **headline,
                "mentions": mentions,
                "groups": rows,
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    columns = (
        "failures",
        "tests",
        "files",
        "was_green",
        "was_red",
        "absent_from_baseline",
        "family",
        "signature",
    )
    (ns.out / "causes.tsv").write_text(
        "\n".join(
            ["\t".join(columns)]
            + ["\t".join(str(row[name]) for name in columns) for row in rows]
        )
        + "\n",
        encoding="utf-8",
    )
    (ns.out / "failures.tsv").write_text(
        "\n".join(
            ["\t".join(("nodeid", "where", "family", "signature"))]
            + [
                "\t".join((nodeid, where, *signature(nodeid, text)))
                for nodeid, where, text, _ in sorted(reds)
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"\nwritten: {(ns.out / 'causes.tsv').relative_to(REPO)}")
    print(f"written: {(ns.out / 'causes.json').relative_to(REPO)}")
    print(f"written: {(ns.out / 'failures.tsv').relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
