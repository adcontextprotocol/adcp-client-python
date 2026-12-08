"""D2's union row: a root ``oneOf``/``anyOf`` becomes a base plus one class per branch.

    class AccountRef(BranchDispatchMixin, AdCPBaseModel):
        __adcp_schema__: ClassVar[SchemaRef] = SchemaRef('core/account-ref.json', '#')
        _branch_models: ClassVar[tuple[type[AdCPBaseModel], ...]] = ()
        _ROOT_REQUIRED: ClassVar[tuple[str, ...]] = ()

        @classmethod
        def _branch_combinator(cls) -> str:
            return 'oneOf'

    class AccountRefAccountId(AccountRef): ...
    class AccountRefBrandOperator(AccountRef): ...

    AccountRef._branch_models = (AccountRefAccountId, AccountRefBrandOperator)
    AccountRef.model_rebuild(force=True)

**The root's name binds the BASE**, never a union alias, and that is the thing the
previous generator got wrong at scale: censused over the bundle's 156 union roots, 100
bound the root name to the alias, so a caller had nothing to ``isinstance`` against.
Here every referrer imports one symbol, the base carries ``strict_validate`` off
``AdCPBaseModel`` like any other class, and a received value comes back as the arm it
satisfies.  The mechanism is four parts and all four are in
``adcp.types._base.BranchDispatchMixin``, with the measurement for each beside it; this
module decides WHICH nodes get that shape and what the three emitted facts are.

``model_rebuild(force=True)`` is not optional and not a tidy-up: the branches subclass the
base, so they do not exist while the base is being built.  The mixin's hook returns the
base's own schema then, and the rebuild after the branch definitions is what installs the
union.

WHAT A BRANCH IS.  A branch is a class this module DECLARES: from the branch's own
``properties``; or, where the branch COMPOSES, from ``lower.composition.lower_composition`` with
this base as its ``bases`` (``salesagent-j3k2l.40``); or, where the branch is a bare
``$ref``, **from TWO BASES** -- the target, which supplies the fields, and this union's
base, which supplies the dispatch (§4, ``salesagent-j3k2l.59``); or, where the branch is
ITSELF a ``oneOf``/``anyOf`` of shapes, from THIS FUNCTION AGAIN, with the branch's own
siblings as the inner base and this base as that base's base
(:class:`Enclosing`, ``adcp-client-python-10l.66``).  Everything else refuses
by name, pointer and keyword, because §7's done-when for this step is *one subclass per
branch* and each of these has no subclass to give:

* a ``required``-only overlay, which constrains requiredness and nothing else: that is a
  rule on the root's class (D2, D6), step 7's row;
* a scalar or array branch (step 6, D2), a nested ``not``/``if``, or an ``enum``.
  A branch carrying a bare ``const`` is a SCALAR branch and is refused as one:
  the ``const`` pins the branch's whole value, so there is no property map to declare a
  subclass from.  D2's ``const`` row (``codegen.lower.const``) decides a branch's
  PROPERTIES, which is where the discriminating pin sits, and this module no longer
  carries a copy of it.

A BARE ``$ref`` BRANCH used to be the first entry on that list and is now §4's own
sentence, implemented.  The reason it stood was that the arm's member would be the
TARGET's class, which does not descend from this base -- true of a member, and the answer
§4 gives is that the branch is not the target: it is a class of its own, at the branch's
OWN ``#/<kw>/<i>`` pointer, carrying its own ``__adcp_schema__``, whose bases are this
base and the target.  So ``isinstance(payload, Base)`` holds, the target's fields arrive
by inheritance and nothing of the target is copied (P2), and the branch grades against its
own node -- which the resolved document states as the target's content, so every inherited
fact is one the branch's OWN pointer states.  ``lower.composition.lower_composition`` is the reader,
handed the branch as the one-conjunct composition a ``$ref`` branch IS: the same binder,
the same inherited :class:`compiler.Shape` and the same ``bases`` argument the composing
branch above already uses, so there is no second reading of what a ``$ref`` conjunct
becomes.

DISPATCH IS DERIVED FROM THE BRANCHES, NEVER DECLARED (§4, and :func:`discriminator`).
A union whose branches each pin one shared property to a DISTINCT ``const`` carries
``Field(discriminator=<property>)``, whether or not the document declares
``discriminator``; a declared keyword the branches do not confirm is not a dispatch
source.  The emitter writes the derived property onto the base as
``_BRANCH_DISCRIMINATOR`` and ``_base.BranchDispatchMixin._branch_adapter`` is what reads
it.  A ``$ref`` branch pins through its target, so the pins are read off the inherited
shape and not off the branch node -- which is the same place its fields come from.

THAT IS §4's FIRST SOURCE OF THREE, and the third is :func:`overlapping`: where the
branches are PAIRWISE DISJOINT the payload selects its own branch, so the base needs no
key and the structural union is a dispatch rather than a fallback.  Disjointness is
derived from the branches themselves (:func:`separates`) and a pair the derivation cannot
separate counts as overlapping, because admitting a union on an unproven disjointness is
the defect the source exists to avoid.  A root matching none of the three refuses, and
what it refuses ON is OVERLAP: with an unseparated pair, a branch could only be reached
by trying each and keeping the first that validates, which makes the answer a property of
declaration order rather than of the payload.  §4's SECOND source -- a key the bundle's
manifest states -- is ``salesagent-j3k2l.60``'s row and is unwritten, which is why the
overlap refusal is a DEFERRAL.

An ``allOf`` conjunct list used to be the fourth entry here and is not one: it was never
unlowerable, only unreachable.  The conjuncts sit at the branch's own node, so each of
them has a pointer the pairing reads, and what was missing was that the conjunct reader
lived in the product row where D13 keeps a lowering from importing it.  The reader is
``lower.composition.lower_composition`` now, so a composing branch is a class like any other --
the union base FIRST, because ``isinstance(payload, Base)`` depends on it, and the
conjuncts' own bases after.  The branch's ``type`` is still read BEFORE its conjunct
list, because a branch whose type is not an object cannot be a class whatever else it
states -- see :func:`_plan`.

THE SHAPE IS THE SIBLINGS' AND NOT THE POSITION'S (§8, widened 2026-10-27;
``adcp-client-python-10l.34``).  "A sibling beside a union lowers by COMPOSITION, and
nothing is approximated.  The siblings become a base class; each branch becomes a
subclass narrowing what it narrows; the union is over the subclasses."  That is the
shape this module has always written at a ROOT, and the ROOT was never the reason for
it: the reason §8 gives is draft-07's evaluation rule, which does not care where the
union sits.  So :func:`lower` reaches :func:`lower_union` for a union at ANY position
that states a sibling a class carries (:func:`composes_its_siblings`), and
:func:`nested`'s one type is what is left for a union that states none.  Nothing in
:func:`lower_union` was per-position to begin with -- the branch readers take the
node's own position off the node -- which is why the widening is a dispatch and not a
second reader.

AND THE POSITION IS NOT THE REASON FOR THE SHAPE AT A KEYLESS UNION EITHER (the owner's
ruling of 2026-12-04, ``adcp-client-python-ycfa``; :func:`branches_are_all_classes`).  The
two widenings above were still conditional on something a union states -- a sibling, or a
derivable dispatch key -- and ``CLAUDE.md``'s contract is not: *"A UNION IS A PARENT AND
ITS BRANCHES ARE SUBCLASSES -- AT EVERY UNION, NOT MOST"*, four obligations, of which 1
("hand a payload to the PARENT and get the right BRANCH back") and 3
(``isinstance(x, Parent)``) are IMPOSSIBLE where nothing is declared at the union's own
pointer.  So the last condition goes too: a union whose branches each DECLARE a class
takes :func:`lower_union` with ``_BRANCH_DISCRIMINATOR = ""``, the key's absence costs
§4's third source rather than the parent, and :func:`nested`'s one type is what is left
for a union holding a branch that is not a class at all.

The PAIRING half needed nothing either, and that was measured rather than assumed:
``_base.applied_schema`` conjoins :data:`adcp.types._base.SAME_INSTANCE_FACTS` at every
``allOf``/``anyOf``/``oneOf``/``then``/``else`` hop of the pointer it walks, and it never
asked whether the hop was a root one.  So a branch class at
``#/properties/accounts/items/oneOf/0`` is paired against its node read under the
``items`` node's ``properties``, ``required`` and ``additionalProperties``, and an
inherited field is a fact its own node states.

``account/sync-accounts-request.json`` at ``/properties/accounts/items`` is §8's own
measured case and the one document of 3.2 this frees: ``type: object``,
``additionalProperties: true``, 16 declared ``properties``, 2 ``dependencies``, and two
``oneOf`` branches that declare NO properties and differ only in ``required`` --
``[brand, operator, billing]`` against ``[account]``, each with an ``allOf`` of
``not: {"required": [...]}``.  The base carries the 16 fields and the two
``Dependencies`` rules; ``ProvisioningMode`` and ``SettingsUpdateMode`` restate the
three and the one as REQUIRED over the base's own decided types and carry their
``ForbiddenGroups``.  Every fact is kept and nothing is declared but the widening
the dispatch derivation already owes for the inseparable ``oneOf`` (the ``not``s sit in the branches' CONJUNCTS, where
``compiler.rules_at`` of the branch node does not read them, so §4's third source cannot
separate the pair and §8's third equality holds in both directions).

THAT CONFLICT IS CLOSED (``adcp-client-python-10l.47``).  §5's ``oneOf``/``anyOf`` cell
read "Shapes nested -> one type ``A | B``; a sibling beside it refuses", which is the
narrower reading §8 widened, and the two sides disagreed in one document.  The cell's
text is ``codegen/keywords.py``'s and §5's grid is generated from it, so the correction
is a SOURCE edit: the cell now gives the base-plus-branches answer to a sibling a CLASS
carries at a union in any position, keeps ``A | B`` for a union stating nothing beside
the combinator, and keeps the refusal for a sibling NO class carries -- whose text is this module's
:data:`_NESTED_SIBLING`, reached through :func:`nested` and by no document of
3.2.  The cell says what a class CARRIES and not which keywords those are, because
:func:`carried_by_a_class` derives that set and a list in the prose would be a fifth
copy beside §3's four readers.

WHAT THE ROOT MAY NOT CARRY, and this is the one refusal that is about what a class can
NAME rather than about a missing lowering.  A root ``allOf``, ``properties``, ``required`` or
``additionalProperties`` applies to the whole document in draft-07, so it is a
CONJUNCTION with every branch -- and for ``allOf`` that is D7's own wording.  A branch
class inheriting those fields is the faithful reading of the document, and it is also
unnameable: the branch's own ``__adcp_schema__`` names ``#/<kw>/<i>``, that node states
none of the root's facts, and the inherited ones are then facts the class states at a
pointer that does not.  There is no JSON pointer to the conjunction, so there is nothing
for the branch to name instead.  Emitting it is the row for a step that can name a
conjunction; here it refuses.  Measured cost: 4 of the 44 for the three object facts, and
41 documents for ``allOf`` -- 37 of whose conjuncts reference ``core/version-envelope.json``
and 33 ``core/protocol-envelope.json``, which is D7's envelope pair on the task-response
documents D7 names.  **D7 reads the other way about those 41, so the conflict is recorded
at ``ROOT_CONJUNCTS`` with the probe that decided it rather than resolved by preference.**

The consequence is that ``_ROOT_REQUIRED`` is ``()`` for every document this step emits --
a root with required fields declares the properties they name, and that refuses above.  It
is written anyway, because the mixin's refusal reads it and §4 states it, and it is graded
by a unit assertion rather than by the population.  Said here rather than discovered
later: the population grades 0 non-empty ``_ROOT_REQUIRED``.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from adcp.types._base import Reason
from adcp.types._runtime import Presence
from codegen import bundle, compiler, intersect, ir, keywords
from codegen.keywords import Position
from codegen.lower import approximate, composition, enum, names, objects
from codegen.refusal import BuildFailure, Kind, Refusal
from codegen.schema import nodes
from codegen.schema import parse as schema

#: The cells the ROOT of a union document CONSUMES -- this row's own coverage, not an
#: admission list.  ``discriminator`` is gone from it: §6 admits the keyword by name at
#: every position and the TABLE is where that decision lives now, which is also what
#: reaches the three other positions this set never did.  It is still READ here, as the
#: property §4's rule 2 takes a branch's name from.
#: The four conjuncts are CLAIMED here so that the explicit refusal below is what reports
#: them, after every other keyword has been checked.  Left out of this set, they refuse
#: through ``compiler.check_keywords``, which walks ``sorted(node)`` -- so a root carrying
#: both ``additionalProperties`` and ``oneOf`` branches blocked by a later step's keyword
#: was reported against ``additionalProperties``, this module's own :data:`ROOT_CONJUNCTS`
#: refusal, rather than against the keyword that is the reason.  Measured: the by-keyword profile
#: over the 156 read 55 ``additionalProperties`` / 42 ``allOf`` that way, and 0 / 55 this
#: way.  Attribution is the point of a refusal report, and the same principle
#: ``harness.violated_keywords`` is built on.
ROOT_CLAIMS = frozenset({"type", "properties", "required", "additionalProperties", "allOf"})

#: The root facts whose refusal is explained in the module docstring.  Checked after
#: ``compiler.check_keywords``, so a root blocked by a later step's keyword is reported
#: against it.
#:
#: **``allOf`` IS ONE OF THEM, and it was the entry that read as step 4's.**  A root
#: ``allOf`` is a conjunction with every branch for precisely the reason the other three
#: are -- D7 states it in those words -- so a branch class inheriting the conjuncts'
#: classes states facts its own ``#/<kw>/<i>`` node does not, and there is no pointer to
#: the conjunction for it to name.  It sat outside this tuple and refused through the
#: keyword screen with "a later D2 row does", which pointed at step 4's product row;
#: measured, that row claims 0 of these documents -- ``populations.composes_at_the_root``
#: excludes a root carrying a union -- so the deferral named a row that was never going
#: to see them.
#:
#: FIRST in the tuple, so the keyword each of those documents is reported on does not
#: move: ``allOf`` is the structural fact (the document composes) where the other three
#: are the root's own inline facts, and it is the keyword D7 names.  Measured over the 41:
#: 30 declare ``properties: {}``, 2 declare no ``properties``, 9 declare a non-empty one.
#:
#: **Measured rather than assumed: binding the conjuncts as bases emits none of them.**
#: Probed by patching this row to do exactly that over all 41 -- 0 emit, and the blockers
#: are elsewhere: 35 refuse on the root ``properties`` below, 4 on a branch ``not``, 1 on a
#: branch ``type`` and 1 on ``dependencies``.  So the reachable population of a
#: conjunct-binding branch here is 0 today, which is the same ground D5 refuses an ``enum``
#: under ``propertyNames`` on and the product row omits a ``required``-only conjunct on.
#:
#: **And this entry is what keeps that honest once a branch stops refusing.**  Probed the
#: other way, by removing ``allOf`` from this tuple while the keyword screen above still
#: admits it: nothing emits today either, so the entry changes no accepted set now -- what
#: it changes is the REASON 37 documents are refused, from a deferral naming a row that
#: claims none of them to the fact above.  The widening it forecloses becomes reachable at
#: the first branch repair: ``_base.applied_schema`` conjoins an enclosing ``type``, which
#: by itself unblocks a branch in 17 of these 41, and without this entry such a document
#: would emit a base that drops its composed bases -- the draw then places a payload the
#: document admits, the class loses the keys those bases carried, and the dump the
#: document re-reads is what reddens (``model_dropped_a_fact``): a red gate rather than a
#: named refusal.
#:
#: **The four names are :data:`nodes.ROOT_SIBLINGS` and are read, not restated**
#: (``adcp-client-python-3be.8``): the parser and this module read exactly these four, in
#: exactly this order, so a second tuple here was one
#: shape written twice -- and the ORDER is the half a membership check would not have
#: caught, since it is what decides the keyword each of these documents is reported on.
ROOT_CONJUNCTS = nodes.ROOT_SIBLINGS

#: What a BRANCH may carry and still be a class this module declares.
#:
#: D6's rule families are NOT listed here and are added per branch by
#: ``compiler.rules_at``, which is what keeps the distinction this module's docstring
#: draws: a branch's ``anyOf`` of ``required`` groups is a RULE on that branch's own
#: class, and a branch's ``oneOf`` of SHAPES is a NESTED UNION, which the parser
#: classifies :class:`nodes.Union` and :func:`_plan` claims off that node's own
#: ``combinator`` field.  One predicate decides which of the two it is
#: (``rules.presence_only``, reached through the compiler because a lowering cannot
#: import a sibling lowering), so there is no second reading for the two to disagree
#: through -- and the combinator is NOT in this set, because a branch that is a union is
#: not "a class this module declares from its own property map" but the recursion the
#: branch loop takes (:class:`Enclosing`).  A keyword claimed by the SHAPE the parser
#: found is claimed at the call, beside the screen, exactly as ``lower/const.py`` claims
#: a const node's own facts.
#:
#: ``const`` and ``allOf`` are both in the set for ``ROOT_CLAIMS``'s reason, and
#: neither because this module lowers one: left out, the keyword screen reports them
#: first with the generic "a later D2 row does", and an explicit refusal below says
#: what each actually is.  Attribution is the point of a refusal report.
#:
#: ``const`` at the BRANCH node pins the branch's whole VALUE, so the branch is a
#: scalar and the refusal that says so is :func:`_plan`'s ``type`` check.  The generic
#: deferral pointed at a row that already exists (D2's ``const`` row is
#: ``codegen.lower.const``, reached for every PROPERTY of a branch), which sent the
#: reader looking for the wrong thing.  Measured: 1 document,
#: ``core/start-timing.json``, whose two branches are a ``const`` and a
#: ``format: date-time``, both scalars.
#:
#: ``allOf`` at the BRANCH node is a conjunct list the branch's own pointer addresses,
#: so unlike the root case it is genuinely lowerable -- and it IS lowered:
#: :func:`lower_union` hands such a branch to ``lower.composition.lower_composition`` with the
#: union base as ``bases``.  The keyword is in this set so the screen admits it; the
#: dispatch at the bottom of :func:`lower_union` is what reads it.
#:
#: ``enum`` is here for ``const``'s reason exactly, and the module docstring already
#: lists an ``enum`` branch among those that have no subclass to give: it pins the
#: branch's VALUE SET, so there is no property map to declare a class from, which makes
#: it a scalar branch and :func:`_plan`'s ``type`` check the refusal that says so.
#: Measured over all 126 union roots of this bundle: **2 branches carry an ``enum`` and
#: both state ``type: "string"``** -- ``core/geo-place-system.json#/anyOf/0`` and
#: ``core/geo-place-type.json#/anyOf/0``.  Left out of this set, both were reported on
#: ``enum`` with ``DEFERRED_TO_A_LATER_ROW``, because ``compiler.check_keywords`` walks
#: ``sorted(node)`` and reaches ``enum`` before the ``type`` check below -- the
#: identical misattribution :data:`ROOT_CLAIMS` measured at 55 of 156 and fixed the
#: same way, and a deferral promising a row for a branch shape this module refuses by
#: design.
BRANCH_CLAIMS = frozenset(
    {"type", "properties", "required", "additionalProperties", "const", "enum", "allOf"}
)

#: The keywords of :data:`BRANCH_CLAIMS` that §5's arm order classifies a node on BEFORE
#: it reads ``properties``, so a branch stating one of them beside ``properties`` is not
#: an ``Object`` node and the class row cannot read it.  ``allOf`` is not here: a
#: composing branch has its own arm, which takes the node as a :class:`nodes.Base`.
_CLASSIFIED_BEFORE_AN_OBJECT = frozenset({"$ref", "enum", "const"})


#: The two union keywords, in the order a root carrying one is read -- READ OFF the
#: declaration's descent column rather than named: a union keyword is one whose
#: subschemas occupy a BRANCH, which is what a union IS.
UNION = tuple(
    k
    for k, p in keywords.descends_at(Position.ROOT).items()
    if p is Position.BRANCH
)


def keyword(doc: dict) -> str | None:
    """The union keyword at this document's ROOT, or ``None``.

    ONE reading, and it lives HERE because the DISPATCH SELECTOR
    (``populations.union_root``) is built on it: the selector is this step's population
    test, so a row cannot claim a document its lowering reads differently.  The lane
    had this function in ``codegen.bundle`` and the lowering importing it from there,
    which D13's import rule forbids -- a lowering imports ``compiler`` and
    ``refusal`` and nothing else of this package -- so the dependency is inverted and
    ``bundle`` reads this, the way ``states_an_object_rule`` reads
    ``rules.presence_only``.

    A root carrying BOTH keywords would be ambiguous; the bundle has 0 of them and
    the keyword check below refuses one anyway, because the first would be handled
    and the second left unmentioned.

    **This answers "which keyword", not "is this document step 5's".**  A combinator
    of ``required`` GROUPS carries one of these keywords and is a RULE on one class
    (D6, step 7) rather than a union: a branch declaring no property has no shape to
    subclass, which :func:`_plan` refuses by name.  Which ROW owns such a document is
    a fact about the selectors and is decided in ``populations.union_root``, where both
    steps' readings can be consulted -- a lowering imports ``compiler`` and
    ``refusal`` and nothing else of this package (D13), so it cannot read step 7's.
    """
    return next((kw for kw in UNION if isinstance(doc.get(kw), list)), None)


# --------------------------------------------------------------------------- #
# D3: which rule names a branch
# --------------------------------------------------------------------------- #
def pins(props: Any) -> dict[str, Any]:
    """Every property of a property map that is pinned to a ``const``.

    ONE reading, and two things read it: §4 "Names"'s second branch-naming choice -- the
    ``const`` a branch pins on the discriminating property (:func:`_const_pins`) -- and
    §4's first dispatch source (:func:`discriminator`).  They are the same question asked
    of the same map -- "which key does this branch pin, and to what" -- and a second
    reading is how a class could come to be NAMED after a key the union does not dispatch
    on.

    A SCALAR pin only.  An object or an array ``const`` is refused by §5's ``const`` row
    at the property itself, and a value that is not hashable has no place in the
    distinctness test :func:`discriminator` runs, so it is not a pin here either.

    **This is NOT §4's third-source reading any more, and the two questions are
    different** (``adcp-client-python-10l.102``, §4's first separator reading SETS as of
    2026-10-29).  This one asks "which ``const`` does the branch SPELL", because a name
    and a ``Field(discriminator=…)`` are both built out of a value the branch writes
    down; :func:`value_sets` asks "which values does the branch ADMIT for each key",
    which a multi-member ``enum`` and a ``not`` over one also answer and neither of which
    spells a single value to name a class after.  Keeping them apart is what lets the
    separator read a set without ``PostalCountrySystemPlz`` becoming a class named after a
    three-member ``enum``.
    """
    if not isinstance(props, dict):
        return {}
    return {
        k: v["const"]
        for k, v in props.items()
        if isinstance(v, dict) and isinstance(v.get("const"), (str, bool, int))
    }


@dataclass(frozen=True)
class ValueSet:
    """The values a branch admits for one key: a set, or the COMPLEMENT of a set.

    §4's third dispatch source, first separator, as of 2026-10-29: "**disjoint value
    SETS** … An `enum` is a set of pinned values and a `not: {"enum": [...]}` is its
    complement, so two branches whose sets do not intersect are disjoint for the same
    reason two different `const`s are — the single-value case is the one-member set."

    Two fields and not two classes, because :func:`disjoint` has to answer for all four
    pairings and a reader comparing a positive set with a complement wants both facts in
    one value.
    """

    #: The values named, which is what the instance's value must be IN (``complement``
    #: false) or must NOT be in (``complement`` true).
    values: frozenset
    #: Whether :attr:`values` is the admitted set or the refused one.
    complement: bool = False


def value_sets(props: Any) -> dict[str, ValueSet]:
    """For each key this property map constrains to a value set, that set.

    §4's first separator reads these and :func:`pins` does not: a ``const`` is the
    one-member set, an ``enum`` of scalars is the set it lists, and a ``not`` over either
    is that set's complement.  Nothing else contributes -- a bound, a pattern or a
    ``$ref`` constrains the value without naming the values, so there is no set to
    intersect and the key says nothing about disjointness.

    **Scalars only, for :func:`pins`' reason**: the members have to be comparable by
    equality and hashable for the intersection below to mean anything, and §5's ``const``
    and ``enum`` rows already refuse an object or an array member at the property itself.
    A member list containing one non-scalar contributes NOTHING rather than its scalar
    part -- a partial set would claim disjointness the document does not state, which is
    the direction §4 forbids ("admitting a union on an unproven disjointness is the defect
    this source exists to avoid").

    ``core/postal-country-system.json`` is the measured case and it needs three of the
    four readings at once: nine branches pin ``country`` to a ``const`` or to
    ``{"enum": ["DE", "CH", "AT"]}``, and the tenth states
    ``{"not": {"enum": ["US", "GB", …]}}`` -- the complement of the union of the other
    nine.
    """
    if not isinstance(props, dict):
        return {}
    out: dict[str, ValueSet] = {}
    for key, declaration in props.items():
        if not isinstance(declaration, dict):
            continue
        for node, complement in ((declaration, False), (declaration.get("not"), True)):
            if not isinstance(node, dict):
                continue
            named = bundle.named_values(node)
            if named is not None:
                out[key] = ValueSet(named, complement)
                break
    return out


def _spell(one: ValueSet) -> str:
    """One value set, for the sentence a separator returns.

    The refusal and the report both quote this, so "none of" is spelled once: a reader of
    "``country`` is constrained to disjoint value sets" has to be able to see WHICH sets,
    and a complement read as a plain set is the one way that sentence misleads.
    """
    members = sorted(one.values, key=repr)
    return ("none of " if one.complement else "") + repr(members)


def disjoint(one: ValueSet, other: ValueSet) -> bool:
    """Do these two value sets share no value?

    The four pairings, and the asymmetric one is the point of the ``not`` reading:

    * two POSITIVE sets are disjoint where they do not intersect -- which for two
      one-member sets is the single-value separator this generalises;
    * a POSITIVE set and a COMPLEMENT are disjoint where the positive set is CONTAINED in
      the complemented one: every value the first admits is a value the second refuses.
      ``{"const": "US"}`` against ``{"not": {"enum": ["US", "GB"]}}`` is that case;
    * two COMPLEMENTS are NEVER reported disjoint.  Each admits everything outside a
      finite set, and whether the two finite sets cover the value space is not something
      the branches state -- so §4's "a pair the derivation cannot separate is treated as
      overlapping" applies, and reporting them disjoint would be the unproven disjointness
      that rule exists to refuse.
    """
    if one.complement and other.complement:
        return False
    if one.complement:
        return other.values <= one.values
    if other.complement:
        return one.values <= other.values
    return not (one.values & other.values)


def _const_pins(props: Any) -> tuple[Any, ...]:
    """Every ``const`` a branch pins, in the order the document writes the keys.

    **§4, "Rung 2 reads EVERY pin the branch states" (decided 2026-10-29.)**  This read
    ONE pin -- the root's ``discriminator.propertyName`` where it declared one, else the
    branch's single pinned property, else nothing -- and "else nothing" sent the five most
    heavily identified branches of the bundle to their index: ``core/postal-country-system
    .json``'s ``/anyOf/4`` through ``/anyOf/8`` each pin two and took ``Branch4`` through
    ``Branch8``.  Reading them all gives ``FRCodePostal``, ``AUPostcode``, ``BRCep``,
    ``INPin`` and ``ZAPostalCode``, and the four single-pin branches keep ``US``, ``GB``,
    ``CA`` and ``Plz``, because one pin in key order is that one pin.

    **The order is the DOCUMENT's and the map is never sorted.**  That is the whole reason
    the one-pin reading declined to choose: taking the alphabetically first of two would
    make a public symbol a function of spelling.  Document order is a fact of the
    document, so it is a reading and not a choice -- and :func:`pins` preserves it,
    because it comprehends over ``props.items()``.

    **``discriminator.propertyName`` IS NOT AN INPUT, and the parameter is gone rather
    than ignored.**  The section says "in the order the document writes the keys" with no
    clause for a nominated key, and its only other sentence about the discriminator is
    that the rung is "not narrowed to unions that derive a dispatch discriminator" --
    which is about which unions the rung SERVES.  So the keyword's whole role is §4's
    FIRST DISPATCH SOURCE (:func:`discriminator`, :func:`dispatch_key`) and it names
    nothing: a union that declares one and a union that does not derive the same branch
    names from the same pins.  Taking the parameter and not reading it would leave a
    caller believing it decided something, so it is dropped from this function and from
    :func:`_naming_facts` with it.  An earlier draft of this row put the nominated pin
    FIRST and the rest after; measured over the portable set that reordering moved **0**
    names, so nothing grades it and nothing of the bundle depends on it either way.

    ``props`` is the branch's OWN property map, or -- for a bare ``$ref`` branch -- the
    map it inherits from its target (:class:`Branch`).  A ``$ref`` branch's fields come
    from the target by §4's own sentence, so its pin does too: read off the branch node
    instead, every such branch pins nothing and that naming choice would be dead at the
    exact position §4 names it for.

    **It reads the declaration and hands a FACT to ``lower/names.py``**, which is the
    seam §6 draws: the reading stays in a module ``MAY_READ_A_DECLARATION`` names, and
    which of §4's three facts wins is the naming pass's (``names.branch_identity``).
    """
    return tuple(pins(props).values())


def _requires_one_of(branch: Any) -> tuple[str, ...]:
    """The keys a branch requires ONE LEVEL DOWN: a nested ``anyOf``/``oneOf`` whose members
    state requiredness and nothing else.

    **The fact is WHICH KEYS the branch's requiredness ranges over**, and §4 rung 3 reads
    the top-level ``required`` set alone -- correctly, because that is the branch's own
    declaration.  A branch stating

    ::

        {"properties": {...}, "anyOf": [{"required": ["timezone_modes"]},
                                        {"required": ["time_granularity"]}]}

    requires one of two keys and says so as plainly, one level down.  **MEASURED, and it is
    the whole reason this function exists**: ``core/targeting-overlay-requirements.json#
    /definitions/daypartRequirement/anyOf/1`` is that node on bundle 3.3.  On 3.2 it stated
    ``required: ["timezone_modes"]`` at its top level and rung 3 named it
    ``DaypartRequirementTimezoneModes``; 3.3 added ``time_granularity`` and moved the
    requiredness into the nested ``anyOf``, so every rung answered nothing, the branch fell
    back to the union's own derived name, both positions of the union derived
    ``TargetingOverlayRequirementsDaypartRequirement``, and the document refused on
    ``title`` with five more chained behind it.

    **IT IS A FALL AND NOT A FIFTH IDENTITY RULE**, which is ``lower.names``'s decision and
    carries the measurement for it (``names._requirement_rung``,
    ``names.REQUIREMENT_IS_THE_FALL_OF_LAST_RESORT``): read as an identity rule this renames
    two classes bundle 3.2 ships and that collide with nothing.  So this hands over a FACT
    and the pass decides where in the ladder it sits, which is §6's seam exactly as
    :func:`_const_pins` draws it.

    **WHAT IS READ, and every clause of the narrowing is load-bearing.**  A nested
    ``anyOf``/``oneOf`` contributes its members' ``required`` keys exactly when EVERY member
    is a mapping stating ``required`` ALONE, over keys the branch itself DECLARES:

    * **every member, or none of them.**  A member stating nothing requires nothing, so the
      combinator as a whole then requires nothing and a union over the rest would name the
      branch after keys it does not require;
    * **``required`` alone.**  A member stating anything beside it -- a ``properties``, a
      ``const``, a second combinator -- is a subschema in its own right and its ``required``
      is a fact about that subschema, not about this branch;
    * **a CONDITIONAL is never read.**  The same 3.3 node states
      ``allOf: [{if: {required: ["iana_timezones"]}, then: {...}}]``, and ``iana_timezones``
      is not required -- it is the antecedent of an implication.  ``if``/``then`` members
      fail the "``required`` alone" clause, which is how one condition covers both;
    * **over keys the branch DECLARES.**  A ``required`` naming a key the branch states no
      ``properties`` entry for says nothing about the branch's own fields, and a node with
      no property map at all is not the shape this reads -- which is also what keeps the
      reading off the 274 ``not`` and ``if``/``then`` nodes of bundle 3.2 that state a
      bare ``required`` list (measured: 295 nodes without this clause, 21 with it);
    * **where the branch states ``required`` ITSELF, nothing is read.**  Rung 3 answers
      there and this is the reading for requiredness stated ELSEWHERE, so a branch that
      declares its own set has one answer about it and not two.

    ``anyOf`` and ``oneOf`` both, because "at least one of these keys" and "exactly one of
    these keys" are the same fact about WHICH keys the node's requiredness ranges over, and
    rung 3 reads the key set.  ``allOf`` is not read: a conjunct's ``required`` holds
    unconditionally and ``lower/composition.py`` is what resolves a conjunct, so reading it
    here would be a second reading of a composition.

    **It reads the declaration and hands a FACT to ``lower/names.py``**, which is §6's seam
    and :func:`_const_pins`' own arrangement: which fact wins and how it is spelled stay in
    the naming pass.
    """
    if not isinstance(branch, Mapping):
        return ()
    if isinstance(branch.get("required"), list):
        return ()
    declared = branch.get("properties")
    if not isinstance(declared, Mapping):
        return ()
    out: list[str] = []
    for keyword in ("anyOf", "oneOf"):
        members = branch.get(keyword)
        if not isinstance(members, list) or not members:
            continue
        if not all(
            isinstance(m, Mapping)
            and set(m) == {"required"}
            and isinstance(m["required"], list)
            and all(isinstance(k, str) and k in declared for k in m["required"])
            for m in members
        ):
            continue
        for member in members:
            out.extend(member["required"])
    return tuple(dict.fromkeys(out))


def _naming_facts(branch: Any, props: Any, inherits: Inherited | None = None) -> Any:
    """The DECLARED facts §4 "Names"'s branch rules read, off one branch's declaration: the
    four identity rules' and the LAST rung's (:func:`_requires_one_of`).

    One reading for the two positions a branch is named at, so a root branch and a nested
    one cannot come to read one declaration differently.

    §4's fifth rule reads a fact of the branch's POSITION and not of its declaration --
    its index among the branches -- so the caller records that one, and only where the
    branch is a class needing a name of its own (:attr:`names.Branch.index`).

    **The fourth fact is the bare ``$ref`` target's SYMBOL** (:attr:`names.Branch.target`),
    taken off the resolution this module already did rather than resolved again: §4's
    fourth rung reads "the TARGET's own derived name" and :class:`Inherited` is "the
    SYMBOL, which is the branch's second base".  A LOCAL target's slot holds a POINTER
    until ``lower/names.py``'s ``assign`` runs, so only an identifier is handed over --
    the naming pass has this module's own convention for telling a pointer from a name and
    a rung handed a pointer would spell one.
    """
    title = branch.get("title") if isinstance(branch, Mapping) else None
    required = branch.get("required") if isinstance(branch, Mapping) else None
    described = branch.get("description") if isinstance(branch, Mapping) else None
    stated = branch.get("properties") if isinstance(branch, Mapping) else None
    typed = branch.get("type") if isinstance(branch, Mapping) else None
    symbol = inherits.symbol if inherits is not None else None
    return names.Branch(
        parent="",
        title=title if isinstance(title, str) and title else None,
        pins=_const_pins(props),
        required=tuple(required) if isinstance(required, list) else (),
        # **The sixth and seventh DECLARED facts**, which §4's last two candidates read:
        # the branch's own ``description`` and the keys of its own ``properties`` map. Both
        # are read off the branch's declaration and not off ``props`` -- ``props`` is the
        # resolved property map and carries a bare ``$ref`` branch's TARGET's keys, which
        # would name the branch after the thing it references rather than after itself, and
        # candidate 4 already answers that branch from the target's symbol.
        description=described if isinstance(described, str) and described else None,
        properties=tuple(stated) if isinstance(stated, Mapping) else (),
        scalar_type=typed if isinstance(typed, str) and typed else None,
        # **The fifth DECLARED fact: requiredness the branch states ONE LEVEL DOWN**
        # (:func:`_requires_one_of`).  Read off the top level alone the reading went silent
        # for a branch whose requiredness the document states in a nested ``anyOf``, which
        # is what refused ``core/targeting-overlay-requirements.json`` on bundle 3.3.
        requires_one_of=_requires_one_of(branch),
        target=symbol if symbol and symbol.isidentifier() else None,
    )


def dispatch_key(node: nodes.Union) -> str | None:
    """``discriminator.propertyName`` where the union declares one, read ONCE.

    The keyword CONSTRAINS NOTHING (§6: "Nothing on the class.  It names a branch where
    that branch pins more than one ``const``, and separately it CONFIRMS a dispatch key
    the branches already state -- it does not establish one"), so the table admits it at
    every position and the parser puts it in :attr:`nodes.Base.annotations`.  Two
    readings want it -- §4 "Names"'s ``const`` choice and §4's first dispatch source --
    and they are the same question about the same node, so it is read here and passed.
    """
    named = (node.annotations.get("discriminator") or {}).get("propertyName")
    return named if isinstance(named, str) else None


# **§4 "Names"'s three branch rules are ``codegen/lower/names.py``'s now** (§14 step 7,
# and §7's "naming is a pass over the module").  ``branch_identity`` and ``branch_name``
# read a branch's own DECLARATION -- its title, the ``const`` it pins on the dispatch
# property, its sorted ``required`` set -- and this row records those inputs as a
# ``names.Branch`` hop instead of deriving a name from them: the declaration, the
# dispatch property, the property map the readings range over (the branch's own, or the
# TARGET's for a bare ``$ref`` branch), and whether a branch with no identity REFUSES
# (a root union, which declares one class per branch) or falls back to the union's own
# derived name (a nested union, where a branch that lowers to an annotation needs none).
#
# :func:`_const_pins` went with them and ``names._const_pins`` is the one reading of a
# branch's pin.  What stays here is :func:`pins`, which §4's DISPATCH derivation reads
# across every branch at once -- a different question from naming one branch, and the
# one this module owns.


# --------------------------------------------------------------------------- #
# the lowering
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Inherited:
    """The class a bare ``$ref`` branch's fields come from, and the fields themselves.

    Two things come out of resolving such a branch and both are needed before any class
    is declared: the SYMBOL, which is the branch's second base, and the property map,
    which is where §4 "Names"'s ``const`` choice and §4's dispatch derivation read the
    ``const`` pin.  Carried together because they are one resolution -- asked twice, the
    second ask is a second reading of what a ``$ref`` names.

    **A THIRD THING COMES OUT OF THE SAME RESOLUTION WHERE THE TARGET DECLARES NO FIELD
    SET OF ITS OWN**: its BRANCHES, because §4's union row then DISTRIBUTES the branch
    over them and the distribution needs each one's symbol, its :class:`compiler.Shape`
    and §4's naming facts (:class:`compiler.TargetBranches`).  ``None`` at every target
    a branch can stand two bases on, so the PRESENCE of this field is "this branch
    distributes" -- stated once, by the resolution, rather than re-derived from the kind
    and the shape at each reader.
    """

    symbol: str
    shape: compiler.Shape
    #: §4's union row at a target that is a DISPATCH ROOT declaring nothing of its own:
    #: "the target, which supplies the fields" supplies none.  :func:`_inherited` carries
    #: the condition and why it is the target's own FIELD SET and not whether it
    #: dispatches.
    distributes: compiler.TargetBranches | None = None


@dataclass(frozen=True)
class Enclosing:
    """The union base a NESTED union's own base subclasses, and what that base declares.

    §5's ``oneOf``/``anyOf`` cell gives the base-plus-branches shape "at a union in ANY
    position", and a union sitting at a BRANCH of another union is the one position where
    that answer is reached with a class already waiting above it: §4 makes a branch of a
    root union a CLASS whose base is the union base, because that is what
    ``isinstance(payload, Base)`` is.  So the nested base is declared with this one as
    ``bases`` and this one's :class:`compiler.Shape` as ``inherits``, which is exactly the
    pair the branch loop's other three arms already hand their readers -- one reading of
    "what a branch of this union inherits", whichever shape the branch turns out to be.

    **The MIXIN is not this carrier's business, and that was a mistake this held once.**
    The enclosing base already carries ``BranchDispatchMixin``, so naming it beside this
    base would put a class before its own subclass -- but that is a fact about the BASE
    LIST and not about the route, and :func:`lower.composition.dispatching_bases` is the one
    reading of it (§5, decided 2026-10-29).  Keyed to the carrier instead, the suppression
    missed a nested union that reaches ``lower_union`` through the DISPATCH rather than
    through the branch loop below, and ``core/postal-area.json`` emitted a module that
    does not import.  The nested base inherits the hook with its own ``_branch_models``
    either way, which is what makes a payload reaching the outer arm dispatch again
    inside it.

    What is LEFT here is the half no base list states: the enclosing base's
    :class:`compiler.Shape`, so a property both declare takes §2's restatement rule
    instead of this base shadowing the field.  That is why the carrier survives the rule
    rather than being replaced by it.
    """

    #: The enclosing union's base, by POINTER until ``lower/names.py`` binds it (§7).
    base: ir.TypeRef
    #: What that base declares, read off the record ``declare_object`` wrote for it --
    #: :func:`lower_union`'s own ``base_shape``, for :attr:`Branch`'s reason.
    shape: compiler.Shape


@dataclass(frozen=True)
class Branch:
    """One branch's decided class: its name, its node, and what it inherits.

    It carried a third field -- a per-property type this module had already decided,
    for the ``const`` on the discriminating property -- and that is gone with
    ``_literal``: D2's ``const`` row is ``codegen.lower.const`` now and the walk
    reaches it for every node, so a branch's properties are decided the way every
    other object's are.

    ``inherits`` is ``None`` for a branch that declares its own fields and the resolved
    target for a bare ``$ref`` branch (§4's two bases).  :attr:`properties` is the one
    place the difference is read, so nothing downstream asks which kind of branch this
    is in order to find its property map.

    **It carries no name at all now** (§14 step 7).  It had one, written by a ``_named``
    pass once every branch was planned, and the sequencing that pass existed for is the
    whole reason naming is a pass over the MODULE: §4 "Names"'s ``const`` choice reads the
    pin that §4's dispatch derivation also reads, so a root with no derivable dispatch has
    to be reported on the dispatch -- not on whichever branch happens to be the first with
    no title.  Measured on ``core/requirements/asset-requirements.json``, whose 12 bare
    ``$ref`` branches have no title and no pin: named first, it refuses on ``title`` at
    ``/anyOf/0`` with "this branch has no identity", which names the symptom.  With the
    names assigned AFTER the walk the ordering holds by construction: this row reports the
    dispatch and ``lower/names.py`` reports the identity.
    """

    pointer: str
    #: The branch's DECLARATION, which is what §4 "Names"'s three rules and §4's dispatch
    #: derivation read -- a title, a ``const`` pin, a ``required`` set
    #: (:attr:`nodes.Union.branch_raw`, the one carrier §6 keeps at that level).
    node: Any
    #: The branch as the PARSED node the class rows take, at BRANCH, already told what
    #: its enclosing union knows about it (:attr:`nodes.Union.branches`).
    parsed: nodes.Node
    inherits: Inherited | None = None
    #: The names this branch forbids ONE AT A TIME (:func:`forbidden_names`, over
    #: ``compiler.Rules.forbids``), which is §4's third dispatch source read in the idiom
    #: §4 itself names: "each branch forbidding a name the other requires".
    #: ``frozenset()`` for a bare ``$ref`` branch, for :func:`closures_of`' reason -- a
    #: ``not`` is a fact about the NODE, the node here is the reference, and
    #: ``compiler.Shape`` carries the target's properties and ``required`` and not its
    #: rules.
    forbids: frozenset[str] = frozenset()

    @property
    def properties(self) -> Any:
        """The property map this branch's fields come out of: its own, or the target's."""
        return self.node.get("properties") if self.inherits is None else self.inherits.shape.properties


def guaranteed(planned: Sequence[Branch], root_required: Collection[str]) -> frozenset[str]:
    """The keys the document guarantees are PRESENT in every instance this union admits.

    §4's first dispatch source is a total function from the instance to one branch, and a
    key the document lets an instance omit is not one.  Two entailments give the
    guarantee and this reads both, because either alone is incomplete on this bundle:

    * the key is in the ROOT's own ``required``.  §4: "Every keyword beside the
      combinator compiles onto the base, and every branch inherits it" -- draft-07
      applies a root's ``required`` to the same instance every branch describes, so a key
      the root requires is present in every instance the union admits whatever a branch
      says about it.  ``creative/preview-creative-response.json``'s
      ``#/oneOf/1/properties/results/items`` is the bundle's one case: both branches pin
      ``success`` and NEITHER requires it, and the root's ``required: [success,
      creative_id]`` is what makes the pin a discriminator.
    * every BRANCH requires it (:func:`requires`, which reads the ``required`` inside an
      ``allOf`` conjunct and a bare ``$ref`` branch's target as well).  That is the other
      83 of the 84 roots that derive a key.

    **``required`` is read and the ``oneOf`` entailment is NOT, and that is a correction
    to §4 rather than an omission.**  §4 says "a ``oneOf`` whose branches pin distinct
    values requires the key by implication -- absent, the instance matches several
    branches and ``oneOf`` admits none".  It does not: an absent key satisfies every
    branch's pin VACUOUSLY, so the instance matches the branches whose OTHER constraints
    it satisfies, and where that is exactly one ``oneOf`` admits it with the key still
    absent.  ``oneOf: [{properties: {k: {const: "a"}}, required: ["x"]}, {properties: {k:
    {const: "b"}}, required: ["y"]}]`` admits ``{"x": 1}``, which carries no ``k``.  So
    the implication is not an entailment, and reading it would re-admit exactly the
    undefined function this predicate exists to exclude.  It is also unnecessary: the one
    site §4 wrote it for is the ``success`` row above, whose guarantee is the root's own
    ``required``.
    """
    required = [requires(p) for p in planned]
    return frozenset(root_required) | frozenset.intersection(*required)


def discriminator(
    planned: Sequence[Branch], named: str | None, root_required: Collection[str] = ()
) -> str:
    """§4's FIRST dispatch source: the property whose ``const`` selects the branch.

    DERIVED FROM THE BRANCHES, never from the keyword.  A union whose branches each pin
    one shared property to a DISTINCT ``const`` dispatches on that property whether or
    not the document declares ``discriminator``, and a declared keyword the branches do
    not confirm is not a dispatch source -- ``core/format.json``'s asset union is the
    case that proves the first half (12 branches pinning ``asset_type``, no keyword
    declared) and the second is what keeps a stale keyword from naming a property only
    some branches pin.

    Three clauses, and the third is the one that makes the key DETERMINE the branch
    rather than merely be pinned on it:

    * SHARED -- every branch pins it.  A property only some branches pin cannot route a
      payload that carries one of the others.
    * DISTINCT -- the branches' values for it are pairwise different.  Two branches
      pinning one property to one value are not told apart by it, and pydantic refuses
      such a union at class-build time rather than at validation.
    * GUARANTEED PRESENT -- the document admits no instance that omits it
      (:func:`guaranteed`).

    **PINNING IS NOT DETERMINING, and the third clause is the whole of the difference**
    (§4, decided 2026-11-02: "A ``const`` every branch pins on one shared property AND
    every branch REQUIRES").  A discriminator is a total function from the instance to
    one branch; a pin on a key a branch lets an instance OMIT determines nothing when the
    key is absent, so such a key is not a discriminator and this source does not apply --
    the union falls to source 3.  Pydantic raises ``PydanticUserError: needs field <key>
    to be of type Literal`` on an ``Optional[Literal[...]]`` discriminator for exactly
    that reason; it is refusing an undefined function, not imposing a limitation of its
    own, and there is nothing to work around.  Reading the key ourselves in
    ``BranchDispatchMixin._dispatch`` fails identically: an absent key cannot be read.

    **The first two clauses and the three agree wherever the pinned key is guaranteed**,
    which is 83 of the 84 roots that derive a key here, so testing the weaker predicate
    passed nearly everywhere and failed only on
    ``media-buy/refine-proposals-response.json`` -- whose ``/anyOf/0`` pins ``status`` to
    ``completed`` without requiring it while ``/anyOf/1``'s target requires it, so every
    ``RefineProposalsResponse.model_validate`` raised before validating any payload
    (``adcp-client-python-82m.23``).  That near-agreement is why the clause is named here
    rather than patched in silently: the weak reading looks right in every case a reader
    checks by hand.

    ``discriminator.propertyName`` is READ where the branches confirm it, and it is read
    first: a document declaring one has said which of several confirmed candidates it
    means, and ignoring it would make the choice a function of spelling (``sorted``).
    Where the branches confirm exactly one candidate it is the answer with or without
    the keyword.  Where they confirm several and the document names none, the choice IS
    a function of spelling and this refuses rather than taking the alphabetically first.
    Measured over the 1,054 portable documents: **no union of this bundle confirms more
    than one candidate** -- 118 calls confirm exactly one and 65 confirm none -- so the
    keyword decides nothing here and no candidate is ever preferred over another.  The
    requiredness clause is therefore a FILTER and not a tie-break: it keeps the one
    candidate or it drops it.

    **Empty IS returned, and it means "this root has no KEY to dispatch on".**  It does
    not mean the root has no dispatch: §4's third source is the branches being pairwise
    disjoint, which needs no key, and :func:`overlapping` is what asks that question of
    the same branches.  So an empty answer here is a question handed on rather than a
    refusal, and the refusal that does fire belongs to the third source.  Measured over
    the 1,054 portable documents: 8 roots reach that hand-off, 6 of them are disjoint and
    emit, and 2 overlap.  ``refine-proposals-response``'s root is the sixth: its
    branches' ``required`` sets are disjoint (``[results, products]`` against ``[status,
    task_id]``), so source 3 separates them and a plain union dispatches by the payload.
    """
    maps = [pins(p.properties) for p in planned]
    shared = set.intersection(*(set(m) for m in maps)) & guaranteed(planned, root_required)
    candidates = sorted(k for k in shared if len({m[k] for m in maps}) == len(maps))
    if named is not None and named in candidates:
        return named
    if len(candidates) == 1:
        return candidates[0]
    return ""


def applied_type(node: nodes.Union, i: int) -> Any:
    """The ``type`` the document applies to branch ``i``, which is not always its own.

    ``_base.applied_schema`` is the one reading of that, and it is the reading the
    SCHEMA half of every graded pair uses: a root ``type`` asserts about the same
    instance every branch sees, so a branch stating none of its own has the root's --
    which for ``core/macro-bearing-url.json`` is the difference between three typeless
    branches and three string branches.

    **Read off the two fields the parser assigned, which is that function's own rule at
    this hop**: the branch's OWN word always wins (``applied_schema``: "a node declaring
    ``string`` under a root declaring ``object`` keeps ``string``"), then the union's own
    ``type`` where it states a word, then whatever an enclosing node applies to the union
    -- :attr:`nodes.Base.applied`, which the parser read off
    ``bundle.constrained_to_object``, the same function over the one node walk.  So there
    is one rule and the walk cannot come to disagree with the schema half about it.
    """
    branch = node.branch_raw[i]
    if isinstance(branch, Mapping) and "type" in branch:
        return branch["type"]
    if isinstance(node.word, str):
        return node.word
    return node.branches[i].applied


def states_a_scalar_instance(node: nodes.Union) -> bool:
    """Does the document say its instance is a SCALAR?  That is what makes a union root
    an alias rather than a base plus subclasses.

    Every branch of a draft-07 combinator is applied to the SAME instance, so a branch
    declaring a non-object type is the document stating what that instance is -- for the
    whole document, and not for one branch.  A root that says so is a root SCALAR, and
    D2's row for one is "a root scalar or mapping -> a module-level alias"
    (:func:`_alias`), never a base plus subclasses: there is no class for a string to be
    an instance of.

    **Asked of a DECLARED type, and not of the absence of a property map.**  That
    distinction is the one a first cut of this got wrong, and the measurement is what
    caught it: a bare ``$ref`` branch declares no property map either, so "no branch can
    be a class" also claimed ``core/assets/asset-union.json`` and
    ``core/pricing-option.json`` -- two roots whose branches reference OBJECT documents,
    which the class path refuses for a reason of its own (:func:`_plan`) and which this
    row has no business re-deciding.  Measured over the portable population: the loose
    reading moved both documents' refusal, and this one moves neither.
    """
    return any(
        applied_type(node, i) not in (None, "object") for i in range(len(node.branches))
    )


def declares_a_class(node: nodes.Union, i: int) -> bool:
    """Can this branch be a CLASS?

    Two clauses, and each is a clause of :func:`_plan`'s own reading rather than a
    second one: a branch whose applied ``type`` is not an object cannot be a class
    whatever else it states, and a branch declaring neither a property map nor a
    conjunct list has no shape for a class to have.

    It is asked BESIDE :func:`states_a_scalar_instance` rather than instead of it,
    because a root MIXING a declared scalar branch with a property-map branch is
    neither shape -- no alias holds a class, and no base is a string -- and it must not
    silently take either.  Such a root keeps the class path, where the scalar branch's
    own ``type`` check refuses it by name and pointer.  Measured over the 1,054 portable
    documents: of the 126 ``populations.union_root`` claims, **0 mix the two**, so this guard
    moves no document today and is what makes the first one that appears loud.
    """
    branch = node.branch_raw[i]
    if not isinstance(branch, Mapping):
        return False
    if applied_type(node, i) not in (None, "object"):
        return False
    return "properties" in branch or "allOf" in branch


def _alias(node: nodes.Union, mod: compiler.Module) -> str | Refusal:
    """D2's module-level alias for a union root whose branches are all annotations.

    The root's name binds an ``Annotated`` alias over the branches' own union, and the
    module carries the same two halves ``emit._scalar_root`` gives a plain scalar root
    -- the ``SchemaRef`` and the bound ``strict_validate`` -- because §4 says a root
    scalar has no class to carry the second and so binds a module-level function over
    the first.  ``compiler.declare_alias`` is that shape and this adds nothing to it.

    **The TYPE is :func:`_arms`'s, unchanged.**  ``A | B`` over the branches is what a
    union below a root already lowers to, and the branches of a root union are the same
    list read the same way; a second reading here is how the two positions come to
    disagree about one document.  The branches are the ones the PARSER built, which
    inherit the root's ``type`` where they state none (:attr:`nodes.Union.word`, handed
    down at the hop) -- the reading ``_base.applied_schema`` already serves the SCHEMA
    half, so the two halves of every graded pair conjoin the same fact.  Read any other
    way the alias is graded against a schema the document does not mean.  This built the
    conjunction as a mapping per branch and handed it back to the dispatch, which is
    exactly the node rewrite §2 names.

    :func:`_arms` and not :func:`nested`, because the SIBLING SCREEN is not this path's:
    a root's own keywords are screened by :func:`lower_union` above, at ROOT, and a
    root's ``type`` is not a sibling of the union in the sense ``nested``'s screen
    refuses -- that screen is about a fact with nowhere to go, and this one has gone into
    every branch.

    **A null branch lands here and the bundle has none.**  ``{"type": "null"}`` decides
    to ``ir.TypeRef("None")`` through the dispatch's own ``Null`` arm, so such a root
    aliases to ``str | None``.  At a root that ``| None`` can only be a fact about the
    TYPE -- there is no key for an absence to be the absence of -- which is the half of
    D4 this row is named for; the other half is the ``| None`` the compiler adds to an
    OPTIONAL PROPERTY, which is a fact about presence and not a claim that the document
    admits an explicit null.  Measured over the 1,054 portable documents: 0 union roots
    carry a ``null`` branch and 57 sites state ``null`` in a ``type`` LIST, every one of
    them below a root.

    **THE KNOWN CEILING THAT STOOD HERE IS CLOSED, AND IT WAS NOT CLOSED BY THIS ROW**
    (re-measured 2026-12-08).  It read: the name handed to :func:`_arms` is the ROOT's own
    symbol, and at a root that symbol is TAKEN -- ``declare_alias`` below declares it -- so
    an untitled ``enum`` branch with no D3 identity takes it anyway and the walk refuses
    the document by name, "two nodes in this document derive the class name ..." at ``/``.
    It named 2 documents, ``core/geo-place-system.json`` and ``core/geo-place-type.json``,
    and deferred them for "a D3 rule for naming an untitled enum branch ... a decision for
    the plan and not for this row".

    **BOTH EMIT, and what closed them is ``lower.enum.resolves_no_name``**: §6 has the union
    TELL its branches ``of_a_root_union``, and "an untitled BRANCH of a root union -> a
    ``Literal`` of the members", so such a branch declares NOTHING and there is no second
    name for the root's to collide with.  Measured over the patched 3.3 bundle, both
    documents emit as ``Literal['geonames', ...] | HTTPSURL``.  The paragraph outlived its
    defect, which is what a sentence recording a refusal does when another row removes the
    refusal and not the sentence.

    **SO THIS POSITION NEEDS NO ``the_union_is_named`` AND IS DELIBERATELY NOT GIVEN ONE**
    (:func:`the_unions_own_name_is_bound`, whose docstring carries the reading).  A root
    DOES bind its own word here, so the precondition is satisfied at ROOT and a disjunct
    for it would be true -- and its population is zero, because :func:`_alias` is reached
    only where no branch ``declares_a_class`` and the ``Literal`` rule takes the remaining
    shape.  An arm with no population and a stale sentence behind it is how a later row
    comes to delete a reachable one, so the fact is stated and the call is left alone.
    """
    decided = _arms(node, mod)
    if isinstance(decided, Refusal):
        return decided
    return compiler.declare_alias(mod, node.pointer, node, decided)


def _why_no_pin(planned: Sequence[Branch]) -> str:
    """What the branches pin, for the refusal that says no dispatch is derivable.

    The refusal has to be actionable without re-running the emitter, and "no shared
    distinct const" is not: the reader needs to know whether the branches pin NOTHING,
    pin different properties, or pin one property to a repeated value.  So the pins
    themselves are reported, which is the measurement the derivation made.
    """
    maps = [pins(p.properties) for p in planned]
    shared = sorted(set.intersection(*(set(m) for m in maps)))
    if not shared:
        return f"the properties each branch pins are {[sorted(m) for m in maps]}"
    return (
        f"every branch pins {shared}, and the values are "
        f"{ {k: [m[k] for m in maps] for k in shared} }"
    )


# --------------------------------------------------------------------------- #
# §4's THIRD dispatch source: branches no instance satisfies twice
# --------------------------------------------------------------------------- #
def demands(plan: Branch) -> frozenset[frozenset[str]]:
    """Each set of names at least ONE of which every instance of this branch carries.

    ``schema.demanded_names`` of its own declaration -- which reads the branch's
    ``required``, the presence combinator it states, and both of those inside any
    ``allOf`` conjunct of it -- or, for a bare ``$ref`` branch, one singleton per name
    the TARGET requires, which is where that branch's fields come from (§4's two bases).
    One reading, beside :attr:`Branch.properties`, which answers the same question about
    the other half of a branch's shape.

    **A SET OF SETS and not a set of names, because a branch's requirement is not always
    one name.**  ``brand.json``'s branch 3 states ``anyOf: [{"required": ["brands"]},
    {"required": ["brand_refs"]}]``, so every instance of it carries one of the two and a
    sibling forbidding both is disjoint from it -- where neither name alone is required.
    A plain ``required: [a, b]`` yields the two singletons ``{a}`` and ``{b}``, which is
    exactly the reading :func:`separates` had before the groups arrived.
    """
    if plan.inherits is not None:
        return frozenset(frozenset({n}) for n in plan.inherits.shape.required)
    return schema.demanded_names(plan.node, Position.BRANCH)


def requires(plan: Branch) -> frozenset[str]:
    """The names this branch requires ON THEIR OWN.

    :func:`demands`' singleton groups, which is what "this key is present in every
    instance" means -- the question §4's FOURTH separator asks of the branch that PINS a
    value (an instance omitting the key satisfies the forbidding branch too, so the pin
    separates nothing).  Read off the one reading rather than off the declaration a
    second time: a branch whose ``required`` sits in an ``allOf`` conjunct requires those
    names just as much, and two readings is how the two separators come to disagree about
    one branch.
    """
    return frozenset(name for group in demands(plan) for name in group if len(group) == 1)


def closures_of(plan: Branch) -> tuple[frozenset[str], ...]:
    """For each view of this branch that FORBIDS every name outside its own property map,
    the names that map declares.

    **It was ``admits_only_what_it_declares`` and answered a BOOLEAN**, which is the name
    for a question about one node; the answer is now one map per closed VIEW of the
    branch, so the name follows the answer rather than outliving it.

    ``additionalProperties: false`` says so, and a ``patternProperties`` beside it takes
    it back for whatever the pattern matches -- so a node carrying one admits names this
    cannot enumerate and is not one of these views.  ``schema.closed_maps`` is the
    reading and it ranges over the branch and its ``allOf`` conjuncts alike, because
    draft-07 conjoins a conjunct with the node that holds it: a conjunct closing the
    instance over its own four properties closes it, whatever the branch states above.

    **ONE ENTRY PER CLOSED VIEW, and the map is that view's own.**  Closure is a fact
    about the NODE: a conjunct stating ``additionalProperties: false`` beside
    ``properties: {a}`` says the instance's members are inside ``{a}``, and the branch's
    other views do not widen that.  So a demanded name outside ANY ONE of these maps is
    a name the branch refuses, and :func:`separates` asks the question of each in turn.

    **A bare ``$ref`` branch yields NONE, and that is §4's own instruction rather than a
    gap this hides.**  Closure is a fact about the node, the branch's node is the
    reference, and ``compiler.Shape`` carries a target's properties and its ``required``
    and not its ``additionalProperties`` -- so the derivation cannot read the target's
    closure from here, and §4 says "a pair the derivation cannot separate is treated as
    overlapping, because admitting a union on an unproven disjointness is the defect this
    source exists to avoid".  Reading it would need ``compiler.Shape`` to carry the fact,
    which is a change to the shared record and not this row's.
    """
    return schema.closed_maps(plan.node, Position.BRANCH)


def forbidden_names(parsed: nodes.Node, raw: Any) -> frozenset[str]:
    """The names this branch forbids ONE AT A TIME, over the branch AND its conjuncts.

    ``compiler.rules_at`` is the one reduction of a ``not`` over ``required`` into
    ``ForbiddenGroups`` (§4's second separator reads the rule the branch already
    carries), and its ``also`` argument is the mechanism that already exists for "the
    other nodes whose rules belong to THIS class, which is what a draft-07 ``allOf``
    conjunct is".  So the widening is the argument, filled from
    ``schema.applies_to_one_instance``, and not a second reduction of the keyword.

    **The measured case.**
    ``account/sync-accounts-request.json#/properties/accounts/items/oneOf`` states its two
    branches' guards as ``allOf`` conjuncts of ``not: {"required": [...]}`` -- four on one
    branch and six on the other, each forbidding a name the other branch requires -- and
    read off the branch node alone each branch forbids NOTHING, so the pair was
    inseparable and the union carried a declaration it had not earned.
    ``brand.json``'s branch 4 is the same idiom with the ``not`` inside ``allOf[0]``
    beside that conjunct's ``type`` and ``properties``.

    ONE reading for the two places a branch is planned -- :func:`_plan` and
    :func:`_undetermined` -- so a root branch and a nested one cannot come to forbid
    different names.
    """
    views = schema.applies_to_one_instance(raw, Position.BRANCH)
    return compiler.rules_at(parsed, *views[1:], position=Position.BRANCH).forbids


def separates(
    a: Branch,
    b: Branch,
    a_type: Any,
    b_type: Any,
    *,
    root_required: frozenset[str] = frozenset(),
) -> str | None:
    """What tells these two branches apart, or ``None`` where nothing does.

    §4's third dispatch source names four separators and all four are here, each
    read off the branches themselves:

    * **one property constrained to DISJOINT VALUE SETS** -- an instance whose value is
      in one set is not in the other, so no instance satisfies both;
    * **a ``required`` name one branch declares and another forbids** -- an instance
      carrying the name fails the forbidding branch and one without it fails the
      requiring branch;
    * **one branch forbidding a VALUE another pins**;
    * **scalar branches of different ``type``**.

    ``a_type`` and ``b_type`` are the ``type`` the DOCUMENT applies to each branch
    (:func:`applied_type`), because a branch stating none of its own has the root's.
    ``root_required`` is what the ROOT requires of every instance, for the same reason --
    §4: "every keyword beside the combinator compiles onto the base, and every branch
    inherits it", so a name the root requires is present in every instance of every
    branch.  The first separator below is the one reading that needs it.

    **THE FIRST SEPARATOR READS DISJOINT VALUE SETS, 2026-10-29**
    (``adcp-client-python-10l.102``).  §4: "An ``enum`` is a set of pinned values and a
    ``not: {"enum": [...]}`` is its complement, so two branches whose sets do not
    intersect are disjoint for the same reason two different ``const``\\ s are -- the
    single-value case is the one-member set."  Reading single values only made
    ``core/postal-country-system.json#/anyOf`` inseparable on 12 of its 45 pairs, every
    one of them involving the branch pinning ``country`` to ``["DE", "CH", "AT"]`` or the
    branch pinning its complement, while all ten branches are pairwise disjoint in fact --
    and that one union was the declaration inlined into 116 of the 235 approximated facts.

    **AND IT IS GATED ON PRESENCE, which the single-value reading never was.**  A
    ``properties`` entry is satisfied by the key being ABSENT, so two branches naming
    disjoint sets for a key neither of them requires are both satisfied by an instance
    carrying no such key -- and reporting them disjoint would be the unproven disjointness
    §4 refuses.  The gate is "present in every instance of one of the two branches":
    :func:`requires` of that branch, plus ``root_required``.  **It costs nothing today and
    that is measured**: over the 1,054 portable documents, 70,446 pairs separate on this
    arm and the key is required by a branch or by the root in every one of them -- and in
    19,520 by the ROOT only, which is why the gate cannot read the branch alone.

    **THE FOUR ARE UNCHANGED AND WHERE EACH ONE IS READ IS WIDER, 2026-10-28**
    (``adcp-client-python-10l.30``).  Measured over the authored unions of 3.2 whose
    branches are all shapes -- 169 of them, 112 with a ``$ref`` branch -- a pass with the
    narrow readings left pairs nothing separated that the DOCUMENTS do separate, in their
    own idiom, one level away from where each reading looked.  Four readings widened and
    no fifth separator added:

    1. **A ``not`` guard reached through an ``allOf``.**  Draft-07 conjoins a conjunct
       with the node that holds it, so a ``not`` a conjunct states forbids a name for the
       branch.  ``schema.applies_to_one_instance`` is the descent and
       ``compiler.rules_at``'s ``also`` already took it for a composing class, which is
       where :func:`_plan` now hands the conjuncts.
       ``account/sync-accounts-request.json#/properties/accounts/items/oneOf`` is the
       measured case -- each branch's guards are four and six ``allOf`` conjuncts of
       ``not: {"required": [...]}`` and the pair was inseparable.
    2. **A presence group counts toward what a branch REQUIRES** (:func:`demands`): a
       branch stating ``anyOf: [{"required": ["brands"]}, {"required": ["brand_refs"]}]``
       does require one of them.  ``formats/canonical/display_tag.json``, ``html5.json``
       and ``image.json`` separate "responsive" from "none" on it, and ``brand.json``'s
       branch 3 separates from its branch 1.
    3. **A closed branch separates by what it does not DECLARE, at every closed VIEW of
       it** (:func:`closures_of`) -- a conjunct that closes the instance
       over its own map closes it.
    4. **The type separator one level down**, at ``items``, for two array branches.

    Each is a reading of a separator §4 already names, at a position the reading did not
    reach, and every one is DERIVED from the declaration: nothing here matches a set of
    document names, and a branch added upstream is read by the same descent.

    **MEASURED, one separator at a time, by turning each off and re-emitting.**  Over the
    7 roots that reach the derivation (30 pairs, 24 of them separated):

    * the pinned ``const`` decides 6 pairs, all of ``core/audience-selector.json``, whose
      four branches pin ``value_type`` three ways and ``type`` the fourth.  Off: emitted
      732 -> 730, that root and ``governance/audience-constraints.json`` behind it;
    * the required/forbidden name decides 18 pairs across 5 roots.  Off: emitted
      **732 -> 689**, which is the whole weight of the source;
    * the scalar type decides 0, and off, nothing moves.

    **MEASURED, one separator at a time, by turning each off and re-emitting.**  Over the
    7 roots that reach the derivation (30 pairs, 24 of them separated):

    * the pinned ``const`` decides 6 pairs, all of ``core/audience-selector.json``, whose
      four branches pin ``value_type`` three ways and ``type`` the fourth.  Off: emitted
      732 -> 730, that root and ``governance/audience-constraints.json`` behind it;
    * the required/forbidden name decides 18 pairs across 5 roots.  Off: emitted
      **732 -> 689**, which is the whole weight of the source;
    * the scalar type decides 0, and off, nothing moves.

    **The TYPE separator's set is empty at this position, in both its arms, and it is
    written anyway.**  Two checks upstream make it so: :func:`lower_union` refuses a root
    whose own ``type`` is neither absent nor ``"object"``, and :func:`_plan` refuses a
    branch whose own ``type`` is neither -- so every branch the derivation is handed has
    an applied type of ``None`` or ``"object"``, no pair of them differs as scalars, and
    no pair of them is two arrays.  A union whose branches ARE scalars is a root scalar
    and reaches :func:`_alias` instead, which declares no branch classes and so needs no
    dispatch at all; a union of ARRAY branches is excluded by the shape gate both halves
    of §8's third equality apply, for the same reason -- there are no branch classes for
    a declaration order to choose between.  It is written because §4 names the separator
    and a derivation missing one is narrower than the section it implements, and it is
    GRADED directly on the bundle's own nodes -- the same ground :func:`declares_a_class`
    keeps its 0-of-126 guard on.

    **What the ELEMENT arm cannot read, said here rather than discovered later.**
    ``brand.json#/definitions/localized_string_list`` states its second branch's element
    type as ``items: {"$ref": "#/definitions/localized_string_list_entry"}``, and the
    fact is then in the TARGET: ``schema.element_word`` reads the word off this node and
    answers ``None``, so the pair is not separated.  Resolving a local reference is not a
    reading of this node -- it is what ``compiler.local_reference`` DECLARES, which a
    derivation may not do (:func:`_undetermined`'s pure-map rule) -- so the arm fires on
    a pair that states both element words and leaves this one to §4's "a pair the
    derivation cannot separate is treated as overlapping".
    """
    first, second = value_sets(a.properties), value_sets(b.properties)
    present = (requires(a) | root_required, requires(b) | root_required)
    for key in sorted(set(first) & set(second)):
        if disjoint(first[key], second[key]) and any(key in names for names in present):
            return (
                f"{key!r} is constrained to disjoint value sets: {_spell(first[key])} on "
                f"one branch and {_spell(second[key])} on the other"
            )
    for one, other in ((a, b), (b, a)):
        # **The idiom §4 NAMES, read directly off the other branch's ``not``.**  §4's
        # attribution paragraph says it in as many words: "the bundle already writes the
        # idiom that separates them -- each branch forbidding a name the other requires".
        # A ``not: {"required": [n]}`` -- or an ``anyOf`` of those, which is how the
        # response envelopes spell several -- says ``n`` is not present at all, so an
        # instance carrying it fails this branch and one without it fails the branch
        # requiring it.  ``compiler.Rules.forbids`` is the reading, taken off the
        # ``ForbiddenGroups`` rule the branch already carries, and only a SINGLETON group
        # forbids a single name.
        #
        # **This arm was missing and the closure arm below stood in for it**, which is a
        # strictly narrower reading of the same sentence: closure forbids every name
        # outside the map and a ``not`` forbids one by name, and 38 union roots spell it
        # the second way.  Measured over the 1,054 portable documents at §14 step 9,
        # where the root-sibling rows first let these roots reach the dispatch at all:
        # the ``not`` reading separates 22 of the 38 and 16 still overlap -- and those 16
        # genuinely do, which ``content-standards/calibrate-content-response.json`` is
        # the clearest of: its two branches require ``verdict`` and ``errors``, forbid
        # nothing and close nothing, so one instance satisfies both.  They are §4's
        # row -- WIDENED, because the combinator is ``oneOf`` -- and step 10's.
        # **A GROUP AT A TIME, which is what "a name one branch declares" is once the
        # branch states its requirement as a presence combinator** (:func:`demands`).
        # Every instance of ``one`` carries some name of the group, so a branch forbidding
        # EVERY name in it admits no instance of ``one`` -- and for a singleton group that
        # is the one-name reading this arm had.  ``formats/canonical/display_tag.json``,
        # ``html5.json`` and ``image.json`` are the measured case: the "responsive" branch
        # states ``anyOf`` over ``min_width`` / ``max_width`` / ``min_height`` /
        # ``max_height`` and the "none" branch forbids all four, so every instance of the
        # first carries a name the second refuses.  Read name by name the group requires
        # nothing and the pair is inseparable, which is what the document does not say.
        for group in sorted(demands(one), key=sorted):
            if group <= other.forbids:
                return (
                    f"one branch requires one of {sorted(group)} and the other forbids "
                    "every one of them by name (a not over required)"
                )
            # **CLOSURE, asked of each closed VIEW of the other branch.**  A name outside
            # a closed map is a name that branch refuses, so a group every one of whose
            # names it never declares separates the pair exactly as a ``not`` by name
            # does: an instance of ``one`` carries one of them and the closed branch
            # admits no member outside its own map.  ``brand.json`` separates its branch 3
            # from its branch 1 this way -- branch 3 requires one of ``brands`` /
            # ``brand_refs`` and branch 1 is closed over a map declaring neither.
            for declared in closures_of(other):
                if not group & declared:
                    return (
                        f"one branch requires one of {sorted(group)} and the other "
                        "declares no such property and admits no name outside its own map"
                    )
    for one, other in ((a, b), (b, a)):
        # **§4's FOURTH separator, added 2026-10-27: one branch forbids a VALUE another
        # pins.**  It exists because neither separator above was sound for a real union:
        # ``media-buy/sync-catalogs-response.json`` has a branch forbidding
        # ``status == "submitted"`` and a branch pinning ``status`` to that very
        # ``const``, so every instance of the second carries a value the first forbids --
        # disjoint in fact, and reached by no other separator, because the pinned-``const``
        # separator needs BOTH branches to pin and the required/forbidden one needs the
        # NAME forbidden outright.
        #
        # The pinning branch must also REQUIRE the key, or an instance of it omitting the
        # key satisfies the forbidding branch too and the pair is not separated.
        values = schema.forbidden_values(other.node, Position.BRANCH)
        pinned = pins(one.properties)
        named = sorted(
            key
            for key, value in pinned.items()
            if key in values and values[key] == value and key in requires(one)
        )
        if named:
            return (
                f"one branch pins {named} to a value the other forbids outright "
                f"({ {k: pinned[k] for k in named} })"
            )
    scalars = a_type not in (None, "object") and b_type not in (None, "object")
    if scalars and a_type != b_type:
        return f"the branches are scalars of type {a_type!r} and {b_type!r}"
    if a_type == b_type == "array":
        # **THE TYPE SEPARATOR ONE LEVEL DOWN, which is where an array branch states
        # what its instance is.**  Two branches of the same container word are not told
        # apart by the word, and ``items`` describes every member -- so an array of
        # strings and an array of objects are separated by any member either one carries,
        # for the same reason two scalar branches of different ``type`` are.
        # ``brand.json#/definitions/localized_string_list`` is the bundle's case: two
        # ``type: array`` branches, one of strings and one of entries.
        #
        # **The EMPTY ARRAY is why both halves of ``element_word`` are read.**  ``[]``
        # satisfies ``items`` vacuously, so two arrays of disjoint element types both
        # admit it; ``minItems`` of at least 1 on either branch is what refuses it, and a
        # pair where neither branch refuses it overlaps at exactly that value.  §4's "a
        # pair the derivation cannot separate is treated as overlapping" makes that a
        # refusal to separate rather than a judgement.
        a_word, a_nonempty = schema.element_word(a.node, Position.BRANCH)
        b_word, b_nonempty = schema.element_word(b.node, Position.BRANCH)
        if (
            a_word is not None
            and b_word is not None
            and a_word != b_word
            and (a_nonempty or b_nonempty)
        ):
            return (
                f"the branches are arrays whose elements are {a_word!r} and {b_word!r}, "
                "and one of them refuses the empty array"
            )
    return None


def overlapping(planned: Sequence[Branch], node: nodes.Union) -> list[str]:
    """Every PAIR of branches §4's third source cannot separate, named.

    Pairwise and not globally, because that is what the section says: "Where the
    branches are pairwise disjoint, the payload selects its own branch and the order
    they are tried in cannot change which one it reaches."  One unseparated pair is
    enough to make the answer a property of declaration order, which is what the refusal
    below is about.

    The pairs are returned rather than a boolean, so the refusal can NAME them: a reader
    of "these branches overlap" cannot tell which two without re-running the emitter, and
    a root with twelve branches has sixty-six pairs.

    **The root's own ``required`` is handed down**, because §4 applies it to every branch
    ("every keyword beside the combinator compiles onto the base, and every branch
    inherits it") and the first separator's presence gate is the one reading that asks the
    question.  :attr:`nodes.Union.required` is the node's own, which is the same field
    ``lower.composition.lower_composition`` takes for ``_ROOT_REQUIRED`` -- one spelling, so the
    separator and the emitted base cannot come to disagree about what the root requires.
    """
    applied = [applied_type(node, i) for i in range(len(planned))]
    root_required = frozenset(node.required)
    return [
        f"{planned[i].pointer} and {planned[j].pointer}"
        for i in range(len(planned))
        for j in range(i + 1, len(planned))
        if separates(
            planned[i], planned[j], applied[i], applied[j], root_required=root_required
        )
        is None
    ]


def _distributing(
    node: nodes.Union, planned: list[Branch], mod: compiler.Module
) -> dict[str, compiler.TargetBranches] | Refusal:
    """Which branches DISTRIBUTE, and the live branch list each one distributes over.

    §4's union row: a ``$ref`` branch whose target is a dispatch root declaring nothing
    of its own is **one class per branch of the target**, each with that branch and this
    union's base.  :attr:`Inherited.distributes` is the resolution's own answer to
    "does this branch distribute"; what is left here is §5's distribution clause, which
    is the same clause read at CONJ and reached through the same two functions.

    **The EMPTY products are dropped and the ONE-SURVIVOR case is not a distribution at
    all**, exactly as ``lower.composition.lower_composition`` reads it: "``(A | B | C)
    and D`` with ``A and D`` empty is exactly ``(B and D) | (C and D)``", so a product
    whose intersection with what this union's own node asserts is PROVABLY empty is
    dropped and the accepted set is unchanged; and one survivor is a conjunction of two
    declarations and nothing more, so the branch is §4's two bases with the SURVIVOR as
    the target and falls through to that arm with no special case.  The plan is rewritten
    in place for it -- there is one list of plans and one reading of what each branch
    inherits, and a second carrier beside it would be a second answer.

    **The collapse's ONE EXCEPTION is the twin row's and is read here the same way**
    (``adcp-client-python-8cz3``, ``composition.eliminated``): where the survivor is the
    last one standing because the node FORBIDS a key the others require, the union stays a
    union over what is left.  ``lower.composition``'s comment carries the measurement that
    decided it.  **0 sites here**: no root of this bundle forbids a key one of its
    distributed products requires, so the exception moves no document and is stated so the
    two rows do not read one clause two ways.

    What the node ASSERTS is its own declarations and its conjuncts', read off the raw
    declarations by the one function that reads them (``composition.asserted_properties``),
    **and the keys it demands be ABSENT** (``composition.asserted_absences``,
    ``adcp-client-python-8cz3``): those are the facts the base contributes to every product
    through the base class, so they are the other side of §2's intersection at each one.
    Both halves cross because a root's ``not`` applies to the same instance every branch
    of its combinator does -- so a product requiring a key the root forbids is as empty
    here as it is at CONJ, and the rule that decides it is the same function.

    **0 of this bundle's roots reach the all-empty refusal**, which is §5's
    empty-intersection row and not this one: the two sites that distribute are branches
    of a root declaring no property at all, so nothing is asserted and nothing can be
    proved empty.  Re-measured with the absences read as well: **0 products dropped**,
    for the same reason -- neither root states a ``not``.
    """
    out: dict[str, compiler.TargetBranches] = {}
    asserted = composition.asserted_properties(node, node.conjuncts)
    absent = composition.asserted_absences(node, node.conjuncts)
    for i, plan in enumerate(planned):
        if plan.inherits is None or plan.inherits.distributes is None:
            continue
        live = composition.surviving(asserted, plan.inherits.distributes, absent)
        if not live.live:
            return Refusal(
                "$ref",
                plan.pointer,
                f"every branch of {plan.inherits.symbol} intersects to nothing with what "
                f"this union asserts about {sorted(asserted)}: section 4's union row "
                "distributes this branch over the target's branches and drops an empty "
                "one, and with every branch empty the branch admits no instance at all",
                kind=Kind.VERDICT,
            )
        if len(live.live) == 1 and not composition.eliminated(absent, plan.inherits.distributes):
            survivor = live.live[0][1]
            mod.importing(survivor.symbol, survivor.where)
            planned[i] = replace(
                plan, inherits=Inherited(symbol=survivor.symbol, shape=survivor.declares)
            )
            continue
        out[plan.pointer] = live
    return out


def _products(
    plan: Branch, distributed: Mapping[str, compiler.TargetBranches]
) -> list[tuple[int, str, compiler.Target]]:
    """One ``(target index, address, target branch)`` triple per LIVE product of a
    distributing branch, and the empty list for every other branch.

    The address is ``composition.distributed_pointer``'s -- ``<the branch>/<the target's
    combinator>/<index>`` -- and that function's docstring is where what it is and what it
    is NOT are stated: it is the walk's own key for a product and it is **not** a pointer
    the branch's document holds, so it is never the class's stamp.

    **THE INDEX IS CARRIED AND NOT RECOVERED** (``adcp-client-python-8awh``, the owner's
    ruling of 2026-11-11).  It is the third component of a product's identity
    (:attr:`codegen.ir.ClassDecl.branch_of`) and it is the TARGET's own, which
    :attr:`compiler.TargetBranches.dropped` is the reason for: a branch whose intersection
    with this one is provably empty is dropped and the survivors are NOT renumbered.  The
    triple is what keeps a reader from parsing the index back out of the address, which
    ``docs/plan/architecture.md`` §3 forbids and which a two-tuple invited.
    """
    branches = distributed.get(plan.pointer)
    if branches is None:
        return []
    return [
        (index, composition.distributed_pointer(plan.pointer, branches, index), product)
        for index, product in branches.live
    ]


def _branch_classes(
    plan: Branch, distributed: Mapping[str, compiler.TargetBranches]
) -> list[str]:
    """The pointers of the CLASSES one branch contributes to its base's branch list.

    Its own, or -- where it distributes -- its products', because no class is declared at
    a distributing branch's own pointer.  One reading for the base's ``branches`` slot and
    for the ``ir.UnionInstall`` the module's trailer writes, which is why the pointers
    are returned rather than the two readers each deriving them.
    """
    products = _products(plan, distributed)
    return [at for _, at, _ in products] if products else [plan.pointer]


def _presence_clauses(
    reading: Sequence[Any],
    planned: Sequence[Branch],
    distributed: Mapping[str, compiler.TargetBranches],
    pointer: str,
) -> tuple[Presence, ...]:
    """The parser's presence clauses as the runtime's, one per BRANCH CLASS.

    ``reading`` is :attr:`nodes.Union.presence` -- ``schema.parse.presence_clause``'s
    ``(require, forbid)`` pair per DOCUMENT branch -- and the base carries one clause per
    branch CLASS, which is what :attr:`codegen.ir.ClassDecl.presence` travels parallel to
    (:func:`_branch_classes`).  Empty for every union whose branches are shapes, which is
    where the parser answers with nothing.

    **ONE CLASS PER BRANCH, and the mismatch RAISES rather than pairing by position.**
    A branch that DISTRIBUTES contributes several classes and one clause
    (:func:`_products`), and a branch that is itself a union contributes its own base --
    so a zip over the two lists would bind a clause to a class the document says nothing
    about.  Neither shape can reach here: ``parse.presence_clause`` admits a branch whose
    whole declaration is ``required`` and a ``not`` over ``required``, and such a branch
    is neither a ``$ref`` (so nothing distributes) nor a combinator of its own.  The
    assertion is §2's division -- "a refusal is the document's and a broken invariant is
    ours" -- so it is a :class:`codegen.refusal.BuildFailure` at the union's pointer and
    never a refusal charged to the document.

    The conversion is a CONSTRUCTOR call and nothing else: the parser reads both halves
    as groups and :class:`adcp.types._runtime.Presence` holds both halves as groups, for
    the same stated reason -- "a group is what is satisfied, and a name on its own is
    not" -- so there is no reshaping here to get wrong.
    """
    if not reading:
        return ()
    if len(reading) != len(planned):
        raise BuildFailure(
            f"{pointer}: {len(reading)} presence clauses for {len(planned)} branches"
        )
    out: list[Presence] = []
    for plan, (require, forbid) in zip(planned, reading):
        classes = _branch_classes(plan, distributed)
        if len(classes) != 1:
            raise BuildFailure(
                f"{plan.pointer}: a presence branch declares {len(classes)} classes "
                f"({classes}); parse.presence_clause admits a branch stating required "
                "and a not over required alone, which declares exactly one"
            )
        out.append(Presence(require=tuple(require), forbid=tuple(forbid)))
    return tuple(out)


def _declare_products(
    plan: Branch,
    branches: compiler.TargetBranches,
    pointer: str,
    base_shape: compiler.Shape,
    mod: compiler.Module,
) -> Refusal | None:
    """One class per live branch of a distributing branch's target.

    **Nothing of the target is COPIED**: each product declares no field of its own beyond
    §2's intersection below, and its symbol is imported from the declarer
    (:attr:`compiler.Target.where`) -- the same three things a ``$ref`` BRANCH already
    crosses a module boundary with, read one level into the target.

    §2's RESTATEMENT rule is the one thing a product does declare, and it is the same
    call the two-base arm makes for the same reason: the base is FIRST in the MRO, so a
    key the base and the product's target branch both declare would be decided the wrong
    way round and the target's declaration shadowed.
    :func:`intersect.intersected_at_a_branch` carries the measurement.
    """
    for index, at, product in _products(plan, {plan.pointer: branches}):
        # **THE RETURN VALUE IS THE LOCAL NAME, AND DISCARDING IT IS WHAT LET TWO
        # DOCUMENTS SHARE ONE BASE** (``docs/plan/the-nine-undeclared-widenings.md`` §23).
        # ``Module.importing`` returns the spelling this module binds the symbol under,
        # which is ``product.symbol`` until the symbol is already bound to ANOTHER
        # document and is then a disambiguated local.  This site called it for the side
        # effect alone and spelled the base ``ir.TypeRef(product.symbol, ...)`` below, so
        # a disambiguation could be minted into ``Module.imports`` and never reach the
        # class -- the alias was written and the base still named the bare word.
        #
        # Measured: ``core/async-response-data.json`` distributes at ``#/anyOf/7`` over
        # ``media-buy/refine-proposals-response.json`` and at ``#/anyOf/32`` over
        # ``creative/get-creative-features-response.json``; both targets are untitled at
        # ``#/oneOf/0`` and both pin ``status: "completed"``, so §4's ``const`` candidate
        # derives ``Completed`` for both.  ``GetCreativeFeaturesResponseCompleted`` took
        # ``refine_proposals_response.Completed`` as its base and inherited a
        # ``MinLen(1)`` on ``results`` that no reading of its own document states.
        symbol = mod.importing(product.symbol, product.where)
        # §6 clause 3 at a product: silence inherits, and what it inherits is the TARGET
        # BRANCH's description, because that is what the composed document states at the
        # product's own pointer.  The branch node's own annotation still wins where it
        # states one, which is ``declare_object``'s reading and not this site's.
        inherited = product.declares.description
        own = intersect.intersected_at_a_branch(
            {key: [declaration] for key, declaration in base_shape.properties.items()},
            product.declares,
            product.symbol,
            at,
            base_shape.required,
            mod,
        )
        if isinstance(own, Refusal):
            return own
        made = objects.declare_object(
            plan.parsed,
            at,
            mod,
            own,
            compiler.Shape(
                {**base_shape.properties, **product.declares.properties},
                base_shape.required | product.declares.required,
                decided={**base_shape.decided, **product.declares.decided},
                extra=compiler.stated_extra(product.declares.extra, base_shape.extra),
                description=inherited,
            ),
            Position.BRANCH,
            bases=(
                ir.TypeRef(pointer, local=True),
                ir.TypeRef(symbol, local=True),
            ),
            description=inherited,
            # **THE STAMP IS THE BRANCH NODE AND THE INDEX IS A SLOT**
            # (``adcp-client-python-8awh``).  ``plan.pointer`` is the branch the document
            # writes the reference at -- ``#/<combinator>/<i>``, a node the document HOLDS
            # -- and ``at`` is the walk's own address for this product, which stays the
            # splice because every map keyed by position needs it distinct per class.
            held_at=plan.pointer,
            branch_of=index,
        )
        if isinstance(made, Refusal):
            return made
    return None


def _states_required(raw: Any, mod: compiler.Module) -> frozenset[str] | None:
    """Every name a NODE requires AT ITS OWN POINTER: its own ``required`` and its
    ``allOf`` conjuncts', and nothing an enclosing node adds.  ``None`` where a conjunct
    cannot be READ, because then the answer is unknown rather than empty.

    draft-07 applies every conjunct of an ``allOf`` to the same instance, so a conjunct's
    ``required`` is a requirement at the node that holds the list.  A conjunct that is a
    bare ``$ref`` is resolved through :meth:`compiler.Module.resolve_node` -- the one
    reading of a reference this layer has -- and one it cannot resolve answers ``None``:
    an unread conjunct could require anything, and treating it as requiring nothing would
    OVERSTATE the surplus and unrequire a name the fragment does state.  That is the one
    direction this function must not be wrong in, so it is the direction it refuses to
    guess in.

    What is deliberately NOT followed is anything ABOVE the node: a ``oneOf`` sibling and
    an ``allOf`` sibling of it are statements about the node that holds BOTH, and this
    function is asked about the node a pointer names.
    """
    if not isinstance(raw, Mapping):
        return frozenset()
    out = frozenset(r for r in raw.get("required", []) if isinstance(r, str))
    conjuncts = raw.get("allOf")
    if not isinstance(conjuncts, list):
        return out
    for conjunct in conjuncts:
        read: Any = conjunct
        if isinstance(conjunct, Mapping) and set(intersect.constraining(conjunct)) == {
            "$ref"
        }:
            read = mod.resolve_node(conjunct["$ref"])
            if read is None:
                return None
        nested = _states_required(read, mod)
        if nested is None:
            return None
        out |= nested
    return out


def _unrequired(
    plan: Branch, own: list[ir.Field], mod: compiler.Module
) -> tuple[frozenset[str], list[ir.Field]] | Refusal:
    """The names a FRAGMENT reference's target class requires and the fragment does not,
    with one OPTIONAL field per name added to what the branch declares.

    **A fragment reference states what the node at that pointer states, never what its
    document's root adds to the root** (``adcp-client-python-4wp``).  A ``$ref`` to
    ``other.json#/oneOf/0`` resolves to that subschema alone; where the target document's
    root composes -- ``{"oneOf": [...], "allOf": [{"$ref": "...envelope.json"}]}`` -- the
    envelope applies to an instance validated against the ROOT and not to one validated
    against the fragment.  The target's CLASS carries it anyway, because a branch class of
    that document subclasses its union base, and inheriting it makes the referring class
    strictly NARROWER than its own node -- which §2 forbids outright, where a model wider
    than its document is permitted.

    **THE REQUIREMENT IS READ FROM THE FRAGMENT'S OWN NODE**
    (:func:`_states_required` over ``Module.resolve_node``'s reading of the reference),
    which is the pointer the reference names.  The defect this corrects is a requirement
    read from the WRONG NODE and not one invented: every keyword involved is stated
    somewhere in the bundle, and the question is always which node states it about which
    instance.

    What the surplus does NOT do is drop the target's surplus FIELDS.  Those are a model
    wider than its document, which §2 permits in as many words, and the field is what
    carries the type a caller reaching the class through its other base already sees.
    What it removes is the one direction §2 forbids.

    **Population 1 over the 1,054 portable documents**, measured by reading every bare
    ``$ref`` branch of a root union: ``compliance/task-completion-data.json#/anyOf/2``,
    whose ``$ref`` is ``media-buy/create-media-buy-response.json#/oneOf/0`` -- the only
    one of that document's four branches not naming a document ROOT, so the document's own
    pattern breaks at exactly the branch that reddened.  Its surplus is one name,
    ``status``, which ``core/protocol-envelope.json`` requires through the target's root
    ``allOf``.  Every other fragment branch in the bundle is a LOCAL ``#/definitions/...``
    entry, which ``Module.resolve_node`` answers ``None`` for by its own scope rule and
    which an enclosing root composes nothing onto -- so the surplus is empty there and no
    other module moves.

    A key already in ``own`` is left alone: ``intersect.intersected_at_a_branch`` has
    already decided it from §2's intersection of two declarations, which is a statement
    about the key's VALUE, and this is a statement about its PRESENCE -- re-declaring it
    here would overwrite that decision with the target's declaration alone.
    """
    if plan.inherits is None:
        return frozenset(), own
    uri = getattr(plan.parsed, "uri", "")
    # **A FRAGMENT and nothing else.**  A reference to a document ROOT names the class
    # whose own node it is, so the target's requiredness IS the reference's and there is
    # no surplus to read -- §4's ``$ref``-branch rule assumes exactly that target and is
    # right for it.  The reading is ``bundle.split_ref``'s, which is the one reading of
    # the ``#`` in this compiler: two readings of that delimiter is how a binder and a
    # resolver come to disagree about which node a reference names (§3's one dispatch
    # seam).
    head, fragment = bundle.split_ref(uri) if uri else ("", "")
    resolved = mod.resolve_node(uri) if head and fragment else None
    if resolved is None:
        return frozenset(), own
    states = _states_required(resolved, mod)
    if states is None:
        return frozenset(), own
    surplus = plan.inherits.shape.required - states
    out = list(own)
    for key in sorted(surplus):
        fname = names.field_name(key, mod.reserved)
        # **THE FIELD STATES NOTHING ABOUT THE VALUE, which is what the fragment states
        # about this key.**  The surplus name reaches the target's class from the target
        # document's ROOT, and the fragment declares no property for it at all -- so a
        # field carrying the ROOT's type would state at this pointer a fact the referring
        # node does not, which is the same wrong-node reading one axis over.  ``Any``
        # beside ``required=False`` is "the document says nothing here", and §5's
        # ``required``-with-no-declaration row already spells exactly that for exactly
        # that reason: "a key the document requires and declares nothing about admits any
        # value, and ``Any`` is what §5's ``type`` row already gives an absent type word.
        # Nothing is widened, nothing is dropped and no declaration is owed."
        #
        # **It also needs no import, and that is not a convenience -- it is what makes
        # the fix available at this seam at all.**  Re-using the target's DECIDED field
        # (``lower.inherited._reused``, §2's requiredness overlay's own route) was
        # written first and refuses here: ``status``'s type names ``TaskStatus``, which
        # ``media-buy/create-media-buy-response.json``'s module does not declare and does
        # not import -- ``core/protocol-envelope.json`` does, two hops away -- so there
        # is no module ``Target.imports`` can name it from and D1 forbids a lowering to
        # go looking.  Measured: ``./check`` read ``emitted 1052 / refused 2`` with that
        # form, refusing the referring document at ``/anyOf/2/properties/status``.  That
        # is ``lower.composition._placeable``'s measured wall, met from the other side.
        #
        # The DX cost is one field of one class reading ``Any | None`` where it read the
        # envelope's enum, and it buys the direction §2 forbids being wrong in.
        if fname in {field.name for field in own}:
            surplus -= {key}
            continue
        out.append(
            ir.Field(name=fname, wire=key, type=ir.TypeRef("typing.Any"), required=False)
        )
    return surplus, out


def lower_union(
    node: nodes.Union,
    mod: compiler.Module,
    *,
    enclosing: Enclosing | None = None,
) -> str | Refusal:
    """Emit the base, the branches and the module trailer; return the base's symbol.

    **CONVERTED to node fields.**  The combinator is :attr:`nodes.Union.combinator`, the
    branches are :attr:`nodes.Union.branches` -- parsed at BRANCH, already told that a
    branch of a ROOT union is a class whatever it states (§6) -- and the branch PLAN is
    read off :attr:`nodes.Union.branch_raw`, which §6 keeps at the declaration level
    because §4 "Names" and §4's dispatch derivation are readings of a branch's own
    declaration.  The keywords the root states BESIDE the combinator have one field each
    -- :attr:`nodes.Union.conjuncts`, :attr:`nodes.Base.declared`,
    :attr:`nodes.Union.required`, :attr:`nodes.Base.extra` -- and no fifth carrier
    holding the four of them (``adcp-client-python-3be.9``).

    The pointer is the node's own and is the ROOT's -- ``""`` -- for every call §5's one
    path makes here through :func:`lower`.  ``enclosing`` is the other caller: this
    function reached from its OWN branch loop, for a branch that is itself a union
    (:class:`Enclosing`).
    """
    kw, pointer = node.combinator, node.pointer
    # **A root D6 rule is the BASE's**, and the base is the one class every branch
    # descends from -- so draft-07's reading, that a root keyword applies to the whole
    # instance and therefore to every branch, is what class inheritance already says.
    # It is admissible where a root ``properties`` is NOT (``ROOT_CONJUNCTS`` below)
    # because the reason that one refuses is what a class can NAME: a branch class
    # carrying an inherited field states a fact its own ``#/<kw>/<i>`` node does not, and
    # there is no pointer to the conjunction for it to name instead.  A rule renders
    # NOTHING in a model's JSON schema, so it puts no such fact on the class at all, and
    # the instrument that observes a rule is a direct ``model_validate``.
    #
    # ``rules_at`` subtracts the two combinators from a root whose branches are
    # shapes, so the union keyword arrives through ``{kw}`` alone and a root carrying
    # BOTH ``oneOf`` and ``anyOf`` still refuses on the second -- which is what the
    # docstring of :func:`keyword` says it does, and the bundle has 0 of them.
    stated = compiler.rules_at(
        node, position=node.position, resolve=mod.resolve_node, root=mod.record
    )
    refused = compiler.check_keywords(node, ROOT_CLAIMS | {kw} | stated.screen, mod=mod)
    if refused is not None:
        return refused
    if len(node.branches) < 2:  # a union of one is not a union
        return Refusal(
            kw,
            pointer,
            f"{len(node.branches)} branch: a union of one is the branch itself, not a union",
            kind=Kind.VERDICT,
        )
    # D2's two union shapes, and the DOCUMENT decides which.  A root whose instance is
    # a scalar is a root scalar (:func:`states_a_scalar_instance`), and a root scalar is
    # an alias; a root whose branches are shapes is the base-plus-subclasses below.  The
    # second clause is the guard against a root that is neither -- see
    # :func:`declares_a_class`.
    if states_a_scalar_instance(node) and not any(
        declares_a_class(node, i) for i in range(len(node.branches))
    ):
        return _alias(node, mod)
    if node.word not in (None, "object"):
        return Refusal(
            "type",
            pointer,
            f"a union root of type {node.word!r} states that every instance reaching a "
            f"branch is a {node.word}, and a branch that declares a property map is a "
            "CLASS, which no instance of that type can be: the document contradicts "
            "itself at this pointer and the branch's own type check reports the other "
            "half",
            kind=Kind.VERDICT,
        )

    # PLAN every branch, then DERIVE the dispatch, then NAME them -- in that order,
    # because each step's input is the one before it.  A bare ``$ref`` branch's pin
    # lives on its target, so the targets have to be resolved before either the
    # dispatch or the ``const`` naming choice can read one; and the dispatch has to be
    # decided before the names, so that a root with no derivable dispatch is reported
    # on the dispatch
    # rather than on the first branch that happens to have no title.
    named = dispatch_key(node)
    # **The branches are planned in the document's own branch order and the FIRST refusal
    # returns, which is the FUSED form of §2's combinator and here it has to be.**
    # Planning a branch is not a pure map: a bare ``$ref`` branch's plan RESOLVES its
    # target (``_inherited``), and resolving it emits that target's module into the run.
    # Written as ``first_refusal([_plan(...) for i in ...])`` the whole list is built
    # before the earliest refusal in it is read, so a branch AFTER the refusing one
    # resolves anyway and the run emits a document the refused one never reaches.
    # Measured on this tree: that form emitted ``core/assets/webhook-asset.json`` into
    # the committed population's tree, one module more than the run before it, with the
    # refusal report unchanged -- a side effect of the walk's iteration, which is exactly
    # what §6's rule exists to keep out of the answer.
    #
    # So the batch form is for a PURE map (``lower_composition``'s property parses,
    # ``_named`` below) and the fused loop for one with effects.  Both give §6's earliest
    # refusal in document order; only the fused one stops at it.
    planned: list[Branch] = []
    for i in range(len(node.branches)):
        plan = _plan(node, i, mod)
        if isinstance(plan, Refusal):
            return plan
        planned.append(plan)
    # ``node.required`` is the third clause's other entailment (:func:`guaranteed`): the
    # root's own ``required`` applies to the same instance every branch describes, so a
    # key it names is present whatever a branch says about it.  It is the same list
    # ``_ROOT_REQUIRED`` carries below, read once.
    on = discriminator(planned, named, node.required)
    # **§4's SECOND dispatch source, read off the node and not derived here** (the
    # owner's correction of 2026-11-07, ``adcp-client-python-j0fr``).
    # :attr:`nodes.Union.presence` is ``parse.presence_branches``' answer -- the clause
    # per branch where the branches differ only in which keys are PRESENT -- and it is
    # the same predicate that routed this node to :func:`lower` at all, so the dispatch
    # and the classification cannot come apart.  Empty for every union whose branches
    # are shapes.
    #
    # **It is the OTHER dispatch and never a second one beside the first.**  A key whose
    # ``const`` selects and a key SET that selects are two readings of the same
    # obligation -- "selection is a function of the payload" -- and a union stating both
    # would be a union whose branches pin a property AND state nothing but
    # ``required``/``not``, which no node can be: ``parse.presence_clause`` admits a
    # branch declaring those two keywords alone, and a branch pinning a ``const``
    # declares ``properties``.  So :func:`discriminator` answers ``""`` wherever this is
    # non-empty, by the document's own content, and the renderer writes both slots
    # without either having to suppress the other.
    reading = tuple(node.presence)
    overlaps = overlapping(planned, node) if not on and not reading else []
    if overlaps:
        # **§4's three dispatch sources, and the refusal for a union matching none of
        # them.**  The first is a ``const`` every branch pins on one shared property
        # (:func:`discriminator`), the second a key the bundle's manifest states, and the
        # third branches no instance satisfies twice (:func:`overlapping`).  What the
        # refusal is ON is OVERLAP: with an unseparated pair, a branch can only be reached
        # by trying each and keeping the first that validates, and the answer is then a
        # property of declaration order rather than of the payload.
        #
        # **The DERIVATION is what keeps this small, and the number is the point.**  This
        # site read ``not on and any(p.inherits is not None ...)`` -- a narrow reading of
        # §4's refusal sentence, scoped to a root whose branches own no fields, because
        # the literal reading cost 43 documents at the time it was written and the
        # section then named only two sources.  §4's third source replaces that scoping
        # with a derivation, and the measurement over the 1,054 portable documents is
        # that **7 roots reach the derivation, 5 separate and 2 overlap**:
        #
        # * ``a2ui/bound-value`` (10 pairs), ``core/account-ref`` (1),
        #   ``core/canonical-account-ref`` (1) and ``core/postal-area`` (1) separate on a
        #   required name the other branch forbids; ``core/audience-selector`` (6)
        #   separates on a pinned ``const``.  All five get past the dispatch, and the
        #   four that were emitting keep emitting -- **the emitted set is unchanged**.
        # * ``adagents`` (1 pair, both branches open so neither forbids anything) and
        #   ``brand`` (5 of 10 pairs; ``/oneOf/1`` and ``/oneOf/3`` both require AND
        #   declare ``house``, so one instance satisfies both) refuse here.
        #
        # **Both of those two were already refusing, deeper, and this moves the report
        # to the root.**  ``adagents`` read an ``anyOf`` conjunct at
        # ``/oneOf/1/allOf/0`` and stays a deferral; ``brand`` read a scalar base at
        # ``/definitions/default_language/allOf/0``, which is a VERDICT, so its
        # resolution changes from verdict to deferral and the tree's verdict count falls
        # by one.  The deeper obstruction is untouched and reports again once the overlap
        # is resolved.  The root's dispatch is decided before its branches are declared,
        # for the reason the naming pass is: a root-level fact is reported against the
        # root.
        #
        # **The kind is a DEFERRAL and not a verdict**, because the second source is
        # unwritten: a union whose discriminant is in the ENVELOPE is
        # ``salesagent-j3k2l.60``'s row, which emits such a root as a mapping keyed by
        # that field rather than as the base plus branches here, and a lowering cannot
        # read the manifest to ask whether this document is one (§3's one dispatch seam).
        # A verdict would count a clearable document as finally refused.
        #
        # What the derivation does regardless of this refusal: the discriminator is
        # WRITTEN wherever it derives, so 34 of the 38 bases in the tree dispatch on a key
        # instead of on a structural union, and the other 4 carry
        # ``_BRANCH_DISCRIMINATOR = ""`` and reach their branches through §4's third
        # source.
        # **§4's own answer, WRITTEN (2026-10-27): "A union matching none of the three
        # emits a plain ``A | B`` over its branches and declares an approximation at the
        # union's pointer."**  So the refusal above is gone and what stands in its place
        # is the declaration: the branches are emitted in the document's own order, a
        # payload reaches the first branch that validates, and WHICH branch an
        # overlapping payload becomes is the fact dropped.
        #
        # **AND §4 ALREADY WROTE WHICH DECLARATION, WHICH THIS SITE DID NOT IMPLEMENT**
        # until 2026-11-16 -- it declared ``UNDERDETERMINED`` for both combinators, where
        # the section says:
        #
        # > declares a **WIDENED** approximation at the union's pointer where the
        # > combinator is ``oneOf``, and **nothing at all where it is ``anyOf``.**
        #
        # The emission is ``A | B`` either way and the question is what that admits
        # relative to the document:
        #
        # * ``anyOf`` is "at least one branch matches", which is exactly what ``A | B``
        #   admits.  §4: "nothing widens and nothing narrows -- for ``anyOf``", and
        #   "nothing is owed but the branch choice", which the document does not decide
        #   and so is not a fact the annotation dropped.  **NOTHING IS DECLARED.**
        # * ``oneOf`` is "EXACTLY one branch matches", and an inseparable union is one
        #   where some instance matches two.  ``A | B`` admits that instance and the
        #   document REFUSES it.  **WIDENED** -- and §4 says why it is the kind and the
        #   only one: "the kind is the one §8's CONSTRUCTION can prove, by handing the
        #   class a value the document refuses", while the branch-order loss is
        #   "coextensive" with it, the same pointer over the same values, so two
        #   declarations "say one thing twice" and collide on a
        #   ``(document, pointer, keyword)`` site.
        #
        # ``UNDERDETERMINED`` on a ``oneOf`` said the opposite of what is true -- "admits
        # exactly what the document admits", of a class that admits more -- and because
        # ``harness.check_refuses``' declared set was keyed on the KEYWORD alone, the
        # mislabel also excused every real ``oneOf`` widening at the same pair.  Measured
        # in the tree at the time of the correction: 16 ``oneOf`` and 13 ``anyOf`` sites
        # carried the one wrong kind between them.
        #
        # **AND THE DECLARATION IS THE INTERIM AND NOT THE ANSWER**, which §4 is equally
        # explicit about -- "a declared widening is honest, and honest is not correct",
        # because ``oneOf`` states a constraint the model layer CAN carry: "a
        # non-separable ``oneOf`` carries a rule that counts the branches an instance
        # satisfies and refuses unless exactly one does".  When that rule lands this
        # declaration retires with it, and a surviving one is "a site the rule failed to
        # reach".
        #
        # Declared at ``<pointer>/<kw>``, which is the UNION's pointer and the spelling
        # ``harness.inseparable_unions`` yields: the combinator is what is
        # underdetermined, not the node that holds it, and the two sides of an equality
        # over pointers have to agree on one spelling.
        #
        # 18 roots reach this over the 1,054 portable documents and 13 of them report
        # their own deeper obstruction once the dispatch stops refusing, each by name,
        # keyword and pointer -- so the declaration frees 5 and is a step for the rest.
        #
        # **AT :attr:`nodes.Union.stated_at` AND NOT AT THIS NODE'S POINTER**
        # (``adcp-client-python-10l.37``), which is the same pointer for every union that
        # writes its combinator beside its own keywords and the CONJUNCT's for one that
        # writes it inside an ``allOf``.  ``harness.inseparable_unions`` reads the
        # document and yields the pointer the keyword is WRITTEN at, so a declaration at
        # the composed node instead would put §8's third equality on two spellings of one
        # union.
        if kw == "oneOf":
            approximate.declare(
                mod,
                f"{node.stated_at}/{kw}",
                kw,
                node.position,
                node.branch_raw,
                Reason.THE_UNION_CANNOT_COUNT_ITS_BRANCHES,
                kind=ir.WIDENED,
            )
    # **§4 "Names"'s branch rules as HOPS, one per branch** (§14 step 7).  The three
    # inputs the rules read are recorded here -- the branch's own declaration, the
    # dispatch property the pin is looked for on, and the property map the readings range
    # over, which for a bare ``$ref`` branch is the TARGET's -- and ``lower/names.py``
    # derives the name.  The INDEX is recorded too, which §4's fourth rung names a branch
    # by (``<Base>Branch<i>``): a ROOT union declares one class per branch, so a root
    # branch needs a name of its own whatever it declares, and the union is what knows its
    # branch order -- a child never reconstructs its position from its pointer (§6).
    #
    # One refusal that stood here is that pass's now and it is a VERDICT: two branches
    # deriving one class name (which is the module-wide check, so it also catches a branch
    # colliding with a class elsewhere in the document -- strictly wider than the per-union
    # check it replaces).  The other -- a branch with no identity -- is gone entirely,
    # because §4's fourth rung answers for every branch whose index is recorded.
    # **§4's union row AT A BRANCH WHOSE TARGET DECLARES NOTHING, resolved after the
    # dispatch derivation and before any name** (``adcp-client-python-iw7``).  AFTER,
    # because §4's derivation and §8's third equality range over the branches THE
    # DOCUMENT WRITES -- ``harness.inseparable_unions`` reads the document and this
    # function must not answer a separability question over a branch list the document
    # does not hold.  BEFORE the names, because the products are the classes that need
    # them and the branch itself is no longer one.
    distributed = _distributing(node, planned, mod)
    if isinstance(distributed, Refusal):
        return distributed
    for i, plan in enumerate(planned):
        mod.hops[plan.pointer] = replace(
            _naming_facts(plan.node, plan.properties, plan.inherits), parent=pointer, index=i
        )
        # **§4's branch candidates with the ENCLOSING CONJUNCTION as the parent**, which
        # is the hop recorded one line up: each product is named for what distinguishes
        # it -- the target branch's own title, else its pins, else its required set --
        # and the branch it came from is the ancestor segment §4's collision rule spends.
        # No new naming rule and no index of this loop's own: the target branch's hop
        # already carries the index its declaring module gave it, exactly as §5's
        # distribution at CONJ keeps it (``lower.composition._distribute``).
        for _, at, product in _products(plan, distributed):
            if product.naming is None:
                return Refusal(
                    "$ref",
                    at,
                    f"{product.symbol} is a branch of this branch's target and carries "
                    "none of section 4's three naming facts, so the class the "
                    "distribution declares for it has no name to derive: the declaring "
                    "module records them with the branch's hop and this run resolved none",
                    kind=Kind.VERDICT,
                )
            # ``distributed=True`` is the one fact this re-parenting adds, and it is read
            # by §4's FIRST candidate alone (:attr:`names.Branch.distributed`): the hop is
            # the target branch's own, so its ``title`` is the target branch's -- which is
            # also the symbol ``_declare_products`` has just imported as this product's
            # second base.  Spelled bare the candidate asks for a name already taken and
            # falls to the property-set candidate; spelled as a SEGMENT under the arm it is
            # §2's ``<Parent><Key>`` with the branch's title supplying the key.
            mod.hops[at] = replace(
                product.naming, parent=plan.pointer, distributed=True
            )
    # **A BRANCH THAT CONTRIBUTES SEVERAL CLASSES UNMAKES THE KEY, AND THIS IS §4's OWN
    # DISTINCT CLAUSE APPLIED TO THE BRANCH LIST THAT WILL CARRY IT.**
    #
    # :func:`discriminator` already states the clause -- *"DISTINCT -- the branches' values
    # for it are pairwise different.  Two branches pinning one property to one value are
    # not told apart by it, and pydantic refuses such a union at class-build time rather
    # than at validation"* -- and it is derived over ``planned``, the branches THE DOCUMENT
    # WRITES, because §4 requires it: *"THE DISTRIBUTION IS RESOLVED AFTER THE DISPATCH
    # DERIVATION AND BEFORE THE NAMES ... Distributing first would re-derive dispatch over
    # classes the document does not state and move a declaration no document changed."*
    # That ordering stays.  What was missing is that distribution then replaces ONE branch
    # with SEVERAL classes, and the key the document's branches earned is a total function
    # on them and not on the classes -- so the derivation was right and its result stopped
    # being true one step later.
    #
    # **MEASURED, and it is the whole of why the first attempt at this repair was reverted**
    # (``docs/plan/the-nine-undeclared-widenings.md`` §10): ``core/assets/asset-union.json``'s
    # 21 document branches each pin a distinct ``asset_type``, so the key derives; its
    # ``/oneOf/3`` and ``/oneOf/4`` and ``/oneOf/12`` then distribute over
    # ``vast-asset.json``, ``display-tag-asset.json`` and ``daast-asset.json``, whose own
    # branches differ in ``delivery_type`` and NOT in ``asset_type``.  Two products
    # inheriting one ``asset_type: "vast"`` is exactly the pair the DISTINCT clause names,
    # and pydantic said so at class-build time: ``TypeError: Value 'vast' for discriminator
    # 'asset_type' mapped to multiple choices``.  That ``TypeError`` propagated to every
    # document referencing the asset union and was 13 of 19 newly-red pairs, every one of
    # them a NARROWING -- the class refusing a payload the document admits, which §2 forbids
    # outright.
    #
    # **IT IS NOT A SECOND DISPATCH DECISION, it is the hand-off §4 already provides.**
    # :func:`discriminator`'s own docstring: *"Empty IS returned, and it means 'this root
    # has no KEY to dispatch on'.  It does not mean the root has no dispatch: §4's third
    # source is the branches being pairwise disjoint, which needs no key."*  So the key is
    # dropped and :func:`overlapping` below asks the same branches the disjointness
    # question -- over ``planned``, where the 21 distinct ``asset_type`` pins prove it, and
    # the products are disjoint among themselves on ``delivery_type``.  Nothing is
    # approximated and no declaration is owed: the accepted set does not move, only the
    # route to a branch does.
    #
    # Conservative on purpose: a branch contributing several classes drops the key whether
    # or not its products happen to pin distinct values of that key, because the sound test
    # is over the classes and this is the reading that cannot be wrong in the direction §2
    # forbids.  Over the 1,059-document population it fires at the unions with a
    # distributing arm and nowhere else; ``AdCPAsyncResponseData`` is unaffected because it
    # already carries ``_BRANCH_DISCRIMINATOR = ""`` and reaches its branches structurally.
    if on and any(len(_branch_classes(plan, distributed)) > 1 for plan in planned):
        on = ""

    mod.imports.add((ir.BASE_MODULE, "AdCPBaseModel"))
    # The mixin's import is NOT added here: ``lower.composition.dispatching_bases`` adds it where
    # it NAMES the mixin, so the import and the name are one decision.  Added here too, a
    # base whose list already carries the mixin would import a symbol it does not spell.
    mod.imports.add(("typing", "ClassVar"))
    # §4's three facts the emitter writes onto the BASE, as the class's own slots rather
    # than as class-body text (``docs/plan/architecture.md`` §7): ``_ROOT_REQUIRED`` is
    # the names the root's own ``required`` states, which §5's ``required`` row puts
    # there so a refusal can separate a field the root requires from one that selects a
    # branch; ``_BRANCH_DISCRIMINATOR`` is the derived dispatch, the one fact here that
    # is a judgement about the branches rather than a transcription of the root; and the
    # combinator is the keyword a refusal has to name.  ``render._union_base_lines``
    # writes all four statements, and the root's own rule -- which every branch inherits
    # -- arrives through ``rules`` like any other class's.
    # **§7's fourth union-base slot, written here**: the base's BRANCHES as ``TypeRef``s,
    # built ONCE and passed to both readers -- the base's own declaration and the
    # :class:`codegen.ir.UnionInstall` below -- so the two cannot come to disagree about
    # which classes are this base's branches.  Each one names a branch by POINTER until
    # ``lower/names.py`` binds it (§7).
    # **A DISTRIBUTING branch contributes its PRODUCTS here and not itself**, because the
    # products are this base's branches: no class is declared at the branch's own pointer
    # at all, so a ``TypeRef`` to it would name nothing and the base would dispatch to a
    # class that does not exist.  Both readers take the one list, which is what keeps
    # ``_branch_models`` and the declaration's branch slot from disagreeing.
    branches = tuple(
        ir.TypeRef(at, local=True)
        for plan in planned
        for at in _branch_classes(plan, distributed)
    )
    # **THE ROOT'S SIBLINGS COMPILE ONTO THE BASE, and the reader is the one §5 names**
    # (§14 step 9).  :data:`ROOT_CONJUNCTS` refused a root carrying ``allOf``,
    # ``properties``, ``required`` or ``additionalProperties`` here, on the ground that a
    # branch class inheriting those facts states something its own ``#/<kw>/<i>`` node
    # does not and there is no pointer to the conjunction for it to name.  §8 now names
    # it: "a branch class of a root union is paired with its branch node read UNDER THE
    # ROOT'S SIBLINGS", and ``_base.applied_schema`` is the one reading of that pointer
    # -- so the fact IS at the branch's own pointer and the pairing reads it there.
    #
    # ``lower.composition.lower_composition`` and not a reader of this module's own, because §5
    # says the keywords "compile as they would on any class -- fields, ``extra``, bases,
    # rules" and that function is where a class with conjuncts, own properties, a
    # requiredness and an extra policy is assembled.  A root stating NONE of the four
    # reaches it with an empty conjunct list and no declarations, which is the same
    # empty class this site used to build by hand -- measured byte for byte over the 38
    # union bases the tree already carried.
    #
    # **A base ENCLOSED by another union's branch takes that base and names neither the
    # mixin nor the model class** (:class:`Enclosing`): both arrive through it, in the MRO
    # order it already fixed, and naming either one beside it puts a class before its own
    # subclass.  Same sentence as ``base_if_none_composes``'s, at the other end -- there
    # the caller says what the base would be if nothing composed, here it says what the
    # base IS.
    stated_base = composition.lower_composition(
        node,
        mod,
        # The mixin FIRST, because the MRO is what finds its
        # ``__get_pydantic_core_schema__``, and the model base only where the root
        # composes nothing -- a root that composes reaches ``AdCPBaseModel`` through its
        # conjuncts' own classes, and naming it beside them puts a class before two of
        # its own subclasses (``lower.composition.lower_composition``'s
        # ``base_if_none_composes``).
        #
        # **``lower.composition.dispatching_bases`` decides whether it is named, and this site does
        # not** (§5, "the dispatch mixin is named where no base already carries it"): with
        # an :class:`Enclosing` the list is the enclosing base, which carries the mixin
        # already, and the suppression that used to be this conditional's other arm is now
        # a function of the LIST.  One reading, which the dispatch route asks too.
        bases=composition.dispatching_bases(
            (enclosing.base,) if enclosing is not None else (), mod
        ),
        base_if_none_composes=(
            None if enclosing is not None else ir.TypeRef("AdCPBaseModel", local=True)
        ),
        # §4's "a branch composes its own with them", at a branch that is a union: the
        # enclosing base's fields are this base's inheritance, so §2's restatement rule
        # decides a property both declare instead of this base shadowing the field.
        inherits=None if enclosing is None else enclosing.shape,
        union=compiler.UnionBase(
            root_required=tuple(node.required),
            discriminator=on,
            combinator=kw,
            branches=branches,
            # **``None`` and not ``()`` where there is no presence dispatch**, which is
            # :attr:`ir.ClassDecl.presence`'s own distinction and the renderer's gate:
            # an empty tuple would be "this base dispatches on a key set, and the set is
            # nothing", so the line would be written at every union base to state what
            # its absence already states.
            presence=_presence_clauses(reading, planned, distributed, pointer) or None,
        ),
    )
    if isinstance(stated_base, Refusal):
        return stated_base
    if isinstance(stated_base, ir.Decided):
        # §5's ``$ref`` row at CONJ answered with a TYPE: the root's one conjunct
        # resolves to something that is not a class, so there is no base class for the
        # branches to subclass.  §4 makes the base the symbol every referrer imports and
        # the thing ``isinstance(payload, Base)`` tests, which no annotation is.
        # Measured over the 1,054 portable documents: **0 union roots reach it** -- the
        # arm inside ``the_conjuncts_own_type`` fires first, because a union base always
        # composes the mixin and so always has ``bases``.
        return Refusal(
            "allOf",
            pointer,
            f"this root composes {stated_base.type.path or 'an annotation'}, which "
            "section 5's $ref row at CONJ makes the node's own TYPE rather than a base: "
            "section 4 makes a union root a BASE CLASS its branches subclass, and an "
            "annotation has no subclass",
            kind=Kind.VERDICT,
        )
    #: What the BASE declares, which is what every branch below INHERITS (§4: "a branch
    #: composes its own with them").  Read off the record ``declare_object`` wrote for
    #: the base rather than re-derived from the root's siblings here: a second reading
    #: would be a second answer to "what does the base declare", and the one that
    #: matters is the one the class was declared from.
    base_shape = mod.shapes[stated_base]

    for plan in planned:
        # Three branch shapes and three readers, and every one of them takes the union
        # base as ``bases`` -- the one argument that makes the branch answer
        # ``isinstance(payload, Base)``.  The shape is read off the NODE and not off a
        # field of :class:`Branch`, except for the one shape whose reader needs the
        # resolved target: ``_plan`` has already admitted the keyword set, so the node
        # is what decides which reader reads it.
        if plan.pointer in distributed:
            # **§4's union row DISTRIBUTED: one class per branch of the target, each with
            # that branch and this union's base** (``adcp-client-python-iw7``).  Each
            # product declares fields, each one dispatches, and ``isinstance`` holds
            # against both bases -- which the one-line alternative of binding
            # ``_branch_models`` onto the derived class does not, and which is why that
            # form is refused.  The arrangement is §4's two bases unchanged: the base
            # supplies the dispatch and the other base supplies the field set, read one
            # level into the target rather than at its root.
            products = _declare_products(plan, distributed[plan.pointer], pointer, base_shape, mod)
            if isinstance(products, Refusal):
                return products
            continue
        if plan.inherits is not None:
            # **§4's two bases.**  No fields of its own: the target supplies them, so
            # the class body is the ``__adcp_schema__`` of the BRANCH's own pointer and
            # nothing else, and the :class:`compiler.Shape` recorded for it is the
            # target's -- which is what a later reuser of this branch reads, the same
            # transitive record ``lower_composition`` writes for a ``$ref`` conjunct.
            # ``declare_object`` rather than ``lower_object``: there is no property map
            # here to read and an object node with none refuses there, correctly.
            #
            # **§6 clause 3, "silence inherits", at a BRANCH.**  A branch class whose own
            # node states no ``description`` states the one its base does, because that
            # is what the composed document states at the branch's own pointer and
            # ``harness._normalize`` resolves a local ``$ref`` on the document side to
            # read it.  pydantic cannot be left to do it: ``cls.__doc__`` is ``None`` for
            # a subclass with no docstring of its own, so the fact reaches
            # ``model_json_schema()`` only if the emitter writes it.
            #
            # This is bead ``adcp-client-python-10l.19``'s ``/description`` half.  Its
            # population is a branch that is a bare LOCAL reference: the branch node is
            # ``{"$ref": "#/definitions/X"}`` and carries no annotation of its own, while
            # the entry declares a ``description`` -- so the two branch classes of
            # ``core/requirements/catalog-field-binding.json`` carried no description at
            # all where the document states one at their own pointers.
            # ``lower.objects.fields`` transcribes a ``$ref`` sibling's description onto a
            # FIELD, and a branch class named off a reference has no such carrier.
            #
            # The same clause and the same spelling as ``lower_composition``'s, which
            # merges its base's description into the declaration when the composing
            # node's own is silent: a branch with two bases IS a composition of the union
            # base and the target, so one reading for both.  ``nodes.Reference`` carries
            # the annotation siblings (§4's node table), so once ``schema/parse.py``
            # lands the merge is the parser's one reading rather than this rewrite.
            inherited = plan.inherits.shape.description
            # **§2's restatement rule at §4's TWO BASES, which is the one thing this
            # branch does declare of its own** (``adcp-client-python-82m.23``,
            # direction 2).  The comment below says "no fields of its own: the target
            # supplies them", and that is true of every key only ONE of the two bases
            # declares.  A key BOTH declare is a restatement, and the MRO decides it the
            # wrong way round: the base is first, so the ROOT's declaration is what the
            # branch gets and the target's is shadowed -- which is what left
            # ``RefineProposalsResponseSubmitted.status`` as the root's bare
            # ``Status | None`` where its target states ``Literal['submitted']``,
            # required, so the class admitted ``{"task_id": "0"}`` and the document
            # refuses it.
            #
            # ``intersect.intersected_at_a_branch`` is the SAME reading §5's distribution
            # makes of the same arrangement -- the node's class first, the target second
            # -- and its docstring carries the measurement.  It is called with the base's
            # property map as what the node ASSERTS, because that map is exactly what the
            # MRO will hand this branch, and with the base's ``required`` as the
            # requiredness the shadowing field carries.
            own = intersect.intersected_at_a_branch(
                {key: [node] for key, node in base_shape.properties.items()},
                plan.inherits.shape,
                plan.inherits.symbol,
                plan.pointer,
                base_shape.required,
                mod,
            )
            if isinstance(own, Refusal):
                return own
            # **A FRAGMENT reference states what the node at that pointer states, never
            # what its document's ROOT adds to the root** (``adcp-client-python-4wp``,
            # and ``docs/plan/rebuild-plan.md``'s section of that name).  The target
            # class of a fragment that is a BRANCH of its own document's union root is
            # the fragment COMPOSED WITH that root -- correct at its own pointer, and
            # strictly narrower than the reference, because an ``allOf`` sibling of a
            # ``oneOf`` is a statement about the node holding both and a pointer into one
            # of them reaches past it.  :func:`_root_only_required` is the surplus and
            # these are the fields that unrequire it.
            relaxed = _unrequired(plan, own, mod)
            if isinstance(relaxed, Refusal):
                return relaxed
            surplus, own = relaxed
            declared = objects.declare_object(
                plan.parsed,
                plan.pointer,
                mod,
                own,
                # **BOTH bases' shapes, and the base's first**: §4 gives this branch two
                # bases -- the union base, which supplies the root's own fields, and the
                # target, which supplies its own -- so what the branch INHERITS is the
                # union of the two, and a later reuser of the branch reads one map
                # (:attr:`compiler.Shape`'s transitivity).  The target wins a shared key,
                # because the target is the branch's own declaration and §5's union row
                # makes the root's the one the branch composes WITH.
                compiler.Shape(
                    {**base_shape.properties, **plan.inherits.shape.properties},
                    # MINUS the surplus, so a later reuser of this branch reads the
                    # requiredness the REFERENCE states and not the one the target's own
                    # root adds: the Shape is the record every base decision reads, and a
                    # requirement relaxed on the class and kept here would be the two
                    # records disagreeing about one class.
                    (base_shape.required | plan.inherits.shape.required) - surplus,
                    decided={**base_shape.decided, **plan.inherits.shape.decided},
                    # **§4's TWO BASES are exactly where pydantic's ``model_config``
                    # merge decides what the document should** (§5's
                    # ``additionalProperties`` row, 2026-10-29).  This branch states no
                    # ``additionalProperties`` of its own, so what it DECLARES is what
                    # the composed document states at its pointer -- which for this one
                    # keyword is the CONJUNCTION and not the gap-fill, because a root's
                    # ``additionalProperties: false`` is a sibling of the ``anyOf`` and
                    # draft-07 applies it to the whole instance beside the branch's own
                    # (:func:`compiler.stated_extra`, whose docstring carries the
                    # measurement at ``media-buy/decline-proposals-response.json#/anyOf/1``
                    # and the ``jsonschema`` reading that retired the opposite one).
                    extra=compiler.stated_extra(
                        plan.inherits.shape.extra, base_shape.extra
                    ),
                    description=inherited,
                ),
                Position.BRANCH,
                bases=(
                    ir.TypeRef(pointer, local=True),
                    ir.TypeRef(plan.inherits.symbol, local=True),
                ),
                description=inherited,
            )
            if isinstance(declared, Refusal):
                return declared
            continue
        # **A branch that is ITSELF a union, which is the cell's own answer read at the
        # one position that encloses it in a class** (``adcp-client-python-10l.66``).
        # §5's ``oneOf``/``anyOf`` cell at BRANCH is ``Effect.TYPE`` at rung ``JOIN`` and
        # it says what to do with the node this branch is: "a sibling a CLASS carries ->
        # that same base-plus-branches shape, at a union in ANY position: the siblings
        # become the base, each branch becomes a subclass narrowing what it narrows, and
        # the union is over the subclasses."  This function IS that shape, so the arm is
        # a recursion and not a second reader -- :class:`Enclosing` is the whole of what
        # the inner call needs that the outer one did not have.
        #
        # ``plan.parsed`` and not a second look at the keys: the PARSER classified this
        # node a :class:`nodes.Union` by §5's arm order, which is the same classification
        # the Typeless and Object arms below are asked of (§11 -- a keyword set written
        # again here is the second copy for the two to disagree through).
        #
        # It sits BEFORE the ``allOf`` arm because §5's ``allOf`` row beside a union is
        # "the same, onto the base": such a node is a :class:`nodes.Union` whose conjunct
        # list is a SIBLING of the combinator (:attr:`nodes.Union.conjuncts`), and
        # ``lower_composition`` reads it from there -- routed to the composition arm
        # instead, the branches would be dropped.
        #
        # **Unconditional, where :func:`lower` asks :func:`composes_its_siblings` first,
        # and the reason is §4's and not a preference.**  That selector exists to tell a
        # union that needs a CLASS to carry a sibling from one that needs only a type, and
        # it already answers ``True`` for the ROOT position regardless -- "a document must
        # export one importable symbol".  A branch of a root union is the other position
        # where a class is required whatever the node states: §4 makes every branch a
        # class because ``isinstance(payload, Base)`` is what the dispatch IS, and
        # ``A | B`` answers that for nothing.  So the disjunction is the same one, read at
        # the position that supplies the base: the first branch to be a bare union of
        # shapes gets the class its enclosing dispatch needs instead of a type nothing can
        # subclass.
        #
        # **WHAT THIS BRANCH CLAIMS, stated as a reading rather than a count.**  It claims a
        # branch the PARSER classified :class:`nodes.Union`, which is the branches whose
        # own combinator is their kind by §5's arm order.  It does NOT claim a branch that
        # reaches a union some other way -- a branch composing a ``$ref`` whose target is a
        # union root is a :class:`nodes.Composition` here, and §5's ``$ref`` row
        # distributes it inside ``lower.composition.lower_composition`` instead.  That is
        # ``core/postal-area.json`` at ``/anyOf/0``, and a census of "the branches that
        # reach this arm" went stale the moment that row landed, which is why the claim is
        # the classification and not a number.
        if isinstance(plan.parsed, nodes.Union):
            inner = lower_union(
                plan.parsed,
                mod,
                enclosing=Enclosing(ir.TypeRef(pointer, local=True), base_shape),
            )
            if isinstance(inner, Refusal):
                return inner
            continue
        # **A branch of a ROOT union is a class whatever it states** (§4), so the branch
        # is parsed ``objectish`` -- the union telling its branch what it knows about
        # itself (§6) -- and the class rows take the NODE.  ``lower_composition`` still
        # reads a declaration, which is §2's own decision about the conjunct merge.
        if "allOf" in plan.node:
            composed = composition.lower_composition(
                plan.parsed,
                mod,
                bases=(ir.TypeRef(pointer, local=True),),
                inherits=base_shape,
            )
            if isinstance(composed, Refusal):
                return composed
            if isinstance(composed, ir.Decided):
                # §5's ``$ref`` row at CONJ answered with a TYPE rather than a class
                # (§14 step 9): the branch's conjunct resolves to something that is not a
                # class, so the composition declared none.  §4 makes a branch of a ROOT
                # union a CLASS -- that is what ``isinstance(payload, Base)`` is -- so a
                # branch whose whole content is an annotation is a SCALAR branch, which
                # :func:`_plan`'s ``type`` check refuses by name wherever the document
                # declares the type.  Here the document declares none, so the refusal is
                # this one.  Measured over the 1,054 portable documents: 0 branches reach
                # it, and ``bases=`` already puts this union's base among the conjuncts'
                # bases, so a branch whose conjunct IS a class never arrives.
                return Refusal(
                    "allOf",
                    plan.pointer,
                    f"this branch composes {composed.type.path or 'an annotation'}, which "
                    "section 5's $ref row at CONJ makes the branch's own TYPE rather than "
                    "a base: section 4 makes a branch of a root union a CLASS, so there "
                    "is no subclass for this branch to be",
                    kind=Kind.VERDICT,
                )
        elif isinstance(plan.parsed, nodes.Object):
            # **``lower_composition`` and not ``lower_object`` wherever the BASE
            # declares a field, because §4 says "a branch composes its own with
            # them".**  A branch that restates a property the root also declares is
            # §2's restatement: the two declarations apply to the same instance, so the
            # branch's field is their INTERSECTION and its requiredness is the union --
            # and a branch lowered from its own node alone shadows the base's field
            # instead.  Measured over the 61 documents this row unblocks: 145 branch
            # sites restate a root-declared property (139 narrowing, 6 identical, 0
            # annotation-only), 135 of them dropping a ``description`` the root states
            # and 79 dropping a ``required`` it states, across 14 and 4 documents.
            #
            # A base that declares NOTHING composes nothing, so the branch reaches the
            # object row exactly as it did before -- which is what keeps the 38 union
            # bases the tree already carried byte-identical, and is the measurement the
            # base's own site above records.
            composing = (
                composition.lower_composition(
                    plan.parsed,
                    mod,
                    bases=(ir.TypeRef(pointer, local=True),),
                    inherits=base_shape,
                )
                if base_shape.properties
                else objects.lower_object(
                    plan.parsed,
                    mod,
                    bases=(ir.TypeRef(pointer, local=True),),
                    # The base declares no PROPERTY -- that is the branch above -- and
                    # it may still have resolved an ``extra``, which §5 says this class
                    # declares rather than inherits.
                    inherits=base_shape,
                )
            )
            if isinstance(composing, Refusal):
                return composing
        else:
            # **A branch the PARSER did not classify as an object, and this is a crash
            # replaced by an outcome** (§9: "a crash is not an outcome").
            # :func:`_plan` admits a branch that declares ``properties``, and
            # ``BRANCH_CLAIMS`` also admits ``$ref``, ``enum`` and ``const`` -- so a
            # branch stating one of those BESIDE ``properties`` is classified on that
            # keyword by §5's arm order and arrives here as a ``Reference``, an
            # ``Enumeration`` or a ``Constant``.  ``lower_object`` reads
            # ``node.properties`` and ``node.word``, which those kinds do not carry, so
            # the node reached an ``AttributeError`` naming no document, pointer or
            # keyword.  Now it refuses by the keyword that decided the kind, with the
            # KIND read off that keyword's own cell at BRANCH (``compiler.kind_for``) --
            # the branch row writes a class for an object branch and nothing is written
            # for a branch that is a value set declaring fields, which is unwritten code
            # and so §9's first rule applies to it.
            #
            # Measured over the 1,054 portable documents: **0 branches of a root union
            # reach it**, so the report does not move -- what changes is that the
            # unreachable arm names a document instead of stopping the run.
            classified_on = sorted(set(plan.node) & _CLASSIFIED_BEFORE_AN_OBJECT)
            kw = classified_on[0] if classified_on else "properties"
            return Refusal(
                kw,
                plan.pointer,
                f"this branch declares properties beside {kw!r}, which section 5's arm "
                f"order classifies it on, so the parser read it as a "
                f"{type(plan.parsed).__name__.rstrip('_').lower()} rather than as an "
                "object: section 4 makes a branch of a root union a CLASS, and no row "
                "writes a class for a value set that also declares fields",
                kind=compiler.kind_for(kw, Position.BRANCH),
            )

    # §4's rebuild.  Two statements beside the classes -- the module writer's own text
    # (§3: no template has a slot for a line beside a class) -- and they declare no name,
    # so the declaration is appended rather than passed through ``Module.declare``.
    # ``render.union_install`` writes them (§7: the union trailer was the fourth text the
    # walk produced).
    mod.declarations.append(ir.UnionInstall(ir.TypeRef(pointer, local=True), branches))
    return pointer


# --------------------------------------------------------------------------- #
# the same keyword BELOW a root, which is a TYPE and not a base plus subclasses
# --------------------------------------------------------------------------- #
#: Why a nested union's SIBLING refuses, and why it is a verdict rather than a
#: deferral.  The sentence is :data:`ROOT_CONJUNCTS`' reasoning at a nested pointer, and
#: the mechanism it names is different: a root's branches are CLASSES and the fact is
#: unnameable because a branch's ``#/<kw>/<i>`` node does not state it, while a nested
#: union is one TYPE and there is no slot on a ``ir.TypeRef`` for a sibling fact at
#: all.  Both ends of that were measured on the pinned harness: the document states the
#: sibling at this very pointer -- which is where the document-side reading finds it
#: (``harness._written_and_settled``) -- and the union's type has no slot that could
#: answer for it, so dropping it is a model wider than its document with nothing at the
#: pointer to say so.
#:
#: **The mechanism is a CONSTRAINING sibling's, and it is read as one** (§5's ``$ref``
#: row draws the same line in the same table: "an annotation sibling -> the sibling's
#: description wins; a constraining sibling -> refused").  A sibling §6 admits states
#: nothing about an instance, so there is no fact for the union's type to carry and
#: nothing is dropped.  The TABLE is the set of those: a sibling whose
#: cell carries nothing is admitted, and a sibling whose cell lowers is a constraining
#: one and reaches this refusal.
#:
#: **``type`` IS NOT ONE OF THEM, and the reason is that the fact does not need a slot
#: on the union's own type: it is already in every branch.**  §5(a)'s first bullet
#: decides it -- "A plain keyword beside a ``oneOf``/``anyOf``.  §4's union section
#: already decides it -- *every keyword beside the combinator compiles onto the base,
#: and every branch inherits it* ... No widening; the keyword compiles" -- and §14 step 9
#: lists it first among the faithful rows ("root siblings onto a union base, and the
#: ``applied_schema`` extension of §13 item 3").  The MECHANISM is the parser's, written
#: for the root position and unconditional: ``schema.parse._union`` hands every branch
#: ``applied=<the word>``, which is §6's "the union tells the branch" and
#: ``_base.applied_schema``'s own rule -- the same rule the SCHEMA half of each graded
#: pair reads.  So the word reaches each branch's own node, decides the kind of a branch
#: stating none (§5's ``type`` row: "absent beside ``properties`` -> an object, where an
#: enclosing node applies ``type: object`` to the same instance"), and a branch stating
#: its own word keeps it.  Nothing is conjoined at a pointer the document does not state,
#: because nothing is stated anywhere: the word travels as a node field.
#:
#: It is CLAIMED and not admitted by the table, which is :func:`compiler.check_keywords`'
#: own division -- ``handled`` is "the cells this handler writes" -- and this handler
#: writes the word by handing it down.  ``discriminator`` is the other kind of admission
#: and stays in the TABLE, because its cell carries nothing at every position.
#:
#: Measured over the 1,054 portable documents at ``9e759de``: **21 nodes reach this
#: screen, 12 of them stating the word and nothing else beside the combinator** (10
#: ``object``, 2 ``string``).  Admitting it took ``emitted`` 845 -> 871 and ``refused``
#: 209 -> 183: 9 of the 12 emit, 17 documents chained behind them are freed, and 3 of
#: the 12 move to their own next obstruction (``brand/verify-brand-claims-response.json``
#: to a restatement verdict, ``protocol/get-adcp-capabilities-response.json`` to the
#: ``not``-beside-a-conjoined-type deferral, ``media-buy/get-products-request.json`` to a
#: chain).  **No module the tree already carried changed by one byte**, which is what
#: says the word was being dropped at those 12 nodes and nowhere else.
#:
#: **THE OTHER 9 ARE GONE, and this sentence no longer reaches them**
#: (``adcp-client-python-10l.34``).  Every one of those 9 states a sibling a CLASS
#: carries, and §8 decides it at a union in ANY position: "a sibling beside a union
#: lowers by COMPOSITION, and nothing is approximated.  The siblings become a base
#: class; each branch becomes a subclass narrowing what it narrows; the union is over
#: the subclasses."  :func:`composes_its_siblings` is the selector and
#: :func:`lower_union` is the reader -- the ROOT position's own, unchanged -- so the
#: fact HAS a carrier and the second half of the sentence below no longer holds for it
#: either: the branch class's pair reads the branch node under those siblings
#: (``_base.applied_schema``, which conjoins at every combinator hop it walks and never
#: asked whether the hop was a root one), so the inherited field is a fact the branch's
#: own node states.
#:
#: What is LEFT for this sentence is a sibling no class carries -- a value constraint
#: beside a combinator of shapes.  The bundle states **0** of them, so the text is
#: reached by no document of 3.2 and by one fixture in
#: ``tests/test_nested_union_sibling.py``; it is written anyway, because the first
#: document to state one must refuse by name rather than have the keyword dropped.
_NESTED_SIBLING = (
    "a sibling of a nested oneOf/anyOf is a CONJUNCTION with every branch (draft-07), "
    "and a nested union lowers to one type -- A | B -- which has no slot for a fact of "
    "its own: ir.TypeRef carries a container and its members and nothing else.  "
    "Conjoining it into each branch instead states it at a pointer the document does "
    "not, and dropping it is a model wider than its document at a pointer no class "
    "names, so no declaration can carry the widening there"
)

#: ``discriminator`` beside a NESTED union is admitted by the TABLE, and the decision
#: is §6's own row -- "Nothing on the class.  It names a branch where that branch pins
#: more than one ``const``, and separately it CONFIRMS a dispatch key the branches
#: already state -- it does not establish one" -- whose answer carries no position
#: split, where the ``title`` and ``description`` rows beside it both give one.  So it
#: is the answer at this position too, and this module no longer names it.
#:
#: Three facts hold here and each was checked rather than assumed:
#:
#: * The keyword CONSTRAINS NOTHING, so :data:`_NESTED_SIBLING`'s mechanism does not
#:   reach it.  The same cell admits it at a root, and the two positions differ in
#:   nothing the reason mentions.
#: * Nothing is dropped that any reading could look for: the cell's ``rendered`` is
#:   ``False``, so the keyword is outside ``harness.FOLDED_FACTS`` -- the set the
#:   document-side fold carries (``keywords.rendered_at``) -- and a nested union's node
#:   holds no fact for it either way.  That is the second half of the sentence above, and
#:   the half that does not hold for a constraining sibling.
#: * It is already READ at this position: :func:`nested` names each branch through
#:   :func:`branch_identity`, which reads ``discriminator.propertyName`` off the union's
#:   own node (:func:`_const_pins`).



def carried_by_a_class(node: nodes.Union) -> frozenset[str]:
    """The siblings of this union a composed CLASS consumes, DERIVED (§8).

    Two readings and neither is retyped here.  :data:`lower.composition.COMPOSING` is the one
    declaration of what a composing node carries beside its conjunct list -- fields, a
    requiredness, an extra policy, a conjunct list -- and ``compiler.rules_at``'s
    ``screen`` is D6's one reading of the rule sources THIS node states at THIS position,
    which is where ``dependencies`` arrives.  So the set is a function of the table and of
    the node, and a keyword §5 later compiles onto a class joins it without a second
    edit; a hand-written set beside this is the defect §9 names.

    The combinator and ``type`` come OUT, because the ``A | B`` arm already answers for
    both: the combinator is the node's own kind, and the parser has handed the ``type``
    word to every branch (``schema.parse._union``'s ``applied=``), so neither is a
    sibling with nowhere to go.  What is left is exactly the siblings §8 says become a
    base.
    """
    claimed = composition.COMPOSING | compiler.rules_at(node, position=node.position).screen
    return frozenset(claimed) - {node.combinator, "type"}


def composes_its_siblings(node: nodes.Union) -> bool:
    """Does this union state a sibling that a CLASS carries?  §8's composition rule.

    **"A sibling beside a union lowers by COMPOSITION, and nothing is approximated"**
    (§8, widened 2026-10-27): the siblings become a base class, each branch becomes a
    subclass narrowing what it narrows, and the union is over the subclasses.  A branch
    class is then paired against its branch node read UNDER those siblings -- which
    ``_base.applied_schema`` already reads at every position, conjoining
    :data:`adcp.types._base.SAME_INSTANCE_FACTS` at each combinator hop it walks -- so an
    inherited field is a fact the branch's own node states and not one it added.  That is
    the objection :data:`_NESTED_SIBLING` raised, answered.

    Asked of the DECLARATION the node states and not of its position, because the rule
    is a statement about the siblings: a union stating none of them is one type at any
    pointer, and a union stating one is a base plus subclasses at any pointer.  The ROOT
    position composes regardless (§4 makes a document export one importable symbol), so
    :func:`lower` asks both questions and this one answers for the rest.
    """
    return bool(frozenset(node.declares) & carried_by_a_class(node))


#: What an arm may state and still be one the VALUE-SET reading of a bare combinator
#: reaches: its own members, and the ``type`` word those members already satisfy.
#:
#: **``type`` IS IN THE SET, and leaving it out is how a census comes to exclude its own
#: subject** (``adcp-client-python-69mi``, the row's own third instance of that failure).
#: A purity predicate spelled ``{enum, description, title, $schema}`` returned ZERO sites
#: over this bundle -- including the site it was written to measure, whose two arms state
#: ``{enum, type}`` -- and a predicate that cannot match its subject reports ABSENCE,
#: which reads as a finished answer.  So the set is read against the arms it claims and
#: the measurement is quoted beside it.
#:
#: An arm stating anything FURTHER is not reached, and the reason is one sentence: the
#: flattening below is sound because an arm's accepted set is exactly the members it
#: names, and every other keyword a schema position admits makes that false or makes it
#: unreadable here.  A ``pattern``, a ``minLength`` or a ``format`` NARROWS the members to
#: those satisfying it -- which may still be all of them, but "may" is not a derivation
#: and the arm's own ``enum`` row is where that intersection is decided (:attr:`
#: nodes.Enumeration.facts`).  A ``not`` or an ``allOf`` is a second schema this reading
#: does not open.  A ``const`` is draft-07's one-member value set (``bundle.named_values``
#: reads it as one) and WOULD be sound, and it is left out because the bundle states no
#: such arm: a rule reaching a shape no document writes is a rule nothing grades.  An
#: ANNOTATION is not admitted either -- it constrains nothing, so admitting it would keep
#: the flattening sound and would DROP the annotation, and §3 drops no keyword silently.
_PURE_VALUE_SET = frozenset({"enum", "type"})


def value_set(raw: Any, mod: compiler.Module) -> tuple[str | None, tuple[Any, ...]] | None:
    """One arm's ``(type word, members)`` where the arm is a PURE value set, else ``None``.

    "Pure" is the whole of :func:`one_value_set`'s soundness and is defined here: the arm
    admits an instance exactly when that instance is one of the members it names.  Read
    off the DECLARATION rather than off the parsed node, because that is what the question
    is about -- :data:`_PURE_VALUE_SET` is a statement about which keys the document wrote
    at the arm, and §2's intersection rule reads a declaration for the same reason.

    **A BARE ``$ref`` BRANCH IS READ THROUGH, and the row refutes the ruling that said it
    must not be** (``adcp-client-python-69mi``, 2026-11-10).  The ruling measured
    ``bundled/media-buy/get-products-request.json`` and reported "anyOf of TWO INLINE
    enums, no $ref" -- true of the BUNDLED copy, which no run compiles.  The portable
    document the walk actually reads states arm 0 as
    ``{"$ref": ".../media-buy/product-fields.json#/items"}``, so a predicate admitting
    inline arms alone matches NOTHING in the population that matters and the rule would
    have been written already dead.  Measured both ways below.

    :func:`codegen.intersect.dereferenced` is the reading and :meth:`
    compiler.Module.resolve_node` is the one reader of a target's SCHEMA rather than its
    symbol.  Its contract is exactly what this needs and says so: "for the PREDICATE and
    never for the field ... whether one declaration narrows another is a fact about the
    two TARGETS".  An arm's accepted set is a fact about its target too, and nothing of
    the target reaches a FIELD here -- what is declared is this node's own type over the
    merged member list, which is neither arm's.  So P2 is untouched: there is no class to
    copy, an enumeration is :attr:`compiler.TargetKind.ANNOTATION`, and the subject
    declared is one the target does not have (53 members against the target's 38).

    **A ``$ref`` beside a sibling does not dereference**, which is
    :func:`intersect.dereferenced`'s own gate: draft-07 ignores a ``$ref``'s siblings and
    the pipeline refuses that co-occurrence by name rather than reading it two ways.  Nor
    does a ``$ref`` chain: a target that is itself a reference states ``$ref``, which is
    not in :data:`_PURE_VALUE_SET`, so the read-through terminates after one hop by the
    purity test and not by a depth counter.  And where :attr:`
    compiler.Module.referenced` has no entry -- a document lowered outside a run, a
    target the run refused -- the answer is ``None`` and the arms lower as arms, which is
    the refusing default :attr:`compiler.Module.targets` and §3a's catalogue tables
    already have: §9 forbids a reading of the run, and a walk with no table minted
    nothing to invent.
    """
    if not isinstance(raw, Mapping):
        return None
    stated = intersect.dereferenced(dict(raw), mod.resolve_node)
    if not isinstance(stated, Mapping) or not set(stated) <= _PURE_VALUE_SET:
        return None
    # ``bundle.named_values`` is the SCREEN and not the reading: it is draft-07's own
    # "scalars only, and a list with one non-scalar member contributes NOTHING rather
    # than its scalar part", which is exactly the gate a member list has to pass to be a
    # value set at all.  The ORDER is then taken from the list, because the union below
    # is emitted in document order and a ``frozenset`` has none.
    if bundle.named_values(stated) is None:
        return None
    word = stated.get("type")
    if word is not None and not isinstance(word, str):
        return None
    return word, tuple(stated["enum"])


def one_value_set(node: nodes.Union, mod: compiler.Module) -> dict[str, Any] | None:
    """The ONE enumeration declaration a union of pure value sets IS, or ``None``.

    **A BARE ``oneOf``/``anyOf`` DECLARES WHAT ITS BRANCHES AGREE ON**, which is
    ``docs/plan/rebuild-plan.md``'s own sentence and the general rule this is an instance
    of: "Draft-07 admits an instance only through a branch, so a union every branch of
    which declares an object has declared an object as surely as ``type: object`` does --
    the same entailment the keyword reading already makes for ``contains`` implying an
    array."  Read for a VALUE SET instead of a container it says: a union every arm of
    which admits exactly the members it names admits exactly the members ANY of them
    names, so the node's accepted set is the UNION of the arms' member lists -- and an
    ``enum`` of that union is the same accepted set written once.  Nothing is widened and
    nothing is narrowed; the two declarations are equivalent, so this owes no
    approximation and no rung.

    **IT IS A RULE AND NOT A SITE.**  The gate reads the node's own declaration and its
    arms' declarations and nothing else -- no document path, no pointer, no member value
    -- which is what makes it survive a bundle bump: a document that starts or stops
    stating such a union is answered by the same sentence.  Measured over
    ``schemas/cache/3.2`` the population is **ONE**: the ``anyOf`` at
    ``media-buy/get-products-request.json#/properties/fields/items``, whose arms are a
    bare ``$ref`` to ``media-buy/product-fields.json#/items`` (38 members) and an inline
    ``enum`` (17), overlapping on ``media_buy_support`` and ``overlay_support`` and
    unioning to **53**.  So the rule fires once today and nobody should budget it as a
    family.

    **WHY IT IS ONE ENUMERATION AND NOT ``A | B``, which is the half that costs tests.**
    Upstream's own generator flattens this node (``domains.media_buy.
    get_products_request.Field1``, 53 members) and upstream's own kept machinery ITERATES
    the name our adapter binds to it: ``adcp/decisioning/_get_products_helpers.py``
    computes ``frozenset(f.value for f in GetProductsField)`` at module scope.  ``A | B``
    is a ``types.UnionType`` -- not iterable, and carrying no ``.MEMBER`` -- so the
    arms-union answer takes ``adcp.decisioning`` down at import, and with it 105 files and
    1,797 test functions.  That is not what makes the flattening correct; the paragraph
    above is.  It is what makes the correct answer worth reaching for.

    **The gate on the UNION's OWN node is three clauses and each one is the soundness
    argument, not a taste:**

    * ``len(branches) >= 2`` -- :func:`_arms`'s "a union of one is the branch itself, not
      a union" is still the right answer for a single arm, and a merge of one declaration
      would silently become the second spelling of it that refusal exists to refuse.
    * ``declares == (combinator,)`` and ``applied is None`` -- a sibling beside the
      combinator is a CONJUNCTION with every arm (§8), and an enclosing ``type`` word is
      one too (``_base.applied_schema``), so under either the arm's accepted set is
      narrower than its member list and the premise above fails.  :func:`
      composes_its_siblings` answers the same question for the siblings a class carries;
      this is stricter because a merged ``enum`` has nowhere to put any of them.
    * no ``annotations``, no ``extensions``, no ``faults`` -- an annotation or an ``x-``
      key at the union's own node would be DROPPED by a merge that keeps only ``enum`` and
      ``type``, and §3 drops no keyword silently; a node carrying a shape fault is refused
      by the kind's handler and is not a node to merge.  Population of each over this
      bundle: 0 at the one site.

    The merged declaration then goes through the PARSER, which is ``schema/nodes.py``'s
    own rule for exactly this move: §2's intersection rule "hands the merged declaration
    back to :func:`codegen.schema.parse.parse`", because the result has to be read as ONE
    node rather than composed out of several decided ones.  So the one reader of a raw
    mapping reads this one too, at the union's own pointer and position, and the
    enumeration row answers it with no knowledge that a combinator was ever there.
    """
    if len(node.branches) < 2:
        return None
    if tuple(node.declares) != (node.combinator,) or node.applied is not None:
        return None
    if node.annotations or node.extensions or node.faults:
        return None
    words: set[str] = set()
    silent = False
    # Keyed on ``(class, value)`` rather than on the value, because draft-07's ``enum``
    # compares as JSON and Python does not: ``True == 1`` and ``False == 0``, so a dedup
    # on equality alone would collapse two members a document states as distinct.
    members: dict[tuple[type, Any], Any] = {}
    for raw in node.branch_raw:
        arm = value_set(raw, mod)
        if arm is None:
            return None
        word, stated = arm
        words.add(word) if word is not None else None
        silent = silent or word is None
        for member in stated:
            members.setdefault((type(member), member), member)
    if len(words) > 1 or (words and silent):
        # Two different words is no word at all, and a word on SOME arms only cannot be
        # restated on the merge: it would assert about the silent arm's members a type
        # their own arm never asserted.  Either way the arms are not one value set this
        # reading can spell, so they stay arms.
        return None
    declaration: dict[str, Any] = {"enum": list(members.values())}
    if words:
        declaration["type"] = next(iter(words))
    return declaration


def lower(node: nodes.Union, mod: compiler.Module) -> ir.Decided | Refusal:
    """§4's union row, at the node's own POSITION: a base plus one class per branch at a
    document ROOT, and one ``A | B`` type below it.

    **Root and non-root are one path** (§5): what the position changes is this row's
    ANSWER and not which row answers.  ``node.position`` is the field that says which --
    the UNION knows its own position, which is also the fact §6 makes it TELL its enum
    branches rather than have them read a pointer.

    **A UNION OF PURE VALUE SETS IS AN ENUMERATION, and that arm is asked FIRST**
    (:func:`one_value_set`).  It is asked before the position dispatch because it is
    asked of the node's DECLARATION, exactly as :func:`composes_its_siblings` is: a node
    whose arms each admit only the members they name admits only the union of them at
    ANY pointer, so a root union of value sets and a nested one are one answer and not
    two.  The ROOT wrapper is then the one every enumeration root already gets
    (``emit.lower``'s ``ir.AliasDecl`` beside ``__adcp_schema__`` and ``strict_validate``),
    because what reaches it is an enumeration and nothing records that a combinator
    produced it.

    **A union carrying a SIBLING takes the base-plus-subclasses answer wherever it sits**
    (§8, widened 2026-10-27; :func:`composes_its_siblings`).  The position decides whether
    a document must export one symbol; the SIBLINGS decide whether there is a fact that
    needs a class to carry it.  Those are two questions and this asks both, which is why
    the dispatch is a disjunction and not a position test with a second branch inside it:
    a nested union stating ``properties`` and a root union stating none reach the same
    reader for opposite reasons.

    **AND SO DOES A UNION THAT DISPATCHES** (:func:`dispatches`, widened 2026-11-20;
    ``adcp-client-python-lfir``).  That is the second half of the same sentence: a
    DISPATCH KEY is a fact a base carries -- ``_BRANCH_DISCRIMINATOR``, read by
    ``_base.BranchDispatchMixin._branch_adapter`` -- so a union whose branches derive one
    needs the class for the same reason a union stating ``properties`` does.  Measured
    before the widening: of the bundle's 81 nodes stating ``discriminator`` beside a
    combinator, 25 had no class at the node, and ROOT-ness and the sibling screen were
    BOTH false at all 25 while one or the other was true at all 56 that did -- the 25
    differing from 40 of the 56 by position alone and by nothing their documents state.

    **AND SO DOES A UNION WHOSE BRANCHES ARE ALL CLASSES, WITH NO KEY AT ALL**
    (:func:`branches_are_all_classes`, widened 2026-12-06; ``adcp-client-python-ycfa``).
    That is the owner's ruling of 2026-12-04 and it retires the condition the disjunct
    above carries: a DISPATCH KEY decides HOW a payload reaches its branch and never
    WHETHER the branches have a parent, so a union that derives none still emits the base
    plus one subclass per branch and the key's absence costs the dispatch alone --
    ``_BRANCH_DISCRIMINATOR = ""`` and §4's third source, which is exactly what
    :func:`lower`'s ROOT disjunct has been emitting for a keyless root all along.
    Measured over the keyless residue: SIX occurrences of bundle 3.2 emitted two or more
    branch classes and nothing at the union's own pointer, each named at that function.

    Four disjuncts, four facts, one reader.

    **CONVERTED to node fields.**  The branch PLAN -- a branch's ``const`` pin, its
    ``required`` set, its title, its conjunct list -- is read off
    :attr:`nodes.Union.branch_raw`, which §6 keeps at the declaration level, and a
    branch's LOWERING takes :attr:`nodes.Union.branches`, the nodes the parser built at
    BRANCH.  The sibling screen is :attr:`nodes.Base.declares` at the node's own
    position, which is the parser's classification read by the table.
    """
    merged = one_value_set(node, mod)
    if merged is not None:
        parsed = schema.parse(
            merged, pointer=node.pointer, position=node.position, source=mod.source
        )
        if not isinstance(parsed, nodes.Enumeration):
            # :func:`one_value_set` builds a declaration whose only keys are ``enum`` and
            # ``type``, and ``schema.parse``'s arm order selects the enumeration arm on
            # ``"enum" in raw``.  The two can only disagree if one of them changes -- a
            # defect in this compiler and not an outcome of any document (§2) -- so it
            # raises the one exception no layer catches rather than refusing a document,
            # exactly as ``lower_composition``'s conjunct screen does.
            raise BuildFailure(
                f"{node.pointer}: a merged value set whose keys are "
                f"{sorted(merged)} parsed as {type(parsed).__name__}, so "
                "union.one_value_set and schema.parse's arm order disagree about what "
                "an enum node is"
            )
        decided = enum.lower(parsed, mod)
        if isinstance(decided, Refusal):
            return decided
        # **THE MERGE DECIDES THIS NODE'S TYPE AND DOES NOT UNMAKE ITS BRANCHES**, which is
        # §1's own export set read strictly: "every document ROOT, every union BRANCH and
        # every D2 type ALIAS", plus reading 6's inner nodes.  A branch is a node the
        # document STATES, at a pointer of its own, and it carries its own
        # ``__adcp_schema__`` and therefore its own graded pair -- none of which the
        # flattening above touches.  What the flattening replaces is the ``A | B`` this
        # node's TYPE used to be, and nothing else, so the walk decides the branches here
        # exactly as :func:`nested` does and the result is DISCARDED: the type is the
        # merged enumeration's.
        #
        # **MEASURED, AND IT IS WHAT DECIDES THE DESIGN RATHER THAN DECORATING IT.**
        # Upstream published BOTH words for this one site -- ``Fields`` (17, the inline
        # branch) and ``Field1`` (53, the flattened items node) -- and their kept machinery
        # imports both at MODULE SCOPE: ``adcp/decisioning/_get_products_helpers.py`` line
        # 40 is ``from adcp.types.domains.media_buy.get_products_request import Fields as
        # _RequestOnlyField`` beside line 66's iteration of ``GetProductsField``.  So a
        # flattening that stopped declaring the branch would trade one ``ImportError`` for
        # another and the 105 files it is meant to collect would stay hidden
        # (``adcp-client-python-69mi``, measured 2026-11-10 against the 9.6.1 wheel; the
        # row expected the branch class to GO and upstream's own import refutes that).
        # ``codegen/structure.py``'s join is structural, so each word lands on the
        # declaration whose value list it names and neither is spelled here.
        branches = _arms(node, mod, the_union_is_named=True)
        if isinstance(branches, Refusal):
            return branches
        return decided
    if (
        node.position is Position.ROOT
        or composes_its_siblings(node)
        or dispatches(node, mod)
        or branches_are_all_classes(node, mod)
    ):
        base = lower_union(node, mod)
        if isinstance(base, Refusal):
            return base
        return ir.Decided(ir.TypeRef(base, local=True))
    return nested(node, mod)


def nested(node: nodes.Union, mod: compiler.Module) -> ir.Decided | Refusal:
    """``A | B`` for a ``oneOf``/``anyOf`` at a pointer that is NOT a document root AND
    that states nothing beside the combinator.

    **A nested union carrying a SIBLING does not arrive here at all**
    (:func:`composes_its_siblings`, ``adcp-client-python-10l.34``).  §8 reaches a union at
    any position, so the siblings become a base and each branch a subclass of it, which
    is :func:`lower_union`'s answer and not this one.  What this function is for is the
    union that states NOTHING a class carries: there is no fact to give a class, so there
    is no class, and the union is one type.

    **NOR DOES ONE WHOSE BRANCHES ARE ALL CLASSES, WHICH IS THE LARGER HALF OF WHAT USED
    TO ARRIVE** (:func:`branches_are_all_classes`, the owner's ruling of 2026-12-04,
    ``adcp-client-python-ycfa``).  The sentence above is about a fact with nowhere to go,
    and a union whose every branch DECLARES a class has one: the branches themselves.
    They are alternatives, and alternatives need something to be alternatives OF -- so the
    parent is the fact, whether or not a dispatch key derives.  **What still arrives here
    is a union with a branch that is NOT a class**: a bare ``$ref`` branch lowering to
    another document's symbol, a scalar branch, an ``enum`` or a ``const`` branch.  Such a
    union genuinely has no hierarchy to state, because a base this module emits cannot be
    inherited by a class another document declares.

    **It is not the root row's shape and must not be.**  A root union emits a base
    carrying ``BranchDispatchMixin`` and one subclass per branch because a DOCUMENT must
    export one importable symbol that answers ``isinstance`` for every arm (§4).  A
    nested position exports nothing: it is a property's type, an element type or a
    mapping value, so what it needs is a TYPE -- which is exactly what
    ``lower.containers.multi_type`` already builds for a ``type`` LIST, through the same
    ``ir.TypeRef(container="union", ...)``.

    It is the SAME BRANCH of the one dispatch that :func:`lower_union` is, reached at a
    position that is not ROOT -- §5's "root and non-root are one path", so what the
    position changes is the arm's ANSWER and not which arm answers.  There was a table
    of root selectors above this and §14 step 5 deleted it: dispatching on a root's KIND
    is the second reading of the one the walk makes per node (§11), and both readings
    were ``lower.union.keyword`` plus ``rules.presence_only`` anyway.

    Measured on the 3.2 bundle, of the NODE'S POSITION and not of the document: of the
    32 deferred nested combinators **0 sit at a root**.  (Asked of the DOCUMENT instead
    the answer differs, which is why it is asked of the node: 2 of the 32 have a root
    step 5's population counts and 14 have one step 4's counts -- a measurement over a
    document says nothing about the position inside it.)  The other 4 of the 48
    deferrals that DO sit at a root are all on ``uniqueItems`` at a root ARRAY, which
    ``containers.array`` refuses at ROOT.

    **Each branch is decided by the same walk as any other node**, at its own
    ``<pointer>/<kw>/<i>``, which is what gives a branch that becomes a CLASS its own
    ``__adcp_schema__`` and therefore its own graded pair -- the root row's
    docstring states that mechanism and it is the one that grades these branches too.
    A branch's name is D3's (:func:`branch_identity`), and a branch with no identity
    needs none: it lowers to an annotation, and if it turns out to need a name anyway
    two branches collide and ``compiler.Module.declare`` refuses by name.

    **What this does NOT make as narrow as its document, named here rather than
    discovered later.**  ``A | B`` admits a value satisfying BOTH arms and a ``oneOf``
    refuses one, so the ``model_validate`` CONSTRUCTOR is wider than a ``oneOf`` at
    exactly that instance.  That is D4's standing trade and not a new one: the accepted
    set of every emitted class is ``strict_validate``, which validates against the
    document's own schema and so enforces the exclusivity, and ``lower/rules.py``
    records the identical ceiling for a conditional it cannot express as a rule.  A
    rule cannot close it either -- ``RuleBound`` reads ``__pydantic_fields_set__`` and
    exclusivity is a statement about values, not about which keys are present.

    **Two refusals stood here and are gone, because each one's stated reason was a
    claim about a harness that has since changed** (``salesagent-j3k2l.28``).  One
    refused a branch that was a LOCAL ``$ref`` and one refused a union whose shape
    ``harness._normalize`` folds, and both said the fold could not run where the
    document writes these shapes -- so a faithful class had no reading of its own
    document to be graded against.  ``_normalize`` reads the DOCUMENT with a ``$ref``
    root of its own, reads ``oneOf`` as well as ``anyOf``, and reads each branch
    through the finite-type rewrite one level down, so neither claim holds.  Measured
    by lifting each refusal and grading the population: the local-``$ref`` guard cost
    **8 documents** and the fold guard **9**, with no new report of any kind from
    either.  Together they took emitted from **691 to 702 of 1054 portable**.
    """
    # The sibling screen, with its own ``why``: a CONSTRAINING sibling of this node is a
    # conjunction with every branch, and the generic answer for a draft-07 keyword
    # promises a later row for something no row can carry here.  Same shape as the
    # ``$ref`` arm's "a sibling of $ref, which draft-07 ignores" -- and the same line
    # that arm draws between an annotation sibling and a constraining one, which is what
    # the TABLE's cells carry.
    #
    # ``type`` is CLAIMED beside the combinator, and :data:`_NESTED_SIBLING` carries the
    # whole reason: the parser has already handed the word to every branch
    # (``schema.parse._union``'s ``applied=``), so the fact is in the branches and needs
    # no slot on the union's own ``ir.TypeRef``.  §5(a)'s first bullet, §14 step 9's first
    # faithful row.
    refused = compiler.check_keywords(node, {node.combinator, "type"}, _NESTED_SIBLING, mod=mod)
    if refused is not None:
        return refused
    # **Asked AFTER the arms, and the order is §6's pure-map rule rather than taste.**
    # The derivation resolves a bare ``$ref`` branch's target (:func:`_targeted`), and
    # ``Module.target`` RECORDS the site it was asked at -- which is how the run decides
    # which documents it owes -- so asking first put one module into the tree that the
    # arms had not reached, measured as 866 -> 867 over ``test_emit.population()``.
    # Asked after, every target it reads has already been asked by the branch that holds
    # it, so the derivation adds no site and the emitted set is a function of the walk
    # and not of this question.  A refusal takes the document with it and there is
    # nothing to declare about a document nobody emits.
    decided = _arms(node, mod, the_union_is_named=the_unions_own_name_is_bound(node, mod))
    if isinstance(decided, Refusal):
        return decided
    _undetermined(node, mod)
    return decided


def _targeted(raw: Mapping[str, Any], parsed: nodes.Node, mod: compiler.Module) -> Inherited | None:
    """The CLASS a bare ``$ref`` branch names, or ``None`` where it names none.

    :func:`_inherited`'s reading without its refusals, for the one caller that is asking
    a QUESTION about the branches rather than declaring them: §4's dispatch derivation
    needs the target's property map and nothing else, and a target that is not a class --
    or a reference the run did not resolve -- names no property map, which the caller's
    own gate already answers for.  Refusing here instead would refuse a document for a
    derivation that is allowed to answer "I cannot separate these".

    **"Not a class" is :attr:`compiler.TargetKind.ANNOTATION` and not a missing shape**
    (``adcp-client-python-10l.55``), which is the same reading :func:`_inherited` makes,
    one function away: a UNION root is a class whose own ``properties`` carry a pin like
    any other's, so a branch referencing one is separable where that pin is distinct.

    **THE LOCAL ARM READS THE RECORDS AND DECLARES NOTHING
    (``adcp-client-python-6eek``, measured 2026-12-01).**  ``mod.target`` is the BINDER'S
    table and a binder resolves a CROSS-DOCUMENT reference -- its own words for a local
    pointer are "a pointer into this document, which is not a binding at all" -- while the
    EMISSION path resolves the same branch through :func:`compiler.local_reference`, which
    DECLARES the entry on demand.  Routing this predicate through that arm would emit a
    class as a side effect of being asked, which is the exact hazard the walk's own branch
    loop guards against.  So the local arm is :func:`compiler.local_target`: a pure read
    of the declaration and the shape :func:`declare_object` already wrote, keyed by the
    pointer -- the SAME two records the cross-document arm reads off the binder, through
    the same carrier, with no second shape derivation to disagree with the first.

    **WHERE THE WALK HAS NOT DECLARED THE TARGET YET, the answer is ``None`` and stays
    one.**  ``local_target`` reads ``mod.at``/``mod.shapes``; an entry nothing has lowered
    yet has no record there, so the shape is ``None``, the kind is ANNOTATION, and this
    returns ``None`` -- "this reading does not reach this node", exactly as an unresolved
    cross-document site reads.  Building the shape off ``mod.local``'s RAW node instead
    would be a second copy of what a class declares, and §3a's own discipline (one shape,
    written once by ``declare_object``) exists to keep that from happening.  Measured at
    the one site that needs this arm -- ``catalog-field-binding.json``'s
    ``#/oneOf/2/properties/per_item_bindings/items``, whose branches name
    ``#/definitions/ScalarBinding`` and ``#/definitions/AssetPoolBinding`` -- the ROOT
    union's own branches reference the same two entries, so ``lower_union`` has declared
    both before the items node is reached and the records are there to read.
    """
    if set(raw) - {"description", "deprecated"} != {"$ref"}:
        return None
    if not isinstance(parsed, nodes.Reference):
        return None
    if parsed.head:
        target = mod.target(parsed.uri, parsed.pointer)
        if isinstance(target, Refusal) or target.kind is compiler.TargetKind.ANNOTATION:
            return None
        return Inherited(symbol=target.symbol, shape=target.declares)
    target = compiler.local_target(mod, parsed.into)
    if target.kind is compiler.TargetKind.ANNOTATION or target.declares is None:
        return None
    return Inherited(symbol=parsed.into, shape=target.declares)


def _branches_of_shapes(
    node: nodes.Union, mod: compiler.Module
) -> list[Branch] | None:
    """This union's branch plan where EVERY branch is a shape, else ``None``.

    §4's three dispatch sources all take a :class:`Branch` list, so the list is what the
    two readers of them share: :func:`dispatches` asks the FIRST source of it and
    :func:`_undetermined` asks the first and the third.  **It was built twice and the
    second copy is what this function retires** -- the predicate that decides whether a
    union gets a class and the declaration that records what it cost when it does not
    were reading the same question off two constructions of the same list, which §9 names
    as how two answers to one question come apart.

    The plan is lighter than :func:`_plan`'s and deliberately so: nothing here declares a
    class, so a branch needs only the property map §4's derivation reads a pin off, and
    :func:`_targeted` is a pure lookup into the run's finished table.

    **THE SHAPE GATE IS THE SOUNDNESS AND IT IS THE HARNESS'S OWN TEST**: a branch whose
    applied type is not an object has no class, so there is no subclass for it to be and a
    union holding one is in neither reader's set.  ``None`` says exactly that, and both
    callers read it as "this reading does not reach this node".
    """
    if len(node.branches) < 2 or not all(isinstance(b, Mapping) for b in node.branch_raw):
        return None
    planned = [
        Branch(
            pointer=parsed.pointer,
            node=raw,
            parsed=parsed,
            # **A bare ``$ref`` branch's fields are the TARGET's, resolved the way
            # :func:`_inherited` resolves them**, because §4's derivation reads a pin off
            # a property map and a reference has none of its own.  The resolution is a
            # finished lookup either way -- the binder's table for a cross-document
            # reference, the records the walk already wrote for a local one -- and this
            # call has no effect of its own, so the derivation cannot reorder what the
            # run emits (§6's pure-map rule; the import is ``_arms``'s to record when it
            # lowers the branch).  A target with no :class:`compiler.Shape` is not a
            # class, so ``inherits`` stays ``None`` and the shape gate below drops the
            # whole union.
            inherits=_targeted(raw, parsed, mod),
            forbids=forbidden_names(parsed, raw),
        )
        for parsed, raw in zip(node.branches, node.branch_raw, strict=True)
    ]
    applied = [applied_type(node, i) for i in range(len(planned))]
    if not all(
        plan.inherits is not None
        or word == "object"
        or (word is None and plan.node.get("properties"))
        for word, plan in zip(applied, planned, strict=True)
    ):
        return None
    return planned


def dispatches(node: nodes.Union, mod: compiler.Module) -> bool:
    """Do this union's branches DERIVE §4's first dispatch source?  (``adcp-client-python-lfir``)

    **A UNION THAT DISPATCHES NEEDS A CLASS TO DISPATCH FROM, AT ANY POSITION**, and that
    is the same sentence §8 already says about a sibling, said about the other fact a base
    carries.  ``_BRANCH_DISCRIMINATOR`` is written on the BASE and
    ``_base.BranchDispatchMixin._branch_adapter`` is what reads it, so a union whose
    branches pin a shared property to distinct consts has a fact with nowhere to go
    unless a base is declared for it -- exactly as a union stating ``properties`` does.

    **MEASURED, which is why this is a third disjunct and not a position test.**  Over the
    81 nodes of bundle 3.2 that state ``discriminator`` beside a ``oneOf``/``anyOf``, 56
    had a class at the node and 25 did not, and
    ``survey/discriminated_without_base.py`` reports every one of the 25 as CASE A -- the
    case the other 56 get.  Instrumenting :func:`lower`'s dispatch over a full compile
    split them with no residue: ROOT accounted for 40 of the 56 and
    :func:`composes_its_siblings` for the other 16, and **both disjuncts were false at all
    25**.  The 25 and 40 of the 56 state the SAME declaration -- ``{oneOf}`` or
    ``{oneOf, type}`` -- so the two populations differed by POSITION alone and by nothing
    the document says about the node, which is what makes "the predicate is too narrow"
    the diagnosis rather than "the documents differ".

    **DERIVED FROM THE BRANCHES AND NEVER FROM THE KEYWORD**, which keeps §6 intact.
    §6's ``discriminator`` row is "Nothing on the class ... it CONFIRMS a dispatch key the
    branches already state -- it does not establish one", so a predicate reading the
    keyword would make a class's EXISTENCE a function of an annotation and would emit two
    shapes for two spellings of one statement.  :func:`discriminator` is the derivation
    and it is asked here exactly as :func:`_undetermined` asks it.  Measured, the
    difference is 16 nodes: 40 nested unions of the bundle derive a dispatch key and only
    24 of them state the keyword, so a keyword-reading predicate would leave 16 nodes
    dispatching with no base and would have been wrong about which population it served.

    **AND IT IS NOT THE THIRD SOURCE.**  :func:`overlapping`'s structural dispatch is a
    FALLBACK that needs no key, and a union reaching it at a nested position is the plain
    ``A | B`` §4's declaration row already accounts for (:func:`_undetermined`).  What this
    disjunct is about is the one fact a base must carry and an annotation cannot.
    """
    # **A POSITION THE DOCUMENT DOES NOT STATE GETS NO CLASS, WHICH IS §4's OWN LIMIT ON
    # THIS DISJUNCT** (:attr:`compiler.Module.stated`, ``adcp-client-python-lfir``).  §2's
    # intersection merges a base's declaration into a narrowing restatement, so the walk
    # legitimately reaches a node at a pointer only the BASE states a keyword under:
    # ``adagents.json`` states ``{"minItems": 1}`` at
    # ``#/oneOf/1/allOf/0/anyOf/0/properties/authorized_agents`` and no ``items`` key under
    # it, and an ``ELEM`` node carrying the base's array declaration arrives at
    # ``…/authorized_agents/items`` all the same.  Deciding that node's TYPE off the merge is
    # right; DECLARING a class there is not, because ``__adcp_schema__`` would name a
    # position no document holds -- so the class could not be graded and
    # ``tests_emit/test_every_class_is_stamped_at_a_pointer_its_record_holds.py`` reports it.
    #
    # **IT IS THIS DISJUNCT'S LIMIT AND NOT THE OTHER TWO'S.**  A ROOT is a pointer every
    # document states, and :func:`composes_its_siblings` fires on a node that STATES a
    # sibling of its own, so neither can reach a position the text does not hold.  This one
    # reads the BRANCHES, which the intersection supplies, so it is the one that can -- and
    # the owner's ruling of 2026-11-17 is the same sentence from the document's side:
    # ``lower.inherited._nearest_combinator`` quotes it as "a branch does not admit on its
    # own ... a restriction-only BRANCH describes a set no wire position is ever checked
    # against and a class minted for it is the defect".
    #
    # **Measured: it screens 1 node of the 39** --
    # ``adagents.json#/oneOf/1/allOf/0/anyOf/0/properties/authorized_agents/items`` -- and
    # that document's OTHER dispatching site, ``#/oneOf/1/properties/authorized_agents``
    # ``/items``, is a pointer the text states and keeps its base.  The branches do not stop
    # being lowered: the union still answers :func:`nested`'s one type, which is what every
    # position reached this way got before this disjunct existed.
    if mod.stated and node.pointer not in mod.stated:
        return False
    planned = _branches_of_shapes(node, mod)
    if planned is None:
        return False
    return bool(discriminator(planned, dispatch_key(node), node.required))


def branches_are_all_classes(node: nodes.Union, mod: compiler.Module) -> bool:
    """Does every branch of this union DECLARE a class?  Then the union IS their parent.

    **THE OWNER'S RULING OF 2026-12-04** (``adcp-client-python-ycfa``), asked of a union
    that derives no dispatch key at all and given in the shape of the thing a developer
    wants to say:

        *"you want to be able to say that whatever you're working with is A or B -- in
        this case it is the postal area, or it is the brand claims response. You're not
        sure if it is the success response or failure response or some other response,
        but you know that it is the brand claims response."*

    So **the key's absence decides only HOW a payload is dispatched and never WHETHER a
    parent exists.**  :func:`dispatches` reads §4's FIRST source and makes the CLASS
    conditional on it, and that is the line this disjunct removes: a union whose branches
    are each a class is a parent and its branches are subclasses, at every position, which
    is ``CLAUDE.md``'s four obligations said once rather than twice.

    **MEASURED, AND IT IS WHAT MAKES THIS A FOURTH DISJUNCT RATHER THAN A WIDENING OF THE
    THIRD.**  Read off ``survey/union_census.py``'s own table over bundle 3.2 (buckets
    ``C`` and ``F`` -- object-ish combinator, no class at the node -- joined to the
    ``branch_classes`` column, DISTINCT, because the column lists a class once per branch
    CHILD and the naive reading answers 20): **302 occurrences carry no class at the node
    and SIX of them already emit two or more distinct branch classes.**  Those six are the
    whole population, and at each one obligations 1 and 3 are impossible while 2 and 4
    already hold -- the branch classes construct and ``strict_validate`` carries the
    document's rule, so no payload is unsendable and what is missing is the subject:

    ===================================================================== ==== =========
    occurrence                                                              kw  branches
    ===================================================================== ==== =========
    ``adagents.json#/oneOf/1/allOf/0``                                    anyOf     6
    ``brand/verify-brand-claims-response.json#/definitions/result_entry`` oneOf     2
    ``core/geo-region-support.json#/properties/countries``
    ``/additionalProperties``                                             anyOf     2
    ``core/requirements/image-asset-requirements.json#/properties/bleed`` oneOf     2
    ``media-buy/sync-reporting-receipts-response.json``
    ``#/properties/results/items``                                        anyOf     5
    ``registries/v1-canonical-mapping.json#/properties/mappings/items``
    ``/properties/v1_pattern``                                            oneOf     2
    ===================================================================== ==== =========

    **THE CLEANEST WITNESS IS ONE DOCUMENT READ TWICE.**
    ``brand/verify-brand-claims-response.json#`` has two keyless branches and GETS a base
    carrying the dispatch mixin; ``#/definitions/result_entry`` has two equally keyless
    branches and got NOTHING.  One statement rendered two ways by POSITION alone, which is
    verbatim :func:`dispatches`' own diagnosis one function up -- and
    :func:`lower`'s ROOT disjunct has been emitting a keyless base all along
    (``core/postal_area.py``'s ``PostalArea`` carries ``_BRANCH_DISCRIMINATOR = ""``), so
    the compiler already did the right thing at a root and the wrong thing one position in.

    **READ OFF THE DECLARATION AND RESOLVING NOTHING**, which is why it is
    :func:`declares_a_class` and not :func:`_branches_of_shapes`.  That function resolves a
    bare ``$ref`` branch's target to ask whether it has a property map, and §4's shape for
    a nested union's bare-``$ref`` branch is the TARGET's symbol -- a class another document
    declares, which cannot inherit a base this one emits.  A union holding one would get a
    base its own branches do not all descend from, and
    ``tests_emit/test_the_hierarchy_is_preserved.py`` names that "the same defect read from
    the other side".  So it is EVERY branch and not two or more, and the reading needs no
    resolution: :func:`declares_a_class` asks the branch's own declaration for an
    object-ish ``type`` and a ``properties`` or ``allOf`` to make a class out of.  All six
    occurrences above state ``properties`` at every branch, so none is screened by this.

    **TWO BRANCHES AT LEAST, because ``lower_union`` refuses a union of one by name** ("a
    union of one is the branch itself, not a union") where :func:`nested` lowers it as the
    branch's own type.  An empty ``all()`` would hand that refusal a document the walk
    reaches today, which is a document LOST rather than a base gained.

    The ``mod.stated`` screen is :func:`dispatches`' and is read there: a position only a
    composed BASE states a keyword under gets no class, because ``__adcp_schema__`` would
    name a pointer no document holds.
    """
    if mod.stated and node.pointer not in mod.stated:
        return False
    if len(node.branches) < 2:
        return False
    return all(declares_a_class(node, i) for i in range(len(node.branches)))


def _undetermined(node: nodes.Union, mod: compiler.Module) -> None:
    """§4's declaration row at a NESTED union, which is the ROOT's own answer here.

    "A union matching none of the three emits a plain ``A | B`` over its branches and
    declares an approximation at the union's pointer" -- and a nested
    union IS a plain ``A | B`` over its branches, so §5's "root and non-root are one
    path" applies to the DECLARATION exactly as it applies to the type.  Each branch of
    shapes is a class at its own ``#/<kw>/<i>`` pointer (:func:`_arms`), the arms are
    tried in the document's order, and WHICH branch an overlapping payload becomes is
    then a property of declaration order: the same fact dropped, at the other position.

    **Found by §8's third equality, in the SILENT direction**
    (``adcp-client-python-10l.21``'s third instalment).
    ``harness.inseparable_unions`` draws no distinction between a root and a nested
    pointer and must not: its ONE exclusion is a union "whose branches are NOT all
    shapes", because then "there are no branch classes to order", and a nested union of
    shapes has them.  5 pointers reported "the derivation cannot separate these branches
    and nothing declares it" once the documents holding them began emitting --
    ``content-standards/create-content-standards-request.json`` and
    ``content-standards/update-content-standards-request.json`` at both
    ``/properties/calibration_exemplars/properties/{pass,fail}/items/oneOf``, and
    ``registries/v1-canonical-mapping.json`` at
    ``/properties/mappings/items/properties/v1_pattern/oneOf``.

    **The derivation is the ROOT's, called with the branches this position has**, which
    is what keeps one reading of §4's three sources rather than a second:
    :func:`discriminator` is the first source, :func:`overlapping` the third, and both
    take a :class:`Branch` list.  The plan is lighter than :func:`_plan`'s and
    deliberately so -- a bare ``$ref`` branch of a NESTED union is a member TYPE and not
    a class with two bases, so there is nothing to resolve and ``inherits`` is ``None``
    for every branch.  The SHAPE gate is what makes that sound and it is the harness's
    own test, read on this side: a branch whose applied type is not an object has no
    class, so such a union is not in the set either half ranges over.

    Returns ``None`` and writes on the module, because an approximation is ADDITIVE (§2):
    a refusal propagates and this does not, so a branch that refuses below simply takes
    the document with it and the declaration goes with the module nobody emits.
    """
    kw = node.combinator
    planned = _branches_of_shapes(node, mod)
    if planned is None:
        return
    # **A union that derives a dispatch key no longer arrives here at all**
    # (:func:`dispatches`, ``adcp-client-python-lfir``): it takes :func:`lower_union`'s
    # answer, so there is no ``A | B`` to declare an approximation about.  The call is
    # kept rather than dropped because this function is also reached for a union whose
    # dispatch the branches state and whose BASE a refusal below took away, and because
    # one reading of §4's first source is the whole point of :func:`_branches_of_shapes`.
    #
    # **NOR DOES A UNION WHOSE BRANCHES ARE ALL CLASSES, AND THE DECLARATION TRAVELS WITH
    # IT** (:func:`branches_are_all_classes`, 2026-12-06).  Such a node now takes
    # :func:`lower_union`, which declares the same ``oneOf`` WIDENING at the same
    # :attr:`nodes.Union.stated_at` and for the same reason -- the overlap is a fact about
    # the BRANCHES and not about which function read them -- so the approximation is not
    # lost with the ``A | B``, it is written one function over.  What a base buys is the
    # PARENT, which §4's third source dispatches through; what it does not buy is
    # exclusivity, which is why the declaration survives the hierarchy.
    if discriminator(planned, dispatch_key(node), node.required):
        return
    if not overlapping(planned, node):
        return
    # :attr:`nodes.Union.stated_at` for :func:`lower_union`'s reason, one position over:
    # the pointer is where the document WRITES the combinator, which both sides of §8's
    # third equality read.
    #
    # **AND THE COMBINATOR DECIDES, for :func:`lower_union`'s reason and by the same §4
    # sentence** (corrected 2026-11-16): WIDENED where it is ``oneOf``, because "exactly
    # one" refuses the instance that matches two branches and ``A | B`` admits it, and
    # NOTHING where it is ``anyOf``, because ``A | B`` admits exactly what "at least one"
    # admits.  "§5's root and non-root are one path" applies to the KIND as much as to
    # the type, which is why this is the same two lines here as there -- and all 5
    # pointers this site was found by are ``oneOf``.
    if kw != "oneOf":
        return
    approximate.declare(
        mod,
        f"{node.stated_at}/{kw}",
        kw,
        node.position,
        node.branch_raw,
        Reason.THE_UNION_CANNOT_COUNT_ITS_BRANCHES,
        kind=ir.WIDENED,
    )


def the_unions_own_name_is_bound(node: nodes.Union, mod: compiler.Module) -> bool:
    """Is the union's OWN derived name already BOUND at the union's own pointer?

    This is the question :attr:`names.Branch.index` is set from, and it is a question about
    the NAME's availability rather than about the branch's kind.  §4 gives a branch no
    candidate of its own answers the union's own derived name -- ``names.candidate_names``'
    ``or (parent,)``, which is what a member TYPE has always been spelled with -- and that
    fallback needs the name to be FREE.  Where something binds it at the union's own
    pointer the branch falling back to it is the SECOND node of the document deriving one
    class name, and §4's collision rule refuses by name rather than picking.  So the
    branch needs a word of its own, and §4's candidates 5 to 7 are the words it has.

    **TWO THINGS BIND A NAME AT A UNION'S OWN POINTER AND THE FLAG USED TO READ ONE.**
    That is the whole of ``adcp-client-python-lfir``'s successor defect:

    * :func:`one_value_set` -- the merged enumeration is declared AT the pointer, whatever
      the position.  :func:`lower` states this one itself, because the producer is the
      MERGE and no reading of the node can see it.
    * **a pointer a ``$ref`` NAMES**, which is this function and is what was missed.
      ``compiler.lower_node``'s ``pointer in mod.named`` arm calls ``names.name_the_node``
      for exactly these, because §2 makes a fragment reference resolve to a symbol the
      target module DECLARES -- so a ``definitions`` entry that is a nested union binds its
      own derived word as an ``Annotated`` ALIAS, and an alias is a name taken as surely as
      a class is.  ``mod.named`` is a function of the BUNDLE (``bundle.named_nodes``) and
      not of the run's document set, so this answer cannot vary with which other documents
      an emission happened to name.

    **ASKING THE MODULE IS WHAT MAKES IT ONE READING AND NOT A THIRD.**  The condition
    below is the one ``compiler.lower_node`` already binds on, read here instead of
    re-derived: nothing splits a pointer and nothing counts a position out of a path (§6),
    so the two readers cannot come to disagree about one node.

    **A ROOT IS NOT A THIRD PRODUCER, AND THE MEASUREMENT IS WHY RATHER THAN THE ARGUMENT.**
    §4's D2 does bind a root's own word at the root's own pointer -- ``compiler.
    declare_alias``, from :func:`_alias` -- so the sentence above is TRUE at ROOT and a
    disjunct for it looks owed.  It is not, because no branch there has a name to collide:
    :func:`_alias` is reached only where ``states_a_scalar_instance`` holds and NO branch
    ``declares_a_class``, and ``lower.enum.resolves_no_name`` makes an untitled branch of a
    ROOT union a ``Literal`` of its members rather than an enumeration -- so the branch
    declares nothing, ``names.assign`` never spells it, and an index on it is inert.
    Measured over the patched 3.3 bundle: ``core/geo-place-system.json`` and
    ``core/geo-place-type.json`` are the shape :func:`_alias`' own paragraph named and both
    EMIT, as ``Literal['geonames', ...] | HTTPSURL``.  A disjunct with a population of zero
    and a stale sentence behind it is how a later row comes to delete a reachable arm, so
    the root case is recorded there and not asserted here.

    **IT IS NOT "THE BRANCH IS A CLASS", AND THE TWO COINCIDE ANYWAY** -- which is why this
    predicate is about availability and the measurement says it must be.  ``names.assign``
    ranges over ``mod.declarations``, so a branch that lowers to an ANNOTATION has no chain
    in the collision set at all and an index on it is inert; the index is consequential
    exactly where the branch DECLARES.  Read the other way round -- an index wherever the
    branch is a class -- it renames the class branches whose union's name is FREE, which is
    the measurement ``names.branch_candidates`` carries against ungating candidates 5 to 7:
    ``FailureKind`` became ``FailureKindString``, ``Language`` became
    ``LanguageSupportedSupportedLanguages`` and nine more good names were replaced by their
    own members.  Those eleven are class branches of unions nothing else names, so the
    fallback is available to them and taking it is correct.
    """
    return node.pointer in mod.named


def _arms(
    node: nodes.Union, mod: compiler.Module, *, the_union_is_named: bool = False
) -> ir.Decided | Refusal:
    """The ``A | B`` itself, with no sibling screen: the two callers differ in that alone.

    :func:`nested` screens the node's siblings and :func:`_alias` does not, because a
    root's own keywords are screened at ROOT by :func:`lower_union` before the alias shape
    is chosen -- and the root's ``type`` has gone INTO every branch rather than having
    nowhere to go, which is what that screen is about.  One reading of the arms for both,
    so the two positions cannot come to disagree about one branch list.

    **``the_union_is_named`` IS §4's LAST CANDIDATES BECOMING REACHABLE, and the UNION is
    what knows it** (§6: a child never reconstructs its parent).
    :attr:`names.Branch.index` carries the whole of the difference between the two
    positions a branch is named at -- "a NESTED union is a TYPE, and a branch that lowers
    to an annotation needs no name at all ... the branch falls back to the union's own
    derived name" -- and that fallback has one precondition the field's docstring leaves
    implicit: the union's own derived name must be FREE.  A branch falling back to a name
    the union BOUND is the second node in the document deriving one class name, which §4's
    collision rule refuses by name rather than picking (measured:
    ``media-buy/get-products-request.json`` refused on ``title`` at
    ``/properties/fields/items/anyOf/1``, "two nodes in this document derive the class name
    'GetProductsRequestFieldsItem'").  So the caller that took the name says so, and the
    candidates §4 provides for exactly this -- the branch's own ``description``, its
    ``properties`` keys, its ``type`` word -- are the ones that apply.  It is a FIELD the
    union hands down and never a reading of the pointer, which is
    :attr:`names.Branch.index`'s own rule.

    **THE FLAG IS A PRECONDITION AND :func:`one_value_set` IS ONE PRODUCER OF IT, WHICH IS
    THE CORRECTION** (``adcp-client-python-lfir``'s successor, 2026-12-08).  This docstring
    read the precondition off its first producer and the call sites valued it that way, so
    a union that bound its own word any OTHER way reported the collision instead of the
    gap: measured, ``trust/v1/trust.json`` refused on ``title`` at ``/definitions/role``
    with "two nodes in this document derive the class name 'TrustJsonRole'", because
    ``#/definitions/role`` is a pointer a ``$ref`` NAMES and the annotation alias
    ``compiler.lower_node`` binds there is just as much a name taken as an enumeration is.
    :func:`the_unions_own_name_is_bound` is the predicate, stated once and asked of the
    MODULE; this parameter is unchanged and the two callers that were answering it from one
    producer now ask it.
    """
    kw, pointer = node.combinator, node.pointer
    if len(node.branches) < 2:  # a union of one is not a union
        return Refusal(
            kw,
            pointer,
            f"{len(node.branches)} branch: a union of one is the branch itself, not a union",
            kind=Kind.VERDICT,
        )
    arms: list[ir.TypeRef] = []
    for i, parsed in enumerate(node.branches):
        at = parsed.pointer
        branch = node.branch_raw[i]
        if not isinstance(branch, Mapping):
            return Refusal(
                kw,
                at,
                f"a branch is {type(branch).__name__}, not a schema",
                kind=Kind.VERDICT,
            )
        # **§4 "Names"'s branch rules as a HOP, and NO INDEX**: a nested union is a TYPE,
        # so a branch that lowers to an annotation needs no name of its own, and §4's
        # fourth rung has nothing to apply -- the branch falls back to the union's own
        # derived name, which is what a member type has always been spelled with.  Spending
        # the index here would put ``Branch<i>`` into an ancestor segment of every class
        # the branch declares BELOW it, which §4's nested rule is the whole argument
        # against.
        #
        # **UNLESS THE UNION ITSELF TOOK THAT NAME**, which is ``the_union_is_named`` and
        # the docstring above carries the whole of the reason: the fallback needs the
        # union's own derived name to be free, and :func:`one_value_set` declares at the
        # union's own pointer.  The index is then the rung §4 provides for a branch with no
        # other identity, and the ancestor-segment objection does not arise at the one
        # shape that reaches this: every branch of a merged value set is an enumeration or
        # a bare ``$ref``, so no branch declares anything BELOW it for a segment to reach.
        mod.hops[at] = replace(
            _naming_facts(branch, branch.get("properties")),
            parent=pointer,
            **({"index": i} if the_union_is_named else {}),
        )
        # A NESTED union's branch is NOT ``objectish``: §4 makes a branch of a ROOT union
        # a class whatever it states, and a nested union's branch is a member TYPE, so a
        # branch stating ``properties`` with no ``type`` word is refused here exactly as
        # any other nested node stating one is.  The union tells the branch (§6), and the
        # telling is the parser's descent now (:attr:`nodes.Union.branches`).
        decided = compiler.lower_node(
            parsed,
            mod,
            # **§6: the UNION knows its own position and TELLS the branch.**  "An untitled
            # BRANCH of a root union -> a ``Literal`` of the members" is a statement about
            # the enclosing union, so ``lower.enum.resolves_no_name`` is handed the fact
            # rather than reconstructing it from ``pointer.split("/")``.  A branch under a
            # ``properties`` segment takes that property's own derived name and keeps its
            # ``StrEnum``; a branch of a root union takes none, because the root's own
            # class holds the only name that position derives.
            of_a_root_union=node.position is Position.ROOT,
        )
        if isinstance(decided, Refusal):
            return decided
        # **The branch's own bound rides on the branch's own TYPE, never on the field
        # holding the union** (section 5's ``minItems``/``maxItems`` row, and section
        # 2's reasoning for every constraint).  The field holds the other branches too,
        # so a bound written there would refuse values the document accepts --
        # ``Annotated[str | int, Field(min_length=4)]`` applying a string's bound to the
        # integer branch, which is ``containers.multi_type``'s named defect at the
        # other spelling of the same shape.  ``compiler.carried`` is where the three
        # positions with no field of their own ask for a named type, and it refuses a
        # shape the alias module cannot spell rather than dropping it.
        arm = compiler.carried(decided, at, "this branch", mod)
        if isinstance(arm, Refusal):
            return arm
        arms.append(arm)
    unique = ir.deduped(arms)  # document order, deduped; see ir.deduped for why not a hash
    if len(unique) == 1:
        # Two branches that lower to one type are one type, and saying ``X | X`` would
        # be a second spelling of it.  ``multi_type`` dedupes for the same reason.
        return ir.Decided(unique[0])
    return ir.Decided(ir.TypeRef(container="union", of=unique))


def _inherited(parsed: nodes.Node, mod: compiler.Module) -> Inherited | Refusal:
    """Resolve a bare ``$ref`` branch's target: the class it subclasses and its fields.

    §4: a ``$ref`` branch is a class with TWO BASES, and the target is the one that
    supplies the fields.  So the target has to be a CLASS, and the two things this needs
    off it -- the symbol and the :class:`compiler.Shape` -- are the two things a ``$ref``
    conjunct's base already takes from ``mod.target`` in ``lower.composition.lower_composition``.

    **``compiler.lower_node`` is what reads the reference**, and it is read ONCE here,
    because its ``$ref`` arm is the one place in this generator that decides
    which of the two resolutions a reference is: an absolute one binds a module and
    imports its symbol, a LOCAL ``#/...`` one names a node of the document being written
    and ``compiler.local_reference`` declares it.  Reading the ``#`` here instead would
    be a second reading of ``bundle.split_ref``'s delimiter -- which that function's own
    docstring names as how a binder and a resolver come to disagree about which document
    a reference names -- and a lowering may not import ``bundle`` at all (§3's one
    dispatch seam).

    **THE QUESTION IS "IS THE TARGET A CLASS", AND IT IS ASKED OF
    :class:`compiler.TargetKind`** (``adcp-client-python-10l.55``).  It was asked of
    whether the target had a :class:`compiler.Shape`, and the two come apart at exactly
    one of §4's three root outcomes:

    * a flat OBJECT root -- a class, and its shape is the fields this branch inherits.
    * a UNION root -- a class as well (``BranchDispatchMixin`` plus the model base), whose
      shape is the root's OWN fields.  §4's branch rule wants it: "the target, which
      supplies the fields, and the union's base, which supplies the dispatch", and §4
      part 3 is what makes it sound -- "the class that gets the union is the one that
      DECLARES ``_branch_models``", so a branch subclassing it keeps its own schema.
    * a SCALAR root -- an ``Annotated`` alias, not a class at all, and subclassing one is
      a ``TypeError`` at import.  The refusal below is this case's and names it.

    Asking for a shape refused the middle one with the last one's sentence: measured,
    ``core/assets/asset-union.json`` at ``/oneOf/3`` reported "VASTAsset is not a class"
    of a class, because ``emit.answer`` nulled a union base's shape on §5's ``$ref`` row
    at CONJ -- a different POSITION's answer to a different question.

    **BOTH BRANCHES READ ONE CARRIER**, which is :class:`compiler.Target`: the LOCAL arm is
    told apart by :attr:`nodes.Reference.head` -- the parser's own reading of the document
    half, so this row re-reads no ``#`` (§3's one dispatch seam) -- and
    ``compiler.local_target`` wraps the two records ``declare_object`` wrote for a node of
    THIS module in the same carrier the run built for a node of another.  So the kind is
    one derivation (``compiler.target_kind``) and the shape is one invariant
    (:attr:`compiler.Target.declares`), stated once each rather than once per arm.
    """
    pointer, uri = parsed.pointer, getattr(parsed, "uri", "")
    decided = compiler.lower_node(parsed, mod)
    if isinstance(decided, Refusal):
        return decided
    symbol = decided.type.path
    if not decided.type.local:
        # Not a symbol at all -- a scalar, a container or a literal -- so there is no
        # class, and nothing names a declaration to ask the kind of.  Asked FIRST, before
        # either lookup: a container's :attr:`ir.TypeRef.path` is ``""``, which is also
        # the pointer of the document's ROOT, so a lookup keyed on the path would hand
        # this branch the root's own class.
        return Refusal(
            "$ref",
            pointer,
            f"this branch references {uri}, which the walk lowers to the "
            f"annotation {symbol or decided.type.container or 'Any'!r} rather than to "
            "a class: a "
            "branch is a class with two bases and an annotation cannot be one of them",
            kind=Kind.VERDICT,
        )
    bound = (
        mod.target(uri, pointer)
        if getattr(parsed, "head", "")
        else compiler.local_target(mod, symbol)
    )
    if isinstance(bound, Refusal):
        return bound
    if bound.kind is compiler.TargetKind.ANNOTATION:
        return Refusal(
            "$ref",
            pointer,
            f"{symbol} is not a class but an Annotated alias, which section 4 makes of a "
            "SCALAR root, and subclassing one is a TypeError at import -- so it cannot be "
            "the base a $ref branch takes its fields from",
            kind=Kind.VERDICT,
        )
    return Inherited(
        symbol=symbol,
        shape=bound.declares,
        # **§4's union row, AND WHERE THE TARGET IS ITSELF A UNION ROOT THAT DECLARES
        # NOTHING, THE BRANCH DISTRIBUTES** (``adcp-client-python-iw7``).  "The target,
        # which supplies the fields" is true exactly while the target declares fields of
        # its own; a dispatch root whose every property sits on its branches declares
        # none, so a two-base class over it inherits an EMPTY field set, dispatches
        # nothing -- §4 part 3 gives the union to the class that *declares*
        # ``_branch_models`` and this derived class does not -- and ``extra: ignore``
        # drops the whole payload.  Measured on both sites:
        # ``model_fields_set == set()``, ``model_extra is None``, and
        # ``model_dump(mode="json", by_alias=True)`` is ``{}`` from a payload the
        # document admits.
        #
        # **THE CONDITION WAS THE TARGET'S OWN FIELD SET AND IS NOW WHETHER IT DISPATCHES,
        # AND THAT REVERSES §4's OWN SENTENCE ON PURPOSE** (``docs/plan/the-nine-undeclared-widenings.md``
        # cause A; the owner's four obligations, ``CLAUDE.md`` -> *"A UNION IS A PARENT AND
        # ITS BRANCHES ARE SUBCLASSES -- AT EVERY UNION, NOT MOST"*).  §4 reads, in bold:
        # *"The condition is the target's own field set, not whether it dispatches: a
        # target root that dispatches AND declares properties of its own is the ordinary
        # case and the two-base rule is right for it."*
        #
        # **THAT CONDITION IS UNDER-DETERMINED BY ITS OWN REASON, which is why it moves.**
        # The paragraph above names THREE defects of a two-base class over a dispatch root
        # -- an empty field set, *"dispatches nothing -- the union is carried by the class
        # that DECLARES ``_branch_models`` and this derived class does not"*, and
        # ``extra: ignore`` dropping the payload.  The first and third are facts about the
        # FIELD SET and the condition fixes both.  **The second is not, and it survives the
        # condition unchanged**: a two-base class over a dispatching target declares no
        # ``_branch_models`` whether or not the target declares fields, so it dispatches
        # nothing either way.
        #
        # Measured over bundle 3.2 (the artifacts are named in the doc above): **12 arms
        # are the surviving case** -- 11 of ``core/async-response-data.json``'s 16 ``$ref``
        # arms, whose targets each carry real branch subclasses, plus
        # ``core/assets/asset-union.json#/oneOf/4`` over ``core/assets/display-tag-asset.json``.
        # At every one of the 12 the arm had 0 subclasses, an empty
        # ``_BRANCH_DISCRIMINATOR``, and admitted a payload its own TARGET refuses:
        # ``UpdateMediaBuyResponse`` refuses ``{"errors": [], "media_buy_id": "",
        # "revision": 1, "status": "completed"}`` with five errors naming its arms and
        # ``AdCPAsyncResponseDataUpdateMediaBuyResponse``, restating the same node, took it.
        # Six of the 12 were red at ``test_the_grade_is_green``'s ``undeclared`` column and
        # six were green by WITNESS COVERAGE alone -- the check starts from the accepted
        # instance drawn at each pair, so whether the perturbation lands outside every arm
        # is an accident of the draw and not a fact about the class.
        #
        # **THE 580 FIGURE THE OLD COMMENT STOOD ON DOES NOT RANGE OVER THIS CONDITION.**
        # "580 classes of this tree have a dispatching base AND fields" counts every class
        # whose base dispatches, which is overwhelmingly a union's OWN branches -- a branch
        # of ``UpdateMediaBuyResponse`` has a dispatching base with fields and is not a
        # ``$ref`` arm at all, so :func:`_inherited` is never asked about it.  This function
        # is reached only for a bare ``$ref`` branch, and the population that answers UNION
        # here is the 12 above plus the 2 the old condition already caught.
        #
        # So the field-set test is kept as what it always was -- a sufficient reason -- and
        # is no longer the NECESSARY one.  The distribution itself is :func:`lower_union`'s,
        # because the products are classes of the ENCLOSING union and only that function
        # holds its base.
        distributes=(
            bound.branches
            if bound.kind is compiler.TargetKind.UNION and bound.branches is not None
            else None
        ),
    )


def _plan(node: nodes.Union, i: int, mod: compiler.Module) -> Branch | Refusal:
    """What one branch becomes, or the refusal that says why it becomes nothing.

    The branch's DECLARATION decides which shape it is -- §4 "Names" and §4's dispatch
    derivation are readings of it, and so is the keyword set this screens -- and the
    PARSED node is what the shape's reader takes.  Both come off the union, aligned.
    """
    branch, parsed = node.branch_raw[i], node.branches[i]
    pointer = parsed.pointer
    if not isinstance(branch, Mapping):
        return Refusal(
            "oneOf",
            pointer,
            f"a branch is {type(branch).__name__}, not a schema",
            kind=Kind.VERDICT,
        )
    live = set(intersect.declaring(branch, Position.BRANCH))
    if live == {"$ref"}:
        # **§4's two bases.**  The branch is a class at its OWN pointer whose bases are
        # the union's base and the ``$ref`` target: the target supplies the fields and
        # the base supplies the dispatch, so ``isinstance(payload, Base)`` holds for the
        # arm and nothing of the target is copied (P2).  Named here with NO name yet,
        # because §4 "Names"'s ``const`` choice reads the pin off the
        # INHERITED property map and the dispatch derivation reads the same map --
        # :func:`lower_union` resolves every
        # branch before it names any, so a root with no derivable dispatch is reported
        # on the dispatch rather than on the first branch that has no title.
        inherits = _inherited(parsed, mod)
        if isinstance(inherits, Refusal):
            return inherits
        return Branch(
            pointer=pointer,
            node=branch,
            parsed=parsed,
            inherits=inherits,
        )
    # The branch's own D6 rules: the keywords are admitted here and the TUPLE is
    # written by ``lower.objects.declare_object``, which ``lower_object`` below reaches.
    # ONE reading, and the dispatch derivation takes the other half of it: ``forbids``
    # is the names this branch's ``not`` forbids by name, which is §4's third source
    # (:func:`separates`), so the rule the branch carries and the separator the root is
    # dispatched by cannot disagree about what a ``not`` over ``required`` says.
    #
    # The SCREEN is this node's own, which is what a keyword screen asks (``rules_at``:
    # "a keyword screen is asked about one node, and each conjunct is screened by its own
    # call at its own pointer"), and the FORBIDDEN NAMES range over the branch's
    # conjuncts too -- :func:`forbidden_names`, whose docstring carries the measured case.
    #
    # **The branch's own COMBINATOR is claimed where the branch IS a union**
    # (``adcp-client-python-10l.66``).  §5's ``oneOf``/``anyOf`` cell at BRANCH is a
    # lowering effect and the branch loop writes what it decides, so the generic
    # "a later D2 row does" promised a row that does not exist -- the same defect
    # ``adcp-client-python-10l.35`` closed in ``lower/const.py``, ``lower/enum.py`` and
    # ``lower/scalars.py``, at the fourth handler of it.  The keyword is taken off
    # :attr:`nodes.Union.combinator`, the FIELD the parser filled when it classified this
    # node, so there is no second reading of which keywords are union keywords here --
    # the set would be :data:`UNION` spelled again, and :data:`UNION` is itself derived
    # from the declaration's descent column.
    stated = compiler.rules_at(
        parsed, position=Position.BRANCH, resolve=mod.resolve_node, root=mod.record
    )
    forbids = forbidden_names(parsed, branch)
    nested_union = (
        frozenset({parsed.combinator}) if isinstance(parsed, nodes.Union) else frozenset()
    )
    refused = compiler.check_keywords(  # the walk's own check
        parsed,
        BRANCH_CLAIMS | stated.screen | nested_union,
        mod=mod,
    )
    if refused is not None:
        return refused
    # The TYPE first, and the property map after it.  A branch's type decides whether
    # it can be a class AT ALL; whether it declares properties is a question only an
    # object branch has.  The other order reported a scalar branch against
    # ``properties`` -- "constrains only requiredness", of a node that constrains a
    # value -- which is the same misattribution ``ROOT_CLAIMS`` is ordered to avoid.
    if branch.get("type") not in (None, "object"):
        return Refusal(
            "type",
            pointer,
            f"a branch of type {branch['type']!r} is step 6",
            kind=Kind.DEFERRED,
        )
    # **The composition AFTER the type, for that same reason**, and the order is
    # measured rather than preferred: a branch stating a non-object type cannot be a
    # class whatever else it states, so the type is the reason and the conjunct list is
    # not.  Measured over the portable population: 0 branches of a root union carry
    # both a non-object ``type`` and an ``allOf``, so the order moves no document today
    # -- it is written this way so that the first one to carry both is reported on the
    # keyword that is the reason.
    if "allOf" in branch:
        # **A branch that COMPOSES, which is a different position from a root ``allOf``
        # and is genuinely lowerable.**  The conjunct sits AT the branch's own node, so
        # ``harness._composed`` folds its facts into the node the branch class names, so
        # every one of them is a fact the branch's OWN pointer states -- none of the root
        # case's unnameability applies here.
        #
        # What it needs is the conjuncts BOUND, and it has them: a branch class's bases
        # are already the union base (§4, and ``isinstance(payload, Base)`` depends on
        # it), so a composing branch wants that base AND whatever its conjuncts name --
        # which is ``lower.composition.lower_composition``'s ``bases`` argument, prepending the
        # union base to the conjuncts' own.  ``compiler.decide`` is not the way to it and
        # never was: it would declare a composition class that does not descend from
        # this base, so the branch would not answer ``isinstance``, which is the same
        # reason a bare ``$ref`` branch refuses above.
        #
        # The reader used to live in ``lower/product.py``, which a lowering may not
        # import (D13), and this row refused on that alone -- with a comment claiming
        # "the reachable population of that move is 0 TODAY" over 9 documents.  **That
        # measurement was taken before the branch rows landed and was stale when it was
        # read.** Re-run at ``c9bfb5133``, the same probe over the population it had
        # grown to: of 10 documents here, 4 EMIT, 5 become verdicts (2 an alias base, 1
        # a class-name collision, 2 through a chain) and 1 defers to step 7's row, and
        # 12 more documents chained onto this refusal release with them.  So the move
        # was a derivation matching 9 of 10, and ``docs/plan/j3k2l40-prediction.md``
        # carries both runs.
        #
        # ``properties`` is NOT required of a composing branch, which is why the check
        # below sits after this one: a branch whose fields all come from its conjuncts
        # declares none of its own, and ``lower_composition`` reads the conjunct list
        # for them.
        return Branch(pointer=pointer, node=branch, parsed=parsed, forbids=forbids)
    if isinstance(parsed, nodes.Typeless):
        # **A branch declaring nothing about an object's MEMBERS has no subclass to be**,
        # and the keyword that is the reason is ``type``: §5's ``type`` row reads a node
        # stating neither a word nor a member keyword as ``{}``, which IS ``true``, so
        # such a branch admits every instance the base admits and there is nothing for a
        # subclass to narrow.  **The question is asked of the parser's own
        # classification** -- :class:`nodes.Typeless` IS that reading of that row, made at
        # that arm -- and not of a keyword set written again here, which would be a second
        # copy of §5's arm order for the two to disagree through (§11).  A branch the
        # parser classified as some other kind is not this one and keeps its own refusal:
        # the branch loop below reports a ``Reference``, an ``Enumeration`` or a
        # ``Constant`` on the keyword that classified it.
        #
        # **It no longer reaches a branch that states ``required`` and no property map.**
        # That sentence read "a branch declaring no property constrains only requiredness:
        # that is a rule on the root's class (D2, D6), not a branch class" and the cell
        # says otherwise: §5's ``oneOf``/``anyOf`` row answers a presence rule only where
        # the union is presence-only in EVERY branch AND no base plus children says what
        # the node says -- ``parse.presence_rule``, which keeps the combinator out of the
        # union arm entirely and sends it to ``lower/rules.py`` -- and measured over the
        # 1,054 portable documents 0 of the 8
        # unions reaching this refusal is one.  Every one of them is MIXED, so the row
        # that decides them is the same row's other sentence: "a branch that differs in a
        # type, a bound, a format, a nested shape or its ``required`` is a branch of
        # shapes and takes the base-plus-branches answer."  §5's ``required`` row says
        # what that branch class is -- "BRANCH -> the branch class's requiredness" -- and
        # the branch's own ``not`` is already a rule on it, through the ``rules_at``
        # screen above that ``forbids`` reads.
        #
        # What was missing was the CARRIER, which is ``adcp-client-python-10l.34``'s own
        # note: such a branch parsed as :class:`nodes.Typeless`, which has no ``required``
        # field, so the names reached nothing.  It parses as an object with an empty
        # property map now (``schema.parse``'s ``type`` arm), and the branch loop's object
        # arm declares it by ``lower.composition.lower_composition`` over the base -- which is how
        # ``account/sync-accounts-request.json`` already emits the identical shape stated
        # through an ``allOf`` conjunct.
        #
        # The KIND is the cell's (``compiler.kind_for``) and not minted here.
        return Refusal(
            "type",
            pointer,
            "a branch declaring neither a property map nor a requiredness narrows "
            "nothing of the base: section 5's type row reads such a node as {}, which "
            "IS true, so there is no subclass for this branch to be",
            kind=compiler.kind_for("type", Position.BRANCH),
        )
    return Branch(pointer=pointer, node=branch, parsed=parsed, forbids=forbids)
