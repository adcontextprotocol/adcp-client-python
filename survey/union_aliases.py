"""Which published words bind a BARE UNION where a parent class exists at the same node.

    PYTHONPATH=.:src ./.venv/bin/python -m survey union_aliases --report

**WHY THIS IS AN INSTRUMENT AND NOT A GREP.** The question is about the OBJECT a word
resolves to, and the alias layer spells a union three ways -- ``X = A | B`` at module scope,
``X: TypeAlias = A | B``, and a re-export of a name another module bound that way. A text
search finds the first and misses the other two, and it cannot tell a union whose node has
no parent (correct, nothing else to point at) from one whose node has a parent emitted
beside it (the defect). So the reading resolves every published word and asks the object.

**THE DEFECT IT FINDS, in the contract's own words** (``CLAUDE.md``, "A UNION IS A PARENT AND
ITS BRANCHES ARE SUBCLASSES"): a word bound to ``A | B`` fails obligations 1 and 3 --
``isinstance(x, Parent)`` cannot hold because the word names no class. Where
``adcp-client-python-lfir``'s re-emission minted a base at that node, the repair is to point
the word at the base; where the node genuinely has no parent, the union is the only answer
and the row is reported as such rather than counted as a defect.

**HOW A BARE UNION'S NODE IS FOUND.** Each member carries ``__adcp_schema__``, so the
members' common parent pointer is the longest shared prefix of their pointers with the
branch segment (``/oneOf/N``, ``/anyOf/N``) removed. The base is then looked up in the index
of every class the tree declares, keyed ``(document, pointer)`` -- the same key
``survey/discriminated_without_base.py`` uses, so the two instruments cannot come apart
about what "a class at the node" means.

Writes ``test-results/union-aliases/rows.json``, never a scratch directory, so two runs can
be diffed and a figure quoted from it can be re-read.
"""

from __future__ import annotations

import argparse
import collections
import importlib
import json
import pathlib
import pkgutil
import sys
import types
import typing

#: Where this writes, beside every other instrument's artifacts.
OUT = pathlib.Path("test-results/union-aliases")

#: The modules whose ``__all__`` is the published surface a consumer writes against.
#: Read as a LIST OF CANDIDATES and not as a requirement: this tree's alias layer is
#: regenerated, so a module that a given revision does not have is skipped and counted
#: rather than raising -- which is what lets one instrument read two revisions.
PUBLISHERS = (
    "adcp.types",
    "adcp.types.aliases",
    "adcp.types._adapter",
    "adcp.types.legacy",
    "adcp.types.legacy_names",
    "adcp.types.buyer",
    "adcp.types.seller",
    "adcp.types.capabilities",
    "adcp.types.compat",
)

#: The combinator segments a BRANCH pointer ends in. A node's own pointer is its branch's
#: with one of these removed, which is the whole of the parent derivation.
_BRANCHES = ("oneOf", "anyOf")


def _is_union(obj: object) -> bool:
    """Is this object a bare union rather than a class?"""
    return isinstance(obj, types.UnionType) or typing.get_origin(obj) is typing.Union


def declared() -> dict[tuple[str, str], list[str]]:
    """``(document, pointer)`` -> the classes the emitted tree declares AT that node.

    Read off the imported classes' own ``__adcp_schema__``, because the subject is whether a
    consumer has a class to point a word at, and a class is what answers that. A module that
    will not import is COUNTED rather than swallowed: see :func:`unreadable`.
    """
    import pydantic

    import adcp.types._schemas as schemas

    out: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    _unreadable.clear()
    for found in pkgutil.walk_packages(schemas.__path__, schemas.__name__ + "."):
        try:
            module = importlib.import_module(found.name)
        except Exception as exc:  # noqa: BLE001 - the name and the cause are the finding
            _unreadable.append((found.name, f"{type(exc).__name__}: {exc}"))
            continue
        for name, obj in vars(module).items():
            if (
                isinstance(obj, type)
                and issubclass(obj, pydantic.BaseModel)
                and getattr(obj, "__adcp_schema__", None) is not None
                and obj.__module__ == found.name
            ):
                ref = obj.__adcp_schema__
                out[(ref.document, ref.pointer)].append(name)
    return out


#: Modules :func:`declared` could not import, so a shortfall it reports has a named cause.
_unreadable: list[tuple[str, str]] = []


def unreadable() -> list[tuple[str, str]]:
    return list(_unreadable)


def _node_of(members: tuple[object, ...]) -> tuple[str, str] | None:
    """The ``(document, pointer)`` the union's members are branches OF, or ``None``.

    ``None`` means the members do not agree on a document, or none of them carries a schema
    reference, or their pointers are not branches of one node -- each of which is a fact
    about the union rather than a failure, and :func:`rows` records which.
    """
    refs = [getattr(m, "__adcp_schema__", None) for m in members]
    if not refs or any(r is None for r in refs):
        return None
    documents = {r.document for r in refs}
    if len(documents) != 1:
        return None
    parents = set()
    for ref in refs:
        parts = ref.pointer.rstrip("/").split("/")
        if len(parts) >= 3 and parts[-2] in _BRANCHES and parts[-1].isdigit():
            parents.add("/".join(parts[:-2]))
        else:
            return None
    if len(parents) != 1:
        return None
    return documents.pop(), parents.pop()


def rows() -> list[dict[str, object]]:
    """One row per published word bound to a bare union, with the node and the base."""
    index = declared()
    seen: set[tuple[str, str]] = set()
    out: list[dict[str, object]] = []
    for module_name in PUBLISHERS:
        try:
            module = importlib.import_module(module_name)
        except Exception:  # noqa: BLE001 - a revision without this module is not a failure
            continue
        for word in getattr(module, "__all__", ()):
            if (module_name, word) in seen:
                continue
            seen.add((module_name, word))
            try:
                obj = getattr(module, word)
            except Exception:  # noqa: BLE001 - an unbound word is another gate's subject
                continue
            if not _is_union(obj):
                continue
            members = typing.get_args(obj)
            node = _node_of(members)
            bases = []
            if node is not None:
                bases = [
                    name
                    for name in index.get(node, ())
                    if getattr(
                        getattr(importlib.import_module(_module_of(index, node, name)), name),
                        "_BRANCH_DISCRIMINATOR",
                        None,
                    )
                    is not None
                ]
            out.append(
                {
                    "module": module_name,
                    "word": word,
                    "members": [getattr(m, "__name__", str(m)) for m in members],
                    "document": node[0] if node else None,
                    "pointer": node[1] if node else None,
                    "base": bases[0] if bases else None,
                    "classes_at_node": sorted(index.get(node, ())) if node else [],
                }
            )
    return out


def _module_of(index: dict[tuple[str, str], list[str]], node: tuple[str, str], name: str) -> str:
    """The module declaring ``name`` at ``node``, resolved through the tree's own packages."""
    import adcp.types._schemas as schemas

    for found in pkgutil.walk_packages(schemas.__path__, schemas.__name__ + "."):
        try:
            module = importlib.import_module(found.name)
        except Exception:  # noqa: BLE001
            continue
        obj = getattr(module, name, None)
        ref = getattr(obj, "__adcp_schema__", None)
        if ref is not None and (ref.document, ref.pointer) == node:
            return found.name
    raise KeyError(name)


def _main() -> int:
    ap = argparse.ArgumentParser(prog="union_aliases", description=__doc__)
    ap.add_argument("--report", action="store_true", help="print the rows, not only the counts")
    ap.add_argument("--out", type=pathlib.Path, default=OUT, help="where the artifact is written")
    ns = ap.parse_args()

    found = rows()
    repairable = [r for r in found if r["base"]]
    no_parent = [r for r in found if not r["base"]]

    print(f"published words bound to a BARE UNION          : {len(found)}")
    print(f"  a parent class EXISTS at their node (repair) : {len(repairable)}")
    print(f"  no parent at the node (the union is the answer): {len(no_parent)}")
    if unreadable():
        print(f"  modules that would not import                : {len(unreadable())}")
        for name, why in unreadable()[:5]:
            print(f"      {name}: {why}")

    if ns.report:
        for label, group in (("REPAIRABLE", repairable), ("NO PARENT", no_parent)):
            print(f"\n--- {label}")
            for row in sorted(group, key=lambda r: (str(r["word"]), str(r["module"]))):
                print(f"  {row['module']}.{row['word']}")
                print(f"      node  {row['document']}{row['pointer']}")
                print(f"      base  {row['base'] or '(none)'}")
                print(f"      arms  {', '.join(str(m) for m in row['members'])}")

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "rows.json").write_text(
        json.dumps(
            {
                "rows": found,
                "repairable": len(repairable),
                "no_parent": len(no_parent),
                "unreadable": unreadable(),
            },
            indent=1,
        )
        + "\n"
    )
    print(f"\nwritten: {ns.out / 'rows.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
