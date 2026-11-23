"""Re-pin ``survey/cluster-decisions-applied.json`` onto the names the tree emits NOW.

    PYTHONPATH=.:src python -m survey repin_applied_decisions \
        --was test-results/join/our-HEAD.json --now test-results/join/our.json --write

**A SECOND TABLE WITH THE SAME STALENESS FAILURE MODE AS THE FIRST, and nothing said so.**
``docs/adapter-surface-pipeline.md`` has a whole section on it -- "the table describes the
emission at the commit where the join ran. Change the emission and the table goes stale,
silently" -- and it is written about ``survey/adapter-surface-9.6.1.tsv`` alone.  The applied
cluster decisions are a table of the same shape, read by the same join
(``adapter_surface.Join.asserted`` consults ``ASSERTED`` and then ``_applied()``), and they
pin a CLASS NAME.  So a re-emission that moves a name takes them with it.

**MEASURED on 2026-11-23**: the option D re-emission moved 52 of the 334 entries' targets,
and the join refused on the first one it reached rather than binding 282 and reporting 52 --
which is the right refusal (``asserted``'s own sentence: "an entry whose target is not in the
dump is a FAILURE and not a miss") and a dead end without this tool.  By hand it is 52
judgement calls; derived it is none.

**THE RE-PIN IS DERIVED FROM THE NODE AND NEVER FROM THE NAME.**  A decision's subject is a
position in a document -- the cluster was collected over one -- and the class name is only how
this tree spells it today.  So the join is on ``(document, pointer)``, read off the two OURS
dumps: the stale name is looked up in the WAS dump for the ``ref`` it carried, and the NOW
dump is asked which class sits at that same ``ref``.  Nothing is matched on spelling, on a
prefix or on a suffix, which is what makes this a re-measure rather than a guess.

**AND IT REFUSES RATHER THAN CHOOSING.**  Three answers are not a re-pin and each is
reported by name instead:

* the WAS dump does not declare the stale target either -- the entry was stale BEFORE this
  re-emission and its subject is a question, not a rename;
* the NOW dump declares nothing at that ``ref`` -- the position stopped being declared, which
  is the ``CLOSED, WITH THE DOCUMENT NAMED`` row of ``CLAUDE.md``'s four-shape table and is
  the owner's call;
* the NOW dump declares SEVERAL classes at that ``ref`` -- one subject became many, which is
  ``MAP IT ONE TO MANY`` and needs the row to say which is which.

``--write`` is off by default: the counts print first, as ``survey/apply_cluster_decisions.py``
prints its coverage first, so a run that would move 52 entries says 52 before it moves any.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from survey import adapter_surface  # noqa: E402 -- after the path insert above

APPLIED = pathlib.Path("survey/cluster-decisions-applied.json")
OUT = pathlib.Path("test-results/repin")


def _by_ref(dump: dict) -> dict[tuple[str, str], list[str]]:
    """``(document, pointer)`` -> every dotted class the dump declares there."""
    out: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    for dotted, record in dump["declarations"].items():
        ref = record.get("ref")
        if ref:
            out[(ref[0], ref[1])].append(dotted)
    return out


def _by_signature(was: dict, now: dict, target: str) -> dict[str, object]:
    """``target``'s row joined on ``(module, sig)`` instead of on its node.

    The fall for a declaration the WAS dump holds with no ``ref``.  Narrowed to the target's
    own MODULE, because a signature is a shape and two documents can share one -- and widened
    past the module it would re-pin a decision onto another document's class, which is the
    one mistake a re-pin may not make.  Ambiguity inside the module is reported rather than
    chosen, exactly as a many-target node is.
    """
    record = was["declarations"].get(target)
    if record is None:
        return {
            "was": target,
            "verdict": "ABSENT-FROM-BOTH-DUMPS",
            "why": "neither dump declares this target, so the entry did not go stale in "
            "this re-emission and its subject is a question for the owner",
        }
    sig, module = record.get("sig"), record.get("module")
    if not sig:
        return {
            "was": target,
            "verdict": "NO-NODE-AND-NO-SIGNATURE",
            "why": "the WAS dump declares this target with neither a ref nor a signature, "
            "so nothing about it can be joined and the re-pin declines",
        }
    same = sorted(
        dotted
        for dotted, other in now["declarations"].items()
        if other.get("sig") == sig and other.get("module") == module
    )
    if len(same) == 1:
        return {
            "was": target,
            "verdict": "REPINNED-BY-SIGNATURE",
            "now": same[0],
            "sig": sig,
            "module": module,
        }
    return {
        "was": target,
        "verdict": "SIGNATURE-AMBIGUOUS" if same else "SIGNATURE-GONE",
        "candidates": same,
        "sig": sig,
        "module": module,
        "why": "the module holds "
        + (f"{len(same)} classes" if same else "no class")
        + " of this shape now, so which one the decision meant is the owner's call",
    }


def repins(was: dict, now: dict, applied: dict) -> dict[str, dict[str, object]]:
    """One row per entry whose target moved, settled or refused, keyed by upstream's name.

    **THE KEY IS ``target`` AND READING ``ours`` ANSWERS VACUOUSLY**, which this function did
    on its first run and reported ``0`` for a population of 52.  ``ASSERTED``'s inline entries
    carry ``ours`` and this FILE's carry ``target``; ``adapter_surface._applied`` is the
    adapter between them (``{"ours": row["target"]}``), so a reader of the file reads
    ``target`` and a reader of the join's view reads ``ours``.  An entry whose key is absent
    is skipped by ``entry.get``, so the wrong key does not raise -- it reports an empty
    population, which is :data:`tests_emit.nodeset`'s rule exactly: a count over nothing
    passes every assertion and looks like a clean bill of health.
    """
    now_declares = set(now["declarations"])
    was_refs = {
        dotted: tuple(record["ref"])
        for dotted, record in was["declarations"].items()
        if record.get("ref")
    }
    at_ref = _by_ref(now)
    out: dict[str, dict[str, object]] = {}
    for name, entry in applied.items():
        target = entry.get("target") if isinstance(entry, dict) else None
        if not isinstance(target, str):
            continue
        # The SAME two readings the join makes, in the same order: the dump first and the
        # import second (:func:`adapter_surface.target_resolves` -- "one function so that
        # the instruments cannot come apart about what counts as resolvable").  A
        # ``constraints.py`` alias declares no document-bound class and so is not in the
        # dump, and calling it stale is how four true decisions were refused once.
        if target in now_declares or adapter_surface.target_resolves(target):
            continue
        ref = was_refs.get(target)
        if ref is None:
            # **A DECLARATION THE WAS DUMP HOLDS WITH ``ref: null`` IS NOT A STALE ENTRY**,
            # which this read as one and reported two of.  A class carrying no
            # ``__adcp_schema__`` -- an ``Annotated`` alias, a constrained scalar, a root
            # bound by identity -- is declared and has no NODE, so the pointer join has
            # nothing to join on and says "absent" about something present.  The dump's own
            # structural signature answers instead, narrowed to the module: ``sig`` is the
            # class's resolved schema, which is what ``structural_signature`` compares the
            # two TREES on, so it is the same reading one scope in.
            out[name] = _by_signature(was, now, target)
            continue
        candidates = at_ref.get(ref, [])
        if not candidates:
            out[name] = {
                "was": target,
                "ref": list(ref),
                "verdict": "POSITION-NO-LONGER-DECLARED",
                "why": "nothing is declared at the position this decision was collected "
                "over; CLAUDE.md's CLOSED row, naming the document, is the owner's call",
            }
        elif len(candidates) > 1:
            out[name] = {
                "was": target,
                "ref": list(ref),
                "verdict": "ONE-SUBJECT-MANY-TARGETS",
                "candidates": sorted(candidates),
                "why": "several classes sit at this position now; MAP IT ONE TO MANY needs "
                "the row to say which is which",
            }
        else:
            out[name] = {
                "was": target,
                "ref": list(ref),
                "verdict": "REPINNED",
                "now": candidates[0],
            }
    return out


def name_table_repins(
    was: dict, now: dict, rows: list[dict]
) -> tuple[list[dict], collections.Counter]:
    """:func:`repins`' two readings over ``survey/name-table-9.6.1.json``'s rows.

    **A THIRD TABLE, AND IT IS THE STALEST OF THE THREE.**  ``survey/name_table.py`` reads
    ``/tmp/bind_up.json`` and ``/tmp/bind_ours.json`` -- hardcoded, outside the worktree, and
    measured on 2026-11-23 they were written on **2026-11-12**.  So re-running that
    instrument cannot move its own table: it re-derives the same 12,468 rows from an
    eleven-day-old snapshot of our tree, byte for byte, which is why the first two attempts
    at this repair reported "unchanged" and looked like the table was already current.  That
    is a defect of its own and a different one -- an instrument whose inputs are a path in
    ``/tmp`` cannot answer about the tree it is asked about (``CLAUDE.md``: artifacts belong
    in the worktree) -- and it is NOT repaired here.

    What is repaired here is the part that does not need those inputs: a row whose target the
    live tree no longer binds, where the SAME NODE is declared under a new spelling.  The row
    keeps its meaning and gains the current word.  A row whose target is absent from the WAS
    dump too is left alone and counted, because re-deriving it needs the stale inputs
    replaced rather than a rename followed.
    """
    now_declares = set(now["declarations"])
    was_refs = {
        dotted: tuple(record["ref"])
        for dotted, record in was["declarations"].items()
        if record.get("ref")
    }
    at_ref = _by_ref(now)
    tally: collections.Counter = collections.Counter()
    for row in rows:
        target = row.get("ours")
        if not isinstance(target, str) or target in now_declares:
            tally["already current"] += 1
            continue
        ref = was_refs.get(target)
        candidates = at_ref.get(ref, []) if ref is not None else []
        if len(candidates) == 1:
            row["ours"] = candidates[0]
            row["how"] = f"{row.get('how', '')}+repinned-by-node"
            tally["REPINNED-BY-NODE"] += 1
        elif ref is None:
            tally["no node in the WAS dump -- needs the stale inputs replaced"] += 1
        else:
            tally["node declares none or several now"] += 1
    return rows, tally


def _main() -> int:
    ap = argparse.ArgumentParser(prog="repin_applied_decisions", description=__doc__)
    ap.add_argument("--was", type=pathlib.Path, required=True, help="the OURS dump BEFORE")
    ap.add_argument("--now", type=pathlib.Path, required=True, help="the OURS dump AFTER")
    ap.add_argument("--applied", type=pathlib.Path, default=APPLIED)
    ap.add_argument(
        "--name-table",
        type=pathlib.Path,
        help="re-pin survey/name-table-9.6.1.json's rows instead of the applied decisions",
    )
    ap.add_argument("--write", action="store_true", help="apply the REPINNED rows")
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    ns = ap.parse_args()

    was = json.loads(ns.was.read_text())
    now = json.loads(ns.now.read_text())

    if ns.name_table is not None:
        held = json.loads(ns.name_table.read_text())
        rows, tally = name_table_repins(was, now, held["rows"])
        print(f"name-table rows read          {len(rows)}")
        for reason, n in tally.most_common():
            print(f"  {reason:58s} {n}")
        if ns.write:
            held["rows"] = rows
            ns.name_table.write_text(json.dumps(held, indent=1))
            print(f"written: {ns.name_table}")
        else:
            print("nothing written; pass --write to apply the re-pinned rows")
        return 0

    applied = json.loads(ns.applied.read_text())
    if not applied:
        raise SystemExit(
            f"REFUSED: {ns.applied} holds no entry, so every count below holds vacuously"
        )

    found = repins(was, now, applied)
    tally = collections.Counter(str(row["verdict"]) for row in found.values())
    print(f"entries read                  {len(applied)}")
    print(f"targets the NOW dump lacks    {len(found)}")
    for verdict, n in tally.most_common():
        print(f"  {verdict:28s} {n}")
    for name, row in found.items():
        if not str(row["verdict"]).startswith("REPINNED"):
            print(f"\n  {name}  {row['verdict']}\n    was {row['was']}\n    {row['why']}")

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "repins.json").write_text(json.dumps(found, indent=1) + "\n")
    print(f"\nwritten: {ns.out / 'repins.json'}")

    if ns.write:
        moved = 0
        for name, row in found.items():
            if row["verdict"] == "REPINNED":
                where = (
                    f"at {row['ref'][0]}{row['ref'][1]}, the position this decision was "
                    "collected over"
                )
            elif row["verdict"] == "REPINNED-BY-SIGNATURE":
                where = (
                    f"by structural signature {row['sig']} inside {row['module']}, the "
                    "target carrying no node of its own"
                )
            else:
                continue
            applied[name]["target"] = row["now"]
            applied[name]["why"] = (
                f"{applied[name].get('why', '')} [re-pinned onto {row['now']} {where}, "
                "by survey/repin_applied_decisions.py]"
            ).strip()
            moved += 1
        ns.applied.write_text(json.dumps(applied, indent=1) + "\n")
        print(f"re-pinned {moved} entries in {ns.applied}")
        unsettled = len(found) - moved
        if unsettled:
            print(
                f"{unsettled} entries still name a target the NOW dump lacks, so the join "
                "will refuse on one of them -- each is a row above and an owner's call"
            )
    else:
        print("nothing written; pass --write to apply the REPINNED rows")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
