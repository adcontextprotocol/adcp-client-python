"""§4's last branch candidates become reachable where the UNION bound its own word.

**THE PREDICATE THIS FILE GRADES, and it is one sentence**:
:data:`THE_BRANCH_NEEDS_A_WORD_OF_ITS_OWN`. ``names.Branch.index`` is set exactly where the
union's own derived name is **not available** to the branch, and
``union.the_unions_own_name_is_bound`` is the reading. The field's own docstring states the
invariant the other way round -- *"the fact that the branch is a class needing a name of its
own at all"* -- and that is FALSE as a test for an untitled ``enum`` branch of a nested
union: such a branch **is** a class (``class RoleString(StrEnum)``) and it must still take
the union's word where nothing else has.

**WHAT WAS WRONG WITH THE FLAG WAS ITS VALUE AND NOT ITS NAME.** ``the_union_is_named`` is
a precondition with THREE producers and ``lower.union`` valued it from one:

================================================  ==================================  ========
what binds a name at the union's own pointer      the reader                           before
================================================  ==================================  ========
``one_value_set``'s merged enumeration            ``union.lower``                      stated
a document ROOT's ``Annotated`` alias             ``compiler.declare_alias``           MISSED
a pointer a ``$ref`` NAMES                        ``compiler.lower_node``'s            MISSED
                                                  ``pointer in mod.named`` arm
================================================  ==================================  ========

So a union that bound its word either of the other two ways reported the COLLISION where the
defect was a candidate nothing could reach. Measured on the patched 3.3 bundle at
``88aa5de64``:

* ``trust/v1/trust.json`` refused as a VERDICT at ``/definitions/role`` -- *"two nodes in
  this document derive the class name 'TrustJsonRole'"* -- and
  ``trust/v1/trust-acknowledgements.json`` chained behind it. **2 of the base's 4 refusals.**
  ``#/definitions/role`` is a pointer a ``$ref`` names, so the annotation alias
  ``compiler.lower_node`` binds there is as much a name taken as an enumeration is.
**AND THE ROOT IS NOT A THIRD PRODUCER, WHICH A MEASUREMENT SETTLED AGAINST THE ARGUMENT.**
``union._alias``' own KNOWN CEILING paragraph described this defect at a ROOT, named
``core/geo-place-system.json`` and ``core/geo-place-type.json``, and deferred them for *"a
D3 rule for naming an untitled enum branch"*. Both EMIT today and this row is not why:
``lower.enum.resolves_no_name`` makes an untitled branch of a ROOT union a ``Literal`` of
its members, so the branch declares nothing and there is no second name to collide with the
root's. So a ROOT disjunct would be TRUE and would have a population of zero, and the
predicate does not carry one. :func:`test_a_root_union_of_annotations_declares_no_branch`
is that measurement, kept here because an arm with no population and a stale sentence behind
it is how a later row comes to delete a reachable one.

**IT IS NOT A REGRESSION AND NOTHING IS BEING REPAIRED BACK TO A WORKING STATE.**
``trust/v1/trust.json`` is ``x-added-in: 3.3.0`` and bundle 3.2 does not hold it, so 3.3 is
simply the first bundle to put an untitled enum branch under a union that binds its own word
as an ALIAS. The two ``geo-place`` documents are 3.2's and have never emitted.

**WHY THE PREDICATE IS NOT "THE BRANCH IS A CLASS", which is the reading that looks right.**
``names.assign`` ranges over ``mod.declarations``, so a branch lowering to an ANNOTATION has
no chain in the collision set at all and an index on it is inert -- the index is
consequential exactly where the branch DECLARES, which is why the two framings agree on
every position that can move. Read as a rule about the branch's KIND it renames the class
branches whose union's name is FREE, and ``names.branch_candidates`` carries that
measurement against ungating candidates 5 to 7: ``FailureKind`` became ``FailureKindString``,
``Language`` became ``LanguageSupportedSupportedLanguages``, and nine more good names were
replaced by their own members. Those eleven are class branches of unions nothing else names,
so the fallback IS available to them and taking it is correct.
:func:`test_a_union_nothing_names_keeps_its_own_word_for_its_branch` is that clause.

**THE BLAST RADIUS IS BOUNDED BY ARGUMENT AND MEASURED EITHER WAY.** Candidates 5 to 7 enter
``names.candidate_names`` as FALLS, so a branch whose chain collides with nothing cannot
reach them; and a union that BOUND its own word is a position where the branch's fallback
collides by construction. So only the positions that refuse today can move -- which the
bundle-wide diff recorded in the commit body confirms.

Writes ``test-results/branch-named-for-itself/``.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import Any

import fresh

from codegen import compiler, keywords
from codegen.lower import union as lower_union
from codegen.schema import parse as schema_parse

#: Where this file's artifacts go. Never a scratch directory: a figure with no artifact is
#: not a measurement (``CLAUDE.md``).
OUT = Path("test-results/branch-named-for-itself")

#: **THE RULE, in the plan's own terms**, so the sentence the code states and the sentence
#: this file reports against are one string.
THE_BRANCH_NEEDS_A_WORD_OF_ITS_OWN = (
    "a branch takes the union's own derived name where no candidate of its own answers, so "
    "that fallback needs the name to be FREE; where the union BINDS its word at its own "
    "pointer the branch needs a word of its own, and section 4's candidates 5 to 7 -- its "
    "description, its properties keys, its type word -- are the words it has.  The question "
    "is the NAME's availability and never the branch's kind: names.assign ranges over the "
    "module's DECLARATIONS, so an index on a branch that lowers to an annotation is inert"
)

#: **The second bundle, PATCHED, taken from the one declaration of it** (``fresh.SECOND``,
#: ``adcp-client-python-lzzj.11``). This file's population is 3.3's: bundle 3.2 does not hold
#: ``trust/v1/trust.json`` at all, and holds the two ``geo-place`` documents this repair also
#: clears.
#: **THE PIN MOVE SWAPPED ``PUBLISHED`` AND ``SECOND``, so a name that meant 3.3 now means
#: 3.2.**  This map was written when ``fresh.BUNDLE`` was the patched 3.2 and
#: ``fresh.SECOND`` was the 3.3 path; after the swap ``fresh.BUNDLE`` IS the patched 3.3 and
#: ``fresh.SECOND`` is 3.2, so the two labels were pointing at each other's bundles and every
#: population assertion read the wrong one.  ``SECOND`` names a ROLE -- "the other bundle the
#: goal is verified against" -- and never a version, which is exactly why a module must label
#: by VERSION and derive each from the role it wants.
# `SECOND_PATCHED` and not `for_build(SECOND)`: the latter asks for the whole `BUILD`,
# and a whole-file replacement cannot cross bundles -- `codegen/patch.py:975` refuses it
# by digest, at MODULE scope, so this file used to collect nothing.
BUNDLE = fresh.SECOND_PATCHED  # the patched 3.2
THREE_THREE = fresh.BUNDLE  # the patched 3.3, which fresh.PUBLISHED now names

#: The document whose refusal this row closes, and the one that chained behind it.
TRUST = "trust/v1/trust.json"

#: **The three positions of ``trust/v1/trust.json`` and the word §4 derives for each.**
#: Candidate 7 -- *"the branch's own ``type``, where that is a single JSON type name"* -- is
#: what answers, exactly as it answers for the precedent
#: ``media-buy/get-products-request.json#/properties/fields/items/anyOf/1``
#: (``...FieldsItemString``), which is the IDENTICAL structure at a position where the index
#: was already recorded.
#:
#: **THE WORD IS THE DOCUMENT'S OWN** and §4 forbids minting one no document states: each
#: branch declares ``{"type": "string", "enum": [...]}``, and ``String`` is that ``type``.
#: None of the three branches states a ``title``, a ``const``, a ``required`` set or a
#: ``description`` of its own -- the ``description`` sits on the PARENT ``definitions`` entry,
#: which is why candidate 5 answers nothing here and candidate 7 does.
#: **THE THREE NAMES AS THE BUILD EMITS THEM, and the build applies no title patch here.**
#:
#: This lane's repair is what makes ``trust/v1/trust.json`` emit AT ALL: the predicate that
#: decides whether a union's own derived word is free now reads both producers, so an untitled
#: enum branch of a nested union gets an index, §4's candidate 7 reaches it, and it names
#: itself.  Without any patch the three words are ``RoleString``, ``ScopeString`` and
#: ``GrantSourceString`` -- candidate 7, each branch's own ``"type": "string"``.
#:
#: **AND THE PATCH IS GONE, SO THESE ARE THE THREE ``*String`` WORDS -- the sentence below
#: is this map's own prediction, collected.**  ``patches/trust-untitled-enum-branches`` titled
#: the three branches ``AdCPAgentType``, ``AdCPScope`` and ``AdCPGrantSource``; ``e8f1c0980``
#: (2026-12-10) DELETED the set, and ``codegen/patch.py``'s ``BUILD`` carries the reason in
#: place of the entry: *"its ask cannot be satisfied by a title"* -- each node is a SCALAR
#: branch of an ``anyOf``, D2 gives the root a module-level ``Annotated`` alias, and no branch
#: class is declared for a title to name.  The set applied cleanly and changed nothing in the
#: emitted tree.
#:
#: **SO THE PREDICATE AND THE PATCH ARE GRADED APART, deliberately.**  The probe clauses above
#: compile a bundle with NO patch and assert the document emits anyway, which is the repair;
#: this clause asserts the words the shipped build produces, which is the repair alone now
#: that the patch is deleted.  Re-pinned 2026-12-13 -- SUBJECT-GONE-COUNT-STALE, the three
#: titles with the set that stated them -- after the module collected again at ``8e3c76b2d``.
THE_THREE = {
    "/definitions/role/anyOf/1": "RoleString",
    "/definitions/scope/anyOf/2": "ScopeString",
    "/definitions/grant_source/anyOf/1": "GrantSourceString",
}


def _cells():  # type: ignore[no-untyped-def]
    """``tests_emit.cells``, imported inside a function for ``survey/probe_emission``'s
    reason: importing it mounts a cached tree, and a module that does so at import charges
    every collection for it.
    """
    from tests_emit import cells

    return cells


def _union_node(declaration: dict[str, Any], pointer: str, position: Any) -> Any:
    """One union declaration as the node the walk builds for it, at a stated position."""
    return schema_parse.parse(
        declaration,
        pointer=pointer,
        position=position,
        source=schema_parse.Source(document="probe.json"),
    )


def test_the_predicate_reads_the_names_availability_and_not_the_branchs_kind() -> None:
    """``union.the_unions_own_name_is_bound`` over its three producers, asked directly.

    The two disjuncts are the two conditions ``compiler.lower_node`` and ``union._alias``
    already bind on, so this grades that they are READ here rather than re-derived: a ROOT,
    because §4's D2 gives a document root a class or an alias at its own pointer, and
    ``pointer in mod.named``, because §2 makes a fragment reference resolve to a symbol the
    target module declares.

    ``mod.named`` is a function of the BUNDLE (``bundle.named_nodes``) and not of the run's
    document set, which is why the answer cannot vary with which other documents an
    emission happened to name -- asserted below by asking the SAME node at the SAME pointer
    with the set empty and with it holding that pointer.
    """
    declaration = {"anyOf": [{"$ref": "#/definitions/t"}, {"type": "string", "enum": ["a"]}]}

    at_a_def = _union_node(declaration, "/definitions/role", keywords.Position.DEF)
    # Nothing names the pointer: the union binds no word, so the fallback is available.
    assert not lower_union.the_unions_own_name_is_bound(
        at_a_def, compiler.Module(document="probe.json")
    ), THE_BRANCH_NEEDS_A_WORD_OF_ITS_OWN
    # A ``$ref`` names it, so ``compiler.lower_node`` binds an alias there and the branch
    # cannot have that word.
    assert lower_union.the_unions_own_name_is_bound(
        at_a_def,
        compiler.Module(document="probe.json", named=frozenset({"/definitions/role"})),
    ), THE_BRANCH_NEEDS_A_WORD_OF_ITS_OWN

    # **A ROOT ANSWERS FALSE AND THAT IS THE DECISION, not an oversight.**  ``union._alias``
    # does bind the root's own word at the root's own pointer, so the sentence is true there
    # -- and the root pointer is never in ``mod.named`` (``bundle.named_nodes``: "0 naming a
    # document root"), so this predicate says no.  The population of the disjunct it would
    # need is ZERO, which
    # :func:`test_a_root_union_of_annotations_declares_no_branch` measures.
    at_a_root = _union_node(declaration, "", keywords.Position.ROOT)
    assert not lower_union.the_unions_own_name_is_bound(
        at_a_root, compiler.Module(document="probe.json")
    ), THE_BRANCH_NEEDS_A_WORD_OF_ITS_OWN

    # An INLINE nested position binds nothing: the ``A | B`` is spelled in the enclosing
    # field's annotation and no module-level name is taken, so the branch keeps the union's
    # own derived word. This is the disjunct that protects the eleven names.
    inline = _union_node(declaration, "/properties/goal", keywords.Position.PROP)
    assert not lower_union.the_unions_own_name_is_bound(
        inline, compiler.Module(document="probe.json")
    ), THE_BRANCH_NEEDS_A_WORD_OF_ITS_OWN


@functools.cache
def _at_a_named_pointer() -> tuple[Any, Any, Any]:
    """The bisection, compiled: the shape untitled, the shape with the BRANCH titled, and
    the shape with the PARENT ENTRY titled.

    One compile of each, cached, because the third is the variant that names the cause and a
    file asserting on two of the three would read as an observation.
    """
    token = {"type": "string", "pattern": "^[a-z0-9-]+:[a-z0-9_.-]+$"}
    members = ["adcp:brand", "adcp:rights"]

    def _probe(role: dict[str, Any]) -> dict[str, Any]:
        return {
            "title": "Probe",
            "type": "object",
            "definitions": {"namespaced_token": token, "role": role},
            "properties": {"roles": {"type": "array", "items": {"$ref": "#/definitions/role"}}},
        }

    def _role(branch: dict[str, Any], **entry: Any) -> dict[str, Any]:
        return {
            **entry,
            "anyOf": [{"$ref": "#/definitions/namespaced_token"}, branch],
        }

    enum_branch = {"type": "string", "enum": members}
    untitled, _ = _cells().compile_probe(_probe(_role(enum_branch)))
    branch_titled, _ = _cells().compile_probe(_probe(_role({"title": "Adcp Role", **enum_branch})))
    entry_titled, _ = _cells().compile_probe(_probe(_role(enum_branch, title="Entry Titled")))
    return untitled, branch_titled, entry_titled


def test_an_untitled_enum_branch_at_a_named_pointer_is_named_from_its_own_type() -> None:
    """The defect's own probe EMITS, and the two positions get two words.

    ``tests_emit/test_composed_non_class_target.py``'s
    ``test_an_untitled_enum_branch_of_a_nested_union_collides`` pins the OPPOSITE of this
    clause, deliberately: it was written to bisect this refusal to §4's naming and to say it
    was not that row's. It is the gate that has to move when this one lands, and it is in
    another lane's file.

    The two symbols are asserted DISTINCT off ``Emitted.declared`` -- pointer -> symbol, the
    run's own provenance record -- and not read out of the module text, because what the
    refusal was about is two POINTERS deriving one name.
    """
    untitled, _, _ = _at_a_named_pointer()
    assert not untitled.refusals, untitled.refusals

    declared = untitled.declared["core/probe.json"]
    entry, branch = declared["/definitions/role"], declared["/definitions/role/anyOf/1"]
    assert entry != branch, (
        f"the entry and its branch both derive {entry!r}, which is the collision this row "
        f"closes: {THE_BRANCH_NEEDS_A_WORD_OF_ITS_OWN}"
    )
    # §4's candidate 7, which is the last fact of this branch's declaration: its own
    # ``type``. The precedent is ``...FieldsItemString`` at the identical structure.
    assert branch.endswith("String"), (
        f"the branch is named {branch!r} and the only fact its declaration states beside "
        "the members is type: string, so candidate 7 is what must answer"
    )
    # **THE ENTRY KEEPS ITS SHORT NAME AND THE BRANCH TAKES A SHORT ONE TOO**, which is §4's
    # own collision rule and not a shortfall: "a position whose short name collides with
    # nothing keeps it" (``names.COLLISION``), and a ``definitions`` entry takes no
    # ``<Root>`` prefix up front. So this probe spells ``Role`` and ``String`` where the real
    # document spells ``Role`` and ``RoleString`` -- there the word is shared by THREE
    # branches and all three lengthen. Pinned at both lengths deliberately: it is the one
    # place the two axes §4 walks are visible in one file.
    assert (entry, branch) == ("Role", "String"), declared


def test_titling_the_parent_entry_cannot_separate_the_two_names() -> None:
    """Why the repair is not "patch the parent", which is the variant that names the cause.

    A title on the BRANCH clears the refusal, because the branch then answers candidate 1
    and never reaches for the union's word. A title on the PARENT ENTRY does not, and the
    reason is sharper than "both names move together": a ``definitions`` entry is named by
    its own KEY and not by its ``title`` at all (§4's nested rule, ``names.entry_key``), so
    the title changes NOTHING and the branch goes on deriving the entry's word. Measured
    below: the entry spells ``Role`` with a ``title`` and without one.

    So no edit to the enclosing node can separate them, and the repair has to be a
    candidate on the BRANCH.
    """
    _, branch_titled, entry_titled = _at_a_named_pointer()
    assert not branch_titled.refusals, branch_titled.refusals
    titled_branch = branch_titled.declared["core/probe.json"]["/definitions/role/anyOf/1"]
    assert titled_branch == "AdcpRole", (
        f"a titled branch takes its title bare, which is candidate 1: {titled_branch!r}"
    )

    assert not entry_titled.refusals, entry_titled.refusals
    declared = entry_titled.declared["core/probe.json"]
    assert declared["/definitions/role"] == "Role", (
        "the entry is named by its KEY, so its own title moves nothing and titling the "
        f"parent could never have cleared the collision: {declared}"
    )
    assert declared["/definitions/role/anyOf/1"] != declared["/definitions/role"], declared


def test_a_root_union_of_annotations_declares_no_branch() -> None:
    """Why a ROOT is not a third producer: the measurement, against the argument.

    The ROOT spelling of the same shape -- a root ``anyOf`` over a ``format: uri`` branch and
    an untitled ``enum`` branch, which is ``core/geo-place-system.json`` and
    ``core/geo-place-type.json``. ``union._alias``' KNOWN CEILING paragraph said this
    refused "two nodes in this document derive the class name ..." and deferred both
    documents for a naming rule.

    **IT DOES NOT REFUSE AND THIS ROW IS NOT WHY.** ``lower.enum.resolves_no_name`` makes an
    untitled branch of a ROOT union a ``Literal`` of its members -- §6's "the union TELLS
    its branches" -- so the branch declares nothing, ``names.assign`` never spells it, and
    there is no second name for the root's own alias to collide with. The branch pointer is
    therefore ABSENT from ``Emitted.declared``, which is what this asserts, and the
    ``Literal`` is in the alias.

    So the predicate's ROOT disjunct would be true and would move nothing, and it is left
    out with this clause as the record. It goes red the day a branch at ``_alias`` declares,
    which is the day the disjunct is owed.
    """
    out, _ = _cells().compile_probe(
        {
            "title": "Place System",
            "anyOf": [
                {"type": "string", "format": "uri"},
                {"type": "string", "enum": ["iso_3166", "fips"]},
            ],
        }
    )
    assert not out.refusals, out.refusals
    declared = out.declared["core/probe.json"]
    assert "/anyOf/1" not in declared, (
        "an untitled enum branch of a ROOT union is a Literal and declares nothing, which "
        f"is why the root case needs no index: {declared}"
    )
    # The root's own alias is the ONE declaration, which is what the ceiling paragraph read
    # as a collision: there is nothing else for it to collide with.
    assert declared[""] == "PlaceSystem", declared
    assert sorted(declared) == [""], declared


def test_a_union_nothing_names_keeps_its_own_word_for_its_branch() -> None:
    """The guard, and it is the half the predicate exists to preserve.

    An INLINE nested union binds no module-level name, so its untitled ``enum`` branch takes
    the union's own derived word -- ``Goal`` here -- exactly as it did before this row. This
    is the position ``names.branch_candidates``' measurement is about: ungating candidates 5
    to 7 everywhere renamed eleven such branches after their own members (``FailureKind`` ->
    ``FailureKindString``), and each of those eleven is a class branch of a union nothing
    else names.

    So this clause is what makes the predicate the AVAILABILITY one rather than the
    branch-is-a-class one, and it goes red the day the flag is widened past its reason.
    """
    out, _ = _cells().compile_probe(
        {
            "title": "Probe",
            "type": "object",
            "definitions": {"t": {"type": "string", "pattern": "^[a-z]+$"}},
            "properties": {
                "goal": {
                    "anyOf": [
                        {"$ref": "#/definitions/t"},
                        {"type": "string", "enum": ["reach", "frequency"]},
                    ]
                }
            },
        }
    )
    assert not out.refusals, out.refusals
    declared = out.declared["core/probe.json"]
    assert "/properties/goal" not in declared, (
        "an inline nested union declares nothing at its own pointer, which is the whole of "
        f"why its branch may keep the word: {THE_BRANCH_NEEDS_A_WORD_OF_ITS_OWN}"
    )
    assert declared["/properties/goal/anyOf/1"] == "Goal", (
        f"the branch must keep the union's own derived word: {declared}"
    )


def test_the_population_the_predicate_widens_is_pinned_over_both_bundles() -> None:
    """**HOW MANY BRANCH POSITIONS GAIN AN INDEX**, over each pinned bundle, as a number
    this file OWNS rather than a figure in a commit message.

    The predicate is ``pointer in mod.named``, so the population is derivable from the
    BUNDLE alone and needs no emission: every pointer a ``$ref`` names
    (``bundle.named_nodes``) that STATES a combinator, and its branches. Read off the two
    functions the compiler itself reads -- ``bundle.named_nodes`` and ``bundle.node_at`` --
    so this is not a second scan of the documents.

    **A GAINED INDEX IS NOT A MOVED NAME and the gap between the two is the whole argument
    for this predicate.** §4's candidates 5 to 7 enter ``names.candidate_names`` as FALLS, so
    a branch reaches them only where its chain collides; and ``names.assign`` ranges over
    ``mod.declarations``, so a branch that lowers to an ANNOTATION is never spelled at all.
    Measured by diffing the two whole-bundle emissions, module by module: of the **80**
    branch positions this widens on bundle 3.3, **exactly one name moves**
    (``core/targeting-overlay-requirements.json#/definitions/daypartRequirement/anyOf/1``,
    ``TimeGranularityTimezoneModes`` -> ``Require``, which is candidate 5 beating the
    requirement fall) **and none on bundle 3.2**, where that branch states a top-level
    ``required`` and candidate 3 answers before any fall.

    Pinned so that a widening of the predicate cannot be mistaken for the bundle growing.
    """
    from codegen import bundle as bundle_mod

    out: dict[str, Any] = {"rule": THE_BRANCH_NEEDS_A_WORD_OF_ITS_OWN}
    for label, directory in (("3.2", BUNDLE), ("3.3", THREE_THREE)):
        positions: dict[str, int] = {}
        for document, pointers in sorted(bundle_mod.named_nodes(directory).items()):
            read = bundle_mod.read(directory, document)
            for pointer in sorted(pointers):
                try:
                    node = bundle_mod.node_at(read, pointer)
                except (KeyError, IndexError, TypeError, ValueError):
                    # **A NAMED POINTER WHOSE OWN DOCUMENT DOES NOT HOLD IT**, which is the
                    # four exceptions ``bundle.node_at``'s docstring names and not a defect
                    # here: a document stating a DISSENTING base URI has its referenced
                    # pointers keyed against itself while the bundle publishes them under
                    # the target -- ``media-buy/package-forecast-input.json`` at
                    # ``/properties/start_requires_all_creatives_approved`` and 38 more of
                    # its siblings.  ``compiler.lower_node`` asks ``mod.named`` of the
                    # module it is WRITING, so such a pointer is never a union of this
                    # module's and the predicate is never asked at it.
                    continue
                if not isinstance(node, dict):
                    continue
                for keyword in ("oneOf", "anyOf"):
                    branches = node.get(keyword)
                    if isinstance(branches, list):
                        positions[f"{document}#{pointer}/{keyword}"] = len(branches)
        out[label] = {
            "named_unions": len(positions),
            "branch_positions": sum(positions.values()),
            "positions": positions,
        }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "population.json").write_text(json.dumps(out, indent=1))

    # **THE FIGURES.**  An UPPER BOUND on what the predicate reaches and deliberately
    # stated as one: a named union whose siblings compose it, whose branches all declare
    # classes, or that derives a dispatch takes ``union.lower_union`` and never calls
    # ``_arms`` from ``nested`` at all, so the predicate is not even asked at it.  What the
    # bound buys is that it is derivable from the BUNDLE, so it cannot drift with the
    # emitter -- and against it the EMISSION moved one name on 3.3 and none on 3.2.
    # **THE 3.3 PAIR IS RE-PINNED FROM 33/80 TO 32/77, AND THE SUBJECT IS GONE WITH ITS
    # DOCUMENT** (re-measured 2026-12-13, SUBJECT-GONE-COUNT-STALE).  ``7aaeb36a2`` re-vendored
    # ``schemas/cache/3.3`` from the delivery AdCP 3.3.0 actually ships and took 11 phantom
    # documents out; one of them, ``pricing-options/price-adjustments.json``, stated a
    # three-branch ``oneOf`` at ``#/items``, which a ``$ref`` named.  So the lost union is
    # exactly that document's and the predicate reaches everything it reached before -- the
    # 3.2 pair is unmoved at 28/68, and patching makes no difference to either: the same
    # derivation over ``fresh.PUBLISHED`` reads 32/77 too.
    assert out["3.2"]["named_unions"] == 28, out["3.2"]["positions"]
    assert out["3.2"]["branch_positions"] == 68, out["3.2"]["positions"]
    assert out["3.3"]["named_unions"] == 32, out["3.3"]["positions"]
    assert out["3.3"]["branch_positions"] == 77, out["3.3"]["positions"]
    # The three positions this row closes are in the 3.3 set and in no 3.2 set, which is the
    # "not a regression" claim as a measurement rather than as a sentence.
    assert all(
        f"{TRUST}#{pointer.rsplit('/anyOf/', 1)[0]}/anyOf" in out["3.3"]["positions"]
        for pointer in THE_THREE
    ), out["3.3"]["positions"]
    assert not any(k.startswith(TRUST) for k in out["3.2"]["positions"]), out["3.2"]["positions"]


def test_the_three_trust_definitions_are_named_from_their_own_declarations() -> None:
    """The real document: ``trust/v1/trust.json`` emits, with NO ``title`` patch applied.

    THREE positions and not one, because the shape is stated three times in the document and
    ``names.spell`` reports one colliding pointer at a time -- clearing ``role`` alone would
    have moved the refusal to ``scope``. A row that closed one would read as a fix and leave
    the document refusing.

    **AND THE NARROWING THIS UNBLOCKS IS RECORDED HERE RATHER THAN DISCOVERED LATER.** The
    emitted module imports ``OpenProfiles`` from ``adcp.types.constraints`` and REBINDS the
    word at ``#/definitions/open_profiles``, so four ``__pydantic_extra__`` annotations
    resolve to the rebinding instead of the pattern-constrained ``str``. That defect is
    ``codegen/catalogue.py``'s -- a ``Position.KEY -> "Key"`` row in ``catalogue.SUFFIXED``
    -- and it was INERT only because this refusal kept the one document that reaches it from
    emitting. It is written into the artifact so the count cannot be read as clean.
    """
    from tests_emit import compiled as compiled_module

    # ``THREE_THREE`` and not ``BUNDLE``: ``trust/v1/trust.json`` is ``x-added-in: 3.3.0``
    # and the patched 3.2 bundle states it at no path, so the 3.2 name reads nothing here.
    out = compiled_module.compiled(THREE_THREE, [TRUST])
    assert TRUST not in out.refusals, out.refusals.get(TRUST)

    declared = out.declared[TRUST]
    derived = {pointer: declared.get(pointer) for pointer in THE_THREE}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "the-three.json").write_text(
        json.dumps(
            {
                "rule": THE_BRANCH_NEEDS_A_WORD_OF_ITS_OWN,
                "bundle": str(BUNDLE),
                "document": TRUST,
                "modules": len(out.emitted),
                "derived": derived,
                "the_unions_own_alias": {
                    pointer.rsplit("/anyOf/", 1)[0]: declared.get(pointer.rsplit("/anyOf/", 1)[0])
                    for pointer in THE_THREE
                },
                "a_narrowing_this_unblocks": {
                    "pointer": "/definitions/open_profiles/propertyNames",
                    "owner": "codegen/catalogue.py (another lane)",
                    "shape": "the word is imported from adcp.types.constraints and rebound "
                    "at the mapping's own pointer, so four __pydantic_extra__ annotations "
                    "resolve to the rebinding and refuse an unknown namespace the document "
                    "admits",
                },
            },
            indent=1,
        )
    )
    assert derived == THE_THREE, derived
