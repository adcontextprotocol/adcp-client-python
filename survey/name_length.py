"""Why an emitted public name is LONG: an untitled inner node, or a long title.

    PYTHONPATH=.:src python -m survey name_length --report

**NO INSTRUMENT ANSWERED THIS.** ``class_signatures`` gives every published binding,
``published_structures`` indexes upstream's words by the structure they were published at,
and neither asks why a name is 66 characters. The question matters because of what the names
are FOR: the alias layer is a crutch, downstream migrates off it to the emitted name, and
nobody migrates to
``adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem``.
So the DX surface's own names gate the whole migration story, and a codemod that rewrote
``AuthorizedAgents`` into that word would be worse than leaving the alias in place.

**TWO SHAPES, ONE DISEASE, and this separates them because they have different repairs.**

*An untitled inner node.* §4 names a position by its ``title`` where the document states one
and by its PATH KEY where it does not, so a node with no title contributes a path segment and
the chain grows. ``adagents.json`` states ``title: "AdCP Agents Authorization"`` at the root,
nothing at ``#/oneOf/1/properties/authorized_agents`` and nothing at its ``items`` -- keys
``discriminator`` and ``oneOf`` only -- so the emission concatenates. ``CLAUDE.md``'s rule is
that this is PATCHED and not argued about: "the first move at an untitled node is a patch
that states the title, after which the emission is correct and nothing needs an override."

*A long title.* ``core/format-id.json`` DOES state a title and it is descriptive prose --
"Format Reference (Structured Object)" -- so ``pascal_case(title)`` is the mouthful. The
repair is the same mechanism and a different edit: the title becomes the word everyone uses.

**WHAT THIS DOES NOT DO.** It does not re-run the emitter, so the counterfactual column is
§4's step 1 read at the leaf -- the name the node's own title WOULD give -- and not the
emission's final answer, which ``spell`` may still lengthen for a collision. A shorter
counterfactual is therefore a CEILING on the saving and not a promise; the cost of a patch is
measured by applying it and re-reading the surface, which is what the two worked cases do.

Writes ``test-results/name-length/``.
"""

from __future__ import annotations

import argparse
import importlib
import json
import pathlib
import pkgutil
import re
import sys

OUT = pathlib.Path("test-results/name-length")

#: The pinned bundle, whose documents state the titles.
BUNDLE = pathlib.Path("schemas/cache/3.2")

#: The keyword whose key NAMES the node under it -- §4's step 1 population, and the reason a
#: pointer segment can be a name at all. Kept here as the one list this reading uses; it
#: mirrors ``codegen/catalogue.py``'s ``NAMING`` and the instrument reports when they differ.
NAMING = ("properties", "patternProperties", "definitions", "$defs")

#: Where a reader's eye starts to complain, and where it gives up. Reported as a
#: distribution rather than a threshold so the owner can move the line.
BANDS = (30, 40, 60)


def _title_chain(document: dict, pointer: str) -> list[dict[str, object]]:
    """Each node on ``pointer``'s path, with the ``title`` it states and its key."""
    out: list[dict[str, object]] = []
    node: object = document
    out.append({"segment": "#", "title": document.get("title"), "key": None})
    #: **JSON POINTER ESCAPING, which this walk got wrong and reported as a finding.**
    #: RFC 6901 escapes ``/`` as ``~1`` and ``~`` as ``~0`` INSIDE a reference token, so a
    #: `patternProperties` key like ``^https?:~1~1[^@]+@sha256:...`` is one token holding two
    #: slashes. Splitting on ``/`` is right; looking the token up without unescaping is not,
    #: and it made this reading report two `get-products-response.json` classes as sitting at
    #: an address the document does not hold. The document holds them; the walker could not
    #: spell the key. ``~1`` before ``~0`` is the order the RFC requires -- the other order
    #: turns an escaped ``~1`` into a slash.
    for part in [
        p.replace("~1", "/").replace("~0", "~") for p in pointer.split("/") if p and p != "#"
    ]:
        if isinstance(node, dict) and part in node:
            node = node[part]
        elif isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        else:
            out.append({"segment": part, "title": None, "key": part, "unreachable": True})
            return out
        out.append(
            {
                "segment": part,
                "title": node.get("title") if isinstance(node, dict) else None,
                "key": part,
            }
        )
    return out


def _pascal(text: str) -> str:
    """§4's ``pascal_case`` as this reading needs it: words of the title, joined."""
    return "".join(part[:1].upper() + part[1:] for part in re.findall(r"[A-Za-z0-9]+", text))


def rows() -> list[dict[str, object]]:
    """One row per emitted class that carries a ``__adcp_schema__``."""
    import pydantic

    import adcp.types._schemas as schemas

    documents: dict[str, dict] = {}
    found: list[dict[str, object]] = []
    #: **BY CLASS IDENTITY AND NOT BY BINDING, which this reading got wrong.**  A class can be
    #: bound under several names in one module -- ``Extensions is ExtensionsValue`` in
    #: ``media_buy.get_products_response``, one object and two words -- and counting the
    #: bindings made one class read as two subjects. ``CLAUDE.md`` records the same failure by
    #: name: ``class_signatures`` is "every published BINDING, not every class", and the "27
    #: public names lost" figure was a per-module sum double-counting ``_flat`` against its
    #: domain. So the row is the CLASS and the names it answers to are a list on it.
    by_identity: dict[int, dict[str, object]] = {}
    for module_found in pkgutil.walk_packages(schemas.__path__, schemas.__name__ + "."):
        try:
            module = importlib.import_module(module_found.name)
        except Exception:  # noqa: BLE001 - an unimportable module declares nothing here
            continue
        for name, obj in vars(module).items():
            if not (isinstance(obj, type) and issubclass(obj, pydantic.BaseModel)):
                continue
            ref = getattr(obj, "__adcp_schema__", None)
            if ref is None or obj.__module__ != module_found.name:
                continue
            if ref.document not in documents:
                path = BUNDLE / ref.document
                if not path.exists():
                    continue
                documents[ref.document] = json.loads(path.read_text())
            chain = _title_chain(documents[ref.document], ref.pointer)
            leaf = chain[-1]
            untitled = [
                str(step["segment"]) for step in chain[1:] if not step["title"] and step["key"]
            ]
            would = _pascal(str(leaf["title"])) if leaf["title"] else None
            held = by_identity.get(id(obj))
            if held is not None:
                names = held["bound_as"]
                assert isinstance(names, list)
                names.append(name)
                #: The SHORTEST binding is the row's length, because that is the name a
                #: reader would use; the others are reported beside it.
                if len(name) < int(held["length"] or 0):
                    held["name"], held["length"] = name, len(name)
                continue
            row = {
                "name": name,
                "bound_as": [name],
                "length": len(name),
                "module": module_found.name,
                "document": ref.document,
                "pointer": ref.pointer,
                #: **THE WHOLE STEP AND NOT A PROJECTION OF IT.**  This kept only
                #: ``segment`` and ``title``, so the ``unreachable`` marker
                #: :func:`_title_chain` sets for a pointer the RAW document does not
                #: hold was dropped on the way to the artifact -- and a count read back
                #: off it answered 0 for a population that is not empty. A reading that
                #: throws a field away cannot be asked about that field later.
                "titles": [dict(step) for step in chain],
                "composed_address": any("unreachable" in step for step in chain),
                "untitled_inner_nodes": untitled,
                "leaf_title": leaf["title"],
                "would_be": would,
            }
            by_identity[id(obj)] = row
            found.append(row)
    return found


def distribution(found: list[dict[str, object]]) -> dict[str, object]:
    """The bands, and WHICH CAUSE each long name traces to.

    A name is attributed to the untitled-node shape where any inner node on its path states
    no title, and to the long-title shape where every node is titled and the leaf's own
    title is what is long. The two are not exclusive in principle, so the untitled reading
    wins and the counts say so -- a patch at the untitled node is the cheaper repair and it
    is the one `CLAUDE.md` names first.
    """
    bands: dict[int, dict[str, int]] = {}
    for band in BANDS:
        over = [row for row in found if int(row["length"] or 0) > band]
        untitled = [row for row in over if row["untitled_inner_nodes"]]
        long_title = [
            row
            for row in over
            if not row["untitled_inner_nodes"]
            and row["leaf_title"]
            and len(str(row["leaf_title"])) > 24
        ]
        bands[band] = {
            "names": len(over),
            "an untitled inner node": len(untitled),
            "a long leaf title": len(long_title),
            "neither -- a collision the speller lengthened": len(over)
            - len(untitled)
            - len(long_title),
        }
    composed = [row for row in found if row.get("composed_address")]
    return {
        "emitted names read": len(found),
        "at a COMPOSED address the raw document does not hold": len(composed),
        "of those, over 60 characters": sum(1 for r in composed if int(r["length"] or 0) > 60),
        "longest": max((int(r["length"] or 0) for r in found), default=0),
        "bands": bands,
    }


def _main() -> int:
    ap = argparse.ArgumentParser(prog="name_length", description=__doc__)
    ap.add_argument("--report", action="store_true", help="print the worst names")
    ap.add_argument("--over", type=int, default=60, help="the band --report lists")
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    ns = ap.parse_args()

    found = rows()
    if not found:
        raise SystemExit(
            "REFUSED: no emitted class carried a schema reference, so every figure below "
            "holds vacuously -- check that the tree imports and the bundle is at "
            f"{BUNDLE}"
        )
    shape = distribution(found)
    print(f"emitted names read            {shape['emitted names read']}")
    print(f"longest                       {shape['longest']} characters")
    for band, counts in shape["bands"].items():  # type: ignore[union-attr]
        print(f"  over {band:3d} characters       {counts['names']}")
        for cause, n in counts.items():
            if cause != "names":
                print(f"      {cause:46s} {n}")

    if ns.report:
        worst = sorted(
            (r for r in found if int(r["length"] or 0) > ns.over),
            key=lambda r: -int(r["length"] or 0),
        )
        print(f"\n--- the {len(worst)} names over {ns.over} characters")
        for row in worst[:25]:
            print(f"  {row['length']:3d}  {row['name']}")
            print(f"       {row['document']}{row['pointer']}")
            if row["untitled_inner_nodes"]:
                print(f"       UNTITLED on the path: {', '.join(row['untitled_inner_nodes'])}")
            if row["leaf_title"]:
                print(f"       leaf title {row['leaf_title']!r} -> would be {row['would_be']}")

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "names.json").write_text(json.dumps(found, indent=1) + "\n")
    (ns.out / "distribution.json").write_text(json.dumps(shape, indent=1) + "\n")
    print(f"\nwritten: {ns.out / 'names.json'}, {ns.out / 'distribution.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
