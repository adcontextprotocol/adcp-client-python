"""One name on the whole surface: an object's one domain path (u1vy).

``adcp-client-python-u1vy``.  §1 of ``docs/plan/rebuild-plan.md``:

> **"ONCE" MEANS ONE NAME ON THE WHOLE SURFACE, NOT ONE PER DOMAIN.** An object reachable
> at two domain paths violates this rule even though both names are legitimate
> derivations: the two spellings sit in different domains, and a reader comparing them
> has no way to know they are one object.

And ``docs/plan/alias-layer.md`` §4 states the carve-out the alias layer gets, with its
condition -- CONFINEMENT: *"the compat module exports the second spelling, and the domain
surface does not."*  A module whose path a reader cannot tell from a domain -- ``adcp
.types.buyer``, ``adcp.types.seller``, ``adcp.types.domains.<word>`` -- carrying a word
for an object another domain declares is the one shape the carve-out excludes, and it was
the 66 objects the bead measured at trunk ``5aa37d504`` (263 bindings).  The writer now
confines at write time (``survey/adapter_surface.py``'s ``COMPAT_ROOTS``), retiring
``buyer.py``, ``seller.py`` and ``domains/brand_discovery.py`` outright, and this file is
the instrument that makes the state a MEASUREMENT anyone can re-take rather than a figure
in a commit message: it walks the stated population, writes the artifact under
``test-results/``, and reddens the moment a regeneration re-adds one.

**THE POPULATION IS DERIVED AND STATED.**  Every module a reader could take for a domain
import:

* every module directly under ``adcp.types`` that is neither underscore-private nor one
  of the RESERVED compat roots (``adcp.types`` itself, ``aliases``, ``legacy``,
  ``capabilities``, ``_generated``) -- this is the compiler's domain surface (the one-line
  re-exports of ``_surface.<domain>``) and anything else at that shape;
* every ``adcp.types.domains.<word>`` module the join's writer owns -- the shape our own
  per-document mirror uses, which is why a compat module there was unreadable as one.

A seat that joins the population with nothing edited here is the point of deriving it.

**WHAT COUNTS, per §1's own gate design**: DECLARATIONS and not ``id()``.  "Counting
``id()`` is too STRONG, and it charges us for something we did not do": the type system
interns a constrained-scalar ``Annotated`` and an enum literal, and several documents
each stating the same scalar emit a name at each of their own declaring positions -- every
one of those names IS the name derived at its own declaring position, "so there is no
referencing position to drop and nothing to rename", and a gate keyed on identity reports
them "as a violation with no available repair".  So the objects this instrument binds are
CLASSES (``isinstance(obj, type)``), and the interned aliases and literals are REPORTED in
the artifact under ``interned`` for a reader who wants them, not asserted.

**THE ONE BY-DESIGN PAIR is named rather than excluded silently.**  ``base.AdcpRequest``
and ``base.AdcpResponse`` are hand-written declarations that ``codegen/lower/envelope.py``
re-exports from the generated ``envelopes.py`` -- the compiler's own layout rule for a
type that belongs to no document -- and that pair is the artifact's ``by_design`` row, so
a reader sees it rather than inferring an exclusion from a green.

**THE OTHER QUESTION the bead separates is reported, not asserted**: ``seller.CoreAccount
beside seller.Account is a second word in ONE domain and a different question`` -- an
object carrying two words at ONE seat.  It is the artifact's ``two_words_one_seat`` row.
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SURFACE = ROOT / "src" / "adcp" / "types"
#: Where the instrument writes the measurement the bead asked for: "an artifact path under
#: test-results/, so the 66 is a measurement anyone can re-take".
ARTIFACT = ROOT / "test-results" / "one-name" / "domain-paths.json"

#: The reserved compat roots, THE one place a second spelling may live (alias-layer §4).
#: ``legacy_names`` is upstream's published class names bound to ours -- "an alias is a
#: second spelling of one object", ``survey/emit_legacy_names.py``'s own first paragraph -- and
#: ``compat`` is named for completeness: the module was retired at ``ea2a58cf1`` and no
#: module of ours answers there today.
RESERVED = {
    "adcp.types",
    "adcp.types.aliases",
    "adcp.types.legacy",
    "adcp.types.legacy_names",
    "adcp.types.capabilities",
    "adcp.types._generated",
    "adcp.types.compat",
}

#: The pair §1's envelope layout writes on purpose, cited in the module docstring.
BY_DESIGN = {
    "adcp.types.base.AdcpRequest",
    "adcp.types.envelopes.AdcpRequest",
    "adcp.types.base.AdcpResponse",
    "adcp.types.envelopes.AdcpResponse",
}


def seats() -> dict[str, ModuleType]:
    """The stated population: every module a reader could take for a domain import."""
    found: dict[str, ModuleType] = {}
    for path in sorted(SURFACE.glob("*.py")):
        if path.stem.startswith("_") or path.stem == "__init__":
            continue
        name = f"adcp.types.{path.stem}"
        if name in RESERVED:
            continue
        found[name] = importlib.import_module(name)
    for path in sorted((SURFACE / "domains").glob("*.py")):
        if path.stem.startswith("_") or path.stem == "__init__":
            continue
        name = f"adcp.types.domains.{path.stem}"
        if name in RESERVED:
            continue
        found[name] = importlib.import_module(name)
    return found


def measure() -> dict[str, Any]:
    """The measurement, as the artifact records it and the gate reads it.

    Three partitions, because the bead's questions are three and conflating them is what
    made the 66 a single figure nobody could act on:

    * ``violations`` -- a CLASS at two or more seats, minus the by-design pair.  This is
      the gate.
    * ``interned`` -- a non-class object at two or more seats: the interned aliases and
      literals §1's own gate design excludes, reported for the reader.
    * ``two_words_one_seat`` -- one object carrying two or more words at ONE seat, which
      the bead names "a different question".
    """
    binding: dict[int, dict[str, Any]] = {}
    for seat, module in sorted(seats().items()):
        for word in getattr(module, "__all__", ()):
            obj = getattr(module, word, None)
            if obj is None:
                continue
            binding.setdefault(id(obj), {"obj": obj, "paths": []})["paths"].append(
                (seat, word)
            )
    violations: dict[str, list[str]] = {}
    interned: dict[str, list[str]] = {}
    two_words: dict[str, list[str]] = {}
    for held in binding.values():
        paths = held["paths"]
        at = sorted(f"{seat}.{word}" for seat, word in paths)
        if len(paths) > 1 and len({seat for seat, _ in paths}) == 1:
            two_words[at[0].rsplit(".", 1)[0]] = at
        if len({seat for seat, _ in paths}) < 2:
            continue
        if any(name in BY_DESIGN for name in at):
            continue
        key = f"{getattr(held['obj'], '__name__', repr(held['obj']))}"
        if isinstance(held["obj"], type):
            violations[key] = at
        else:
            interned[key] = at
    return {
        "population": sorted(seats()),
        "violations": violations,
        "by_design": sorted(BY_DESIGN),
        "interned": interned,
        "two_words_one_seat": two_words,
    }


def test_the_population_is_every_module_a_reader_could_take_for_a_domain() -> None:
    """The fire probe: the stated set has members, and the compat roots are not in it.

    ``brand`` is asserted present BY NAME because it is the declaring domain of the bead's
    own example; a population that did not range over it would be the same silence one
    layer up.
    """
    found = seats()
    assert "adcp.types.brand" in found, "the brand domain is not in the population"
    assert len(found) >= 20, f"the population is implausibly small: {sorted(found)}"
    leaked = sorted(set(found) & RESERVED)
    assert not leaked, f"a reserved compat root is a domain seat: {leaked}"


def test_no_object_is_reachable_at_two_domain_paths() -> None:
    """THE GATE: one name on the whole surface, counting declarations.

    A regeneration that re-adds a cross-domain binding -- the writer confining, a new
    marker module at a domain-shaped path -- reddens here by NAME, with every seat the
    object reaches.  The artifact is written first, so a red run leaves the measurement a
    reader can re-take.
    """
    out = measure()
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_text(json.dumps(out, indent=1, sort_keys=True))
    assert not out["violations"], (
        "objects reachable at two domain paths, which §1 forbids in bold capitals "
        "(adcp-client-python-u1vy). Re-run the join's three phases and let the writer "
        "confine, or give the object the one path its declaring position decides:\n"
        + "\n".join(f"  {name}: {at}" for name, at in sorted(out["violations"].items()))
    )


@pytest.mark.parametrize("retired", ["adcp.types.buyer", "adcp.types.seller"])
def test_upstream_s_curated_partial_surfaces_are_retired_not_confined(retired: str) -> None:
    """The seats whose whole content was the forbidden shape do not come back empty.

    Upstream's ``buyer.py`` and ``seller.py`` were hand-written curated partial surfaces --
    "a stable, narrow alternative to importing the whole :mod:`adcp.types` namespace" --
    and every name they carried was a cross-domain second spelling, so the writer retired
    them rather than rewrite them as modules exporting nothing (which
    ``tests_emit/test_the_surface_exports_something.py`` clause 1 calls a defect).  A seat
    that RETURNS is a regeneration re-adding the shape, and the word to reach for is the
    writer's confinement report.
    """
    import importlib.util

    assert importlib.util.find_spec(retired) is None, (
        f"{retired} exists again: a module at a domain-shaped path carrying cross-domain "
        "second spellings is the one shape the alias layer's carve-out excludes (u1vy)"
    )
