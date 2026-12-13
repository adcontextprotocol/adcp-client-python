"""A NON-EMPTY PATCH SET WITH NO EFFECT ON THE EMITTED TREE IS A DEFECT, and this is red for it.

``codegen/patch.py`` existed for nine days, carried five extractions and one addition, was
graded by two test files against the published bundle -- every entry names a defect and an
ask, every verdict is one the bundle's evidence supports, every addition fails the day the
keyword lands -- and **the emitter never saw any of it**:

::

    grep "patch.apply\\|patch.additions" codegen/*.py   ->  nothing

``codegen/__main__.py`` read ``schemas/cache/3.2`` raw, ``./check`` read it raw,
``tests/fresh.py`` read it raw.  The five documents ``patches/8525`` extracts were absent
from every bundle any run opened, so no emitted class ever moved, and
``AAODirectoryAgentPublishersInverseLookupResponsePublisherEntryPublisherDomain`` -- the
71-character per-position name the extraction exists to retire -- was still in
``adcp.types.constraints``.  Every check that could have caught that asked the MANIFEST a
question about the BUNDLE, and the manifest answered correctly each time.

**SO THIS FILE ASKS THE TREE.**  The claim is one sentence: *the tree a run emits from the
patched bundle is not the tree it emits from the published one, and each patch set of
:data:`codegen.patch.BUILD` accounts for part of the difference.*  Both halves are needed --
the first catches a patch set that is not applied at all, and the second catches a patch set
that is applied and does nothing, which is the same defect wearing a wiring.

**TWO COMPILES AND NOT THREE PER SET.**  The attribution does not need a compile per patch
set, because each KIND of entry names the symbol it is responsible for: an extraction names a
new DOCUMENT, so the patched tree holds a module for it and the published tree cannot; an
addition names a NODE, so the class at that provenance is spelled from the keyword the
addition adds.  Asking the entries is what makes the attribution per-set without paying
``len(BUILD)`` compiles of 100 s each.

**A SYMBOL IS RESOLVED BY ``__adcp_schema__`` AND NEVER BY ``__all__[0]``**: ``__all__`` is
sorted, so index 0 is the root for only 1,023 of the 1,054 modules, and that error has
produced 31 phantom failures twice in this project.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import fresh
from compiled import compiled

from codegen import bundle, catalogue, emit, harness, patch
from nodeset import claimed


def _examples_at(at: Path, document: str) -> dict[str, tuple[Any, ...]]:
    """Every SCHEMA POSITION of ``document`` that states ``examples``, and the instances.

    ``bundle.nodes_at`` and never a naive walk, for the reason ``CLAUDE.md`` records as a
    measured wrong answer: a walk that descends into ``examples`` reads the EXAMPLE DATA as
    schema, and an example whose data happens to carry an ``examples`` key would be
    reported as a second site.  The descent column never enters an annotation, so the
    positions here are the positions a schema reader sees.

    The instances are UNWRAPPED exactly as ``harness._bases`` unwraps them -- the bundle
    spells ``examples`` two ways and 68 of 112 files wrap the instance in
    ``{description, data}`` -- because what the arm below asks about is the payload the
    harness would place, not the annotation's packaging.
    """
    out: dict[str, tuple[Any, ...]] = {}
    for pointer, node, _ in bundle.nodes_at(bundle.read(at, document)):
        stated = node.get("examples")
        if not isinstance(stated, list) or not stated:
            continue
        out[pointer] = tuple(
            one["data"]
            if isinstance(one, dict) and set(one) >= {"description", "data"}
            else one
            for one in stated
        )
    return out


def _offered_by_the_harness(node: dict) -> list[Any]:
    """What ``harness._bases`` offers as a base at ``node``, read off the function itself.

    **THE CONNECTEDNESS HALF OF THE ``examples`` ARM, and it is why that arm is not a
    reading of the document alone.**  An examples-only patch set's effect is that the
    witness builder reaches an instance it could not construct, so the evidence has to name
    the CONSUMER: ``_bases`` is where a document's own ``examples`` become candidate bases
    (``d7541ba07``), and asking it is what makes a renamed or re-conventioned reader loud
    here instead of silently turning a live patch set inert again.

    ``path=()`` is what makes the other arguments unreachable: the generator yields the
    borrowed instances, then the node's ``examples``, and then RETURNS before it touches
    the custom formats, the memo or the draws -- so the placeholders below are not a
    fixture standing in for a real call, they are arguments this call does not have.
    """
    return [
        base
        for base in harness._bases(node, (), (), {}, [], None)  # type: ignore[arg-type]
        if base is not None
    ]

#: The bundle a RUN reads: the published one with every patch set of ``patch.BUILD`` applied.
PATCHED = fresh.BUNDLE
#: The bundle the patch sets are written against, and the one :data:`PATCHED` is
#: ``patch.BUILD`` applied to.  **``fresh.PUBLISHED`` and not a pin of its own**: this module
#: applies every set of the BUILD to it, and four of them REPLACE a document whose
#: ``AUTHORED_AGAINST`` digest is 3.3's, so a 3.2 pin here does not grade a stale bundle --
#: it dies inside ``patch.replacements`` before any clause runs.  The pin moved with the
#: build (``fresh.BUNDLE`` is already 3.3 one line above, which is how the two came apart).
PUBLISHED = fresh.PUBLISHED


def _classes(files: dict[str, str]) -> dict[tuple[str, str], set[str]]:
    """``(document, pointer) -> the class names the tree declares there``, by PROVENANCE."""
    out: dict[tuple[str, str], set[str]] = {}
    for path in sorted(files):
        for node in ast.walk(ast.parse(files[path])):
            if not isinstance(node, ast.ClassDef):
                continue
            for statement in node.body:
                if (
                    isinstance(statement, ast.AnnAssign)
                    and isinstance(statement.target, ast.Name)
                    and statement.target.id == "__adcp_schema__"
                    and isinstance(statement.value, ast.Call)
                ):
                    named = {
                        kw.arg: ast.literal_eval(kw.value) for kw in statement.value.keywords
                    }
                    at = (str(named["document"]), str(named["pointer"]).lstrip("#"))
                    out.setdefault(at, set()).add(node.name)
    return out


def test_the_patched_tree_is_not_the_published_one() -> None:
    """The whole build's claim: applying the patch sets CHANGES the tree a consumer installs.

    Stated over the module text and not over a count, because the figure a reader needs is
    WHICH modules moved -- the message names them -- and because a count over two trees is
    the census equality ``tests/test_every_check_names_its_set.py`` rules out.

    The two compiles are the two bundles over each bundle's OWN portable set: the patched one
    holds five documents the published one does not, so a shared population would ask the
    published compile for a document it cannot read.
    """
    patched = compiled(PATCHED, claimed("the patched bundle's documents", sorted(bundle.portable(PATCHED))))
    published = compiled(PUBLISHED, claimed("the published bundle's documents", sorted(bundle.portable(PUBLISHED))))
    moved = sorted(
        path
        for path in set(patched.files) | set(published.files)
        if patched.files.get(path) != published.files.get(path)
    )
    assert moved != [], (
        "the patch sets of patch.BUILD change no module of the emitted tree: either they are "
        "not in the compile path (codegen.patch.for_build) or they have no effect, and the "
        "two are the same defect"
    )


def test_every_patch_set_of_the_build_accounts_for_part_of_the_difference() -> None:
    """Per SET, so a set that is applied and does nothing cannot hide behind one that works.

    An EXTRACTION's evidence is its document: the patched tree writes a module for it and the
    published tree has no such document to write one from.

    **An ADDITION's evidence is the class at its ENTRY's HOME and not at its own pointer**,
    and that correction is what the first run of this check measured.  A ``title`` names the
    catalogue ENTRY the node belongs to, and the entry is DECLARED at its home -- which §3a's
    home rule may put in another document entirely.  The one addition this repository carries
    titles ``brand.json#/definitions/data_subject_contestation``, whose entry is homed at
    ``core/brand-ref.json#/properties/data_subject_contestation``, so the class that moved is
    ``ObjUrlEmailLanguages`` -> ``DataSubjectContestation`` over there and nothing at all
    moved at the pointer the row names.  A check that looked only at the row's own pointer
    would call a working override inert.

    **An addition that is not a ``title`` has no claim here and says so**, rather than being
    silently skipped: ``patch.additions`` already refuses anything that is not an annotation,
    and of the annotations only a name reaches a symbol.  The assertion is then the one this
    file can honestly make -- that the patched bundle STATES it where the published one does
    not -- and the set still has to account for itself through some other entry.

    **A REPLACEMENT's evidence is the CLASSES AT THE POINTERS ITS TEXT MOVES, and this clause
    had to grow a third arm to see one.**  ``patches/9267`` transposes 21 properties from
    ``media-buy/get-reporting-status-response.json#/properties/<key>`` to
    ``#/oneOf/0/properties/<key>``, and a transposition adds no document and titles no node --
    so the two arms above found nothing and reported a working set as INERT.  That is this
    file's own failure mode arriving from the other side: the gate exists to catch a set with
    no effect, and a gate blind to a KIND reports every set of that kind as having none.

    What the arm asks is the question the kind makes available: the patched bundle's own text
    differs from the published one (the file is replaced, so that is the floor), and the
    emitted tree DECLARES a class at a position the published tree declares none at.  For
    this set that is three pointers under ``#/oneOf/0``, which is exactly the transposition
    showing up in the artifact a consumer imports.

    **AND A REPLACEMENT CAN LAND ENTIRELY IN THE HARNESS EVIDENCE, which is the THIRD arm
    the replacement kind needed** (``adcp-client-python-712p``, 2026-12-06).
    ``patches/reliability-evidence-example`` adds ``examples`` and nothing else, so it
    changes no class position AND no field annotation -- ``examples`` is an annotation
    draft-07 gives no assertion behaviour, which is what makes the set
    acceptance-preserving and what makes both arms above empty by construction.  The arm's
    three claims and the reason it does not run the harness are stated at the clause.
    """
    sets = claimed("the patch sets the build applies", [Path(name) for name in patch.BUILD])
    patched = compiled(PATCHED, sorted(bundle.portable(PATCHED)))
    published = compiled(PUBLISHED, sorted(bundle.portable(PUBLISHED)))
    packages = bundle.package_roots(PATCHED)
    here = _classes(patched.files)
    there = _classes(published.files)
    #: position -> the position its catalogue entry is DECLARED at, over the patched bundle.
    #: Read off ``collect_shapes``' own parts and never re-derived (§3a: "a derived reading of
    #: the bundle is an argument, not something a callee recomputes").
    homed: dict[tuple[str, str], tuple[str, str]] = {}
    for entry in catalogue.collect_shapes(
        catalogue.Admitted(PATCHED), "L2", emit.standing_order(PATCHED)
    ).entries.values():
        for position in entry.positions:
            homed[position.document, position.pointer] = (entry.at.document, entry.at.pointer)
    for patch_set in sets:
        evidence: list[str] = []
        # **THE BASE IS THE BUNDLE AS IT STANDS WHEN THIS SET APPLIES, and reading every set
        # against the raw publication is what reddened this clause on the 3.3 pin.**  A set of
        # ``BUILD`` is authored against the publication PLUS the sets before it -- each
        # manifest's own ``measured`` block says so, because ``patches/8525`` is what creates
        # the ``core/domain-name.json`` the later sets reference.  Read against the raw
        # publication, ``patches/standard-string-types``' replacement of
        # ``trust/v1/trust.json`` carries a digest for a text that bundle does not
        # publish, and ``patch._authored_against`` refuses it -- the obligation working,
        # over the wrong base.
        base = patch.for_build(PUBLISHED, patch.BUILD[: patch.BUILD.index(str(patch_set))])
        for held in patch.load(patch_set, base):
            # ``module_file`` answers the module's path WITHOUT a suffix (it is also the
            # import path), and ``Emitted.files`` is keyed by the file -- so the suffix is
            # added here rather than the two readings being allowed to differ silently.
            module = f"{emit.module_file(held.document, packages)}.py"
            if module in patched.files and module not in published.files:
                evidence.append(f"{module} (extracted {held.document})")
        for grows in patch.additions(patch_set, base):
            at = homed.get((grows.document, grows.pointer), (grows.document, grows.pointer))
            if grows.keyword == "title" and here.get(at) != there.get(at):
                evidence.append(
                    f"{at[0]}#{at[1] or '/'} declares "
                    f"{sorted(here.get(at, ()))} and declared {sorted(there.get(at, ()))}"
                )
            elif grows.keyword != "title":
                node = bundle.node_at(bundle.read(PATCHED, grows.document), grows.pointer)
                # NOT ``published``, which is the compiled PUBLISHED tree two scopes up and
                # was shadowed here on the first draft of this arm -- the loop above then
                # read ``.files`` off a schema node.
                was = bundle.node_at(bundle.read(base, grows.document), grows.pointer)
                # **AN APPENDING ENTRY IS NOT GRADED BY EQUALITY, and this clause was**
                # (measured: 1 of ``patches/ejmg``'s non-title additions,
                # ``media-buy/sync-catalogs-response.json#/oneOf/1``, with and without
                # ``patches/9267`` in the table, so the defect is this assertion's and not a
                # set's).  ``codegen.patch.APPENDABLE`` exists because ejmg APPENDS a
                # conjunct to an existing ``allOf``: the patched node's list is the published
                # list PLUS the entry's, so ``node[kw] == value`` can only hold where the
                # published node stated the keyword nowhere.  What is asked instead is the
                # thing the kind claims -- every conjunct the entry carries is now stated
                # there -- which is the same reading ``patch.appends`` gates the entry on.
                if patch.appends(was, grows.keyword, grows.value):
                    assert isinstance(grows.value, list)
                    held = node.get(grows.keyword)
                    assert isinstance(held, list), (grows.document, grows.pointer)
                    assert all(conjunct in held for conjunct in grows.value), (
                        grows.document,
                        grows.pointer,
                    )
                else:
                    assert node.get(grows.keyword) == grows.value, (
                        grows.document,
                        grows.pointer,
                    )
        for swap in patch.replacements(patch_set, base):
            # The text differing is the FLOOR and not the evidence: ``patch.replacements``
            # already refuses an entry whose published document is identical to the patch
            # set's copy, so this would be unreachable rather than informative.  What is
            # asked is the EMITTED consequence -- a class declared at a position the
            # published tree declares none at, which is where a transposed property's own
            # node lands.
            assert bundle.read(PATCHED, swap.document) != bundle.read(PUBLISHED, swap.document)
            moved = sorted(
                at for at in here if at[0] == swap.document and at not in there
            )
            if moved:
                evidence.append(
                    f"{swap.document} replaced, and the tree now declares a class at "
                    f"{len(moved)} position(s) it did not: "
                    + ", ".join(f"{d}#{p or '/'}" for d, p in moved[:3])
                )
            else:
                # **A REPLACEMENT CAN LAND ENTIRELY INSIDE A FIELD'S ANNOTATION, and a gate
                # blind to that reports a live set as inert** -- which is this arm, measured.
                # ``patches/9354`` states ``core/app-item.json``'s ``deep_link_url`` choice as
                # a two-branch ``oneOf``; both branches are scalar strings, so no class is
                # declared at a new position and the ``moved`` reading above is empty.  The
                # effect is real and is the whole point of the set: the field's annotation
                # goes from one carrier to a union of two, which is what removed a live
                # narrowing (``acmegames://level/5``, refused before it).
                #
                # The module's TEXT is the comparand because that is what a consumer imports
                # and what ``emit.write`` writes; a position-level reading cannot see inside a
                # field.  It is asked only where the position reading found nothing, so the
                # sets that move a class still report the stronger evidence.
                module = f"{emit.module_file(swap.document, packages)}.py"
                if patched.files.get(module) != published.files.get(module):
                    evidence.append(
                        f"{swap.document} replaced, and {module}'s text differs from the "
                        "published tree's -- the effect is inside a field's annotation "
                        "rather than at a class position"
                    )
                else:
                    # **AN EXAMPLES-ONLY PATCH SET HAS ITS EFFECT IN THE HARNESS EVIDENCE
                    # AND NOWHERE IN THE TREE, and a gate blind to that reports a live set
                    # as inert** -- which is this arm, measured, and the third time this
                    # clause has grown one for a KIND it could not see.
                    #
                    # ``patches/reliability-evidence-example`` adds ``examples`` to
                    # ``core/reporting-reliability-statistics.json`` and nothing else.
                    # ``examples`` is an ANNOTATION: draft-07 assigns it no assertion
                    # behaviour, so the accepted set cannot move (``survey
                    # patch_acceptance``: 0 of 354 verdicts change), and the emitter writes
                    # it into no class position and no field annotation -- so the two arms
                    # above are empty BY CONSTRUCTION and must stay that way.  Contorting
                    # the patch into producing a tree change it has no business producing
                    # would be inventing an effect to satisfy a gate.
                    #
                    # The effect is real and is the whole point of the set: ``harness._bases``
                    # offers a document's own ``examples`` as candidate witness bases
                    # (``d7541ba07``), which is how a location reachable only through a
                    # combination the generator cannot solve gets a conformant payload.
                    # Measured: this set took the harness from 2 ``fail:unproved_widening``
                    # cells to 0, at ``core/reporting-reliability-statistics.json#`` and
                    # ``#/properties/evidence``.
                    #
                    # **WHAT THE ARM ASKS IS THE QUESTION THE KIND MAKES AVAILABLE HERE**,
                    # and it is three claims rather than "the text differs":
                    #
                    # 1. the patched document states ``examples`` at a position the
                    #    published one does not -- the set's own act;
                    # 2. every instance it states there is one the PATCHED NODE ADMITS, so
                    #    it is a usable base and not decoration.  An example the node
                    #    refuses is this set failing at its own job, and it is the failure
                    #    mode the first draft of the patch actually had: its hand-written
                    #    instance was refused by a second conditional;
                    # 3. ``harness._bases`` OFFERS it, which is the consumer naming itself.
                    #    Without this the arm would be a reading of the document alone and
                    #    would stay green through a reader that stopped reading ``examples``
                    #    -- the exact shape of the defect this whole file exists for.
                    #
                    # Running the harness is NOT the arm: ``./verify`` grades 2,689 pairs
                    # and is the instrument that owns the 2 -> 0, so asking it here would be
                    # a second reading of that figure at a hundredfold the cost.
                    showed = _examples_at(PATCHED, swap.document)
                    before = _examples_at(PUBLISHED, swap.document)
                    stated = {
                        pointer: instances
                        for pointer, instances in showed.items()
                        if instances != before.get(pointer)
                    }
                    for pointer, instances in sorted(stated.items()):
                        node = bundle.node_at(bundle.read(PATCHED, swap.document), pointer)
                        assert isinstance(node, dict), (swap.document, pointer)
                        refused = [
                            one
                            for one in instances
                            if harness.conforms(node, one) is False
                        ]
                        assert refused == [], {
                            "pair": f"{swap.document}#{pointer or '/'}",
                            "the patched node REFUSES an example it states": refused,
                            "so it is not a witness base": "claim 2 of the examples arm",
                        }
                        offered = _offered_by_the_harness(node)
                        unreached = [one for one in instances if one not in offered]
                        assert unreached == [], {
                            "pair": f"{swap.document}#{pointer or '/'}",
                            "harness._bases offers": offered,
                            "and does not offer": unreached,
                            "so the examples reach no witness": "claim 3 of the examples arm",
                        }
                    if stated:
                        evidence.append(
                            f"{swap.document} replaced, and the patched document states "
                            f"examples at {len(stated)} position(s) the published one does "
                            "not, every one of them admitted by its own node and offered by "
                            "harness._bases: "
                            + ", ".join(
                                f"{swap.document}#{p or '/'} ({len(v)})"
                                for p, v in sorted(stated.items())
                            )
                            + " -- the effect is in the HARNESS EVIDENCE rather than in the "
                            "emitted tree"
                        )
        assert evidence != [], (
            f"{patch_set} is applied and changes nothing in the emitted tree: no document it "
            f"extracts became a module, no node it titles moved a class name, no document it "
            f"replaces moved a class position or a field's annotation, and no document it "
            f"replaces states an examples the harness reaches. A patch set with no effect is "
            f"the defect this file exists for, whether it is unwired or inert"
        )
