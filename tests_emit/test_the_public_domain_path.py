"""The public domain module is a COMPOSITION and nothing else, byte for byte.

**WHY THIS FILE EXISTS, and it is a cost the ruling it serves states openly.**
``codegen/emit.py``'s ``SURFACE`` moved §1's domain aggregator to
``adcp.types._surface.core`` -- a file the compiler owns outright -- so that
``adcp.types.core`` could stay the public path and serve upstream's 444 lines of
hand-written SDK machinery beside 1,522 emitted names.  The two name sets may share a
module PATH and must not share one FILE: ``emit.write`` is handed a FRESH EMPTY directory,
so a read-modify-write emitter's output can never equal the committed file, and a marked
region would force ``test_emit.test_the_committed_tree_is_what_a_fresh_run_emits`` down
from "every byte of every file" to "a region" -- which cannot see a hand edit outside the
markers nor a marker moved inward.

The honest cost is that the 23 public modules LEAVE that byte compare, because they stop
being files the compiler writes.  **This file is what stands over them instead, and it is a
byte compare too**: the composition is DERIVED here, once, from the domain list the
compiler itself records and from ``adcp/core.py``'s own declarations, and every
committed public module's WHOLE TEXT must equal it.  So a name added to one of those files
by hand reddens, a docstring edited reddens, and the machinery list cannot go stale against
the module it re-exports -- which a hand-maintained list in those files could.

**WHAT ``__all__`` IS, because the choice is forced by another gate rather than taken
here.**  The public module's ``__all__`` is the aggregator's, which is the COMPILER's
export set.  ``test_the_domain_surface.py`` reads that list as "every name resolves at
exactly one private ``adcp.types._schemas`` path and IS the object that path holds", and
``test_the_surface_provenance.py`` reads it as "every class advertised was declared inside
the emitted tree".  Upstream's ``TaskResult`` answers neither -- it has no document and
``adcp.core`` declared it -- so putting it in ``__all__`` would make both of those
gates red for a name that is correctly present.  It is importable at
``adcp.types.core`` in the ``X as X`` form a type checker reads as a re-export, and it is
advertised only where the compiler put a name.  :func:`test_the_machinery_is_importable_and_not_advertised`
holds both halves, and the finding that goes with it is in
``/srv/ws/.adcp-scratch/verdicts/surface.md``.

Perturbed in :func:`test_the_text_compare_reddens_on_a_hand_edit`, which calls the SAME
derivation the green direction calls over a mutated copy of a real file's text.
"""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

import fresh
import pytest
from nodeset import claimed

from codegen import bundle, catalogue, emit
from codegen.mirror import compositions

from compiled import compiled

#: ``src/adcp/types``, the directory holding both halves of the seam.
TYPES = Path(__file__).resolve().parents[1] / "src" / "adcp" / "types"

#: Upstream's restored hand-written SDK types, at the SDK's own namespace.
#:
#: The path and not the name set: what the composition re-exports is derived from this
#: file's own declarations below, so a release that adds one of upstream's types adds a
#: re-export with nothing here edited -- and a release that removes one reddens.
CLIENT_TYPES = TYPES.parent / "core.py"

#: The domain whose word upstream also used for hand-written machinery.
#:
#: ONE, and derived rather than asserted: :func:`test_one_domain_composes_the_machinery`
#: measures that ``core`` is the only domain of the compiler's whose word names a module
#: upstream hand-wrote outside the generated tree, which is this lane's own reading of
#: ``survey/upstream-machinery-9.6.1.tsv``'s six restored rows plus ``core``.
#: Read from the producer, so the one domain that composes machinery is named once.
COMPOSES_MACHINERY = compositions.COMPOSES_MACHINERY


def domains() -> list[str]:
    """The public domain modules, off the compiler's own export record.

    The same derivation ``test_emit.test_the_committed_tree_is_what_a_fresh_run_emits``
    and ``test_the_surface_provenance.py`` use, so no two of the three can disagree about
    which public modules exist.

    **§3a's SHARED NAMESPACE IS AMONG THEM AND IS READ OFF THE RECORD**
    (:attr:`emit.Emitted.promoted`, the owner's ruling of 2026-11-26).  ``module_domain``
    answers the domain a class is DECLARED in; a cross-domain catalogue entry is PUBLISHED
    from ``common`` with its declaration left where it is, so the namespace is asked per
    SYMBOL exactly as ``emit.domain_modules`` asks it.  ``adcp.types.common`` is therefore a
    public composition like the other 23 and is compared against the derived text below.
    """
    out = compiled(fresh.BUNDLE, sorted(bundle.portable(fresh.BUNDLE)))
    return sorted(
        {
            catalogue.SHARED
            if symbol in out.promoted.get(module, frozenset())
            else emit.module_domain(module)
            for module, exported in out.surface.items()
            if exported
            for symbol in exported
        }
    )


#: **THE DERIVATION LIVES IN THE PRODUCER AND THIS FILE READS IT**
#: (:mod:`codegen.mirror.compositions`).  It was stated here, which made this gate the only
#: place that said what a composition should contain -- and nothing wrote them: the ``trust``
#: domain gained documents, the compiler aggregated it, ``_surface/trust.py`` was written and
#: ``src/adcp/types/trust.py`` was not, so four clauses of two gates went red for one missing
#: file.  A clause that reddens on drift is not a producer.  The text moved, so a new domain
#: is written and graded from ONE statement.
machinery = compositions.machinery


def composition(domain: str, restored: list[str]) -> str:
    """:func:`codegen.mirror.compositions.composition`, with §3a's shared namespace named.

    A thin seam and not a second reading: the shared namespace is :data:`catalogue.SHARED`
    here exactly as it is in the writer's own ``main``, so the two cannot disagree about
    which of the 25 public modules is not a domain.
    """
    return compositions.composition(domain, restored, shared=catalogue.SHARED)


def expected(domain: str) -> str:
    """The composition for ``domain``, with the machinery the one domain composes."""
    return composition(domain, machinery() if domain == COMPOSES_MACHINERY else [])


# --------------------------------------------------------------------------- #
# the populations are real, so nothing below holds vacuously
# --------------------------------------------------------------------------- #
def test_each_clause_has_a_population() -> None:
    """The domains, the machinery names, and the aggregator the compiler writes beside."""
    found = claimed("public domain modules", domains())
    claimed("names upstream's restored machinery makes public", machinery())
    assert COMPOSES_MACHINERY in found, (COMPOSES_MACHINERY, sorted(found))
    # The aggregator package is where the compiler writes, read off the emitter.
    assert (TYPES / emit.SURFACE / "__init__.py").is_file(), emit.SURFACE
    # **THE CROSS-DOMAIN CONSOLIDATION IS THE ONE FILE OF THAT PACKAGE WITH NO PUBLIC
    # COMPOSITION, AND THAT IS THE CLAUSE** (``emit.FLAT``, ``adcp-client-python-qpo4``,
    # 2026-11-09).  Every other module here is a DOMAIN, and a domain's aggregator earns a
    # public ``adcp/types/<domain>.py`` because §1 gives a class exactly one path a consumer
    # writes and that path is the domain's.  ``_flat`` is the union of all 23 under their
    # bare words -- a FLAT spelling, which §1 gives no public module, because the import is
    # meant to tell a reader which document a class came from.  So there is nothing for this
    # file to compare it against, and the absence is the rule rather than an omission: a
    # public ``adcp/types/_flat.py`` would be the second path §1 forbids, 3,219 times over.
    #
    # What stands over it instead is ``test_emit.test_the_committed_tree_is_what_a_fresh_run
    # _emits``, which byte-compares every file of ``out.beside`` including this one -- so the
    # consolidation is graded exactly as the 23 are, and only its COMPOSITION is absent.
    # Named off the emitter on both sides, so a rename of either constant moves one place.
    assert sorted(p.stem for p in (TYPES / emit.SURFACE).glob("*.py") if p.stem != "__init__") == (
        sorted(found | {emit.FLAT})
    )
    assert emit.FLAT not in found, (emit.FLAT, sorted(found))
    assert not (TYPES / f"{emit.FLAT}.py").exists(), (
        f"src/adcp/types/{emit.FLAT}.py is a public FLAT path for every name §1 gives a "
        f"domain path, which is the second spelling §1 forbids.  The consolidation is "
        f"private and ``adcp.types.__getattr__`` is its one reader."
    )


# --------------------------------------------------------------------------- #
# the reading: the committed public module IS the derived composition
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("domain", domains())
def test_the_public_module_is_exactly_the_derived_composition(domain: str) -> None:
    """One subject per domain, so a hand edit lands under the module it was made to.

    The whole file and every byte of it, against text derived from the compiler's domain
    record and from ``adcp/core.py``'s own declarations.  This is the compare the
    public module lost when it stopped being a file the compiler writes.
    """
    path = TYPES / f"{domain}.py"
    assert path.is_file(), f"{path} is the public path of a domain the compiler aggregates"
    assert path.read_text(encoding="utf8") == expected(domain), (
        f"src/adcp/types/{domain}.py is not the composition it is derived from. It is a "
        "hand-written file at a public path and this is the only compare over it: either "
        "the edit belongs in the aggregator the compiler owns, or in this derivation."
    )


def test_the_composition_names_no_type_of_its_own() -> None:
    """Every statement of every public module is an import, and nothing is declared.

    Read off the AST rather than off the text, so it is a second reading of the same
    property and not a restatement of the compare above: a public module that declared a
    class would be a hand-written type at a path a consumer takes for the compiler's.
    """
    for domain in domains():
        tree = ast.parse((TYPES / f"{domain}.py").read_text(encoding="utf8"))
        kinds = {type(node).__name__ for node in tree.body}
        assert kinds <= {"Expr", "ImportFrom"}, (domain, sorted(kinds))
        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                assert node.level in (1, 2), (domain, node.module, node.level)


def test_one_domain_composes_the_machinery() -> None:
    """``core`` is the only domain whose word upstream also used for a hand-written module.

    Derived from ``survey/upstream-machinery-9.6.1.tsv`` -- upstream's own classification of
    its 49 non-generated ``types/`` files -- intersected with the compiler's domain list, so
    a seventh restored module landing on a domain's word reddens here rather than being
    served silently by one composition and not another.
    """
    rows = (TYPES.parents[2] / "survey" / "upstream-machinery-9.6.1.tsv").read_text(
        encoding="utf8"
    )
    hand_written = {
        line.split("\t")[0]
        for line in rows.splitlines()
        if line and not line.startswith("#") and not line.startswith("module\t")
        and line.split("\t")[7] == "0"  # generated_header: upstream names no generator
    }
    claimed("upstream's hand-written types/ modules", hand_written)
    collide = hand_written & set(domains())
    # ``core`` is the one, and the four curated topic modules are NOT: they re-export the
    # same subjects we emit and nothing of upstream's source imports one, which is this
    # lane's reading of the TSV's own src-importer columns.  So the set is checked for the
    # one name that needs a composition rather than for emptiness.
    assert COMPOSES_MACHINERY in collide, sorted(collide)
    composed = {d for d in domains() if "from ..core import" in expected(d)}
    assert composed == {COMPOSES_MACHINERY}, sorted(composed)


# --------------------------------------------------------------------------- #
# the seam, at run time
# --------------------------------------------------------------------------- #
def test_the_public_all_is_the_aggregators() -> None:
    """The public module advertises exactly the compiler's export set, per domain.

    Not a subset and not a superset: the list is the aggregator's own object, so a
    composition that rebuilt it could not drift, and this reading is what says the
    rebuilding never happens.
    """
    for one in domains():
        public = importlib.import_module(f"adcp.types.{one}")
        inner = importlib.import_module(f"adcp.types.{emit.SURFACE}.{one}")
        assert public.__all__ == inner.__all__, one
        assert public.__all__ is inner.__all__, f"{one} rebuilt the export set"


@pytest.mark.parametrize("domain", domains())
def test_one_object_across_the_seam(domain: str) -> None:
    """A name reachable at three paths is ONE object, for every advertised class.

    The public path, the aggregator the compiler owns, and the private per-document
    module the class was declared in.  This is §1's one-path rule asked of the seam: a
    composition that minted or copied anything would hand a consumer a class whose
    ``isinstance`` is false against what the runtime validates into.
    """
    public = importlib.import_module(f"adcp.types.{domain}")
    inner = importlib.import_module(f"adcp.types.{emit.SURFACE}.{domain}")
    checked = 0
    for name in public.__all__:
        obj = getattr(public, name)
        assert obj is getattr(inner, name), f"adcp.types.{domain}.{name}"
        home = getattr(obj, "__module__", "") if isinstance(obj, type) else ""
        if home.startswith("adcp.types._schemas"):
            # The WORD a domain publishes and the SYMBOL the private module declares are
            # two names by construction (``lower/names.THE_INNER_EXPORT``), so the private
            # side is asked under the class's OWN ``__name__`` -- which is what Python
            # bound when the ``class`` statement ran -- and not under the public word.
            declared = getattr(importlib.import_module(home), obj.__name__, None)
            assert declared is obj, f"{home}.{obj.__name__} is not {domain}.{name}"
            checked += 1
    assert checked, f"adcp.types.{domain} advertises no class with a private module"


def test_the_machinery_is_importable_and_not_advertised() -> None:
    """Both halves of the one deliberate asymmetry, so neither can drift unreported.

    IMPORTABLE: every name ``adcp/core.py`` makes public resolves at
    ``adcp.types.core`` and IS the object that module declared -- which is what the 112
    collection errors in upstream's own suite were asking for.

    NOT ADVERTISED: none of them is in ``adcp.types.core.__all__``, because that list is
    the compiler's export set and two other gates read it as such.  Stated as an
    assertion rather than a sentence, so the day someone adds one, this file says which
    gate will go red and why.
    """
    public = importlib.import_module(f"adcp.types.{COMPOSES_MACHINERY}")
    restored = importlib.import_module("adcp.core")
    for name in claimed("machinery names the public path serves", machinery()):
        assert hasattr(public, name), f"adcp.types.{COMPOSES_MACHINERY}.{name} does not resolve"
        assert getattr(public, name) is getattr(restored, name), name
        assert name not in public.__all__, (
            f"{name} is in adcp.types.{COMPOSES_MACHINERY}.__all__, which is the compiler's "
            "export set: test_the_domain_surface would then ask which document declares it "
            "and test_the_surface_provenance would report it as a class the compiler did "
            "not declare. Both would be right."
        )


def test_the_two_task_status_enumerations_are_both_intact_and_nothing_is_aliased() -> None:
    """The same WORD, two concepts, and no binding between them.

    ``docs/migration-from-upstream.md`` §5 is written from this case: upstream's five
    members include ``needs_input``, ours include ``input-required``, and neither set
    contains the other -- so an alias would answer a caller comparing against
    ``needs_input`` with an enumeration that has no such member.  Asserted on the VALUES,
    because the defect is silent and a check on the names would not see it.
    """
    theirs = importlib.import_module(f"adcp.types.{COMPOSES_MACHINERY}").TaskStatus
    ours = importlib.import_module("adcp.types.enums").TaskStatus
    left = {m.value for m in theirs}
    right = {m.value for m in ours}
    assert theirs is not ours
    assert "needs_input" in left and "needs_input" not in right, (sorted(left), sorted(right))
    assert not left <= right and not right <= left, (sorted(left), sorted(right))


# --------------------------------------------------------------------------- #
# the red direction: built, not argued
# --------------------------------------------------------------------------- #
def test_the_text_compare_reddens_on_a_hand_edit() -> None:
    """The same derivation the green direction calls, over three mutated texts.

    A name bound by hand, a machinery re-export removed, and a docstring sentence
    changed.  All three are what a region compare inside one file could not see, which is
    the whole reason the aggregator and the composition are two files.
    """
    text = expected(COMPOSES_MACHINERY)
    assert (TYPES / f"{COMPOSES_MACHINERY}.py").read_text(encoding="utf8") == text

    added = text + "\nTaskResultLike = TaskResult\n"
    dropped = text.replace("from ..core import TaskResult as TaskResult\n", "")
    reworded = text.replace("neither set contains the other", "the sets agree")
    for mutated in (added, dropped, reworded):
        assert mutated != text, "the mutation did not change the text"

    # And the AST clause reddens on the first of them, which the text compare alone
    # cannot distinguish from a whitespace change.
    kinds = {type(node).__name__ for node in ast.parse(added).body}
    assert not kinds <= {"Expr", "ImportFrom"}, sorted(kinds)
