"""The two import boundaries that are about DESIGN, asserted rather than trusted.

``docs/plan/architecture.md`` §10 says which two those are, and why there used to be
a third.  The third was a prohibition on the LOWERINGS: a module under
``codegen/lower/`` could name ``codegen.compiler`` and ``codegen.refusal`` and
nothing else of this package, because ``codegen.emit`` held the dispatch table and
imported every lowering -- so an import back the other way closed a cycle, and under
``runpy`` (``python -m codegen.emit``) that cycle resolved into TWO module objects
rather than into an ``ImportError``.  ``codegen.emit`` was bound once as ``__main__``
and once under its own name, and a class held by identity across that boundary is two
classes.

``codegen/__main__.py`` is the structural fix and it retires that rule.  ``python -m
codegen`` executes a file no module of the compiler imports, so ``codegen.emit`` is
imported once by name on every path, and a caller reaching the per-node decision by
name reaches the ONE decider.  The rule it replaced was never about design -- it was a
workaround for the double binding, and its price was callables carried on
:class:`codegen.compiler.Module` so that the walk could reach ``emit`` without naming
it.  Those are gone with it.

What remains are the two boundaries the architecture decides on their own merits:

* **§8 -- no Pydantic in the walk.**  The seam with ``datamodel-code-generator``'s
  model layer is one-way: the walk DECIDES and the renderer WRITES.  A node's
  decision expressed as a ``DataType``, a ``Field`` or an ``Annotated`` is a decision
  made in the renderer's vocabulary, which is how a rendering detail comes to decide a
  type.  So :data:`MODEL_LAYER` is importable by ``codegen/render.py``, and by the
  verifier (which reads emitted classes and is the other side of the boundary), and by
  nothing else -- with ONE named exception, :data:`MODEL_LAYER_EXCEPTIONS`, which says
  what forces it and which row retires it.  :data:`SECTION_8_BANS` is the section's own
  list of paths, asserted to be inside the graded population so an exemption cannot
  quietly take one of them out of it.
* **§9 -- no walk in the verifier.**  One body of code deciding what the model states
  and what the document states agrees with itself by construction, so a defect in it
  is green on BOTH sides.  The verifier therefore reads the document of record and the
  emitted package, and never the walk that produced them.

Resolved by AST and not by grep, for three reasons a text search gets wrong:

* ``from codegen import compiler, emit`` is one statement naming two modules, and a
  line-oriented search reports the line rather than the names.
* ``from . import emit`` and ``from .. import emit`` name the same module without the
  string ``codegen`` appearing anywhere, so a grep for ``codegen.emit`` misses them
  entirely.  :func:`_resolved` walks the relative level the way Python does.
* a lazy ``import codegen.emit`` inside a function body is a dodge indistinguishable
  from a comment to a grep.

So the walk visits every ``Import`` and ``ImportFrom`` node at any depth, including
one inside a function, a ``try`` or an ``if TYPE_CHECKING`` block -- a
``TYPE_CHECKING`` import is still a violation, because it hides the dependency from
the type checker without removing it.

Perturbed, and each half separately: ``import pydantic`` in
``codegen/lower/containers.py`` reddens
:func:`test_the_walk_does_not_import_the_model_layer` and names that module; ``from
codegen import emit`` in ``codegen/harness.py`` reddens
:func:`test_the_verifier_does_not_import_the_walk` and names that import.  A rule
nothing can break is a finding about the rule.
"""

from __future__ import annotations

import ast
import dataclasses
import functools
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any

import fresh
import pytest

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "codegen"

#: Every PACKAGE under ``codegen``, dotted, derived from the tree rather than written
#: out: it decides which ``from X import y`` statements can reach a MODULE through
#: ``y``, and a subpackage added later must not quietly stop being resolved.
PACKAGES = frozenset(
    {"codegen"}
    | {
        ".".join(("codegen", *d.relative_to(PKG).parts))
        for d in PKG.rglob("*")
        if d.is_dir() and (d / "__init__.py").exists()
    }
)

#: §8's banned names.  Three spellings of the model layer: ``pydantic`` is the
#: runtime, ``pydantic_core`` its validator, and ``datamodel_code_generator`` the code
#: generator whose MODEL layer this package drives.  A dotted submodule of any of them
#: is the same import and is matched by prefix.
MODEL_LAYER = frozenset({"pydantic", "pydantic_core", "datamodel_code_generator"})

#: The RENDERER, by path under ``codegen/``: the one module on the walk's side of the
#: package that may name the model layer (§8).  ``render.py`` is it, and it is the whole
#: of §8's exemption -- ``ir.py`` carries the declarations and is banned like the rest.
RENDERER = frozenset({"render.py"})

#: **§8's ban, by the paths the section names**, so the rule is graded where the document
#: puts it and not only wherever the exemptions happen to leave: "nothing in
#: ``schema/``, ``lower/``, ``ir.py``, ``keywords.py`` or ``bundle.py`` imports
#: ``pydantic``, ``pydantic_core`` or ``datamodel_code_generator``".  Asserted as a
#: SUBSET of the graded population (:func:`_walk_population`), which is wider -- the
#: whole package less the renderer and the verifier -- so the named paths cannot fall out
#: of the grade when a module is added or renamed.  ``schema/`` arrives with §14 step 5
#: and the prefix already resolves it.
SECTION_8_BANS = ("lower/", "schema/", "ir.py", "keywords.py", "bundle.py")

#: **EMPTY, and §14 step 7 is the row that emptied it.**  It held one entry:
#: ``compiler.field_name`` asked what pydantic's ``BaseModel`` carries, because a document
#: key that spells an attribute of it is no field at all -- measured on
#: ``core/truncation-sentinel.json``'s ``_truncation``, which was silently absent from the
#: model -- and the answer is a fact about pydantic rather than about the bundle.
#:
#: The entry said step 7 "has to answer it", by moving §4's name rules into
#: ``codegen/lower/names.py`` -- a path §8 DOES ban.  It is answered by moving the READING
#: the other way: ``render.RESERVED`` derives the set in the one module §8 allows to know
#: the model layer, the run hands it to the walk as data, and ``names.field_name`` takes
#: it as an argument.  So no module outside :data:`RENDERER` and :data:`VERIFIER` names
#: the model layer at all.  A hand-written entry names itself and can be audited; this
#: mapping may SHRINK and may not grow, and there is nothing left in it to shrink.
MODEL_LAYER_EXCEPTIONS: dict[str, str] = {}

#: The VERIFIER, by path under ``codegen/``.  It grades an emitted class, so it reads
#: the emitted package and therefore pydantic: §8 exempts ``verify/`` by name, and
#: these files are today's spelling of it.  ``harness.py`` runs the three checks
#: and ``dump_exemptions.py`` holds what the dump check strikes.
#:
#: **``verify/`` IS THE NAME §8 AND §9 BOTH USE, and it arrives with
#: ``adcp-client-python-hzio.1``** -- ``codegen/verify/witness.py`` constructs the admitted
#: value and its mutations, which §9 names in exactly those words ("``witness.py``
#: constructs the valid instance and its mutations from the record and offers them to the
#: class").  The entry is the PREFIX rather than each file, because the section exempts the
#: directory and a module added under it is the verifier whatever it is called; §9's import
#: rule below then ranges over every one of them, which is the half that matters -- a new
#: module that reached ``codegen.lower`` would redden
#: :func:`test_the_verifier_does_not_import_the_walk` by name.
VERIFIER = frozenset({"harness.py", "verify/"})

#: §9's permitted import set for the verifier, under ``codegen``.  ``codegen.keywords``
#: is the DECLARATION -- §9 names it first, for the folded facts and the rungs, and §9's
#: own reason says why it is not a hole: "sharing DATA is a different matter from sharing a
#: READING: the keyword table is the declared semantics, and both halves must read the
#: same declaration or the grade means nothing."  ``codegen.bundle`` is the document of
#: record and the document set; ``codegen.refusal`` is how a refusal the run recorded is
#: read; ``codegen.dump_exemptions`` is the verifier's own other half.
#:
#: **``codegen.compiler`` is GONE from this set, which is §14 step 5's own clearance.**
#: §14 step 4 moved the renderer out of ``compiler.py`` and the set did not shrink by it,
#: because the renderer was never what forced the entry: ``harness.py`` took
#: ``compiler.escape_key`` and ``compiler.node_at`` -- a JSON Pointer segment speller and
#: its inverse, which §11 puts in the SOURCE layer and not in the walk.
#:
#: Row .4 measured why the obvious move was WRONG then, as the ``codegen`` modules each
#: import pulls in: ``codegen.compiler`` reached 4 (``compiler``, ``ir``, ``keywords``,
#: ``refusal``) and ``codegen.bundle`` reached 8 -- those four plus ``bundle``,
#: ``lower``, ``lower.rules`` and ``lower.union``, because ``bundle`` imported two
#: LOWERINGS for its root selectors.  §9's reason is that the verifier must not read the
#: walk, so trading one named import for a transitive reach into ``codegen.lower`` would
#: have bought the ratchet a line and cost the section its point.
#:
#: §14 step 5 deletes those root selectors (``docs/plan/architecture.md`` §5: "there is
#: no second table of root selectors"), and the two that read a lowering -- ``union_root``
#: and ``states_an_object_rule`` -- are now ``tests/populations.py``'s.  So ``bundle.py``
#: imports no lowering, the pair moved there, and the verifier imports no module of the
#: walk at all.  :func:`test_the_verifier_reaches_no_module_of_the_walk_transitively` is
#: what holds the transitive half, so the move cannot be undone by an import added to
#: ``bundle.py`` later.
#:
#: A hand-written entry names itself and can be audited, where a rule wide enough to
#: admit it would admit the walk as well: this set may SHRINK and may not grow.
#: ``codegen.attribution`` JOINS the set at §14 step 8, and §9 names it second: "its
#: import set is the whole of that rule ... ``codegen.keywords`` (for the folded facts and
#: the rungs), ``codegen.attribution`` (to grade an approximation's issue reference)".  §9
#: also says what makes it not a hole, in the same breath as the keyword table:
#: "``codegen.attribution`` joins the set and ``codegen.ir`` does not, which is the whole
#: of why the approximation is written into the emitted module (§7).  The verifier reads
#: the DECLARATION off the class, as a consumer; it reads the registry to check the
#: declaration's issue exists; it never reads the value the walk built.  Sharing the
#: registry is sharing DATA, which is the same division that already lets both halves read
#: the keyword table."
#:
#: It costs the transitive test below nothing, which is the measurement that matters here:
#: §11 makes ``attribution.py`` "a leaf like ``keywords.py``" that "imports nothing of
#: ``codegen/``", so ``import codegen.attribution`` reaches ZERO ``codegen`` modules and
#: cannot put the walk back in the verifier's reach the way ``codegen.bundle``'s root
#: selectors did.
VERIFIER_MAY_IMPORT = frozenset(
    {
        "codegen.keywords",
        "codegen.attribution",
        "codegen.bundle",
        "codegen.refusal",
        #: **THE VERIFIER'S OWN PACKAGE, and that is not a widening of what §9 forbids.**
        #: §9's list is what the verifier may read OF THE COMPILER -- "Never
        #: ``codegen.schema``, ``codegen.lower``, ``codegen.ir``, ``codegen.render``,
        #: ``codegen.emit``" -- and its reason is that one body of code deciding what the
        #: model states and what the document states "agrees with itself by construction, so
        #: a defect in it is green on both sides".  ``codegen.verify`` is the OTHER side: it
        #: is the verifier, named by :data:`VERIFIER` above and exempted by §8 under that
        #: very name.  Forbidding it would not keep the walk out of the grade; it would only
        #: force the verifier's two halves to spell one decision twice, which is the defect
        #: §3 is about.
        #:
        #: ``adcp-client-python-hzio.3`` is the row that needed it: the table of keyword
        #: readings whose MESSAGE no caller looks at
        #: (``codegen.verify.witness.QUIET``) is read by
        #: ``codegen/harness.py``'s ``conforms`` and by the construction's own screen, for
        #: the same reason, and two tables would be two answers to one question.
        #:
        #: **The direction is still one-way and is still asserted.**
        #: ``codegen.verify.witness`` imports ``codegen.bundle`` and ``codegen.keywords``
        #: and nothing else of this package -- it does not import ``codegen.harness`` --
        #: which the parametrisation over :data:`VERIFIER` reads for ``verify/`` as it reads
        #: it for ``harness.py``.
        "codegen.verify",
    }
)

#: The modules of the WALK, by dotted name: §9's own list, "Never ``codegen.schema``,
#: ``codegen.lower``, ``codegen.ir``, ``codegen.render``, ``codegen.emit``", plus
#: ``codegen.compiler`` and ``codegen.constraints``, which §12 says that module dissolves
#: into.  Read by the transitive test below, which is what makes
#: :data:`VERIFIER_MAY_IMPORT`'s shrink durable: a permitted module that IMPORTS one of
#: these puts the walk back in the verifier's reach through the back door, which is
#: exactly what the root selectors did.
THE_WALK = frozenset(
    {
        "codegen.schema",
        "codegen.lower",
        "codegen.ir",
        "codegen.render",
        "codegen.emit",
        "codegen.compiler",
        "codegen.intersect",
        "codegen.constraints",
    }
)


def _modules() -> list[Path]:
    """Every module of ``codegen/``, recursively, ``__init__`` included.

    ``__init__`` is not exempt: it is imported whenever any module of its package is,
    so an import there is the same dependency through a different file.
    """
    return sorted(p for p in PKG.rglob("*.py") if "__pycache__" not in p.parts)


def _rel(path: Path) -> str:
    return str(path.relative_to(PKG))


def _named_by(rel: str, names: Collection[str]) -> bool:
    """Is this module one of a set that names files AND directories.

    :data:`VERIFIER` names ``verify/`` as a PREFIX, because §8 and §9 both exempt the
    DIRECTORY and a module added under it is the verifier whatever it is called -- the same
    spelling :data:`SECTION_8_BANS` already uses for ``lower/`` and ``schema/``.  One
    reading of it, here, so the four populations derived from that set cannot come to
    disagree about whether a path is in it.
    """
    return rel in names or any(rel.startswith(name) for name in names if name.endswith("/"))


def _package_of(path: Path) -> tuple[str, ...]:
    """The package a module lives in, for resolving a relative import.

    A probe outside the tree (:func:`test_the_rule_catches_each_spelling` writes one
    into ``tmp_path``) is read as a module directly under ``codegen/``, which is the
    position that makes ``from . import emit`` name ``codegen.emit``.
    """
    try:
        return ("codegen", *path.relative_to(PKG).parts[:-1])
    except ValueError:
        return ("codegen",)


def _resolved(node: ast.Import | ast.ImportFrom, package: tuple[str, ...]) -> list[str]:
    """Every MODULE one import statement names.

    ``import a.b`` names ``a.b``.  ``from a.b import c`` names ``a.b``, and names
    ``a.b.c`` too when ``a.b`` is one of :data:`PACKAGES`, where ``c`` could be a
    submodule -- ``from codegen import emit`` and ``from codegen.lower
    import union`` are the two spellings that reach a module without naming it in the
    ``module`` slot.  A relative ``from . import x`` / ``from ..y import z`` resolves
    against ``package`` by dropping ``level - 1`` trailing parts, which is what
    ``importlib`` does: level 1 is the module's own package.
    """
    if isinstance(node, ast.Import):
        return [a.name for a in node.names]
    base = list(package[: len(package) - (node.level - 1)]) if node.level else []
    if node.module:
        base += node.module.split(".")
    stem = ".".join(base)
    if stem in PACKAGES:
        return [stem, *(f"{stem}.{a.name}" for a in node.names)]
    return [stem]


def _imports(path: Path) -> list[ast.Import | ast.ImportFrom]:
    tree = ast.parse(path.read_text())
    return [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]


def _named(path: Path) -> list[str]:
    """Every module name the file at ``path`` imports, at any depth."""
    package = _package_of(path)
    return sorted({name for node in _imports(path) for name in _resolved(node, package)})


def _module_name(path: Path) -> str:
    """The dotted name of one module of ``codegen/``.

    ``codegen/lower/union.py`` is ``codegen.lower.union`` and ``codegen/lower/__init__.py``
    is ``codegen.lower``, which is the name an importer of the PACKAGE binds -- so the
    transitive closure below follows a package's own ``__init__`` imports as edges of the
    package, which is what they are.
    """
    parts = path.relative_to(PKG).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(("codegen", *parts))


def _model_layer_violations(path: Path) -> list[str]:
    return [
        name
        for name in _named(path)
        if name in MODEL_LAYER or any(name.startswith(m + ".") for m in MODEL_LAYER)
    ]


def _walk_violations(path: Path) -> list[str]:
    out = []
    for node in _imports(path):
        if isinstance(node, ast.Import) and any(a.name == "codegen" for a in node.names):
            # A bare ``import codegen`` binds the package and reaches every submodule
            # already imported elsewhere in the process, so it is a violation on its
            # own.  ``from codegen import bundle`` is not: it names ONE submodule, and
            # the bare stem :func:`_resolved` also returns for it is skipped below.
            out.append("codegen")
    for name in _named(path):
        if not name.startswith("codegen."):
            continue
        #: A PACKAGE in the permitted set permits its modules, which is the reading
        #: :data:`VERIFIER` already takes of ``verify/`` and the one :data:`MODEL_LAYER`
        #: takes of its own entries.  Spelled with the dot so that a sibling whose name
        #: merely starts with a permitted one -- ``codegen.verifier_notes`` -- is a
        #: violation and not a near miss.
        if name in VERIFIER_MAY_IMPORT or any(
            name.startswith(one + ".") for one in VERIFIER_MAY_IMPORT
        ):
            continue
        out.append(name)
    return sorted(set(out))


def test_the_package_has_modules_to_grade() -> None:
    """The denominator.  A rule measured over an empty set is green and says
    nothing, and the lowering rule this file replaced was once measured over a
    package holding only a docstring."""
    assert len(_modules()) > 5, _modules()


def test_each_rule_has_a_population_and_the_file_sets_are_real() -> None:
    """And each half of the package is non-empty under its own rule.

    :data:`RENDERER` and :data:`VERIFIER` are written by name, so a module renamed
    out from under this file would silently move into the graded set or out of it --
    which, for ``VERIFIER``, would leave §9 green over nothing.  Both are checked
    against the tree.
    """
    present = {_rel(p) for p in _modules()}
    assert RENDERER <= present, RENDERER - present
    unmatched = {rel for rel in VERIFIER if not any(_named_by(p, {rel}) for p in present)}
    assert not unmatched, unmatched
    assert set(MODEL_LAYER_EXCEPTIONS) <= present, set(MODEL_LAYER_EXCEPTIONS) - present
    assert _walk_population(), "§8 is graded over no module"
    assert _verifier_population(), "§9 is graded over no module"


def test_section_8_bans_the_model_layer_where_the_section_names_it() -> None:
    """§8's named paths are inside the graded population, and the exemptions are not.

    The graded population is derived -- the package less the renderer and the verifier --
    so a module added under ``lower/`` is banned without anyone listing it.  What a
    derivation cannot say is that the SECTION's own list is covered: an exemption added
    by file name could quietly take ``ir.py`` or ``bundle.py`` out of the grade, and the
    rule would stay green over a smaller set.  So the list is asserted against the
    population rather than used as it.

    ``schema/`` has no module yet (§14 step 5 writes it) and the prefix is listed anyway:
    a path with no file contributes nothing here, and the day it has one it is graded
    without this file changing.
    """
    graded = {_rel(p) for p in _walk_population()}
    named = {rel for rel in graded if rel.startswith(SECTION_8_BANS) or rel in SECTION_8_BANS}
    assert named, graded
    for path in SECTION_8_BANS:
        if path.endswith("/"):
            continue
        assert path in graded, (
            f"§8 bans the model layer in {path} and it is not in the graded population; "
            f"an exemption has taken it out"
        )
    assert not (named & (RENDERER | VERIFIER | set(MODEL_LAYER_EXCEPTIONS))), (
        "a path §8 bans by name is also exempted"
    )


def _walk_population() -> list[Path]:
    """Every module §8 bans the model layer in: the package less the renderer and the
    verifier, which are the two sides of that boundary."""
    return [p for p in _modules() if not _named_by(_rel(p), RENDERER | VERIFIER)]


def _verifier_population() -> list[Path]:
    return [p for p in _modules() if _named_by(_rel(p), VERIFIER)]


@pytest.mark.parametrize("path", _walk_population(), ids=_rel)
def test_the_walk_does_not_import_the_model_layer(path: Path) -> None:
    """§8.  The walk decides; the renderer writes.

    ``Type("pydantic.AwareDatetime")`` is a Python symbol the semantics document
    names in its ``format`` row, and NAMING a symbol is not a Pydantic idiom -- it is
    a string in a decided type.  Constructing a ``Field``, a ``ConfigDict``, an
    ``Annotated`` or a ``DataType`` is, and only the renderer does it, which is why
    the rule is about the IMPORT and not about the string.
    """
    found = _model_layer_violations(path)
    excuse = MODEL_LAYER_EXCEPTIONS.get(_rel(path))
    if excuse is not None:
        # A named exception, graded in the other direction: it must still be VIOLATING,
        # or it is an entry nothing forces and the set has to shrink.
        assert found, (
            f"{_rel(path)} is excused from §8 for {excuse!r} and imports nothing of the "
            "model layer; MODEL_LAYER_EXCEPTIONS may only shrink, so drop the entry"
        )
        return
    assert found == [], (
        f"{_rel(path)} imports {found}; §8 puts the model layer "
        f"behind {sorted(RENDERER)} and the verifier, and a node's decision expressed in "
        "the renderer's vocabulary is a rendering detail deciding a type"
    )


@pytest.mark.parametrize("path", _verifier_population(), ids=_rel)
def test_the_verifier_does_not_import_the_walk(path: Path) -> None:
    """§9.  The verifier grades the emitted class against the document of record and
    reads neither the walk that decided it nor the renderer that wrote it.

    One body of code answering both halves agrees with itself by construction, so a
    defect in it is green on both sides and the grade means nothing.
    """
    assert _walk_violations(path) == [], (
        f"{_rel(path)} imports {_walk_violations(path)} of this package; §9 permits "
        f"{sorted(VERIFIER_MAY_IMPORT)} and nothing else -- a verifier that reads the walk "
        "grades the walk against itself"
    )


def test_the_verifier_reaches_no_module_of_the_walk_transitively() -> None:
    """§9's reason, read through the import graph rather than through one statement.

    "The verifier grades an emitted class against the document it names, and it does so
    without reading the walk."  A test over the verifier's OWN import statements holds
    the letter of that: it is why :data:`VERIFIER_MAY_IMPORT` is a hand-written set.  It
    does not hold the reason, and row .4 measured exactly how -- ``codegen.bundle`` is
    permitted and used to import ``codegen.lower.rules`` and ``codegen.lower.union`` for
    its root selectors, so ``import codegen.bundle`` reached eight ``codegen`` modules
    and the walk was in the verifier's reach through the back door.

    §14 step 5 deletes the selectors and the pointer speller the verifier needed moves
    into ``bundle.py``, so ``codegen.compiler`` left the permitted set.  **This is what
    keeps it out**: a module the verifier may import must not reach a module of the walk,
    whatever a later row adds to it.  Closed transitively over the package's own import
    statements, so an edge added two modules away reddens here and not in a review.
    """
    graph = {_module_name(path): set(_named(path)) for path in _modules()}
    reached: dict[str, set[str]] = {}
    for start in sorted(VERIFIER_MAY_IMPORT):
        seen: set[str] = set()
        queue = [start]
        while queue:
            name = queue.pop()
            for edge in graph.get(name, ()):  # a module with no entry is not ours
                if edge in seen or not edge.startswith("codegen"):
                    continue
                seen.add(edge)
                queue.append(edge)
        reached[start] = seen
    walked = {
        start: sorted(seen & THE_WALK) for start, seen in reached.items() if seen & THE_WALK
    }
    assert walked == {}, (
        f"a module §9 permits the verifier reaches the walk: {walked}; §9's reason is "
        "that one body of code answering both halves agrees with itself by construction, "
        "and a transitive edge makes that true without any import statement saying so"
    )
    # The control: the closure is NON-EMPTY, so the assertion above is not satisfied by a
    # resolver that resolved nothing.  ``codegen.bundle`` reaches ``codegen.keywords`` and
    # ``codegen.refusal``, which is two of the eight it reached before this row.
    assert reached["codegen.bundle"], reached


def test_the_rule_catches_each_spelling(tmp_path: Path) -> None:
    """The instrument, on the spellings a grep gets wrong and on the non-violations.

    Without this, a resolver that resolved nothing would pass over a package whose
    modules are all clean, and the perturbations in the module docstring would be the
    only thing that ever exercised it.
    """
    walk_cases = {
        "import codegen.emit": ["codegen.emit"],
        "from codegen import emit": ["codegen.emit"],
        # A relative import resolves the way ``importlib`` does: level 1 is the
        # module's own package, so for a module directly under ``codegen/``
        # ``from . import emit`` names ``codegen.emit``.
        "from . import emit": ["codegen.emit"],
        "from codegen.lower import union": ["codegen.lower", "codegen.lower.union"],
        "from codegen.constraints import resolve": ["codegen.constraints"],
        "import codegen": ["codegen"],
        "def f():\n    from codegen import emit": ["codegen.emit"],
        "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from codegen import emit": [
            "codegen.emit"
        ],
        "from codegen import bundle\nfrom codegen.refusal import Refusal": [],
        "from codegen.bundle import escape_key\nimport jsonschema": [],
        "from codegen import ir, render": ["codegen.ir", "codegen.render"],
    }
    model_cases = {
        "import pydantic": ["pydantic"],
        "from pydantic import BaseModel": ["pydantic"],
        "import pydantic_core": ["pydantic_core"],
        "from datamodel_code_generator.model import DataModelFieldBase": [
            "datamodel_code_generator.model"
        ],
        "from adcp.types._base import SchemaRef\nimport json": [],
    }
    probe = tmp_path / "probe.py"
    for source, expected in walk_cases.items():
        probe.write_text(source + "\n")
        assert _walk_violations(probe) == expected, source
    for source, expected in model_cases.items():
        probe.write_text(source + "\n")
        assert _model_layer_violations(probe) == expected, source


# --------------------------------------------------------------------------- #
# §7: the IR is COMPLETE, so nothing before render.py holds a string of Python
# --------------------------------------------------------------------------- #
#: The statement kinds a string of PYTHON is.  A string that parses as a bare
#: expression is prose as far as this rule is concerned -- every docstring and every
#: refusal detail in the package is one -- so the test asks for a STATEMENT: an
#: assignment, an annotated assignment, a ``def``, a ``class``, an import, a ``return``.
#: Those are what the walk used to format: class-body lines
#: (``_adcp_rules: ClassVar[...] = (...)``, ``_branch_models: ClassVar[...] = ()``), an
#: alias statement (``X = Annotated[...]``), a module trailer
#: (``X._branch_models = (...)``) and a root binding
#: (``strict_validate = strict_alias(...)``).
PYTHON_STATEMENTS = (
    ast.Assign,
    ast.AnnAssign,
    ast.AugAssign,
    ast.FunctionDef,
    ast.AsyncFunctionDef,
    ast.ClassDef,
    ast.Import,
    ast.ImportFrom,
    ast.Return,
    ast.For,
    ast.While,
    ast.If,
    ast.With,
    ast.Raise,
    ast.Assert,
)


def _string_literals(tree: ast.AST) -> list[tuple[int, str]]:
    """Every string a module holds, f-strings included, with the line it sits on.

    An f-string is read as its TEMPLATE, with each interpolation replaced by an
    identifier: an f-string spelling ``_adcp_rules: ClassVar[...] = (`` plus an
    interpolated body is a Python statement whatever the body holds, and a rule that
    only looked at plain strings would miss every one of the four texts §7 names,
    because all four were f-strings.
    """
    out: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.append((node.lineno, node.value))
        elif isinstance(node, ast.JoinedStr):
            out.append(
                (
                    node.lineno,
                    "".join(
                        part.value
                        if isinstance(part, ast.Constant) and isinstance(part.value, str)
                        else "_interpolated"
                        for part in node.values
                    ),
                )
            )
    return out


def _python_text(path: Path) -> list[str]:
    """Every string in ``path`` that parses as a Python STATEMENT."""
    found = []
    for lineno, text in _string_literals(ast.parse(path.read_text())):
        try:
            parsed = ast.parse(text)
        except (SyntaxError, ValueError):
            continue
        if any(isinstance(statement, PYTHON_STATEMENTS) for statement in parsed.body):
            found.append(f"line {lineno}: {text.splitlines()[0][:90]!r}")
    return found


@pytest.mark.parametrize("path", _walk_population(), ids=_rel)
def test_nothing_before_the_renderer_holds_a_string_of_python(path: Path) -> None:
    """§7.  "There is an IR between a decided node and emitted text, and it is complete:
    nothing before ``render.py`` holds a string of Python."

    That is the section's own word -- COMPLETE -- and it is a test rather than a style
    note, because the four texts it replaced were each produced by a different module and
    each for a defensible local reason: ``lower/rules.py`` formatted the ``_adcp_rules``
    line, ``compiler`` appended it to a class's ``body_lines`` and wrote a root's two
    binding statements, ``lower/union.py`` wrote the base's four attributes and the
    module trailer, and ``constraints.py`` wrote the alias module's own statements.  A
    declaration carrying one is a layer boundary that exists in the docstrings and not in
    the code.

    Graded over the same population as §8 and in the same file, because the two rules are
    one judgement from two sides: the walk DECIDES and the renderer WRITES.  §8 is about
    the import and this is about the output, and a module can satisfy either alone -- a
    hand-rolled text emitter imports no pydantic at all, and that is the arrangement that
    dropped three of three schema defaults and all 142 property descriptions.

    Asked of STATEMENTS and not of strings, so a docstring, a refusal detail and a
    pointer stay what they are; :data:`PYTHON_STATEMENTS` says which kinds and why.
    """
    found = _python_text(path)
    assert found == [], (
        f"{_rel(path)} holds {found}; §7 says the IR is complete -- a declaration "
        "carries the decision and codegen/render.py writes every string"
    )


def test_the_python_text_rule_catches_the_four_texts_it_replaced(tmp_path: Path) -> None:
    """The instrument, on the four texts §7 names and on the strings that stay prose.

    Without this a reader cannot tell the rule from one that resolves nothing, and the
    package is clean -- so the only exercise the rule would otherwise get is a future
    violation.  The f-string cases are the ones that matter: all four texts §7 replaced
    interpolated a decided value, so a rule reading plain strings alone would be green
    over every one of them.
    """
    caught = (
        'x = "_adcp_rules: ClassVar[tuple[Rule, ...]] = (\\n    )"',
        'x = f"_adcp_rules: ClassVar[tuple[Rule, ...]] = (\\n{body}    )"',
        'x = f\'_BRANCH_DISCRIMINATOR: ClassVar[str] = "{on}"\'',
        'x = f"{symbol} = {annotation}"',
        'x = f"{symbol}._branch_models = ({names},)"',
        'x = f\'strict_validate = strict_alias(__adcp_schema__, "{s}", {s})\'',
        "x = 'def _branch_combinator(cls) -> str:\\n    return 0'",
    )
    prose = (
        '"""A docstring, which parses as an expression and is not a statement."""',
        'x = "a sibling of $ref, which draft-07 ignores"',
        'x = f"{pointer}/properties/{key}"',
        'x = f"two nodes in this document derive the class name {name!r}"',
        # The one shape that reads like code and is not: a keyword's ``compiles``
        # sentence quoting the semantics document inside prose.
        'x = "generically, as `type NonEmptyList[T] = Annotated[list[T], Field(...)]`"',
    )
    probe = tmp_path / "probe.py"
    for source in caught:
        probe.write_text(source + "\n")
        assert _python_text(probe), source
    for source in prose:
        probe.write_text(source + "\n")
        assert _python_text(probe) == [], source


# --------------------------------------------------------------------------- #
# §4's one reading, and §14 step 5's carrier, held by name
# --------------------------------------------------------------------------- #
#: Where a raw mapping may be read, and what forces each one.  ``docs/plan/architecture.md``
#: §4: "``codegen/schema/parse.py`` is the one function that reads a raw mapping", and §6:
#: "the parser walks the raw document once and builds the whole tree; after it, no layer
#: walks a mapping."  Two readers stay at the DECLARATION level and the design decides
#: both by name, so neither is an exemption:
#:
#: * ``codegen/lower/rules.py`` -- §4 keeps a node at RULE as a rule SOURCE on the
#:   enclosing node (``nodes.Base.rules``) and names this module its only reader;
#: * ``codegen/lower/union.py`` -- §4 "Names"'s three branch rules and §4's dispatch
#:   derivation are readings of a branch's own DECLARATION (its title, its ``const`` pin,
#:   its ``required`` set), which ``nodes.Union.branch_raw`` is the carrier for;
#: * ``codegen/intersect.py`` -- §6 keeps ``restatement``, ``intersection`` and
#:   ``at_least_as_tight`` as pure functions over DECLARATIONS, because §2's intersection
#:   rule merges two declarations of one property and hands the merged one back to
#:   ``parse``.  ``nodes.Conjunct.raw``, ``nodes.Base.declared`` and
#:   ``nodes.Union.branch_raw`` are the three typed carriers that reading is given;
#: * ``codegen/lower/normalise.py`` -- §3a's PASS B is a comparison of TWO DECLARATIONS
#:   of one property, and it cannot be made anywhere else.  The pass is defined as "the
#:   same concept spelled two ways, which Pass A cannot see because the two spellings are
#:   genuinely different JSON", and the case it names is a root's ``enum`` against a
#:   branch's ``const``: one vocabulary, two KEYWORDS.  Those keywords are the
#:   declaration, so a reading that waited for the decided types has nothing left to
#:   compare -- which that module MEASURED rather than assumed: ``brand.json``'s
#:   ``default_language`` and ``markdown-asset.json``'s ``markdown_flavor`` produce
#:   byte-identical :class:`codegen.ir.TypeRef`\ s, so a renderer asked to write
#:   ``Literal[Symbol.MEMBER]`` cannot know whether ``Symbol`` has members at all.
#:
#:   **AND IT IS ``compiler.py``'s ENTRY FOLLOWING THE CODE, NOT A FIFTH PERMISSION.**
#:   The two mappings :func:`codegen.lower.normalise.pins_a_member` reads are the two the
#:   entry above already covers, handed to it at its one call site -- the PASS B loop of
#:   ``lower.composition.lower_composition``: ``own[key]`` is §2's intersection of the two
#:   declarations and ``inherited[key]`` is the base's own, dereferenced.  So the set
#:   gains an entry and admits no new READING -- the restatement ``adcp-client-python-7ko``
#:   asks this data for, and the same move ``adcp-client-python-g4z`` made when the set
#:   went from four entries to six.  ``adcp-client-python-d54`` is this entry; the
#:   detector's name-based blind spot is still ``adcp-client-python-7ko``.
#: * ``codegen/lower/composition.py`` -- the COMPOSING row: ``lower_composition`` reads a
#:   ``$ref`` conjunct's own declaration for §5's ``$ref`` row at CONJ, and §4 gives it
#:   ``nodes.Conjunct.raw`` as the carrier.  **This entry is the one the set's own ratchet
#:   does not cover**, and the reason is measurable rather than a judgement: this reading
#:   and the one above were BOTH ``compiler.py``'s, one permitted module became two when
#:   ``adcp-client-python-g4z`` separated §6's pure rule from §5's composing row, and the
#:   permission is unchanged -- 4 entries to 5 with no new reading admitted and
#:   ``compiler.py`` off the list entirely.
#: * ``codegen/compiler.py`` -- ``local_reference``, which is the one place a LOCAL
#:   ``$ref`` is resolved, reads the target declaration's ``default`` so that draft-07's
#:   replacement of a ``$ref`` node by its target reaches the referring field
#:   (``adcp-client-python-10l.26``).  :attr:`compiler.Module.local` is the carrier: the
#:   context holds this document's own nodes as declarations, because a local pointer is
#:   resolved after the parse and not during it.
#:
#:
#: **THE SET WENT 5 ENTRIES TO 7 AT ``adcp-client-python-g4z`` AND ADMITTED NO NEW
#: READING**, which is the one thing a ratcheting set has to be able to say about itself.
#: Three of the entries above were ONE entry -- ``compiler.py`` -- whose sentence named
#: §6's pure functions and nothing else, while the module's actual reads were §6's rule,
#: §5's composing row AND ``local_reference``'s ``default``.  The row that split that
#: module into ``intersect.py``, ``lower/composition.py`` and the context separated the
#: three readings, and each now carries the sentence that forces it.  So the COUNT grew by
#: two and the PERMISSION is the same set of lines; what the old entry hid is that one of
#: its three readings had no sentence at all.  ``lower/normalise.py`` is
#: ``adcp-client-python-d54``'s and is the fifth, landed beside this row rather than by
#: it.  The set may still only shrink from here, and the honest next shrink is
#: ``local_reference`` reaching ``lower/references.py``.
#:
#: ``codegen/emit.py`` is NOT in this set and §14 step 7 is what removed it.  It held
#: ``_composed_nodes``, the pointers a document's root ``allOf`` NAMES -- a fact about the
#: bundle's reference GRAPH, which §11 puts in the source layer.  It is ``bundle.composed``
#: now, a projection of ``bundle.edges``'s one scan, which is also the merge of two passes
#: over the bundle that function's own docstring named as its upgrade path.  This set may
#: SHRINK and may not grow.
MAY_READ_A_DECLARATION = frozenset(
    {
        "schema/parse.py",
        "lower/rules.py",
        "lower/union.py",
        "lower/normalise.py",
        "intersect.py",
        "lower/composition.py",
        "compiler.py",
    }
)

#: The field name §14 step 5 allowed on a node DURING the conversion and deleted at the
#: end of it: "during this step a node may carry its originating mapping ... **the step is
#: not complete until that carrier is deleted**, and its deletion is the step's last
#: commit: a tree that still has it has not finished step 5, and no later step may read
#: it."  Kept as the ONE name the old form of this guard looked for, so the control below
#: can say what being name-blind cost: ``nodes.Union.siblings`` held four of the
#: document's own subtrees and was invisible to a search for this string.
CARRIER = "raw"

#: The bundle the census below is taken over -- the pinned tree every other measurement in
#: these tests is stated over.
#: **The bundle a run reads, taken from the ONE declaration of it**
#: (``adcp-client-python-lzzj.11.1``).  This module held its own PUBLISHED literal while
#: every class it grades was emitted from the PATCHED bundle, so its two halves ranged over
#: two different document sets.  Measured against ``fresh.PUBLISHED``: the published
#: directory is portable over 1,054 documents and the run's over 1,059, the five only the
#: patched one holds are documents ``patches/8525`` ADDS, and of the 1,054 they share 211
#: differ -- 200 of those beyond ``$schema``/``title``/``description``.  So the published
#: path is ``adcp-client-python-fr4r``'s lookup error waiting at whichever clause names a
#: document first, and a quietly different answer at each of the others.
BUNDLE = fresh.BUNDLE

#: **The one node the census cannot reach through a document, stated here instead.**
#: ``nodes.Composition.contains`` is populated only by the declaration §2's intersection
#: rule MERGES and hands back to the parser -- ``{**child, "allOf": [..., base]}`` -- and
#: ``nodes.py`` measures the other way in: "0 nodes state one in the bundle's own text".
#: A merged declaration is not a position any document states, so a census over the
#: documents alone is green over a carrier nobody can see, and CORPUS-blind is the same
#: defect as name-blind.  So the population states one itself, and the equality below
#: covers the field on the bundle's own terms.
PROBE_DECLARATION: dict[str, object] = {
    "allOf": [{"$ref": "core/forecast-point-dimensions.json"}],
    "contains": {"type": "object", "properties": {"kind": {"const": "signal"}}},
}


def _node_declarations() -> list[type]:
    """Every frozen dataclass ``nodes.py`` declares: §4's table, plus ``Conjunct``.

    DERIVED from the module and not listed, so a declaration added later is censused
    without anyone adding it here -- which is the half of this guard a name could hide
    from.  ``Conjunct`` is in the population though it is not a ``Base``: it is the
    declaration §2's intersection rule reads, and it is where the one sanctioned ``raw``
    lives.
    """
    from dataclasses import is_dataclass

    from codegen.schema import nodes

    return [
        value
        for value in vars(nodes).values()
        if isinstance(value, type) and is_dataclass(value) and value.__module__ == nodes.__name__
    ]


def _declaring(kind: type, name: str) -> type:
    """The class that DECLARES ``name``, walking the MRO base-first.

    So a reading shared by every kind is reported once, at ``Base``, rather than twelve
    times at the kinds that inherit it -- which is how :data:`codegen.schema.nodes.RAW_CARRIERS`
    is keyed and therefore how the equality below compares.
    """
    for cls in reversed(kind.__mro__):
        if name in getattr(cls, "__annotations__", {}):
            return cls
    return kind


def _admits_a_raw_value(annotation: str) -> bool:
    """Could a field annotated this way hold a piece of a document?

    ``Any`` anywhere in the annotation -- bare, inside ``Mapping[str, Any]``, inside
    ``tuple[Any, ...]``, inside a union with ``None``.  The STATIC half of the guard and
    an over-approximation on purpose: ``word``, ``value`` and ``facts`` are all typed this
    way and none of them holds a subtree, which the measured half decides.  Parsed rather
    than matched as text, because ``nodes.py`` has ``from __future__ import annotations``
    and a field's ``type`` is the source string.
    """
    return any(
        isinstance(node, ast.Name) and node.id == "Any"
        for node in ast.walk(ast.parse(annotation, mode="eval"))
    )


def _candidates() -> set[tuple[type, str]]:
    """Every field of a node declaration whose TYPE admits a piece of a document."""
    from dataclasses import fields as dataclass_fields

    return {
        (_declaring(kind, f.name), f.name)
        for kind in _node_declarations()
        for f in dataclass_fields(kind)
        if _admits_a_raw_value(f.type if isinstance(f.type, str) else str(f.type))
    }


def _reachable(root: object) -> list[object]:
    """Every node declaration reachable from ``root`` through its fields, deduped by id."""
    from dataclasses import fields as dataclass_fields
    from dataclasses import is_dataclass

    seen: set[int] = set()
    out: list[object] = []
    stack: list[object] = [root]
    while stack:
        value = stack.pop()
        if is_dataclass(value) and not isinstance(value, type):
            if id(value) in seen:
                continue
            seen.add(id(value))
            out.append(value)
            stack.extend(getattr(value, f.name) for f in dataclass_fields(value))
        elif isinstance(value, Mapping):
            stack.extend(value.values())
        elif isinstance(value, (list, tuple)) and not isinstance(value, (str, bytes)):
            stack.extend(value)
    return out


def _holds_a_subtree(value: object, subtrees: Collection[int]) -> bool:
    """Does ``value`` hold, BY IDENTITY, a mapping the document states at a schema position?

    **The detector, and the whole of why it is name-blind.**  It asks what a field HOLDS
    and never what it is called: ``siblings``, ``held`` or ``x`` are one answer, and the
    name the old form of this guard grepped for is not privileged.

    By IDENTITY, because the parser is handed the document's own mapping and shares it --
    ``raw[k]``, ``raw["allOf"][i]``, ``{**raw}``'s values -- so a carrier holding a piece
    of the document holds the same object.  And against the SCHEMA POSITIONS rather than
    against every mapping in the file, so a ``const`` whose value is an object and an
    ``examples`` holding one are what they are: values, not subschemas.  ``bundle.nodes_at``
    is that set and it is the one declaration of what a schema position is -- the descent
    column of the keyword table, which the document censuses and the reference inliner
    already read, so this guard cannot come to disagree with them about it.

    A node is NOT descended into: a field holding a parsed child holds a node, which is
    the arrangement the rule asks for.  ``Union.conjuncts`` is therefore clean and
    ``Conjunct.raw`` is the entry, which is where the sentence is.
    """
    from dataclasses import is_dataclass

    stack: list[object] = [value]
    while stack:
        held = stack.pop()
        if is_dataclass(held) and not isinstance(held, type):
            continue
        if isinstance(held, Mapping):
            if id(held) in subtrees:
                return True
            stack.extend(held.values())
        elif isinstance(held, (list, tuple)) and not isinstance(held, (str, bytes)):
            stack.extend(held)
    return False


def _carriers_of(document: str, doc: Mapping) -> dict[tuple[type, str], str]:
    """Every ``(declaring class, field)`` of ``doc``'s nodes that holds one, with a site.

    Every SCHEMA POSITION of the document is parsed at the position the descent column
    gives it, and not only the root: a document whose root composes keeps its properties
    at the declaration level, so a root-only walk never builds the ``Array`` node under
    ``formats/canonical/audio_hosted.json#/properties/duration_ms_range`` and would miss
    ``Array.contains`` entirely.  The positions are ``bundle.nodes_at``'s -- the same one
    declaration the detector compares against.
    """
    from dataclasses import fields as dataclass_fields

    from codegen import bundle
    from codegen.schema import parse as schema_parse

    subtrees = {id(sub) for _, sub in bundle.nodes(doc)}
    source = schema_parse.Source(document=document)
    found: dict[tuple[type, str], str] = {}
    for pointer, sub, position in bundle.nodes_at(doc):
        parsed = schema_parse.parse(sub, pointer=pointer, position=position, source=source)
        for node in _reachable(parsed):
            for f in dataclass_fields(node):
                if _holds_a_subtree(getattr(node, f.name), subtrees):
                    key = (_declaring(type(node), f.name), f.name)
                    found.setdefault(key, f"{document}#{getattr(node, 'pointer', '?')}")
    return found


@functools.lru_cache(maxsize=1)
def _census() -> dict[tuple[type, str], str]:
    """The measured carriers over the whole bundle plus :data:`PROBE_DECLARATION`."""
    from codegen import bundle

    found: dict[tuple[type, str], str] = {}
    for document in bundle.portable(BUNDLE):
        for key, site in _carriers_of(document, bundle.read(BUNDLE, document)).items():
            found.setdefault(key, site)
    for key, site in _carriers_of("the guard's own declaration", PROBE_DECLARATION).items():
        found.setdefault(key, site)
    return found


def test_no_node_carries_the_mapping_it_was_parsed_from() -> None:
    """§14 step 5's exit condition, MEASURED on what the kinds hold rather than reviewed.

    The carrier was ``nodes.Base.raw`` and the step's own sentence is that no later step
    may read it.  A field is the only way one could: a handler holding a node cannot reach
    the document otherwise, because ``parse`` is handed the mapping and returns nodes.

    **This clause used to grep the kinds for the field NAME ``raw``, and that is what
    ``adcp-client-python-3be.9`` found wrong with it.**  A carrier under any other name
    was invisible: ``nodes.Union.siblings`` carried ``allOf``, ``properties``,
    ``required`` and ``additionalProperties`` as the document states them -- four of the
    document's own subtrees -- and passed this test every time it ran.  It is deleted, not
    excused: each of its four keys already had a field (``Union.conjuncts``,
    ``Base.declared``, ``Union.required``, ``Base.extra``) and nothing in ``codegen/``
    read the mapping, so no reader lost a fact.

    What replaces the grep is a DERIVED EQUALITY and both sides of it are derived:

    * the LEFT is measured -- every field of every node declaration that holds, by
      identity, a mapping the document states at a schema position (:func:`_holds_a_subtree`,
      over every portable document and the probe);
    * the RIGHT is :data:`codegen.schema.nodes.RAW_CARRIERS`, the design's own declaration,
      each entry carrying the sentence that admits it.

    Equal in BOTH directions, which is what generalises the clause the old form held by
    hand.  It asserted ``Conjunct.raw`` PRESENT so the test could not go green by deleting
    the sanctioned carrier along with the others; the equality asserts that of every entry,
    so a declaration whose field stops carrying is as red as a field that starts.

    And the exception list and this test now share ONE derivation.  They did not: this
    file's prose named ``Conjunct.raw``, ``Base.rules``, ``Base.declared`` and
    ``Union.branch_raw``; ``nodes.py``'s module docstring named the same four;
    ``parse.py``'s named ``Base.rules``, ``Base.annotations``, ``Conjunct`` and
    ``Array.contains``.  Three lists, two of them distinct, overlapping in two -- six
    carriers between them, against the nine the parse builds.

    **Perturbed three ways, and each half separately.**  Putting ``Union.siblings`` back
    reddens the first clause with ``['Union.siblings']`` and a site, where the old
    name-grep stayed green on the same tree; a field named ``held`` on ``nodes.Object``,
    fed ``raw.get("properties")``, reddens it with ``['Object.held']``; and making
    ``nodes.Mapping_.patterned`` always ``None`` reddens the SECOND clause with
    ``['Mapping_.patterned']``, which is the over-deletion direction.  A rule nothing can
    break is a finding about the rule.
    """
    from codegen.schema import nodes

    # §4's table, BY NAME and not by count: the kinds are closed (draft-07 fixes them and
    # the table lists every one), so the population this clause ranges over is a
    # declaration rather than a census of today's module.  ``Conjunct`` is named with
    # them because it is in the census: §2's intersection rule's declaration is where the
    # one sanctioned ``raw`` lives.
    assert {k.__name__ for k in _node_declarations()} == {
        "Base",
        "Conjunct",
        "Reference",
        "Enumeration",
        "Constant",
        "Composition",
        "Union",
        "Object",
        "Mapping_",
        "Array",
        "Scalar",
        "MultiType",
        "Null",
        "Typeless",
    }, sorted(k.__name__ for k in _node_declarations())

    measured = _census()
    declared = dict(nodes.RAW_CARRIERS)
    undeclared = {
        f"{kind.__name__}.{name}": site for (kind, name), site in measured.items()
        if (kind, name) not in declared
    }
    assert undeclared == {}, (
        f"{sorted(undeclared)} hold a mapping the document states at a schema position and "
        f"nodes.RAW_CARRIERS does not name them: {undeclared}.  §14 step 5's carrier is "
        "deleted and no later step may read one -- a handler reads node fields, and a "
        "declaration-level reading the design genuinely needs gets an entry in RAW_CARRIERS "
        "with the decision that admits it"
    )
    stopped = sorted(
        f"{kind.__name__}.{name}" for kind, name in declared if (kind, name) not in measured
    )
    assert stopped == [], (
        f"{stopped} are declared raw carriers and hold nothing over the bundle or the "
        "probe; RAW_CARRIERS may shrink and this is how -- drop the entry, and with it the "
        "field if no reader is left.  Asserted in this direction so the clause above cannot "
        "go green because the sanctioned carriers were deleted too"
    )
    # And the STATIC screen covers the measured set, so the two halves agree about the
    # population: a field that holds a subtree is a field whose type admits one.  A
    # measured carrier outside the candidates would mean the annotation says one thing and
    # the value does another, which is a finding about the type and not about the guard.
    candidates = _candidates()
    outside = sorted(
        f"{kind.__name__}.{name}" for kind, name in measured if (kind, name) not in candidates
    )
    assert outside == [], (
        f"{outside} hold a piece of a document behind an annotation that does not admit "
        "one; the field's type and its contents disagree"
    )


def test_every_raw_carrier_cites_the_decision_that_admits_it() -> None:
    """The other half of "a named exception": each entry says what forces it.

    ``nodes.py``'s module docstring is the design's, and the rule it states is absolute --
    "NO NODE CARRIES THE MAPPING IT WAS PARSED FROM".  An entry in
    :data:`codegen.schema.nodes.RAW_CARRIERS` is a reading the design keeps at the
    DECLARATION level instead, so each one cites the section that decides it; an entry
    with no sentence is an exemption, and the set would then be a list of whatever
    happened to be convenient.

    Asserted on the sentence rather than reviewed because this is the half a reader checks
    by eye and therefore the half that rots: the four carriers this guard named before were
    each cited, and the five it did not name were each cited too -- in their own field
    docstrings, where no list could see them.
    """
    from codegen.schema import nodes

    unsourced = sorted(
        f"{kind.__name__}.{name}"
        for (kind, name), sentence in nodes.RAW_CARRIERS.items()
        if "§" not in sentence and "section" not in sentence
    )
    assert unsourced == [], (
        f"{unsourced} are admitted by RAW_CARRIERS and cite no section; the module "
        "docstring's rule is absolute and an entry is a DECISION the design states, not an "
        "exemption"
    )
    missing = sorted(
        f"{kind.__name__}.{name}"
        for kind, name in nodes.RAW_CARRIERS
        if name not in {f.name for f in dataclasses.fields(kind)}
    )
    assert missing == [], (
        f"{missing} are declared raw carriers and are not fields of the class they are "
        "keyed on; the declaration names a field that does not exist"
    )
    assert "RAW_CARRIERS" in (nodes.__doc__ or ""), (
        "nodes.py's module docstring states the rule and must send a reader to the one "
        "declaration of its carriers; a second list in the prose is what this row deleted"
    )


def test_the_raw_carrier_detector_is_name_blind_and_not_vacuous() -> None:
    """The control: the detector finds a carrier under a name nobody has written down.

    A structural guard whose detector sees nothing is green for free, and this one had the
    stronger version of that defect -- it saw exactly one name.  So the detector is asked
    three questions whose answers are known:

    * a field named nothing in particular, on a kind of §4's table, holding a mapping the
      document states at a schema position -- FOUND.  This is the perturbation the row was
      filed for, performed in the test rather than described: under the old clause the name
      alone decided, and ``held`` is not ``raw``;
    * a mapping of the same SHAPE that the parser BUILT -- a facts mapping, keyword to
      value -- NOT found, so the detector is not just "a field whose value is a dict";
    * the census is non-empty, so the equality in the test above is not satisfied by a
      resolver that resolved nothing.
    """
    from codegen import bundle, keywords
    from codegen.schema import nodes
    from codegen.schema import parse as schema_parse

    doc = bundle.read(BUNDLE, "core/package.json")
    subtrees = {id(sub) for _, sub in bundle.nodes(doc)}

    # A kind of §4's table carrying one more field, under a name no list names.
    carrier = dataclasses.make_dataclass(
        "Perturbed",
        [("held", Any)],
        bases=(nodes.Typeless,),
        frozen=True,
        kw_only=True,
    )
    perturbed = carrier(
        document="core/package.json",
        pointer="",
        position=keywords.Position.ROOT,
        held=doc["allOf"],
    )
    caught = {
        f.name
        for f in dataclasses.fields(perturbed)
        if _holds_a_subtree(getattr(perturbed, f.name), subtrees)
    }
    assert "held" in caught, (
        f"the detector missed a raw carrier named 'held': {sorted(caught)}.  It is "
        f"name-blind by construction, and {CARRIER!r} -- the one name the old clause "
        "grepped for -- is not privileged"
    )
    # The other direction, on a mapping of the same shape the parser BUILT: ``facts`` is
    # keyword to value, its keys are keywords and its values are the document's scalars,
    # and it is not a subtree.  A detector that answered yes here would need an exception
    # for every value-carrying kind, which is the list this row is replacing.
    scalar = schema_parse.parse(
        {"type": "string", "minLength": 1},
        pointer="/probe",
        position=keywords.Position.PROP,
        source=schema_parse.Source(document="core/package.json"),
    )
    assert scalar.facts == {"minLength": 1}, scalar  # type: ignore[union-attr]
    assert not _holds_a_subtree(scalar.facts, subtrees), (  # type: ignore[union-attr]
        "the detector reads a keyword-to-value facts mapping as a subtree"
    )

    # The denominator, for the equality above: one document alone carries several, and the
    # whole census carries more than a handful.  A measurement nobody counted is green
    # over however many there turned out to be.
    assert _carriers_of("core/package.json", doc), sorted(doc)
    assert len(_census()) > 5, sorted(
        f"{kind.__name__}.{name}" for kind, name in _census()
    )


def test_the_parser_is_the_only_entry_that_reads_a_raw_mapping() -> None:
    """§4's "one function that reads a raw mapping", read through the call graph.

    Asserted as the set of MODULES that call ``codegen.schema.parse.parse``, because the
    entry is what a second traversal would have to come through: every other module takes
    a node and reads its fields.  Each caller is a position ``parse`` is re-entered at
    rather than a second walk of one mapping:

    * ``codegen/emit.py`` -- the document ROOT, once per document (``lower_document``), and
      the document ROOT of every portable document of the BUNDLE, for the one fact §1's
      domain-scope collision rule needs from a document the run was not asked for
      (``domain_roots``);
    * ``codegen/compiler.py`` -- a ``definitions`` entry at DEF, parsed on demand when a
      ``$ref`` names it (§5: "an entry nothing references is not declared"), the MERGED
      declaration §2's intersection rule hands back (``parsed_property``), and a ``$ref``
      CONJUNCT, whose DOCUMENT HALF decides which of the two resolutions it is
      (``_conjunct_base``).

    **The fifth entry's sentence** (``adcp-client-python-82m.9``).  §1 (2026-10-30) forbids
    ``adcp.types.<domain>.<Name>`` naming two declarations, so resolving a collision needs
    the ROOT SYMBOL of every document of the domain -- including documents this run was not
    asked for, which §9's own ruling permits because the BUNDLE is not the run.  A root's
    symbol is ``class_name(title)`` and ``title`` at ROOT is a NAME cell the parser puts in
    ``nodes.Base.annotations``, so the one fact is reached through the one parser rather
    than by ``doc["title"]`` -- which would be the second reading of a mapping this rule
    exists to prevent, and would be the reading that silently disagreed with the walk's
    wherever ``bundle.record`` inlined a title into a bare-``$ref`` root.  It is the ROOT
    position, so it is a re-entry at a position ``parse`` already serves and not a second
    walk: ``emit.decidable`` compares the two answers per document and raises where they
    differ.

    **The fourth entry's sentence** (``adcp-client-python-10l.43``).  A conjunct is a
    DECLARATION and not a node (``nodes.Conjunct``, and §2's intersection rule is why), so
    §5's ``$ref`` row at CONJ meets a reference with no ``nodes.Reference`` beside it -- and
    which resolution a reference is, is the ``#``'s reading, which ``bundle.split_ref``
    makes once and the parser carries on ``nodes.Reference.head``.  Reading the delimiter in
    ``compiler.py`` instead would be the second reading that function's own docstring names
    as how a binder and a resolver come to disagree about which document a reference names,
    and that is exactly the disagreement this row removed: the conjunct arm asked the binder
    for a LOCAL pointer and two documents were charged a verdict for it.  So the parser is
    re-entered for the one node the declaration implies, and no ``#`` is read here.

    **The sixth entry's sentence** (``adcp-client-python-69mi``).  §5's
    ``oneOf``/``anyOf`` row makes a bare combinator of PURE VALUE SETS one enumeration of
    the union of its arms' members, and that enumeration arrives as a DECLARATION -- so it
    goes back through the parser for the fourth entry's reason exactly, at the union's own
    pointer and position.  The comment in the set below carries the rest.

    Named BY SITE and not by count: the set is ``{module, enclosing function}``, so a
    further entry has to be added here with the sentence that re-enters the parser for it.

    Resolved by AST, for the module docstring's reasons: a lazy import inside a function
    body and a relative ``from ..schema import parse`` are both invisible to a grep.
    """
    sites: set[tuple[str, str]] = set()
    for path in _modules():
        rel = _rel(path)
        if rel.startswith("schema/"):
            continue  # the parser's own recursion is the one traversal
        tree = ast.parse(path.read_text())
        for holder in ast.walk(tree):
            if not isinstance(holder, ast.FunctionDef):
                continue
            for node in ast.walk(holder):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "parse"
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id in {"schema", "parse", "schema_parse", "nodes_parse"}
                ):
                    sites.add((rel, holder.name))
    assert sites == {
        # the document ROOT, once per document (§5's one path)
        ("emit.py", "lower_document"),
        # the ROOT of every portable document of the BUNDLE, for the title §1's
        # domain-scope collision rule needs (``adcp-client-python-82m.9``) and §3a step
        # 3's SUBJECTS beside it (``adcp-client-python-5tf``).  **The site MOVED and did
        # not multiply**: ``domain_roots`` held this parse and now regroups
        # ``rooted_subjects``' answer, because the two rules read the same symbol off the
        # same root and a second parse would be a second reading for them to disagree
        # through (``emit.rooted_subjects``, and ``lower/names.py``'s ``SUBJECT_SCOPE``).
        ("emit.py", "rooted_subjects"),
        # a ``definitions`` entry at DEF, parsed when a ``$ref`` names it (§5)
        ("compiler.py", "decide"),
        # the MERGED declaration §2's intersection rule hands back (§6)
        ("intersect.py", "parsed_property"),
        # a ``$ref`` CONJUNCT, for the DOCUMENT HALF that says which resolution it is (§5's
        # ``$ref`` row at CONJ; ``adcp-client-python-10l.43``)
        ("lower/composition.py", "_conjunct_base"),
        # **THE MERGED VALUE SET a bare combinator of pure enumerations IS**
        # (``lower.union.one_value_set``, ``adcp-client-python-69mi``, 2026-11-10).  §5's
        # ``oneOf``/``anyOf`` row: a union every arm of which admits exactly the members it
        # names admits exactly the union of those lists, so the node's accepted set is one
        # ``enum`` -- and that ``enum`` is a DECLARATION, not a node.  It is the FOURTH
        # entry's sentence at a second merge: §2's intersection rule "hands the merged
        # declaration back to ``codegen.schema.parse.parse``" because the result has to be
        # read as ONE node rather than composed out of several decided ones, and the same
        # holds here -- ``union.py`` builds ``{"enum": [...], "type": ...}`` and the one
        # reader of a raw mapping reads it, at the union's OWN pointer and position.
        # Building a ``nodes.Enumeration`` here instead was the alternative and is the
        # thing this rule forbids: it would make ``lower/union.py`` a second classifier of
        # what an ``enum`` node is, and §4's dispatch could then disagree with it about a
        # mapping neither of them parsed.  The merge is screened by ``isinstance(parsed,
        # nodes.Enumeration)`` and raises ``BuildFailure`` where the two disagree, which is
        # ``_conjunct_base``'s own guard one row along.
        ("lower/union.py", "lower"),
    }, sorted(sites)


#: The identifiers a RAW MAPPING is read through in this package, so the guard below can
#: tell one from a node's own field: ``node.annotations[...]`` is a field and
#: ``conjunct.get(...)`` is a declaration.  A name and not a type, because the type is what
#: a static check cannot have -- and that is the point: the rule is about WHICH MODULE may
#: hold a mapping at all, not about which line reads it.
A_MAPPING = frozenset({"doc", "declaration", "conjunct", "branch", "sub", "raw", "node", "child"})

#: The decision layer, which is where §4's rule bites.  ``bundle.py`` owns every file read
#: and every fact derived from a document (§4), and ``harness.py`` reads the document of
#: record because that is what a verifier does (§9), so neither is in scope here.
DECIDES = ("compiler.py", "intersect.py", "emit.py", "lower/", "schema/")


def _declaration_reads(path: Path) -> set[str]:
    """Every subscript or ``.get`` this module performs on a raw mapping."""
    tree = ast.parse(path.read_text())
    out: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "get"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id in A_MAPPING
        ):
            out.add(f"{node.func.value.id}.get")
        if (
            isinstance(node, ast.Subscript)
            and isinstance(node.value, ast.Name)
            and node.value.id in A_MAPPING
        ):
            out.add(f"{node.value.id}[...]")
    return out


@pytest.mark.parametrize(
    "path",
    [p for p in _modules() if _rel(p).startswith(DECIDES)],
    ids=_rel,
)
def test_only_the_named_modules_read_a_declaration(path: Path) -> None:
    """The other half of §4's rule: which modules of the DECISION layer may hold a mapping.

    Whether one line reads a declaration or a node's own mapping-valued field is not
    decidable from the syntax -- ``annotations``, ``rules`` and ``declared`` are mappings
    and are read with a subscript like anything else.  What IS decidable is which modules
    do it at all, and :data:`MAY_READ_A_DECLARATION` is that set with the sentence forcing
    each entry.  So this is a RATCHET on the set: a module outside it that acquires one
    has to be added here, in front of a reader, with the sentence that permits it.

    ``lower/union.py`` is the entry §14 step 5 removed, and it is the measurement that
    makes this check non-vacuous: the row found it reading a branch list, a root's
    ``type``, a root's four conjunct-ish siblings and a mapping per branch off the
    document, and all four are fields now (``nodes.Union``).  What it reads is
    ``branch_raw``, a carrier ``nodes.py`` names -- so it is still in the set below, for
    §4 "Names"'s declaration-level reading and for nothing else.

    ``emit.py`` left the set in the same commit: it read the document's ``title`` to
    derive the module symbol before the parse, and ``nodes.Base.title`` is that reading
    now.
    """
    reads = _declaration_reads(path)
    assert not reads or _rel(path) in MAY_READ_A_DECLARATION, (
        f"{_rel(path)} reads {sorted(reads)} off a raw mapping; §4 makes "
        "codegen/schema/parse.py the one function that reads one, and the "
        f"declaration-level readers the design names are "
        f"{sorted(MAY_READ_A_DECLARATION - {'schema/parse.py'})}"
    )


def test_the_declaration_rule_is_not_vacuous() -> None:
    """The control: the modules the rule PERMITS really do read a mapping.

    A guard whose detector finds nothing is green for free, which is the defect this
    file's own module docstring names about a grep.  So each permitted entry is asserted
    to have at least one read -- the parser's own ``raw``, the rule lowering's rule
    sources, and the intersection rule's conjuncts -- and the decision layer's other
    modules are asserted to have none, which is the state §14 step 5 leaves.
    """
    found = {
        _rel(p): _declaration_reads(p)
        for p in _modules()
        if _rel(p).startswith(DECIDES) and _declaration_reads(p)
    }
    assert set(found) == set(MAY_READ_A_DECLARATION), sorted(found)
    for rel in sorted(MAY_READ_A_DECLARATION):
        assert found[rel], rel


# --------------------------------------------------------------------------- #
# section 2's refusal rule: a refusal is a VALUE, and one exception stays an exception
# --------------------------------------------------------------------------- #
#: The one exception class the compiler still raises, and the module it lives in.
#: ``docs/plan/architecture.md`` section 2: "a defect in the compiler itself -- two
#: selectors claiming one node, two constraints deriving one alias name -- stays an
#: exception (``BuildFailure``) that no layer catches, because it is not an outcome of any
#: document and the run must stop on it."
BUILD_FAILURE = "BuildFailure"

#: The exceptions a module of ``codegen/`` may still raise, by class name, each with what
#: makes it NOT an outcome of a document.  A refusal is a property of a DOCUMENT and is
#: returned; everything here is a property of the COMPILER, of its CALLER, or of the
#: filesystem, and stops the run.  This set may SHRINK and may not grow.
#:
#: * ``BuildFailure`` and ``AliasCollision`` -- section 2's own two, the second a subclass
#:   of the first.
#: * ``TypeError`` -- ``Refusal.__init__`` on a kind/``through=`` mismatch, and
#:   ``render.declaration`` on a declaration kind it has no rendering for.  Both are a
#:   caller of this compiler getting the call wrong, which no document can cause.
#: * ``ValueError`` -- ``refusal.is_a_verdict`` handed a delegating kind (the caller read
#:   ``kind`` where it meant ``resolved``) and ``bundle.read`` handed a document whose root
#:   is not an object, which is the FILE and not a node the walk reached.
MAY_RAISE = frozenset({BUILD_FAILURE, "AliasCollision", "TypeError", "ValueError"})

#: The population the :data:`MAY_RAISE` clause ranges over: every module of ``codegen/``
#: that is NOT the verifier.  Section 9 keeps the verifier separate from the walk and it
#: has an exception of its own -- ``harness._DumpRefused``, raised inside the accepts
#: check's hypothesis body and caught BY NAME one frame out so the verdict is
#: ``model_dropped_a_fact`` rather than the generic ``model_error`` -- which is a
#: GRADING verdict about one drawn instance and not a refusal of any document.  The
#: ``Refusal`` clauses below range over the whole package, because "nothing raises one
#: and nothing catches one" holds of the verifier too.



def test_a_refusal_is_a_value_and_no_module_raises_or_catches_one() -> None:
    """Section 2's refusal rule, and section 14 step 6's exit condition, by AST.

    "``decide(node, ctx)`` returns ``Lowering | Refusal``.  Every handler has that
    signature.  A refusal is a VALUE a parent returns upward unchanged; **nothing raises
    one and nothing catches one**."  Three clauses, each asserted on the tree rather than
    reviewed:

    * :class:`codegen.refusal.Refusal` is not a subclass of ``Exception``, so ``raise
      Refusal(...)`` is a ``TypeError`` at the raise site and the rule cannot be broken
      by forgetting it.  That is the clause that makes the other two unnecessary in
      principle and worth asserting anyway: a later row that gave the class a base to get
      one raise done quickly would turn the two below green again.
    * no ``raise`` names ``Refusal``, and no module raises any class outside
      :data:`MAY_RAISE` -- so a NEW exception standing in for a refusal is caught here
      too, which a search for the one class name would miss.
    * no ``except`` names ``Refusal``, which is the half section 2 states twice: the
      ``try``/``except Refusal`` in ``compiler.Module.resolve_node`` and the two in
      ``emit.emit`` are what it retires, and "the one ``try`` left in the compiler is
      around nothing".

    AST and not grep, for this file's own reason: ``raise Refusal(...)`` inside a string or
    a docstring is prose, and both documents and several of these modules quote the rule.
    """
    from codegen import refusal as refusal_module

    assert not issubclass(refusal_module.Refusal, Exception), (
        "Refusal subclasses Exception, so it can be raised: §14 step 6 is 'Refusal stops "
        "subclassing Exception', and §2's 'nothing raises one' is held by the type and "
        "not by a convention"
    )
    assert issubclass(refusal_module.BuildFailure, Exception), (
        "BuildFailure is §2's one exception and has to BE one, or the clause above is "
        "green because the compiler has nothing left that stops a run"
    )

    raised: dict[str, set[str]] = {}
    caught: dict[str, set[str]] = {}
    for path in _modules():
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Raise) and node.exc is not None:
                call = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
                name = call.attr if isinstance(call, ast.Attribute) else getattr(call, "id", "")
                if name:
                    raised.setdefault(_rel(path), set()).add(name)
            if isinstance(node, ast.ExceptHandler) and node.type is not None:
                for named in ast.walk(node.type):
                    if isinstance(named, ast.Name):
                        caught.setdefault(_rel(path), set()).add(named.id)
                    elif isinstance(named, ast.Attribute):
                        caught.setdefault(_rel(path), set()).add(named.attr)

    refusing = {rel: names for rel, names in raised.items() if "Refusal" in names}
    assert refusing == {}, (
        f"{sorted(refusing)} raise a Refusal; §2 makes it a value a handler RETURNS and "
        "a parent returns upward unchanged"
    )
    unexpected = {
        rel: sorted(names - MAY_RAISE)
        for rel, names in raised.items()
        if not _named_by(rel, VERIFIER) and names - MAY_RAISE
    }
    assert unexpected == {}, (
        f"{unexpected} raise an exception the design does not name.  A refusal is a "
        f"property of a DOCUMENT and is returned; the classes a module may raise are "
        f"{sorted(MAY_RAISE)}, each a property of the COMPILER or of its caller, and that "
        "set may shrink and may not grow"
    )
    catching = {rel: sorted(names) for rel, names in caught.items() if "Refusal" in names}
    assert catching == {}, (
        f"{sorted(catching)} catch a Refusal; §2: 'nothing raises one and nothing catches "
        "one', and the one try left in this compiler is around nothing"
    )


#: **§11's FOURTH AST test, by the paths the section names**: "no ``raise`` of anything
#: but ``BuildFailure`` inside ``schema/`` or ``lower/``".  The two layers whose seam §2
#: collapsed to one inhabitant.
SECTION_11_TOTAL = ("schema/", "lower/")


def _total_seam_population() -> list[Path]:
    """The modules §11's fourth test ranges over: ``schema/`` and ``lower/``, derived."""
    return [p for p in _modules() if _rel(p).startswith(SECTION_11_TOTAL)]


#: **The RUN and the two layers downstream of it**, by dotted name: what §11's THIRD AST
#: test says ``schema/`` and ``lower/`` may not import -- "no ``codegen.{render, emit,
#: verify}`` import inside ``schema/`` or ``lower/``".
#:
#: ``verify`` is spelled by the paths :data:`VERIFIER` already names, so the verifier has
#: ONE spelling in this file and a module added to it joins both rules at once.
#: ``codegen.__main__`` is in because §11 puts it in the run row beside ``emit.py``: it
#: holds the command and the refusal report, and a handler reaching the report would be
#: the same inversion by a shorter path.
THE_RUN = frozenset(
    {"codegen.emit", "codegen.__main__", "codegen.render"}
    | {_module_name(PKG / rel) for rel in VERIFIER}
)


def test_the_decision_layer_reaches_no_module_of_the_run_transitively() -> None:
    """§11's third AST test, held by REACHABILITY and not by the population's own files.

    §11's arrows run ``lower <- emit``: the run orders the documents, computes the
    closure, writes the files and reports: the decision layer answers for one node and
    "may not know ... files, the run".  A handler that reaches the run reads the thing
    that called it.

    **Read over the import statements of ``schema/`` and ``lower/`` alone, the rule was
    green while the recursion went through the run** -- and that is the reading this test
    replaces.  Every nested-node recursion went ``handler -> compiler.lower_node -> from
    codegen.emit import decide_type -> lower.decide.decide``, so the per-node loop passed
    through ``emit`` on every node of every document, and no file under either path
    carried the import: ``compiler.py`` did, and it is in NEITHER population.  Nothing
    held the boundary at all (``adcp-client-python-3be.5``), which is why the edge
    survived two steps that were supposed to remove it.

    So the population is the two paths §11 names and the GRADE is the transitive closure
    of their imports over the whole package.  ``compiler.py`` is deliberately not named:
    naming it would make this a list of files to keep clean, and the next module to sit
    between a handler and the run would be off the list.  What is asserted is that
    **nothing a handler can reach, at any remove, is the run** -- so the closure is what
    reddens, wherever the edge is added.

    Deferred imports count, and the edge this test was written for is the reason:
    ``from codegen.emit import decide_type`` sat inside a function body, which is where an
    import goes to break an import CYCLE while leaving the dependency exactly where it
    was.  :func:`_named` visits every ``Import`` and ``ImportFrom`` at any depth, and
    :func:`test_the_rule_catches_each_spelling` is the perturbation that keeps that
    honest.
    """
    population = _total_seam_population()
    assert population, "§11's third test is graded over no module"
    graph = {_module_name(path): set(_named(path)) for path in _modules()}
    reached: dict[str, set[str]] = {}
    for path in population:
        start = _module_name(path)
        seen: set[str] = set()
        queue = [start]
        while queue:
            name = queue.pop()
            for edge in graph.get(name, ()):  # a module with no entry is not ours
                if edge in seen or not edge.startswith("codegen"):
                    continue
                seen.add(edge)
                queue.append(edge)
        reached[start] = seen
    through = {
        start: sorted(seen & THE_RUN) for start, seen in reached.items() if seen & THE_RUN
    }
    assert through == {}, (
        f"a module of {list(SECTION_11_TOTAL)} reaches the run: {through}; §11's arrows "
        "run lower <- emit, and a decision layer that reaches the run has the per-node "
        "loop passing through the thing that called it -- whichever module in between "
        "carries the import"
    )
    # The control, in the two directions a closure can be green for free.  The population
    # must REACH something -- ``codegen.lower.union`` reads the compiler, the IR and the
    # keyword table -- and every name in :data:`THE_RUN` must be one this resolver
    # actually resolves, which the RUN itself witnesses: ``codegen.__main__`` reaches
    # ``emit``, ``emit`` reaches ``render`` and the verifier, and the verifier reaches its
    # own other half.  A typo in the forbidden set would otherwise make the assertion
    # above green over a name no module has.
    assert reached["codegen.lower.union"], reached["codegen.lower.union"]
    command: set[str] = set()
    queue = ["codegen.__main__"]
    while queue:
        for edge in graph.get(queue.pop(), ()):
            if edge not in command and edge.startswith("codegen"):
                command.add(edge)
                queue.append(edge)
    # A name the command does not reach is ON DISK or it is a typo, and the two are told
    # apart by the tree rather than by the import graph.  ``codegen.verify`` is the case
    # that forces the distinction (``adcp-client-python-hzio.1``): the verifier's new
    # package is reached by the SUITE and not by the run, which is what §9 asks for -- the
    # compiler does not import the thing that grades it -- so requiring the command to
    # reach it would be requiring the inversion this file exists to forbid.
    present = {_module_name(path) for path in _modules()}
    missing = sorted(THE_RUN - {"codegen.__main__"} - command - present)
    assert not missing, f"THE_RUN names a module that neither the command nor the tree has: {missing}"


def test_the_lowering_seam_raises_nothing_but_a_build_failure() -> None:
    """§11's fourth test, which REPLACES the guarantee §2 gave up.

    §2: "**What that costs is a type-system guarantee, and it has to be replaced rather
    than mourned.**  The sum type used to make a caller that read a ``Lowering`` field
    without handling the other branch a type error, which was the mechanical form of §9's
    'a crash is not an outcome'.  With one inhabitant there is no branch to force, so the
    obligation moves into each handler: a handler's match over the shapes of its own node
    is total, its final arm calls ``approximate(node, keyword)``, and **no handler
    raises**."

    §11 says what that buys and names the cost honestly: "The fourth is new and it is the
    test that replaces the type-system guarantee §2 gave up: with one inhabitant at the
    seam the type checker can no longer force a handler to answer for the other branch, so
    the thing it was preventing -- a node reaching no outcome -- is prevented by banning
    the only other way out."

    **It passes at §14 step 8 without a line changing, and that is the measurement rather
    than an accident.**  The seam is still ``Decided | Refusal`` on this tree (step 8's
    reported conflict), so the guarantee the test replaces has not been given up yet --
    and the test is written now because the rule it holds is already true: ``schema/`` and
    ``lower/`` raise NOTHING today, so the day the seam collapses the ban is already in
    force rather than arriving with the change it is supposed to guard.

    Graded over a DERIVED population -- every module under the two paths -- so a handler
    added later is banned without anyone listing it, and asserted non-empty so the clause
    cannot be green over no module.
    """
    population = _total_seam_population()
    assert population, "§11's fourth test is graded over no module"
    raised: dict[str, list[str]] = {}
    for path in population:
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Raise) or node.exc is None:
                continue
            call = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
            name = call.attr if isinstance(call, ast.Attribute) else getattr(call, "id", "")
            if name and name != BUILD_FAILURE:
                raised.setdefault(_rel(path), []).append(name)
    assert raised == {}, (
        f"{raised} raise something other than {BUILD_FAILURE} under "
        f"{list(SECTION_11_TOTAL)}; §11's fourth test bans every other way out of a "
        "handler, because with one inhabitant at the lowering seam the type checker can "
        "no longer force a handler to answer for a node it cannot render -- its final arm "
        "calls approximate(), and a raise is the only other exit"
    )


def test_the_refusal_rule_is_not_vacuous(tmp_path: Path) -> None:
    """The control: the detector finds each spelling it is meant to.

    A structural guard whose detector sees nothing is green for free.  So a probe module
    is written with the three shapes the clauses above forbid -- a bare ``raise``, an
    attribute-spelled one, and an ``except`` naming the class through its module -- and
    each is asserted found.  ``codegen/`` is also asserted to still raise SOMETHING, so
    the ``MAY_RAISE`` clause cannot be green because every raise was deleted.
    """
    probe = tmp_path / "probe.py"
    probe.write_text(
        "from codegen.refusal import Refusal\n"
        "import codegen.refusal as r\n"
        "def a():\n"
        "    raise Refusal('x', '/', 'd', kind=None)\n"
        "def b():\n"
        "    raise r.Refusal('x', '/', 'd', kind=None)\n"
        "def c():\n"
        "    try:\n"
        "        a()\n"
        "    except r.Refusal:\n"
        "        pass\n"
    )
    tree = ast.parse(probe.read_text())
    raised = {
        (node.exc.func.attr if isinstance(node.exc.func, ast.Attribute) else node.exc.func.id)
        for node in ast.walk(tree)
        if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call)
    }
    caught = {
        named.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.ExceptHandler) and node.type is not None
        for named in ast.walk(node.type)
        if isinstance(named, ast.Attribute)
    }
    assert raised == {"Refusal"}, sorted(raised)
    assert caught == {"Refusal"}, sorted(caught)

    live = {
        node.exc.func.id
        for path in _modules()
        if not _named_by(_rel(path), VERIFIER)
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, ast.Raise)
        and isinstance(node.exc, ast.Call)
        and isinstance(node.exc.func, ast.Name)
    }
    assert live, "codegen/ raises nothing at all, so the MAY_RAISE clause says nothing"
    assert BUILD_FAILURE in live, (
        f"no module raises {BUILD_FAILURE}: §2's one exception has to be reached by "
        "something, or the division between a document's property and the compiler's is "
        "a claim with no site"
    )
