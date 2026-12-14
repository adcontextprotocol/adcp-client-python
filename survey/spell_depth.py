"""How much lengthening the speller ACTUALLY spends, and on what.

    PYTHONPATH=.:src python -m survey spell_depth

**THIS EXISTS BECAUSE A FIGURE OF MINE WAS READ AS EVIDENCE IT COULD NOT CARRY.**
``survey/name_length.py`` reports a cause per long name and its third column --
"neither -- a collision the speller lengthened" -- is **0 at every band**. That zero was read
as proof that the speller never lengthens for a real collision and therefore lengthens
unconditionally. It is not: the column is the RESIDUE of that instrument's own precedence
rule, which attributes a name to the untitled-node shape first and to a collision only if
neither other shape explains it. It says nothing about what the speller did.

This instrument asks the speller instead. It wraps ``codegen.lower.names._lengthened`` over a
full emit and records, per declared position, the chain it was spelled from and the DEPTH
spent -- depth 1 being the leaf word alone and ``len(chain)`` the whole path.

**AND THE ANSWER IS THAT THE SPELLER IS ALREADY LEAF-SCOPED.** Measured over bundle 3.2:
1,475 of 1,693 positions, 87%, are spelled at depth 1. The 218 that lengthen do so on real
collisions, which is what ``_lengthened``'s loop is: it starts every chain at depth 1 and
grows only a group that still shares a name. So "change the speller to take the leaf" is
already true of seven positions in eight, and for the other 218 the leaf genuinely collides
-- six sibling branches of ``adagents.json`` all derive the leaf ``DelegationType``.

**THE CONCATENATION IS UPSTREAM OF THE DEPTH CHOICE**, which is where a repair has to look:
116 positions carry a FIRST segment already longer than 40 characters and the longest single
leaf word is 62, so the chain arrives pre-concatenated from the hop fold that builds it. A
101-character name whose chain is two segments spent depth 2 of 2 -- it was not the whole path.

Writes ``test-results/name-length/depth-census.json``.
"""

import collections
import json
import sys
from pathlib import Path

sys.path[:0] = [".", "src"]
from codegen import bundle, emit, patch
from codegen.lower import names as lower_names


def main() -> int:
    """Run the census and write the artifact."""
    seen = {}
    orig = lower_names._lengthened

    def spy(
        chains,
        occupied=frozenset(),
        surface=frozenset(),
        exports=frozenset(),
        subjects=frozenset(),
        declaring=frozenset(),
    ):
        spelled, shared = orig(chains, occupied, surface, exports, subjects, declaring)
        for p, name in spelled.items():
            chain = chains[p]
            depth = next(
                (d for d in range(1, len(chain) + 1) if lower_names.spelling(chain, d) == name),
                None,
            )
            seen[p] = {
                "name": name,
                "chain": list(chain),
                "depth": depth,
                "leaf": lower_names.spelling(chain, 1),
                "segments": len(chain),
            }
        return spelled, shared

    lower_names._lengthened = spy

    build = patch.for_build(Path("schemas/cache/3.2"), patch.crossable())
    docs = sorted(bundle.portable(build))
    emit.emit(build, docs)

    rows = list(seen.values())
    by_depth = collections.Counter(r["depth"] for r in rows)
    grew = [r for r in rows if (r["depth"] or 1) > 1]
    leaf_long = [r for r in rows if len(r["leaf"]) > 40]
    first_long = [r for r in rows if r["chain"] and len(r["chain"][0]) > 40]
    out = {
        "positions spelled": len(rows),
        "by depth spent": dict(sorted(by_depth.items(), key=lambda kv: (kv[0] is None, kv[0]))),
        "depth 1 (leaf alone)": by_depth.get(1, 0),
        "lengthened (depth > 1)": len(grew),
        "leaf word itself over 40 chars": len(leaf_long),
        "FIRST segment over 40 chars (already concatenated upstream of spell)": len(first_long),
        "longest name": max((len(r["name"]) for r in rows), default=0),
        "longest leaf word": max((len(r["leaf"]) for r in rows), default=0),
    }
    Path("test-results/name-length").mkdir(parents=True, exist_ok=True)
    Path("test-results/name-length/depth-census.json").write_text(
        json.dumps({"summary": out, "rows": rows}, indent=1) + "\n"
    )
    for k, v in out.items():
        print(f"  {k:68s} {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
