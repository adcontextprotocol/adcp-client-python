"""NO EMITTED MODULE BINDS A NAME IT ALSO IMPORTS.

A module that says ``from adcp.types.constraints import OpenProfiles`` and then writes
``OpenProfiles = Annotated[dict[OpenProfiles, dict[str, Any]], ...]`` holds one word for two
types, and which of the two a reader gets depends on WHEN the word is read:

* the RHS of that assignment is evaluated EAGERLY, before the name is rebound, so it gets
  the imported constrained ``str`` and the alias it builds is correct;
* every ANNOTATION in the module is a STRING -- ``from __future__ import annotations`` is
  the first line the renderer writes -- and pydantic resolves it against the module's
  FINAL globals, so it gets the rebinding.

So the same shadow is inert at one position and a NARROWING at another, in one module, with
nothing in the emitted text to tell them apart.  Measured on the probe
``survey/probe_emission --document`` compiles for a local ``definitions`` mapping:
``class Profiles`` annotates its extras store ``__pydantic_extra__: dict[OpenProfiles,
dict[str, Any]]``, the key resolves to the rebound ``dict`` instead of the
pattern-constrained ``str``, and the class refuses ``{"profiles": {"other": {"x": 1}}}``,
which the document admits.  ``docs/plan/rebuild-plan.md``'s first reading forbids a class
narrower than its document, and the artifact carried no approximation: nothing declared it,
because nothing in the compiler knew it had happened.

**WHY THE TWO NAMES MEET: §4's STEP 1 ANSWERS WITH A WORD THE DOCUMENT'S OWN DECLARATIONS
TAKE, AND ONLY STEP 3 GUARDS AGAINST IT.**  Step 1 names a constrained scalar by *"the
bundle's own name for the subject, where every position agrees on one"*
(``catalogue.collect_scalars``), and the subject is ``catalogue._subject``'s walk over the
pointer.  Two readings of that walk produce the enclosing DECLARATION's word rather than the
constraint's.  Measured over bundle 3.3's 1,169 portable documents: **1 shadow reaches the
emitted tree today and it is INERT**, because the document carrying the harmful one refuses
for an unrelated reason and so emits no module at all -- so the population is 2 POSITIONS and
1 EMITTED shadow, and the second arrives the moment that document emits:

* **a ``propertyNames`` segment contributes nothing.**  ``_subject`` has a word for a
  ``definitions`` key, for an ``items`` (``Item``) and for an ``additionalProperties``
  (``Value``), and none for a ``propertyNames``: ``catalogue.SUFFIXED`` is derived from
  ``bundle.DESCENDS`` at ``Position.ELEM`` and ``Position.MAPV``, and the third container
  position, ``Position.KEY``, has no word in it.  So the KEY's subject comes out as the
  MAPPING's -- ``trust/v1/trust.json#/definitions/open_profiles/propertyNames`` answers
  ``OpenProfiles``, the word §4 gives the class the document declares at
  ``#/definitions/open_profiles``.  **This is the harmful one**, and it is not in the tree
  yet only because that document refuses on ``title`` and on §5's ``$ref`` row at CONJ.
* **a branch with no naming ancestor falls to the document's own ``title``.**
  ``enums/universal-macro.json#/anyOf/1`` states the ``^GDPR_CONSENT_...`` pattern under an
  untitled ``anyOf``, so the walk accumulates nothing and ``_subject`` returns the root's
  title: ``UniversalMacro``, which is also the root class's own word.  INERT, because the
  only expression that reads it is the eager RHS that rebinds it.

``collect_scalars`` already states the rule that settles both -- *"no stating position
already carries §1's symbol for the type: there the subject's name is taken and the alias is
the side that moves"* -- and applies it only where the stating position IS the named node,
never where its subject is READ OFF one.  ``catalogue._home_name`` carries the same guard for
step 3 and writes the type word in front (*"A NAME THAT CAME OUT AS THE DOCUMENT'S OWN takes
the type word in front, because §1 exports the document's name for its root and D5 fixes
it"*, which would read ``StrUniversalMacro``), so the asymmetry is between two steps of one
rule and not between two rules.

**THIS GATE IS NOT THAT REPAIR AND DOES NOT PRETEND TO BE.**  It is the measurement that was
missing: nothing in this suite asked a module whether its namespace binds one word twice, so
the narrowing above could ship under a green suite and did -- it reached the owner as a note
in another lane's commit message rather than as a red test.  The population is derived from
the emitted SOURCE TEXT with ``ast``, so a facade, an alias layer or a lazy ``__getattr__``
cannot change the answer, and it is partitioned rather than summed: a shadow read from an
annotation is a live narrowing and a shadow read nowhere but its own RHS is not, and a count
over both would hide the first inside the second.
"""

from __future__ import annotations

import ast
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import fresh
import pytest
from compiled import compiled

from codegen import constraints as constraint_names
from codegen import patch

#: Where the census is written.  ``test-results/`` and never ``/tmp``, so the figure a
#: reader is given has an artifact behind it and two runs can be diffed
#: (``CLAUDE.md``: *"a figure with no artifact is not a measurement"*).
ARTIFACT = Path("test-results/constraint-shadow")

#: The module a constrained scalar's alias is declared in, which is the import side of the
#: collision this file is named for.  Taken from the compiler rather than spelled, so the
#: gate follows the module if it moves.
CONSTRAINTS = constraint_names.MODULE

#: **EVERY TREE THE COMPILER WRITES**, committed and fresh, which is
#: ``test_no_positional_name_is_public.py``'s own population and for its reason: the subject
#: is the SOURCE TEXT a consumer installs, and the fresh run is what says the committed text
#: is still what this compiler produces.  ``_surface/`` is in it because it re-exports each
#: private symbol under the domain's word and so is a second place a name can be bound.
COMMITTED = (Path("src/adcp/types/_schemas"), Path("src/adcp/types/_surface"))

#: **THE 3.3 BUNDLE, PATCHED, because the harmful instance is 3.2's at no site and 3.3's at
#: four.**  ``fresh.BUNDLE`` is the one declaration of it (``adcp-client-python-lzzj.11``: a
#: test module naming a bundle path of its own is a second bundle in a run whose tree came
#: from the first) and it IS ``patch.for_build(fresh.PUBLISHED)``, the derivation
#: ``codegen/__main__.py`` and ``./check`` both read -- so this file and a run range over ONE
#: input.  Measured: the pinned 3.2 bundle states ``trust/v1/trust.json`` at NO path -- the
#: document is ``x-added-in: 3.3.0`` -- so a gate reading a 3.2 tree could not see the thing
#: it is for, however many trees it opened.
#:
#: **THIS LINE SAID ``fresh.SECOND`` AND BROKE AT INTEGRATION, and the reason is worth the
#: sentence.**  It was written when ``fresh.SECOND`` named 3.3 and ``PUBLISHED`` named 3.2.
#: The pin move swapped them -- ``PUBLISHED`` is 3.3 now, ``SECOND`` is 3.2 -- so the name
#: this gate held meant the opposite bundle and it died on
#: ``FileNotFoundError: .../trust/v1/trust.json``.  Neither change was wrong alone; what the
#: pair shows is that **``SECOND`` names a ROLE and not a version**, so a module that wants a
#: particular bundle must say which role it wants and why.  This one wants the bundle the
#: emission is OF, which is ``BUNDLE``.
SECOND = fresh.BUNDLE

#: The document whose emission carries the harmful shadow, and the only one that does.
#: Compiled on its own rather than with the bundle, because the subject is ONE module's
#: namespace and ``compiled`` keys on the population: 406 documents in its closure against
#: 1,169, and the answer is identical at both (``test-results/lane-g/shadows-coupled.json``).
SUBJECT = "trust/v1/trust.json"


def _imported(tree: ast.Module) -> dict[str, str]:
    """Every name the module's imports BIND at module scope -> where it came from.

    The bound name is ``asname`` where one is given, because that is the word the module's
    namespace actually holds -- which is also the mechanism ``compiler.Module.importing``
    already uses for a symbol a second document claims, *"aliased, never rebound"*.
    """
    out: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                out[alias.asname or alias.name] = node.module or "."
        elif isinstance(node, ast.Import):
            for alias in node.names:
                out[alias.asname or alias.name.split(".")[0]] = alias.name
    return out


def _bound(tree: ast.Module) -> set[str]:
    """Every name the module DECLARES at module scope, imports excluded.

    A class statement and the three assignment forms, which is what the renderer writes: a
    class, an enumeration, an ``X = Annotated[...]`` alias and an annotated one.  An import
    is deliberately not here -- two imports of one word is a different defect with a
    different repair, and this gate is about a declaration landing on top of an import.
    """
    out: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            out.add(node.name)
        elif isinstance(node, ast.Assign):
            out |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            out.add(node.target.id)
    return out


def _in_annotations(tree: ast.Module) -> set[str]:
    """Every name read from an ANNOTATION anywhere in the module.

    This is the half that decides whether a shadow COSTS anything.  ``from __future__ import
    annotations`` makes every annotation a string, so the name in it is resolved against the
    module's globals when pydantic builds the model -- after the rebinding -- while an
    ordinary expression was evaluated when the line ran, before it.  Collected over the
    whole tree and not only over class bodies, because a field's type, a base's subscript
    and an extras store's ``dict[K, V]`` are all annotations and all read late.
    """
    found: set[str] = set()
    for node in ast.walk(tree):
        held: list[ast.expr] = []
        if isinstance(node, ast.AnnAssign):
            held = [node.annotation]
        elif isinstance(node, ast.arg) and node.annotation is not None:
            held = [node.annotation]
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.returns:
            held = [node.returns]
        for one in held:
            found |= {n.id for n in ast.walk(one) if isinstance(n, ast.Name)}
    return found


@dataclass(frozen=True)
class Shadow:
    """One word a module both IMPORTS and DECLARES.

    :attr:`reads_late` is what the shadow COSTS and is the only field that is a judgment
    rather than a reading: whether any annotation of the same module spells the word, so the
    rebinding is what pydantic resolves when it builds the model.  A dataclass and not a
    dict, so the artifact's keys and the assertions' fields are one declaration.
    """

    module: str
    name: str
    imported_from: str
    reads_late: bool


def shadows_of(module: str, source: str) -> list[Shadow]:
    """One module's shadows, read off its SOURCE TEXT.

    The one reading, so the two populations this file ranges over -- a written tree and an
    ``emit.Emitted``'s ``files`` -- cannot come to disagree about what a shadow is.
    """
    parsed = ast.parse(source)
    imported, declared = _imported(parsed), _bound(parsed)
    both = sorted(set(imported) & declared)
    if not both:
        return []
    late = _in_annotations(parsed)
    return [
        Shadow(
            module=module,
            name=name,
            imported_from=imported[name],
            reads_late=name in late,
        )
        for name in both
    ]


def shadows(*trees: Path) -> list[Shadow]:
    """Every (module, name) a WRITTEN tree both IMPORTS and DECLARES, with what it costs.

    A function rather than a fixture so the reading has ONE definition and can be pointed at
    a tree this suite's bundle pin does not cover -- the pin is 3.2 and the document this
    gate was written for is ``x-added-in: 3.3.0``.  A tree that is not a directory is
    skipped, which is right for a fresh tree nobody built and is why
    :func:`test_the_trees_are_readable_at_all` exists.
    """
    return [
        one
        for tree in trees
        if tree.is_dir()
        for path in sorted(tree.rglob("*.py"))
        for one in shadows_of(f"{tree.name}/{path.relative_to(tree).as_posix()}", path.read_text())
    ]


@pytest.fixture(scope="module")
def subject() -> list[Shadow]:
    """The shadows of ``SUBJECT``'s own emission off the SECOND bundle.

    A second population and not a widening of the first, because the two answer different
    questions: ``census`` asks what the tree a consumer installs holds, and this asks what
    the compiler produces for the one document the harmful instance is in -- which the
    pinned bundle does not contain at all.  Read off ``emit.Emitted.files`` rather than a
    written tree, so no 840 MB materialisation stands between the gate and its subject.
    """
    out = compiled(SECOND, (SUBJECT,))
    rows = [
        one
        for path, text in sorted(out.files.items())
        # Labelled by the BUNDLE a reader names it by and not by the materialisation's
        # digest directory: the failure message is what a reader acts on, and
        # ``subject.json`` carries the digest path beside the rows.
        for one in shadows_of(f"{fresh.SECOND.name}:{path}", text)
    ]
    ARTIFACT.mkdir(parents=True, exist_ok=True)
    (ARTIFACT / "subject.json").write_text(
        json.dumps(
            {
                "bundle": str(SECOND),
                "document": SUBJECT,
                "modules": len(out.files),
                "refusals": sorted(out.refusals),
                "shadows": len(rows),
                "reads_late": sum(1 for one in rows if one.reads_late),
                "rows": [asdict(one) for one in rows],
            },
            indent=2,
        )
        + "\n"
    )
    return rows


@pytest.fixture(scope="module")
def census() -> list[Shadow]:
    """The census over every tree the compiler writes, with its artifact on disk."""
    rows = shadows(*COMMITTED, fresh.TREE, fresh.PACKAGE)
    ARTIFACT.mkdir(parents=True, exist_ok=True)
    (ARTIFACT / "shadows.json").write_text(
        json.dumps(
            {
                "trees": [str(t) for t in (*COMMITTED, fresh.TREE, fresh.PACKAGE)],
                "bundle": str(fresh.BUNDLE),
                "shadows": len(rows),
                "reads_late": sum(1 for one in rows if one.reads_late),
                "from_constraints": sum(1 for one in rows if one.imported_from == CONSTRAINTS),
                "rows": [asdict(one) for one in rows],
            },
            indent=2,
        )
        + "\n"
    )
    return rows


def test_the_trees_are_readable_at_all(census: list[Shadow]) -> None:
    """The gate's own non-vacuity, asserted before any claim about the shadows.

    Every assertion below is about a set derived from the emitted text, so a reading that
    found no modules -- a renamed tree, a fresh build that did not run -- would pass all of
    them while measuring nothing.  ``shadows`` skips a tree that is not a directory, which
    is right for a fresh tree nobody built and wrong to leave unsaid.
    """
    del census  # the fixture's own work is the artifact; this test grades its inputs
    present = [tree for tree in (*COMMITTED, fresh.TREE) if tree.is_dir()]
    assert present, f"no emitted tree is readable: {[str(t) for t in COMMITTED]}, {fresh.TREE}"
    modules = [p for tree in present for p in tree.rglob("*.py")]
    assert len(modules) > 100, f"{len(modules)} modules read, which is not an emitted tree"


def test_no_shadow_is_read_from_an_annotation(census: list[Shadow]) -> None:
    """**THE NARROWING CLAUSE**: a shadowed word no annotation reads costs nothing today,
    and one an annotation reads is a field whose type is not the type the module imported.

    This is the assertion the suite was missing.  The sibling case it was written for is a
    composed mapping's extras store -- ``__pydantic_extra__: dict[OpenProfiles, dict[str,
    Any]]`` under ``from adcp.types.constraints import OpenProfiles`` and
    ``OpenProfiles = Annotated[dict[...], ...]`` -- where the key type becomes a ``dict``
    and the class refuses a key the document's ``propertyNames`` pattern admits.
    """
    live = [
        f"{one.module}: {one.name} (imported from {one.imported_from})"
        for one in census
        if one.reads_late
    ]
    assert not live, (
        f"{len(live)} emitted name(s) are imported and then rebound, and an ANNOTATION of "
        f"the same module reads the word -- so the annotation gets the rebinding and the "
        f"field's type is not the type the import named: {live}. The repair is not here and "
        f"not in this module's compiler: §4's step 1 in catalogue.collect_scalars answers "
        f"with catalogue._subject's walk, and catalogue.SUFFIXED gives Position.KEY no word, "
        f"so a propertyNames node's subject comes out as its MAPPING's. See "
        f"{ARTIFACT}/shadows.json"
    )


def test_every_shadow_has_the_one_cause_this_file_names(census: list[Shadow]) -> None:
    """**AND EVERY SHADOW COMES FROM §4's STEP 1**, which is what makes the clause above a
    gate on a known mechanism rather than a tripwire on an unknown one.

    Stated separately because it is a different rule with a different owner: the clause
    above is about what a shadow COSTS, and this one is about where shadows COME FROM.  A
    shadow whose import is NOT a constraint alias is a second mechanism, this file's
    docstring does not explain it, and the repair named in the clause above would not
    close it.

    **MEASURED over bundle 3.3's 1,169 portable documents: 1 shadow, and it is INERT.**
    ``enums/universal_macro.py`` imports ``UniversalMacro`` -- §4's step 1 reading
    ``enums/universal-macro.json#/anyOf/1``, whose only naming ancestor is the document root,
    so ``catalogue._subject`` falls to the root's own ``title`` -- and then declares
    ``UniversalMacro = Annotated[Literal[...] | UniversalMacro, ...]`` over it.  The RHS is
    EAGER, so the union it builds holds the constrained ``str`` the import named and nothing
    is narrowed; what is lost is the import, which nothing else in the module wanted.
    ``catalogue._home_name`` already guards step 3 against exactly this -- *"A NAME THAT CAME
    OUT AS THE DOCUMENT'S OWN takes the type word in front, because §1 exports the
    document's name for its root and D5 fixes it"*, which would read ``StrUniversalMacro`` --
    and step 1 carries no such guard.  So the two instances of this defect in the bundle are
    one cause with two readings of a missing word, and the harmful one is the mapping KEY.
    """
    other = [
        f"{one.module}: {one.name} (imported from {one.imported_from})"
        for one in census
        if one.imported_from != CONSTRAINTS
    ]
    assert not other, (
        f"{len(other)} shadowed name(s) are not constraint aliases, so they are a SECOND "
        f"mechanism this file does not account for and the catalogue repair it names would "
        f"not close: {other}. See {ARTIFACT}/shadows.json"
    )


def test_the_subject_is_compiled_at_all(subject: list[Shadow]) -> None:
    """The 3.3 arm's own non-vacuity: the document either EMITS or REFUSES, and which it is
    decides what the clause below can mean.

    A refused document writes no module, so the clause below would pass over an empty
    reading -- which is exactly the state this gate was written to outlive.  So the state is
    asserted and recorded rather than inferred from a zero: ``subject.json`` carries the
    module count and the refusals, and a reader of a green run can tell "no shadow" from
    "nothing compiled".
    """
    del subject  # the fixture's own work is the artifact; this test grades its inputs
    out = compiled(SECOND, (SUBJECT,))
    assert out.files or out.refusals, f"{SUBJECT} neither emitted nor refused off {SECOND}"


def test_the_subject_emits_no_shadow_read_from_an_annotation(subject: list[Shadow]) -> None:
    """**THE NARROWING CLAUSE AT THE DOCUMENT IT IS FOR**, which the pinned bundle cannot ask.

    ``trust/v1/trust.json`` composes ``#/definitions/open_profiles`` -- a local
    ``definitions`` mapping with a ``propertyNames`` pattern and a typed
    ``additionalProperties`` -- at four nodes that declare fields of their own, so the module
    carries four ``__pydantic_extra__: dict[OpenProfiles, dict[str, Any]]`` stores under a
    module-level ``OpenProfiles`` that rebinds the constraint alias it imported.  Each store
    is an ANNOTATION, so each resolves the rebinding and each class refuses
    ``{"profiles": {"other": {"x": 1}}}``, which the document admits.

    **THIS IS THE CLAUSE THAT GOES RED WHEN THE REFUSALS IN FRONT OF IT ARE CLEARED, AND
    THAT IS WHY IT IS HERE RATHER THAN AFTER THEM.**  The document is held out of the tree
    today by two refusals -- §5's ``$ref`` row at CONJ at a mapping target, and the ``title``
    collision ``patches/trust-untitled-enum-branches`` closes -- and clearing both without
    the catalogue repair trades a refusal for a silent narrowing.  Red here is the
    alternative to silent, and the repair it waits on is named in
    :func:`test_no_shadow_is_read_from_an_annotation`.
    """
    live = [f"{one.module}: {one.name}" for one in subject if one.reads_late]
    assert not live, (
        f"{SUBJECT} emits {len(live)} name(s) that are imported, rebound, and then read "
        f"from an ANNOTATION, so the annotated type is not the type the import named: "
        f"{live}. A refusal has been traded for a NARROWING. The repair is two lines in "
        f"codegen/catalogue.py -- a Position.KEY row in SUFFIXED, and _home_name's "
        f"document-word guard applied at §4's step 1. See {ARTIFACT}/subject.json"
    )
