"""WHERE DOES A BARE ``dict`` REACH THE EMITTED SURFACE, AND WHAT DOCUMENT NODE PUT IT THERE?

    PYTHONPATH=.:src python -m survey dict_positions
    PYTHONPATH=.:src python -m survey dict_positions --report

Writes ``test-results/dict-positions/``.

**THE OWNER, 2026-12-08:** *"I am not sure I want any dicts anywhere in my emitted classes."*

That is the same ruling as the URL one -- *"for the developer experience it is important to
have all of them expressed as the pydantic type.  Every place we do not do this is a
mistake"* -- asked of object positions instead of string ones.  So the question this answers
is not "how many dicts" but **what each one is standing in for**, because the four reasons
have four different answers and only some of them can become a model:

* a **MAPPING** -- ``type: object`` with no ``properties`` and a typed
  ``additionalProperties``.  The keys are open, so no model can name them as fields; the
  pydantic type for it is ``RootModel[dict[K, V]]``, which is a MODEL at the surface and a
  dict underneath.  A caller writes ``x.root[k]`` rather than ``x[k]``.
* an **EXTRAS STORE** -- a class with declared fields AND a typed
  ``additionalProperties``, where the dict is ``__pydantic_extra__``.  This is pydantic's
  own mechanism and the class is already a model; the dict is the store's type, not a
  field's.
* an **UNTYPED OBJECT** -- ``{"type": "object"}`` or ``additionalProperties: true``, which
  states nothing about the value at all.  ``dict[str, Any]`` is the whole of what the
  document says, and a model here would be narrower than its document unless it carries
  ``extra="allow"`` and no fields.
* a **VALUE-SET KEY** -- the key type is a constrained ``str`` (a ``propertyNames``
  pattern, or an enumeration), so the dict is already typed on BOTH sides and the only
  thing missing is that it is spelled ``dict`` rather than a model.

**NO INSTRUMENT ANSWERED IT**, checked against CLAUDE.md's map: ``class_signatures``
reports every published BINDING and what it points at, not what a field is annotated with;
``format_shapes`` groups a ``format`` by the shape of the node stating it, not a type;
``closed_field_lists`` ranges over closed field-selection lists; ``enum_widening`` over
value sets.  The nearest is ``composites``, which groups positions that COMPOSE a ``$ref``.

**THE POPULATION IS EVERY FIELD OF EVERY EMITTED CLASS, plus every extras store and every
root model**, read off the live classes so that what is counted is what a consumer
actually holds -- and keyed back to the DOCUMENT through ``__adcp_schema__``, so a row
says which node to go and read.  A class with no ref is reported as such rather than
dropped: 894 of the tree's declarations carry none, and a census that silently skipped
them would understate itself (``adcp-client-python`` -- the inner-class ref row).
"""

from __future__ import annotations

import argparse
import collections
import importlib
import json
import pathlib
import pkgutil
import sys
import typing
from typing import Any

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "test-results" / "dict-positions"
SCHEMAS = "adcp.types._schemas"


def _mentions_a_dict(annotation: object) -> bool:
    """Does this annotation carry a ``dict`` ANYWHERE in it, however deeply nested?

    Textual, and deliberately: the question is what a consumer READS in the signature, and
    ``list[dict[str, Any]] | None`` reads as a dict to the developer holding it whatever
    the typing machinery calls the outer object.
    """
    return "dict" in str(annotation).lower()


def _kind(node: dict | None, annotation: object) -> str:
    """Which of the four reasons put a dict here, read off the DOCUMENT where possible."""
    if node is None:
        return "no-node-recorded"
    properties = node.get("properties")
    extra = node.get("additionalProperties")
    if node.get("type") == "object" and not properties:
        if extra is True or extra is None:
            return "untyped-object"
        if isinstance(extra, dict) and not extra:
            return "untyped-object"
        if node.get("propertyNames") or node.get("patternProperties"):
            return "mapping-with-a-typed-key"
        return "mapping"
    if properties and isinstance(extra, dict) and extra:
        return "extras-store"
    if extra is True:
        return "untyped-object"
    if "dict[str, Any]" in str(annotation):
        return "untyped-object"
    return "other"


def _node_at(ref: Any) -> dict | None:
    """The document node a ``SchemaRef`` names, or ``None`` where it cannot be read."""
    if ref is None:
        return None
    try:
        from codegen import bundle, patch
    except Exception:  # noqa: BLE001 -- the census still runs without the document half
        return None
    try:
        where = patch.for_build(REPO / "schemas" / "cache" / "3.3")
        doc = bundle.read(where, ref.document)
        pointer = (ref.pointer or "").lstrip("#")
        return bundle.node_at(doc, pointer) if pointer else doc
    except Exception:  # noqa: BLE001
        return None


def _walk() -> tuple[list[dict[str, Any]], int, int]:
    """Every field, extras store and root model of the tree that carries a dict."""
    import pydantic

    package = importlib.import_module(SCHEMAS)
    rows: list[dict[str, Any]] = []
    classes = 0
    fields_seen = 0
    for found in pkgutil.walk_packages(package.__path__, SCHEMAS + "."):
        try:
            module = importlib.import_module(found.name)
        except Exception:  # noqa: BLE001 -- an unimportable module declares nothing here
            continue
        for word, held in vars(module).items():
            if not isinstance(held, type) or held.__module__ != found.name:
                continue
            if word != held.__name__ or not issubclass(held, pydantic.BaseModel):
                continue
            classes += 1
            ref = getattr(held, "__adcp_schema__", None)
            node = None
            for name, info in getattr(held, "model_fields", {}).items():
                fields_seen += 1
                if not _mentions_a_dict(info.annotation):
                    continue
                if node is None:
                    node = _node_at(ref)
                child = (node or {}).get("properties", {}).get(
                    getattr(info, "alias", None) or name
                )
                rows.append(
                    {
                        "where": "field",
                        "module": found.name,
                        "klass": word,
                        "field": name,
                        "annotation": str(info.annotation),
                        "document": getattr(ref, "document", ""),
                        "pointer": getattr(ref, "pointer", ""),
                        "kind": _kind(child if isinstance(child, dict) else None, info.annotation),
                    }
                )
            root = getattr(held, "model_fields", {}).get("root")
            if root is not None and _mentions_a_dict(root.annotation):
                rows[-1]["where"] = "root-model" if rows and rows[-1]["klass"] == word else "field"
            extra = held.model_config.get("extra")
            store = getattr(held, "__pydantic_extra__", None)
            if extra == "allow" and store is not None:
                hint = typing.get_type_hints(held, include_extras=True).get("__pydantic_extra__")
                if hint is not None and _mentions_a_dict(hint):
                    rows.append(
                        {
                            "where": "extras-store",
                            "module": found.name,
                            "klass": word,
                            "field": "__pydantic_extra__",
                            "annotation": str(hint),
                            "document": getattr(ref, "document", ""),
                            "pointer": getattr(ref, "pointer", ""),
                            "kind": "extras-store",
                        }
                    )
    return rows, classes, fields_seen


def _main() -> int:
    parse = argparse.ArgumentParser(description=__doc__)
    parse.add_argument("--out", type=pathlib.Path, default=OUT)
    parse.add_argument("--report", action="store_true", help="print every row")
    ns = parse.parse_args()

    rows, classes, fields_seen = _walk()
    by_kind = collections.Counter(r["kind"] for r in rows)
    by_where = collections.Counter(r["where"] for r in rows)
    docs = {r["document"] for r in rows if r["document"]}

    print(f"classes walked                 {classes:5d}")
    print(f"fields walked                  {fields_seen:5d}")
    print(f"positions carrying a dict      {len(rows):5d}  over {len(docs)} documents")
    print("\nby WHERE the dict sits:")
    for where, count in by_where.most_common():
        print(f"  {count:5d}  {where}")
    print("\nby WHY the document put it there:")
    for kind, count in by_kind.most_common():
        print(f"  {count:5d}  {kind}")

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "dicts.json").write_text(
        json.dumps(
            {
                "classes": classes,
                "fields": fields_seen,
                "positions": len(rows),
                "documents": len(docs),
                "by_where": dict(by_where),
                "by_kind": dict(by_kind),
                "rows": rows,
            },
            indent=1,
            default=str,
        ),
        encoding="utf-8",
    )
    print(f"\nwritten: {(ns.out / 'dicts.json').relative_to(REPO)}")

    if ns.report:
        for kind, _ in by_kind.most_common():
            group = [r for r in rows if r["kind"] == kind]
            print(f"\n=== {kind}  ({len(group)})")
            for r in group[:25]:
                print(f"  {r['klass']}.{r['field']:28} {r['annotation'][:70]}")
            if len(group) > 25:
                print(f"  ... and {len(group) - 25} more")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
