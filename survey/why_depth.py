"""WHY each lengthened position lengthened, and whether the segments bought anything.

    PYTHONPATH=.:src python -m survey why_depth

``survey/spell_depth.py`` says HOW MUCH the speller spends -- 1,475 of 1,693 positions at
depth 1. This says WHY the rest spend more, and the answer is not one reason.
``_lengthened``'s own loop grows a group on FOUR conditions, only the first of which is a
collision between siblings::

    len(ps) > 1                                        shared with a sibling
    name in occupied                                   taken by an IMPORT
    name in surface and any(p in exports for p in ps)  taken by the domain SURFACE
    name in subjects and any(p in declaring ...)       taken by a document SUBJECT

So "either something shares the depth-1 word or the group grew for a reason that is not a
collision" has a third answer: it grew because the word is taken by a scope WIDER than the
group, which is legitimate and is not a collision. This instrument names which clause fired,
at which depth, for every position that moved.

**AND IT FOUND THAT SIX OF THE WORST NAMES COLLIDE WITH THEIR OWN DUPLICATE.**
``AuthorizedAgentsItemPublisherProperties`` is claimed at depth 1 by exactly two positions:
the real address ``#/oneOf/1/properties/authorized_agents/items/oneOf/3`` and the overlay
twin ``#/oneOf/1/allOf/0/anyOf/0/...`` that mints a second class for the same subject. The
duplicate is the entire collision, so removing it lets the legitimate name fall from 85
characters to 39 with no rule changed.

Writes ``test-results/name-length/why-depth.json``.
"""

import collections
import json
import sys
from pathlib import Path

sys.path[:0] = [".", "src"]
from codegen import bundle, emit, patch
from codegen.lower import names as lower_names


def main() -> int:
    """Replay the lengthening loop, recording why each group grew."""
    rows = {}
    orig = lower_names._lengthened

    def spy(
        chains,
        occupied=frozenset(),
        surface=frozenset(),
        exports=frozenset(),
        subjects=frozenset(),
        declaring=frozenset(),
    ):
        spelled, colliding = orig(chains, occupied, surface, exports, subjects, declaring)
        # replay the loop, recording WHY each group grew at each step
        depth = dict.fromkeys(chains, 1)
        why = collections.defaultdict(list)
        first = {}
        while True:
            cur = {p: lower_names.spelling(chains[p], depth[p]) for p in chains}
            groups = {}
            for p, n in cur.items():
                groups.setdefault(n, []).append(p)
            if not first:
                first = {p: (cur[p], tuple(sorted(groups[cur[p]]))) for p in chains}
            grew = False
            for name, ps in groups.items():
                reasons = []
                if len(ps) > 1:
                    reasons.append("shared with a sibling")
                if name in occupied:
                    reasons.append("taken by an IMPORT (occupied)")
                if name in surface and any(p in exports for p in ps):
                    reasons.append("taken by the domain SURFACE")
                if name in subjects and any(p in declaring for p in ps):
                    reasons.append("taken by a document SUBJECT")
                if not reasons:
                    continue
                for p in ps:
                    if depth[p] < len(chains[p]):
                        why[p].append(
                            {"depth": depth[p], "name": name, "reasons": reasons, "group": len(ps)}
                        )
                        depth[p] += 1
                        grew = True
            if not grew:
                break
        final = {p: lower_names.spelling(chains[p], depth[p]) for p in chains}
        fg = {}
        for p, n in final.items():
            fg.setdefault(n, []).append(p)
        for p in chains:
            if depth[p] > 1:
                rows[p] = {
                    "final": final[p],
                    "depth": depth[p],
                    "segments": len(chains[p]),
                    "depth1": first[p][0],
                    "shared_at_depth1": list(first[p][1]),
                    "still_sharing_at_final": len(fg[final[p]]) > 1,
                    "why": why.get(p, []),
                }
        return spelled, colliding

    lower_names._lengthened = spy
    build = patch.for_build(Path("schemas/cache/3.2"), patch.crossable())
    emit.emit(build, sorted(bundle.portable(build)))
    lower_names._lengthened = orig

    reasons = collections.Counter()
    for r in rows.values():
        for step in r["why"]:
            for why in step["reasons"]:
                reasons[why] += 1
    out = {
        "positions that lengthened": len(rows),
        "lengthening steps by reason": dict(reasons),
        "still sharing at the depth spent": sum(
            1 for r in rows.values() if r["still_sharing_at_final"]
        ),
        "NOT sharing at the depth spent": sum(
            1 for r in rows.values() if not r["still_sharing_at_final"]
        ),
    }
    Path("test-results/name-length").mkdir(parents=True, exist_ok=True)
    Path("test-results/name-length/why-depth.json").write_text(
        json.dumps({"summary": out, "rows": rows}, indent=1) + "\n"
    )
    for k, v in out.items():
        print(f"  {k:46s} {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
