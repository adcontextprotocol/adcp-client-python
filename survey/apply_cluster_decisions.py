"""Apply the 88 cluster decisions to the adapter table, by BUCKET and never in bulk.

    PYTHONPATH=.:src python -m survey apply_cluster_decisions --ours test-results/join/our.json

**THE DECISIONS WERE MADE AND NEVER APPLIED, which is the whole of this.** Ten agents decided
88 clusters -- a bucket, a target and the evidence that chose it. The synthesiser that wrote
them up truncated at 60,000 characters, so 32 of the 88 reached
``docs/plan/the-fifty-three-clusters.md`` and none of the 88 reached
``survey/adapter-surface-9.6.1.tsv``. Every stem that document decides is still unmapped.
The journal is committed verbatim at :data:`JOURNAL`, so this reads it rather than
re-deciding anything, and writes a table the join consumes.

**A BUCKET IS AN INSTRUCTION AND THE FOUR ARE NOT INTERCHANGEABLE**, which is where a bulk
apply goes wrong:

``MAP_IT`` / ``MAP_ONE_TO_MANY`` with a target
    Every name of the cluster binds that target. Applied.
``MAP_IT`` / ``MAP_ONE_TO_MANY`` with an EMPTY target
    **The row names a target PER NAME and the per-name mapping is in the evidence prose.**
    ``Target`` is the worked case: 11 names on 7 classes, "the split is 2/2/2/2/1/1/1, so
    there is no plurality winner", and the decision's own instruction is "split the row
    before you write a binding". Taking a plurality here would bind nine names to the wrong
    class, so these are REPORTED for splitting and never applied.
``EMITTER_DEFECT``
    A subject with no class. It gets emission work or stays open with the document named --
    never a row pointing at the nearest class. **Re-checked against today's tree before
    anything is read off it**, because these agents ran before the 25 union bases landed and
    a row saying a parent is missing may now be wrong.
``CLOSED_NO_SUBJECT``
    No document states the subject. No row, by definition.

**THE TARGET IS VERIFIED AGAINST THE OURS DUMP AND A MISS IS A HARD FAILURE**, which is
``Join.asserted``'s own discipline: "an asserted binding that cannot be resolved is a stale
assertion, not a miss". A decision eight days old can name a class the re-emission renamed,
and the run that carries it is where that must surface.

Writes ``survey/cluster-decisions-applied.json`` -- the table ``Join.asserted`` reads beside
its hand-declared ``ASSERTED`` -- and its report to ``test-results/cluster-decisions/``.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

#: The workflow journal, committed verbatim because it was the only surviving copy and it
#: lived under a session-scoped directory.  Parsed, never edited.
JOURNAL = pathlib.Path("survey/cluster-decisions-wf_3758eba6-cb1.jsonl")

#: The table this writes and ``survey/adapter_surface.py`` reads.  Beside the journal, so a
#: reader sees the input and the output of this instrument in one directory.
APPLIED = pathlib.Path("survey/cluster-decisions-applied.json")

OUT = pathlib.Path("test-results/cluster-decisions")

#: A ``<document>#<pointer>`` token in an evidence paragraph, which is how an
#: ``EMITTER_DEFECT`` row names the node whose class was missing.  Read with a pattern rather
#: than copied into a table here: a quoted pointer is a transcription and goes stale on its
#: own, while the pattern re-reads the decision each run.
_NODE = re.compile(r"([a-z0-9][a-z0-9/_-]*\.json)#(/[^\s,;)'\"]*)")

_BIND = ("MAP_IT", "MAP_ONE_TO_MANY")

#: **THE DECISION'S OWN WORD FOR "DO NOT BIND THIS IN BULK".**  An empty ``target`` is the
#: usual signal, but a row can carry a target AND say its cluster splits -- the
#: ``AcceptedAttestationIssuers`` evidence opens "The cluster splits, and the stem is the
#: half with no class", and binding both its names to one class would be wrong for one of
#: them. Read from the evidence rather than ruled on here: the agents said it.
_SPLITS = re.compile(r"\bSPLIT\b|\bsplits\b|\bsplit the row\b", re.IGNORECASE)


#: The published-name gap this apply is measured against.  ``survey/published_name_gap.py``
#: writes it; the 651 unmapped names and their 340 stems are what the 88 decisions are
#: joined to, so the coverage figure is one artifact against another and not two readings.
GAP = pathlib.Path("test-results/published-gap/gap.json")

#: The address prefix ``survey/adapter_surface.py``'s writer REFUSES, because a loader
#: already answers for it out of the per-document ``_schemas`` tree.  A row at one of these
#: is a true row that changes nothing a consumer can import, which is why it is counted
#: before anything is written rather than discovered afterwards.
_UNWRITABLE = "adcp.types.domains."


def coverage(rows: list[dict], gap: pathlib.Path, table: pathlib.Path) -> dict[str, object]:
    """**THE TWO NUMBERS THAT DECIDE WHETHER TABLE-AND-GENERATE FINISHES THE JOB.**

    1. *How much of the gap the 88 cover.* The write-up's published floor is 249 names over
       the 32 bodies that reached it; the journal holds all 88, so the real figure is above
       that and is measured here rather than guessed.
    2. *How many unmapped names are published ONLY at an* ``adcp.types.domains.*`` *address.*
       ``adapter_surface.owner`` refuses those paths -- "a loader already answers for
       ``adcp.types.domains.core``, at ``types/_schemas/core/__init__.py``" -- so the dotted
       name never matches the origin and phase 3 prints ``NOT WRITTEN``. For such a name a
       correct row moves the table and moves nothing importable, which is the limit of the
       loop and not a property of the decisions.

    Both are printed BEFORE a row is written, because a coverage figure read after the fact
    is a figure about the run rather than about the work remaining.
    """
    import csv

    if not gap.exists():
        return {"available": False, "gap": str(gap)}
    payload = json.loads(gap.read_text())
    unmapped = set(payload["unmapped"])
    stems = payload.get("unmapped_clusters") or []

    decided = {name for row in rows for name in (row.get("upstream_names") or [])}
    decided_stems = {row["stem"] for row in rows}
    covered = unmapped & decided
    stems_covered = {c["stem"] for c in stems if c["stem"] in decided_stems}

    #: Every address the TABLE publishes each unmapped name at, so "only at a domains.*
    #: address" is read off the join's own rows and not inferred from the word.
    addresses: dict[str, set[str]] = collections.defaultdict(set)
    if table.exists():
        with table.open() as handle:
            reader = csv.reader(
                (line for line in handle if not line.startswith("#")), delimiter="\t"
            )
            head = next(reader, None) or []
            where = {key: index for index, key in enumerate(head)}
            for record in reader:
                if len(record) <= max(where.get("module", 0), where.get("name", 0)):
                    continue
                name = record[where["name"]]
                if name in unmapped:
                    addresses[name].add(record[where["module"]])
    only_domains = {
        name
        for name, found in addresses.items()
        if found and all(address.startswith(_UNWRITABLE) for address in found)
    }
    return {
        "available": True,
        "unmapped": len(unmapped),
        "stems": len(stems),
        "covered": len(covered),
        "not_covered": len(unmapped - decided),
        "stems_covered": len(stems_covered),
        "stems_not_covered": len(stems) - len(stems_covered),
        "addressed_in_table": len(addresses),
        "only_at_a_domains_address": len(only_domains),
        "only_at_a_domains_address_sample": sorted(only_domains)[:12],
    }


def decisions() -> list[dict]:
    """The 88 rows, in the order the agents produced them."""
    rows: list[dict] = []
    for line in JOURNAL.read_text().splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        result = record.get("result")
        if isinstance(result, dict):
            rows += result.get("rows", [])
    return rows


def declared(ours: pathlib.Path) -> tuple[set[str], dict[tuple[str, str], str]]:
    """``(every declared dotted path, (document, pointer) -> the class at that node)``.

    The ours dump is ``survey/adapter_surface.py --dump-ours``'s output, which is the whole
    DECLARED tree and not only the public surface -- so a target naming an inner shape is
    verifiable here, and the node index is what an ``EMITTER_DEFECT`` re-check reads.
    """
    payload = json.loads(ours.read_text())["declarations"]
    at_node: dict[tuple[str, str], str] = {}
    for path, entry in payload.items():
        ref = entry.get("ref") or ["", ""]
        if ref[0]:
            at_node.setdefault((ref[0], ref[1]), path)
    return set(payload), at_node


def _resolves(target: str) -> bool:
    """``survey.adapter_surface.target_resolves``, asked here so there is ONE reading.

    The join refuses an asserted target it cannot resolve, and this instrument writes the
    targets it will be asked about -- so the two must agree on what resolvable means or a
    run of this one produces a table the next run of that one rejects. It is the join's
    function and not a copy of it.
    """
    from survey.adapter_surface import target_resolves

    return target_resolves(target)


def apply(rows: list[dict], ours: pathlib.Path) -> dict[str, object]:
    """One verdict per cluster, and the word -> target table for the ones that bind."""
    paths, at_node = declared(ours)
    table: dict[str, dict[str, str]] = {}
    verdicts: list[dict[str, object]] = []
    stale: list[str] = []

    for row in rows:
        stem, bucket = row["stem"], row["bucket"]
        names = list(row.get("upstream_names") or [])
        target = (row.get("target") or "").strip()
        evidence = row.get("evidence") or ""

        if bucket == "CLOSED_NO_SUBJECT":
            #: **RE-CHECKED LIKE AN EMITTER DEFECT, for the same reason.**  A cluster closed
            #: because nothing emitted the subject may have one now: these agents ran before
            #: the 25 union bases and before `format: uuid` reached the tree, so a bucket
            #: claiming absence is suspect by default. CLAUDE.md's four verdicts apply --
            #: DOES NOT REPRODUCE where a class now sits at a node the evidence names.
            now = None
            for document, pointer in _NODE.findall(evidence):
                hit = at_node.get((document, "#" + pointer.lstrip("#")))
                if hit:
                    now = (f"{document}#{pointer}", hit)
                    break
            if now is not None:
                verdicts.append(
                    {
                        "stem": stem,
                        "bucket": bucket,
                        "action": f"RE-OPEN -- DOES NOT REPRODUCE: {now[0]} now carries {now[1]}",
                        "names": len(names),
                        "verdict": "DOES NOT REPRODUCE",
                    }
                )
                continue
            verdicts.append(
                {
                    "stem": stem,
                    "bucket": bucket,
                    "action": "no row",
                    "names": len(names),
                    "verdict": "REPRODUCES -- no class at any node its evidence names",
                }
            )
            continue

        if bucket == "EMITTER_DEFECT":
            #: **RE-CHECKED, because the decision may have been overtaken.**  The node the
            #: evidence names is looked up in today's tree; where a class now sits there the
            #: defect is closed and the row becomes MAP IT onto that class.
            found = None
            for document, pointer in _NODE.findall(evidence):
                hit = at_node.get((document, "#" + pointer.lstrip("#")))
                if hit:
                    found = (f"{document}#{pointer}", hit)
                    break
            if found is None:
                verdicts.append(
                    {
                        "stem": stem,
                        "bucket": bucket,
                        "action": "still open -- no class at any node its evidence names",
                        "names": len(names),
                        "verdict": "REPRODUCES",
                    }
                )
                continue
            node, path = found
            if _SPLITS.search(evidence):
                verdicts.append(
                    {
                        "stem": stem,
                        "bucket": bucket,
                        "action": f"OVERTAKEN but NEEDS SPLITTING -- {node} now carries {path}, "
                        "and the evidence says the cluster splits",
                        "names": len(names),
                        "verdict": "SUBJECT-GONE-COUNT-STALE -- emission closed, rows owed per name",  # noqa: E501
                    }
                )
                continue
            for name in names:
                table[name] = {
                    "target": path,
                    "stem": stem,
                    "why": f"EMITTER_DEFECT closed by the re-emission: {node} now carries {path}",
                }
            verdicts.append(
                {
                    "stem": stem,
                    "bucket": bucket,
                    "action": f"OVERTAKEN -> MAP IT onto {path}",
                    "names": len(names),
                    "verdict": "SUBJECT-GONE-COUNT-STALE -- the emission gap is closed, the "
                    "rows are not",
                    "node": node,
                }
            )
            continue

        if bucket in _BIND and not target:
            verdicts.append(
                {
                    "stem": stem,
                    "bucket": bucket,
                    "action": "NEEDS SPLITTING -- the row names a target per name, in its evidence",
                    "names": len(names),
                }
            )
            continue

        if bucket in _BIND:
            how = "declared in the ours dump"
            if target not in paths:
                if not _resolves(target):
                    stale.append(f"{stem}: {target}")
                    continue
                how = "resolves by import, outside the _schemas dump"
            for name in names:
                table[name] = {
                    "target": target,
                    "stem": stem,
                    "verified": how,
                    "why": evidence[:400],
                }
            verdicts.append(
                {
                    "stem": stem,
                    "bucket": bucket,
                    "action": f"applied -> {target}",
                    "names": len(names),
                }
            )
            continue

        verdicts.append(
            {"stem": stem, "bucket": bucket, "action": "unknown bucket", "names": len(names)}
        )

    if stale:
        raise SystemExit(
            "REFUSED: these decisions name a target the ours dump does not declare, which is "
            "a stale assertion and not a miss -- re-measure the target and correct the "
            "journal rather than binding a guess:\n  " + "\n  ".join(sorted(stale))
        )
    return {"table": table, "verdicts": verdicts}


def _main() -> int:
    ap = argparse.ArgumentParser(prog="apply_cluster_decisions", description=__doc__)
    ap.add_argument("--ours", type=pathlib.Path, required=True, help="the --dump-ours artifact")
    ap.add_argument("--write", action="store_true", help=f"write {APPLIED}")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    ap.add_argument("--gap", type=pathlib.Path, default=GAP, help="published_name_gap's artifact")
    ap.add_argument(
        "--table",
        type=pathlib.Path,
        default=pathlib.Path("survey/adapter-surface-9.6.1.tsv"),
        help="the adapter table, for the addresses each unmapped name is published at",
    )
    ns = ap.parse_args()

    rows = decisions()
    if not rows:
        raise SystemExit(
            "REFUSED: the journal yielded no decision, so every figure below is vacuous"
        )
    #: **PRINTED FIRST, BEFORE A ROW IS WRITTEN.**
    reach = coverage(rows, ns.gap, ns.table)
    if reach.get("available"):
        print(
            f"THE GAP THESE 88 ARE MEASURED AGAINST   {reach['unmapped']} names, {reach['stems']} stems"  # noqa: E501
        )
        print(f"  covered by the 88 decisions           {reach['covered']}")
        print(f"  NOT covered                           {reach['not_covered']}")
        print(
            f"  stems covered / not covered           {reach['stems_covered']} / {reach['stems_not_covered']}"  # noqa: E501
        )
        print(f"  unmapped names the table addresses    {reach['addressed_in_table']}")
        print(
            f"  **published ONLY at adcp.types.domains.* -- a row changes nothing importable**  "
            f"{reach['only_at_a_domains_address']}"
        )
    else:
        print(f"coverage not measured: {reach['gap']} is absent -- run published_name_gap first")
    print()
    result = apply(rows, ns.ours)
    table: dict[str, dict[str, str]] = result["table"]  # type: ignore[assignment]
    verdicts: list[dict[str, object]] = result["verdicts"]  # type: ignore[assignment]

    buckets = collections.Counter(str(v["bucket"]) for v in verdicts)
    actions = collections.Counter(
        str(v["action"]).split(" -> ")[0].split(" --")[0] for v in verdicts
    )
    print(f"decisions in the journal      {len(rows)}")
    for bucket, count in sorted(buckets.items()):
        print(f"  {bucket:22s} {count}")
    print(f"names bound by this run       {len(table)}")
    for action, count in sorted(actions.items(), key=lambda p: -p[1]):
        print(f"  {action:46s} {count}")

    if ns.report:
        for verdict in verdicts:
            print(f"  [{verdict['bucket']:18s}] {verdict['stem']:30s} {verdict['action']}")

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "coverage.json").write_text(json.dumps(reach, indent=1) + "\n")
    (ns.out / "verdicts.json").write_text(json.dumps(verdicts, indent=1) + "\n")
    print(f"written: {ns.out / 'verdicts.json'}")
    if ns.write:
        APPLIED.write_text(json.dumps(table, indent=1, sort_keys=True) + "\n")
        print(f"written: {APPLIED}  ({len(table)} names)")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
