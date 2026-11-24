"""THE OPENAPI SIDE LOWERED TO THE DECIDED KEY, so the join is an EQUALITY and not an overlap.

    PYTHONPATH=.:src python -m survey openapi_decided_key
    PYTHONPATH=.:src python -m survey openapi_decided_key --report

Writes ``test-results/openapi-decided-key/``.

**WHY THIS EXISTS, in the words of the reading that asked for it.**
``docs/plan/the-registry-projection.md``: *"(c) at 57 % is a limit of the join and is reported
as one... Closing (c) needs the TYPES, which means lowering both sides to a comparable key --
the decided key (`catalogue.Admitted.of`) does that for core nodes and there is no equivalent
for the OpenAPI side. That is a second instrument, not a tightening of this one."*  This is
that instrument.  ``survey/registry_projection.py`` joins on field NAMES, which cannot
separate ``{type, value}`` on a registry identifier from ``{type, value}`` on seven core
nodes; 108 of 155 classes were left undecidable by it and every one of them holds a public
word.

**THE KEY IS NOT RE-DERIVED, IT IS REUSED.**  :class:`OpenApiAdmitted` subclasses
``catalogue.Admitted`` and replaces only where a document comes FROM: the OpenAPI spec is one
pseudo-document whose ``$ref``s are all local (``#/components/schemas/X``), which is exactly
the case ``Admitted.target`` already answers -- a local reference names a node of the referrer.
Everything that decides what the key HOLDS -- the annotation screen, the resolved ``$ref``, the
sorted property bag, ``required`` sorted, a combinator's branches as a MULTISET -- is the
compiler's own and is not restated here.  Re-deriving it would be the ad-hoc reconstruction
CLAUDE.md forbids, and the key would be a different key.

**AND AN OPENAPI DIALECT IS NOT JSON SCHEMA, WHICH IS MEASURED RATHER THAN ASSUMED.**  OpenAPI
3 spells nullability ``nullable: true`` where the bundle writes ``type: [x, "null"]``, and it
carries ``discriminator``, ``example`` and ``xml`` that no bundle node states.  Any of those
in a node puts a member in the key that no core key can carry, so the two keys differ for
subjects that are the same.  So the join is run TWICE -- once on the raw nodes, once with a
DECLARED normalisation set (:data:`DIALECT`) stripped -- and both figures are reported.  The
difference between them is the size of the dialect's contribution and nothing is hidden inside
one number.

**IT DECIDES NOTHING AND RETARGETS NOTHING.**  A key match is stronger evidence than a
field-name overlap and it is still structure; CLAUDE.md's record of this program is that
structure cannot decide identity on its own.  The output is a partition and a transition
diff against ``survey/registry_projection.py``'s verdicts, for a later pass to act on.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys
from typing import Any

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "test-results" / "openapi-decided-key"
YAML = REPO / "schemas" / "registry-openapi.yaml"
PROJECTION = REPO / "test-results" / "registry-projection" / "projection.json"
PUBLISHED = pathlib.Path("schemas/cache/3.2")

#: The pseudo-document the OpenAPI spec is keyed as.  One name, because every ``$ref`` in the
#: spec is local and a local reference names a node of the REFERRER
#: (``catalogue.Admitted.target``'s empty-document half).
SPEC = "registry-openapi.yaml"

#: **THE DIALECT'S OWN KEYWORDS, declared because stripping them is a decision and not a
#: cleanup.**  Each would put a member in the key that no bundle node can carry, so a subject
#: the two schemas agree about would key differently for a reason that is about OpenAPI and
#: not about what is admitted:
#:
#: * ``nullable`` -- OpenAPI 3.0's spelling of what the bundle writes ``type: [x, "null"]``;
#: * ``discriminator`` -- OpenAPI's dispatch hint beside a combinator, which the bundle states
#:   as ``const`` on the branch;
#: * ``example``, ``xml``, ``externalDocs`` -- annotations the bundle's own screen would drop
#:   if it had ever seen them.
#:
#: Stripped only in the SECOND pass, and the first pass's figure is reported beside it.
DIALECT = ("nullable", "discriminator", "example", "xml", "externalDocs")


class OpenApiAdmitted:
    """``catalogue.Admitted`` over the OpenAPI spec: one pseudo-document, local ``$ref``s.

    Built by subclassing at call time rather than at import so this module imports without a
    compiler on the path, which is every instrument's own rule here.
    """

    def __new__(cls, spec: dict[str, Any]) -> Any:  # noqa: D102
        from codegen import catalogue

        class _Spec(catalogue.Admitted):
            def __init__(self) -> None:
                #: Every attribute the inherited methods read, set WITHOUT
                #: ``Admitted.__init__``: that constructor globs a bundle directory for its
                #: portable documents, and there is no directory here -- the spec is one
                #: object already in memory.
                self.dir = REPO
                self.documents = frozenset({SPEC})
                self._read = {SPEC: spec}
                self._keys = {}
                self._targets = {}
                self.screens = {}

            def document(self, name: str) -> dict:
                return spec

        return _Spec()


def _strip(node: Any, drop: tuple[str, ...]) -> Any:
    """``node`` with the dialect's own keywords removed, recursively."""
    if isinstance(node, dict):
        return {k: _strip(v, drop) for k, v in node.items() if k not in drop}
    if isinstance(node, list):
        return [_strip(v, drop) for v in node]
    return node


def _core_indexes() -> tuple[dict[Any, list[str]], dict[frozenset[str], list[str]]]:
    """``(decided key -> core nodes, enum MEMBER SET -> core nodes)``, over one walk.

    **TWO INDEXES BECAUSE THE RULE IS PER KIND**, which is this instrument's own output
    turned into its join: *"enums join by member SET, models join by decided KEY."*  The
    decided key keeps enum ORDER in, deliberately -- ``catalogue.value_list``'s own
    measurement is that ``["closed","open"]`` and ``["open","closed"]`` are two vocabularies
    the bundle means to keep apart -- and across TWO SCHEMA SOURCES an order difference is not
    a subject difference.  Measured on the first run of this instrument: the YAML lists
    ``discovery_method`` as ``[direct, authoritative_location, ads_txt_managerdomain,
    adagents_authoritative]`` and the bundle as the same four with the last two swapped, so a
    key-only join answered (b) for a subject both schemas agree about -- and it did that for
    FOUR of the five words this tree had already retargeted on member-set equality.
    """
    from codegen import catalogue, patch

    bundle_dir = patch.for_build(PUBLISHED)
    admitted = catalogue.Admitted(bundle_dir)
    keys: dict[Any, list[str]] = {}
    members: dict[frozenset[str], list[str]] = {}
    for document in sorted(admitted.documents):
        root = admitted.document(document)
        #: ``Admitted.stating`` walks the document's RESOLVED tree -- a ``$ref`` is the thing
        #: it names -- which is the population the decided key is defined over.
        for pointer, node in admitted.stating(document, root):
            at = f"{document}#{pointer or ''}"
            if isinstance(node, dict) and isinstance(node.get("enum"), list) and node["enum"]:
                members.setdefault(frozenset(str(v) for v in node["enum"]), []).append(at)
            try:
                key = admitted.of(document, node)
            except RecursionError:
                continue
            keys.setdefault(key, []).append(at)
    return keys, members


def rows(drop: tuple[str, ...]) -> list[dict[str, Any]]:
    """One row per registry class whose YAML node is known, with the key join's answer."""
    import yaml as yaml_lib

    from codegen import bundle as bundle_mod

    spec = yaml_lib.safe_load(YAML.read_text(encoding="utf-8"))
    projection = json.loads(PROJECTION.read_text(encoding="utf-8"))
    core, core_members = _core_indexes()
    admitted = OpenApiAdmitted(_strip(spec, drop))

    out: list[dict[str, Any]] = []
    for row in projection["rows"]:
        #: **EVERY CANDIDATE IS KEYED, WHICH IS WHAT CLOSES THE REACH GAP.**  A shape several
        #: nodes of the spec share did not single one out, and 32 of the 37 unreached rows
        #: were refused for exactly that -- a node existing several times is not a node
        #: missing.  Each candidate is keyed and the row is (a) if ANY of them agrees with a
        #: core node; ``candidates_agreed`` records whether they answered alike, so an
        #: ambiguity that MATTERS is visible rather than averaged away.
        pointers = (
            [row["yaml_node"]] if row.get("yaml_node") else list(row.get("yaml_candidates") or [])
        )
        if not pointers:
            out.append(
                {
                    "word": row["word"],
                    "was": row["verdict"],
                    "now": "c",
                    "reason": "no-node-of-the-spec-has-this-shape",
                    "why": (
                        "no node of the spec has this class's shape at all -- the generator's "
                        "post-processing moved it, so there is nothing to key"
                    ),
                }
            )
            continue
        stripped = _strip(spec, drop)
        nodes: list[tuple[str, Any]] = []
        for candidate in pointers:
            try:
                nodes.append((candidate, bundle_mod.node_at(stripped, candidate)))
            except Exception:  # noqa: BLE001 -- a pointer naming no node keys nothing
                continue
        if not nodes:
            out.append(
                {
                    "word": row["word"],
                    "was": row["verdict"],
                    "now": "c",
                    "reason": "yaml-pointer-names-no-node",
                    "why": f"none of {len(pointers)} candidate pointer(s) names a node",
                }
            )
            continue
        pointer, node = nodes[0]
        try:
            key = admitted.of(SPEC, node)
        except RecursionError:
            out.append(
                {
                    "word": row["word"],
                    "was": row["verdict"],
                    "now": "c",
                    "reason": "keying-recursed",
                    "why": "keying the YAML node recursed past the limit",
                }
            )
            continue
        #: **THE TEST IS CHOSEN BY THE NODE'S KIND**, which is the rule this instrument's own
        #: first run established. An enum node joins on its member SET; everything else joins
        #: on the decided key.
        answers: list[tuple[str, list[str], str]] = []
        for candidate, held in nodes:
            is_enum = isinstance(held, dict) and isinstance(held.get("enum"), list) and held["enum"]
            if is_enum:
                members = frozenset(str(v) for v in held["enum"])
                answers.append(
                    (
                        candidate,
                        core_members.get(members, []),
                        f"member SET, {len(members)} members, order not read",
                    )
                )
                continue
            try:
                one = admitted.of(SPEC, held)
            except RecursionError:
                continue
            answers.append((candidate, core.get(one, []), "decided KEY"))
        if not answers:
            out.append(
                {
                    "word": row["word"],
                    "was": row["verdict"],
                    "now": "c",
                    "reason": "keying-recursed",
                    "why": "every candidate recursed past the limit",
                }
            )
            continue
        hit = next((a for a in answers if a[1]), answers[0])
        pointer, matched, by = hit
        is_enum = "member SET" in by
        keyed = core.get(key, [])
        out.append(
            {
                "word": row["word"],
                "was": row["verdict"],
                "now": "a" if matched else "b",
                "kind": "enum" if is_enum else "model",
                "joined_by": by,
                "why": (
                    f"its {by} EQUALS that of {len(matched)} core node(s): {matched[0]}"
                    if matched
                    else f"no core node agrees with it on its {by}"
                ),
                #: What the KEY-ONLY join would have said, kept per row so the two
                #: partitions are diffed as transitions rather than recomputed.
                "key_only": "a" if keyed else "b",
                "candidates": len(pointers),
                "candidates_agreed": len({bool(a[1]) for a in answers}) == 1,
                "yaml_node": pointer,
                "core_nodes": matched[:4],
                "core_node_count": len(matched),
            }
        )
    return out


def _main() -> int:
    ap = argparse.ArgumentParser(prog="openapi_decided_key", description=__doc__)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    ns = ap.parse_args()

    if not PROJECTION.is_file():
        raise SystemExit(
            f"REFUSED: {PROJECTION} is not there. Run `python -m survey registry_projection` "
            "first -- this instrument diffs against its verdicts rather than re-deriving them."
        )

    both: dict[str, list[dict[str, Any]]] = {}
    for label, drop in (("raw", ()), ("dialect-stripped", DIALECT)):
        found = rows(drop)
        both[label] = found
        counted = collections.Counter(r["now"] for r in found)
        print(f"\n{label}: {len(found)} classes keyed")
        for verdict in ("a", "b", "c"):
            print(f"  ({verdict}) {counted[verdict]:4d}")

    found = both["dialect-stripped"]
    print("\nKIND-AWARE against KEY-ONLY, as transitions -- the same rows, two tests:")
    #: A row with no ``key_only`` was never keyed at all -- a reach failure -- so the kind
    #: switch cannot apply to it and it is counted apart rather than shown as a transition.
    unkeyed = sum(1 for r in found if "key_only" not in r)
    moved_join = collections.Counter(
        (r["key_only"], r["now"]) for r in found if "key_only" in r and r["key_only"] != r["now"]
    )
    for (was, now), count in sorted(moved_join.items()):
        print(f"  key-only ({was}) -> kind-aware ({now})   {count}")
    print(f"  never keyed at all, so the kind switch cannot reach them   {unkeyed}")
    same = sum(1 for r in found if r.get("key_only") == r["now"])
    print(f"  unchanged by the kind switch   {same}")
    gained = [r for r in found if r.get("key_only") == "b" and r["now"] == "a"]
    if gained:
        print(f"\n  the {len(gained)} rows the kind-aware rule moves INTO (a):")
        for r in gained:
            where = r["core_nodes"][0] if r["core_nodes"] else ""
            print(f"      {r['word']:30} {r['joined_by']}  -> {where}")

    print("\nTHE (c) BUCKET SPLIT BY REASON -- reach versus disagreement:")
    reasons = collections.Counter(r.get("reason", "keys-differ") for r in found if r["now"] == "c")
    for reason, count in reasons.most_common():
        label = "A GAP IN THE JOIN'S REACH" if reason != "keys-differ" else "a real disagreement"
        print(f"  {count:4d}  {reason:28} {label}")

    print("\nTRANSITIONS against survey/registry_projection.py's verdicts, dialect-stripped:")
    moved = collections.Counter(
        (r["was"], r["now"]) for r in both["dialect-stripped"] if r["was"] != r["now"]
    )
    for (was, now), count in sorted(moved.items()):
        print(f"  ({was}) -> ({now})   {count}")
    held = sum(1 for r in both["dialect-stripped"] if r["was"] == r["now"])
    print(f"  unchanged         {held}")

    was_c = [r for r in both["dialect-stripped"] if r["was"] == "c"]
    print(f"\nTHE 108 THE FIELD-NAME JOIN COULD NOT DECIDE: {len(was_c)} of them here")
    for verdict, count in collections.Counter(r["now"] for r in was_c).most_common():
        print(f"  now ({verdict})  {count}")

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "keyed.json").write_text(
        json.dumps({"dialect": list(DIALECT), "passes": both}, indent=1, default=str),
        encoding="utf-8",
    )
    print(f"\nwritten: {(ns.out / 'keyed.json').relative_to(REPO)}")
    if ns.report:
        for r in both["dialect-stripped"]:
            print(f"  {r['word']:34} ({r['was']}) -> ({r['now']})  {r['why'][:70]}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
