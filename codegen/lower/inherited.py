"""§2's intersection asked of ONE PROPERTY KEY: an own declaration against an inherited one.

This is the deepest clause of §5's ``allOf`` row and ``adcp-client-python-g4z`` is the row
that gave it a module.  §5's test of a boundary is "what a reader opens": a reader asking
*what happens to a property the composing node restates* has one file to open, and the four
answers that question has are the four arms of :func:`merge` below --

* the key is the composing node's ALONE, so its declaration is the field's;
* the restatement NARROWS (or makes the inherited field required, which is a narrowing
  too), so the subclass states the INTERSECTION;
* it says the same about the instance and something different to the READER, so the
  subclass states the field for its annotation and takes the intersection's content;
* it adds nothing, and the field is inherited with no line written.

**And the fifth answer is a restatement that neither matches nor narrows, which §5(b)
decides and which this row answers by COMPOSING the intersection where it can -- four
answers, tried in order, and a declared widening is not one of them:**

1. **the restatement's target already COMPOSES the base** (:func:`_composes_the_base`), so
   §2's intersection is a class this bundle has collected and the field names it.  Nothing
   merged and nothing dropped: ``core/escalation-sla.json`` derives
   ``core/sla-window.json`` and adds the restatement's facts, so ``EscalationSLA`` is the
   intersection of the two at ``core/canonical-media-buy-action.json``'s ``sla``;
2. **the left-over facts have a CARRIER** (:func:`_carrying`), so the field is the base's
   own decided type -- the named constrained type the base already holds -- plus one value
   rule per left-over keyword.  Nothing merged and nothing dropped either: the base's value
   stays where it is and the restatement's rides as a rule;
3. **nothing is left over**, because the base's value at the unordered keyword IS the
   intersection -- ``additionalProperties: true`` restated over a base's ``false``,
   ``maximum: 20`` over a base's ``9``.  The composition is lowered like any other node;
   :func:`intersect.restatement` names this pair as its KNOWN CEILING and refused it for
   want of an arm;
4. **a fact is left over and NO CARRIER states it** beside the base's
   (:func:`_no_carrier_states`), which is §5(b)'s refusal -- reported in CARRIER terms,
   because that is the only form of the obstruction that is a fact about this SDK.

**AND THIS ROW MINTS NO APPROXIMATION, which is the owner's ruling of 2026-12-08 and the
correction of what stood here**: *"This particular case is a fucking mistake.  I am telling
the sequence: collect types, define each, compose more complex types out of the simpler
ones.  Done.  What is so fucking hard about it?"* -- said of a WIDENED declaration minted at
exactly this shape.  An :class:`adcp.types._base.Approximation` is for a fact NO CARRIER CAN
STATE; it is not for a type nobody composed, and a declaration reads as "recorded, therefore
handled", which is how such a row survives.

**SO AN UNDECIDABLE ORDERING IS AN ARGUMENT FOR CARRYING BOTH FACTS, NOT FOR DROPPING ONE.**
§5(b)'s "the field takes the base's declaration and the restatement's extra facts are
dropped" is sound about DIRECTION -- the base is one conjunct, so taking it cannot narrow --
and it is not a licence to stop at the base where something can state the other conjunct too.

**MEASURED over the 1,169 documents of bundle 3.3: 2 pairs reach this answer**, and they are
one subject.  ``core/escalation-sla.json#/properties/response_max`` restates a ``pattern``
over ``core/sla-window.json``'s and takes arm 2: a second ``pattern`` OVERWRITES the first
in every CONSTRAINT spelling pydantic has, so the one route that composes is an
after-validator, and :class:`adcp.types._runtime.MatchesPattern` is the kind that is one
(:func:`_carrier` carries the probe).
``core/canonical-media-buy-action.json#/oneOf/0/properties/sla``
is arm 1, and **the two land in that order and not the other**: while ``escalation-sla``
refused, its document could not be resolved, the two declarations at ``sla`` then shared no
keyword, and :func:`intersect.restatement` called the pair a narrowing -- so arm 1 was
written and DORMANT.  Arm 2 is what reaches it, which is why the pattern rule and the
already-composed type are one change and not two.

The refusal's sentence names the keyword the two declarations SHARE and disagree at, read
through ``$ref``, which is the reading :func:`codegen.intersect.disagreeing` exists for.

**Why a module and not a region.**  §5: "a module states one subject; a function answers
one question about it."  The subject here is one property key under one composition, and
every line is about that key: the merge is total over the four shapes, the refusal is the
fifth, and :func:`_reused` -- the only other resident -- answers the one question the
second and third arms both ask, which is how a subclass states a field whose TYPE is the
base's.  Nothing else of the composing row reaches this file: it is handed the two views
and the base's decided fields and returns a value.

**It is GRADEABLE alone, which is the property that made the separation worth making**:
``tests_emit/test_inherited_merge.py`` builds the two declarations by hand and asserts which
arm each pair takes, with no bundle, no module and no walk.
"""

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field, replace
from typing import Any

from adcp.types._base import Reason
from adcp.types._runtime import MatchesPattern, ValueRule
from codegen import bundle, compiler, intersect, ir
from codegen.keywords import Position
from codegen.lower import approximate
from codegen.refusal import Kind, Refusal


def _nearest_combinator(pointer: str) -> Position | None:
    """The position the nearest combinator ENCLOSING ``pointer`` holds its subschemas at,
    or ``None`` where no combinator encloses it.

    ``Position.BRANCH`` for an ``anyOf`` / ``oneOf`` and ``Position.CONJ`` for an
    ``allOf``, and neither is written here: both are read out of
    :data:`codegen.bundle.DESCENDS`, which is the ONE descent table
    (``docs/plan/architecture.md`` §11) and the same column the walk spelled this pointer
    with.  So this is the walk's own step read backwards, not a pattern matched against a
    string -- a segment is a keyword only where the table holds a subschema under it, a
    ``properties`` or a ``patternProperties`` spends the NAME beside its own word
    (:data:`codegen.bundle.HELD_BY_NAME`), and a combinator spends an INDEX
    (:data:`codegen.bundle.HELD_IN_A_LIST`), which is what keeps a property NAMED
    ``allOf`` a property.

    **Why the question is asked at all** -- the owner's ruling of 2026-11-17, which is the
    knob ``FINDINGS-pointer.md`` §4 reported and the honest form of the argument
    :func:`_restricts_without_declaring` carries: *a branch does not admit on its own*.  A
    payload is validated against the WHOLE combinator, so a restriction-only BRANCH
    describes a set no wire position is ever checked against and a class minted for it is
    the defect.  Every conjunct of an ``allOf`` must be satisfied by every instance
    reaching that position, so a restriction-only CONJ genuinely narrows and its class is
    CORRECT: ``{}`` satisfies ``core/forecast-point.json``'s ``metrics`` and is refused at
    ``core/signal-coverage-forecast.json#/properties/points/items/allOf/1/properties/metrics``,
    which is §3a's own admission test answering that the two positions admit different
    sets.  Measured: that node is the one site the unconditioned reading took that it had
    no business taking, and the narrowing subclass it had was right.
    """
    found: Position | None = None
    parts = pointer.split("/")[1:]  # the leading ``#`` names the root and holds nothing
    index = 0
    while index < len(parts):
        held = bundle.DESCENDS.get(parts[index])
        if held is None:
            index += 1
        elif parts[index] in bundle.HELD_BY_NAME:
            index += 2  # the keyword and the NAME it holds the subschema under
        elif parts[index] in bundle.HELD_IN_A_LIST:
            if index + 1 < len(parts) and parts[index + 1].isdigit():
                found = held
                index += 2
            else:  # the word is a property name the segment above already spent
                index += 1
        else:
            index += 1  # a keyword holding exactly ONE subschema: ``items``, ``not``
    return found


#: The two keywords a declaration can state while declaring NO MEMBER of its own.
#: ``required`` names members and declares none of them; ``properties`` names members and
#: declares whatever its ENTRIES declare, which is why the reading below recurses through
#: it rather than stopping at it.  Every other keyword states something about an instance
#: that is not "which of the members declared elsewhere must be there" -- a ``type`` word,
#: a ``$ref``, an ``additionalProperties``, a bound, a ``const``, a combinator -- so a
#: declaration stating one is a DECLARATION and this reading declines it.
_RESTRICTING = frozenset({"required", "properties"})


def _restricts_without_declaring(declaration: Any) -> list[tuple[str, Any]] | None:
    """The facts ``declaration`` states if it only RESTRICTS members declared elsewhere,
    or ``None`` if it declares a member of its own.

    **A combinator branch does not admit on its own** (the owner's correction of
    2026-11-17, which reverses ``TASK.md``'s reading of the same two pairs as a mis-keyed
    ``__adcp_schema__``).  A payload is validated against the WHOLE combinator and never
    against one branch, so a class minted for a position that states no type admits a set
    no wire position is ever validated against -- and that is what the gate reports when it
    calls such a class narrower than its document.  The line between the two is what a node
    STATES: a node declaring a member an instance can carry states a TYPE; a node whose
    every keyword only restricts members declared elsewhere states a RULE.

    **THE READING IS RECURSIVE AND THAT IS THE WHOLE OF IT.**  A keyword test would stop at
    ``properties`` and call ``{"properties": {"account": {"required": [...]}}}`` a
    declaration, which leaves ``media-buy/buy-products-request.json`` at
    ``#/anyOf/1/properties/account`` exactly where it was: that node names a member and
    declares nothing about it -- it NARROWS one ``core/canonical-account-ref.json``
    declares -- so the recursion asks the same question of every entry and the answer is
    the conjunction.  Measured over the bundle: **13,785 combinator branches declare a
    shape and 19,411 state only a rule**, so a coarse test does not misplace a handful of
    nodes, it misplaces thousands.

    **``core/canonical-account-ref.json``'s own two ``anyOf`` branches are in the FIRST
    group and must stay there.**  Each states ``properties`` with a real declaration under
    it, ``required`` and ``additionalProperties`` -- so ``additionalProperties`` alone takes
    them out of ``_RESTRICTING``, the entries' own declarations take them out again, and
    ``CanonicalAccountReferenceAccountId`` / ``...BrandOperator`` are correct classes this
    reading never reaches.

    **``None`` IS THE SAFE ANSWER AND EVERY UNCERTAIN SHAPE TAKES IT.**  A ``None`` leaves
    the key where the merge already put it, so nothing moves; a list leaves the key
    INHERITED and the model gets wider, which is permitted only because the caller declares
    the dropped fact.  So a declaration that states NOTHING answers ``None`` -- it has no
    restriction to drop and the clauses around this one already decide it -- an empty
    ``required`` answers ``None``, an empty or non-mapping ``properties`` answers ``None``,
    and an entry this function cannot read as a restriction takes the whole declaration out.

    The facts are returned as ``(keyword, the document's own value)`` pairs in document
    order, because that is what :func:`codegen.lower.approximate.declare` writes and §2
    requires the declaration to carry the document's own spelling.  Annotations are not
    among them: :func:`codegen.intersect.constraining` has already dropped every key whose
    cell carries nothing, and an annotation the restatement states is decided by the row
    that exists for it.
    """
    if not isinstance(declaration, Mapping):
        return None
    stated = intersect.constraining(declaration)
    if not stated or set(stated) - _RESTRICTING:
        return None
    names = stated.get("required")
    if names is not None and not (isinstance(names, list) and names):
        return None
    entries = stated.get("properties")
    if entries is not None:
        if not isinstance(entries, Mapping) or not entries:
            return None
        if any(_restricts_without_declaring(sub) is None for sub in entries.values()):
            return None
    return [(keyword, stated[keyword]) for keyword in stated]


def _composes_the_base(stating_read: Mapping[str, Any], inherited: Mapping[str, Any]) -> bool:
    """Does the restatement's own target ALREADY COMPOSE the base, as a conjunct?

    **Then the intersection is a type the bundle has already collected and this row names
    it rather than merging anything** -- the owner's sequence of 2026-12-08: *"collect
    types, define each, compose more complex types out of the simpler ones"*, and *"we
    collect all the types variety, define them and reuse"*.

    The measured pair is ``core/canonical-media-buy-action.json`` at
    ``/oneOf/0/properties/sla``: the restatement is ``{"$ref": core/escalation-sla.json}``
    and the base is ``core/canonical-media-buy-action-fields.json``'s
    ``{"$ref": core/sla-window.json}``, while ``core/escalation-sla.json``'s own
    ``allOf`` is ``[{"$ref": core/sla-window.json}]`` -- the base, named verbatim.  So
    ``EscalationSLA`` IS the composition: it derives ``SLAWindow`` and adds the
    restatement's facts, which is what makes it the type the field should hold.

    :func:`intersect.restatement` cannot see that, and that is not a defect in it: it
    compares the two targets KEYWORD BY KEYWORD, their ``properties`` disagree at
    ``response_max``, and no keyword comparison can reach "one of these documents is
    built out of the other".  The composition is a fact about the two DOCUMENTS'
    conjunct lists, which is what this reads.

    Asked of the restatement's DEREFERENCED reading against the base's RAW declaration,
    because that is what a conjunct list holds: a ``$ref`` conjunct is the base's own
    declaration spelled as the document spells it, so the membership test is an equality
    between two declarations and not a comparison of two resolved schemas.

    Distinct from :func:`intersect._conjoins`, which asks the same question of the
    restatement's OWN text and requires a second constraining conjunct beside the base's
    ("something beside it" is what makes it a narrowing there).  Here the something
    beside it is the target's ``required`` and ``properties`` SIBLINGS of ``allOf``, not
    a second conjunct, so that predicate answers ``False`` for this shape and this one
    answers the question actually being asked.
    """
    conjuncts = intersect.constraining(stating_read).get("allOf")
    if not isinstance(conjuncts, list):
        return False
    base = intersect.constraining(inherited)
    return bool(base) and any(
        isinstance(one, Mapping) and intersect.constraining(one) == base for one in conjuncts
    )


def _dropped(
    stating: Mapping[str, Any],
    composed: Mapping[str, Any],
    stating_read: Mapping[str, Any],
    inherited_read: Mapping[str, Any],
    resolve: Any,
) -> list[tuple[str, Any]]:
    """The facts the restatement states and §2's composition does not carry.

    In the restatement's own key order, as ``(keyword, the document's own value)``, which
    is both what a carrier has to be asked to state and what a declaration would have to
    name.

    **A keyword the BASE is at least as tight at is NOT among them** --
    :func:`intersect.restatement`'s KNOWN CEILING read from the other end.  That function
    asks "is the CHILD at least as tight", answers ``None`` where it is not, and names the
    gap: "a shared keyword where the CHILD is LOOSER refuses, where §2 would have the field
    carry the base's".  Where the base IS at least as tight its value is the intersection
    at that keyword, the composition already carries it, and nothing is dropped --
    ``additionalProperties: true`` restated over a base's ``false`` is the shape, and
    reading it as a drop would ask a carrier to state a fact the class already has.  The
    predicate is the same one with its arguments swapped, so there is one reading of
    tightness in the tree.

    A keyword only one of the two READINGS states is dropped without asking: the two have
    no shared value to be ordered.  That is a restatement whose own text is a bare ``$ref``
    -- ``$ref`` is in its text and its dereferenced reading states the target's keywords
    instead.
    """
    carried = intersect.constraining(composed)
    out: list[tuple[str, Any]] = []
    for keyword, fact in intersect.constraining(stating).items():
        if carried.get(keyword) == fact:
            continue
        if (
            keyword in stating_read
            and keyword in inherited_read
            and intersect.at_least_as_tight(
                keyword, inherited_read[keyword], stating_read[keyword], resolve
            )
        ):
            continue
        out.append((keyword, fact))
    return out


def _carrier(keyword: str, fact: Any) -> ValueRule | None:
    """The value rule that states ONE left-over fact BESIDE the base's, or ``None``.

    **THE ONE DECLARATION OF WHICH FACTS §5(b)'s ROW CAN COMPOSE**, read by
    :func:`_carrying` and by :func:`_no_carrier_states`, so the arm that composes and the
    refusal that names the obstruction cannot come to disagree about one keyword.

    **``pattern`` IS THE ONE ENTRY, AND THE MEASUREMENT IS WHY IT HAS TO BE A RULE** rather
    than a second annotation (``tests_emit/test_inherited_merge.py`` grades it, on pydantic
    2.13 with the ``python-re`` engine this tree configures).  Over ``^a`` and ``z$``,
    which contain each other in neither direction:

    ========================================================  ===================
    the spelling                                              what it accepts
    ========================================================  ===================
    the conjunction, which §2's intersection asks for         ``az``
    ``Annotated[str, SC(^a), SC(z$)]``                        ``az``, ``bz``
    ``Annotated[Annotated[str, SC(^a)], SC(z$)]``             ``az``, ``bz``
    ``Annotated[Annotated[str, SC(^a)], Field(pattern=z$)]``  ``az``, ``bz``
    ``Annotated[str, Field(pattern=^a), Field(pattern=z$)]``  ``az``, ``bz``
    ``Annotated[Annotated[str, SC(^a)], AfterValidator(z$)]`` ``az``
    ========================================================  ===================

    So **a second ``pattern`` OVERWRITES the first** -- every constraint spelling accepts
    ``bz``, which the conjunction refuses -- and the one spelling that composes is an
    AFTER-VALIDATOR.  That channel is :attr:`ir.TypeRef.validators`, "the rules bound to
    THIS TYPE, as INSTANCES of the runtime's own frozen value-rule kinds", rendered
    generically by ``codegen.render``; the kind is
    :class:`adcp.types._runtime.MatchesPattern`, and the fact reaches the PUBLISHED schema
    through ``render.VALUE_RULE_FACTS`` as an ``allOf`` -- because a second ``pattern`` key
    overwrites the first there too.

    **THE RESTATEMENT'S VALUE RIDES IN THE RULE AND THE BASE'S STAYS ON THE TYPE**, which
    is the whole of why nothing is dropped and nothing is rebuilt: the base's expression is
    already on the named constrained type the base decided, the field re-uses that type,
    and the rule adds the other conjunct.  A merge of the two regexes would be the
    forbidden move -- **regex containment is undecidable**, so nothing may conclude that
    either expression makes the other redundant.

    ``None`` for every other keyword, and :data:`ir.FACTS` is why: it names the keywords a
    field's annotation translates, and a SECOND value at any of them overwrites the first
    exactly as ``pattern`` did.  Each is a kind away in the same three files this one took,
    and until one is written the pair refuses -- which keeps the fact visible, where
    carrying the restatement's value ALONE would be a class wider than its document at a
    keyword nobody declared.

    The ``isinstance`` guard is not decoration: a ``pattern`` is a string in every document
    of this bundle, and a non-string there is a document defect that must reach the refusal
    rather than be written into a rule constructor the renderer would spell as a literal.
    """
    if keyword == "pattern" and isinstance(fact, str):
        return MatchesPattern(fact)
    return None


def _carrying(dropped: list[tuple[str, Any]]) -> tuple[ValueRule, ...] | None:
    """Every left-over fact as the rule that states it, or ``None`` if one has no carrier.

    All or nothing, and that is the arm's own contract: a field carrying SOME of the
    left-over facts is a class whose accepted set is neither the document's nor anything a
    reader could name, so the pair refuses unless every one of them composes.

    In :func:`_dropped`'s order, which is the restatement's own key order -- so the
    annotation a reader opens states the rules in the order the document states the
    keywords (P7: the rendered text is a function of the document's content).
    """
    out: list[ValueRule] = []
    for keyword, fact in dropped:
        rule = _carrier(keyword, fact)
        if rule is None:
            return None
        out.append(rule)
    return tuple(out)


def _no_carrier_states(dropped: list[tuple[str, Any]]) -> str | None:
    """The first left-over fact NO CARRIER can state beside the base's, or ``None``.

    **THIS IS THE ONLY FORM §5(b)'S REFUSAL MAY BE REPORTED IN** -- the owner,
    2026-12-08: an undecidable ORDERING is an argument for carrying BOTH facts, not for
    dropping one, so "the comparison cannot prove an ordering" is never the obstruction.
    The obstruction is a carrier: *"pydantic cannot attach X to Y"*.

    :func:`_carrier` is the question and this is the first ``None`` it answers, so the
    refusal and the composing arm read ONE table.  It returns a NAME rather than a boolean
    because the sentence has to say which keyword.
    """
    return next((keyword for keyword, fact in dropped if _carrier(keyword, fact) is None), None)


@dataclass
class Merged:
    """What :func:`merge` decided for every key the composing node declares.

    Three maps and not a tuple, because each is read by a different part of the class the
    composing row then declares: ``own`` is what the field builder is handed, ``reuse`` is
    what :attr:`codegen.compiler.Shape.decided` carries, and ``distinct`` is a rule the
    class states rather than a field.  Mutable, because the composing row's requiredness
    overlay adds to ``own`` and ``reuse`` after this answer and before the class is
    declared -- one more arm of the same decision, over the keys NO view declares.
    """

    #: §2's intersection of the two declarations, per key -- and the composing node's
    #: own declaration where no base states the key.  This is what the field builder is
    #: handed.
    own: dict[str, dict] = field(default_factory=dict)
    #: The keys whose field is the inherited one wearing this document's annotations.
    reuse: dict[str, ir.Field] = field(default_factory=dict)
    #: The keys whose INTERSECTION took its ``uniqueItems`` from the base, so the rule
    #: families have already claimed the keyword on the class that decided the base's field and this
    #: subclass inherits that rule.  ``fields`` strips the keyword and renders the fact
    #: onto the field, exactly as it does for a REUSED key and for the reason its
    #: docstring gives there: the array row carries no ``uniqueItems`` and refuses one by
    #: name, which is what keeps an array NO class holds refused rather than widened.
    #:
    #: Measured on ``core/product-execution-requirement.json`` at
    #: ``/oneOf/2/properties/connection/allOf/1/properties/required_for``, whose
    #: restatement is a bare ``{"contains": {...}}``: the intersection merges the base's
    #: ``type``, ``items`` and ``uniqueItems`` back in, and the merged declaration was
    #: then decided FRESH -- so the keyword reached the array row and refused the
    #: document on a fact its base already states as a rule.
    distinct: set[str] = field(default_factory=set)


def merge(
    local: Mapping[str, dict],
    inherited: Mapping[str, dict],
    *,
    at: Mapping[str, str],
    pointer: str,
    required: AbstractSet[str],
    inherited_required: AbstractSet[str],
    mro_required: AbstractSet[str] | None = None,
    mro_declares: Mapping[str, dict[str, Any]] | None = None,
    inherited_fields: Mapping[str, ir.Field],
    inherited_nested: Mapping[str, compiler.Shape],
    inherited_from: Mapping[str, compiler.Target],
    bases: int,
    mod: compiler.Module,
) -> Merged | Refusal:
    """§2's intersection per key: what each of ``local``'s declarations makes of the field.

    ``local`` is every property declaration the composing node and its INLINE conjuncts
    state, keyed by property name and with ``at`` giving each one's pointer; ``inherited``
    is what the ``$ref`` conjuncts' targets state about the same keys.  Both are
    DECLARATIONS and not nodes, which is §6's reason for the whole rule: the merge hands
    its result back to ``parse``, so the result has to be one declaration and not two
    decided types.

    The arms are the four in this module's docstring, in the order the predicates settle
    them, and the first is the cheap one: a key no base declares has nothing to merge.

    ``inherited_nested`` is :attr:`compiler.Shape.nested` from the same bases and is read
    by :func:`_silent_nested` alone, which is the SAME question one level down.

    ``mro_declares`` is ``inherited`` read the way ``mro_required`` reads requiredness --
    the FIRST base to declare each key rather than the last -- and the DECLARATION OVERLAY
    at the end of this function is its one reader.  ``None`` where a caller passes no
    bases, and then the overlay has nothing to range over.

    ``bases`` is HOW MANY classes this one will inherit fields from, and the one arm that
    reads it is the one that can leave a key undeclared: with two bases, WHICH base's
    field stands on the class is pydantic's MRO and not this compiler's reading of what it
    inherited, so a key the subclass does not state is decided by the base ORDER.  That is
    the same hazard :attr:`compiler.Shape.extra` records for ``model_config``, read at a
    field.  Measured on ``core/format.json``: its 20 ``Individual*Asset`` branches compose
    a union base declaring ``item_type`` with no description AND
    ``#/definitions/BaseIndividualAsset`` declaring it WITH one, ``inherited_fields``
    resolves to the second and the MRO to the first, so leaving the key undeclared dropped
    a description the document states at 20 pointers.
    """
    out = Merged()
    for key, stating in local.items():
        if key not in inherited:
            out.own[key] = stating
            continue
        verdict = intersect.restatement(stating, inherited[key], mod.resolve_node)
        #: §2's intersection of the two declarations, which is what ALL THREE surviving
        #: arms decide the field from -- so it is computed once here rather than at each.
        #:
        #: **The third reader is §5(b)'s widening and it needs no second expression**, which
        #: is the whole reason that row costs this module a predicate and not a merge:
        #: :func:`intersect.intersection`'s tightness fallthrough already reads "at a
        #: keyword both state and neither orders, take the BASE's value"
        #: (``merged[kw] = b[kw]``), and §5(b)'s sentence is "the field takes the base's
        #: declaration".  The two are the same instruction, so the arm below states the
        #: DECLARATION and writes no merge of its own.
        composed = intersect.intersection(stating, inherited[key], mod.resolve_node)
        if verdict is None:
            # **§5(b)'S ROW IS ANSWERED BY COMPOSING THE INTERSECTION, and a declared
            # widening is not a substitute for a type the collected types already let you
            # build** -- the owner, 2026-12-08, on an ``Approximation`` minted at exactly
            # this shape: *"This particular case is a fucking mistake.  I am telling the
            # sequence: collect types, define each, compose more complex types out of the
            # simpler ones.  Done.  What is so fucking hard about it?"*, and in the same
            # exchange *"we collect all the types variety, define them and reuse.  It is
            # actually part of the documentation and approach."*
            #
            # **SO AN UNDECIDABLE ORDERING IS AN ARGUMENT FOR CARRYING BOTH FACTS, NOT FOR
            # DROPPING ONE.**  That is the reading this arm replaced and the reason it was
            # wrong: §5(b)'s "the field takes the base's declaration and the restatement's
            # extra facts are dropped" is sound about DIRECTION -- the base is one conjunct,
            # so taking it cannot narrow -- and it is not a licence to stop at the base
            # where a carrier can state the other conjunct too.  A declaration reads as
            # "recorded, therefore handled", which is how such a row survives.
            #
            # Four answers, and they are tried in that order:
            #
            # 1. **the restatement's own target ALREADY COMPOSES the base**
            #    (:func:`_composes_the_base`), so the intersection is a class this bundle
            #    has collected and the field names it.  Nothing merged, nothing dropped;
            # 2. **the dropped facts are ones a carrier can state** (:func:`_carrying`), so
            #    the field is the base's own decided type plus a second check per keyword.
            #    Nothing dropped;
            # 3. **nothing was dropped at all**, because the base's value at the unordered
            #    keyword IS the intersection and §2's composition already carries it;
            # 4. **none of the three**, which is §5(b)'s refusal -- and it refuses only
            #    where a CARRIER cannot state the fact, which is the form the obstruction
            #    has to be reported in.
            #
            # **AND THIS ROW MINTS NO APPROXIMATION.**  Measured over the 1,169 documents
            # of bundle 3.3: 2 pairs reach this arm, arm 2 takes
            # ``core/escalation-sla.json``'s ``response_max`` and arm 1 then takes
            # ``core/canonical-media-buy-action.json``'s ``sla`` -- which it could not
            # reach while the first refused -- and the population of "a fact no carrier can
            # state" is **0**.  A row with no instances declares nothing rather than
            # carrying a reason nothing produces.
            disagreeing = intersect.disagreeing(stating, inherited[key], mod.resolve_node)
            # **The sentence states its own obstruction, which means the DEREFERENCED
            # reading and the two values at the keyword that failed** (``10l.92``).  It
            # printed ``sorted(constraining(...))`` of the RAW declarations, so a base
            # whose whole content is a bare reference read as "inherited states
            # ['$ref']" -- true of the text and not of what was compared, since
            # :func:`restatement` resolves such a base before it compares anything.
            # Three refusals here said that, and the keyword they named was the
            # reference they had already resolved past.
            inherited_read = intersect.constraining(
                intersect.dereferenced(inherited[key], mod.resolve_node)
            )
            stating_read = intersect.constraining(
                intersect.dereferenced(stating, mod.resolve_node)
            )
            if _composes_the_base(stating_read, inherited[key]):
                # **ARM 1: the field takes the RESTATEMENT's declaration, because its
                # target is the composition.**  ``core/escalation-sla.json`` derives
                # ``core/sla-window.json`` and adds the restatement's facts, so
                # ``EscalationSLA`` states everything both conjuncts state and the class
                # the field holds IS §2's intersection -- which is why this is the first
                # arm tried and not a special case: §3a's sequence has already built the
                # type, and every other answer here rebuilds some of it.
                #
                # The restatement's own declaration and not ``composed``: the composition
                # took the BASE's reference (:func:`intersect.intersection`'s ``$ref``
                # arm, which cannot order two references it is told are unordered), and
                # that is the one of the two that states LESS.
                out.own[key] = dict(stating)
            else:
                dropped = _dropped(
                    stating, composed, stating_read, inherited_read, mod.resolve_node
                )
                # **AND A FACT OF THE BASE'S THAT THE COMPOSITION DROPPED IS A LEFT-OVER
                # TOO**, read from the other side.  :func:`intersect.intersection` drops a
                # base's bare ``$ref`` wherever the child constrains the instance itself --
                # draft-07 reads ``{"$ref": T, "const": v}`` as ``T`` alone, so merging them
                # writes a node no document states -- and the composition is then the
                # CHILD's declaration with every fact behind the reference gone.  Nothing
                # can carry a fact nothing could read, so the pair refuses.  Population 0
                # over bundle 3.3, which is :func:`intersect.restatement`'s own figure for
                # the same arm; it stays for that function's reason, because deleting it
                # ADMITS the unreadable pair instead of refusing it.
                carried = intersect.constraining(composed)
                lost = [
                    (keyword, fact)
                    for keyword, fact in intersect.constraining(inherited[key]).items()
                    if carried.get(keyword) != fact
                ]
                unstatable = _no_carrier_states(lost + dropped)
                if unstatable is not None:
                    # **ARM 3: §5(b)'S REFUSAL, and its obstruction is a CARRIER's.**
                    # Everything §2 composes is carried; what is left is a keyword whose
                    # value no annotation can hold BESIDE the base's, because a second
                    # value at a constraint overwrites the first and the runtime declares
                    # no value-rule kind for it (:func:`_no_carrier_states` carries the
                    # measurement and names the three files that close it).  §5(b)'s own
                    # shape for this is "the intersection of two object or two array
                    # declarations is not computable": a container's keywords hold other
                    # declarations, so the facts that go missing are NESTED and no second
                    # check at this keyword reaches them.
                    #
                    # **THE KIND IS THE CELL'S AND NOT THIS SITE'S** (architecture §3, "a
                    # refusal's kind is derived from the cell and never chosen at a raise
                    # site"), and the hand-written ``Kind.VERDICT`` that stood here was
                    # §9's first mistake.  Unchanged: a kind read off the cell cannot be
                    # re-chosen because the population behind it moved.
                    #
                    # PROP and not ``position``: a restatement is a PROPERTY's declaration
                    # against the base's, which is the same reason :func:`constraining`
                    # reads every declaration this arm compares at PROP.  The position is
                    # the restated node's own and is taken from the structure, not
                    # recovered from the pointer.
                    return Refusal(
                        disagreeing,
                        at[key],
                        f"the restatement of {key!r} neither matches nor narrows the "
                        f"inherited declaration at {disagreeing!r}: inherited says "
                        f"{inherited_read.get(disagreeing)!r}, this says "
                        f"{stating_read.get(disagreeing)!r}.  inherited states "
                        f"{sorted(inherited_read)}, this states {sorted(stating_read)}, "
                        "and the keyword above is the first the two SHARE that this one "
                        "does not say at least as much at -- a keyword only the inherited "
                        "declaration states is never the obstruction, because under allOf "
                        "the base's statement applies wherever the restatement is quiet.  "
                        "section 2's intersection is 'both conjuncts apply', so the field "
                        "owes BOTH facts and an undecidable ordering is a reason to carry "
                        "both rather than to drop one.  This row composes where it can -- "
                        "by naming a type of the bundle's that already composes the base "
                        f"-- and here it cannot: {unstatable!r} is left over and NO "
                        "CARRIER states it beside the base's.  A second value at a "
                        "constraint OVERWRITES the first (measured: pydantic accepts 'bz' "
                        "for Annotated[str, pattern '^a', pattern 'z$'], which the "
                        "conjunction refuses), and the one spelling that composes is an "
                        "after-validator -- for which adcp.types._runtime declares a "
                        "value-rule kind at 'pattern' (MatchesPattern) and at no other "
                        "keyword.  Carrying the restatement's "
                        "value alone would be a class WIDER than its document at a "
                        "keyword nobody declared, resting on a containment no comparison "
                        "of two regexes can prove",
                        kind=compiler.kind_for(disagreeing, Position.PROP),
                    )
                carrying = _carrying(dropped)
                if carrying:
                    # **ARM 2: THE FIELD IS THE BASE'S OWN DECIDED TYPE PLUS ONE CHECK PER
                    # LEFT-OVER KEYWORD, and nothing is dropped.**  §2's intersection at a
                    # keyword neither declaration orders is "both conjuncts apply", and the
                    # two conjuncts end up in the two places that can each hold one: the
                    # BASE's value stays on the named constrained type the base already
                    # decided (``SLAWindowCompletionMax``), and the RESTATEMENT's rides as a
                    # value rule on the field's annotation (:func:`_carrier`, which carries
                    # the measurement).  Neither type is rebuilt, which is §3a's sequence
                    # read at a property -- *"collect types, define each, compose more
                    # complex types out of the simpler ones"*.
                    #
                    # ``out.own[key] = composed`` beside the re-use, which is the shape both
                    # other re-using arms have: ``composed`` is what the field builder is
                    # handed for the ANNOTATIONS (§6's description authority gap-fills the
                    # base's text wherever the restatement is quiet) and ``out.reuse[key]``
                    # is what decides its TYPE.  Re-deciding the composition instead would
                    # declare the base's nested types again at a pointer this document does
                    # not have, which is :attr:`compiler.Shape.decided`'s own reason.
                    #
                    # **The rules are APPENDED to the re-used type's own**, not written over
                    # them: a base whose field already carries a value rule (a ``contains``,
                    # a ``not``) states that rule about every instance of the subclass too,
                    # and replacing the tuple would drop it.  0 such pairs over bundle 3.3.
                    held = _reused(key, inherited_fields, inherited_from, at[key], mod)
                    if isinstance(held, Refusal):
                        return held
                    out.own[key] = composed
                    out.reuse[key] = replace(
                        held,
                        type=replace(
                            held.type, validators=(*held.type.validators, *carrying)
                        ),
                    )
                else:
                    # **ARM 2b: NOTHING IS LEFT OVER, so §2's composition IS the
                    # intersection and the node is lowered like any other.**  The shape is a
                    # restatement stating a LOOSER value at a shared keyword --
                    # ``additionalProperties: true`` over a base's ``false``, ``maximum: 20``
                    # over a base's ``9`` -- where the base's value is the intersection and
                    # the composition already carries it (:func:`_dropped` says how that is
                    # read).  :func:`intersect.restatement` names this pair as its KNOWN
                    # CEILING and refused it for want of an arm; this is the arm, and it adds
                    # no fact to anything.
                    #
                    # An ``else`` and not a fall-through: the two arms both state
                    # ``out.own[key]`` and only this one may reach the ``uniqueItems``
                    # reading below, which is about a declaration the field builder is
                    # DECIDING rather than re-using.
                    out.own[key] = composed
                    if intersect.constraining(composed).get(
                        "uniqueItems"
                    ) is True and not intersect.constraining(stating).get("uniqueItems"):
                        # **The narrowing arm's own measurement, at the same keyword**: a
                        # ``uniqueItems`` the composition took from the BASE has already been
                        # claimed as a rule on the class that decided the base's field, so
                        # the array row must not meet it again -- it carries no
                        # ``uniqueItems`` and refuses one by name.  Population 0 over bundle
                        # 3.3, written rather than named because leaving it out turns the
                        # first such pair into a refusal on a keyword whose fact the class
                        # already carries.
                        out.distinct.add(key)
        elif verdict or (key in required and key not in inherited_required):
            # It narrows, so the subclass is the one that states it -- and **a
            # REQUIREDNESS the base does not have is a narrowing too**, which is the
            # half this read for as long as requiredness lived in ``required`` rather
            # than in the declaration ``restatement`` compares.  Left inherited, the
            # field keeps the base's optionality while the composing document's own
            # ``required`` names it, so the class ACCEPTS A PAYLOAD THE DOCUMENT
            # REFUSES and renders a ``default: None`` the document does not state.
            # Measured on this tree: 2 documents and 2 pairs --
            # ``core/tasks-get-response.json`` and
            # ``protocol/get-task-status-response.json``, whose ``task_id`` is optional
            # on ``core/protocol-envelope.json`` and required at their own root.
            #
            # The INTERSECTION, in BOTH halves (``adcp-client-python-10l.103``).
            #
            # **This read the node ITSELF where only the requiredness moved, on the
            # ground that "the content is the base's already, so there is nothing of the
            # base's to merge back in" -- and that is true of an EQUAL restatement and
            # false of one stating LESS.**  Once silence stopped being a loosening
            # (:func:`restatement`), a restatement that does not narrow can state
            # strictly less than the base, and lowering THAT node alone drops every fact
            # the base states.  The arm below already carries the sentence, for the same
            # shape reached without a requiredness move: "a restatement can reach this
            # arm stating LESS than the base ... and lowering THAT node alone drops the
            # base's bound, which is the shadow this whole rule exists to make
            # unspellable."
            #
            # Measured on ``adagents.json``, where its four union branches state
            # ``{"properties": {"formats": {"minItems": 1}}, "required": ["formats"]}``
            # over a base declaring ``formats`` as an array of
            # ``ProductFormatDeclaration`` with ``minItems: 1`` already: the restatement
            # matches, so ``verdict`` is false, the requiredness moved, and the field was
            # redeclared from ``{"minItems": 1}`` alone -- emitting ``formats: Any`` over
            # the base's ``list[FormatsItem]``.  Three defects in one line: a
            # TYPE-changing redeclaration of an inherited field, which this module's own
            # rule calls a build failure; the base's ``type`` and ``items`` dropped with
            # no declaration at all; and the ``minItems`` that WAS declared declared at
            # rung KEYWORD -- "drop the one keyword, keep the type" -- while the output
            # took ``Any``.  The asymmetry is the proof: the two sibling branches that
            # state no ``required`` reached the arm below and kept the base's type and
            # bound.
            out.own[key] = composed
            # **A RESTATEMENT THAT DECLARES NO MEMBER OF ITS OWN IS A RULE AND NOT A TYPE**
            # (:func:`_restricts_without_declaring`, the owner's correction of 2026-11-17).
            # It narrows -- that is why this row has it -- but what it narrows are members
            # some base declares, so there is no type of its own for a class to be: lowered
            # as a node it becomes a second declaration of the base's subject at this
            # pointer, and where the base is a UNION ROOT §5's distribution crosses it with
            # every branch and mints one class per branch at a position the document states
            # no type at.  Measured, that is the whole of the two pairs this lane was opened
            # for: ``media-buy/buy-products-request.json`` and
            # ``media-buy/request-proposals-request.json`` at
            # ``#/anyOf/1/properties/account``, each ``{"required": ["brand", "operator"]}``
            # over the root's ``{"allOf": [{"$ref": "core/canonical-account-ref.json"}]}``,
            # whose ``account_id`` cross is a class that refuses every payload the pointer
            # admits.
            #
            # So the key takes the requiredness overlay's own treatment -- the base's
            # DECIDED field, re-used -- and the restriction is DECLARED rather than
            # enforced, which is the one thing this row owes: no rule kind in
            # ``adcp.types._runtime`` reaches into a child's members (every rule is about
            # the class's own keys), so the fact cannot be carried and the class gets WIDER
            # than its document at that pointer.  §2 permits that only as a declared
            # WIDENING, and ``FINDINGS-pointer.md`` names the carrier that would enforce it
            # instead.
            #
            # **AND ONLY UNDER A BRANCH, NEVER UNDER A CONJ** (the owner's ruling of
            # 2026-11-17).  The reason a restriction-only node states no type is not that
            # it declares no member -- it is that A BRANCH DOES NOT ADMIT ON ITS OWN, and
            # that argument holds at exactly one of the two positions a combinator holds a
            # subschema at.  :func:`_nearest_combinator` is the question and
            # ``bundle.DESCENDS`` is the answer; the measurement is in its docstring.
            stated_at = at.get(key, f"{pointer}/properties/{key}")
            restricting = (
                _restricts_without_declaring(stating)
                if _nearest_combinator(stated_at) is Position.BRANCH
                else None
            )
            if restricting is not None:
                for keyword, fact in restricting:
                    approximate.declare(
                        mod,
                        stated_at,
                        keyword,
                        Position.PROP,
                        fact,
                        Reason.NO_RULE_REACHES_AN_INHERITED_MEMBER,
                    )
            if (
                not intersect.constraining(stating)
                or restricting is not None
                or intersect.constraining(out.own[key])
                == intersect.constraining(intersect.dereferenced(inherited[key], mod.resolve_node))
            ):
                # **The restatement says nothing about the instance the base does not,
                # so this is section 2's REQUIREDNESS OVERLAY and takes its answer**:
                # "Where composition makes an inherited field required, the subclass
                # redeclares it with the base's type and no default."  The overlay loop
                # below implements exactly that and reaches only a key NO view declares;
                # a key that is both restated and newly required falls between the two,
                # and this is the half that was missing.
                #
                # Reusing the base's DECIDED field rather than re-deciding the
                # intersection is what keeps the KNOWN CEILING below unreached: the
                # intersection takes the base's ``items`` with it, and re-deciding
                # declares that nested class again at a pointer this document does not
                # have, which is what ``schema_at`` raises on when the pair is graded.
                held = _reused(
                    key, inherited_fields, inherited_from, f"{pointer}/properties/{key}", mod
                )
                if isinstance(held, Refusal):
                    return held
                out.reuse[key] = held
                out.own[key] = dict(inherited[key])
            if intersect.constraining(out.own[key]).get(
                "uniqueItems"
            ) is True and not intersect.constraining(stating).get("uniqueItems"):
                out.distinct.add(key)
        elif intersect.annotates_differently(stating, inherited[key]) and (
            bases != 1 or _renders_a_different_field(composed, inherited_fields.get(key))
        ):
            # **It states the same thing about the INSTANCE and a different thing to the
            # READER**, so the subclass states the field: a document's own declaration
            # governs the annotation at its own pointer (the description-authority rule,
            # ``docs/plan/rebuild-plan.md`` §6), and a base's must not stand where the
            # document declares one itself.
            #
            # **AND A SECOND CLAUSE, because the first one's own rule counts a SILENCE as
            # a difference** (``adcp-client-python-nlkz``).
            # :func:`intersect.annotates_differently` rules that "an annotation the child
            # does not state counts as a difference", so a restatement silent about a
            # description the base states takes this arm -- and then the line below sets
            # the field's declaration to the INTERSECTION, which §6 clause 3 gap-fills the
            # base's description back into.  The field the subclass renders is then byte
            # for byte the base's own, reached by a route that called it different: the
            # measured one is ``core/rights-constraint.json`` at
            # ``/properties/attestation_refs/items/allOf/1/properties/issuer``, whose whole
            # class body was one restated ``type`` identical to
            # ``AttestationBrandIssuer``'s.
            #
            # So the first clause stays what it is -- the child's declaration differs from
            # the base's -- and the second asks what the arm is FOR: whether the FIELD this
            # class renders differs from the one the base rendered.  Both, because the
            # refinement may only ever make this arm fire LESS: a key the first clause
            # already leaves inherited is inherited for its own reason and this one has
            # nothing to say about it.
            #
            # **AND AGAINST THE BASE'S OWN FIELD, which is the only thing that IS "the
            # field the base rendered".**  Compared against the base's DECLARATION instead,
            # two different readings of one key disagree: the base's field was decided from
            # its own node by its own module, where a resolution, a union base's
            # contribution or a dropped annotation may have stood between the declaration
            # and the line.  Measured on ``core/format.json``, whose 20
            # ``Individual*Asset`` branches restate ``item_type`` with the description the
            # document states and whose base's field carries NONE: the declarations agreed,
            # the fields did not, and inheriting dropped a description the document states
            # at 20 pointers.  :attr:`compiler.Shape.decided` is the base's own record of
            # what it rendered, and it is already here for the re-use arm below.
            #
            # **The 15 pairs below are unmoved, and they are unmoved by §6 clause 2 rather
            # than by an exception.**  Their child is a bare ``$ref``, whose own node
            # RESOLVES to a description of its own -- so :func:`intersect.intersection`
            # does not gap-fill the base's over it, the intersection states no description
            # where the base's declaration states one, and the two still annotate
            # differently.  The separator is the resolution, which both functions read.
            #
            # ``restatement`` returned False here, so the restatement's own
            # constraining content is either EQUAL to the base's or EMPTY, and the two
            # reach the base's content by different routes:
            #
            # * **EQUAL** -- the node says what the base says about the instance, so
            #   :func:`lower_node` reading the node decides the base's own type and there
            #   is no shadow to be had.  15 pairs and 15 documents, every one a response
            #   root composing ``core/protocol-envelope.json`` and declaring ``context``
            #   itself as a bare ``$ref`` to ``core/context.json``: the envelope states
            #   the long "Relationship to per-task body-level ``context`` declarations"
            #   text as a SIBLING of its own ``$ref``, and the 15 documents state the
            #   target's own short text at that pointer.
            # * **EMPTY** -- the node says nothing about the instance, so it is the
            #   inherited FIELD that stands and only the annotations are this
            #   document's.  A previous reading left this shape inherited entirely, on
            #   the ground that lowering the restatement ALONE types it ``Any`` and
            #   drops every fact the base states.  That is true of the restatement
            #   alone, and the answer is to not lower it alone: the base's decided
            #   field is re-used (:attr:`Shape.decided`, and ``fields``' ``reuse``
            #   says why the node cannot simply be merged and re-decided).  Measured as
            #   the whole of ``salesagent-j3k2l.22``'s residue: 28 annotations over 7
            #   ``formats/canonical/*.json`` at ``experimental``, ``v1_translatable``
            #   and ``slots``, two of them INVERSIONS where the base defaults a boolean
            #   the opposite way from the document's own declaration.
            #
            # **The two also differ about SILENCE**, and each takes the reading under
            # which the model states what the COMPOSED DOCUMENT states at that pointer.
            # An EQUAL restatement's node resolves to something of its own -- all 15 are
            # a bare ``$ref``, and the resolved document carries the target's
            # annotations inline there -- so the document's conjunction gap-fills
            # nothing and the base's annotation must not stand
            # (:func:`annotates_differently`).  An EMPTY one resolves to nothing of its
            # own, so under ``allOf`` the base's declaration is the one that applies
            # where the restatement is silent, and the composed document states it:
            # measured on ``formats/canonical/responsive_creative.json``, whose
            # ``slots`` restates a ``default`` and no ``description``, where reading the
            # restatement's silence as an answer dropped the base's description, which
            # the composed document states at that pointer.
            # **The INTERSECTION here too, and the arm below is no longer "the node
            # states nothing" but "the intersection is the base's".**  Once silence
            # stopped being a loosening (:func:`restatement`), a restatement can reach
            # this arm stating LESS than the base -- ``{"type": "integer"}`` over
            # ``{"type": "integer", "minimum": 3}`` says the same thing about every
            # instance and differs only in its annotations -- and lowering THAT node
            # alone drops the base's bound, which is the shadow this whole rule exists
            # to make unspellable.  The intersection is the base's content wearing this
            # document's annotations, and it is the same expression the EMPTY case used,
            # so there is one answer for both.
            out.own[key] = composed
            if not intersect.constraining(stating):
                # The node has no type of ITS OWN, so the field is the base's DECIDED
                # field: re-deciding declares the nested classes again, in this module,
                # at a pointer this document does not have (:attr:`Shape.decided`).
                #
                # The condition is "the NODE constrains nothing" and deliberately not
                # "the INTERSECTION is the base's", which is the same thing for this
                # shape and NOT the same thing for an EQUAL restatement: an equal one
                # intersects to the base's content too, and §6's clause 2 says its own
                # node is what the field is decided from -- all 15 of them are a bare
                # ``$ref`` whose resolved target carries its own annotations, and
                # reusing there put the base's annotation back at a pointer the document
                # declares itself.  Measured: 17 documents stopped emitting.
                #
                # KNOWN CEILING for the PARTIAL shape between the two -- a restatement
                # stating less than the base and the same -- whose intersection is
                # lowered as a node: a subschema-valued keyword it takes from the base
                # (an ``items``, a nested ``properties``) is declared at a pointer this
                # document does not have, and ``schema_at`` raises when the pair is
                # graded.  0 such sites in the emitted population, and the failure is
                # loud rather than silent, which is why this is named rather than coded.
                held = _reused(key, inherited_fields, inherited_from, at[key], mod)
                if isinstance(held, Refusal):
                    return held
                out.reuse[key] = held
        # Otherwise it adds nothing and the field is INHERITED: no line, no shadow.
        if key in out.own and key not in out.reuse:
            # **THE SAME QUESTION ONE LEVEL DOWN, and it is asked exactly where the merged
            # node is about to be LOWERED.**  The two arms above that leave
            # ``out.own[key]`` as the intersection hand a node to ``parse`` and let the
            # field builder decide it; the arm that re-uses, and the silent arm that
            # writes nothing, do not -- and the two that do are the two that can carry a
            # nested declaration of the base's into this module.
            silent = _silent_nested(
                stating,
                inherited[key],
                inherited_nested.get(key),
                inherited_from.get(key),
                at.get(key, f"{pointer}/properties/{key}"),
                mod,
            )
            if isinstance(silent, Refusal):
                return silent

    # **SECTION 2's DECLARATION OVERLAY: a LATER base narrows a key an EARLIER base
    # declares, so the field the MRO resolves is wider than the composition and the
    # subclass redeclares it from the composition.**
    #
    # This is the requiredness overlay's other half at the other fact.  That one asks "of
    # every key ANY base requires, which does the MRO resolve to a field that is NOT
    # required"; this asks the same question of the DECLARATION -- which keys does the MRO
    # resolve to a declaration the composition has already narrowed.  ``mro_required`` has
    # been the first-declarer reading since ``adcp-client-python-fnus`` and ``inherited``
    # was left a ``dict.update`` per base, which is the last-declarer reading, so the two
    # answered for different bases and nothing noticed.
    #
    # **THE ARM EVERY OTHER ARM FALLS THROUGH TO IS "the field is INHERITED: no line, no
    # shadow", and that sentence is only true when the inherited field IS the composition.**
    # Reached at a key no view declares (the loop above never sees it) and at a key some
    # view declares that adds nothing to ``inherited[key]`` -- and with two bases
    # ``inherited[key]`` is the LAST base's declaration while the line python writes is the
    # FIRST base's, so "adds nothing" was measured against a declaration the class does not
    # carry.
    #
    # Measured over bundle 3.3, 79 classes:
    #
    # * ``core/compact-task-submitted.json#`` and its ``input-required``/``working``
    #   siblings, plus the 30-odd ``media-buy/*-async-response-*.json`` roots that compose
    #   them -- ``allOf: [core/protocol-envelope.json, core/task-submitted.json]``, no
    #   ``status`` of their own, so the envelope's open ``enums/task-status.json`` won the
    #   MRO and the ``{"const": "submitted"}`` one conjunct up was dropped;
    # * ``media-buy/control-media-buy-response.json#/oneOf/2`` and
    #   ``media-buy/media-buy-commitment-response.json#/oneOf/2``, which state the ``const``
    #   LOCALLY as well -- and whose restatement therefore said nothing the last base had
    #   not already said, so no field was written there either.  Those two are branches of
    #   a union whose base names ``status`` as its ``_BRANCH_DISCRIMINATOR``, and pydantic
    #   REFUSES TO BUILD a discriminated union whose branch does not pin its own tag:
    #   ``ControlMediaBuyResponse``, ``MediaBuyCommitmentResponse``, ``AcceptProposalResponse``
    #   and ``BuyProductsResponse`` raised ``PydanticUserError`` on any payload at all.
    #
    # **THE INTERSECTION OF THE TWO DECLARATIONS AND DECIDED FRESH, not the narrow one
    # alone and not a re-use.**  §2's composition is "both conjuncts apply", so the field
    # owes the first base's facts as well -- which is where the ``description`` comes from
    # at all 79, since ``core/task-submitted.json`` states the ``const`` and the envelope
    # states the sentence.  And not ``out.reuse``, which is what the requiredness overlay
    # does: that re-uses the field of the base :attr:`Shape.decided` records, and the whole
    # content of this row is that THAT field is the wrong one.
    #
    # **THE SCREEN IS A NARROWING AND NOTHING WEAKER** (:func:`intersect.restatement`
    # answering ``True``).  An ``inherited[key]`` that merely ANNOTATES differently from the
    # MRO's is the subject of the ``annotates_differently`` arm above, which reaches it
    # through ``bases != 1`` where a view declares the key; widening this screen to it
    # would redeclare a field at a key no node of this document narrows, and the measured
    # cost of that is NAMES -- 11 public words of ``media-buy/product-purchase.json``
    # re-spelled, which ``src/adcp/types/__init__.py`` goes on advertising
    # (``adcp.types.__all__`` gains 11 words that raise ``AttributeError``).  ``None``
    # (incompatible) is not this row's either: the two are conjuncts of one document and a
    # contradiction between two bases is the composing row's refusal, not a field.
    if mro_declares is not None:
        for key in sorted(set(inherited) - set(out.own)):
            resolved = mro_declares.get(key)
            if resolved is None:
                continue
            if intersect.restatement(inherited[key], resolved, mod.resolve_node) is not True:
                continue
            out.own[key] = intersect.intersection(inherited[key], resolved, mod.resolve_node)

    # **SECTION 2's REQUIREDNESS OVERLAY: the composition makes an inherited field
    # required and nothing else, so the subclass redeclares that field with the base's
    # type and no default.**  Section 2 calls this the only permitted redeclaration and
    # the sentence is verbatim; the loop above reaches only a key some view DECLARES,
    # and an overlay declares none -- ``core/collection-selection.json`` at
    # ``/oneOf/0/properties/collections/items/allOf/1`` is ``{"required":
    # ["collection_ids"]}`` and nothing more.
    #
    # Left out, the requiredness went into ``required`` where the inherited field
    # SATISFIED it (``fields``' ``inherited`` argument) and no line was written, so the
    # class kept the base's OPTIONAL field and rendered ``= None`` -- a default the
    # document does not state at
    # ``/properties/collection_ids/default``, and a class that ACCEPTS A PAYLOAD THE
    # DOCUMENT REFUSES.  That is the same defect the ``key in required and key not in
    # inherited_required`` branch above fixes for a key that IS declared locally; this
    # is its other half.
    #
    # The TYPE is the base's decided field (``reuse``) rather than a second decision of
    # the base's node: re-deciding declares the nested classes again, in this module, at
    # a pointer this document does not have (:func:`fields`' ``reuse`` says why).
    #
    # **Section 2 also says "and no default", and that half is NOT written here**, because it
    # has no population: measured over every node of every one of the 1,054 portable
    # documents, 25 nodes carry a ``required``-only conjunct and **0 of them compose a
    # base that declares a ``default`` for a name the conjunct requires**.  An arm for it
    # would be a derivation matching nothing, which is green for free (the same ground
    # this row's own docstring refuses a ``required``-only conjunct arm AT A ROOT on, and
    # a stripped ``default`` was measured as unobservable: the perturbation that kept it
    # left the suite green).  If such a base ever appears, ``fields`` refuses the
    # document BY NAME -- "a default on a REQUIRED property has no rendering that does
    # not also make the property optional" -- which is the accurate answer and already
    # written.
    # **SUBTRACTED BY MRO AND NOT BY THE UNION OF THE BASES** (``adcp-client-python-fnus``).
    # ``inherited_required`` answers "does ANY base require this key"; what decides whether
    # an overlay is owed is whether the field PYTHON RESOLVES is required, which is the
    # first base to declare it.  The two differ exactly where one base declares a key
    # optional and a later one requires it -- a union branch whose ``allOf`` ``$ref``s a
    # document that requires a property the branch's own union root declares optional --
    # and there the union reading suppressed the overlay and left the optional field
    # standing.  ``mro_required`` is the caller's per-key first-declarer reading; absent,
    # the old reading stands, which is what keeps every caller that passes no bases alike.
    # **AND THE NODE'S OWN ``required`` IS NOT THE WHOLE OF WHAT IS OWED**, which is the
    # other half of the same defect and was found the same week.  A key a ``$ref`` conjunct's
    # TARGET requires, where the node itself states no ``required`` at all, is in
    # ``inherited_required`` and never in ``required`` -- so subtracting ``mro_required`` from
    # ``required`` alone could not reach it, and the MRO-winning base's optional field stood.
    #
    # Measured at ``media-buy/get-products-response.json#/oneOf/4``: the branch is
    # ``allOf: [{$ref: .../get-products-async-response-submitted.json}]`` and states no
    # ``required`` of its own; the target requires ``['status', 'task_id']``; the emitted
    # branch required ``status`` alone and admitted ``{"status": "submitted"}``, which three
    # of ``./verify``'s pairs reported as an undeclared widening -- the same sentence, at the
    # same three documents, as the first half.
    #
    # So the question is the same one asked of a wider set: of every key ANY base requires,
    # which does the MRO resolve to a field that is NOT required?  A key in both
    # ``mro_required`` and ``inherited_required`` needs no overlay, because the base python
    # reaches first already requires it.
    owed = (
        (required | inherited_required) - mro_required
        if mro_required is not None
        else required - inherited_required
    )
    for key in sorted(owed - set(out.own)):
        if key not in inherited:
            continue  # ``fields`` refuses a required name no view declares, by name
        # **The pointer names the PROPERTY and not the composing node.**  An overlay's
        # key is not in ``at`` -- no view of this document declares it, which is what
        # makes it an overlay -- so the pointer has to be built, and this passed
        # ``pointer`` itself.  At a ROOT that is ``""``, which ``Refusal`` renders
        # ``/``, so a refusal :func:`_reused` raises for one property was reported
        # against the whole document: measured on
        # ``core/product-signal-targeting-option.json``, whose ``signal_ref`` re-uses a
        # field whose type the base module imports rather than declares, and which
        # ``tests/test_emit_product.py`` caught as the one refusal left at ``/`` after
        # every other one had moved inside its document.
        overlaid = _reused(
            key, inherited_fields, inherited_from, f"{pointer}/properties/{key}", mod
        )
        if isinstance(overlaid, Refusal):
            return overlaid
        out.reuse[key] = overlaid
        out.own[key] = dict(inherited[key])
    return out


def _renders_a_different_field(composed: Mapping[str, Any], held: ir.Field | None) -> bool:
    """Would the field this class renders differ from the one its BASE rendered?

    :data:`intersect.RENDERED` names the two annotations a field carries -- the
    ``description`` and the ``default`` -- and this asks about exactly those two, over the
    declaration the field will be decided from (``composed``, §2's intersection) and the
    field the base already decided (``held``, :attr:`compiler.Shape.decided`).

    **``held`` ABSENT is a difference**, and that is the honest answer rather than a
    default: a key the base declares and recorded NO decided field for has no rendered
    field to be the same as, so this class is the one that must state it.  §5's
    ``properties`` row drops a declaration that admits nothing from the fields, which is
    the one shape that reaches here.

    **A SILENCE IS NOT COMPARED AGAINST THE DECLARATION BUT AGAINST WHAT IT RESOLVES TO.**
    ``composed`` carries the base's annotation back wherever the restatement is silent and
    the restatement resolves to nothing of its own (:func:`intersect.intersection`, §6
    clause 3) -- so a child silent about a description the base states agrees here, and a
    child that is a bare ``$ref`` to something with a description of its own does not,
    because the gap-fill declines for it.  That is the whole of why this is asked of the
    intersection and not of the restatement (``adcp-client-python-nlkz``).
    """
    if held is None:
        return True
    return (
        composed.get("description") != held.description
        or composed.get("default", ir.MISSING) != held.default
    )


def _silent_nested(
    stating: dict,
    inherited: dict,
    nested: compiler.Shape | None,
    source: compiler.Target | None,
    pointer: str,
    mod: compiler.Module,
) -> Refusal | None:
    """Record the base's own fields for the nested keys this restatement never mentions.

    **§2's intersection RECURSES into ``properties``** -- ``intersect.HOLDS`` declares the
    keyword ``Holds.PER_KEY`` and :func:`intersect.intersection` composes it per key --
    and a key only the BASE declares is carried into the merged declaration exactly as the
    base wrote it.  So the merged node holds, at ``<pointer>/properties/<nested key>``, a
    declaration of the BASE's that this document does not state anywhere: deciding it is
    the second declaration :attr:`compiler.Shape.decided` exists to stop, one level deeper
    than that map can see.  The answer is the same answer -- the base's DECIDED field --
    and the carrier is :attr:`compiler.Module.reuses`, because the row that reads it is
    the one entered for the nested node and not this one.

    **It is the base's SHAPE one level down and never a re-reading of the base's node**,
    which is the whole of why :attr:`compiler.Shape.nested` exists: the base decided these
    fields at its own pointers, in its own module, and what crosses is that decision.

    ``nested`` is ``None`` wherever the base's own declaration of this key lowered to no
    class -- a scalar, an enumeration, an array, a bare ``$ref`` -- and then there is no
    field set one level down and nothing to say.  A nested key the base recorded no
    DECIDED field for is skipped for the same reason and not refused: the base declared
    nothing there either (§5's ``properties`` row drops a declaration that admits nothing
    from the fields), so there is no second declaration to stop.

    **Measured over the 1,054 portable documents**: 20 restatements are silent about at
    least one nested key, 15 of them NARROWING (so the merged node is lowered rather than
    re-used wholesale); exactly ONE of those nested keys had a class of the base's behind
    it -- ``core/forecast-point.json``'s ``metrics.coverage_rate``, whose inline ``allOf``
    was minted a second time as ``core/signal-coverage-forecast.json``'s own
    ``CoverageRate`` at a pointer the published document does not state
    (``adcp-client-python-8212``).
    """
    if nested is None:
        return None
    base = intersect.constraining(intersect.dereferenced(inherited, mod.resolve_node)).get(
        "properties"
    )
    if not isinstance(base, dict):
        return None
    restated = intersect.constraining(stating).get("properties")
    restated = restated if isinstance(restated, dict) else {}
    held: dict[str, ir.Field] = {}
    for key in sorted(set(base) - set(restated)):
        if nested.decided.get(key) is None:
            continue
        field_ = _reused(
            key,
            nested.decided,
            {} if source is None else {key: source},
            f"{pointer}/properties/{key}",
            mod,
        )
        if isinstance(field_, Refusal):
            return field_
        held[key] = field_
    if held:
        mod.reuses[pointer] = held
    return None


def _reused(
    key: str,
    inherited_fields: Mapping[str, ir.Field],
    inherited_from: Mapping[str, compiler.Target],
    pointer: str,
    mod: compiler.Module,
) -> ir.Field | Refusal:
    """The inherited field an annotation-only restatement re-states, importable here.

    A re-used type names symbols, and each one has to be IMPORTABLE from this module or
    the class is an undefined name at import.  **Each is taken from the module that
    DECLARES it** -- :attr:`Target.imports` is the base's whole offer, its own
    declarations beside the declarers of everything it imported -- which is §1's "one
    import path per class, and never a second way to reach the same class": the base's
    import of a symbol and this module's import of the same symbol name one module, so
    there is one path to the class and no re-export anywhere.

    **It read ``Shape.declares`` and refused the rest as a re-export, and that refusal
    is what ``adcp-client-python-81c`` answers.**  The sentence was right about what it
    refused -- importing a symbol FROM the base, which the base only imported, is the
    second path §1 forbids -- and wrong that there was nothing else to do.  The base's
    own import names the declaring module, the run holds it
    (:attr:`Module.imported`), and taking the symbol from there is one import path and
    not a relaxation of anything.

    **Its population was NOT 0, which is this row's own finding.**  The sentence it
    replaced read "0 re-use a type naming a re-exported symbol, so the refusal below
    fires on nothing today", and that figure is stale at ``18474e55``: the PUBLISHED
    bundle reaches it in two documents -- ``core/media-buy-frequency-cap-capability.json``
    at ``/properties/max_impressions_constraints``
    (``FrequencyCapImpressionConstraints``) and ``core/product-signal-targeting-option``
    ``.json`` at ``/properties/signal_ref`` (``SignalRef``).  The patch set for upstream
    #8525 adds the third: ``core/domain-name.json`` is extracted,
    ``core/placement-ref.json``'s ``publisher_domain`` becomes a ``$ref`` to it,
    ``core/placement-selection.json`` composes that base under ``{required:
    [publisher_domain]}``, and the subclass restates the key with the base's type.

    **Measured at this row, both bundles, over the portable set.**  70 keys reach this
    function.  9 take the arm below (the base is this module's own).  61 cross a module
    boundary, and of those 17 re-use a type naming a symbol -- 18 over the patched
    bundle.  The symbols resolve to 5 declaring documents: 13 to
    ``formats/canonical/_base.json``, which is the base itself, and 4 to a document the
    base IMPORTED -- ``core/frequency-cap-impression-constraints.json``,
    ``core/frequency-cap-interval-constraints.json``, ``enums/reach-unit.json`` and
    ``core/signal-ref.json`` -- with ``core/domain-name.json`` the fifth over the patched
    bundle.  0 refuse, over either.

    What is left to refuse is a symbol the base's module neither declares nor imported
    from a document of this bundle -- nothing of the run can name it, so there is no
    module to import it from and no judgement to make about which one.  Population 0
    over both bundles.
    """
    held, source = inherited_fields.get(key), inherited_from.get(key)
    if held is None:
        return Refusal(
            "properties",
            pointer,
            f"{key!r} restates an inherited declaration with nothing but annotations, "
            f"and the base declaring it recorded no decided field for it, so there is "
            f"no type to re-use and lowering the restatement alone would type it Any",
            kind=Kind.VERDICT,
        )
    if source is None or not source.crosses_a_module:
        # **The base is declared in THIS module**, which is §4's union base: a branch
        # composes with it and the base is not a ``$ref`` conjunct, so there is no
        # :class:`Target` for it and nothing to import -- the field's type names this
        # module's own declarations by pointer and ``lower/names.py`` binds them.  The
        # import screen below is about crossing a module boundary, and this does not
        # cross one.
        #
        # **TWO carriers, ONE question** (``adcp-client-python-10l.43``).  A base reached
        # through a LOCAL ``$ref`` conjunct is in this module too, and it arrives with a
        # :class:`Target` -- ``compiler.local_target``'s, wrapping the two records
        # ``declare_object`` wrote for a node of THIS document -- so ``source is None``
        # stopped being the whole of "the base is here".  The question is
        # :attr:`Target.crosses_a_module` and it is stated on the carrier, once.
        # Measured: ``core/registry-event.json`` composes ``#/$defs/propertyPayload`` at
        # ``/oneOf/0/properties/payload/allOf/0`` and re-uses its ``classification``,
        # whose type names ``/$defs/classification`` -- a POINTER this module declares and
        # ``lower/names.py`` binds, which the screen below reported as "symbols no
        # document this run lowered declares".
        #
        # **Re-measured at ``adcp-client-python-81c``: 9 branches reach here**, over both
        # bundles -- 6 on ``account/list-account-changes-response.json`` and 3 on
        # ``core/brand-response-authorization-result.json``.  This read "0 branches reach
        # here, so this arm is written for the first document that does rather than
        # discovered by it", which was true when it was written and is not now; the arm
        # is exercised and ``/properties/reason``'s re-used type reaches it still
        # carrying a POINTER, which is exactly the case it declines to screen.
        return held
    wanted = ir.symbols(held.type)
    unplaceable = sorted(wanted - set(source.imports))
    if unplaceable:
        return Refusal(
            "properties",
            pointer,
            f"{key!r} re-uses the field of {source.symbol}, whose type names "
            f"{unplaceable} -- symbols no document this run lowered declares, so there "
            f"is no module to import them from",
            kind=Kind.VERDICT,
        )
    for symbol in sorted(wanted):
        mod.importing(symbol, source.imports[symbol])
    # **AND THE SYMBOLS THE BASE IMPORTED RATHER THAN DECLARED**
    # (:func:`ir.borrowed_symbols`, ``adcp-client-python-lfir``).  ``wanted`` above is the
    # LOCAL half of what the re-used type names, which was the whole of it while every
    # re-usable field's type was a class the base's own module declared.  §3a's
    # restatement collapse ends that: the field's type becomes the titled document's
    # symbol, ``ir.symbols`` answers nothing for it, and this module wrote an annotation
    # naming a symbol it never imported -- 1 module with an unbound name and 18
    # unimportable behind it, measured, with ``./check`` reading 1059 / 0 throughout.
    #
    # **INTERSECTED WITH THE OFFER AND NEVER DEMANDED OF IT**, which is why this is a
    # second loop and not a wider ``wanted``.  A non-local name is anything the annotation
    # spells -- ``str``, ``None``, ``StrMaxLen128``, ``WireDatetime`` -- and each of those
    # reaches its module by a row of its own, so the set this places is exactly the part
    # :attr:`compiler.Target.imports` has a declarer for.  Adding them to ``wanted``
    # instead was measured: ``str`` lands in ``unplaceable`` and REFUSES documents that
    # emit today, and the refusal cascade then stops §4's census settling.
    #
    # Nothing is re-exported: the declarer comes from the base's own offer, which holds
    # the module that DECLARES each name and never the base itself, so §1's one import
    # path per class is the same rule the loop above obeys.
    for symbol in sorted(ir.borrowed_symbols(held.type) & set(source.imports)):
        mod.importing(symbol, source.imports[symbol])
    return held
