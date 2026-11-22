#!/usr/bin/env python3
"""Rewrite ``src/adcp/types/__init__.py`` from ``codegen.facade``.

``codegen/facade.py`` owns every literal in that file -- ``__all__``, ``_OWNED``,
``_SPELLED`` and ``_NAMES_A_MODULE`` -- and ``codegen/__main__.py`` calls it after the
tree write, from a reading of the committed package rather than of the bundle. Five of
the six layers it unions are ``survey/``'s output, so the facade is a function of the
package and not of the schemas, and re-deriving it does not need a compile.

**THIS EXISTS SO THE FACADE CAN BE RE-DERIVED WITHOUT RE-EMITTING THE TREE.** The only
other caller is a full ``python -m codegen --package``, which rewrites ``_schemas`` and
``_surface`` as well -- so regenerating four literals meant re-emitting 1,051 modules,
and a run naming fewer than every document leaves a short ``_flat`` behind and writes a
short ``__all__`` from it. Run this after ``survey/adapter_surface.py --write``, which is
what moves ``_adapter.__all__``.

    PYTHONPATH=.:src ./.venv/bin/python scripts/regenerate_facade.py
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PACKAGE = REPO / "src" / "adcp" / "types"


def main() -> int:
    sys.path[:0] = [str(REPO), str(REPO / "src")]
    from codegen import facade

    advertised = facade.published(PACKAGE)
    routing = facade.owners()
    path = PACKAGE / facade.MODULE
    path.write_text(facade.module(advertised, routing))
    print(f"facade: {path} advertises {len(advertised)} words as a literal __all__")
    print(
        f"facade: {sum(len(w) for w in routing.owned.values())} words routed to "
        f"{len(routing.owned)} owning modules, {len(routing.names_a_module)} naming a "
        f"module of ours, {len(routing.spelled)} spelled otherwise there"
    )
    for relative, count in facade.silent_publishers(PACKAGE).items():
        print(f"facade: {relative} binds {count} public name(s) and states no __all__")
    for word, why in routing.refused.items():
        print(f"facade: no owning module for {word}: {why}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
