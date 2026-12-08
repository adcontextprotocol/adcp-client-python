"""§2's intersection asked of ONE PROPERTY KEY, graded with two declarations and nothing else.

``adcp-client-python-g4z``.  The merge of an own property declaration against an inherited
one was the deepest nesting in ``lower_composition``'s 1,438 lines -- five arms, each with
its own measured prose, reached only by compiling a document that happened to have the
shape.  ``docs/plan/architecture.md`` §5's test of a boundary is "what a reader opens", and
its reason for separating a pure rule is the one this file is the evidence for: "purity is
exactly the property that makes it gradeable alone".

So ``codegen/lower/inherited.py`` is the module and this is the grading.  Every test below
builds the two declarations as literals and asserts which arm the pair takes.  No bundle,
no emitted tree, no :class:`codegen.compiler.Module` -- the stub below is the whole of the
context the rule touches, which is itself the claim that the rule is pure over the two
declarations.

**ONE CLAUSE BREAKS THAT AND SAYS SO IN ITS OWN DOCSTRING**: the carrier measurement, which
is a fact about PYDANTIC rather than about two declarations and so is graded on pydantic
directly.  The boundary is worth naming rather than quietly relaxing: a reader who adds a
second clause reaching outside the two declarations should be asking whether the arm it
grades is really this module's.  **The end-to-end half of §5(b)'s row lives in
``tests/test_a_restated_pattern_composes.py``** -- *does the field a consumer holds refuse
``P1Y`` at construction* is a claim about a CLASS the compiler emitted, and this file's
subject is which arm a pair takes.

**The five arms, and the sentence of ``docs/plan/rebuild-plan.md`` that decides each:**

=================================  ====================================================
the pair                           what the subclass states
=================================  ====================================================
no base declares the key           the composing node's own declaration, untouched
the restatement NARROWS            §2's intersection of the two
it is newly REQUIRED               §2's requiredness overlay -- the base's type, no
                                   default
same instance, different READER    the intersection, for §6's description authority
it adds nothing                    nothing: the field is inherited and no line written
neither matches nor narrows        §5(b), answered by COMPOSING: the already-composed
                                   type where the bundle has one, the base's re-used field
                                   plus one value rule per left-over fact a CARRIER can
                                   state, §2's composition where nothing is left over, and
                                   a refusal where a fact is left over that no carrier can
=================================  ====================================================

**THE FIFTH ROW MINTS NO APPROXIMATION, and that is what the clauses below grade hardest.**
The owner, 2026-12-08, on a WIDENED declaration minted at exactly this shape: *"This
particular case is a fucking mistake.  I am telling the sequence: collect types, define
each, compose more complex types out of the simpler ones.  Done."*  So an undecidable
ORDERING is an argument for carrying BOTH facts, never for dropping one -- and the only
admissible reason for a refusal here is a CARRIER's.  One clause measures the carrier
directly, on pydantic, because the sentence a lane reads has to be a fact about this SDK
rather than about a comparison.
"""

from __future__ import annotations

import dataclasses
import re
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    ValidationError,
)

from adcp.types._runtime import MatchesPattern
from codegen import compiler, ir
from codegen.lower import inherited as inherited_row
from codegen.refusal import Refusal


class _NoReferences:
    """The whole of the context :func:`inherited_row.merge` touches, for a pair with no ``$ref``.

    ``resolve_node`` is the one member the rule reads, and every declaration in this file
    is written inline -- so it answers ``None`` for every URI, which is
    :func:`codegen.intersect.dereferenced`'s "leave the declaration as written".  A stub
    and not a :class:`codegen.compiler.Module`, because needing one would mean the rule is
    not pure over its two declarations and this file's whole claim would be false.

    ``reuses`` is the second member, and it is a RESULT rather than a context: the arm that
    reaches a nested key the restatement never mentions records the base's field at that
    key's own pointer, and a test reads it back off this stub.

    ``approximations`` and ``document`` are the third and fourth, and they are the same
    shape: §5(b)'s widening MINTS a declaration (``approximate.declare``), which reads the
    module's document name to spell the declaration's address and appends to the module's
    accumulator.  A result and an address, not a context -- the rule still decides the arm
    from the two declarations alone, and a test reads the declarations back off this stub.
    """

    def __init__(self) -> None:
        self.reuses: dict[str, dict[str, ir.Field]] = {}
        self.approximations: list[ir.Approximation] = []
        self.document = "probe.json"

    @staticmethod
    def resolve_node(_uri: str) -> dict | None:
        return None


MOD = _NoReferences()

#: ``core/sla-window.json``'s ``response_max`` pattern and ``core/escalation-sla.json``'s
#: restatement of it, VERBATIM -- the pair §5(b)'s widening was written for.  Named here
#: because two clauses below use them and because a reader comparing the test to the
#: document should be comparing the document's own bytes.
#:
#: The restatement forbids years and months and forbids a bare ``T``; measured over a
#: bounded corpus of 61 ISO-8601 duration strings it refuses 31 the base admits (``P1Y``,
#: ``P2M``, ``PT``, ``P1DT``, …) and admits none the base refuses.  **That is evidence about
#: 61 strings and not a proof about two languages**, which is why the compiler does not
#: order them: regex containment is not decidable in general, so no comparison of two
#: ``pattern`` strings can ever be complete.
BASE_DURATION = r"^P(?!$)(\d+Y)?(\d+M)?(\d+D)?(T(\d+H)?(\d+M)?(\d+S)?)?$"
RESTATED_DURATION = r"^P(?!$)(?:[0-9]+D)?(?:T(?=[0-9])(?:[0-9]+H)?(?:[0-9]+M)?(?:[0-9]+S)?)?$"


def merge(local, inherited, **kw):
    """:func:`inherited_row.merge` with the arguments every test here passes the same way."""
    return inherited_row.merge(
        local,
        inherited,
        at={key: f"/properties/{key}" for key in local},
        pointer="",
        required=kw.pop("required", frozenset()),
        inherited_required=kw.pop("inherited_required", frozenset()),
        inherited_fields=kw.pop("inherited_fields", {}),
        inherited_nested=kw.pop("inherited_nested", {}),
        inherited_from=kw.pop("inherited_from", {}),
        bases=kw.pop("bases", 1),
        mod=kw.pop("mod", MOD),
        **kw,
    )


def test_a_key_no_base_declares_is_the_composing_nodes_own_declaration() -> None:
    """The first arm, and the cheap one: there is nothing to merge.

    The declaration is passed through by IDENTITY and not copied, which is what the field
    builder is then handed -- so a reader can see that this arm neither drops nor adds a
    keyword.
    """
    stating = {"type": "string", "minLength": 2}
    out = merge({"a": stating}, {})
    assert out.own == {"a": stating}
    assert out.own["a"] is stating
    assert out.reuse == {} and out.distinct == set()


def test_a_narrowing_restatement_is_stated_as_the_intersection_of_the_two() -> None:
    """The second arm: §2's "the field carries the INTERSECTION".

    The child's value wins at a keyword both state (D7, "a bound is the tighter one") and
    the base's survives at a keyword only the base states -- which is the half a
    restatement lowered ALONE would drop, and the shadow the whole rule exists to make
    unspellable.
    """
    child = {"type": "integer", "maximum": 5}
    base = {"type": "integer", "maximum": 9, "minimum": 1}
    out = merge({"n": child}, {"n": base})
    # Written as the two INPUTS composed rather than as the answer re-typed, which states
    # §2's rule instead of restating its result: the base's keywords, overridden by the
    # child's wherever both state one.
    assert out.own == {"n": base | child}
    assert out.reuse == {}


def test_a_restatement_whose_target_composes_the_base_names_that_type() -> None:
    """**ARM 1 of the fifth answer: §2's intersection is a type the bundle already holds.**

    The owner, 2026-12-08: *"I am telling the sequence: collect types, define each, compose
    more complex types out of the simpler ones.  Done."*  The measured pair is
    ``core/canonical-media-buy-action.json`` at ``/oneOf/0/properties/sla`` -- the
    restatement is ``{"$ref": core/escalation-sla.json}``, the base is
    ``{"$ref": core/sla-window.json}``, and ``core/escalation-sla.json``'s own ``allOf`` is
    ``[{"$ref": core/sla-window.json}]``.  So ``EscalationSLA`` derives ``SLAWindow`` and
    adds the restatement's facts: it IS the intersection, and the field names it.

    :func:`intersect.restatement` cannot see that and it is not a defect in it -- it
    compares the two targets keyword by keyword, their ``properties`` disagree at
    ``response_max``, and no keyword comparison reaches "one of these documents is built
    out of the other".  So the pair arrives here unordered and this arm reads the fact that
    decides it: the base's declaration, verbatim, among the target's conjuncts.

    The field takes the RESTATEMENT's declaration and not the composition's, because the
    composition took the BASE's reference -- the one of the two that states LESS.
    """
    window = {
        "type": "object",
        "properties": {"response_max": {"type": "string", "pattern": BASE_DURATION}},
        "additionalProperties": False,
    }
    escalation = {
        "allOf": [{"$ref": "https://example.test/window.json"}],
        "required": ["response_max"],
        "properties": {"response_max": {"pattern": RESTATED_DURATION}},
    }
    targets = {
        "https://example.test/window.json": window,
        "https://example.test/escalation.json": escalation,
    }

    class _TwoTargets(_NoReferences):
        @staticmethod
        def resolve_node(uri: str) -> dict | None:
            return targets.get(uri)

    mod = _TwoTargets()
    out = merge(
        {"sla": {"$ref": "https://example.test/escalation.json"}},
        {"sla": {"$ref": "https://example.test/window.json"}},
        mod=mod,
    )
    assert not isinstance(out, Refusal), out
    assert out.own["sla"] == {"$ref": "https://example.test/escalation.json"}
    assert out.reuse == {}
    assert mod.approximations == []


def test_two_patterns_compose_as_the_reused_type_plus_a_rule_and_declare_nothing() -> None:
    """**ARM 2 at the pair §5(b) was written for, and the composition is the deliverable.**

    ``core/escalation-sla.json`` restates ``response_max``'s ``pattern`` over
    ``core/sla-window.json``'s.  §2's intersection is "a string that matches A AND matches
    B", and the two conjuncts go to the two places that can each hold one: the BASE's
    expression stays on the named constrained type the base already decided -- the field is
    RE-USED, so nothing of it is rebuilt -- and the RESTATEMENT's rides as a
    :class:`adcp.types._runtime.MatchesPattern` on the field's annotation.

    **This clause used to assert a REFUSAL, and the thing that changed is a carrier and not
    a reading.**  A second ``pattern`` still overwrites the first in every constraint
    spelling pydantic has (the clause below re-measures it); what did not exist was a
    value-rule kind that checks a regex, and the refusal said so by name.  So the arm the
    pair takes moved from 3 to 2 the moment the kind was declared, which is §5(b)'s own
    sentence: *"the row becomes composable the day a regex value-rule kind exists"*.

    Three things are asserted and the third is the one that keeps the answer honest:

    * the RULE is on the field, carrying the RESTATEMENT's expression;
    * the field is the base's own DECIDED field -- same name, same inner type -- so the
      base's expression is still where the base put it and the restatement's is additive;
    * **nothing is declared.**  A WIDENED row carrying the restatement's ``pattern`` away is
      the answer the owner's ruling of 2026-12-08 calls a mistake -- *"collect types, define
      each, compose more complex types out of the simpler ones"* -- and a composition that
      minted one beside itself would be the same mistake with the fix applied.
    """
    mod = _NoReferences()
    held = ir.Field(
        name="response_max",
        wire="response_max",
        # The base's own decided type: a NAMED constrained alias stating the base's
        # expression, which is what the emitted tree holds (``SLAWindowCompletionMax``).
        type=ir.TypeRef("adcp.types.constraints.StrMatchingBase"),
        required=False,
    )
    out = merge(
        {"response_max": {"pattern": RESTATED_DURATION}},
        {"response_max": {"type": "string", "pattern": BASE_DURATION}},
        inherited_fields={"response_max": held},
        mod=mod,
    )
    assert not isinstance(out, Refusal), out
    composed = out.reuse["response_max"]
    assert composed.type.validators == (MatchesPattern(RESTATED_DURATION),)
    # The base's half: the same field, the same inner type, nothing re-decided.
    assert dataclasses.replace(composed, type=held.type) == held
    assert mod.approximations == []


def test_a_restated_pattern_whose_base_field_is_unknown_still_refuses() -> None:
    """Arm 2's own precondition: the composition needs the base's DECIDED field.

    The rule carries one conjunct and the TYPE carries the other, so a pair whose base
    field this module was handed none for has nowhere to put the base's expression.
    :func:`_reused` is what says so, and it says it in the terms it already had -- "no type
    to re-use and lowering the restatement alone would type it Any" -- which is the same
    sentence it gives the two other re-using arms.

    Written because it is the one way arm 2 could go WRONG rather than merely refuse: a
    composition that fell back to lowering the restatement alone would type the field from
    the restatement's ``pattern`` and nothing else, which is precisely the class §5(b) calls
    wider than its document at a keyword nobody declared.
    """
    mod = _NoReferences()
    out = merge(
        {"response_max": {"pattern": RESTATED_DURATION}},
        {"response_max": {"type": "string", "pattern": BASE_DURATION}},
        mod=mod,
    )
    assert isinstance(out, Refusal)
    assert "no type to re-use" in out.detail
    assert mod.approximations == []


def test_a_second_pattern_overwrites_the_first_and_an_after_validator_does_not() -> None:
    """**THE CARRIER MEASUREMENT ARM 2 RESTS ON, graded rather than asserted in prose.**

    The reason a fact cannot be composed has to be a fact about a CARRIER -- "pydantic
    cannot attach X to Y" -- and never "the comparison cannot prove an ordering", which is
    an argument for carrying BOTH facts rather than for dropping one.  So the claim is a
    test: every constraint spelling pydantic has puts ONE ``pattern`` on an annotated type,
    and a second OVERWRITES the first.

    Two patterns with no containment either way, so a value satisfying one and not the other
    exists in both directions.  ``'bz'`` is the witness: the conjunction refuses it, and
    every spelling but the last accepts it -- which is the first ``pattern`` gone.

    **The last two rows are the route that composes**, and they are what made §5(b)'s
    refusal here one rule kind away rather than a wall: an AFTER-VALIDATOR carries the
    conjunction, the channel for one exists (:attr:`codegen.ir.TypeRef.validators`, rendered
    generically by ``codegen.render``), and :class:`adcp.types._runtime.MatchesPattern` is
    the kind.  **It is the LAST row and not a second measurement**: the row before it is a
    hand-written closure over :func:`re.search`, so the two together say that the kind
    carries the conjunction *because* it is an after-validator and not by some property of
    its own.

    ``regex_engine="python-re"`` is the config :class:`adcp.types._base.AdCPBaseModel`
    already declares and every emitted class carries -- the bundle's own duration patterns
    use a negative lookahead, which Rust's regex engine does not implement.
    """
    config = ConfigDict(regex_engine="python-re")
    first, second = r"^a", r"z$"

    def accepted(annotation: Any) -> set[str]:
        adapter = TypeAdapter(annotation, config=config)
        held = set()
        for value in ("az", "ab", "bz", "bb"):
            try:
                adapter.validate_python(value)
            except ValidationError:
                continue
            held.add(value)
        return held

    #: What §2's intersection asks for: a string matching BOTH.
    assert accepted(Annotated[str, StringConstraints(pattern=first)]) == {"az", "ab"}
    assert accepted(Annotated[str, StringConstraints(pattern=second)]) == {"az", "bz"}

    inner = Annotated[str, StringConstraints(pattern=first)]
    for spelling in (
        Annotated[str, StringConstraints(pattern=first), StringConstraints(pattern=second)],
        Annotated[inner, StringConstraints(pattern=second)],
        Annotated[inner, Field(pattern=second)],
        Annotated[str, Field(pattern=first), Field(pattern=second)],
    ):
        # ``'bz'`` fails the FIRST pattern and is accepted, so the first is gone.
        assert accepted(spelling) == {"az", "bz"}, spelling

    # The kind the compiler writes, on the same pair: it composes where every constraint
    # spelling above did not, and ``'bz'`` is refused because the INNER pattern still holds.
    assert accepted(Annotated[inner, AfterValidator(MatchesPattern(second))]) == {"az"}

    matcher = re.compile(second)

    def matches(value: str) -> str:
        if not matcher.search(value):
            raise ValueError(f"does not match {second}")
        return value

    assert accepted(Annotated[inner, AfterValidator(matches)]) == {"az"}


def test_a_keyword_the_base_is_at_least_as_tight_at_is_not_a_dropped_fact() -> None:
    """Nothing is left over, so nothing is composed and nothing is carried.

    ``at_least_as_tight`` has no arm for a child stating ``additionalProperties: true`` over
    a base's ``false``, so the pair is unordered and reaches the fifth answer -- and
    ``false`` IS the intersection, because it is the tightest value the keyword takes.  The
    base's value is already on the composition, so there is no second check to add and the
    composed node is lowered like any other.

    **Asked as :func:`intersect.at_least_as_tight` with its arguments swapped**, which is
    :func:`intersect.restatement`'s KNOWN CEILING read from the other end -- "a shared
    keyword where the CHILD is LOOSER refuses, where §2 would have the field carry the
    base's".  Without it the arm would ask a carrier to state a fact the class already has,
    and a ``maximum`` of 20 over a base's 9 would arrive as a second check that LOOSENS.
    """
    mod = _NoReferences()
    out = merge(
        {"a": {"type": "object", "additionalProperties": True}},
        {"a": {"type": "object", "additionalProperties": False}},
        mod=mod,
    )
    assert not isinstance(out, Refusal), out
    assert out.own["a"]["additionalProperties"] is False  # the base's, and the intersection
    assert out.reuse == {} and mod.approximations == []

    # The same reading at a bound, which is the shape that would loosen if it were read as
    # a drop: ``9`` is the intersection of ``maximum: 20`` and ``maximum: 9``.
    bounded = _NoReferences()
    out = merge(
        {"n": {"type": "integer", "maximum": 20}},
        {"n": {"type": "integer", "maximum": 9}},
        mod=bounded,
    )
    assert not isinstance(out, Refusal), out
    assert out.own["n"] == {"type": "integer", "maximum": 9}
    assert out.reuse == {} and bounded.approximations == []


def test_a_fact_no_carrier_can_state_keeps_the_refusal() -> None:
    """**ARM 3: §5(b)'s refusal, reported in CARRIER terms and nothing else.**

    §5(b): "the refusal exists where the intersection of two object or two array
    declarations is not computable."  A container's keywords hold other DECLARATIONS, so
    the facts that go missing in such a composition are nested and no second check at the
    container's keyword reaches them -- ``properties`` is not a constraint a field's
    annotation carries (:data:`codegen.ir.FACTS` is the set the renderer translates), which
    is that sentence in the only terms this SDK can act on.

    Both sides here declare an object, the restatement narrows nothing orderable at ``a``
    -- two patterns -- and declares a ``b`` the base does not, so what is left over is
    ``properties`` and there is no carrier for it.

    The refusal's own information is what is asserted, because that is what the arm exists
    to produce and the sentence is what a lane reads: the keyword is the first the two
    declarations SHARE and disagree at, and the pointer is the PROPERTY's and not the
    composing node's.  **Measured population over bundle 3.3: 0** -- so this clause grades
    an arm no document reaches, which is why it is written from the two declarations rather
    than pinned to a document.
    """
    mod = _NoReferences()
    out = merge(
        {
            "a": {
                "type": "object",
                "properties": {"a": {"pattern": "p2"}, "b": {"type": "string"}},
            }
        },
        {"a": {"type": "object", "properties": {"a": {"type": "string", "pattern": "p1"}}}},
        mod=mod,
    )
    assert isinstance(out, Refusal)
    assert out.keyword == "properties"
    assert out.pointer == "/properties/a"
    assert "neither matches nor narrows" in out.detail
    assert "NO CARRIER states it" in out.detail
    # A refusal is absorbing and an approximation is additive, so the refusing pair
    # declares nothing: a declaration minted beside a refusal is a fact about a class no
    # run wrote.
    assert mod.approximations == []


def test_a_base_whose_whole_content_is_an_unreadable_ref_keeps_the_refusal() -> None:
    """The refusal's other shape: a base whose bare reference the composition DROPPED.

    :func:`intersect.intersection` drops such a reference wherever the child constrains the
    instance itself -- draft-07 reads ``{"$ref": T, "const": v}`` as ``T`` alone, so merging
    them writes a node no document states -- and the composition is then the CHILD's
    declaration with every fact behind the reference gone.  The restatement's target cannot
    be shown to compose the base either, because nothing can read the base.

    ``resolve_node`` on this file's stub answers ``None`` for every URI, which is exactly an
    unreadable reference.  Population 0 over bundle 3.3 --
    :func:`intersect.restatement` records the same 0 for the same arm -- and asserted
    rather than named for that function's own reason: deleting the screen ADMITS the
    unreadable pair as an undeclared widening instead of refusing it.
    """
    mod = _NoReferences()
    out = merge(
        {"a": {"type": "string", "maxLength": 9}},
        {"a": {"$ref": "https://example.test/unreadable.json"}},
        mod=mod,
    )
    assert isinstance(out, Refusal)
    assert "NO CARRIER states it" in out.detail
    assert mod.approximations == []


def test_a_keyword_only_the_base_states_is_never_the_obstruction() -> None:
    """The second arm again, at the shape that made silence stop being a loosening.

    Under ``allOf`` the base's declaration applies wherever the restatement is quiet, so a
    restatement naming FEWER keywords states no less about the instance.  Asserted here
    rather than described because the opposite reading refuses a document §2 decides: the
    pair below would be "unordered" under it.
    """
    out = merge(
        {"n": {"type": "integer", "maximum": 5}},
        {"n": {"type": "integer", "maximum": 9, "exclusiveMinimum": 0}},
    )
    assert not isinstance(out, Refusal)
    assert out.own["n"]["exclusiveMinimum"] == 0


def test_a_restatement_that_adds_nothing_leaves_the_field_inherited() -> None:
    """The fourth arm: no line, no shadow.

    The key is absent from all three maps, which is what makes the class inherit the
    base's field rather than redeclare it -- and a redeclaration of an inherited field is
    what this module's own rule calls a build failure.
    """
    base = {"type": "string", "minLength": 2}
    out = merge({"a": dict(base)}, {"a": base})
    assert out.own == {} and out.reuse == {} and out.distinct == set()


def test_a_restatement_differing_only_in_what_a_reader_sees_states_the_field() -> None:
    """The third arm: §6's description-authority rule.

    "A document's own declaration governs the annotation at its own pointer", so a
    restatement saying the same thing about the instance and a different thing to the
    reader is stated by the subclass -- with the INTERSECTION as its content, because the
    restatement alone would drop whatever the base states and this one is silent about.
    """
    child = {"type": "string", "description": "the document's own"}
    base = {"type": "string", "minLength": 2, "description": "the base's"}
    out = merge({"a": child}, {"a": base})
    # The base's ``minLength`` survives and the child's ``description`` wins, which is
    # the same composition as the narrowing arm above and is written the same way.
    assert out.own == {"a": base | child}


def test_a_restatement_that_only_annotates_reuses_the_bases_decided_field() -> None:
    """The third arm's EMPTY half, which is the one that reaches ``_reused``.

    A restatement with no constraining content of its own says nothing about the instance,
    so the field is the base's DECIDED one wearing this document's annotation -- re-deciding
    it would declare the base's nested classes again, in this module, at a pointer this
    document does not have.  ``inherited_from`` empty is the case
    :func:`inherited_row._reused` answers without touching the module at all: the base's
    field is this document's own class's, so there is no import to place.
    """
    held = ir.Field(name="a", wire="a", type=ir.TypeRef("str"), required=True)
    out = merge(
        {"a": {"description": "the document's own"}},
        {"a": {"type": "string", "description": "the base's"}},
        inherited_fields={"a": held},
    )
    assert out.reuse == {"a": held}
    assert out.own["a"]["type"] == "string"
    assert out.own["a"]["description"] == "the document's own"


def test_a_nested_key_the_narrowing_never_mentions_takes_the_bases_own_field() -> None:
    """**THE SAME QUESTION ONE LEVEL DOWN**, and the arm ``adcp-client-python-8212`` is.

    The restatement NARROWS -- it moves a nested requiredness -- so the field is decided
    from the INTERSECTION, and §2's intersection recurses into ``properties``: every key
    only the BASE declares is carried into the merged declaration exactly as the base
    wrote it.  Deciding one of those again declares the base's nested class a second time,
    in this module, at a pointer this document does not state.  So the answer is the one
    the top level already gives -- the base's DECIDED field -- recorded at the nested key's
    own pointer, where the row entered for that node reads it.

    The DISCRIMINATION is the other assertion: ``mentioned`` IS restated, so it is this
    document's to decide and must not be taken from the base.  Without that half the arm
    would be "a narrowing re-uses everything", which is the shadow §2 forbids.
    """
    mod = _NoReferences()
    base_nested = ir.Field(
        name="silent", wire="silent", type=ir.TypeRef("Nested"), required=False
    )
    mentioned = ir.Field(
        name="mentioned", wire="mentioned", type=ir.TypeRef("Other"), required=False
    )
    out = merge(
        {"a": {"properties": {"mentioned": {"maximum": 1}}, "required": ["mentioned"]}},
        {
            "a": {
                "type": "object",
                "properties": {"silent": {"allOf": []}, "mentioned": {"type": "number"}},
            }
        },
        inherited_nested={
            "a": compiler.Shape(
                {}, frozenset(), decided={"silent": base_nested, "mentioned": mentioned}
            )
        },
        mod=mod,
    )
    assert not isinstance(out, Refusal), out
    assert mod.reuses == {"/properties/a": {"silent": base_nested}}


def test_a_restatement_that_mentions_no_nested_key_records_nothing() -> None:
    """The arm's own empty case, and the reason it is not a precaution.

    A base whose declaration of the key lowered to NO class has no field set one level
    down -- ``inherited_nested`` has no entry -- so there is nothing to say and nothing is
    recorded.  That is the overwhelming majority of restatements: measured over the 1,054
    portable documents, 20 restatements are silent about at least one nested key and 15 of
    those narrow.
    """
    mod = _NoReferences()
    out = merge(
        {"a": {"maximum": 1}},
        {"a": {"type": "number", "properties": {"silent": {"type": "string"}}}},
        mod=mod,
    )
    assert not isinstance(out, Refusal), out
    assert mod.reuses == {}


def test_a_requiredness_the_base_does_not_have_is_a_narrowing() -> None:
    """The second arm through its other door: ``required`` moved and nothing else.

    Left inherited, the field keeps the base's optionality while the composing document's
    own ``required`` names it -- so the class accepts a payload the document refuses and
    renders a ``default: None`` the document does not state.  The restatement here is
    EQUAL to the base, so ``restatement`` is false and the requiredness is the whole of
    what narrows.
    """
    held = ir.Field(name="a", wire="a", type=ir.TypeRef("str"), required=True)
    out = merge(
        {"a": {"type": "string"}},
        {"a": {"type": "string"}},
        required=frozenset({"a"}),
        inherited_required=frozenset(),
        inherited_fields={"a": held},
    )
    assert out.own["a"] == {"type": "string"}
    # The intersection is the base's content, so the field is the base's DECIDED one and
    # not a second decision of the base's node (§2's "the base's type and no default").
    assert out.reuse == {"a": held}


def test_the_requiredness_overlay_reaches_a_key_no_view_declares() -> None:
    """§2's only permitted redeclaration, and the arm the per-key loop cannot reach.

    ``{"required": ["a"]}`` and nothing more: no view of this document declares ``a``, so
    the loop over ``local`` never sees the key and the overlay is what states the field.
    Asserted together with the loop's own half above, because the two are one decision
    about one key and splitting them is how the optional-field defect survived in one of
    them while the other was fixed.
    """
    held = ir.Field(name="a", wire="a", type=ir.TypeRef("str"), required=True)
    out = merge(
        {},
        {"a": {"type": "string"}},
        required=frozenset({"a"}),
        inherited_required=frozenset(),
        inherited_fields={"a": held},
    )
    assert out.reuse == {"a": held}
    assert out.own == {"a": {"type": "string"}}


def test_an_overlay_for_a_required_name_no_view_declares_writes_nothing() -> None:
    """The overlay's own screen: a name neither the node nor a base declares is skipped.

    The field builder refuses such a name BY NAME, which is the accurate answer and is
    already written -- so this arm must not write a field for it, and the assertion is
    that all three maps stay empty.
    """
    out = merge({}, {}, required=frozenset({"ghost"}), inherited_required=frozenset())
    assert out.own == {} and out.reuse == {} and out.distinct == set()


def test_a_unique_items_taken_from_the_base_is_recorded_as_a_rule_the_class_inherits() -> None:
    """The ``distinct`` map: the keyword the intersection merged back in.

    A bare ``{"contains": ...}`` restatement over an array base intersects to the base's
    ``type``, ``items`` AND ``uniqueItems`` -- and deciding that merged declaration FRESH
    sends the keyword to the array row, which carries no ``uniqueItems`` and refuses one by
    name.  Recording the key here is what lets the field builder strip the keyword and
    render the fact, exactly as it does for a reused key.
    """
    out = merge(
        {"xs": {"contains": {"const": 1}}},
        {"xs": {"type": "array", "items": {"type": "integer"}, "uniqueItems": True}},
    )
    assert out.distinct == {"xs"}
    assert out.own["xs"]["uniqueItems"] is True


def test_a_unique_items_the_restatement_states_itself_is_not_the_bases_rule() -> None:
    """The control for the test above: ``distinct`` is about where the keyword CAME FROM.

    A restatement stating the keyword itself is stating its own fact, so the class that
    decides this field states the rule and there is nothing for the base's rule to cover.
    Without this half, ``distinct`` would be "every key whose intersection has the
    keyword", which is a different set and would strip a fact nothing else states.
    """
    out = merge(
        {"xs": {"type": "array", "uniqueItems": True, "minItems": 1}},
        {"xs": {"type": "array", "uniqueItems": True}},
    )
    assert out.distinct == set()
