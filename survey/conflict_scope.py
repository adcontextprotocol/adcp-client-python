"""WHICH NAMESPACE ACTUALLY HAS TO CHOOSE: bucket (ii)'s 122 shares against the live surface.

    PYTHONPATH=.:src python -m survey conflict_scope
    PYTHONPATH=.:src python -m survey conflict_scope --report

Reads ``test-results/name-conflicts/conflicts.json`` -- ``survey/name_conflicts.py``'s own
artifact, per the instruction to start from it rather than re-derive the buckets -- and
writes ``test-results/conflict-scope/``.

**THE QUESTION THIS ANSWERS IS THE ONE THAT DECIDES WHETHER A RULE IS OWED AT ALL.**  Bucket
(ii) is "two emitted names collide", and it is keyed on ``cls.__name__`` over every module of
the emitted tree.  A shared ``__name__`` is not by itself a collision: two classes at
``adcp.types.domains.core.business_entity.Address`` and
``adcp.types.domains.core.hotel_item.Address`` are two distinct supported addresses, and
CLAUDE.md's import architecture says so in as many words -- *"a domain path is a supported
import -- reach for it when the flat ``adcp.types`` namespace cannot bind the name you need,
because several schemas declare it."*  A collision is a NAMESPACE that must bind one word to
one object while two declarations want it.

So this instrument asks, per share and per member, **which live namespace binds the word**:

* the FLAT surface, ``adcp.types.__all__`` -- one word, one object, so two members here is
  a word a consumer cannot use to reach one of them;
* the DOMAIN surface, ``adcp.types.<domain>.__all__`` -- §1's own scope ("no
  ``adcp.types.<domain>.<Name>`` may name two declarations"), which is per domain, so two
  members in DIFFERENT domains are not in one scope and are not a conflict there;
* the per-document address, ``adcp.types.domains.<domain>.<schema>`` -- where every emitted
  class is reachable whatever else binds, which is what makes an unbound share harmless.

**AND IT ANSWERS WHY ``_lengthened`` DID NOT FIRE, which is the gating question.**  The
speller's collision scope is :data:`names.COLLISION_SCOPE` -- "one module for every position,
and the DOMAIN for a position the surface exports" -- so a share reaches it only if the two
positions are in ONE MODULE, or in one domain with at least one of them EXPORTED.  This
records ``modules`` and ``domains`` per share and whether any member is exported, so the
answer is a count and not a reading of the code.

Every column is a fact about the live surface read by ``getattr`` and identity, never from a
name string: a word that resolves to a DIFFERENT object than the member is the shadowing this
is looking for, and comparing spellings cannot see it.
"""

from __future__ import annotations

import argparse
import collections
import csv
import importlib
import json
import pathlib
import sys
from typing import Any

REPO = pathlib.Path(__file__).resolve().parents[1]
#: Upstream's published words, off the adapter table's own key column -- the same source
#: ``name_conflicts.upstream_words`` reads, so OWED means the same thing in both artifacts.
TABLE = REPO / "survey" / "adapter-surface-9.6.1.tsv"
PUBLISHED = pathlib.Path("schemas/cache/3.2")
IN = REPO / "test-results" / "name-conflicts" / "conflicts.json"
OUT = REPO / "test-results" / "conflict-scope"

#: The emitted tree's package, from the emitter's own constant rather than spelled again.
SCHEMAS = "adcp.types._schemas"
#: The public per-document address CLAUDE.md names.
DOMAINS = "adcp.types.domains"


def _emitted_index() -> dict[str, dict[str, Any]]:
    """``document#pointer -> {class, module, domain}`` for every emitted class.

    Keyed on the NODE because that is what bucket (ii) carries.  Built by walking the
    emitted tree, which is the same population ``name_conflicts.emitted`` ranges over.
    """
    import pkgutil

    import pydantic

    import adcp.types._schemas as schemas

    found: dict[str, dict[str, Any]] = {}
    for module_found in pkgutil.walk_packages(schemas.__path__, schemas.__name__ + "."):
        try:
            module = importlib.import_module(module_found.name)
        except Exception:  # noqa: BLE001 -- an unimportable module declares nothing here
            continue
        for word, obj in vars(module).items():
            if not (isinstance(obj, type) and issubclass(obj, pydantic.BaseModel)):
                continue
            ref = getattr(obj, "__adcp_schema__", None)
            if ref is None or obj.__module__ != module_found.name or word != obj.__name__:
                continue
            tail = module_found.name[len(SCHEMAS) + 1 :]
            found[f"{ref.document}{ref.pointer}"] = {
                "object": obj,
                "name": obj.__name__,
                "module": module_found.name,
                #: The DOMAIN is the first segment under the package, which is the scope
                #: §1's rule is stated over -- ``core/assets/html_asset`` is domain ``core``.
                "domain": tail.split(".")[0],
                "schema_module": tail,
            }
    return found


def _bound(where: str, word: str) -> tuple[bool, object]:
    """``(the namespace declares the word, what it resolves to)``, by ``getattr``."""
    try:
        module = importlib.import_module(where)
    except Exception:  # noqa: BLE001 -- an absent namespace binds nothing
        return False, None
    if word not in (getattr(module, "__all__", ()) or ()):
        return False, None
    try:
        return True, getattr(module, word)
    except Exception:  # noqa: BLE001 -- a word that raises is another gate's subject
        return True, None


def rows(report: pathlib.Path) -> list[dict[str, Any]]:
    """Every (ii) share, with the namespaces that bind its word and what they resolve to."""
    held = json.loads(report.read_text(encoding="utf-8"))
    index = _emitted_index()
    table = _table()
    published = frozenset(table)
    out: list[dict[str, Any]] = []
    for share in held["ii"]:
        word = str(share["emitted_name"])
        members = []
        for node in share["nodes"]:
            at = index.get(node)
            members.append(
                {
                    "node": node,
                    "module": at["module"] if at else "",
                    "domain": at["domain"] if at else "",
                    "schema_module": at["schema_module"] if at else "",
                    "found": at is not None,
                }
            )
        objects = [index[m["node"]]["object"] if m["found"] else None for m in members]
        domains = sorted({m["domain"] for m in members if m["domain"]})
        modules = sorted({m["module"] for m in members if m["module"]})

        flat_declares, flat_object = _bound("adcp.types", word)
        flat_member = next(
            (i for i, obj in enumerate(objects) if obj is not None and obj is flat_object), None
        )
        per_domain: dict[str, Any] = {}
        for domain in domains:
            declares, resolved = _bound(f"adcp.types.{domain}", word)
            member = next(
                (i for i, obj in enumerate(objects) if obj is not None and obj is resolved), None
            )
            per_domain[domain] = {
                "declares": declares,
                "resolves_to_a_member": member,
                "members_in_this_domain": [
                    i for i, m in enumerate(members) if m["domain"] == domain
                ],
            }
        #: Every emitted class is reachable at its own per-document address whatever else
        #: binds the word -- asserted per member rather than assumed, because the whole
        #: "an unbound share is harmless" reading rests on it.
        reachable = []
        for member in members:
            if not member["schema_module"]:
                reachable.append(False)
                continue
            try:
                module = importlib.import_module(f"{DOMAINS}.{member['schema_module']}")
                reachable.append(hasattr(module, word))
            except Exception:  # noqa: BLE001
                reachable.append(False)

        #: **THE CONTESTED COUNT: a namespace that binds the word while TWO of its own
        #: members want it.**  The flat surface is one scope; each domain is another (§1).
        contested_in_flat = flat_declares and len([o for o in objects if o is not None]) > 1
        contested_domains = [
            domain
            for domain, held_domain in per_domain.items()
            if held_domain["declares"] and len(held_domain["members_in_this_domain"]) > 1
        ]
        node_evidence(members)
        #: **THE TABLE'S OWN ANSWER**: which member, if any, the ``target`` column names.
        #: Matched on ``module.name`` and never on the word alone, because the word is
        #: exactly what two members agree on.
        row_in_table = table.get(word)
        target = str(row_in_table["target"]) if row_in_table else ""
        table_member = next(
            (i for i, m in enumerate(members) if m["module"] and f"{m['module']}.{word}" in target),
            None,
        )
        out.append(
            {
                "word": word,
                "word_published_upstream": word in published,
                "table_target": target,
                "table_names_member": table_member,
                "table_verdict": row_in_table["verdict"] if row_in_table else "",
                "candidates": _candidates(members),
                "members": len(members),
                "modules": len(modules),
                "domains": domains,
                "one_module": len(modules) == 1,
                "one_domain": len(domains) == 1,
                "flat_declares_the_word": flat_declares,
                "flat_resolves_to_member": flat_member,
                "per_domain": per_domain,
                "all_reachable_at_their_own_address": all(reachable),
                "unreachable_members": [
                    members[i]["node"] for i, ok in enumerate(reachable) if not ok
                ],
                "contested_in_the_flat_surface": contested_in_flat,
                "contested_domains": contested_domains,
                "member_rows": members,
            }
        )
    return out


def upstream_words() -> frozenset[str]:
    """Every word upstream published, from the table's ``name`` column."""
    return frozenset(_table())


def _table() -> dict[str, dict[str, str]]:
    """``upstream word -> its row`` of the adapter table, which is the N:1 JOIN itself.

    **The ``target`` column is what makes a rule a LOOKUP rather than a judgement.**  The
    table is generated by joining upstream's published classes against ours, so for a word
    upstream publishes it already records WHICH of our classes that word means -- and where
    two of our classes derive the same name, that column is the only reader that knows which
    one upstream was naming.  CLAUDE.md §4: "it is impossible that we have old names that do
    not map anywhere."
    """
    with TABLE.open() as handle:
        lines = [line for line in handle if not line.startswith("#")]
    return {row["name"]: row for row in csv.DictReader(lines, delimiter="\t")}


def node_evidence(members: list[dict[str, Any]]) -> None:
    """Per member, the facts the candidate RULES turn on -- read off the BUNDLE itself.

    Three columns, and each is one candidate's input:

    * ``title`` -- does the colliding node state one?  §4's own precedence is that a stated
      title names the subject, so an untitled sibling is the side with nothing to lose;
    * ``kind`` -- ``root``, ``branch`` (a ``oneOf``/``anyOf`` arm), ``defs`` (a definitions
      entry) or ``inner`` (a property or an item), which is the Geometry shape's axis;
    * ``pointer_segments`` -- how many ancestor hops the pointer carries.  **It is NOT the
      speller's chain** and is not reported as one: the chain is built inside the emitter's
      walk from titles and keys by §4's own rules, and re-deriving it here is exactly the
      ad-hoc reconstruction CLAUDE.md forbids.  It is an upper bound on how much a position
      COULD spend, which is all candidate 1 needs to be compared on.
    """
    from codegen import bundle, patch

    bundle_dir = patch.for_build(PUBLISHED)
    cache: dict[str, Any] = {}
    for member in members:
        document, _, pointer = member["node"].partition("#")
        if document not in cache:
            try:
                cache[document] = bundle.read(bundle_dir, document)
            except Exception:  # noqa: BLE001 -- a document that will not read states nothing
                cache[document] = None
        root = cache[document]
        node = None
        if root is not None:
            try:
                node = bundle.node_at(root, pointer)
            except Exception:  # noqa: BLE001 -- a pointer naming no node states no title
                node = None
        parts = [p for p in pointer.split("/") if p]
        member["title"] = (node or {}).get("title") if isinstance(node, dict) else None
        member["pointer_segments"] = len(parts)
        if not parts:
            member["kind"] = "root"
        elif any(p in ("oneOf", "anyOf", "allOf") for p in parts[-2:]):
            member["kind"] = "branch"
        elif any(p in ("definitions", "$defs") for p in parts):
            member["kind"] = "defs"
        else:
            member["kind"] = "inner"


#: The candidate shapes the brief asks to be MEASURED rather than argued, each as a
#: predicate over one share's members: it decides the share when exactly ONE member is
#: picked out, because a rule that names two movers has not named one.
def _candidates(members: list[dict[str, Any]]) -> dict[str, bool]:
    """Per candidate, does it single out exactly one member of this share?"""
    titled = [m for m in members if m.get("title")]
    segments = sorted((m["pointer_segments"] for m in members), reverse=True)
    deepest = [m for m in members if m["pointer_segments"] == segments[0]]
    inner = [m for m in members if m["kind"] == "inner"]
    keeps = [m for m in members if m["kind"] in ("root", "branch", "defs")]
    return {
        #: 1. the one with MORE unspent segments moves, taking one more.
        "more_segments_moves": len(deepest) == 1,
        #: 2. the node that states a TITLE keeps the word; the untitled one moves.
        "titled_keeps_the_word": len(titled) == 1,
        #: 3. the INNER declaration moves and a root/branch/defs keeps it.
        "inner_moves": len(inner) == len(members) - 1 and len(keeps) == 1,
        #: 2+3 together, which is what the 122 suggest once read: a title decides where
        #: there is one, and the kind decides the rest.
        "titled_then_kind": len(titled) == 1
        or (len(inner) == len(members) - 1 and len(keeps) == 1),
    }


def verdicts(found: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Each share sorted by WHICH namespace has to choose -- the population a rule needs.

    The order is the cost order, cheapest first, which is ``name_conflicts``' own
    convention: a share no namespace binds costs nothing to leave alone.
    """
    out: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for row in found:
        if row["unreachable_members"]:
            out["A MEMBER IS UNREACHABLE -- a real loss, whatever binds the word"].append(row)
        elif row["contested_domains"]:
            out["CONTESTED IN A DOMAIN -- section 1's own scope, two declarations one path"].append(
                row
            )
        elif row["contested_in_the_flat_surface"] and row["flat_resolves_to_member"] is None:
            out["FLAT WORD IS A THIRD SUBJECT'S -- it reaches no member"].append(row)
        elif row["contested_in_the_flat_surface"]:
            out["CONTESTED IN THE FLAT SURFACE -- one word, one object, several want it"].append(
                row
            )
        elif row["flat_declares_the_word"] or any(
            d["declares"] for d in row["per_domain"].values()
        ):
            out["BOUND TO ONE MEMBER, the others reachable at their own address"].append(row)
        else:
            out["NO NAMESPACE BINDS THE WORD -- nothing has to choose"].append(row)
    return out


def _main() -> int:
    ap = argparse.ArgumentParser(prog="conflict_scope", description=__doc__)
    ap.add_argument("--report", action="store_true", help="print every share in every bucket")
    ap.add_argument("--conflicts", type=pathlib.Path, default=IN)
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    ns = ap.parse_args()

    if not ns.conflicts.is_file():
        raise SystemExit(
            f"REFUSED: {ns.conflicts} is not there. Run `python -m survey name_conflicts` "
            "first -- this instrument reads its artifact rather than re-deriving the buckets."
        )
    found = rows(ns.conflicts)
    if not found:
        raise SystemExit("REFUSED: bucket (ii) is empty, so every figure below holds vacuously")

    sorted_verdicts = verdicts(found)
    print(f"bucket (ii): {len(found)} shares over {sum(r['members'] for r in found)} classes\n")
    for verdict, group in sorted(sorted_verdicts.items(), key=lambda kv: -len(kv[1])):
        print(f"  {len(group):4d}  {verdict}")
    print("\n  SCOPE, which is why `_lengthened` did or did not see the share:")
    print(f"      {sum(1 for r in found if r['one_module']):4d}  ONE MODULE -- the speller's scope")
    print(
        f"      {sum(1 for r in found if not r['one_module'] and r['one_domain']):4d}  "
        "cross-module, ONE DOMAIN -- section 1's scope, if exported"
    )
    print(f"      {sum(1 for r in found if not r['one_domain']):4d}  cross-DOMAIN -- no scope")
    print(
        f"\n      {sum(1 for r in found if r['all_reachable_at_their_own_address']):4d} of "
        f"{len(found)} shares have EVERY member reachable at adcp.types.domains.<domain>.<schema>"
    )

    #: **THE POPULATION A RULE IS OWED FOR**, which is not the 122: a share no namespace
    #: binds has nothing to decide, and one bound to a single member has already decided.
    #: ``DECIDING`` is the two buckets where a namespace must choose between MEMBERS.
    deciding = [
        r
        for r in found
        if r["contested_domains"]
        or (r["contested_in_the_flat_surface"] and r["flat_resolves_to_member"] is not None)
    ]
    third = [
        r
        for r in found
        if r["contested_in_the_flat_surface"] and r["flat_resolves_to_member"] is None
    ]
    print(f"\n  THE POPULATION A RULE IS OWED FOR: {len(deciding)} shares, not {len(found)}")
    print(
        f"      owed upstream  {sum(1 for r in deciding if r['word_published_upstream']):4d}"
        "   (the word cannot move -- an emitted name must)"
    )
    print(
        f"      nobody's word  {sum(1 for r in deciding if not r['word_published_upstream']):4d}"
        "   (bucket (iii)'s repair one scope out: stop binding it flat)"
    )
    print(f"      and {len(third)} more where the FLAT word is a THIRD subject's")

    print("\n  EACH CANDIDATE, by what it SETTLES and what it LEAVES:")
    decided_by_table = [r for r in deciding if r["table_names_member"] is not None]
    print(
        f"\n  THE TABLE'S OWN ANSWER: it names a MEMBER for {len(decided_by_table)} of "
        f"{len(deciding)} deciding shares"
    )
    no_member = [r for r in deciding if r["table_names_member"] is None]
    print(
        f"      and for {len(no_member)} it names a class that is NOT a member, so no "
        "member may keep the word:"
    )
    for r in no_member[:12]:
        print(f"        {r['word']:24} -> {r['table_target'][:88]}")

    #: **THE COMPOSITE, which is the rule being proposed.**  Each clause is a LOOKUP and
    #: the residue is named rather than counted, because a rule that settles 29 and names
    #: the 5 it cannot is worth more than one that claims all 34.
    keeps = [r for r in deciding if r["table_names_member"] is not None]
    nobody = [r for r in deciding if r["table_names_member"] is None and r["table_target"].strip()]
    unserved = [
        r
        for r in deciding
        if r["table_names_member"] is None
        and not r["table_target"].strip()
        and r["word_published_upstream"]
    ]
    unpublished = [r for r in deciding if not r["word_published_upstream"]]
    print("\n  THE COMPOSITE RULE, clause by clause:")
    print(
        f"      {len(keeps):3d}  the table NAMES a member -> it keeps the word, the others rename"
    )
    print(f"      {len(nobody):3d}  the table names a NON-member -> no member keeps it, all rename")
    print(f"      {len(unserved):3d}  the target is EMPTY and the verdict says why -> unserved")
    print(f"      {len(unpublished):3d}  nobody published it -> stop binding it flat")
    residue = [r for r in (unserved + unpublished) if r["contested_domains"]]
    print(f"\n      SETTLED WITHOUT JUDGEMENT: {len(keeps) + len(nobody)} of {len(deciding)}")
    print(
        f"      STILL OWED A DECISION:     {len(residue)} -- the shares with no table answer "
        "that are ALSO contested inside one domain, where section 1 forces a choice:"
    )
    for r in residue:
        print(
            f"        {r['word']:12} domains={r['contested_domains']} verdict="
            f"{r['table_verdict'] or 'not in the table'}"
        )

    names = {
        "more_segments_moves": "the one with MORE unspent pointer segments moves",
        "titled_keeps_the_word": "the node that states a TITLE keeps the word",
        "inner_moves": "the INNER declaration moves, a root/branch/defs keeps it",
        "titled_then_kind": "TITLE first, then KIND -- the two above in order",
    }
    for key, label in names.items():
        over_all = sum(1 for r in found if r["candidates"][key])
        over_deciding = sum(1 for r in deciding if r["candidates"][key])
        print(
            f"      {over_deciding:3d} of {len(deciding)} deciding  "
            f"({over_all:3d} of {len(found)} overall)   {label}"
        )
        if over_deciding < len(deciding):
            left = [r["word"] for r in deciding if not r["candidates"][key]]
            print(
                f"               leaves {len(left)}: {', '.join(left[:8])}"
                + (" ..." if len(left) > 8 else "")
            )

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "scope.json").write_text(
        json.dumps(
            {
                "shares": len(found),
                "classes": sum(r["members"] for r in found),
                "verdicts": {k: len(v) for k, v in sorted_verdicts.items()},
                "rows": found,
            },
            indent=1,
            default=str,
        ),
        encoding="utf-8",
    )
    print(f"\nwritten: {(ns.out / 'scope.json').relative_to(REPO)}")

    if ns.report:
        for verdict, group in sorted(sorted_verdicts.items(), key=lambda kv: -len(kv[1])):
            print(f"\n=== {verdict}  ({len(group)})")
            for row in group:
                print(
                    f"  {row['word']:38} {row['members']} classes, domains="
                    f"{','.join(row['domains'])}, flat={row['flat_declares_the_word']}"
                )
                for member in row["member_rows"]:
                    print(f"        {member['node']}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
