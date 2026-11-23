"""Two emit-suite runs, diffed BOTH WAYS, with every new failure given a name.

    PYTHONPATH=.:src python -m survey emit_suite_delta \
        --before test-results/emit-suite/baseline-trunk.log \
        --after  test-results/emit-suite/run.log --report

**A FAILURE COUNT IS NOT A VERDICT, and 274 -> 301 is the case that says so.** A delta of
+27 over a suite that pins NAMES, taken across a change that moved names, can be any mix of
three things with three different owners:

* **RE-PIN** -- a clause states an old spelling, in prose or in a fixture, and the subject is
  unchanged. The clause is stale and the repair is in the clause.
* **CORRECTLY RED** -- the clause was passing for the wrong reason and now grades what it
  claims to. Nothing regressed; a check started working.
* **REGRESSION** -- the tree is worse. This is the only kind that blocks.

A sum cannot separate them, so this diffs the SETS and reports each new failure with the
assertion text that will decide which it is.

**THE NODE ID IS NOT A STABLE KEY ACROSS A RENAME, which is the trap this module exists to
avoid.** ``tests_emit`` parametrises heavily and many ids carry a CLASS NAME:
``test_this_pair_has_no_undeclared_approximation[media-buy/request-proposals-request.json#
RequestProposalsRequest]``. Rename the class and the same clause over the same node reports
under a new id, so an exact-id diff shows it as one failure FIXED and one NEW and the two
cancel in the total while naming nothing. So the diff is reported at two granularities:

* by exact node id, which is what "fixed" and "new" mean literally;
* by ``file::function``, which is the clause, and where a rename moves a count between ids
  without moving it between clauses.

A clause whose per-id churn nets to zero at the function level is a re-pin candidate before
anything is read; a function whose count RISES is where a regression can hide.

**AND THE COLLECTED COUNT IS PART OF THE ANSWER.** Fewer tests collected is not neutral: a
parametrisation that ranges over emitted classes shrinks when classes are deleted, which is
correct, and shrinks identically when a class stops being emitted by mistake, which is not.
The summary line of each run is parsed and reported so the two movements are read together.

Writes ``test-results/emit-suite-delta/``.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

OUT = pathlib.Path("test-results/emit-suite-delta")

#: pytest's short-summary line, e.g. ``FAILED tests_emit/test_x.py::test_y[case] - msg``.
#:
#: **THE PARAMETRISATION MAY CONTAIN SPACES, and forbidding them silently dropped 23 of 274
#: lines.** The first version was ``^FAILED (\S+?)(?: - (.*))?$``, and ``tests_emit`` writes
#: ids like ``test_this_pair_has_no_undeclared_approximation[media-buy/request-proposals-
#: request.json# RequestProposalsRequest]`` -- a space between the pointer and the class
#: name. ``\S+?`` cannot cross it, the optional suffix then cannot reach ``$``, and the whole
#: line fails to match rather than matching partially. The self-test is what caught it: a
#: log diffed against ITSELF reported 251 failures where its own counts line says 274, and
#: 0 new / 0 fixed looked perfectly healthy. So the id is "non-space, then an optional
#: bracketed group that may hold anything but a bracket".
_FAILED = re.compile(r"^FAILED (\S+(?:\[[^\]]*\])?)(?: - (.*))?$", re.M)

#: pytest's final counts line, whichever subset of the words it carries.
_COUNTS = re.compile(r"(\d+) (failed|passed|skipped|xfailed|xpassed|error|errors)\b")


def failures(log: pathlib.Path) -> dict[str, str]:
    """``node id -> the one-line reason pytest summarised``, for one run's log."""
    text = log.read_text(errors="replace")
    return {node: (why or "") for node, why in _FAILED.findall(text)}


def counts(log: pathlib.Path) -> dict[str, int]:
    """The run's own totals, read off its last counts line."""
    text = log.read_text(errors="replace")
    lines = [line for line in text.splitlines() if _COUNTS.search(line) and " in " in line]
    if not lines:
        return {}
    found = {word: int(n) for n, word in _COUNTS.findall(lines[-1])}
    found["collected"] = sum(
        found.get(word, 0) for word in ("failed", "passed", "skipped", "xfailed", "xpassed")
    )
    return found


def clause(node: str) -> str:
    """``file::function`` for a node id -- the CLAUSE, with its parametrisation dropped."""
    head = node.split("[", 1)[0]
    return head


def bodies(log: pathlib.Path) -> dict[str, list[str]]:
    """``node id -> the ``E`` lines of its failure block``, for reading a new failure.

    pytest writes one block per failure headed by a rule of underscores carrying the test's
    name; the assertion itself is on the lines prefixed ``E``. The header carries the
    FUNCTION and not the full node id, so a parametrised clause's blocks are collected under
    the function and the caller reads them together -- which is the right granularity anyway,
    since a re-pin is decided per clause and not per case.
    """
    out: dict[str, list[str]] = collections.defaultdict(list)
    current: str | None = None
    for line in log.read_text(errors="replace").splitlines():
        header = re.match(r"^_+ (\S+?) _+$", line)
        if header:
            current = header.group(1)
            continue
        if current and line.startswith("E "):
            if len(out[current]) < 6:
                out[current].append(line[2:].strip())
    return out


def delta(before: pathlib.Path, after: pathlib.Path) -> dict[str, object]:
    """The both-way diff at both granularities, plus each run's own totals."""
    was, now = failures(before), failures(after)
    fixed = sorted(set(was) - set(now))
    new = sorted(set(now) - set(was))
    held = sorted(set(now) & set(was))

    by_clause_was = collections.Counter(clause(n) for n in was)
    by_clause_now = collections.Counter(clause(n) for n in now)
    moved = {
        name: {"before": by_clause_was.get(name, 0), "after": by_clause_now.get(name, 0)}
        for name in sorted(set(by_clause_was) | set(by_clause_now))
        if by_clause_was.get(name, 0) != by_clause_now.get(name, 0)
    }
    text = bodies(after)
    return {
        "before": counts(before),
        "after": counts(after),
        "failures before": len(was),
        "failures after": len(now),
        "still failing": len(held),
        "no longer failing (by exact node id)": len(fixed),
        "newly failing (by exact node id)": len(new),
        "clauses whose failure count MOVED": len(moved),
        "clauses": moved,
        "new": [
            {
                "node": node,
                "clause": clause(node),
                "summary": now[node],
                # Keyed on the FUNCTION, which is what pytest's block header carries.
                "assertion": text.get(node.split("::")[-1].split("[")[0], []),
            }
            for node in new
        ],
        "fixed": [{"node": node, "clause": clause(node), "summary": was[node]} for node in fixed],
    }


def _main() -> int:
    ap = argparse.ArgumentParser(prog="emit_suite_delta", description=__doc__)
    ap.add_argument("--before", type=pathlib.Path, required=True, help="the baseline run's log")
    ap.add_argument("--after", type=pathlib.Path, required=True, help="this cycle's run log")
    ap.add_argument("--report", action="store_true", help="print every moved clause")
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    ns = ap.parse_args()

    for path in (ns.before, ns.after):
        if not path.exists():
            raise SystemExit(f"REFUSED: {path} does not exist")
    # **EACH LOG IS CHECKED AGAINST ITS OWN COUNTS LINE, which is the gate this instrument
    # owes itself.**  pytest states how many tests failed; this module states how many
    # ``FAILED`` lines it could parse. When those disagree the diff is over a subset and
    # every figure is quietly wrong -- measured, the first parser read 251 of 274 because a
    # parametrised id may contain a space, and "0 new, 0 fixed" against the same log looked
    # like a clean self-test. A count that can be verified against the artifact it was read
    # from should be.
    for path in (ns.before, ns.after):
        stated = counts(path).get("failed")
        parsed = len(failures(path))
        if stated is not None and stated != parsed:
            raise SystemExit(
                f"REFUSED: {path} states {stated} failed and this module parsed {parsed} "
                "FAILED line(s). The diff would range over a subset, so every figure it "
                "printed would be wrong by the difference. Fix the parser, not the log."
            )
    found = delta(ns.before, ns.after)
    if not found["failures before"] and not found["failures after"]:
        raise SystemExit(
            "REFUSED: neither log holds a single FAILED line, so every figure below would "
            "be 0 over nothing. A run that was killed leaves a log with no summary -- check "
            "that both logs end in a counts line."
        )

    for key in (
        "failures before",
        "failures after",
        "still failing",
        "no longer failing (by exact node id)",
        "newly failing (by exact node id)",
        "clauses whose failure count MOVED",
    ):
        print(f"{key:40s} {found[key]}")
    for side in ("before", "after"):
        shape = found[side]
        if shape:
            print(
                f"  {side:7s} collected {shape.get('collected', 0)}  "  # type: ignore[union-attr]
                f"passed {shape.get('passed', 0)}  failed {shape.get('failed', 0)}  "  # type: ignore[union-attr]
                f"skipped {shape.get('skipped', 0)}"  # type: ignore[union-attr]
            )

    if ns.report:
        print("\n--- clauses whose failure count moved (before -> after)")
        for name, shape in found["clauses"].items():  # type: ignore[union-attr]
            arrow = "RISES" if shape["after"] > shape["before"] else "falls"
            print(f"  {arrow:6s} {shape['before']:4d} -> {shape['after']:4d}  {name}")

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "delta.json").write_text(json.dumps(found, indent=1) + "\n")
    print(f"\nwritten: {ns.out / 'delta.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
