#!/usr/bin/env python3
"""Rewrite ``src/adcp/types/__init__.py`` from ``codegen.facade``.

``codegen/facade.py`` owns every literal in that file -- ``__all__``, the owner table
(``_OWNED``, ``_SPELLED``, ``_PUBLISHER_ROUTED``, ``_NAMES_A_MODULE``), the
``if TYPE_CHECKING:`` re-export block and ``_RENAMED_COUNTERPARTS`` -- and
``codegen/__main__.py`` calls it after the tree write, from a reading of the committed
package rather than of the bundle. Most of what it reads is ``survey/``'s output rather
than the compiler's, so the facade is a function of the package and not of the schemas,
and re-deriving it does not need a compile.

**WHAT DECIDES EVERY BINDING IS ``survey/identifier-resolution.tsv``** (THE RESOLUTION,
``docs/plan/architecture.md`` §10a). ``facade.owners`` renders that table's
``adcp.types`` rows and refuses -- nothing written, the identifiers named -- an
advertised word with no row, a row whose target this tree does not bind, and a table
whose recorded emitted-tree digest is not the committed tree's. So this script runs
AFTER ``python -m survey resolution --write`` in the regeneration order, and a refusal
here is the resolution being stale, never a formatting fault.

**WHAT IT DOES NOT OWN IS THE LOOKUP.** The consult chain is
``src/adcp/types/_lookup.py``, a hand-written module that is type-checked and linted like
any other; this script rewrites the literals and the shim around them and never that
file. A run that reports a changed table has changed a GENERATED input; a change to how a
word is resolved is an edit to ``_lookup.py`` and shows up in no run of this script.

**THIS EXISTS SO THE FACADE CAN BE RE-DERIVED WITHOUT RE-EMITTING THE TREE.** The only
other caller is a full ``python -m codegen --package``, which rewrites ``_schemas`` and
``_surface`` as well -- so regenerating four literals meant re-emitting 1,051 modules,
and a run naming fewer than every document leaves a short ``_flat`` behind and writes a
short ``__all__`` from it. Run this after ``survey/adapter_surface.py --write``, which is
what moves ``_adapter.__all__``.

    PYTHONPATH=.:src ./.venv/bin/python scripts/regenerate_facade.py

**AND IT IS THIS STEP THAT A ``--package`` RUN DOES OUT OF ORDER, which is why running it
again after one is not belt-and-braces.** ``codegen/__main__.py`` performs the facade step
at the end of its own run, from a reading of the committed package -- so it reads the alias
layer built against the PREVIOUS tree, before ``survey/adapter_surface.py --write`` and
``python -m survey emit_legacy_names`` have rebuilt it against the new one. Measured
2026-12-02: a stale layer makes ``facade.owners`` skip every candidate on ``ImportError``
and the routing comes back EMPTY, which used to be written out as a facade whose ``if
TYPE_CHECKING:`` block had no body -- an ``IndentationError`` and a package that does not
import at all. ``facade.module`` refuses that now and names this order in the refusal, so
the failure arrives as one sentence rather than as three later defects.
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
