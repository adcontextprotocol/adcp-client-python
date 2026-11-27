"""**THE TYPED REASON, GATED IN BOTH DIRECTIONS -- which is the half that keeps it honest.**

:class:`adcp.types._base.Reason` replaced a free-text ``attribution`` that named a markdown
file, a section number and a grid cell.  The whole argument for the replacement is that an
enumeration member is CHECKABLE and a prose path is not, so the replacement is worth
nothing unless something actually checks it -- and checking it in one direction is not
enough:

* **a check that only asks "does every member have a section"** lets the guide document
  members the compiler cannot emit.  A reader goes looking for the node that produced one
  and there is none, which is the same dead reference the prose path was, one level up.
* **a check that only asks "is every member reachable"** lets the enumeration grow members
  the guide never documents.  The member's name becomes the whole of its explanation, and a
  name is not a reason.

So there are two tests below and they are deliberately not folded into one: they fail for
different causes, with different owners, and a single assertion over an intersection would
report either as the other.

**WHY THE REACHABILITY HALF READS THE FRESH TREE AND NOT THE COMMITTED ONE.**  The
committed tree is regenerated on its own schedule -- a whole-bundle emission is expensive
enough that lanes sequence theirs rather than each paying for one -- so between a change to
the minting site and the next regeneration the committed tree carries the OLD field.  A gate
reading it would be red for every member for reasons that have nothing to do with the
member, which is a gate that teaches a reader to ignore it.  ``tests_emit/fresh.py`` builds
the tree from the codegen in the working copy, which is the thing this gate is actually
about, and is what every other grading reader here already uses.

**AND THE GUIDE HALF GREPS THE MEMBER'S VALUE, not its name.**  The value is what the
emitted artifact carries and what a consumer sees, so it is the string a reader arrives at
the guide holding.  Grepping the NAME would pass on a page that documented
``NO_TYPE_TO_CARRY_THE_FACT`` while the artifact said ``no-type-to-carry-the-fact``, and the
reader with the artifact in hand would find nothing.
"""

from __future__ import annotations

import importlib
import re
from pathlib import Path

import compared
from nodeset import claimed

from adcp.types._base import REASONS, Reason
from codegen import harness

#: The page that owes one subsection per member.  ONE declaration of the path, because two
#: readers below need it and a second literal is how a moved page leaves one of them
#: grading a file that no longer exists.
GUIDE = Path(__file__).resolve().parents[1] / "docs" / "guide" / "5-faithfulness.mdx"

#: **A member the bundle cannot produce, with the reason it cannot.**  Empty, and that is
#: the measurement rather than an aspiration: all nine members are reached by the tree a
#: fresh run emits.
#:
#: It exists because the alternative to an allowlist here is DELETING a member the bundle
#: happens not to exercise today, and some of these decide a case before it arrives -- the
#: list-valued ``items`` row in the plan decides one the bundle states nowhere.  A member
#: parked here is still gated by the guide half, so it cannot be an undocumented member; it
#: is only excused from having a live site.
#:
#: **It may SHRINK and may not grow without the reason being written here**, which is the
#: ratchet shape this repository already uses for an obligation registry.
UNREACHABLE: dict[Reason, str] = {}


def _sections() -> dict[str, str]:
    """Each ``## 5.n <heading>`` of the guide, mapped to the text under it.

    Split on the heading rather than searched as one blob, because the claim the first test
    makes is "the member has a SECTION", not "the member's value appears somewhere on the
    page".  A value mentioned in passing inside §5.2's argument is not a section about it --
    and §5.2 does mention several, which is exactly the false pass this split prevents.
    """
    text = GUIDE.read_text(encoding="utf-8")
    parts = re.split(r"^## (.+)$", text, flags=re.MULTILINE)
    # ``re.split`` with one group yields [preamble, heading, body, heading, body, ...].
    return {parts[i].strip(): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def test_every_reason_has_a_section_of_the_guide_that_names_it() -> None:
    """**The guide cites the member; the code names no file, section or paragraph.**

    One subsection per member, HEADED by the member's value, so a reader who has an
    ``Approximation`` in front of them can go from the string it carries to the section
    that explains it without reading the page.  The heading is the thing asserted and not
    merely a mention: a member argued about inside another section has no section of its
    own, and §5.2 names several members while being about none of them.
    """
    headed = _sections()
    claimed("sections of the faithfulness guide", set(headed))

    #: value -> the heading whose text IS that value, which is the correspondence the
    #: guide's own convention promises (``## 5.3 \`no-rule-carries-the-conditional\``).
    owned = {
        member.value: heading
        for member in Reason
        for heading in headed
        if member.value in heading
    }
    missing = sorted(member.value for member in Reason if member.value not in owned)
    assert not missing, (
        f"{len(missing)} reason(s) have no section of {GUIDE.name} heading them: "
        f"{missing}.  A member with no section is a name standing in for an explanation, "
        "which is what the free-text attribution was -- add a subsection stating what "
        "could not be carried, why the approximation is right there, and what "
        "strict_validate still enforces"
    )

    #: **The other direction over the SAME page**: a section headed by a string that looks
    #: like a reason and names no member.  Caught here rather than in its own test because
    #: it is one reading of one artifact, and because the failure is the same editorial
    #: mistake seen from the other side.
    shaped = re.compile(r"^5\.\d+ `([a-z][a-z-]+)`$")
    stray = sorted(
        found.group(1)
        for heading in headed
        if (found := shaped.match(heading.strip())) and found.group(1) not in REASONS
    )
    assert not stray, (
        f"{GUIDE.name} documents {len(stray)} reason(s) the enumeration does not hold: "
        f"{stray}.  Either the member was renamed and the section was not, or the guide "
        "documents a reason the compiler cannot emit -- which is the dead reference a "
        "typed reason exists to prevent"
    )


def test_every_reason_is_produced_by_some_node_of_the_bundle() -> None:
    """**A member nothing produces is dead, and says so.**

    Over the tree a FRESH run emits, through ``compared.pairs()`` -- the same pairing every
    other grading reader here uses, so this ranges over the population they range over and
    not over a set of its own.

    The assertion is an EQUALITY against the enumeration and not a floor, which is the
    difference between this and a coverage count: a member reached by no node is reported
    by name, and a member reached by a node while sitting in :data:`UNREACHABLE` is reported
    too.  The second half is what stops the allowlist from going stale -- an entry that has
    become false is as misleading as a missing one, and nothing else would ever look at it.
    """
    produced = {
        one.reason
        for ref, model, accept, module in compared.pairs()
        for one in harness.declarations_of(
            model if isinstance(model, type) else importlib.import_module(module)
        )
    }
    claimed("reasons the emitted tree produces", produced)

    #: Every value the artifact carries that the enumeration does not hold.  ``approximate``
    #: refuses one at mint time, so this can only fire on a tree older than the enumeration
    #: -- which is worth a named failure rather than a confusing absence below.
    foreign = sorted(produced - REASONS)
    assert not foreign, (
        f"the tree carries {len(foreign)} reason(s) the enumeration does not hold: "
        f"{foreign}.  approximate() refuses a value off the enumeration, so this is a tree "
        "emitted before the enumeration changed -- regenerate it"
    )

    dead = sorted(m.value for m in Reason if m.value not in produced and m not in UNREACHABLE)
    assert not dead, (
        f"{len(dead)} reason(s) are produced by no node of the bundle and are not declared "
        f"unreachable: {dead}.  A member nothing can emit is dead -- either a handler "
        "stopped passing it, or it never had a site and belongs in UNREACHABLE with the "
        "reason written down"
    )

    revived = sorted(m.value for m in UNREACHABLE if m.value in produced)
    assert not revived, (
        f"{len(revived)} reason(s) are declared UNREACHABLE and the tree produces them: "
        f"{revived}.  The allowlist may shrink and may not lie -- delete the entry"
    )
