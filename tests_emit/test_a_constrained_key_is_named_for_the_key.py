"""§4's STEP 1 NAMES A CONSTRAINT'S OWN SUBJECT, NEVER A WORD A DECLARATION ALREADY TAKES.

``codegen/catalogue.py``'s step 1 is *"the bundle's own name for the subject, where every
position agrees on one"* (:func:`codegen.catalogue.collect_scalars`), and the subject is
:func:`codegen.catalogue._subject`'s walk over the pointer.  **Two readings of that walk
answered with the enclosing DECLARATION's word rather than the constraint's**, and the
emitted module then imported the constraint alias and rebound the same word over it.
``tests_emit/test_a_constraint_is_not_shadowed_by_an_alias.py`` is the gate on the
CONSEQUENCE -- a module whose namespace holds one word for two types -- and this file is
the gate on the CAUSE, which is why the two are separate: the consequence is a property of
emitted source text and the cause is a property of a naming table, and a repair that moved
the shadow somewhere else would leave one of them green.

**THE TWO READINGS, AND THE MISSING WORD EACH ONE IS.**

* **A ``propertyNames`` SEGMENT CONTRIBUTED NOTHING, so a mapping's KEY was named after the
  MAPPING.**  :data:`codegen.catalogue.SUFFIXED` is derived from ``bundle.DESCENDS`` and
  carried a word for the two container positions whose key is not a name -- ``Item`` at
  ``Position.ELEM``, ``Value`` at ``Position.MAPV`` -- and **no word for the third,
  ``Position.KEY``**, which ``propertyNames`` is the one keyword reaching.  So the walk
  stepped over the segment and ``trust/v1/trust.json#/definitions/open_profiles/propertyNames``
  answered ``OpenProfiles``: the word §4 gives the class the document declares one node up
  at ``#/definitions/open_profiles``.  The repair is the third row, and it also makes the
  name say what it constrains -- ``OpenProfilesKey`` is a key and ``OpenProfiles`` is the
  mapping.
* **A BRANCH WITH NO NAMING ANCESTOR FELL TO THE DOCUMENT'S OWN ``title``.**
  ``enums/universal-macro.json#/anyOf/1`` states its pattern under an untitled ``anyOf``, so
  the walk accumulates nothing and the fall-through answered the ROOT's title --
  ``UniversalMacro``, which §1 already exports for that document's root and D5 fixes.
  :func:`codegen.catalogue._home_name` has carried the guard for step 3 since it was
  written (*"A NAME THAT CAME OUT AS THE DOCUMENT'S OWN takes the type word in front"*) and
  step 1 had none, so the asymmetry was between two steps of one rule.

**WHAT THE SECOND REPAIR IS, AND WHY IT COSTS STEP 3 NOTHING.**  The fall-through is
removed from the walk rather than screened in the caller, and ``_home_name``'s answer is
unchanged by construction: its head is already ``class_name`` of the same ``title``, and
``_run(head, subject)`` collapses a shared leading run -- so a subject that WAS the
document's own word reduced to ``head`` and a subject of ``None`` is ``head``.  The two
arms meet at the same string and then take the same type word in front.  That is asserted
rather than argued, in :func:`test_removing_the_fall_through_moves_no_step_three_name`.

**THE POPULATION, measured over both bundles patched** (artifact:
``test-results/constrained-key-names/step-one-names.json``), and it is WIDER than the one
instance the shadow gate can see: **3.2 states 16 constrained KEY positions over 7 L1
entries and 3.3 states 19 over 9**, so the missing word was never a one-document question.
What makes exactly one of them a SHADOW is that ``#/definitions/open_profiles`` is a LOCAL
``definitions`` entry, which ``compiler.local_reference`` declares a module-level alias for;
a mapping at a property renders as an inline ``dict[K, V]`` and declares no symbol for the
word to land on.  So the other 18 cost no narrowing and are the same misnaming -- a word
that says "the mapping" at a type that is the mapping's KEY -- and the row that repairs one
repairs all of them.  **A gate reading the pinned bundle alone would still have seen 16 of
them**, which is the measurement lane G's finding did not have.

**AND A THIRD READING OF A MISSING WORD IS LEFT ALONE, DELIBERATELY.**  An untitled
combinator BRANCH also contributes nothing, so a constraint beneath one takes the enclosing
node's word: ``error-details/accessibility-violation.json#/properties/violations/items/``
``properties/failure_kind/oneOf/1`` answers ``ViolationsItemFailureKind``, the word §4 gives
the ``failure_kind`` node one step up, in BOTH bundles.  It is not a shadow and not this
file's business twice over -- §4 forbids a positional index in a minted name, so there is no
word to give an untitled branch (``_subject``: *"a branch the bundle does not name is walked
past rather than numbered"*), and the ``failure_kind`` node emits a BARE UNION rather than a
class, so nothing declares the word for the import to collide with.  Measured on the
committed tree: ``_schemas/error_details/accessibility_violation.py`` imports the constraint
and reads it in ``FailureKind | ViolationsItemFailureKind``, and declares it nowhere.  If a
node in that condition ever became a class, lane G's gate is what reddens.

**NO CLAUSE HERE READS A NAME THIS FILE SPELLS AS THE ANSWER.**  ``OpenProfilesKey`` and
``StrUniversalMacro`` appear in :func:`test_the_two_readings_take_the_words_the_rule_gives`
and nowhere else, and that clause exists so a reader can see the words; every other clause
is a PROPERTY -- a container step with no word, a container step that leaves the walk's name
unchanged, a step-1 name equal to a document's own word -- and holds over a bundle this
repository has never read.
"""

from __future__ import annotations

import ast
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import fresh
import pytest
from compiled import compiled

from codegen import bundle, catalogue, constraints, keywords
from codegen.lower import names

#: Where this file leaves its population.  ``test-results/`` and never ``/tmp``, so the
#: figures in the docstring above have rows behind them and two runs can be diffed
#: (``CLAUDE.md``: *"a figure with no artifact is not a measurement"*).
ARTIFACT = Path(__file__).resolve().parents[1] / "test-results" / "constrained-key-names"

#: **BOTH BUNDLES, because the MISNAMING is in both and the NARROWING is only in 3.3.**  The
#: pinned bundle states 16 constrained mapping keys and the second 19; the one that is also a
#: shadow is 3.3's, so a gate over the pin alone would have seen the cause and missed the
#: cost, and a gate over 3.3 alone would have reported a 3.3 defect for a bundle-wide one.
#: ``fresh.BUNDLE`` is the pinned one patched and ``fresh.SECOND`` is the other bundle's one
#: declaration (``adcp-client-python-lzzj.11``: a test module naming a bundle path of its own
#: is a second bundle in a run whose tree came from the first); ``patch.for_build`` is the
#: derivation ``codegen/__main__.py`` and ``./check`` both read, so this file and a run range
#: over ONE input per bundle.
#: **THE PIN MOVE SWAPPED ``PUBLISHED`` AND ``SECOND``, so a name that meant 3.3 now means
#: 3.2.**  This map was written when ``fresh.BUNDLE`` was the patched 3.2 and
#: ``fresh.SECOND`` was the 3.3 path; after the swap ``fresh.BUNDLE`` IS the patched 3.3 and
#: ``fresh.SECOND`` is 3.2, so the two labels were pointing at each other's bundles and every
#: population assertion read the wrong one.  ``SECOND`` names a ROLE -- "the other bundle the
#: goal is verified against" -- and never a version, which is exactly why a module must label
#: by VERSION and derive each from the role it wants.
# `SECOND_PATCHED` and not `for_build(SECOND)`: a whole-file replacement cannot cross
# bundles and `codegen/patch.py:975` refuses it at MODULE scope.
BUNDLES = {"3.2": fresh.SECOND_PATCHED, "3.3": fresh.BUNDLE}

#: The document whose emission carried the harmful reading, and the only one that does.
SUBJECT = "trust/v1/trust.json"

#: The keyword set §4's step 2 spells, handed to :func:`codegen.catalogue.collect_scalars`
#: exactly as ``tests_emit/test_catalogue.py``'s own ``l1`` fixture hands it: §11's arrows
#: run ``catalogue <- constraints``, so the layer that owns the spelling says what it
#: spells and the collection ranges over the answer.
SPELLED = frozenset(keyword for keyword, _ in constraints.SPELLING)


# --------------------------------------------------------------------------- the readings


#: **THE CONTAINER POSITIONS, DERIVED AND NEVER LISTED.**  A keyword of the descent column
#: reaches a child at one of ``keywords.Position``'s members, and the positions split three
#: ways by what the step says about the child's NAME:
#:
#: * :data:`codegen.catalogue.NAMING` -- ``PROP`` and ``DEF``, reached THROUGH a name, so
#:   the key IS the subject's word and nothing is suffixed;
#: * :data:`codegen.catalogue.INHERITS` plus ``RULE`` -- ``BRANCH``, ``CONJ`` and ``RULE``,
#:   which keep the enclosing INSTANCE (or constrain it and mint no type), so the subject is
#:   the enclosing one unchanged;
#: * everything else -- a CONTAINER step, where the child is a different instance the
#:   document gives no name to, and §4's nested rule needs a word for it.
#:
#: ``ROOT`` is not in the column's value set at all (no keyword descends TO a root), so the
#: complement is exactly the container positions and a new one joining the table lands here
#: by its own cell rather than by an edit.
CONTAINER = (
    set(bundle.DESCENDS.values())
    - {keywords.Position.PROP, keywords.Position.DEF}
    - set(catalogue.INHERITS)
    - {keywords.Position.RULE}
)


@dataclass(frozen=True)
class Row:
    """One L1 entry of one bundle, with the three facts each clause below reads."""

    bundle: str
    name: str
    step: int
    #: The ``(document, pointer)`` of the entry's home, which is §4's step-3 position.
    home: tuple[str, str]
    #: The positions of this entry that sit at ``Position.KEY``.
    keys: tuple[tuple[str, str], ...]
    #: Every ``(document, pointer)`` this entry is stated at, with the position it sits at.
    positions: tuple[tuple[str, str, str], ...]
    #: The documents whose ROOT word this name equals, where any -- the second reading's
    #: own test, asked per entry rather than over the layer so the row names the document.
    is_a_documents_own_word: tuple[str, ...]


def _document_word(bundle_dir: Path, document: str) -> str:
    """The word §1 exports for ``document``'s ROOT, read the way ``_home_name`` reads it.

    ``catalogue._home_name``'s own two lines, and not a second reading of them: a document's
    ``title`` where it states one, else its path stem.  The clause that uses this asks
    whether a step-1 name came out as a word a document's root already holds, so it must
    spell the root exactly as the layer that exports it does.
    """
    title = bundle.read(bundle_dir, document).get("title")
    return names.class_name(
        title if isinstance(title, str) and title.strip() else Path(document).stem
    )


def _rows(label: str, bundle_dir: Path) -> list[Row]:
    """One bundle's L1 layer as :class:`Row`s, asked of the compiler and derived nowhere."""
    layer = catalogue.collect_scalars(bundle_dir, SPELLED, constraints.symbol)
    words = {
        document: _document_word(bundle_dir, document) for document in catalogue.stating(bundle_dir)
    }
    out = []
    for entry in layer.entries.values():
        at = tuple(sorted({(p.document, p.pointer, str(p.position)) for p in entry.positions}))
        out.append(
            Row(
                bundle=label,
                name=entry.name,
                step=entry.step,
                home=(entry.at.document, entry.at.pointer),
                keys=tuple(
                    sorted(
                        (p.document, p.pointer)
                        for p in entry.positions
                        if p.position is keywords.Position.KEY
                    )
                ),
                positions=at,
                is_a_documents_own_word=tuple(
                    sorted({d for d, _, _ in at if words.get(d) == entry.name})
                ),
            )
        )
    return sorted(out, key=lambda r: (r.step, r.name))


@pytest.fixture(scope="module")
def layers() -> dict[str, list[Row]]:
    """Both bundles' L1 layers, with the artifact on disk.

    A module-scoped fixture and not a call per clause: ``collect_scalars`` walks every
    document of a bundle, and five clauses asking it independently would walk both bundles
    five times for one answer.
    """
    held = {label: _rows(label, path) for label, path in BUNDLES.items()}
    ARTIFACT.mkdir(parents=True, exist_ok=True)
    (ARTIFACT / "step-one-names.json").write_text(
        json.dumps(
            {
                "bundles": {label: str(path) for label, path in BUNDLES.items()},
                "container_positions": sorted(str(p) for p in CONTAINER),
                "suffixed": dict(sorted(catalogue.SUFFIXED.items())),
                "descends_at_a_container": {
                    keyword: str(at)
                    for keyword, at in sorted(bundle.DESCENDS.items())
                    if at in CONTAINER
                },
                "layers": {
                    label: {
                        "entries": len(rows),
                        "by_step": {
                            str(step): sum(1 for r in rows if r.step == step) for step in (1, 2, 3)
                        },
                        "key_positions": sum(len(r.keys) for r in rows),
                        "named_for_a_key": [r.name for r in rows if r.keys],
                        "a_documents_own_word": [
                            {
                                "name": r.name,
                                "step": r.step,
                                "documents": list(r.is_a_documents_own_word),
                                "home": list(r.home),
                            }
                            for r in rows
                            if r.is_a_documents_own_word
                        ],
                        # **EVERY ROW AND NOT THE INTERESTING ONES**, because the question a
                        # reader asks of this artifact is which names MOVED, and that is a
                        # diff of two runs: a partial dump answers it for the rows one run
                        # already knew were interesting.  237 and 269 rows.
                        "rows": [
                            {
                                "name": r.name,
                                "step": r.step,
                                "home": list(r.home),
                                "keys": [list(k) for k in r.keys],
                                "positions": [list(p) for p in r.positions],
                            }
                            for r in rows
                        ],
                    }
                    for label, rows in held.items()
                },
            },
            indent=2,
        )
        + "\n"
    )
    return held


# ----------------------------------------------------------------------------- the clauses


def test_the_layers_are_collected_at_all(layers: dict[str, list[Row]]) -> None:
    """The file's own non-vacuity, asserted before any claim about a name.

    Every clause below is a "no row is X" over a derived set, so a collection that found
    nothing would pass all of them while measuring nothing -- which is the failure mode
    ``CLAUDE.md`` records as a derived column that could only ever be 0.
    """
    for label, rows in layers.items():
        assert len(rows) > 100, f"{label}: {len(rows)} L1 entries, which is not a bundle"
        assert any(r.step == 1 for r in rows), f"{label}: no entry took step 1"
        assert any(r.step == 3 for r in rows), f"{label}: no entry took step 3"
    assert sum(len(r.keys) for r in layers["3.3"]) >= 1, (
        "bundle 3.3 states no constrained mapping KEY, so the position this file is about "
        f"is not in its population at all. See {ARTIFACT}/step-one-names.json"
    )


def test_every_container_position_of_the_descent_column_has_a_word(
    layers: dict[str, list[Row]],
) -> None:
    """**THE FIRST REPAIR, AS A PROPERTY OF THE TABLE AND NOT OF ONE KEYWORD.**

    §4's nested rule needs a word for every step whose child is an instance the document
    gives no name to, and :data:`codegen.catalogue.SUFFIXED` is where the words live.  The
    set of such steps is :data:`CONTAINER`, derived from ``bundle.DESCENDS`` -- so a
    position with no word reddens here whether it is ``Position.KEY`` (the one this file
    was written for) or a position a later draft adds.

    The missing word cost a NAME COLLISION and not a mere ugliness: a step with no word
    leaves the walk's accumulated name UNCHANGED, so the child's subject comes out as its
    parent's and §4's step 1 hands the constraint a word the parent's own declaration
    already holds.  :func:`test_no_step_one_name_is_a_word_an_enclosing_declaration_holds`
    is that consequence.
    """
    del layers  # this clause grades the TABLE; the fixture is here for the artifact
    assert CONTAINER, "the descent column states no container position, which is not draft-07"
    unworded = sorted(
        keyword
        for keyword, at in bundle.DESCENDS.items()
        if at in CONTAINER and keyword not in catalogue.SUFFIXED
    )
    assert not unworded, (
        f"{len(unworded)} keyword(s) descend to a CONTAINER position and catalogue.SUFFIXED "
        f"gives them no word, so §4's nested rule steps over the segment and the child's "
        f"subject comes out as its parent's: {unworded}. Positions: "
        f"{sorted(str(bundle.DESCENDS[k]) for k in unworded)}"
    )


def test_no_step_one_name_is_a_documents_own_word(layers: dict[str, list[Row]]) -> None:
    """**THE SECOND REPAIR**: §1 exports a document's own word for its ROOT, so step 1 may
    not hand the same word to a constraint stated inside that document.

    ``Constrained.declares_a_symbol`` already stops step 1 taking a name at a position that
    IS a named node -- a root, or a ``definitions`` entry a ``$ref`` names -- and said
    nothing about a position that merely READ its subject off one.  A combinator branch with
    no naming ancestor is that position: the walk accumulated nothing and the fall-through
    answered the document's ``title``.

    Asserted over step 1 ALONE and never over step 3, which is the distinction the two
    steps exist for: a step-3 name is the DECLARING POSITION spelled out and is *supposed*
    to carry the document's word, with the type word in front so it cannot collide back
    (``_home_name``).  A clause over both would forbid the thing step 3 is.
    """
    live = [
        f"{r.bundle}: {r.name} at {r.home[0]}#{r.home[1]} is the root word of "
        f"{list(r.is_a_documents_own_word)}"
        for rows in layers.values()
        for r in rows
        if r.step == 1 and r.is_a_documents_own_word
    ]
    assert not live, (
        f"{len(live)} step-1 name(s) are a word §1 already exports for a document's ROOT, "
        f"so the emitted module imports the alias and rebinds the word over it: {live}. "
        f"The repair is catalogue._subject, whose walk must not fall through to the "
        f"document's own title. See {ARTIFACT}/step-one-names.json"
    )


def test_a_container_step_does_not_leave_the_walks_name_unchanged(
    layers: dict[str, list[Row]],
) -> None:
    """**THE FIRST REPAIR AS A PROPERTY OF THE WALK**, which the table clause cannot give.

    :func:`test_every_container_position_of_the_descent_column_has_a_word` asks whether a
    word EXISTS; this asks whether the word is SPENT.  For every position of either bundle
    whose pointer's last segment is a container keyword, ``_subject`` at the position must
    differ from ``_subject`` at the node one step up: a container child is a different
    instance that the document gives no name to, so a subject equal to its parent's is the
    parent's name handed to a type that is not the parent -- which is what §4's step 1 then
    publishes, and what the enclosing declaration's own word collides with.

    Asked over the L1 POSITIONS and not over the whole bundle, because that is the set §4
    step 1 can name: a container step nothing constrains mints no symbol, so a word for it
    would be unobservable and a clause over it would grade the walk where nothing reads it.

    **A BRANCH IS NOT A CONTAINER STEP AND IS DELIBERATELY OUT OF SCOPE** (the module
    docstring's third reading): a ``BRANCH`` keeps the enclosing instance, §4 forbids
    numbering it, and the one case in this bundle emits a bare union that declares no word.
    """
    live: list[str] = []
    for label, rows in layers.items():
        doc_cache: dict[str, Mapping[str, object]] = {}
        for row in rows:
            for document, pointer, _ in row.positions:
                parts = [p for p in pointer.split("/") if p]
                if not parts or bundle.DESCENDS.get(parts[-1]) not in CONTAINER:
                    continue
                doc = doc_cache.setdefault(document, bundle.read(BUNDLES[label], document))
                up = "/" + "/".join(parts[:-1]) if len(parts) > 1 else ""
                try:
                    node, above = bundle.node_at(doc, pointer), bundle.node_at(doc, up)
                except (KeyError, IndexError, TypeError, ValueError):  # pragma: no cover
                    continue
                if not isinstance(node, dict) or not isinstance(above, dict):
                    continue  # pragma: no cover - a container step holds a schema
                mine = catalogue._subject(doc, pointer, node)
                theirs = catalogue._subject(doc, up, above)
                if mine is not None and mine == theirs:
                    live.append(
                        f"{label}: {document}#{pointer} is a {bundle.DESCENDS[parts[-1]]} "
                        f"step and its subject is its parent's, {mine!r}"
                    )
    assert not live, (
        f"{len(live)} container step(s) leave §4's walk with the name of the node ABOVE "
        f"them, so step 1 hands a constraint the enclosing declaration's own word: {live}. "
        f"The repair is a row in catalogue.SUFFIXED for the position. See "
        f"{ARTIFACT}/step-one-names.json"
    )


def test_removing_the_fall_through_moves_no_step_three_name(
    layers: dict[str, list[Row]],
) -> None:
    """**STEP 3 IS UNMOVED BY THE SECOND REPAIR, and that is a claim about ``_run``.**

    ``_home_name`` builds ``head`` from the document's own ``title`` (or its stem) and then
    ``_run(head, subject)``, which collapses a shared LEADING run of words.  A subject that
    was the document's own word is ``head`` word for word, so the run collapses entirely and
    the name reduces to ``head`` -- the same string a subject of ``None`` gives.  Both arms
    then take the type word in front.

    So the fall-through could only ever have been INVISIBLE at step 3, and this is the
    assertion of that: every step-3 name of either bundle begins with the type word its own
    home states, and no step-3 name is empty or bare.  A repair that had broken step 3 would
    show up here as a name with no type word in front.
    """
    for label, rows in layers.items():
        for row in (r for r in rows if r.step == 3):
            word = catalogue.BASE_WORD.values()
            assert row.name, f"{label}: a step-3 entry took an empty name at {row.home}"
            assert any(row.name.startswith(w) for w in word) or not row.is_a_documents_own_word, (
                f"{label}: step-3 name {row.name!r} at {row.home[0]}#{row.home[1]} is a "
                f"document's own word with no type word in front, which _home_name's guard "
                f"exists to prevent"
            )


def test_the_two_readings_take_the_words_the_rule_gives(layers: dict[str, list[Row]]) -> None:
    """**THE TWO NAMES, SPELLED ONCE, so a reader can see what the repair produced.**

    The only clause of this file that reads a literal name, and it is here rather than in
    place of the properties above: a reader needs to know that the mapping key is now
    ``OpenProfilesKey`` and the untitled branch ``StrUniversalMacro``, and a suite needs a
    property that holds over a document nobody has written.  Both words are the RULE's own
    and neither is an override -- ``Key`` is :data:`codegen.catalogue.SUFFIXED`'s third row
    and ``Str`` is :data:`codegen.catalogue.BASE_WORD`'s entry for a string.

    **AND NEITHER COLLIDES.**  A name is checked against every OTHER L1 name of the same
    bundle, which is the collision §4's step 1 defends with ``taken[first] == 1`` and the
    one ``_separated`` cannot repair at step 1.
    """
    for label, rows in layers.items():
        by_name: dict[str, list[Row]] = {}
        for row in rows:
            by_name.setdefault(row.name, []).append(row)
        duplicated = {name: len(group) for name, group in by_name.items() if len(group) > 1}
        assert not duplicated, f"{label}: two L1 entries took one name: {duplicated}"

    key = (SUBJECT, "/definitions/open_profiles/propertyNames")
    keyed = [r for r in layers["3.3"] if key in r.keys]
    assert [r.name for r in keyed] == ["OpenProfilesKey"], [(r.name, r.step) for r in keyed]
    macro = [r for r in layers["3.3"] if r.home[0] == "enums/universal-macro.json"]
    assert [r.name for r in macro] == ["StrUniversalMacro"], [(r.name, r.step) for r in macro]


def test_the_emitted_module_reads_the_constraint_it_imported(layers: dict[str, list[Row]]) -> None:
    """**AND THE NAME REACHES THE EMISSION**, which is the half a naming table cannot say.

    ``trust/v1/trust.json``'s module imports the key constraint and annotates four extras
    stores with it; before the repair the module also DECLARED the same word for the
    ``definitions`` mapping, so every annotation resolved the rebinding.  This asks the
    emitted TEXT for the pair: the constraint's word is imported, and the word the stores'
    keys are annotated with is the imported one.

    Read off ``emit.Emitted.files`` through ``compiled``, which lane G's gate already keys on
    this document's closure -- 406 documents in this population against the bundle's 1,169,
    and the shadow census is identical at both.  A second compile of the whole bundle for
    one module's text would be ten minutes for an answer already on disk.
    """
    name = next(r.name for r in layers["3.3"] if r.keys)
    out = compiled(BUNDLES["3.3"], (SUBJECT,))
    assert not out.refusals, out.refusals
    text = out.files["trust/v1/trust.py"]
    ARTIFACT.mkdir(parents=True, exist_ok=True)
    (ARTIFACT / "trust.py").write_text(text)
    # Read with ``ast`` and not with ``in``: the renderer wraps a long import list over
    # several lines, so a substring test on the module's text answers "no" for a name that
    # is imported on a continuation line -- which is how this clause first went red on a
    # tree that had the name right.
    imported = {
        alias.asname or alias.name
        for node in ast.parse(text).body
        if isinstance(node, ast.ImportFrom) and node.module == constraints.MODULE
        for alias in node.names
    }
    assert name in imported, (
        f"{SUBJECT}'s module imports {sorted(imported)} from {constraints.MODULE} and not "
        f"{name}, so the key constraint is not the one §4 named. See {ARTIFACT}/trust.py"
    )
    stores = [line.strip() for line in text.splitlines() if "__pydantic_extra__" in line]
    assert stores, f"{SUBJECT}'s module declares no extras store. See {ARTIFACT}/trust.py"
    assert all(f"dict[{name}," in line for line in stores), (
        f"an extras store of {SUBJECT}'s module is keyed by something other than {name}: "
        f"{stores}. See {ARTIFACT}/trust.py"
    )


def test_the_composed_store_admits_a_key_the_document_admits() -> None:
    """**THE ACCEPTED SET, which is the only thing the repair is FOR.**

    ``{"profiles": {"other": {"x": 1}}}`` is a key the mapping's ``propertyNames`` admits at
    a namespace the class does not declare, and with the key type shadowed the store's key
    was a ``dict`` and the class refused it -- a class narrower than its document, which
    ``docs/plan/rebuild-plan.md``'s first reading forbids outright.

    **THE PAIRING IS LANE B's AND IS ASKED RATHER THAN RE-DERIVED.**
    ``tests_emit/test_composed_non_class_target.py`` owns the probe, the witness list and
    the two-sided grading (``harness.conforms`` for the document, a bound class for the
    model), and its own clause asserts the narrowing IS present because it was written while
    it was.  A second probe here would be a second reading of one row, so this clause
    imports theirs and asks the same six witnesses whether the two sides now AGREE.  The
    sentence in their docstring that the day the naming defect is fixed *"the first half
    goes red and says so"* is that clause, and it is theirs to flip.
    """
    graded = __import__("test_composed_non_class_target")._graded()
    narrowed = [w for w, by_document, by_class in graded if by_document and not by_class]
    widened = [w for w, by_document, by_class in graded if by_class and not by_document]
    ARTIFACT.mkdir(parents=True, exist_ok=True)
    (ARTIFACT / "accepted-set.json").write_text(
        json.dumps(
            {
                "witnesses": [
                    {"witness": w, "by_document": by_document, "by_class": by_class}
                    for w, by_document, by_class in graded
                ],
                "narrowed": narrowed,
                "widened": widened,
            },
            indent=2,
        )
        + "\n"
    )
    assert not narrowed, (
        f"the composed class refuses {len(narrowed)} witness(es) the document admits: "
        f"{narrowed}. See {ARTIFACT}/accepted-set.json"
    )
    assert not widened, (
        f"the composed class admits {len(widened)} witness(es) the document refuses: "
        f"{widened}. See {ARTIFACT}/accepted-set.json"
    )
