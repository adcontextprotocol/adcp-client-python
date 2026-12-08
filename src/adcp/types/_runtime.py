"""What a document says about an instance AS A WHOLE, as data on the class, and the
one validator that reads it.

A constraint on a single value goes in that value's annotation, where pydantic already
enforces it on the constructor.  D6's six keyword families are the ones that constrain
the OBJECT rather than one of its values -- ``oneOf``/``anyOf`` over ``required``,
``if``/``then``/``else``, ``dependencies``, ``min``/``maxProperties``, ``uniqueItems``
and ``not`` -- so none of them has a field to live on and none can be a ``Field``
kwarg.  Each becomes a frozen dataclass in one class-level tuple (``_adcp_rules``), and
:class:`RuleBound` carries the single ``model_validator(mode="after")`` that evaluates
it.  Adding a rule kind adds a dataclass and renames nothing: the emitter writes a
different constructor into the same tuple and the validator loops over it unchanged.

``mode="after"`` and not ``mode="before"``: a before-validator receives the raw input,
and a repeated JSON key, or a key supplied under both its alias and its field name,
collapses there -- so a rule evaluated on it would decide about a payload the model
never built.  After construction ``__pydantic_fields_set__`` says exactly which keys
arrived.

WHAT THESE RULES ARE FOR, precisely, because D4 answers the other half.
``AdCPBaseModel.strict_validate`` validates the payload against the document's own JSON
Schema and so already refuses every one of these keywords -- it IS the accepted set,
and the conformance harness grades through it.  These rules are the ``model_validate``
path: the constructor D4 keeps public and documents as NOT consulting the schema.  So a
rule here cannot widen or narrow what the library ACCEPTS; it narrows what the
constructor BUILDS, and the only instrument that can observe one is a direct
``model_validate`` call.  ``tests/test_emit.py`` has those, and they are the only tests
that go red when this module is short-circuited -- measured, not asserted.

KNOWN CEILING, and it is the reason a rule is data rather than a schema fragment: a
rule is expressible here only as a statement about key PRESENCE, and about a key's
value being one of a listed set.  A conditional whose ``then`` narrows a VALUE --
``core/canvas-constraint.json``'s ``if unit == "percent" then x.maximum = 100`` -- is
not, and it gets no rule.  It is not refused either, and that is D4: the document still
states it, ``strict_validate`` still refuses the violation, and only the constructor is
wider.  Refusing the document instead would cost the whole ``if`` population for a
constraint the accepted set already enforces.  The ceiling is a committed test, not a
docstring: the constructor builds the violating payload and the schema half rejects the
same payload on ``maximum``.

``uniqueItems`` is :class:`UniqueItems`, and it is the one family of the six whose
keyword sits on a node BELOW the class that carries the rule -- the array held by a
field, which is where 467 of the bundle's 485 occurrences are.  D2 says the rule is
*on the nearest class*, so the class that holds the array is the one that states it.

**AND THERE IS A SECOND PLACE A RULE HANGS, which §2 always named and this module did
not have.**  "Where no class sits above the value -- a root array, a mapping value, a
``definitions`` entry, a union branch -- the rule hangs off the value's own annotated
type as an after-validator (``AtLeastOne``, ``NotValue``, ``Distinct``)."  Those three
are declared here now, beside the class-level kinds and under :class:`ValueRule`, and
``Annotated[list[X], AfterValidator(Distinct())]`` is the whole mechanism.  While they
did not exist the compiler read "we cannot express it" off their absence and DECLARED
an approximation for each such array -- 13 of 17 -- which is worse than a refusal,
because an approximation looks accounted for.  Nothing about a named alias ever
prevented a rule from living on it; nobody had written the kinds.

**AND THE THREE ARE NOT THE LIMIT** (§2, added 2026-10-28).  "A value-level rule may
state which KEYS the value supplied ... at a position with no class above it, the value
*is* the object, so ``ForbiddenGroups``, ``RequiredGroups`` and ``PresenceGroups`` are
admissible there as ``ValueRule``s -- 'a callable on the value, and all it is' -- without
a new kind."  :class:`TheValueIsTheObject` is that sentence and nothing more: it gives a
key-presence kind a ``__call__`` that reads the value's own members and hands them to the
kind's own ``errors``, so one dataclass states one thing at both of §2's places.  Six
documents refused for want of the sentence, each asking for "a value-level presence kind
that §2 does not name"; no kind was missing.

**AND THE FOURTH VALUE RULE IS :class:`MatchesPattern`, where a kind GENUINELY WAS
MISSING** (§5(b), 2026-12-08).  §2's intersection of two ``allOf`` conjuncts that both
state ``pattern`` is "a string matching A AND matching B", and a second ``pattern``
OVERWRITES the first in every constraint spelling pydantic has -- that class's own
docstring carries the measurement.  So the one route that composes is an after-validator,
``codegen/lower/inherited.py``'s §5(b) row REFUSED the document for want of one, and the
refusal said in as many words that three kinds were declared and none of them was a
``pattern``.  That is the shape the owner's ruling of 2026-12-08 is about -- *"collect
types, define each, compose more complex types out of the simpler ones"* -- and the answer
is a kind, not an ``Approximation``: an approximation is for a fact NO CARRIER CAN STATE,
never for a type nobody composed.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Protocol, runtime_checkable

from pydantic import BaseModel, model_validator
from pydantic_core import InitErrorDetails, PydanticCustomError, ValidationError

#: One refusal: the JSON Schema keyword that bit, where it bit, the detail, and the
#: value that was there.
Error = tuple[str, tuple[Any, ...], str, Any]


def refuse(name: str, errors: Sequence[Error]) -> None:
    """Raise pydantic's ``ValidationError`` for ``errors``, or return if there are none.

    The ONE error shape in this package, shared with ``_base._refuse`` (the schema half
    of ``strict_validate``), so a caller reads the same thing whichever half refused:
    the JSON Schema keyword as the error ``type``, the instance pointer as its ``loc``.
    Two spellings of one refusal is one place for the halves to come apart, and a
    keyword like ``not`` or ``dependencies`` is refused by BOTH halves -- the schema
    half for a ``strict_validate`` caller and this one for a ``model_validate`` caller.

    The keyword reaches ``errors()[0]["type"]`` through ``PydanticCustomError``, which
    is the only way a name from another vocabulary gets there.  The template is fixed
    and the text is context, because a message from another vocabulary carries braces of
    its own and a message used AS the template would be read as placeholders.
    """
    if not errors:
        return
    raise ValidationError.from_exception_data(
        name,
        [
            InitErrorDetails(
                type=PydanticCustomError(keyword, "{detail}", {"detail": detail}),
                loc=loc,
                input=given,
            )
            for keyword, loc, detail, given in errors
        ],
    )


class Rule(Protocol):
    """What the validator needs of a rule, and all it needs.

    ``keys`` is the set of property names the instance supplied, as the DOCUMENT spells
    them, and ``values`` maps the same names to what arrived.  A rule reads those and
    yields its refusals; it never touches the model, so a rule is testable on two plain
    arguments and the validator is the only thing here that knows about pydantic.
    """

    def errors(self, keys: frozenset[str], values: Mapping[str, Any]) -> Iterator[Error]: ...


def _members(value: Any) -> tuple[frozenset[str], Mapping[str, Any]] | None:
    """The keys ``value`` supplied and their values, or ``None`` if it is no object.

    The two shapes a value arrives as, and both are read the way the class half reads a
    model: :func:`supplied` for an :class:`AdCPBaseModel`, so an alias is the document's
    own spelling on either path, and a ``Mapping``'s own keys for a value that never
    became one (a ``dict[str, Any]`` field, an undeclared branch).

    ``None`` -- rather than an empty pair -- for anything else, and the caller returns
    the value untouched: :class:`Distinct`'s measured reason, read for a statement about
    PROPERTIES.  The annotated type can be one arm of a union whose other arms are a
    string or a number, and draft-07 applies ``required``, ``not``/``required`` and a
    presence-only combinator to an OBJECT alone, so refusing on a scalar would make the
    model narrower than its document.  An empty pair would do exactly that, because a
    ``required`` group is unsatisfied by the empty key set.
    """
    if isinstance(value, BaseModel):
        return supplied(value)
    if isinstance(value, Mapping):
        return frozenset(value), value
    return None


class TheValueIsTheObject:
    """§2's clause of 2026-10-28: a rule about which KEYS the value supplied is ALSO a
    :class:`ValueRule`, so ONE kind serves both places §2 hangs a rule.

    "**A value-level rule may state which KEYS the value supplied, and the three kinds
    above are not the limit.**  The distinction §2 draws is about where a rule HANGS, not
    about what it may read: 'a class can read sibling fields' is about reading the
    siblings *of* the value, and a callable on the value reads the value's **own**
    members as freely as a class reads its fields.  At a position with no class above it,
    the value *is* the object, so ``ForbiddenGroups``, ``RequiredGroups`` and
    ``PresenceGroups`` are admissible there as ``_runtime.ValueRule``s -- 'a callable on
    the value, and all it is' -- without a new kind."

    **Which is why this is a mixin and not a fourth kind.**  Six documents refused for
    want of that sentence, and the refusal they carried asked for "a value-level presence
    kind that §2 does not name".  A new kind would have been a second declaration of one
    statement: ``__call__`` re-decides nothing, it reads the value's own members
    (:func:`_members`) and hands them to the kind's OWN ``errors``, so a kind cannot come
    to say one thing on a class and another on a value.

    The FIRST refusal is raised rather than every one collected, which is
    :func:`_violation`'s shape and every value rule's: pydantic calls this inside an
    ``AfterValidator`` while it is building the value, where there is no error list to
    join.  The class half still reports all of them, because :class:`RuleBound` has one.

    ``loc`` is dropped for the reason :func:`_violation` gives -- the validator sits on a
    type reachable through a field, a mapping key and a union arm, so the path to the
    value is the one thing it cannot know -- and the ``keyword`` is kept, which is what
    makes a value rule's refusal read the same as a class rule's.
    """

    if TYPE_CHECKING:
        # ``self.errors`` is the kind's own: this class is mixed into a :class:`Rule`
        # and defines no ``errors`` of its own, because a stub here would SHADOW the
        # reading on a kind that forgot to write one and refuse nothing in silence.
        # So the requirement is DECLARED to the checker and never defined -- under
        # ``TYPE_CHECKING`` there is no attribute at runtime, so a kind without its own
        # ``errors`` still raises rather than inheriting a lie, and §14 step 6's ban on
        # an inline suppression is kept rather than answered with one.
        def errors(
            self, keys: frozenset[str], values: Mapping[str, Any]
        ) -> Iterator[Error]: ...

    def __call__(self, value: Any) -> Any:
        members = _members(value)
        if members is None:
            return value
        for keyword, _loc, detail, _given in self.errors(*members):
            raise _violation(keyword, detail)
        return value


@dataclass(frozen=True)
class Dependencies:
    """draft-07 ``dependencies``, the list-of-names form: a key implies other keys.

    Only that form, because it is the only one this bundle uses -- every one of its 32
    sites.  The schema-valued form ``{"dependencies": {"k": {...}}}`` is a conditional,
    and if one appears it lowers through :class:`ConditionalRequired` or through nothing
    at all, never through this.
    """

    trigger: str
    requires: tuple[str, ...]

    def errors(self, keys: frozenset[str], values: Mapping[str, Any]) -> Iterator[Error]:
        if self.trigger not in keys:
            return
        missing = [name for name in self.requires if name not in keys]
        if missing:
            yield (
                "dependencies",
                (self.trigger,),
                f"{self.trigger!r} requires {', '.join(repr(m) for m in missing)}",
                values.get(self.trigger),
            )


@dataclass(frozen=True)
class PropertyCount:
    """``minProperties`` / ``maxProperties``, counted over the keys that arrived.

    A class whose document declares no ``additionalProperties`` gets
    ``extra="ignore"`` (D8), so a key the document would COUNT and the model drops is
    not counted here -- and that is why ``codegen.lower.rules._count`` writes the
    MINIMUM only where the document states ``additionalProperties`` at all.  Under
    ``ignore`` a dropped key makes this count LOWER than the document's, which turns a
    minimum into a refusal of an instance the document ACCEPTS (measured on
    ``core/provenance.json``'s ``render_guidance``, which the document satisfies with
    one undeclared key) and leaves a maximum merely under-refusing, which is what D4
    says the constructor may do.  So a ``minimum`` here always counts declared fields
    or extras the class kept.
    """

    minimum: int | None = None
    maximum: int | None = None

    def errors(self, keys: frozenset[str], values: Mapping[str, Any]) -> Iterator[Error]:
        if self.minimum is not None and len(keys) < self.minimum:
            yield ("minProperties", (), f"{len(keys)} properties, minimum {self.minimum}", None)
        if self.maximum is not None and len(keys) > self.maximum:
            yield ("maxProperties", (), f"{len(keys)} properties, maximum {self.maximum}", None)


@dataclass(frozen=True)
class ForbiddenGroups(TheValueIsTheObject):
    """``not`` over ``required``: no listed group of keys may be present in full.

    One dataclass covers both shapes the bundle spells, because they are the same
    statement with a different group count: ``not: {"required": [a, b]}`` is one group
    ``(a, b)`` -- a and b are not both present -- and
    ``not: {"anyOf": [{"required": [a]}, {"required": [b]}]}`` is two groups ``(a,)``
    and ``(b,)`` -- neither is present.  ``allOf`` of required-only branches reduces the
    same way.  ``codegen.lower.rules`` does the reducing and declines to do it for a
    branch that constrains a value.
    """

    groups: tuple[tuple[str, ...], ...]

    def errors(self, keys: frozenset[str], values: Mapping[str, Any]) -> Iterator[Error]:
        for group in self.groups:
            if group and all(name in keys for name in group):
                yield (
                    "not",
                    (group[0],),
                    f"{', '.join(repr(g) for g in group)} are present together, which the "
                    "document forbids",
                    values.get(group[0]),
                )


@dataclass(frozen=True)
class RequiredGroups(TheValueIsTheObject):
    """``oneOf`` / ``anyOf`` over ``required``: which groups of keys may be present.

    ``anyOf`` is AT LEAST ONE group present in full; ``oneOf`` is EXACTLY ONE.  One
    dataclass with the combinator as a parameter rather than two kinds, because the two
    differ only in the count they admit and the refusal names the document's own
    keyword either way.  The negation of these is :class:`ForbiddenGroups` and that one
    is separate for the opposite reason: it is reached from a different keyword
    (``not``) and its groups are what the document FORBIDS, so collapsing them would
    make one field mean two things.

    ``oneOf`` counts the groups SATISFIED, which is the document's own reading: a group
    is satisfied when every name in it is present, and two groups can be satisfied by
    one instance.
    """

    groups: tuple[tuple[str, ...], ...]
    combinator: str = "anyOf"

    def errors(self, keys: frozenset[str], values: Mapping[str, Any]) -> Iterator[Error]:
        satisfied = [g for g in self.groups if g and all(name in keys for name in g)]
        spelled = "; ".join(", ".join(repr(n) for n in g) for g in self.groups if g)
        if self.combinator == "oneOf":
            if len(satisfied) != 1:
                yield (
                    "oneOf",
                    (),
                    f"{len(satisfied)} of these groups are present, the document admits "
                    f"exactly one: {spelled}",
                    None,
                )
            return
        if not satisfied:
            yield (
                "anyOf",
                (),
                f"none of these groups is present, the document requires at least one: "
                f"{spelled}",
                None,
            )


@dataclass(frozen=True)
class Presence:
    """One branch of a presence-only union, BOTH halves of it: the groups of names the
    branch's requiredness admits, and the groups it forbids.

    A clause and not a rule -- it has no ``errors`` -- for :class:`Match`'s reason: a
    branch is not violated on its own, and only the combinator above it decides how many
    branches an instance may satisfy.  That is also why :class:`RequiredGroups` stays a
    separate kind while reading the same document fact.

    ``forbid`` holds GROUPS and not names, because ``not: {"required": [a, b]}`` forbids
    the PAIR and says nothing about either name alone.  A single-name group is the
    ``anyOf``-of-``required`` spelling, where each name is forbidden on its own.

    **``require`` holds GROUPS for the same reason** (rebuild-plan.md section 5, "A
    presence clause whose required half is a disjunction of groups", decided
    2026-10-29).  ``required: [a, b]`` is the single group ``((a, b),)`` and an ``anyOf``
    over ``required`` is the groups it states; the clause holds when AT LEAST ONE group
    is present in full.  One field and not a second beside it, because both spellings are
    the one thing "the groups this branch's requiredness admits" -- two fields would make
    one clause carry two readings of one keyword.

    **A clause stating NO group states no requirement and HOLDS, and that is written
    explicitly.**  The conjunctive reading got it from ``all(())``; ``any(())`` is False,
    so the empty case has to be its own term or a branch that only forbids -- which
    ``adcp-client-python-10l.64`` admitted on purpose -- would start rejecting every
    payload.  An empty GROUP inside a non-empty ``require`` is vacuously present, which
    is ``all(())`` again and is why that half carries no ``group and`` guard: the guard on
    ``forbid`` is there because an empty forbidden group would otherwise forbid
    unconditionally, and the two halves differ in exactly that.  ``required_groups``
    emits no empty group, so neither case is reachable from a document today.
    """

    require: tuple[tuple[str, ...], ...] = ()
    forbid: tuple[tuple[str, ...], ...] = ()

    def holds(self, keys: frozenset[str]) -> bool:
        return (
            not self.require
            or any(all(name in keys for name in group) for group in self.require)
        ) and not any(
            group and all(name in keys for name in group) for group in self.forbid
        )

    def spelled(self) -> str:
        """The clause as text, for the detail of a refusal."""
        parts = []
        if len(self.require) == 1:
            parts.append(f"{', '.join(repr(n) for n in self.require[0])} present")
        elif self.require:
            parts.append(
                "at least one of "
                + " / ".join(
                    ", ".join(repr(n) for n in group) for group in self.require
                )
                + " present"
            )
        for group in self.forbid:
            if len(group) == 1:
                parts.append(f"{group[0]!r} absent")
            elif group:
                parts.append(f"not all of {', '.join(repr(n) for n in group)}")
        return " and ".join(parts) or "nothing"


@dataclass(frozen=True)
class PresenceGroups(TheValueIsTheObject):
    """``oneOf`` / ``anyOf`` whose every branch states ``required`` AND a ``not`` over
    ``required``: one rule whose CLAUSES are the branches.

    **The two halves stay paired per clause, and that is the whole of this kind.** A
    :class:`RequiredGroups` over the branches' ``required`` beside a root-level
    :class:`ForbiddenGroups` over their ``not``\\ s says something else entirely: it
    forbids every group UNCONDITIONALLY, where the document forbids each one only to the
    branch that states it.  Measured on ``core/catchment.json``, which states three
    methods -- ``travel_time``+``transport_mode``, ``radius``, ``geometry`` -- and whose
    each branch forbids the other two: the union of the three ``not``\\ s forbids all
    three names, so the hoisted pair refuses every payload the document admits.  Neither
    :class:`RequiredGroups` (groups and a combinator) nor :class:`ForbiddenGroups`
    (groups alone) has a slot for the other half, which is why this is a kind and not a
    field.

    ``RequiredGroups`` stays, and is this kind's ``forbid``-free case: where no branch
    forbids anything the pairing has nothing to hold, and ``codegen.lower.rules`` writes
    the narrower kind so the 3.2 bundle's existing rule tuples are unchanged.

    ``anyOf`` is AT LEAST ONE clause satisfied; ``oneOf`` is EXACTLY ONE -- the
    combinator as a parameter, for :class:`RequiredGroups`' reason.
    """

    clauses: tuple[Presence, ...]
    combinator: str = "anyOf"

    def errors(self, keys: frozenset[str], values: Mapping[str, Any]) -> Iterator[Error]:
        satisfied = [c for c in self.clauses if c.holds(keys)]
        spelled = "; ".join(c.spelled() for c in self.clauses)
        if self.combinator == "oneOf":
            if len(satisfied) != 1:
                yield (
                    "oneOf",
                    (),
                    f"{len(satisfied)} of these clauses hold, the document admits "
                    f"exactly one: {spelled}",
                    None,
                )
            return
        if not satisfied:
            yield (
                "anyOf",
                (),
                f"none of these clauses holds, the document requires at least one: "
                f"{spelled}",
                None,
            )


def _same(a: Any, b: Any) -> bool:
    """Are these the same JSON value?  draft-07's equality, not Python's.

    ``==`` is draft-07's rule for every value this bundle puts in an array -- a
    string, a number, a null, an object, and a model or an enum member standing for
    one -- with ONE exception Python forces: ``True == 1`` and draft-07 says
    ``true`` and ``1`` are different values.  So the boolean-ness of both sides is
    tested first.  There is nothing else to reconcile: draft-07 and Python agree
    that ``1`` and ``1.0`` ARE the same number.
    """
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    return bool(a == b)


@dataclass(frozen=True)
class UniqueItems:
    """``uniqueItems: true`` on the array one field holds: its members are distinct.

    The key is the DOCUMENT'S property name, like every other rule here, so it reads
    off ``supplied``'s mapping whether or not the field carries an alias.

    KNOWN CEILING: the comparison is PAIRWISE and so O(n^2), not a hash set. An item
    can be a pydantic model or a ``dict`` and neither is hashable -- the same
    measurement that rules out ``set[X]`` as the annotation, where pydantic refuses
    every instance with ``set_item_not_hashable``. The arrays in this bundle are
    small (a ``maxItems`` where one is stated is in the tens); the upgrade path is a
    hash set behind an ``isinstance`` test for the hashable cases, never a weaker
    comparison.

    A value that is not a list gets no verdict: the field may be a union with a
    non-array arm, and a rule that refused there would be stronger than the
    document, which applies ``uniqueItems`` only to an array.
    """

    key: str

    def errors(self, keys: frozenset[str], values: Mapping[str, Any]) -> Iterator[Error]:
        if self.key not in keys:
            return
        items = values.get(self.key)
        if not isinstance(items, list):
            return
        for i, item in enumerate(items):
            if any(_same(item, earlier) for earlier in items[:i]):
                yield (
                    "uniqueItems",
                    (self.key, i),
                    f"item {i} repeats an earlier one, and the document requires the "
                    f"items of {self.key!r} to be distinct",
                    item,
                )
                return  # one refusal per field: the keyword bit, and where


# --------------------------------------------------------------------------- #
# the rules that hang on a VALUE, where no class sits above it
# --------------------------------------------------------------------------- #
@runtime_checkable
class ValueRule(Protocol):
    """What a rule bound to a TYPE is, and all it is: a callable on the value.

    §2 of the semantics document, "Where a rule hangs": "on the nearest class if there
    is one, because a class can read sibling fields.  Where no class sits above the
    value -- a root array, a mapping value, a ``definitions`` entry, a union branch --
    the rule hangs off the value's own annotated type as an after-validator
    (``AtLeastOne``, ``NotValue``, ``Distinct``)."

    So this is :class:`Rule`'s sibling and NOT a narrower version of it.  A
    :class:`Rule` reads the keys an instance supplied and yields refusals; a value rule
    is handed ONE value, the one its annotation is about, and either returns it or
    raises.  The two cannot be one protocol because they are asked different questions
    at different places: pydantic calls a value rule through ``AfterValidator`` while it
    is building the value, and :class:`RuleBound` calls a :class:`Rule` after the model
    is built.

    A kind may be BOTH, and §2's clause of 2026-10-28 is why: "the three kinds above are
    not the limit ... at a position with no class above it, the value *is* the object, so
    ``ForbiddenGroups``, ``RequiredGroups`` and ``PresenceGroups`` are admissible there
    as ``_runtime.ValueRule``s -- 'a callable on the value, and all it is' -- without a
    new kind."  :class:`TheValueIsTheObject` is the one implementation of that, so the
    three carry one ``errors`` and one ``__call__`` over it.

    **``runtime_checkable``, because the protocol IS the admissibility test.**  "A
    callable on the value, and all it is" is a property of the KIND, so
    ``codegen.lower.rules.as_the_object`` asks ``isinstance(rule, ValueRule)`` rather
    than carrying a list of which kinds §2's clause names -- a list would be a second
    copy of the clause, and a kind that is not one (``Dependencies``,
    ``PropertyCount``, ``ConditionalRequired``, ``UniqueItems``) then falls through to a
    refusal that names it rather than being dropped in silence.

    Each kind takes no model and no field name, which is the whole point of the
    position they serve: the same ``Annotated[list[X], ...]`` is correct inside
    ``dict[K, V]``, inside a union arm and as a module-level alias, so a rule written
    onto it travels with the type exactly as a bound does (§2, "constraints bind to the
    type, not the field").

    **Written once, like every other rule here.**  A handler composes the VALUE -- the
    kind and its data -- and ``codegen.render`` writes the constructor expression into
    the annotation; no validator BODY is generated, which is §2's "a generated validator
    body is code we would generate and then be unable to review".
    """

    def __call__(self, value: Any) -> Any: ...


def _violation(keyword: str, detail: str) -> PydanticCustomError:
    """The ONE refusal a value rule raises, in :func:`refuse`'s own shape.

    ``PydanticCustomError`` is a ``ValueError``, so pydantic catches it inside an
    ``AfterValidator``, and it is the only way a name from another vocabulary reaches
    ``errors()[0]["type"]`` -- which is what makes a value rule's refusal read the same
    as a class rule's: the JSON Schema keyword as the error ``type``.  The ``loc`` is
    pydantic's own here and not ours, and that is the better answer: the validator sits
    on a type that can be reached through a field, a mapping key and a union arm, so the
    path to the value is the thing the validator cannot know and the caller can.

    The template is fixed and the text is context, for the reason :func:`refuse` gives:
    a message used AS the template would have its braces read as placeholders.
    """
    return PydanticCustomError(keyword, "{detail}", {"detail": detail})


@dataclass(frozen=True)
class Distinct:
    """``uniqueItems: true`` on an array NO CLASS sits above: its members are distinct.

    :class:`UniqueItems` read the same keyword off a sibling field; this reads the value
    itself, so the two are the same statement at the two places §2 puts a rule.  467 of
    the bundle's 485 ``uniqueItems`` sites are at a ``properties/<name>`` slot and take
    the class-level kind; the 18 that are not -- a document root, a ``definitions``
    entry, a mapping value, a combinator branch -- take this one.

    A root ARRAY is the one of the four that takes neither: it is a ``RootModel``, which
    carries a rule tuple exactly as a class does, so ``UniqueItems('root')`` reaches it
    and ``codegen.lower.containers.array`` writes that.

    KNOWN CEILING, and it is :class:`UniqueItems`' own: the comparison is PAIRWISE and
    so O(n^2), because an item can be a model or a ``dict`` and neither is hashable.
    One instrument, both kinds -- :func:`_same` is draft-07's equality and is shared.

    A value that is not a list is returned untouched, for :class:`UniqueItems`' reason:
    the annotated type can be one arm of a union whose other arms are not arrays, and a
    rule that refused there would be stronger than the document, which applies
    ``uniqueItems`` to an array alone.
    """

    def __call__(self, value: Any) -> Any:
        if not isinstance(value, list):
            return value
        for i, item in enumerate(value):
            if any(_same(item, earlier) for earlier in value[:i]):
                raise _violation(
                    "uniqueItems",
                    f"item {i} repeats an earlier one, and the document requires the "
                    "items of this array to be distinct",
                )
        return value


@dataclass(frozen=True)
class NotValue:
    """``not`` over a ``const`` or an ``enum``: the value is none of ``excluded``.

    The one shape of ``not`` that is about a VALUE rather than about which keys are
    present -- :class:`ForbiddenGroups` is the other half of the keyword and reads
    ``not`` over ``required``.  Measured over the 1,054 portable documents, every
    ``not`` that lands on a node with no object to carry a rule tuple is one of these
    two spellings (``codegen.lower.rules.ON_A_VALUE``), and a ``const`` is the
    one-member case of an ``enum``, so one kind carries both.

    ``excluded`` is a TUPLE and not a set: a JSON value need not be hashable -- an
    ``enum`` of objects is legal draft-07 -- and the comparison is :func:`_same`'s for
    :class:`Distinct`'s reason, so ``true`` and ``1`` stay different values.
    """

    excluded: tuple[Any, ...]

    def __call__(self, value: Any) -> Any:
        if any(_same(value, one) for one in self.excluded):
            raise _violation(
                "not",
                f"{value!r} is a value the document excludes: "
                f"{', '.join(repr(one) for one in self.excluded)}",
            )
        return value


@dataclass(frozen=True)
class AtLeastOne:
    """``contains``: at least one element of the array matches the predicate.

    An existential quantifier, which is what makes it a rule rather than an element
    type: ``items`` constrains EVERY element and is the element's own annotation, and
    ``contains`` says only that ONE matches, so no annotation of the element can carry
    it.

    **The model states the PREDICATE and never a transcription of the subschema**, which
    is §5's ``contains`` row and the reason this kind has exactly two fields.  A richer
    predicate -- a bound, a pattern, a nested ``contains``, a ``$ref`` -- has no decided
    rendering, so the row declines it and the schema half answers alone;
    ``codegen.lower.rules.contains_predicate`` is the reading that decides which case a
    subschema is, and it is the only one.

    ``values`` is the bare-value predicate: ``contains: {"const": v}`` or a one-member
    ``enum``, satisfied by an element EQUAL to one of them.  ``pinned`` is the object
    predicate: ``contains: {"required": [...], "properties": {k: {"const": v}}}``,
    satisfied by an element that carries every ``k`` with that ``v``.  A predicate
    states one or the other, never both, and a kind with a slot for each is what lets
    one reading answer for both without the caller choosing a class.

    ``pinned`` is a tuple of PAIRS rather than a mapping, for two reasons that both
    bite: a frozen dataclass has to hash, and a JSON property name is not required to be
    a Python identifier -- so the keyword-argument spelling an earlier draft of §5's row
    gave this kind (``AtLeastOne(**{property: const})``) is not a spelling every document
    can take.

    An element is read as a MAPPING or as a model: ``model_validate`` builds the inner
    class before the outer annotation's after-validator runs, so by the time this is
    asked the element is usually an ``AdCPBaseModel`` and ``getattr`` is the reading.
    Both are tried, because a ``dict[str, Any]`` element never becomes one.
    """

    values: tuple[Any, ...] = ()
    pinned: tuple[tuple[str, Any], ...] = ()

    def __call__(self, value: Any) -> Any:
        if not isinstance(value, list):
            return value
        if any(self._matches(item) for item in value):
            return value
        raise _violation(
            "contains",
            f"no element matches {self._spelled()}, and the document requires at "
            "least one that does",
        )

    def _matches(self, item: Any) -> bool:
        if self.values:
            return any(_same(item, one) for one in self.values)
        return all(_same(_read(item, key), pin) for key, pin in self.pinned)

    def _spelled(self) -> str:
        """The predicate as text, for the detail of a refusal."""
        if self.values:
            return " or ".join(repr(one) for one in self.values)
        return ", ".join(f"{key}={pin!r}" for key, pin in self.pinned) or "nothing"


def _read(item: Any, key: str) -> Any:
    """One property of an element, whichever of the two shapes it arrived as."""
    if isinstance(item, Mapping):
        return item.get(key)
    return getattr(item, key, None)


@dataclass(frozen=True)
class MatchesPattern:
    """``pattern``, where a SECOND one has to hold BESIDE the one the type already states.

    The fourth value-rule kind, and the one the other three's own section said was missing:
    §2's intersection of two ``allOf`` conjuncts that both state ``pattern`` is *"a string
    matching A AND matching B"*, and **no constraint spelling pydantic has holds two of
    them**.  Measured on pydantic 2.13 with the ``python-re`` engine
    :class:`adcp.types._base.AdCPBaseModel` configures, over ``^a`` and ``z$`` -- ordered
    neither way, so a witness exists in both directions:

    ==========================================================  ====================
    the spelling                                                what it accepts
    ==========================================================  ====================
    the conjunction §2 asks for                                 ``az``
    ``Annotated[str, SC(^a), SC(z$)]``                          ``az``, ``bz``
    ``Annotated[Annotated[str, SC(^a)], SC(z$)]``               ``az``, ``bz``
    ``Annotated[Annotated[str, SC(^a)], Field(pattern=z$)]``    ``az``, ``bz``
    ``Annotated[str, Field(pattern=^a), Field(pattern=z$)]``    ``az``, ``bz``
    ``Annotated[Annotated[str, SC(^a)], AfterValidator(z$)]``   ``az``
    ==========================================================  ====================

    ``bz`` fails the FIRST pattern and is accepted by every constraint spelling, so a
    second ``pattern`` OVERWRITES the first; the one route that composes is an
    after-validator, which is what this kind is.  So the restatement's value rides here
    and the base's stays where it already is -- on the named constrained type the base
    decided (``SLAWindowCompletionMax``) -- and the field states BOTH facts without either
    type being rebuilt.  That is §2's *"collect types, define each, compose more complex
    types out of the simpler ones"* at a keyword, and it is why the kind is a rule rather
    than a merge of two regexes: **regex containment is undecidable**, so nothing may ever
    conclude that one of the two patterns makes the other redundant.

    ``pattern`` and not ``regex``, because the document's keyword is the name a caller
    reads on the annotation and in the refusal -- the same reason :func:`_violation` puts
    the JSON Schema keyword in ``errors()[0]["type"]``.

    **UNANCHORED, which is draft-07's own reading**: ``pattern`` is satisfied when the
    expression matches SOMEWHERE in the string, so this is :func:`re.search` and never
    ``fullmatch``.  The bundle's own duration patterns anchor themselves with ``^`` and
    ``$``; a pattern that does not is not this kind's to anchor.

    :func:`re.search` with the expression as its first argument rather than a compiled
    object held on the instance, for two reasons that are both the dataclass's: the kind is
    FROZEN and hashable like the other three (a compiled pattern is neither a document's
    value nor hashable to the same key), and ``re`` caches compilation itself -- so the
    second call is a dict lookup and the instance stays one string the renderer can write
    as a literal (``codegen.render._rule`` reads the dataclass's own fields).

    A value that is not a string is returned untouched, which is :class:`Distinct`'s
    measured reason read at ``pattern``: draft-07 applies the keyword to a STRING alone,
    the annotated type can be one arm of a union whose other arms are not strings -- the
    field this kind was written for is ``SLAWindowCompletionMax | None`` -- and refusing
    ``None`` there would make the class narrower than its document.

    **The published schema still states the keyword** (``codegen.render.VALUE_RULE_FACTS``),
    as ``json_schema_extra={"allOf": [{"pattern": …}]}`` and deliberately not as a bare
    ``pattern``: the node already carries the base's word, and a second ``pattern`` key
    OVERWRITES it in ``model_json_schema()`` exactly as it does in the annotation --
    measured, and at a required field the base's pattern then vanishes from the published
    schema altogether.  ``allOf`` is JSON Schema's own spelling of the conjunction this
    kind enforces, so the model and the schema it publishes say the same thing.
    """

    pattern: str

    def __call__(self, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        if re.search(self.pattern, value) is None:
            raise _violation(
                "pattern",
                f"{value!r} does not match {self.pattern!r}, which the document states "
                "at this node beside the pattern the type already carries",
            )
        return value


@dataclass(frozen=True)
class Match:
    """One clause of an ``if``: one predicate about ONE key.

    ``allowed is None`` and ``forbidden is None`` is a presence test alone (the ``if``'s
    ``required`` with no ``properties`` entry for that key).

    **PRESENCE IS THREE-STATE AND THE VALUE SET HAS A COMPLEMENT**
    (``docs/plan/rebuild-plan.md`` §8 sentence 3b, decided 2026-11-03).  What stood here
    was a two-state presence flag and a POSITIVE value set alone, and that pair cannot
    state the condition this bundle writes most often:

        not: {required: [k], properties: {k: {const: v}}}

    whose inner schema is *"k is present AND equals v"*.  By De Morgan the negation is
    *"k is absent OR k differs from v"*, and with a two-state flag and a positive set
    neither spelling reaches it -- ``present=True`` fails the absent instance and
    ``present=False`` fails the present one, so **absence and a differing value could
    never both satisfy one clause**.  That was read as a disjunction no clause list can
    carry, since a rule's ``when`` is a conjunction.

    **The error was in where the disjunction sits.**  It is not a disjunction of
    independent facts about different keys; it is one predicate about one key -- *k is
    not v, whether by absence or by value* -- and a single clause says it the moment the
    clause can say *not*.  So:

    * ``present=True`` -- the key must be present;
    * ``present=False`` -- the key must be absent;
    * ``present=None`` -- **IMMATERIAL**, and this is the state that was missing: the
      clause says nothing about whether the key arrived, only about its value if it did.

    and ``forbidden`` is the complement of ``allowed``: a value set the key's value must
    NOT be in.  The condition above is then ONE clause -- the key, presence immaterial,
    value forbidden to be ``v``.  Absent satisfies it, present-and-different satisfies
    it, present-and-equal does not, which is the negation exactly.

    **``forbidden`` is a second field and not a flag reinterpreting ``allowed``**, so the
    two compose as the conjunction :meth:`holds` reads them as and neither has to be
    understood through the other.  A clause can state both.

    **A negation that genuinely spans two keys is still not expressible here, and that is
    correct** -- an ``anyOf`` of requirements, or a negated conjunction over DIFFERENT
    keys, is a disjunction of clauses rather than one clause's own predicate, and
    ``codegen.lower.rules`` declares it.  The test is whether the disjunction is inside
    one key's predicate or across several.
    """

    key: str
    present: bool | None = True
    allowed: tuple[Any, ...] | None = None
    forbidden: tuple[Any, ...] | None = None

    def holds(self, keys: frozenset[str], values: Mapping[str, Any]) -> bool:
        """Does this clause hold of the keys that arrived and the values they carried?

        **``is not True`` and ``is False`` rather than truthiness**, because ``present``
        now has three states and ``not None`` is ``True``: a truthy read would make an
        immaterial clause behave as ``present=False`` at the absent instance and refuse
        the very payload the complement exists to admit.
        """
        if self.key not in keys:
            return self.present is not True
        if self.present is False:
            return False
        value = values.get(self.key)
        if self.allowed is not None and value not in self.allowed:
            return False
        return self.forbidden is None or value not in self.forbidden


@dataclass(frozen=True)
class ConditionalRequired:
    """``if`` / ``then`` reduced to presence: when every clause of ``when`` holds, each
    of ``require`` must be present and each of ``forbid`` absent.

    The ``else`` branch is a second rule with the same ``when`` negated, which is why
    this carries no ``else`` of its own: two rules, one dataclass.
    ``codegen.lower.rules`` writes both.
    """

    when: tuple[Match, ...]
    require: tuple[str, ...] = ()
    forbid: tuple[str, ...] = ()

    def errors(self, keys: frozenset[str], values: Mapping[str, Any]) -> Iterator[Error]:
        if not all(clause.holds(keys, values) for clause in self.when):
            return
        condition = _condition(self.when)
        for name in self.require:
            if name not in keys:
                yield ("required", (name,), f"required when {condition}", None)
        for name in self.forbid:
            if name in keys:
                yield ("not", (name,), f"forbidden when {condition}", values.get(name))


@dataclass(frozen=True)
class NegatedConditional:
    """``if`` / ``else``: when ANY clause of ``when`` fails, the ``else`` branch applies.

    A separate kind rather than a flag on :class:`ConditionalRequired`, because the two
    differ in the QUANTIFIER and not in a parameter: a ``then`` applies when every
    clause holds, an ``else`` when at least one does not, and "not all" is not "all of
    the negations" for a ``when`` of more than one clause.
    """

    when: tuple[Match, ...]
    require: tuple[str, ...] = ()
    forbid: tuple[str, ...] = ()

    def errors(self, keys: frozenset[str], values: Mapping[str, Any]) -> Iterator[Error]:
        if all(clause.holds(keys, values) for clause in self.when):
            return
        condition = f"not ({_condition(self.when)})"
        for name in self.require:
            if name not in keys:
                yield ("required", (name,), f"required when {condition}", None)
        for name in self.forbid:
            if name in keys:
                yield ("not", (name,), f"forbidden when {condition}", values.get(name))


def _values_as_text(values: tuple[Any, ...]) -> str:
    """A clause's value set as text: the one value, or the list."""
    return repr(values[0]) if len(values) == 1 else f"in {list(values)!r}"


def _clause_as_text(clause: Match) -> str:
    """One clause as text, over THREE presence states and both value sets.

    ``present is False`` is the only state that spells ``absent``.  An IMMATERIAL
    presence spells nothing about presence -- it is the value sets that carry the
    clause's whole content, and a payload refused by one needs to read what it said
    rather than a word about a key that may not have arrived.
    """
    said = [clause.key + (" absent" if clause.present is False else "")]
    if clause.allowed is not None:
        said.append("=" + _values_as_text(clause.allowed))
    if clause.forbidden is not None:
        said.append(" not " + _values_as_text(clause.forbidden))
    return "".join(said)


def _condition(when: tuple[Match, ...]) -> str:
    """The ``when`` clauses as text, for the detail of a refusal."""
    return ", ".join(_clause_as_text(c) for c in when)


def supplied(model: BaseModel) -> tuple[frozenset[str], Mapping[str, Any]]:
    """The keys the instance supplied, as the DOCUMENT spells them, and their values.

    ``__pydantic_fields_set__`` holds the field names that arrived, plus the names of
    any extras kept under ``extra="allow"``.  A field carrying an ``alias`` is spelled
    by its alias, because the alias is the document's property name and the only
    accepted spelling (``emit.field_name``); a name that is no field at all is an extra
    and is already the document's own.

    **AND A ``None`` AT A NULL-REFUSING OPTIONAL PROPERTY IS ABSENT, NOT PRESENT** -- which
    is the rule layer's half of the route split (the owner's ruling: *"for None we just
    serialize them as non-existent without null"*).

    **THE THREE HALVES DISAGREED AND TWO OF THEM WERE RIGHT.**  The TYPE layer reads a
    Python ``None`` at such a property as absence (the plain ``T | None`` annotation); the
    SERIALISER drops it from the dump (``base._the_absence_rule``); and
    this function counted it as a PRESENT KEY, so a document rule about key PRESENCE
    fired on a value that means absence and the class refused a payload its own dump
    would be valid for.

    Measured, with the refuter being the same class:
    ``core/wholesale-feed-webhook.json#/allOf/0/else/not`` states that a non-product
    event does not carry a product view, and ``src/adcp/webhook_sender.py`` passes
    ``product_payload_view=None`` for a ``signal.*`` event.  Read as present, the
    ``else``/``not``/``required`` fired and the payload was refused -- while **the
    key-absent dict is admitted by that very class**.  Three failures:
    ``tests/test_notification_preparation.py`` twice and
    ``tests/test_wholesale_feed_webhook_sender.py`` once.

    **ONE READER COVERS EVERY RULE, which is why the fix is here and not in nine places.**
    ``Dependencies``, ``PropertyCount``, ``ForbiddenGroups``, ``RequiredGroups``,
    ``Presence``/``PresenceGroups``, ``Match``, ``ConditionalRequired`` and
    ``NegatedConditional`` all ask ``name in keys``, and every one of them is handed the
    key set from here -- :meth:`RuleBound._enforce_adcp_rules` for a model, and
    :func:`_presence_of` for a nested value.  A second reading of presence is where the
    next one of these would hide, so there is one.

    **THE OTHER DIRECTION IS SCOPED BY THE MARKER AND NOT BY THE VALUE.**  At a property
    whose document ADMITS ``null`` a ``None`` is a VALUE the document states, so it stays
    present and a rule about it still fires.  The test is the marker and never
    ``value is None``, because the two cases are the same Python object and only the
    document tells them apart.

    **AND THE MARKER IT IS SCOPED BY IS BOTH HALVES, WHICH IS WHAT THIS SENTENCE GOT WRONG**
    (``adcp-client-python-hsht``, fixed 2026-11-20).  It read "carries no marker", and such
    a property carries ``OmittedWhenNone`` -- which, while the two markers shared one
    ``exclude_if`` object, a predicate reading that exclusion alone could not tell from its
    null-REFUSING sibling.
    So ``omits_null`` answered ``True`` here for all 37 of ``core/targeting-input.json``'s
    null-admitting properties, this function dropped a SET ``None`` from the key set, and
    ``PackageControl.model_validate({"package_id": "p1", "budget": None})`` was refused on
    its own ``anyOf`` while the bundled schema accepts it -- an undeclared NARROWING, with
    ``tests/conformance/test_schema_model_parity.py`` reporting it.  ``omits_null`` reads
    the validation half now and ``omits_none`` is its complement; nothing in this function
    changed, which is the point of there being one reader.

    An EXTRA keeps its ``None`` too: it has no field, so no marker, and the ``None``
    came from the payload rather than from this SDK's spelling of absence.
    """
    from adcp.types._base import omits_null

    fields = type(model).model_fields
    out: dict[str, Any] = {}
    for name in model.__pydantic_fields_set__:
        declared = fields.get(name)
        if declared is None:
            out[name] = (model.__pydantic_extra__ or {}).get(name)
            continue
        # **``__dict__`` AND NOT ``getattr``, so this SDK's own traversal does not fire a
        # consumer's deprecation warning.**  §6's ``deprecated`` row renders
        # ``Field(deprecated=True)``, and pydantic implements that as a descriptor that
        # warns on ATTRIBUTE ACCESS -- which is exactly right for a consumer reading
        # ``product.format_ids`` and exactly wrong here, where the SDK is walking every set
        # field of its own accord.  Measured: this one line raised 64,261
        # ``DeprecationWarning``s in a single grade run, and under
        # ``-W error::DeprecationWarning`` it would raise instead of warn on any dump that
        # touches a deprecated field.
        #
        # ``__pydantic_fields_set__`` holds FIELD NAMES, which is how ``__dict__`` is
        # keyed, so the two reads return the same object; the alias is applied on the way
        # out below and is unaffected.
        value = model.__dict__[name] if name in model.__dict__ else getattr(model, name)
        if value is None and omits_null(declared):
            continue
        out[declared.alias or name] = value
    return frozenset(out), out


def bound_rules(cls: type) -> tuple[Rule, ...]:
    """Every rule bound ON ``cls`` or on any ancestor of it, base-most first.

    **Read over the MRO and not off ``cls._adcp_rules``, because an attribute read
    returns ONE class's tuple and stops.**  A subclass that declares rules of its own
    SHADOWS its base's, and the emitter now produces exactly that pair: a union root
    whose own ``not`` is the base's rule and whose branches each carry theirs.
    Measured on the 3.2 bundle, 3 documents --
    ``media-buy/list-products-response.json``, ``refine-proposals-response.json`` and
    ``request-proposals-response.json`` -- declare a rule at the root AND a rule on a
    branch, so an attribute read would have stopped enforcing the root's silently, with
    nothing to report it: a rule renders nothing in a model's JSON schema, so the
    schema comparison cannot see one go missing.

    It is also what ``docs/plan/rebuild-plan.md`` §6 already asks for from the other
    side -- "a subclass inherits its parent's validators, and that is graded ... a
    subclass that silently loses a validator is the defect this catches" -- so a
    CONSUMER's refinement of an emitted class keeps the emitted rules too, which an
    attribute read did not give it either.

    Base-most first, so a refusal reports the composed document's own statement before
    the branch's.  Deduplicated by VALUE: the rule kinds are frozen dataclasses, two
    ancestors can state the same rule, and evaluating it twice would report one
    violation twice.
    """
    out: list[Rule] = []
    for ancestor in reversed(cls.__mro__):
        for rule in ancestor.__dict__.get("_adcp_rules", ()):
            if rule not in out:
                out.append(rule)
    return tuple(out)


class RuleBound(BaseModel):
    """The one validator, over the one tuple.

    A class with no rule anywhere in its MRO collects the empty tuple and the validator
    returns on its first line, so this costs every other class one walk of a short MRO.
    """

    _adcp_rules: ClassVar[tuple[Rule, ...]] = ()

    @model_validator(mode="after")
    def _enforce_adcp_rules(self) -> RuleBound:
        rules = bound_rules(type(self))
        if not rules:
            return self
        keys, values = supplied(self)
        refuse(
            type(self).__name__,
            [e for rule in rules for e in rule.errors(keys, values)],
        )
        return self
