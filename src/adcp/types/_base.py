"""The hand-written pieces every emitted schema module imports.

Hand-written, and small on purpose: everything else in ``_schemas/`` is a
function of a bundle document.

**Every emitted class carries a reference to the schema that generated it.**
``__adcp_schema__`` is a ``SchemaRef`` -- the document's bundle-relative path
plus a JSON pointer -- and that one fact is what makes everything below generic.
``strict_validate`` reads it off ``cls``; the test harness reads it off the same
class; neither consults a table, a module header, a filename convention or a
name-keyed lookup.  The previous arrangement had all four, through a
``_bindings.json`` the emitter wrote and a ``codegen/adapter.py`` that aimed the
harness at a tree -- and an adapter that can be aimed at a tree can be aimed at
the WRONG tree, which is how a previous attempt came to grade 1,602 documents
green while generating nothing.  A class that carries its own schema cannot be
aimed at someone else's output.

The pointer is there because a nested class is a SUBSCHEMA of its document and
has to grade against its own node rather than against the whole file.  A root
class names ``"#"``.

``AdCPBaseModel`` carries the config a document says nothing about.  D8 derives
``extra`` from ``additionalProperties`` alone: ``false`` -> ``forbid``, ``true``
-> ``allow``, and a document that declares neither gets this base's ``ignore``.

**Absent and ``true`` are different statements.**  ``true`` says an additional
property is part of the document, so it is retained; silence says only that one
is permitted, so it is accepted and dropped.  Retaining a property the document
never mentions would be this SDK adding a claim the schema does not make.  Both
answers accept the same payloads, so the choice is about retention and not about
the accepted set.

**Nothing here reads an environment and no generated class carries a policy its
document does not state.**  A consumer wanting stricter or looser behaviour than
the schema sets it on a subclass.  In this step's population exactly ONE object
node is silent on ``additionalProperties`` (23 declare ``true``, 15 declare
``false``), so this default decides one class and the other 43 decide
themselves.

Acceptance is decided by ``strict_validate``, which validates a payload against
the DOCUMENT'S OWN JSON Schema and only then constructs through
``model_validate``.  One call, both answers: the verdict is the schema's and the
value is pydantic's.

``model_validate`` stays public, because pydantic exposes it and it cannot be
removed.  It constructs **without** consulting the schema.  Everything the
schema states and the annotation does not -- an explicit ``null`` for a property
declared ``{"type": "string"}``, a key the document forbids -- is invisible to
it.  A caller that wants the document's accepted set calls ``strict_validate``;
a caller that already knows its payload conforms, or that is rebuilding a value
this library produced, calls ``model_validate`` and takes the constructor.

So an optional property renders plain ``T | None``, with its own default (D4),
and there is no per-field validator refusing the null.  ``required`` governs
presence and ``type`` governs value, which is the distinction the schema already
draws and the schema half already enforces: a validator re-stating it in Python
would re-implement a fact the document states exactly, on every one of the
bundle's ~7,000 property annotations, and would cost pydantic's serialization
fast path to do it.  The ``None`` branch of the annotation is live either way,
because the attribute holds ``None`` for an omitted key, so ``x.field is None``
means "not supplied".

``strict_alias`` is the same two halves for a node that has no class to put them
on: D2 makes a scalar ROOT a module-level ``Annotated`` alias, so the emitted
module binds ``strict_validate`` as a function instead of a classmethod.  Both
reach the document through ``schema_at`` and refuse through ``_refuse``, which
is what keeps a class and an alias from answering differently about what their
document accepts.

``docs/plan/rebuild-plan.md`` §2 and D4 carry the decisions and the reasoning.
"""

from __future__ import annotations

import enum
import functools
import importlib
import inspect
import json
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from importlib import resources
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    ClassVar,
    Final,
    Literal,
    NamedTuple,
    TypeVar,
    Union,
    get_args,
    get_origin,
)

import jsonschema
from pydantic import (
    BaseModel,
    ConfigDict,
    Discriminator,
    Field,
    Tag,
    TypeAdapter,
    ValidationInfo,
    model_validator,
)
from pydantic._internal._model_construction import ModelMetaclass
from pydantic.fields import FieldInfo
from pydantic_core import (
    ErrorDetails,
    InitErrorDetails,
    PydanticCustomError,
    ValidationError,
    core_schema,
)

#: ``typing_extensions`` and not ``typing``: ``dataclass_transform`` is 3.11+ in the stdlib
#: and this package supports 3.10 (``requires-python = ">=3.10"``).  It is pydantic's own
#: import for the same decorator and a declared dependency of this project
#: (``typing-extensions>=4.14.1``), so it costs nothing new.
from typing_extensions import dataclass_transform

from adcp.types._runtime import Presence, PresenceGroups, RuleBound, refuse, supplied

#: **PYDANTIC'S OWN ``dataclass_transform`` FIELD SPECIFIERS, re-declared because
#: :class:`_Dispatching` has to carry the SAME SPEC and not merely a spec**
#: (``adcp-client-python-nuai``).  They are imported under ``TYPE_CHECKING`` and bound to
#: ``object()`` at runtime, which is pydantic's own pattern at
#: ``_internal/_model_construction.py:39-47`` and for its reason: the arguments of
#: ``dataclass_transform`` are read by a type CHECKER and never evaluated, so binding the
#: real objects at runtime would buy an import cycle for nothing.
#:
#: ``NoInitField`` is in the tuple for a measured reason and dropping it would reintroduce a
#: closed defect.  ``BaseModel`` declares ``__pydantic_extra__`` as ``NoInitField(init=False)``;
#: a spec that does not name that specifier leaves a checker reading the declaration as a
#: plain default, which puts the dunder BACK into the synthesised ``__init__`` as a required
#: keyword-only argument -- ``adcp-client-python-82m.53``, measured as 5 public exports a
#: consumer could not construct, and the subject of
#: :meth:`AdCPBaseModel.__pydantic_init_subclass__`.  It has no public path, so the private
#: one is named here rather than approximated.
if TYPE_CHECKING:
    from pydantic._internal._model_construction import NoInitField as _NoInitField
    from pydantic.fields import Field as _PydanticModelField
    from pydantic.fields import PrivateAttr as _PydanticModelPrivateAttr
else:
    _PydanticModelField = object()
    _PydanticModelPrivateAttr = object()
    _NoInitField = object()

#: **UPSTREAM'S OWN BASES, which ours DERIVE FROM** (`adcp-client-python-1zmw`).
#:
#: `adcp/types/base.py` is upstream's hand-written file restored byte for byte at upstream's
#: own path, and it declares the two words this module also declares -- `AdCPBaseModel` and
#: `AdCPRootModel`.  Two declarations of one word is two LINEAGES, and the cost is not a name
#: clash but a behavioural one: `isinstance(value, adcp.types.base.AdCPBaseModel)` would be
#: FALSE for every object the emitter produces, so upstream's machinery would import and then
#: misbehave.  Deriving instead gives ONE lineage --
#: `AdCPBaseModel -> SchemaBound -> RuleBound -> upstream's AdCPBaseModel -> BaseModel` --
#: and `isinstance` holds against either spelling.
#:
#: **This direction and not the other**, because only one of the two files is ours to edit.
#: Upstream's bytes stay upstream's, so the next version bump is a re-read of their file and
#: not a merge of a copy; the edit that makes the lineage single is on OUR side of the line.
#:
#: No cycle: measured, nothing `base.py` reaches at module scope -- `adcp._deferred_adapters`,
#: `adcp._formats`, `adcp.types._geo_place_keys`, `adcp.types._scalar`, `adcp.types._wire` --
#: imports this module, and upstream's file cannot know it exists.
from adcp.types.base import AdCPBaseModel as _UpstreamBaseModel
from adcp.types.base import AdCPRootModel as _UpstreamRootModel

#: The package the emitter writes both the modules and the documents into.  One
#: JSON file per document, at the document's own bundle-relative path, so
#: ``SchemaRef.document`` is simultaneously the identity of the schema and the
#: resource that holds it.  The bundle itself (124 MB, with a version in its
#: path) is a build-time input and cannot be the runtime source.
PACKAGE = "adcp.types._schemas"

ModelT = TypeVar("ModelT", bound="SchemaBound")

#: The engine every ``pattern`` in this package is compiled with, named once
#: because a class reads it off ``AdCPBaseModel`` and an alias has to be handed
#: it (see ``strict_alias``), and two spellings of one engine is one place for
#: them to come apart -- which is exactly how the defect below shipped.
#:
#: **``python-re`` is the engine whose accepted set is the DOCUMENT'S.**  The
#: document's own validator is ``jsonschema``, which compiles every pattern with
#: Python ``re``, so any other engine is this package deciding that a string the
#: schema admits is unrepresentable.
#:
#: pydantic's default is the Rust engine, which is faster and which refuses to
#: build a pattern it cannot honour rather than mis-matching one, so it is the
#: one to want -- and it was adopted here and then measured.  **The two engines
#: do not agree, and look-around is not the reason.**  Python's ``$`` matches at
#: the end of the string OR just before a trailing newline; Rust's ``$`` matches
#: only at the end of the haystack.  So for every ``$``-anchored pattern the
#: document admits a value ending in ``\n`` that a Rust-engine model refuses.
#: Measured over the 1,054 portable documents of the 3.2 bundle: 105 of 110
#: distinct patterns contain ``$``, at 768 of 830 sites, against 4 distinct
#: look-around patterns at 18 sites.  The Rust engine's accepted set is the
#: document's for **5 of 110** distinct patterns, not 102.
#:
#: Scoping it per class therefore buys 5 patterns and costs a narrowing at 105,
#: and no rewrite of the pattern is available either: ``pattern`` is a constraint
#: the document states, so translating ``$`` would change which payloads the class
#: accepts.
REGEX_ENGINE: Literal["python-re"] = "python-re"


class SchemaRef(NamedTuple):
    """The schema a generated class was generated from.

    **THE IDENTITY IS A TRIPLE** (``adcp-client-python-8awh``, the owner's ruling of
    2026-11-11, approved for the stamp 2026-12-13).  Section 5's distribution gives a
    composing node one class per branch of a ``$ref`` target's own combinator --
    ``(A or B) and C`` becomes ``(A and C) or (B and C)`` -- and such a class means a
    CONJUNCTION: the referencing node's own statements and ONE branch of the target. No
    single JSON pointer names that, and both candidates were measured on
    ``core/postal-area.json``: the branch alone,
    ``core/postal-country-system.json#/anyOf/9``, admits ``{}`` where the class requires
    ``country``, ``system`` and ``values``; the referencing node alone,
    ``#/anyOf/0/allOf/0``, is the whole ten-branch union the class is one branch of. Either
    sole pointer makes the class narrower than the node it names, which reading 1 forbids.

    So :attr:`branch` is a FIELD and never a segment of :attr:`pointer`. Spliced into the
    pointer text instead it produced **70 classes over 12 documents stamped at a path their
    own document does not contain** -- 16 in ``adagents.json``, 16 in
    ``core/package-format-snapshot.json``, 10 in ``core/postal-area.json``, and so on.

    ``document`` is bundle-relative (``"core/pagination-request.json"``) and is
    also the resource path inside :data:`PACKAGE`.  ``pointer`` is a JSON
    pointer into it: ``"#"`` for a root class, ``"#/properties/x"`` for the
    nested class a property declares inline.

    A ``NamedTuple`` for three reasons: it is hashable, so the read below can be
    memoized per document instead of per table; it is immutable, so a class
    cannot be re-pointed at another document after import; and its ``repr`` is a
    valid Python expression naming this type, which is how the emitter writes
    the ``ClassVar`` line without any template of its own.
    """

    document: str
    pointer: str = "#"
    #: Which branch of this node's ``$ref`` target the class is, or ``None`` on every class
    #: that is not one branch of a distributed target -- which is almost all of them, so the
    #: field DEFAULTS and a two-argument ``SchemaRef`` keeps meaning what it meant.
    #:
    #: **The TARGET's own index and never a loop's position.** A branch whose intersection
    #: with the referencing node is provably empty is dropped, so renumbering the survivors
    #: pairs every one with the wrong branch.
    branch: int | None = None

    def __repr__(self) -> str:
        """The constructor expression for this reference, omitting an absent branch.

        The emitter writes the ``__adcp_schema__`` line as this ``repr`` and keeps no
        template of its own, which the paragraph introducing this class states. The default
        ``NamedTuple`` form puts ``branch=None`` on every class that is not one branch of a
        distributed target -- about 2,630 of 2,640 -- so the field's arrival rewrites every
        stamp line in the tree to say nothing.

        Omitting it keeps those lines byte-identical and leaves the triple visible exactly
        where it decides something. Still a valid Python expression naming this type, which
        is the property the emitter depends on.
        """
        held = f"document={self.document!r}, pointer={self.pointer!r}"
        return f"SchemaRef({held})" if self.branch is None else (
            f"SchemaRef({held}, branch={self.branch!r})"
        )


#: The owner of a :class:`MemberAlias`, resolved at the ACCESS and never declared on the
#: descriptor: one class-body line per member cannot name its own enumeration, because the
#: class does not exist while its body runs.  Scoped to ``__get__``, so a checker reads the
#: member's type off ``owner`` -- ``Recovery.transient`` is a ``Recovery``.
MemberT = TypeVar("MemberT", bound=enum.Enum)


class MemberAlias:
    """A SECOND SPELLING of one enum member, as a class-body line beside it.

    ``docs/plan/final-state.md`` reading 10, at ATTRIBUTE granularity: our generated
    members are ``UPPER_SNAKE`` and ``datamodel-code-generator``'s are the value verbatim,
    so ``Recovery('transient')`` works on both and ``Recovery.transient`` worked on
    theirs alone.  3,282 of upstream 9.6.1's behavioural tests failed on that ONE member,
    more than any class name.  ``core/error.json`` states the value list
    ``transient|correctable|terminal`` and says NOTHING about the attribute a caller
    types, so ``UPPER_SNAKE`` is our convention and value-verbatim is theirs and neither
    is the document's -- which is why refusing the second spelling defends the schema from
    nothing.  Both spellings reach the same member, so there is no wire difference, no
    widening, and no fact to attribute.

    **AN ALIAS IS A NAME AND NEVER A SECOND MEMBER, and THAT is what a descriptor is for.**
    The obvious spelling -- ``transient = 'transient'`` beside ``TRANSIENT = 'transient'``
    -- is python's own enum aliasing, and it puts the second name in ``__members__``:
    ``len(Recovery.__members__)`` goes from 3 to 6, so every census that reads the
    canonical member set off ``__members__`` (``tests/test_enum.py``'s ``_members``) would
    see a lower-case member and a reading of "one member per value" would become false.
    ``enum._EnumDict`` passes a DESCRIPTOR over without making it a member, so this binds a
    name and moves nothing: ``__members__`` is unchanged, ``_value2member_map_`` is
    unchanged, ``list(Recovery)`` is unchanged, and ``Recovery.transient is
    Recovery.TRANSIENT``.

    **In the CLASS BODY and never installed at runtime**, which is reading 8 -- the wheel
    is the artifact.  ``src/adcp/types/_dropin.py``'s ``alias_enum_members`` did it with
    ``pkgutil.walk_packages`` and ``setattr``, and an alias that exists because an import
    had a side effect is a property of having RUN rather than of the artifact: a consumer's
    type checker cannot see it, and the eager walk bound ``adcp.types._schemas`` before
    ``tests/conftest.py`` and reddened ``tests/fresh.py::_bound`` with an INTERNALERROR.
    A runtime walk and an emitted member are two mechanisms for one fact.

    :attr:`canonical` is the member's own ``UPPER_SNAKE`` name, resolved on the OWNER at
    each access rather than captured: the descriptor is constructed while the class body
    runs, when neither the class nor the member object exists.

    **Resolved as ``owner[name]`` and not as ``getattr(owner, name)``**, which is a typing
    decision and the one §14 step 6 forces: ``getattr`` with a computed name returns
    ``Any``, and the three suppressions that would make ``Any`` fit a declared ``MemberT``
    -- ``cast``, ``type: ignore``, an ``assert isinstance`` -- are each counted to zero over
    this file by ``tests/test_type_checker.py``.  ``EnumMeta.__getitem__`` is typed
    ``(type[_E], str) -> _E``, so the member's type is read from the owner with nothing
    silenced.

    ``owner`` takes no default, because the descriptor protocol passes both arguments at
    every access python makes -- ``type.__getattribute__`` calls ``__get__(None, cls)`` and
    an instance access calls ``__get__(obj, type(obj))`` -- and a default would buy an
    unreachable branch whose only honest answer is ``type(instance)``, which is ``type[object]``
    and resolves no member type.
    """

    __slots__ = ("canonical",)

    def __init__(self, canonical: str) -> None:
        self.canonical = canonical

    def __get__(self, instance: object, owner: type[MemberT]) -> MemberT:
        return owner[self.canonical]

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.canonical!r})"


def _resolves_on(base: type) -> set[str]:
    """Every name an enumeration over ``base`` -- or one of its members -- already resolves."""
    names = set(dir(base)) | set(dir(type(base)))
    for holder in (base, type(base)):
        for klass in holder.__mro__:
            names |= set(vars(klass))
    return names


#: **The names a :class:`MemberAlias` MAY NOT TAKE: the ones an enumeration already
#: resolves before a single member is declared.**
#:
#: Reading 10's three refusal classes do not name this one and the MEASUREMENT added it.
#: The second spelling is the value VERBATIM, so a document whose enum states ``"name"``
#: emits ``name = MemberAlias('NAME')`` into the class body -- which SHADOWS
#: ``enum.Enum.name``, the ``DynamicClassAttribute`` every member's own ``.name`` resolves
#: through.  Measured: the first regeneration of the tree with aliases emitted made
#: ``Kind.NAME.name`` return the MEMBER instead of the string ``'NAME'``, and the census
#: that reads a member's own name off it crashed with ``KeyError: <Kind.NAME: 'name'>``.
#: That is not a cosmetic collision -- it breaks the enum protocol on a class whose
#: document says nothing about python attributes at all, which is the one thing reading 10
#: forbids the alias layer to do.
#:
#: The three the reading names are collisions with something a DOCUMENT put in the class
#: (the member's own canonical name, another member's).  This one is a collision with the
#: LANGUAGE, so the refusal belongs here rather than being folded into one of those, and
#: it is counted on its own terms.
#:
#: **Derived with ``dir`` and ``vars`` and never listed**, for ``codegen.render.RESERVED``'s
#: reason (``frozenset(dir(BaseModel))``): a list of names is a second copy of another
#: package's surface and drifts the first time that package adds one.  Both metaclass and
#: MRO are read because the two answer different halves -- ``mro`` comes from ``type`` and
#: ``name``/``value`` from ``vars(enum.Enum)``, and neither is in ``dir(enum.StrEnum)``,
#: whose ``EnumType.__dir__`` reports members rather than inherited machinery.
#:
#: **Both bases, unioned**, so no caller maps a member type to a reserved set: the str half
#: is the only one that can ever fire, because an integer value reaches no derived spelling
#: at all and is refused as :data:`codegen.lower.enum.NO_SPELLING_DERIVES` before this set is
#: consulted.
#: Unioning therefore costs nothing measurable and removes a mapping that could disagree
#: with ``codegen.render._ENUM_BASES``.
MEMBER_NAMES_TAKEN: frozenset[str] = frozenset(
    _resolves_on(enum.StrEnum) | _resolves_on(enum.IntEnum)
)


class Reason(enum.StrEnum):
    """**WHY an approximation happened, as a CATEGORY OF OBSTRUCTION and never a place.**

    An :class:`Approximation` already carries WHERE (``document``, ``pointer``), WHICH
    KEYWORD, WHICH DIRECTION (``kind``), HOW FAR (``rung``) and WHAT WAS DROPPED
    (``fact``).  This is the one thing those five cannot say: **what could not be
    carried.**

    **IT REPLACED A PROSE PATH, AND THE REPLACEMENT IS THE POINT.**  The field here was a
    free-text ``attribution`` holding a markdown file name, a section number and a grid
    cell -- ``'docs/plan/rebuild-plan.md §5 strings/format'`` -- composed by a function of
    the KEYWORD alone.  Three things were wrong with it and the third is why this is an
    enumeration:

    * **nothing could check it.**  No test fails when the section is renumbered, when the
      file is renamed, or when the paragraph is rewritten to say something else.  Measured:
      1,223 declarations shipped in the emitted tree naming a document that was about to be
      retired, and the retarget that followed pointed them at
      ``docs/guide/appendix-keywords.mdx`` -- a path present in no branch of this
      repository.  A reference the compiler cannot resolve and no gate can grade is a
      comment with a colon in it.
    * **it was redundant.**  It was a pure function of ``keyword``, which the tuple already
      carries, so a consumer who read it learned a grid name derivable from a field beside
      it and a file path they could not open.
    * **it could not express the thing a WHY is for.**  Because the string was keyed on the
      keyword, two DIFFERENT obstructions at one keyword got one address.  Measured over
      the same 1,223: ``additionalProperties`` reaches 5 declarations that WIDEN and 10
      that NARROW, and ``maxLength`` 3 that widen and 2 that narrow -- 20 declarations at
      four distinct obstructions wearing two addresses.  The same measurement runs the
      other way: ``minLength`` and ``maxLength`` narrow for ONE reason, a selected type's
      own bounds, so a per-keyword address splits one obstruction across two words.

    So the members below are named from the OBSTRUCTION and not from the keyword, and that
    is the whole of what makes the enumeration worth having: an enumeration whose members
    restate the keywords would add nothing ``keyword`` does not already say.  The mapping
    to keywords is deliberately neither one-to-one nor onto --
    :data:`LAX_MODE_ADMITS_ANOTHER_TYPE` and :data:`ONE_MAPPING_CANNOT_HOLD_TWO_VALUE_SETS`
    are both ``additionalProperties``, while
    :data:`THE_SELECTED_TYPE_REFUSES_MORE_THAN_THE_NODE` is reached by ``format``,
    ``minLength`` AND ``maxLength`` -- 430 declarations a per-keyword address filed under
    three unrelated headings.

    **THE REFERENCE DIRECTION IS NOW THE OTHER WAY.**  The guide cites the member; this
    module names no section, no paragraph and no file.  ``docs/guide/5-faithfulness.mdx``
    carries one subsection per member -- what could not be carried, why the approximation
    is the right answer there, and what ``strict_validate`` still enforces -- and
    ``tests_emit/test_approximation_reasons.py`` grades the correspondence in BOTH
    directions: every member has a section naming it, and every member is reachable from
    the bundle.  A one-way check lets the enumeration grow members the guide never
    documents, or lets the guide document members the compiler cannot emit.

    **A ``StrEnum``, and the FIELD carries a member's VALUE**, which is the same decision
    ``kind`` and ``rung`` already take and for the reason :class:`Approximation` gives: the
    emitted module is written from the tuple's own ``repr``, and a ``StrEnum`` member's
    ``repr`` is ``<Reason.NO_TYPE_TO_CARRY_THE_FACT: '...'>`` -- not a constructor
    expression.  Because a ``StrEnum`` member IS its value, a consumer still writes
    ``one.reason == Reason.NO_TYPE_TO_CARRY_THE_FACT`` and it holds; and ``Reason(value)``
    round-trips the emitted string back to the member.

    **Declared HERE and not under ``codegen/``**, for :class:`Approximation`'s own reason
    and one more that is measured: this is the artifact's vocabulary, a consumer reads it,
    and ``codegen`` is not in the wheel (``pyproject.toml`` has ``where = ["src"]``).
    ``codegen.keywords.Rung`` is the counter-example -- a consumer cannot compare ``rung``
    against an enumeration at all, because the enumeration does not ship.
    """

    #: **A conditional states a fact no rule kind carries.**  ``ConditionalRequired`` takes
    #: a ``Match`` clause list, which a condition yields only where it states ``required``
    #: plus ``properties`` with ``const`` or ``enum`` values.  A condition with no
    #: ``required`` reduces to no clause at all -- a clause tests a key that is PRESENT --
    #: and an arm that narrows a VALUE, or that is a whole ``$ref``, states something no
    #: rule kind in ``adcp.types._runtime`` reaches.  Declared once per conditional under
    #: ``if``, whatever branch the dropped fact sits in: a conditional is a TRIPLE whose
    #: members mean nothing apart.
    #:
    #: **AND THIS REASON IS SCOPED TO THE RESIDUE: WHERE THE ``if`` PINS A KEY THE
    #: CONDITIONAL IS A UNION BRANCH AND OWES NO DECLARATION AT ALL** (the owner,
    #: 2026-12-08, on the image width/height conditional: *"This particular case is a
    #: fucking mistake.  I am telling the sequence: collect types, define each, compose
    #: more complex types out of the simpler ones"*).  A condition pinning ``format_kind``
    #: to ``image`` beside a ``then`` is the ``image`` branch of a discriminated union, and
    #: §4's union contract already decides what to emit: a parent with a subclass per
    #: branch, the branch's discriminator defaulted to the value it pins.  The type
    #: composes out of the bundle's own collected types (architecture §3a), so nothing is
    #: unreachable.
    #:
    #: Measured over the 3.3 emission by ``survey/approximation_reasons``: this reason is
    #: **458 of the 496 WIDENED approximations over 147 documents**, 92 % of the widening
    #: side of the table, and every one is the compiler recording a union it will not
    #: build.  What legitimately keeps this reason is a condition testing a RANGE or a
    #: RELATION between fields, which no branch can carry -- an approximation is for a
    #: fact no CARRIER can state and never for a type nobody composed.
    NO_RULE_CARRIES_THE_CONDITIONAL = "no-rule-carries-the-conditional"

    #: **The selected type checks a format the stating document's own draft does not.**  A
    #: narrowing, and taken on purpose: draft-07 defines no checker for ``uuid``, so
    #: ``{"type": "string", "format": "uuid"}`` accepts ``'yes'`` on the wire and the type
    #: this SDK selects for it does not.  What cannot be carried is the document's own
    #: LAXITY, so ``fact`` is the constraint the TYPE adds rather than one the document
    #: states.
    THE_TYPE_CHECKS_AN_UNCHECKED_FORMAT = "the-type-checks-an-unchecked-format"

    #: **The node asserts something no URL carrier can state, and the CARRIER WON.**  A
    #: widening, and the one the owner's ruling of 2026-12-05 buys: *"for the developer
    #: experience it is important to have all of them expressed as the pydantic type.  Every
    #: place we do not do this is a mistake"*, with *"we declare widenings and narrowings
    #: whatever the fuck we need"* as the terms.
    #:
    #: pydantic refuses to attach a ``pattern`` to a URL type at all -- measured on
    #: ``Field``, on ``StringConstraints`` and on bare ``HttpUrl``: *"Unable to apply
    #: constraint 'pattern' to supplied value"* -- so one of the node's two facts has to go.
    #: What used to go was the carrier, leaving a constrained ``str`` at **26 source nodes**
    #: of the patched bundle (22 ``pattern`` alone, 4 ``maxLength`` + ``pattern``, against
    #: 228 where the carrier states everything).  Now the keyword goes and this names it, so
    #: ``fact`` is the constraint the DOCUMENT states and the class does not -- a widening's
    #: direction, and the opposite of :data:`THE_TYPE_CHECKS_AN_UNCHECKED_FORMAT`'s.
    #:
    #: The accepted set over DOCUMENTS does not move: ``strict_validate`` reads the node's
    #: own ``pattern`` through :func:`applied_schema`, so the dropped keyword still refuses
    #: what it always refused.  What moves is the CONSTRUCTOR's, which is the half §2 frees.
    THE_CARRIER_CANNOT_STATE_THE_KEYWORD = "the-carrier-cannot-state-the-keyword"

    #: **The selected type carries bounds of its own that the document does not state.**  A
    #: narrowing.  ``AdCPUrl`` is ``HttpUrl``, whose ``UrlConstraints(max_length=2083)``
    #: refuses a longer URL at nodes stating no ``maxLength``; the same reason answers a
    #: lower bound, which is why this member is reached by ``minLength`` AND ``maxLength``
    #: and is the measurement that a per-keyword address split one obstruction in two.
    #: Declared only where the document does not already state a bound at least as tight,
    #: because there the type narrows nothing and the declaration would be about nothing.
    THE_SELECTED_TYPE_REFUSES_MORE_THAN_THE_NODE = "the-selected-type-refuses-more-than-the-node"

    #: **A union of overlapping branches cannot count how many an instance satisfies.**
    #: ``oneOf`` is "exactly one branch matches" and the emitted ``A | B`` admits an
    #: instance that matches two, so the class is wider than the document.  ``anyOf`` is
    #: "at least one", which ``A | B`` admits exactly, and declares nothing here.  The
    #: rule that would carry it -- count the branches an instance satisfies and refuse
    #: unless exactly one -- is not written, so this declaration is the interim and retires
    #: with it.
    THE_UNION_CANNOT_COUNT_ITS_BRANCHES = "the-union-cannot-count-its-branches"

    #: **A mapping has ONE value type and the document states two value sets.**  A
    #: narrowing.  Where ``patternProperties`` sits beside a non-``false``
    #: ``additionalProperties``, a key matching the pattern takes the pattern's schema and
    #: every other key is unconstrained -- so ``dict[str, V]`` refuses a NON-matching key
    #: whose value is not a ``V``, which the document admits.  The alternative, keeping
    #: ``Any``, buys that by admitting a refused value at every MATCHING key.
    ONE_MAPPING_CANNOT_HOLD_TWO_VALUE_SETS = "one-mapping-cannot-hold-two-value-sets"

    #: **The extras store's value type does not refuse a value of another JSON type.**  A
    #: widening, and pydantic's lax mode is the obstruction: ``dict[str, bool]`` states the
    #: word the document states and still admits ``1`` for it, so the class is wider than
    #: ``additionalProperties: {"type": "boolean"}`` at the one position a witness can
    #: land -- an extra key has no field, so the undeclared-key witness reaches it
    #: directly.
    LAX_MODE_ADMITS_ANOTHER_TYPE = "lax-mode-admits-another-type"

    #: **The node states a fact and no type was decided for it to ride on.**  A widening at
    #: rung KEYWORD: drop the one keyword, keep ``Any``.  A node stating a value constraint
    #: and no ``type`` has nothing for the constraint to bind to -- constraints bind to the
    #: type, not the field -- so the fact stays with the schema half and the annotation
    #: keeps the fact-free type.
    NO_TYPE_TO_CARRY_THE_FACT = "no-type-to-carry-the-fact"

    #: **No rule kind reaches into a member some BASE declares.**  A widening.  A branch
    #: property that RESTRICTS without TYPING -- ``{"required": ["brand", "operator"]}``
    #: over a base that declares those members -- has no type of its own to become, so the
    #: key takes the base's decided field and the restriction cannot be enforced: every
    #: rule kind in ``adcp.types._runtime`` is about its own class's keys.  Lowering it as
    #: a node instead mints a second declaration of the base's subject, which at a union
    #: root crosses every branch and yields a class that refuses every payload the pointer
    #: admits.
    NO_RULE_REACHES_AN_INHERITED_MEMBER = "no-rule-reaches-an-inherited-member"

    #: **A property count is over a different key set than the class carries.**  A
    #: widening.  Where the class does not carry the keys the document counts, the
    #: document's ``maxProperties`` is not a bound on the class's key count: the maximum
    #: would ride on the smaller count and under-refuse.  The minimum is WITHHELD rather
    #: than declared, because a rule over a smaller key set would refuse what the document
    #: accepts, and that narrowing is forbidden outright.
    THE_COUNT_IS_OVER_A_DIFFERENT_KEY_SET = "the-count-is-over-a-different-key-set"


#: Every reason, as the VALUES the artifact carries, for a reader that grades a declared
#: string against the vocabulary without importing the enumeration's members one by one.
#: A ``frozenset`` and not a tuple: the one question asked of it is membership.
REASONS: frozenset[str] = frozenset(Reason)


class Approximation(NamedTuple):
    """One fact a generated annotation does NOT carry, declared on the artifact.

    ``docs/plan/rebuild-plan.md`` section 2, "An approximation is declared, and it is
    local": "Every one carries its document, its pointer, the keyword whose fact the
    annotation does not carry, the rung it took, that fact in the document's own
    spelling, and an **attribution**.  Nothing is approximated by silence: an undeclared
    widening is a defect and section 8 reports it as one."

    **THE SIXTH FIELD IS NOW A TYPED :class:`Reason` AND THE QUOTE ABOVE IS LEFT AS
    WRITTEN**, because it is a quotation and not a specification of this class.  What the
    section asks of the sixth field -- that a declaration say why -- is what
    :class:`Reason` answers; what it got instead was a markdown section number, which
    :class:`Reason`'s own docstring measures the cost of.

    **It lives HERE, beside :class:`SchemaRef`, because it is part of the ARTIFACT's own
    vocabulary and not of the compiler's.**  ``docs/plan/architecture.md`` section 7:
    "An approximation is a DECLARATION and not a report, and it is written into the
    emitted module ... ``render.py`` writes ``__adcp_approximations__`` onto the class,
    the root model or the enumeration, and beside the module for an alias -- exactly the
    split section 4 of the semantics document already makes for ``strict_validate`` --
    and ``verify/`` reads it as a consumer reads any other class attribute."  The other
    class attribute a consumer reads is ``__adcp_schema__``, and it is a ``NamedTuple``
    declared in this module; this is the same thing for the same reason, so there is ONE
    declaration of what an approximation is and the verifier does not restate its field
    names.  ``codegen.ir`` binds the name section 7's table puts in the IR, the way it
    already binds ``SchemaRef`` and ``Rule``.

    A ``NamedTuple`` for :class:`SchemaRef`'s third reason above: its ``repr`` is a valid
    Python expression naming this type, so the emitter writes the declaration with no
    template of its own and the field names in the emitted module are read off this
    declaration rather than spelled again.

    **``kind``, ``rung`` and ``reason`` are ``str`` and not enums**, because what
    the emitted module carries is text a consumer reads: a ``StrEnum`` member's ``repr``
    is ``<Rung.KEYWORD: 'KEYWORD'>``, which is not a constructor expression, so the
    minting function writes the member's VALUE.  ``codegen.keywords.Rung`` is still the
    one declaration of which rungs exist, :class:`Reason` is the one declaration of which
    reasons exist, and ``tests_emit/test_approximation.py`` asserts every declared rung and
    every declared reason is one of their members.  Because a ``StrEnum`` member IS its
    value, ``one.reason == Reason.NO_TYPE_TO_CARRY_THE_FACT`` holds on the emitted string
    and nothing is lost at the consumer.

    **It is NOT a ``Field(json_schema_extra=...)``**, and section 7 says why: that would
    put the approximation into ``model_json_schema()``.  A declaration is a record of
    what the model DROPPED, so writing it there would put it into the very payload
    contract it is a note about.  It is a class attribute: the verifier reads it, and
    nothing a consumer validates against carries it.
    """

    #: The bundle-relative document the widened node belongs to.
    document: str
    #: The JSON pointer of the node whose annotation does not carry the fact.
    pointer: str
    #: The keyword whose fact is dropped.  It is a keyword the DOCUMENT states, by
    #: section 9's "Never approximate on a keyword the walk itself inserted".
    keyword: str
    #: ``WIDENED``, ``NARROWED`` or ``UNDERDETERMINED`` -- never summed.
    kind: str
    #: The ``codegen.keywords.Rung`` this drop took, by value.
    rung: str
    #: The dropped fact in the DOCUMENT'S OWN SPELLING, as the document states it, so
    #: section 8 can look for it in the document and find it.
    fact: Any
    #: **WHY: the category of obstruction, a value of :class:`Reason`.**  WHERE, WHICH
    #: KEYWORD, WHICH DIRECTION and WHAT WAS DROPPED are the five fields above; this is
    #: the one thing they cannot say, which is what could not be carried.  It replaced a
    #: free-text ``attribution`` naming a markdown section, and :class:`Reason` carries the
    #: whole reason for the replacement.
    reason: str


#: The kinds of approximation, which are NEVER summed: "WIDENED -- the annotation admits
#: a value the document refuses ... UNDERDETERMINED -- the annotation admits exactly what
#: the document admits, and the VALUE it constructs is not determined by the document."
#: Declared beside :class:`Approximation` because the artifact carries the word and both
#: halves read it.
WIDENED, UNDERDETERMINED = "WIDENED", "UNDERDETERMINED"

#: **NARROWED: the annotation REFUSES a value the document admits, by a decision taken
#: on purpose** (``adcp-client-python-fq8d``).
#:
#: The record had two kinds and both face one way, so a decided NARROWING had nowhere to
#: be written down -- and ``./check``'s ``approximated`` counted one direction only.  The
#: cost of that absence is measured: the first full ``./verify`` reported **803 pairs**
#: ``model_refused_admitted``, of which the largest block is ``AdCPUrl``'s 2,083-character
#: cap -- a narrowing ``docs/plan/rebuild-plan.md:504`` ACCEPTS in capitals ("**`AdCPUrl`
#: IS `HttpUrl`, AND ITS 2,083-CHARACTER CAP IS ACCEPTED**") and which therefore read as
#: 218 failures of a decision the project had already made.  A decision with no slot in
#: the record is indistinguishable from a defect, which is the whole reason this kind
#: exists.
#:
#: **IT IS NOT AN EXEMPTION AND IT IS NOT A RATCHET.**  A ``NARROWED`` declaration carries
#: the document, the pointer and the keyword, so the verifier can still check that the
#: narrowing is REAL -- a declaration about nothing is ``unproved``, exactly as for a
#: widening -- and a reader can still find the node and read it.  What it changes is only
#: that the verdict says "declared" instead of "failed".
#:
#: **AND ``fact`` MEANS THE OPPOSITE OF WHAT IT MEANS FOR A WIDENING, which has to be said
#: because the field's own docstring says the other thing.**  For a ``WIDENED`` declaration
#: ``fact`` is what the DOCUMENT states and the annotation dropped, so section 8 can look
#: for it in the document and find it.  A narrowing drops nothing: the annotation ADDS a
#: constraint the document does not state, so there is no document statement to quote and
#: ``fact`` is the constraint the ANNOTATION adds, in the keyword's own spelling --
#: ``{"maxLength": 2083}`` for ``AdCPUrl``'s cap.  Looking for THAT in the document and
#: failing to find it is what makes the declaration true rather than false.
#:
#: **AND READING 1 IS NOT WEAKENED BY IT.**  Reading 1 is that a class accepts exactly
#: what its document accepts; a narrowing BREAKS it, and declaring one does not mend it.
#: What a declaration does is make the break REVIEWABLE: it says which decision took it,
#: so an undeclared narrowing is a defect and a declared one is a choice somebody can
#: disagree with.  The two must never be counted together, which is why ``KINDS`` is a
#: tuple a reader iterates and never a total.
NARROWED = "NARROWED"

KINDS = (WIDENED, NARROWED, UNDERDETERMINED)

#: **The attribute the emitted artifact carries its declarations under**, named here for
#: the reason :class:`Approximation` is declared here: three writers spell it -- a class
#: body line, a root model's body line, the module-level line a root alias or enumeration
#: takes -- and one reader grades it, and a second spelling is how a declaration comes to
#: be written where nothing looks for it.  ``codegen/render.py`` writes under this name and
#: ``codegen/harness.py`` reads it, each by importing this.
APPROXIMATIONS = "__adcp_approximations__"


def _strict_validation() -> bool:
    """Is ``ADCP_STRICT_VALIDATION`` on -- in which case a Python ``None`` is refused too?

    **Read from ``adcp.types.base``'s own switch and never from a second environment
    read.**  That module is upstream's, kept as machinery, and it already resolves the
    flag once at import (:data:`adcp.types.base._EXTRA_POLICY`, whose docstring is where
    the accepted spellings are stated).  A second ``os.environ`` read here would be a
    second answer to "is this run strict", and the two would disagree the moment one of
    them was given a value the other does not accept.

    Imported on use rather than at module scope: ``adcp.types.base`` imports this module
    for its own bases, so a top-level import here is a cycle.
    """
    from adcp.types.base import _EXTRA_POLICY

    return _EXTRA_POLICY == "forbid"


class _TheDocumentAdmitsANull:
    """**THIS PROPERTY'S DOCUMENT STATES A ``null`` OF ITS OWN**, so a ``None`` here is a
    VALUE and not this SDK's spelling of absence.

    **THE ONE BIT OF THE ABSENCE RULE THAT IS GENUINELY PER-FIELD, which is why this marker
    survived the removal of its sibling.**  §2's dump row keys the omission on ``required``
    -- a fact every model already knows about its own fields -- but *"omission inherits the
    product default on create or leaves the stored dimension unchanged on update; null
    explicitly suppresses"* (``core/targeting-input.json``) is a fact about ONE PROPERTY's
    node, and nothing about the model states it.  So the omission moved to the model
    (:func:`adcp.types.base._the_absence_rule`) and this stayed on the field.

    **IT CARRIES NO ``exclude_if`` AND NO CORE SCHEMA -- it is INERT**, which is the whole
    difference from what stood here.  Its predecessor pair carried a Python callable
    pydantic-core invoked per field per dump: measured on
    ``get_media_buy_delivery_response.MediaBuyDeliveriesItemByPackageItem``, 134 fields of
    which 129 carried it, 15,000 dumps, **6.95 us against 3.69 us** for the native path at
    byte-identical output -- 1.88x for a rule the model could state once.  An inert marker
    is read when a predicate asks and never by the serialiser, so the 171 fields that carry
    this one cost nothing at dump time.

    ``_ThePinIsSupplied``'s shape and for its reason: a bare metadata object rides
    ``field.metadata``, where pydantic puts an annotation it has no meaning for, and
    :func:`omits_none` is the reader.  Not a ``FieldInfo``, which would merge into the field
    and leave nothing in ``metadata`` to find.
    """

    __slots__ = ()

    def __repr__(self) -> str:
        return "OmittedWhenNone"

    # ONE marker however a ``FieldInfo`` carrying it is copied: pydantic deep-copies a
    # field's metadata when a subclass redeclares the field, and ``base.inherit_field``
    # deep-copies the whole ``FieldInfo``.
    def __copy__(self) -> _TheDocumentAdmitsANull:
        return self

    def __deepcopy__(self, memo: dict[int, Any]) -> _TheDocumentAdmitsANull:
        return self

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _TheDocumentAdmitsANull)

    def __hash__(self) -> int:
        return hash(_TheDocumentAdmitsANull)


#: **AN OPTIONAL PROPERTY WHOSE DOCUMENT ADMITS AN EXPLICIT ``null``**, written beside the
#: generated ``Field(...)`` in the emitted annotation.  :class:`_TheDocumentAdmitsANull` is
#: the whole of what it states and why.
#:
#: A bare metadata object and not a ``FieldInfo``, which is what it became when
#: ``OmittedNotNull`` was removed: the exclusion it used to carry is now
#: :func:`adcp.types.base._the_absence_rule`'s, applied ONCE per model, so the only thing
#: left for the annotation to say is "this property's document states a ``null`` of its
#: own".  Ask :func:`omits_none` whether a field carries it, and :func:`pins_default`'s
#: note is the shape: the metadata item IS the marker, so ``isinstance`` answers the same
#: whether pydantic handed the field the object or a copy of it.
OmittedWhenNone: Final = _TheDocumentAdmitsANull()

#: The marker's own name, for the emitter that writes it into an annotation, read off the
#: declaration rather than typed -- :data:`PINNED_DEFAULT`'s reason.
OMITTED_WHEN_NONE = "OmittedWhenNone"


def omits_none(field: FieldInfo) -> bool:
    """Whether ``field``'s document ADMITS an explicit ``null`` -- it carries
    :data:`OmittedWhenNone`.

    ``True`` exactly where the property is optional and its document admits ``null``: the
    dump leaves a ``None`` off, because §2's dump row keys on ``required``, and validation
    accepts an explicit ``null``, because the document does.  So this is the predicate for
    "a ``None`` here is a value the document states, not this SDK's spelling of absence".

    **IT IS A DECLARATION AND NO LONGER AN EXCLUSION**, which is the whole of what the
    removal changed here.  The two markers once shared one ``exclude_if`` object and were
    told apart by a second metadata item, so a predicate that read the exclusion alone
    answered this wrongly for every null-admitting property in the tree
    (``adcp-client-python-hsht``; measured on ``core/targeting-input.json``, all 37
    properties).  With the exclusion gone from the field entirely there is one marker and
    one reading of it, so that collapse is no longer expressible.
    """
    return any(isinstance(item, _TheDocumentAdmitsANull) for item in field.metadata)


def omits_null(field: FieldInfo) -> bool:
    """Whether a ``None`` at ``field`` is this SDK's spelling of ABSENCE -- the property is
    optional and its document REFUSES ``null``.

    **DERIVED, AND NO LONGER CARRIED.**  This answered "does the field carry
    ``OmittedNotNull``" until that marker was removed, and the two inputs it needs are both
    still here: requiredness is pydantic's own (``is_required()``), and nullability is
    :func:`omits_none`'s single declaration.  So the predicate is unchanged in MEANING and
    the 7,720 annotations that used to state it are gone -- which is the point, because the
    marker was never the fact, it was a copy of one.

    **THE TWO REMAIN A PARTITION OF THE OPTIONAL FIELDS**, which is what the three callers
    read: :func:`adcp.types._runtime.supplied` asks whether a ``None`` here means absence,
    ``adcp.types.base.is_no_explicit_null`` asks whether the dump leaves one off, and
    ``adcp.types.base._restore_supplied_nulls`` asks the complement through
    :func:`omits_none`.  A REQUIRED field is in neither: it keeps its ``null`` through
    ``_the_absence_rule``, which is §2's one exception.

    **AND ``codegen.harness.the_marker_declares`` READS THIS AND NOT AN ANNOTATION**, which
    is why the removal does not cost the harness its declaration.  §2's *"``None`` is
    absence and ``null`` is a value"* is almost the whole of that column's widening, the
    rule is declared once by this predicate rather than once per position, and a derived
    answer declares it exactly as a carried one did.

    ``is_required()`` is a faithful reading of the DOCUMENT's own ``required`` over this
    tree, measured rather than assumed: ``python -m survey absence_rule --required`` grades
    published ``required`` against it over all 19,053 fields and reports 19,053 agreeing, so
    no property the document requires is called optional here.
    """
    return not field.is_required() and not omits_none(field)


class _ThePinIsSupplied:
    """**A REQUIRED property whose document PINS it to ONE value: the Python route supplies
    that value, and the JSON route still refuses the omission.**

**THE LAST MARKER THAT SPLITS THE ROUTES, and now the only one.**
    ``docs/plan/rebuild-plan.md`` §2's *"``None`` is absence and ``null`` is a value"* had a
    second marker for the optional non-nullable property, and that one is GONE: its wire
    rule is :func:`adcp.types.base._the_absence_rule`'s, stated once per model, and its
    refusal of a JSON ``null`` is ``strict_validate``'s.  This one stays per-field because
    the value it supplies is the NODE's and no model-wide rule names it.

    **The line, and it is the whole of the decision**
    (``verdicts/a-pinned-default-is-the-documents-own.md``).  A default on a generated
    field has been treated as one thing -- an INVENTED default, 867 pairs of them measured
    over upstream's tree at ``adcp-client-python-0z0u`` -- and that reading is right
    wherever the document admits SEVERAL values at the property: a default then picks one
    of them, this SDK rather than the document decides which, and a payload omitting the
    key is accepted as if it had said something it never said.  It is wrong wherever the
    document admits EXACTLY ONE.  ``core/assets/image-asset.json`` states
    ``required: ['asset_type', …]`` with ``properties.asset_type: {"const": "image"}``:
    there is no second value ``asset_type`` could carry, ``ImageAsset(url=…, width=300,
    height=250)`` cannot mean anything but ``asset_type="image"``, and requiring a caller
    to write it is asking them to repeat the document back to it.

    **So the test is the NODE's and never the property's NAME**, which is why the emitter
    decides this and nothing here re-derives it: ``status`` is pinned at 541 positions of
    the bundle and unpinned at many more -- ``SyncReportingReceiptsResponse.status``
    states ``const: 'completed'`` and ``GetProductsResponse.status`` states the
    seven-member ``TaskStatus``, in the same bundle.  A ``const`` and a one-member ``enum``
    are one question (``codegen.intersect.as_enum``, *"a ``const`` is a one-member
    vocabulary"*), and the walk has already answered it: both reach
    :attr:`codegen.ir.TypeRef.literals` as a 1-tuple and render as ``Literal[v]``.

    **THE FOUR ROUTES, which is what reading 1 is measured through:**

    * **JSON route** (``model_validate_json``): a DOCUMENT omitting a required property is
      refused, on the document's own ``required`` keyword.  Unchanged.
    * **Python route** (``Model(…)``, and ``model_validate`` on a mapping): the pinned
      value is supplied, because it is the only value the document admits and the caller
      cannot have meant another.
    * **``strict_validate``**: the document's screen (:func:`_refuse_at`), unchanged -- it
      refuses the omission before pydantic is reached.
    * **``model_json_schema()``**: publishes ``required`` as the document states it, with
      no ``default`` keyword, because the FIELD is still required.  That is also what keeps
      ``tests_emit/test_the_invented_default_set.py``'s ruling true of this tree: nothing
      here puts a ``default`` on a field the conjunction requires, so the gate that reads
      ``model_fields`` for one stays green over a pinned property as over any other.

    **WHY THIS MARKER CARRIES NO CORE SCHEMA, and it is measured rather than chosen.**  A
    missing key is visible to the MODEL and not to the field: pydantic-core's model-fields
    validator asks the field's own validator for a default, and ``default_value`` is
    implemented by ``with-default`` alone -- a ``json-or-python`` wrapper does not delegate
    it.  Probed on pydantic 2.13.5 / pydantic-core 2.46.5,
    ``json_or_python(json=<literal>, python=with_default(<literal>, 'image'))`` supplies
    the value on NEITHER route and both report ``Field required``.  So the supply is one
    ``model_validator(mode="before")`` on :class:`AdCPBaseModel`
    (:meth:`AdCPBaseModel._supply_the_pins_the_document_states`) and this is the per-field
    DECLARATION it reads -- the division between a marker in the annotation and the
    behaviour it names, which is the shape that let the absence rule move to the model
    while leaving its one per-field fact (:data:`OmittedWhenNone`) behind.

    **AND THE FILL MARKS THE FIELD AS SET, which is the half that closes a second row.**
    The validator writes the key into the payload, so ``__pydantic_fields_set__`` carries
    it and :func:`adcp.types._runtime.supplied` reports the property PRESENT -- which is
    what a ``ConditionalRequired`` over a pinned property asks.
    ``core/reporting-delivery-offering.json``'s ``allOf[1].then`` requires
    ``reporting_profile.canonicalization_contract_version`` and
    ``.canonicalization_media_type``, both ``const``, and a caller that omits the two the
    document leaves them no choice about no longer fails *"offering must satisfy the
    complete public contract"*.

    ``ADCP_STRICT_VALIDATION`` strikes this side too: under it the Python route answers as
    the JSON route does, and the suite that wants a caller's omission caught catches it.
    """

    __slots__ = ()

    def __repr__(self) -> str:
        return "PinnedDefault"

    # ONE marker however a ``FieldInfo`` carrying it is copied -- pydantic deep-copies a
    # field's metadata when a subclass redeclares the field.
    def __copy__(self) -> _ThePinIsSupplied:
        return self

    def __deepcopy__(self, memo: dict[int, Any]) -> _ThePinIsSupplied:
        return self

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _ThePinIsSupplied)

    def __hash__(self) -> int:
        return hash(_ThePinIsSupplied)


#: **The pinned-and-required property's marker**, written beside the generated
#: ``Field(...)`` in the emitted annotation.  :class:`_ThePinIsSupplied` is the whole of
#: what it states and why.
#:
#: A bare metadata object and not a ``FieldInfo``, which is now the shape BOTH surviving
#: markers take: there is no ``exclude_if`` left anywhere on an emitted field, so the
#: annotation states the pin, the dump of a required property is the document's own, and the
#: only thing left to say is "the Python route may supply this".  So it rides
#: ``field.metadata``, where pydantic puts an annotation it has no meaning for, and
#: :func:`pins_default` is the reader.
PinnedDefault: Final = _ThePinIsSupplied()

#: The marker's own name, for the emitter that writes it into an annotation --
#: :data:`OMITTED_WHEN_NONE`'s reason, and read off the declaration rather than typed, so
#: renaming the marker here renames nothing in ``codegen/``.
PINNED_DEFAULT = "PinnedDefault"


def pins_default(field: FieldInfo) -> bool:
    """Whether ``field`` carries :data:`PinnedDefault`.

    ``isinstance`` over the metadata, where :func:`omits_null` reads an ``exclude_if``:
    this marker has no field-level half to be merged into the ``FieldInfo``, so the
    metadata item IS the marker, and ``isinstance`` answers the same whether pydantic
    handed the field the object or a copy of it.
    """
    return any(isinstance(item, _ThePinIsSupplied) for item in field.metadata)


@functools.cache
def the_branch_status(cls: type[BaseModel]) -> Mapping[str, Any]:
    """``{"status": the task state this BRANCH is}``, derived from the branch's own shape.

    **THE OWNER'S RULE, 2026-12-15: "a branch defined by a discriminator should carry that
    field set to the value that defines the branch -- asset types, responses, all of that
    sort."**  :func:`the_pins` already does that wherever the document PINS the value, at
    820 ``(branch, field)`` pairs.  This covers the response branches where the document
    pins nothing and the value is still not the caller's to choose: ``status`` arrives from
    ``core/protocol-envelope.json``, which requires it and types it as the nine-value
    ``TaskStatus``, so ``CreateMediaBuySuccess(media_buy_id=…, packages=…, revision=1,
    confirmed_at=…)`` refused until the caller wrote ``status="completed"`` -- the only
    answer a synchronous success has.

    **DERIVED FROM THE BRANCH'S SHAPE AND NEVER FROM ITS NAME.**  Two facts decide it and
    both are the class's own:

    * ``errors`` is a required field of this branch -> ``failed``.  A branch that cannot be
      built without an error array is the failure branch, and the six that answer here are
      exactly the six the bundle titles ``*Errors``.
    * otherwise -> ``completed``.

    ``core/async-response-data.json``'s own root description is the normative sentence
    behind the division: *"For completed/failed statuses, use the main task response
    schema.  For rejected get_products outcomes and working/input-required/submitted
    statuses, use the status-specific schemas."*  So a branch of a MAIN task response
    carries ``completed`` or ``failed`` and never ``working`` or ``submitted``, and which of
    the two is the ``errors`` question above.

    **THE ANNOTATION IS THE SCREEN, and it is what keeps the rule off the six it would be
    wrong for.**  The field has to be typed as ``TaskStatus`` exactly.  Measured over the
    34 candidates, that one test excludes every case a shape-only reading got wrong:

        InFlight (x2)                       status is the TARGET union's type, because the
                                            branch is a bare ``$ref`` to a six-branch union
                                            and has no shape of its own
        GetProductsInFlight                 pins the five-member in-flight enum, so the node
                                            admits several and no default is owed
        ListedCreativeNamedFormatReference  ``status`` is ``CreativeStatus`` on a creative
        ListedCreativeCanonicalFormatKind   ITEM, not a task state at all
        VerifyBrandClaimsResultSuccess      likewise not the envelope's field

    A rule keyed on the property NAME would have written ``completed`` onto a creative's
    approval state and onto a response that is still working, which is the
    ``collapsed-disjunction`` defect and worse -- it would be wrong on the wire.

    **IT DOES NOT NARROW THE TYPE.**  The annotation stays ``TaskStatus``, so every value
    the document admits at the branch is still admitted; what changes is only that omitting
    it on the PYTHON route yields the branch's own state instead of ``Field required``.
    Narrowing the annotation to ``Literal['completed']`` would refuse a payload the branch's
    document accepts, which ``docs/plan/final-state.md`` reading 1 forbids outright.

    **AND A DOCUMENT-STATED PIN ALWAYS WINS.**  :func:`the_pins` is consulted first by the
    caller, so a branch whose document does pin ``status`` takes the document's value and
    never reaches here -- this answers only where the document is silent.
    """
    field = cls.model_fields.get("status")
    if field is None or not field.is_required():
        return {}
    #: Imported here and not at module scope: ``adcp.types.domains`` is the generated tree
    #: and ``_base`` is below it, so a module-scope import would invert the layering the
    #: facade's laziness rests on.
    from adcp.types.domains.enums.task_status import TaskStatus

    if field.annotation is not TaskStatus:
        return {}
    if the_pins(cls).get("status") is not None:
        return {}
    failed = "errors" in {
        name for name, one in cls.model_fields.items() if one.is_required()
    }
    return {"status": TaskStatus.failed if failed else TaskStatus.completed}


def the_pins(cls: type[BaseModel]) -> Mapping[str, Any]:
    """``{the document's property name: the one value it admits}`` for ``cls``'s pinned
    required properties, and ``{}`` for every class that has none.

    **The key is the WIRE spelling** (``field.alias or name``, ``codegen.emit.field_name``),
    because the payload this is folded into is keyed as the document keys it -- the same
    reading :func:`adcp.types._runtime.supplied` and
    :func:`codegen.harness.the_marker_declares` make of the same question.

    **The VALUE is read off the annotation and is not written twice.**  The emitter decides
    the pin and renders it into the ``Literal`` the field already carries, so a second
    spelling of it beside the marker could disagree with the first; ``get_args`` of a
    one-member ``Literal`` is that one value, whether it is a bare JSON value or a
    ``StrEnum`` member a conjunct narrowed the vocabulary to.  A field carrying the marker
    whose annotation is NOT a one-member ``Literal`` is a defect of the run that wrote it
    and raises here, because the marker and the annotation are one decision.

    Cached on the CLASS and not computed per validation: the walk is over every field of
    the class and the answer cannot change once the class exists.  Read lazily rather than
    at ``__pydantic_init_subclass__``, so a module that edits ``model_fields`` after the
    class is built (``adcp.types.aliases``, and §1694's deferred rebuild) is read as it
    stands at the first validation rather than as it stood at class creation.
    """
    held = _PINS.get(cls)
    if held is None:
        held = {
            (field.alias or name): get_args(field.annotation)[0]
            for name, field in cls.model_fields.items()
            if pins_default(field)
        }
        _PINS[cls] = held
    return held


#: :func:`the_pins`' cache, keyed by class.  A plain dict, because a generated class lives
#: as long as the module that declares it and a weak key would buy nothing.
_PINS: dict[type[BaseModel], Mapping[str, Any]] = {}


def _record_root(module: str | None) -> str | None:
    """**The tree ``module`` was LOADED FROM**, which is the tree its records live in.

    ``None`` for a caller that names no module, and for a module that is not inside
    :data:`PACKAGE` at all -- a hand-written class naming a document has no tree of its
    own, and this package's own records are then the only answer there is.

    **WHY A CLASS'S RECORD IS NOT READ OFF THE INSTALLED PACKAGE**
    (``adcp-client-python-ir3l``).  :func:`_document` used to resolve every record through
    ``resources.files(PACKAGE)``, which answers from wherever the package's ``__init__``
    was loaded and NOT from the directories its ``__path__`` currently names.  A run that
    writes a tree binds it in front (``codegen/__main__.py`` prepends it to
    ``_schemas.__path__``) and imports the modules it just wrote -- so the class came from
    the new tree and its record came from the committed one.  Measured while grading
    bundle 3.3: of 1,806 pairs, 107 raised ``FileNotFoundError`` because a 3.3-only
    document has no record in the committed tree and 28 raised ``KeyError``/``IndexError``
    at a pointer that is not 3.3's.  **And the shared case was worse than either: a
    document present in BOTH trees was served the 3.2 text with no error at all**, so a
    class emitted from 3.3 carried a ``__adcp_schema__`` naming a 3.3 document and
    validated payloads against the installed 3.2 record -- a consumer getting a verdict
    from the wrong version of the protocol with nothing to tell it so.
    ``docs/plan/final-state.md`` reading 1 is the rule it breaks: "BOTH CHECKS ARE A
    FUNCTION OF (class, document) AND OF NOTHING ELSE."

    **The module's own file is the answer and ``__path__`` ORDER is not.**  Taking the
    first ``__path__`` entry that happens to hold a record would be right whenever the
    graded modules all come from the front of the path and silently wrong the moment one
    does not -- which is the same accident in a new place.  A module was loaded from
    exactly one of those directories, that directory is the tree it was emitted into, and
    its record is there or it is nowhere: :func:`_document` raises rather than reaching
    into the next root.
    """
    if module is None:
        return None
    where = getattr(sys.modules.get(module), "__file__", None)
    if where is None:
        return None
    held = Path(where).resolve()
    for root in getattr(importlib.import_module(PACKAGE), "__path__", ()):
        candidate = Path(root).resolve()
        if held == candidate or held.is_relative_to(candidate):
            return str(candidate)
    return None


@functools.cache
def _document(document: str, root: str | None = None) -> dict:
    """One document, read from the tree ``root`` names -- or from the package -- and held.

    Per DOCUMENT, which is the fix the previous whole-table cache's own docstring
    named: that one parsed every row to validate against one of them, so its
    cost grew with the size of the population rather than with the number of
    documents a process actually validates against.  This one is bounded by the
    number of distinct documents the caller touches, and a process that
    validates against one reads one.  ``root`` joins the key because two trees carry two
    answers for one name, which is the whole of :func:`_record_root`.

    **AN ABSENT RECORD IS AN ERROR AND NEVER A FALLBACK.**  Where a ``root`` is named, the
    record is read from that tree alone: a document the tree does not carry raises here,
    naming the tree, rather than resolving against whatever other root is installed.  The
    fallback is the defect -- see :func:`_record_root` for what it was measured to cost --
    and "the next root happened to have a file of that name" is not a weaker version of
    the right answer, it is a different document.
    """
    if root is not None:
        path = Path(root).joinpath(*document.split("/"))
        if not path.is_file():
            raise FileNotFoundError(
                f"{document} has no record in {root}, which is the tree the asking "
                f"module was loaded from; a record is never served from another tree"
            )
        return json.loads(path.read_text())
    resource = resources.files(PACKAGE)
    for part in document.split("/"):
        resource = resource.joinpath(part)
    return json.loads(resource.read_text())


#: The pointer segments through which a subschema applies to the SAME INSTANCE its
#: parent does, so an assertion the parent makes about that instance binds the child
#: too.  ``allOf``/``anyOf``/``oneOf`` hold a LIST, so the hop spans two segments.
#:
#: ``if`` and ``not`` are excluded ON PURPOSE, and the exclusion is where this rule's
#: correctness lives: both apply at the same instance location, but a ``type`` under
#: ``if`` is a CONDITION the instance may fail without the document refusing it, and a
#: ``type`` under ``not`` is a type the instance must NOT have.  Neither asserts what
#: the instance IS.
#:
#: Declared here, in the package, rather than in ``codegen``: the emitter decides
#: whether a node can become a class from exactly this rule and the runtime decides
#: what that class's schema is, so two spellings would be a lowering admitting a node
#: the runtime does not constrain -- a model narrower than the schema it names, which
#: is the defect :func:`applied_schema` exists to prevent.  ``codegen.bundle`` reads
#: this function; it does not restate the rule.
SAME_INSTANCE_LIST = ("allOf", "anyOf", "oneOf")
SAME_INSTANCE_ONE = ("then", "else")

#: THE SECTION A CARRIED DOCUMENT STORES A REPEATED SUBTREE UNDER, and the entry name it
#: stores it as.
#:
#: ``docs/plan/architecture.md``, "THE RECORD'S TEXT IS A DAG; ITS POINTERS ARE NOT": "The
#: record stores each distinct subtree once under its own ``definitions`` with a local
#: reference at each occurrence.  **Every pointer any reader SPELLS keeps the spelling it
#: has today.**  The hoisting is a storage representation and the readers dereference
#: through it; it is not a renaming."
#:
#: **It is declared HERE, in the artifact's own vocabulary, for :class:`SchemaRef`'s
#: reason.**  The package carries the document, so the package is what has to read its
#: storage; ``codegen.bundle`` WRITES it and imports these two names rather than spelling
#: them a second time.  Two spellings of the storage section is how a writer and a reader
#: come to disagree about which pointers resolve.
#:
#: **No document of the bundle names an entry under this prefix**, which is what keeps the
#: predicate below exact rather than approximate: ``codegen.bundle.stored`` refuses to
#: write a record whose own section already holds one, so a reference matching it is one
#: the storage wrote.
STORE_SECTION = "definitions"
STORE_PREFIX = "Shared"

#: The reference a stored subtree is named by, and the one place its SPELLING is written.
_STORE_REF = re.compile(rf"^#/{STORE_SECTION}/({STORE_PREFIX}\d+)$")


def store_entry(index: int) -> str:
    """The entry name the ``index``-th stored subtree is held under."""
    return f"{STORE_PREFIX}{index}"


def store_ref(entry: str) -> str:
    """The local reference naming the stored subtree held under ``entry``."""
    return f"#/{STORE_SECTION}/{entry}"


def is_a_store_entry(key: str) -> bool:
    """Whether ``key`` names a section entry the STORAGE wrote rather than the document.

    One predicate, read off the one spelling, for the two readers that have to agree
    about which entries are the storage's: ``bundle.stored`` refuses to write one a
    document already holds, and ``bundle.expanded`` drops exactly these when it puts the
    storage back.
    """
    return _STORE_REF.match(store_ref(key)) is not None


def through_the_store(node: Any, root: Any) -> Any:
    """``node`` with a STORAGE reference followed, or ``node`` itself.

    **The one dereference of the record's own storage, and it is TRANSPARENT.**  The
    architecture section above makes the hoisting invisible to every pointer a reader
    spells, so a pointer that named a node of the inlined text must name the same node of
    the stored text -- and between the two sits exactly this hop.  It carries nothing and
    answers nothing: a ``definitions/Shared<N>`` segment is not an instance-bearing hop,
    so :func:`applied_schema` neither resets the ``type`` it is carrying nor drops a
    sibling conjunct across it, which is what the section requires of it.

    **A DOCUMENT'S OWN local reference is left exactly as written**, which is the whole
    reason the predicate is this narrow.  ``bundle.record`` leaves one in and 1,158 of them
    carry a ``description`` beside the ``$ref``; following those would change what
    :func:`schema_at` hands a grader at every one of them, for a storage decision that
    touches none.  So the hop is taken only for a node whose ONE key is a ``$ref`` naming
    a storage entry, which is the only node the hoisting writes.

    One hop suffices and the loop is bounded for the reason it suffices: a stored subtree
    is never itself a bare reference (``bundle.stored`` stores no node that already is
    one), so a storage reference resolves to a node that is not another.  The bound is
    written anyway, and raises, because a cycle here is a defect of the writer and the
    alternative to raising is a hang.
    """
    for _ in range(_STORE_HOPS):
        if not isinstance(node, dict) or len(node) != 1:
            return node
        uri = node.get("$ref")
        if not isinstance(uri, str) or (named := _STORE_REF.match(uri)) is None:
            return node
        section = root.get(STORE_SECTION) if isinstance(root, dict) else None
        if not isinstance(section, dict) or named[1] not in section:
            return node
        node = section[named[1]]
    raise LookupError(
        f"{node} is reached through more than {_STORE_HOPS} storage references, so the "
        "record's own store holds a reference cycle"
    )


#: How many storage hops one dereference takes before it is a defect.  One is enough; see
#: :func:`through_the_store`.
_STORE_HOPS = 4


def store_expanded(node: Any, root: Any) -> Any:
    """``node`` with the record's own storage PUT BACK, one shared object per entry.

    **THE ONE SEAM A READER OF A NODE DEREFERENCES THROUGH**, which is the architecture
    section's own sentence: "The hoisting is a storage representation and the readers
    dereference through it; it is not a renaming."  :func:`schema_at` is where it is
    applied, so every reader that asks the package for the schema a class names gets the
    text the record stated before the storage existed -- the same content, and the same
    sharing.

    **Applied at the ACCESSOR and not at the validator**, and the difference is the SDK's
    own cost: :func:`_refuse_at` hands ``jsonschema`` the node and the DOCUMENT, and
    ``jsonschema`` resolves a reference lazily at the instance path that reaches it, so
    ``strict_validate`` pays nothing for the storage and never expands it.  A reader that
    WALKS the node -- the harness's own descents, a payload generator that inlines before
    it draws -- needs the text, and that is what this is for.

    **One expansion per entry, placed at every occurrence**, which is :func:`record`'s own
    rule in ``codegen.bundle``: ``json.dumps`` writes a shared object out once per
    occurrence and ``copy.deepcopy`` copies it once, so the text and the copy are the ones
    a fresh expansion per occurrence would produce, at the cost of one.

    **IT WALKS EVERY VALUE AND NOT ONLY THE SCHEMA POSITIONS**, because this module
    carries no descent table and must not grow a second one -- ``codegen.keywords`` is the
    one declaration of which keys hold a subschema and the package does not ship it.  What
    makes that sound is the predicate rather than the walk: :func:`through_the_store` takes
    a hop only for a mapping whose ONE key is a ``$ref`` naming an entry that EXISTS in
    this root's section, so instance data under an ``enum``, a ``const`` or an
    ``examples`` would have to spell the storage's own reference exactly to be touched.
    That it is untouched is not argued but measured, in both directions, by
    ``tests/test_fragment_ref.py::test_the_storage_states_what_the_inlined_record_states``:
    a data value this put back would survive neither round trip, because
    ``codegen.bundle.stored`` writes at a schema position only.

    **The entries are DROPPED from the section they were added to.**  After the expansion
    nothing references them, and leaving them would double the root's own text -- once in
    the copy a generator takes and once in the key its canonicalisation is memoised under.
    A document that STATED an empty section and also had a subtree stored comes back with
    no section rather than an empty one; draft-07 gives a section no assertion behaviour,
    so the two state the same thing, and 0 documents of the 3.2 bundle state an empty one.
    """
    done: dict[int, Any] = {}

    def put_back(one: Any) -> Any:
        one = through_the_store(one, root)
        if isinstance(one, dict):
            held = done.get(id(one))
            if held is not None:
                return held
            out = {key: put_back(value) for key, value in one.items()}
            section = out.get(STORE_SECTION)
            if isinstance(section, dict):
                kept = {k: v for k, v in section.items() if not is_a_store_entry(k)}
                if kept:
                    out[STORE_SECTION] = kept
                else:
                    out.pop(STORE_SECTION)
            done[id(one)] = out
            return out
        if isinstance(one, list):
            held = done.get(id(one))
            if held is not None:
                return held
            out_list = [put_back(value) for value in one]
            done[id(one)] = out_list
            return out_list
        return one

    return put_back(node)

#: The keywords an enclosing node states ABOUT THE SAME INSTANCE beside its ``type``
#: word, conjoined into the node below it by :func:`_conjunction`.
#:
#: **These four and no others, because §5's union row compiles exactly these onto a
#: union base** -- "every keyword beside the combinator compiles onto the base, and
#: every branch inherits it.  Draft-07 applies a root's ``properties``, ``required``,
#: ``additionalProperties``, ``allOf`` and rule keywords to the same instance a branch
#: describes" -- and §8 grades a branch class "against its branch node read under the
#: root's siblings".  ``allOf`` is not in this tuple because it is already a conjunct
#: LIST and is spliced rather than wrapped; the three here are the node's own
#: assertions and become ONE conjunct.
#:
#: A rule keyword (``not``, ``dependencies``, ``minProperties``, ``if``/``then``) is not
#: here, and it is not excluded either: :data:`SAME_INSTANCE_RULES` carries it, and the
#: sentence that used to end this comment is why.  It read "§5 compiles it to a RULE, which
#: renders nothing in a model's JSON schema, so there is nothing at the branch's pointer
#: for a reader to find, and conjoining it would state a fact the model cannot carry.  The
#: rule itself reaches every branch the way the fields do -- it is written on the base and
#: inherited -- which is class inheritance and needs no reading here."  **The last clause
#: is the refutation of the first**: a fact the branch class ENFORCES by inheritance is a
#: fact the comparand owes, whatever the model's JSON schema renders, and leaving it out
#: made the class mean base ∧ branch while declaring branch (``adcp-client-python-0ejo``).
#: So the three below are the facts, that tuple is the rules, and the split is now about
#: which HOP conjoins which rather than about which keyword is sayable.
SAME_INSTANCE_FACTS = ("properties", "required", "additionalProperties")

#: **The keywords an enclosing node states about the SAME INSTANCE that §5 compiles to a
#: RULE on a union BASE, conjoined into a BRANCH node by :func:`_conjunction`.**
#:
#: :data:`SAME_INSTANCE_FACTS` said they were excluded, and the sentence it gave was
#: "there is nothing at the branch's pointer for a reader to find, and conjoining it would
#: state a fact the model cannot carry".  **That is right about the DUMP and wrong about
#: what the class ENFORCES**, which is ``adcp-client-python-0ejo``: a branch class
#: SUBCLASSES the union base, so it inherits the base's ``_adcp_rules`` by plain Python
#: inheritance and REFUSES every payload the base's conditional refuses -- while its
#: ``__adcp_schema__`` named the bare branch fragment, which says nothing about those
#: keys.  What the class enforced was base ∧ branch; what it declared was branch; and no
#: pointer in the document named what the class actually meant.  Measured, that cost one
#: false ``accepts=fail:model_refused_valid`` at
#: ``trusted-match/provider-registration.json#/anyOf/1``, where the document's own
#: fragment ADMITS ``{"endpoint": …, "identity_match": true, "provider_id": "0"}`` and the
#: class refuses it on the ROOT's ``if``/``then``.
#:
#: Carried by the sentence the rule's own exclusion already rested on, read the other way:
#: the rule reaches every branch "the way the fields do -- it is written on the base and
#: inherited", and the fields are conjoined.  So is the rule.
#:
#: **AT A BRANCH HOP AND NOWHERE ELSE**, because inheritance is what makes the conjunction
#: true and only a branch class inherits: a ``then``, an ``else`` or a ``not`` node is not
#: a class that subclasses the node stating it, and an ``allOf`` conjunct is composed INTO
#: the enclosing class rather than under it (the enclosing node's own ``if`` is then that
#: one class's own rule, at its own pointer, and conjoining it into one of its conjuncts
#: would state it twice).
#:
#: **AND THE BASE'S UNION KEYWORD IS NEVER IN THE CONJUNCT, BY CONSTRUCTION.**  The
#: conjunct :func:`_conjunction` builds is ASSEMBLED from this tuple and
#: :data:`SAME_INSTANCE_FACTS` -- never ``{**node}`` with a key deleted -- so neither
#: ``oneOf`` nor ``anyOf`` can enter it, and nor can ``$schema``, ``title``,
#: ``definitions`` or an ``x-`` key.  That matters and not only for tidiness: a conjunct
#: still carrying the base's ``oneOf`` would demand the payload satisfy a branch TWICE,
#: and under ``oneOf`` -- exactly one -- a payload that happens to match a second branch
#: as well would then be REFUSED by the conjunction although the branch admits it.  The
#: branch conjunct IS the answer to which arm, so re-asking the question is what the
#: assembly cannot spell.
#:
#: Measured over the 733 branch pairs of this tree, which keys a base states beside its
#: combinator that nothing already conjoins: ``not`` at 25 pairs, ``dependencies`` at 5,
#: ``if``/``then`` at 2.  ``type`` is carried by ``enclosing``, ``allOf`` is spliced as a
#: conjunct list, the three of :data:`SAME_INSTANCE_FACTS` are conjoined already, and
#: every other key in that census is an annotation, a definitions section or an ``x-``
#: extension.  ``else`` and the two property counts are declared here because the keyword
#: table makes them rules at a ROOT and a later bundle may state one; a key the base does
#: not state contributes nothing.
SAME_INSTANCE_RULES = (
    "if",
    "then",
    "else",
    "not",
    "dependencies",
    "minProperties",
    "maxProperties",
)

#: What a node says to a READER rather than about an instance, dropped from an
#: enclosing node's conjunct before :func:`_conjunction` splices it into a node below.
#:
#: **§6's description-authority rule answers an annotation AT THE POINTER THAT STATES
#: IT**, and the enclosing node is that pointer: a root composing
#: ``core/version-envelope.json`` states its own ``description`` beside the conjunct,
#: so the root's wins at the root -- which is what both halves already do, the
#: verifier by starting from the node and the emitter by
#: ``lower.composition.lower_composition``'s ``inherited_description``.  Spliced into a BRANCH
#: with its annotations intact, the conjunct's description arrives at a pointer the
#: root has already answered it at, and a branch class that is silent -- as a subclass
#: with no docstring of its own is -- reads as dropping a fact 14 pairs over 7
#: documents reported, every one the envelope's own root description.
#:
#: The keys are the two §6's rule is about.  A CONSTRAINING key is never dropped, which
#: is the whole point of the splice; ``title`` rides with ``description`` because §6
#: gives the pair one row and §8 compares neither a title nor anything derived from one.
_ANNOTATES_THE_POINTER_THAT_STATES_IT = ("title", "description")

#: The keywords draft-07 asserts about an OBJECT and IGNORES for every other instance,
#: so a subschema stating nothing else admits every non-object vacuously.
#:
#: Read by :func:`entailed_types`' second clause, and it is read as a CEILING on a
#: branch's whole key set rather than as a list of keys to look for: a branch stating
#: one key outside it -- an ``allOf``, an ``if``, a ``not`` -- may refuse a non-object,
#: and then the vacuity the clause reasons from does not hold.
#:
#: **Four keys and not seven, which makes the clause fire LESS often and never
#: wrongly.** ``minProperties``, ``patternProperties`` and ``dependencies`` are also
#: ignored for a non-object and are deliberately absent: a branch carrying one is
#: screened out, the entailment does not fire, and the node is read exactly as it is
#: read today.  Measured over the 1,054 portable documents, no site turns on them --
#: the three ``oneOf`` nodes the clause fires at state these four keys and nothing
#: else, and admitting ``title``/``description`` beside them adds no site at all.
#:
#: It equals ``codegen.keywords.BRANCH["object"]`` today and is NOT that table: BRANCH
#: answers which keyword a ``type`` word carries on one arm of a type LIST, for a cut
#: and its inverse fold, and omits the other three because no row of the cut decides
#: them.  This answers which keyword says nothing about a non-object.  Same four keys,
#: two readings, and the direction each one is conservative in is different -- so it is
#: declared here, where the rule it serves is, rather than imported into the package
#: from the compiler that may not be installed beside it.
IGNORED_BY_A_NON_OBJECT = frozenset(
    {"properties", "required", "additionalProperties", "propertyNames"}
)


def _as_a_member(word: Any) -> Any:
    """A ``type`` value as a SET MEMBER: draft-07's LIST form becomes a tuple.

    draft-07's ``type`` is a word or a list of them, and both are assertions about the
    same instance -- so :func:`entailed_types` answers about both, and a set is what it
    answers with, which a list cannot be a member of.  The tuple keeps the document's
    own order, so two spellings of one list are two members and neither is read as the
    other.
    """
    return tuple(word) if isinstance(word, list) else word


#: What ``root`` says when there is no stored document behind a node, which is what every
#: reader holding a bare schema has.  :func:`through_the_store` answers ``node`` itself for
#: it, so a caller grading a literal or a RAW document passes nothing and reads what it
#: always read; a caller walking a RECORD passes the record, because that is where the
#: storage lives.  Written as a name so the three statement readers below say the same
#: thing in their signatures.
NO_STORE: Any = None


def entails_type(node: Mapping[str, Any], value: Any, root: Any = NO_STORE) -> bool:
    """Does this node's COMBINATOR force exactly ``value`` on its own instance?

    :func:`entailed_types` asked of one candidate, for the reader that holds a ``type``
    value and not a word: ``codegen.harness`` is handed whatever the MODEL renders,
    which draft-07 lets be a list, and a list is no set member.  So the one
    normalisation is applied to both sides here rather than at the call, which is what
    keeps the two readers of the derivation from disagreeing about the list form.
    """
    return _as_a_member(value) in entailed_types(node, root)


def entailed_types(node: Mapping[str, Any], root: Any = NO_STORE) -> frozenset[Any]:
    """The ``type`` words a node's COMBINATORS force on the instance it describes.

    draft-07 holds a ``oneOf``/``anyOf`` against the same instance the node describes,
    so a node stating no ``type`` of its own can still admit instances of one type
    only -- and then the word is the document's statement about that instance, as much
    as a stated one is.  Two clauses, and each is a property of the branch list:

    * **every branch states the SAME word.**  An instance must satisfy a branch, and
      every branch demands that type, so no other type is admitted.
    * **a ``oneOf`` of two or more branches that each admit every non-object
      vacuously** -- every key inside :data:`IGNORED_BY_A_NON_OBJECT` -- admits no
      non-object at all.  A non-object satisfies ALL of them, ``oneOf`` demands
      exactly one, so ``oneOf`` refuses it; an object may satisfy exactly one and is
      admitted.  **This clause is ``oneOf``'s and not a combinator's**: under
      ``anyOf`` the same branch list admits every non-object, because satisfying all
      is satisfying at least one.  Stated as a property of the branch list rather than
      of exclusivity it would be a NARROWING at an ``anyOf``.  A branch with no key at
      all is excluded for the same reason read the other way: the empty schema admits
      the objects too, so every instance satisfies every branch and the node admits
      nothing -- a shape this says nothing about rather than one it calls ``object``.

    A :class:`frozenset` and not one word, because the two combinators are independent
    assertions and a node may state both; the clauses themselves cannot collide, since
    the second requires a branch list that states no ``type`` word.

    The members are ``type`` VALUES read through :func:`_as_a_member`, so draft-07's
    list form is a tuple here -- a branch list whose every member states
    ``["string", "null"]`` forces that list, which no single word expresses, and
    :func:`entails_type` is the reader that normalises the other side.
    :func:`applied_schema` takes an answer only where it is one ``str``, because what it
    does with one is conjoin ``type: <word>`` into the node below and a list admits more
    than one type -- the same reading its own clause already gives a STATED list.

    **Declared in the package, beside :data:`SAME_INSTANCE_LIST`, for that data's own
    reason**: the emitter decides whether a node can become a class from this answer,
    the runtime decides what that class's schema is from :func:`applied_schema`, and
    the verifier decides whether a model's ``type`` word is one its document states.
    Three readers, one derivation.  A second spelling in any of them is a model
    narrower than the schema it names, or the same disagreement showing up as the
    verifier reporting a fact the emitter read off the document.
    """
    out: set[Any] = set()
    for combinator in SAME_INSTANCE_LIST[1:]:  # anyOf, oneOf -- not the conjunct list
        branches = node.get(combinator)
        if not isinstance(branches, list) or not branches:
            continue
        if not all(isinstance(b, dict) for b in branches):
            continue
        # Each branch READ THROUGH THE RECORD'S OWN STORAGE, because both clauses below
        # read the branch's keys: a branch stored once and referenced here states its
        # ``type`` at the entry, and read as the reference it is a branch stating no word
        # -- so the entailment the document makes would go unseen and the clause would
        # answer about a node the document does not have.
        branches = [through_the_store(b, root) for b in branches]
        stated = {_as_a_member(b.get("type")) for b in branches}
        if len(stated) == 1 and (word := next(iter(stated))) is not None:
            out.add(word)
        elif (
            combinator == "oneOf"
            and len(branches) >= 2
            and all(b and set(b) <= IGNORED_BY_A_NON_OBJECT for b in branches)
        ):
            out.add("object")
    return frozenset(out)


def _conjunction(node: dict, through: str, root: Any = NO_STORE) -> list:
    """What ``node`` asserts about the same instance, as draft-07's own conjunct list.

    **A conjunction is spelled the way draft-07 spells one -- an ``allOf`` member --
    and not merged keyword by keyword.**  Merging needs a rule per keyword (which
    ``properties`` map wins a shared key, which ``required`` list, what a second
    ``additionalProperties`` means) and every one of those rules would be a second copy
    of §2's intersection, living in the runtime where no cell can reach it.  As a
    conjunct the statement is exact: ``jsonschema`` applies it as draft-07 does, and
    §8's reading already folds a document's conjuncts into the node
    (``codegen.harness._composed``), which is the same reading the model's own
    inheritance makes.

    ``through`` is the keyword the walk is descending BY, and it is why an ``allOf``
    is not conjoined into one of its own members: at an ``allOf`` hop the list the
    walk is entering is this node's own, and splicing it in would state every
    sibling conjunct at a pointer inside one of them.  The two union keywords are
    never spliced at all -- a branch is satisfied by SOME instance, so the other
    branches assert nothing about this one -- which is why only ``allOf`` is read
    here.

    ``properties: {}`` and ``required: []`` are left out, because §4 says a root
    ``properties: {}`` beside a union "declares no field and contributes nothing" and
    §5's ``required`` row says ``required: []`` compiles to nothing.  A node asserting
    none of the four contributes no conjunct at all, which is what keeps the node
    returned UNCHANGED at the 7,987 pointers that reach nothing.
    """
    own: dict = {}
    #: **At a BRANCH hop the rule keywords join the three facts**
    #: (:data:`SAME_INSTANCE_RULES`), because a branch class SUBCLASSES the base and
    #: therefore enforces the base's rules as well as its fields -- so the conjunction the
    #: class means is base ∧ branch and the comparand has to be it
    #: (``adcp-client-python-0ejo``).  ``then``/``else``/``not``/``allOf`` hops take the
    #: three alone, for the reason :data:`SAME_INSTANCE_RULES` gives: nothing there
    #: inherits.
    assembling = (
        (*SAME_INSTANCE_FACTS, *SAME_INSTANCE_RULES)
        if through in ("anyOf", "oneOf")
        else SAME_INSTANCE_FACTS
    )
    for keyword in assembling:
        if keyword not in node:
            continue
        if keyword in ("properties", "required") and not node[keyword]:
            continue
        own[keyword] = node[keyword]
    # The node's OWN statement first and its conjuncts after, which is the order the
    # node itself is read in: ``harness._composed`` starts from the node and folds each
    # conjunct into it, so a fact the node states wins a gap-fill over a conjunct's.
    # Reproducing that order here is what keeps one reading of the enclosing node at the
    # enclosing pointer and at a pointer below it.
    out: list = [own] if own else []
    if through != "allOf" and isinstance(node.get("allOf"), list):
        # Each conjunct READ THROUGH THE RECORD'S OWN STORAGE: the strip below reads the
        # conjunct's keys, and a conjunct stored once and referenced here has one key that
        # is not a statement at all, so the conjunction would carry a reference where the
        # document states facts.
        out.extend(
            {k: v for k, v in c.items() if k not in _ANNOTATES_THE_POINTER_THAT_STATES_IT}
            for c in (through_the_store(c, root) for c in node["allOf"])
            if isinstance(c, dict)
        )
    return out


def _cut_to_its_own_word(node: dict) -> dict:
    """A node whose ``type`` is a LIST, read at the one word a CLASS describes.

    **§8's DUAL of the union-branch pairing rule** (added 2026-10-26): "A class cut out
    of a type list is paired with its node read at ITS OWN TYPE WORD, not at the whole
    list.  The union-branch rule adds the root's siblings because the branch describes
    the same instance the root does; this one subtracts the list's other words for the
    mirror reason -- the class describes one member of the union and the other members
    are carried by the field holding it, not by this class."

    The word is ``object``, and it is DERIVED rather than chosen: a type list lowers to
    one arm per word and ``object`` is the only word an arm can be a CLASS at -- a
    scalar arm is an annotation, an array arm is a ``list[X]``, a ``null`` arm is
    ``None`` -- so the node that declares ``properties`` is the one whose object arm is
    declared, at the node's own pointer, and that arm is what this schema is read for.
    The gate is ``properties``, because that is what §4's ``type`` row makes an object
    node a class by; a type list that declares none has no class cut out of it and is
    handed back untouched (61 of the 62 type-list nodes of this bundle).

    ``core/delivery-metrics.json#/properties/quartile_data`` is the one site and the
    measured case §8 records: it states ``type: ["object", "null"]``, the field renders
    ``DeliveryMetricsQuartileData | None``, the ROOT pair passes because
    ``harness._normalize`` folds the model's ``anyOf`` back into the document's own
    list, and the nested class reported ``differs /type`` -- ``object`` against
    ``["object", "null"]`` -- for a fact the parent already carries and the verifier
    already graded.  The model is faithful at both pointers; only the pairing was wrong.

    It subtracts WORDS and nothing else.  A keyword only another word can carry is that
    arm's and reaches no class either way (``codegen.schema.parse.BRANCH``), and a keyword
    the object word carries is this class's, so there is nothing else to take away.
    """
    if not isinstance(node.get("type"), list) or not node.get("properties"):
        return node
    return {**node, "type": "object"}


def _descended(statements: list, key: str, root: Any = NO_STORE) -> list:
    """Every statement in ``statements``, read at ``key``.

    One hop of a pointer, applied to the statements held against the instance the hop
    is leaving.  draft-07 holds a conjunct and the node it composes against one
    instance, so a hop to a different instance -- a ``properties`` key, an ``items``,
    a mapping value -- moves both: ``allOf/0/properties/x`` and ``properties/x``
    constrain one value.  A statement that says nothing at this key drops out, which is
    what makes this total rather than partial.

    It is deliberately blind to whether ``key`` names a KEYWORD or a property NAME,
    because the walk it mirrors is: a pointer alternates ``properties`` with a property
    name and both are a dict lookup, so one operation answers the whole descent and no
    reading of the pointer's segments is needed (``docs/plan/architecture.md`` §3, "a
    node's position is never recovered from a pointer string").
    """
    # The value at ``key`` is READ THROUGH THE RECORD'S OWN STORAGE before it is tested
    # for being a statement at all: a statement whose value at this key is stored once and
    # referenced here would be carried as the reference and then DROP OUT at the next hop,
    # where the reference holds no key -- so a conjunct the document states about an
    # instance two hops down would silently stop being conjoined.
    return [
        descended
        for s in statements
        if isinstance(s, dict)
        and isinstance(descended := through_the_store(s.get(key), root), dict)
    ]


def applied_schema(root: dict, pointer: str) -> dict:
    """The node at ``pointer``, carrying the ``type`` the document applies to it.

    A node is not validated in isolation.  draft-07 applies a root's assertions and
    its combinator branch's to the SAME instance, so in
    ``{"type": "object", "oneOf": [{"properties": {...}}]}`` every instance that
    reaches ``/oneOf/0`` is already an object and the branch restates nothing.  Read
    as the bare node that branch admits a string, which is a schema no class can be
    paired with: the class refuses the string and is narrower than the schema it
    names.  Measured on ``core/activation-key.json``: the two branch pairs reported
    ``accepts:model_refused_valid`` and ``model_adds_a_fact`` at ``/type`` with the
    bare node, and pass with this.

    **``type`` WAS the one fact conjoined, and the KNOWN CEILING this paragraph named
    is now closed** (``docs/plan/architecture.md`` §13 item 3, settled by the design
    owner).  It read: "a row whose root asserts more than a type about the same
    instance needs this extended", and ``lower.union.ROOT_CONJUNCTS`` was what kept
    the population at zero -- a union root carrying ``properties``, ``required``,
    ``additionalProperties`` or ``allOf`` refused, so ``type`` was the only assertion
    such a root could make.  §14 step 9 emitted those 61 documents, so the four
    keywords have arrived -- the READING is that no document of the portable population
    refuses, which ``python -m codegen``'s own report prints -- and §8's pairing rule is
    what they are graded by: "a branch class
    of a root union is paired with its branch node read UNDER THE ROOT'S SIBLINGS:
    draft-07 applies every keyword beside the combinator to the same instance the
    branch describes, so a field the branch inherits from the base is a fact its node
    states and not one it added."

    So the conjunction is :data:`SAME_INSTANCE_FACTS` plus the enclosing node's own
    ``allOf``, spliced into the node's conjunct list by :func:`_conjunction`, and
    ``type`` keeps the spelling it already had.  **This is draft-07's own semantics
    applied at a pointer the document HOLDS and not a view of one** (§9's "do not
    decide a position the bundle does not hold from a view of it"): the branch node is
    the document's, every conjoined statement is the document's, and the conjunction is
    written as the document's own ``allOf`` rather than as a merge this function
    invents.

    **The node's own facts always win**, which is what makes the extension safe in
    the same direction the ``type`` half already is: a node declaring ``string`` under
    a root declaring ``object`` keeps ``string`` and is refused for stating a
    contradiction, and a branch declaring a property the root also declares keeps its
    own declaration with the root's conjoined beside it, so the intersection is what
    the pair is graded against rather than either view alone.

    The node is returned UNCHANGED, as the same object, wherever nothing is
    conjoined, so every pointer that resolved to a document's own node before this
    existed still resolves to that exact node.
    """
    node: Any = root
    enclosing: str | None = None  # the type an enclosing node asserts about THIS instance
    #: What the enclosing nodes assert about THIS instance, in outer-to-inner order.
    conjoined: list = []
    #: §8's THIRD pairing rule, for a node at a CONJUNCT of an ``allOf`` (added
    #: 2026-10-27): the SIBLING conjuncts, carried down the same path the walk takes.
    #: Draft-07 holds every conjunct against the same instance, so a sibling's fact is
    #: one this instance must satisfy and not one the class added -- and where the
    #: pointer continues below the conjunct, the sibling's declaration AT THE SAME KEYS
    #: is what holds against the same instance the node describes.
    siblings: list = []
    #: The conjunct list the next index hop is cutting one member out of.
    cutting: list | None = None
    parts = [p for p in pointer.lstrip("#").lstrip("/").split("/") if p != ""]
    for part in parts:
        # **THE STORAGE HOP, taken BEFORE the part is read and carrying nothing.**  The
        # record stores a repeated subtree once and references it at each occurrence, so a
        # pointer that walked into the inlined text walks into a reference here -- and
        # :func:`through_the_store` is what makes the two the same pointer.  Taken here
        # rather than inside an arm because every arm below reads the node: the
        # ``same_instance`` arm reads its ``type``, the conjunction arm asks whether it
        # holds the key, and the hop at the foot indexes it.
        #
        # It is TRANSPARENT: nothing of ``enclosing``, ``conjoined``, ``siblings`` or
        # ``cutting`` moves across it, because the segment it crosses is not one the
        # document's own text spells and asserts nothing about any instance.
        node = through_the_store(node, root)
        if isinstance(node, list):
            # the index half of a combinator hop, whose keyword was read already
            index = int(part)
            if cutting is not None:
                # Stripped of the two keys §6 answers at the pointer that states them,
                # exactly as :func:`_conjunction` strips a spliced conjunct: a sibling's
                # ``description`` is the SIBLING's pointer's answer, and spliced here it
                # would arrive at a pointer the document has already answered.
                # Each sibling READ THROUGH THE RECORD'S OWN STORAGE, which is
                # :func:`_conjunction`'s reason at the same strip: a sibling conjunct
                # stored once and referenced here holds one key that states nothing.
                siblings = [
                    {k: v for k, v in c.items() if k not in _ANNOTATES_THE_POINTER_THAT_STATES_IT}
                    for i, c in enumerate(through_the_store(c, root) for c in cutting)
                    if i != index and isinstance(c, dict)
                ]
                cutting = None
            node = node[index]
            continue
        same_instance = part in SAME_INSTANCE_LIST or part in SAME_INSTANCE_ONE
        if same_instance:
            declared = node.get("type") if isinstance(node, dict) else None
            # **A WORD THE ENCLOSING NODE ENTAILS COUNTS AS ONE IT ASSERTS**, which is
            # :func:`entailed_types` and which the node's own stated word still beats.
            # The enclosing node's assertion about this instance is what this arm
            # carries, and draft-07 makes that assertion out of the branch list as
            # readily as out of a ``type`` key: a ``oneOf`` whose every branch admits
            # every non-object vacuously admits no non-object, so the instance below
            # the hop IS an object and the document said so.  Read here, where "what
            # encloses this instance" is already decided, rather than at the one row
            # that needs it, because the walk below and the verifier both reach this
            # answer through this function and a second derivation is the divergence
            # this function exists to prevent.
            #
            # Asked only where the node states no word of its own: a node declaring
            # ``string`` over branches that entail ``object`` states a contradiction,
            # and the clause below keeps its own word so it is refused for stating one
            # rather than quietly rewritten.  Asked for ONE word, so a node whose two
            # combinators entail two different types carries neither -- the document
            # there admits nothing, and a word picked off such a list would be this
            # function's invention rather than the document's statement.
            #
            # And for one ``str``, which is the same reading the STATED clause already
            # takes of a type LIST: a ``["object", "null"]`` admits a null, so there is
            # no single word to conjoin and nothing is carried.
            #
            # INHERITED through a chain of such hops: a node asserting nothing passes
            # its own enclosing assertion down.
            if isinstance(declared, str):
                enclosing = declared
            elif (
                isinstance(node, dict)
                and len(entailed := entailed_types(node, root)) == 1
                and isinstance(word := next(iter(entailed)), str)
            ):
                enclosing = word
            if isinstance(node, dict):
                conjoined += _conjunction(node, part, root)
            # **A second CUT drops the first one's siblings rather than guessing how
            # the two compose.**  A conjunct of a conjunct would need a reading of which
            # of the outer siblings' nodes answers the inner cut, and this rule makes
            # none.  Dropped rather than carried, so such a pair reports a fact the model
            # states and the document does not -- loud -- rather than passing for
            # nothing.
            #
            # **A BRANCH below a conjunct is NOT a second cut and keeps them**
            # (``adcp-client-python-10l.37``).  The sentence above covered it and the
            # reason does not reach it: a ``oneOf``/``anyOf``/``then``/``else`` hop moves
            # to no other instance, so a sibling conjunct's statement holds against the
            # branch's instance in the spelling it already has and there is nothing to
            # read.  This is §8's third pairing rule followed as far as the pointer goes,
            # exactly as the ``not same_instance`` arm below already follows it through a
            # KEY hop -- and without it the composition §2 writes into a branch class is
            # graded against the branch's bare text, so every fact a ``$ref`` conjunct
            # contributes reads as a fact this class ADDED, i.e. a model NARROWER
            # than its document, which §8 says is never declarable.
            #
            # Measured over the committed tree: **8 pairs**, the four branches each of
            # ``formats/canonical/display_tag.json`` and ``image.json`` at
            # ``#/allOf/1/oneOf/<i>``, whose base is ``formats/canonical/_base.json``
            # through the sibling conjunct ``#/allOf/0``.  No other pair's reading
            # moves by one fact.
            if part == "allOf":
                siblings = []
                cutting = node.get("allOf") if isinstance(node, dict) else None
            else:
                cutting = None
        else:
            enclosing = None  # the hop moves to a different instance
            cutting = None
        key = part.replace("~1", "/").replace("~0", "~")
        # **Does any conjoined statement HOLD this key?**  Read before the descent below,
        # which is what consumes it: once :func:`_descended` has run, the statement that
        # held the key has BECOME the value under it and the question can no longer be
        # asked.  The arm that uses the answer is two blocks down.
        conjoined_holds = any(
            isinstance(s, dict) and key in s for s in (*conjoined, *siblings)
        )
        if not same_instance:
            # The hop moves to a different instance, and it moves every statement held
            # against THIS instance to THAT SAME instance: draft-07 applies
            # ``allOf/0/properties/x`` and ``allOf/1/properties/x`` to one value.  A
            # statement silent at this key says nothing about it and drops out.
            #
            # **The ENCLOSING statements descend by the same operation, where they used
            # to be DROPPED**, and that is §8's union-branch pairing rule followed as
            # far as the pointer goes: "a branch class of a union is paired with its
            # branch node read under the union's siblings", and a class the branch
            # declares BELOW a property of its own is still describing an instance the
            # root's declaration of that property applies to.  Dropped at the first such
            # hop, the composition §2's intersection rule writes is graded against the
            # branch's bare overlay alone, and every fact the root contributes reads as
            # a fact this class ADDED, i.e. a model NARROWER than its document,
            # which is the one defect §2 forbids outright.  Measured on
            # ``core/assets/vast-asset.json`` and ``core/assets/daast-asset.json``: 4
            # element pairs reported 46 ``added`` facts, every one stated by the root two
            # hops up.  ``core/assets/display-tag-asset.json`` is the control -- it
            # spells the composition in its own branch text, so the ``allOf`` cut already
            # carried it and the pair grades the same either way.
            #
            # There is one operation and not two: :func:`_descended` is what the sibling
            # carrier already did, and the two lists differ in where they came from and
            # not in how they travel.
            conjoined = _descended(conjoined, key, root)
            siblings = _descended(siblings, key, root)
        if isinstance(node, dict) and key not in node and conjoined_holds:
            # **A HOP THE CONJUNCTION HAS AND THE NODE'S OWN TEXT DOES NOT.**  §8's third
            # pairing rule is "followed as far as the pointer goes", and this is one hop
            # further: §2's intersection rule composes a restatement with its base, so a
            # class can be declared from a declaration PART of which came from a sibling
            # conjunct -- and the pointer the class is stamped at is the restatement's,
            # where the document's own text is silent at this key.
            #
            # The node there is the EMPTY schema, which is exactly what the document says
            # at that key: nothing.  Every fact the pair is graded against comes from the
            # conjoined statements the two lines above have already descended, so the
            # composition is graded as the conjunction and not as either view alone.
            #
            # **Gated so it fires ONLY where the walk would otherwise raise**, which is
            # what makes it unable to move a pair that resolves today: a key the node
            # holds takes the hop below exactly as before, and a key NEITHER the node nor
            # any conjoined statement holds still raises -- a class stamped at a pointer
            # the document's conjunction does not have is a defect in the walk and stays
            # loud.
            #
            # Measured on ``core/signal-coverage-forecast.json`` at
            # ``#/properties/points/items/allOf/1/properties/metrics/properties/coverage_rate``:
            # the document restates ``metrics`` as ``{"required": ["coverage_rate"]}`` and
            # ``core/forecast-point.json``'s sibling conjunct declares the sixteen
            # properties, so §2 composes a class whose ``coverage_rate`` field is the
            # base's declaration made required -- and the pair raised ``KeyError:
            # 'properties'`` instead of being graded.
            #
            # **THE EMPTY SCHEMA IS THE RIGHT ANSWER AT A KEY HOP AND THE WRONG ONE AT A
            # SAME-INSTANCE HOP, AND THE DIFFERENCE IS WHETHER ``conjoined`` TRAVELLED**
            # (``adcp-client-python-xid``).  The sentence above -- "every fact the pair is
            # graded against comes from the conjoined statements the two lines above have
            # already descended" -- is true only of the ``not same_instance`` arm, which
            # is where that descent happens.  A SAME-INSTANCE hop does not descend the
            # conjunction, because draft-07 holds a conjunct against the instance the node
            # already describes; so at such a hop ``{}`` drops the held statement whole,
            # and a pointer that continues BELOW the key then has nothing to index.
            # Measured: ``KeyError: '0'`` at this function's foot for the four classes at
            # ``media-buy/buy-products-request.json`` and
            # ``media-buy/request-proposals-request.json``
            # ``#/anyOf/1/properties/account/allOf/0/anyOf/<i>`` -- the walk substituted
            # ``{}`` for the ``allOf`` the branch's own text does not hold and the next
            # segment ``0`` indexed it.
            #
            # So at a same-instance hop the node below the key is the HELD STATEMENT'S own
            # value at that key, which is what the document says there: the restatement is
            # silent, and the one statement conjoined with it says exactly this.  That is
            # the same reading as the gate above -- "a class stamped at a pointer the
            # document's CONJUNCTION does not have is a defect in the walk" -- carried one
            # hop further, to a pointer the conjunction does have.
            #
            # **ONE holder, or the empty schema as before.**  Measured over all 2,753
            # pairs: this substitution fires 6 times, 4 of them at a same-instance
            # ``allOf`` hop and every one of those with exactly ONE conjoined statement
            # holding the key.  Two statements holding it would need a reading of how
            # their two conjunct LISTS compose before an index could be resolved against
            # either, and the index the walk wrote names a position in one list; no
            # document reaches that today, and it stays on the old answer rather than
            # being decided by a guess.
            #
            # The held statement is replaced in ``conjoined`` by itself MINUS that key,
            # which is what the normal descent already does to the node it leaves: the
            # block above has captured the node's own other facts through
            # :func:`_conjunction`, and a key the walk is descending into is not also a
            # conjunct of the thing below it.
            if same_instance and len(holders := [
                s for s in (*conjoined, *siblings) if isinstance(s, dict) and key in s
            ]) == 1:
                held = holders[0]
                conjoined = [
                    {k: v for k, v in s.items() if k != key} if s is held else s
                    for s in conjoined
                ]
                siblings = [
                    {k: v for k, v in s.items() if k != key} if s is held else s
                    for s in siblings
                ]
                node = through_the_store(held[key], root)
                cutting = node if isinstance(node, list) and key == "allOf" else None
                continue
            node = {}
            continue
        node = node[key]
    # The LAST hop's storage reference, for the same reason as the one in the loop and
    # with one more consequence: draft-07 IGNORES every sibling of a ``$ref``, so a node
    # returned as a bare storage reference would silently discard the conjunction below
    # it -- the pointer would resolve and the facts it was resolved for would not.
    node = through_the_store(node, root)
    if not isinstance(node, dict):
        raise LookupError(f"{pointer} is {type(node).__name__}, not a schema")
    # A sibling conjunct is a conjunct of THIS node, so it joins the enclosing
    # statements: both are read before the node's own ``allOf`` and after the node's own
    # keys, which is the order ``harness._composed`` folds in.
    conjoined = [*conjoined, *siblings]
    # §8's DUAL, applied FIRST: it reads the node's OWN ``type``, so it is a statement
    # about this node and not about anything enclosing it, and the clause below -- which
    # conjoins an enclosing word only where the node states none -- then sees the word
    # the class describes rather than the list it was cut from.
    node = _cut_to_its_own_word(node)
    if ("type" in node or enclosing is None) and not conjoined:
        return node
    applied = node if "type" in node or enclosing is None else {**node, "type": enclosing}
    if not conjoined:
        return applied
    # The enclosing statements come FIRST and the node's own conjuncts after, so the
    # node's own are folded last and win a keyword §2's intersection cannot order --
    # the same direction as the ``type`` clause above, where the node's own word wins.
    own = applied.get("allOf")
    return {**applied, "allOf": [*conjoined, *(own if isinstance(own, list) else [])]}


def schema_at(ref: SchemaRef, *, module: str | None = None) -> dict:
    """The subschema ``ref`` names, as the document applies it.

    **``module`` IS WHICH TREE, AND IT IS THE MODULE THE CLASS WAS EMITTED INTO.**
    :func:`_record_root` carries the measurement; the short form is that a record resolved
    through the IMPORTED package is read from whatever is installed and never from the
    tree the run wrote, so a class emitted from one bundle was graded -- and shipped --
    against another bundle's record.  Every caller that has a class has its module:
    ``SchemaBound.strict_validate`` reads ``cls.__module__``, :func:`strict_alias` takes
    the module it is called from, and ``codegen/__main__.py`` passes the one
    ``harness.pairs`` recorded.  A caller that names none asks this package for its own
    records, which is the only tree such a caller has named.

    The pointer is resolved here and not at emit time, because the document is
    what the package carries: a nested class's node is part of its document's
    meaning, and writing each node out separately would put the same subschema
    in the package twice and let the two drift.

    :func:`applied_schema` is what makes "its own node" mean the node as the document
    applies it rather than the node read alone; it says which fact that adds and why
    that is the only one.

    **THE RECORD'S OWN STORAGE IS PUT BACK HERE, AND THIS IS THE ONE PLACE IT IS.**  The
    carried document stores each distinct subtree once and references it at every
    occurrence (``docs/plan/architecture.md``, "THE RECORD'S TEXT IS A DAG; ITS POINTERS
    ARE NOT"), and that section makes the hoisting invisible: "the readers dereference
    through it; it is not a renaming."  This function is the accessor every reader of a
    node goes through, so the dereference is here and nowhere else -- a reader that walks
    the node, builds a validator on it alone, or inlines it before drawing from it sees
    the text the record stated before the storage existed.  :func:`store_expanded` says
    why the accessor and not the validator, and what it costs.
    """
    root = _document(ref.document, _record_root(module))
    return store_expanded(applied_schema(root, ref.pointer), root)


def _refuse_at(ref: SchemaRef, payload: Any, name: str, *, module: str | None = None) -> None:
    """:func:`_refuse` for a node a :class:`SchemaRef` names: the DOCUMENT is the scope.

    **One call so the node and its resolution scope cannot be supplied separately**,
    which is the defect this closes.  ``bundle.record`` inlines a REMOTE reference
    and leaves a LOCAL one, so a node at ``#/definitions/box_decoration`` can say
    ``{"$ref": "#/definitions/rectangle"}`` -- a pointer relative to the DOCUMENT
    ROOT.  Handed the node as its own schema, ``jsonschema`` resolves ``#/`` within
    that node and raises ``PointerToNowhere``, so ``strict_validate`` refused EVERY
    payload, including the ones the document accepts: measured at 5 pairs over
    ``core/placement-presentation.json`` and ``core/bidding-policy-capability.json``,
    each reporting the raise rather than a verdict about any value
    (``salesagent-j3k2l.28``).  0 such pairs existed before, because every document
    carrying one was refused by name.

    The two production entry points -- a class's ``strict_validate`` and an alias's
    -- both reach the schema half through here, so neither can read a node without
    its document.  :func:`_refuse` stays the mechanism and takes a schema, which is
    what a caller grading a hand-written document has.

    **``module`` IS WHICH TREE, and it is why this is the shipped half of
    ``adcp-client-python-ir3l``.**  :func:`_record_root` carries the measurement: resolved
    through the imported package, a class emitted from one bundle validated its payloads
    against whatever record was installed -- so the two production entry points supply the
    module they were emitted into, a class from ``cls.__module__`` and an alias from the
    module :func:`strict_alias` is called in.  Nothing here falls back to another tree: a
    record the class's own tree does not carry raises in :func:`_document`.
    """
    root = _document(ref.document, _record_root(module))
    _refuse(applied_schema(root, ref.pointer), payload, name, root=root)


def _holds_a_model(value: Any) -> bool:
    """Does ``value`` carry a pydantic model anywhere inside it.

    A read-only scan, because the answer is NO for almost every payload the screen sees
    and a converting walk would then allocate a copy of every request for nothing.
    """
    if isinstance(value, BaseModel):
        return True
    if isinstance(value, Mapping):
        return any(_holds_a_model(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(_holds_a_model(v) for v in value)
    return False


def _as_document(value: Any) -> Any:
    """``value`` as JSON, so a DOCUMENT can be asked about it.

    **A JSON-SCHEMA QUESTION HAS TO BE ASKED OF JSON** (``adcp-client-python-4x66``).
    Passing model instances inside a dict is ordinary pydantic usage, and it worked
    everywhere except behind a keyless union: the structural screen handed the raw Python
    graph to ``jsonschema``, which answered "InternalOverlay(...) is not of type 'object'"
    and the union then reported that NO branch's document admits the payload.  Measured,
    the same payload with a plain dict in that position was accepted, and a non-union
    container accepted the instance -- so the refusal was the screen's and not the
    document's.

    The screen's answer is the only thing this changes.  The ORIGINAL value is what gets
    constructed afterwards, so a branch still receives the caller's own instance and
    identity and subclass behaviour survive -- which is what the surrounding tests assert
    (``result.targeting_overlay is overlay``).
    """
    if not _holds_a_model(value):
        return value
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, Mapping):
        return {k: _as_document(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_as_document(v) for v in value]
    return value


def _with_the_pins_it_supplies(branch: type, value: Any) -> Any:
    """``value`` with the branch's own pinned keys folded in, for the DOCUMENT to read.

    **THE DOCUMENT MUST BE ASKED ABOUT THE PAYLOAD THE BRANCH WOULD BUILD, not about the
    one the caller typed.**  :data:`PinnedDefault` is the decision that a property the
    document pins to ONE value may be omitted from a constructor -- the value cannot
    differ, so nothing is decided for the caller and the branch becomes constructible on
    its own, which is obligation 4 of the union contract.
    :meth:`AdCPBaseModel._supply_the_pins_the_document_states` supplies it at the FIELD
    layer, and that half worked::

        GetProductsSuccess(products=[], cache_scope="public").status    # 'completed'

    :meth:`BranchDispatchMixin._admitted` then asked the document about the payload as
    GIVEN, so the same construction through the union base refused::

        GetProductsResponse.model_validate({"products": [], "cache_scope": "public"})
        # -> the branch that matched is #/oneOf/3 (GetProductsSuccess), which the
        #    document refuses: 'status' is a required property

    The document is right and the question was wrong: ``status`` IS required by
    ``core/protocol-envelope.json``, the branch pins it to ``completed`` and supplies it,
    so the object that would exist carries it.  Asking about the payload without it asks
    about an object this SDK never builds.  So the pins are folded in HERE, at the branch
    screen, and the answer is the branch's own.

    **``strict_validate`` IS UNTOUCHED, and the guard is the same one the field layer
    uses.**  Under strict validation a wire payload is graded as somebody wrote it, where
    an absent ``status`` is absent and the document's rule stands. The fold is the
    PYTHON construction route only, which is the route ``PinnedDefault`` was decided for.
    """
    if _strict_validation() or not isinstance(value, Mapping):
        return value
    pins = the_pins(branch)
    absent = {key: pinned for key, pinned in pins.items() if key not in value} if pins else {}
    return {**value, **absent} if absent else value


def _holds_an_explicit_none(value: Any) -> bool:
    """Does ``value`` carry a key whose value is ``None`` anywhere inside it.

    :func:`_holds_a_model`'s shape and its reason: almost no payload the branch screen
    sees carries one, and :func:`_without_its_absent_keys` would otherwise allocate a copy
    of every refused payload for nothing.  A ``None`` inside a LIST is not a key's value
    and is not one of these -- there is no key for the absence rule to omit.
    """
    if isinstance(value, Mapping):
        return any(v is None or _holds_an_explicit_none(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(_holds_an_explicit_none(v) for v in value)
    return False


def _without_its_absent_keys(value: Any) -> Any:
    """``value`` with every explicit ``None`` read as its key's ABSENCE.

    **THE SDK'S OWN SPELLING OF ABSENCE, APPLIED TO WHAT THE DOCUMENT IS ASKED ABOUT**
    (``docs/plan/rebuild-plan.md`` §2's dump row, and the owner's *"for None we just
    serialize them as non-existent without null"*).  This is the payload
    :func:`adcp.types.base._the_absence_rule` would put on the wire for an OPTIONAL
    property, so a construction and the dump of that construction are asked the same
    question.

    Recursive through mappings and lists because the dump is: the asset dict inside
    ``CreativeManifest.assets``'s ``patternProperties`` carries its own ``None``s and the
    screen asked at the OUTER union sees them.

    A ``None`` that is a LIST ELEMENT is left alone -- the rule is about a key's value and
    an element has no key -- and so is a nested model, which :func:`_as_document` dumps
    and whose own absence rule has already run.
    """
    if isinstance(value, Mapping):
        return {k: _without_its_absent_keys(v) for k, v in value.items() if v is not None}
    if isinstance(value, (list, tuple)):
        return [_without_its_absent_keys(v) for v in value]
    return value


def _refuse(schema: dict, payload: Any, name: str, *, root: dict | None = None) -> None:
    """Raise pydantic's ``ValidationError`` for every way ``schema`` refuses ``payload``.

    The schema check runs over the WHOLE payload before anything is constructed,
    which is what covers nesting: pydantic builds children, and an inner value
    the document refuses never reaches it.

    Shared by ``AdCPBaseModel.strict_validate`` and ``strict_alias`` so there is
    one refusal and one error shape.  An alias and a class differ only in how
    they are constructed afterwards; what the document accepts is the same
    question and must not get a second answer.

    ``root`` is what a LOCAL ``$ref`` inside ``schema`` resolves against, and it
    defaults to ``schema`` -- correct for a whole document, and wrong for a NODE of
    one, which is why :func:`_refuse_at` exists and is what both production entry
    points call.  The validator is built on ``root`` and ``evolve``d onto
    ``schema``, so the resolution scope is the document's while the assertions
    applied are the node's.  Verified to refuse THROUGH the reference as well as at
    the node: a ``width: 0`` against a referenced ``rectangle``'s ``minimum: 1``, a
    ``layer`` outside a referenced enum and a ``fill_color`` against a referenced
    ``pattern`` are each reported with its own keyword and pointer.

    The DRAFT is read off ``root`` and not off ``schema``, for the same reason: a
    nested node declares no ``$schema`` and its document does.

    **``format`` IS ASSERTED, and the checker comes from the document's own
    draft.**  ``jsonschema`` treats ``format`` as a pure annotation unless it is
    handed a ``FormatChecker``, so without this the SDK accepted a ``date-time``
    with no offset -- which RFC 3339 forbids and the document therefore forbids
    -- and any Python type derived from a format was narrower than its own
    document.  D5 lets a format select a type exactly because this line exists.
    The checker is ``validator.FORMAT_CHECKER``, the one the draft the document
    DECLARES defines, so the asserted vocabulary is the document's rather than a
    set named here: a ``uuid`` is not a draft-07 format and is not asserted under
    one, and the two installed checker packages (``rfc3339-validator``,
    ``rfc3987``) are what put ``date-time`` and ``uri`` into it.  A format with
    no checker installed asserts nothing, silently, which is why
    ``codegen.emit`` gates its type selection on the same set rather than on a
    list of formats someone wrote down.

    The raise goes through ``_runtime.refuse``, which is also what the rule half
    raises through (D6).  A keyword like ``not`` or ``dependencies`` is refused by
    BOTH halves -- the schema half for a ``strict_validate`` caller, the
    after-validator for a ``model_validate`` one -- and two spellings of one
    refusal is one place for them to grow two error shapes for one keyword.
    """
    scope = schema if root is None else root
    validator = jsonschema.validators.validator_for(scope, jsonschema.Draft7Validator)
    at_the_node = validator(scope, format_checker=validator.FORMAT_CHECKER).evolve(schema=schema)
    errors = sorted(
        (_deepest(e) for e in at_the_node.iter_errors(_as_document(payload))),
        key=lambda e: [str(p) for p in e.absolute_path],
    )
    refuse(
        name,
        [
            (
                e.validator if isinstance(e.validator, str) else "schema",
                tuple(e.absolute_path),
                e.message,
                e.instance,
            )
            for e in errors
        ],
    )


def strict_alias(ref: SchemaRef, symbol: str, alias: Any) -> Callable[[Any], Any]:
    """The strict entry point for a module-level ``Annotated`` alias.

    D2 makes a scalar root an alias and not a class -- the document is a string,
    and a wrapper class would be a second name for the same node (P2) and would
    put an object on the wire.  So there is no ``AdCPBaseModel`` to carry
    ``strict_validate`` and no class attribute to hold the ``SchemaRef``, and the
    emitted module binds this under its own name instead, with the ref passed in.

    The schema half is the SAME read and the same refusal a class gets; only the
    construction half differs, and for an alias that is ``TypeAdapter``, which
    is the alias's constructor and not its accepted set.  Behind the schema check
    it is the constructor, which is all it was ever meant to be.

    **The adapter is built with the config, and that closed a live narrowing.**
    ``regex_engine`` is a MODEL config, so an ``Annotated`` alias has nowhere to
    carry one: a bare ``TypeAdapter`` took pydantic's default Rust engine while
    every emitted CLASS took ``python-re`` off ``AdCPBaseModel``, and the two
    engines disagree about ``$`` (see :data:`REGEX_ENGINE`).  Measured on the
    emitted tree: ``core/brand-id.json`` states ``pattern: ^[a-z0-9_]+$``, its
    document ADMITS ``"abc\\n"``, and ``BrandID.strict_validate("abc\\n")``
    refused it with ``string_pattern_mismatch`` -- a CONSTRUCTOR refusal of a
    value the schema half had just admitted, which is a model narrower than its
    own document at 2 of this population's 5 scalar roots.  None of the three
    checks reported it: ``compare_schema`` sees the same ``pattern`` fact on both
    sides, and the accepts check did not draw a trailing newline in 25 examples.
    ``config=`` is also the only channel here, because pydantic refuses a
    ``config=`` on a ``TypeAdapter`` over a ``BaseModel`` -- which is why a class
    takes it off the class and an alias takes it here.

    **AN ALIAS WHOSE TYPE IS A MODEL TAKES NO ``config=``, AND THAT IS THE SAME
    SENTENCE READ FORWARD** (``adcp-client-python-10l.55``).  The channel exists for a
    type with nowhere to carry a config; a model carries its own, and
    ``AdCPBaseModel.model_config`` already states :data:`REGEX_ENGINE` -- so passing one
    is both meaningless and a ``PydanticUserError`` at import.  §5's ``$ref`` row at CONJ
    is the position that reaches it: ``core/localized-creative-asset.json`` composes a
    bare ``$ref`` onto a UNION root, which that row makes "this node's own TYPE", so the
    root is an ``Annotated`` alias over ``AssetVariant``.  The narrowing the config closed
    stays closed, because the engine it sets is the one the model's own config sets.
    """
    held = alias
    while get_origin(held) is Annotated:
        held = get_args(held)[0]
    carries_its_own = isinstance(held, type) and issubclass(held, BaseModel)
    adapter = (
        TypeAdapter(alias)
        if carries_its_own
        else TypeAdapter(alias, config=ConfigDict(regex_engine=REGEX_ENGINE))
    )
    #: **THE DEFINING MODULE, read off the CALLER, because an alias has no class to carry
    #: one.**  A class answers "which tree was I emitted into" with ``cls.__module__``
    #: (:meth:`SchemaBound.strict_validate`), and ``adcp-client-python-ir3l`` is the
    #: measurement for why that question has to be answered at all.  D2's root scalar has
    #: no class, and the emitted module's one line is
    #: ``strict_validate = strict_alias(__adcp_schema__, "X", X)`` at MODULE SCOPE -- so
    #: the module asking is the frame calling, and it is the same fact by the same name.
    #: Read HERE, at import, and not inside the closure: the closure's caller is a
    #: consumer, which is a different frame and not this alias's home.
    #:
    #: ``inspect.currentframe`` and not ``sys._getframe``, which is the public spelling of
    #: the same reading; ``None`` where an implementation offers no frame support, and the
    #: alias then resolves its record from the package as a caller naming no module does.
    here = inspect.currentframe()
    calling = None if here is None else here.f_back
    defining = None if calling is None else calling.f_globals.get("__name__")

    def strict_validate(payload: Any) -> Any:
        _refuse_at(ref, payload, symbol, module=defining)
        return adapter.validate_python(payload)

    strict_validate.__doc__ = f"Validate against {ref.document}, then construct {symbol}."
    return strict_validate


class SchemaBound(RuleBound):
    """The schema half, in ONE body, for every emitted shape that has a class.

    ``docs/plan/architecture.md`` §8: "``strict_validate`` and ``__adcp_schema__``
    factor out of ``AdCPBaseModel`` into a mixin both take -- one body, for the
    reason ``strict_alias`` exists: a second implementation of the schema half is a
    second answer to the one question."  The two takers are
    :class:`AdCPBaseModel`, the base of every emitted class, and
    :class:`AdCPRootModel`, the base of every emitted ROOT MODEL -- and §8's
    requirement is that the two cannot disagree: "each must carry
    ``__adcp_schema__``, ``strict_validate`` and a rule tuple exactly as a class
    does, or a root model and a class disagree about what their document accepts."

    ``RuleBound`` and not ``BaseModel`` directly: it carries the one
    ``model_validator(mode="after")`` that evaluates ``_adcp_rules``, so a shape the
    emitter writes a rule tuple onto needs no validator of its own and a shape with
    no rule inherits the empty tuple and pays one attribute lookup (§2's "rules are
    after-validators, written once").  Carried HERE rather than on each taker,
    because the rule tuple is the third of the three things §8 requires both to have.

    It declares no ``model_config``: ``extra`` is meaningful for a class and pydantic
    REFUSES it on a ``RootModel`` ("``RootModel`` does not support setting
    ``model_config['extra']``"), so the two takers configure themselves and share the
    part that is one question.
    """

    #: Declared and not assigned: every emitted class and every emitted root model
    #: writes its own, and a subclass that writes none has no schema to be validated
    #: against, so reading it is an ``AttributeError`` at the one call below rather
    #: than a silent fall back to ``model_validate``.
    __adcp_schema__: ClassVar[SchemaRef]

    @classmethod
    def strict_validate(cls: type[ModelT], payload: Any) -> ModelT:
        """Validate ``payload`` against this class's own document, then construct.

        The schema decides acceptance and pydantic builds the value.  A schema
        refusal raises pydantic's ``ValidationError``, with the JSON Schema
        KEYWORD that bit as the error ``type`` and the instance pointer as its
        ``loc``, so a caller reads one error shape whichever half refused.  The
        keyword is carried through ``PydanticCustomError``, which is the only way
        a name from another vocabulary reaches ``errors()[0]["type"]``.

        The schema is the one this class names.  There is no lookup to get wrong
        and no second place to read one from.

        **``model_validate`` is the construction half for BOTH takers**, which is
        what makes one body enough: a ``RootModel`` validates its own root type
        through it, so a root model's accepted set is its document's exactly as a
        class's is, and a consumer writes ``X.strict_validate(payload)`` without
        knowing which of the two shapes ``X`` turned out to be.

        **``cls.__module__`` IS WHICH TREE THIS CLASS WAS EMITTED INTO**, and it is
        supplied because a record resolved through the imported package is read from
        whatever is installed: ``adcp-client-python-ir3l`` measured a 3.3-emitted class
        validating its payloads against the installed 3.2 record, silently, wherever the
        document existed in both.  The class names its document and its module names its
        tree, and the two together are the only pair that cannot disagree.
        """
        _refuse_at(cls.__adcp_schema__, payload, cls.__name__, module=cls.__module__)
        return cls.model_validate(payload)


@dataclass_transform(
    kw_only_default=True,
    field_specifiers=(_PydanticModelField, _PydanticModelPrivateAttr, _NoInitField),
)
class _Dispatching(ModelMetaclass):
    """``Base(**data)`` is a CALL ON THE CLASS, so the dispatch for it lives here.

    **THE DECORATOR IS WHAT GIVES EVERY EMITTED CLASS A CONSTRUCTOR A TYPE CHECKER CAN SEE,
    AND WITHOUT IT NONE OF THEM HAD ONE** (``adcp-client-python-nuai``).  Pydantic hands
    checkers a synthesised ``__init__`` by decorating ``ModelMetaclass`` with
    ``dataclass_transform``; **PEP 681's spec does not travel to a SUBCLASS of a decorated
    metaclass**, and this class is one.  So every class under :class:`AdCPBaseModel` lost
    the synthesis, inherited :class:`SchemaBound`'s instead -- which declares only
    ``ClassVar``s, so the transform that DOES reach it synthesises a constructor with no
    parameters at all -- and every keyword at every construction site read as unexpected.

    **Measured, and the figures are the whole argument for a one-line decorator.**
    ``tests/type_checks`` carried **105** ``[call-arg]`` errors of 181, over 28 distinct
    classes, and ``reveal_type`` answered ``def ()`` for every one of the 28.  Isolated from
    this tree in four lines:

    ========================================================  ======================
    probe                                                     mypy's constructor
    ========================================================  ======================
    ``class M(BaseModel, metaclass=ModelMetaclass)``           ``def (*, a: int)``
    ``class M(BaseModel, metaclass=Sub(ModelMetaclass))``      ``def (**data: Any)``
    ``class M(SchemaBound)`` -- no custom metaclass            ``def (*, a: int)``
    ``class Derived(AdCPBaseModel)``                           ``def ()``
    ========================================================  ======================

    **IT IS A TYPING-ONLY ANNOTATION AND THE RUNTIME IS UNCHANGED, asserted rather than
    argued**: ``dataclass_transform`` stores its arguments in ``__dataclass_transform__``
    and nothing reads them at runtime.  Measured over the whole public surface before and
    after -- 3,471 models, every ``model_fields`` key set, every ``is_required()``, every
    alias, every ``extra``, and the three union dispatches -- **nothing moved**
    (``test-results/type-checks/runtime_snapshot.py``).

    **What it does NOT fix, which is a different question with a different owner**: the
    dispatch below returns a BRANCH where a checker sees the BASE's constructor, and no
    annotation here can say so.  ``Format(format_kind='image', params={})`` is an
    ``ImageFormatDeclaration`` at runtime and a ``ProductFormatDeclaration`` to mypy, so a
    fixture that reads a branch's field off the result is still red -- as ``[attr-defined]``,
    which is the honest error for it.  ``docs/plan/call-arg-105.md`` carries that for the
    owner.

    :meth:`BranchDispatchMixin.__new__` carried this and could not reach every call, and
    the gap is MEASURED rather than reasoned about.  That method read

    ::

        if data and cls._dispatching():
            return cls.__pydantic_validator__.validate_python(data)
        return super().__new__(cls)

    and the ``data and`` guard existed for a real reason its own docstring states --
    ``model_construct``, ``copy`` and pickle all reach ``cls.__new__(cls)`` with no
    arguments and must keep getting an ALLOCATION.  The sentence beside it, "that costs no
    coverage: ``Base()`` is still refused, by ``__init__``'s own validation against the
    union", is **false wherever a branch admits the empty object**, and there are 27 such
    arms in this bundle (``adcp-client-python-nui0``'s second fault).  The value:

    ::

        AssetRequirements.model_validate({})  -> AssetRequirementsImage
        AssetRequirements(**{})               -> AssetRequirements   + UserWarning
            "A custom validator is returning a value other than `self`."

    ``{}`` is falsy, so ``__new__`` allocated the BASE; ``BaseModel.__init__`` then
    validated ``{}`` with ``self_instance=self`` against the base's own validator -- which
    IS the union -- got the branch back, and pydantic DISCARDED it and kept ``self``,
    warning that it was doing so.  All twelve arms of
    ``core/requirements/asset-requirements.json`` are that case, which is why the five
    dispatch paths disagreed there and nowhere else: the other four never pass through
    ``__init__``.

    **``__new__`` cannot close it, because the two callers are indistinguishable there.**
    ``Base()`` and ``cls.__new__(cls)`` arrive with ``args == ()`` and ``data == {}``
    both; the guard was the only thing separating an allocation request from a
    construction, and it separates them by the payload rather than by the caller.  What
    distinguishes them is the ROUTE: a construction goes through ``type.__call__`` and an
    allocation does not.  So the dispatch moves to the metaclass's ``__call__``, which is
    exactly that route and nothing else -- measured on the pinned pydantic:
    ``model_construct``, ``__copy__`` and ``__deepcopy__`` each call ``cls.__new__(cls)``
    directly (``BaseModel``'s own source), and pickle reaches it through
    ``object.__reduce_ex__`` because ``BaseModel`` defines ``__getstate__`` and no
    ``__reduce__``.  None of the four is a call on the class, so none of the four changes.

    ``ModelMetaclass`` defines no ``__call__`` of its own on this pin, so ``super()`` is
    ``type.__call__`` and a class that does not dispatch is constructed exactly as before.

    **Here and not on the mixin.**  :class:`BranchDispatchMixin` is ``object`` at runtime
    (:data:`_MixedInto`) precisely so that it adds no pydantic machinery, and declaring a
    ``ModelMetaclass`` subclass on it would have ``ModelMetaclass`` build the mixin itself.
    Every emitted union base is a subclass of :class:`AdCPBaseModel`, so carrying it here
    reaches all of them and the guard below is what keeps it off everything else.
    """

    def __call__(cls, *args: Any, **data: Any) -> Any:  # noqa: N805 -- a metaclass's self IS cls
        """Dispatch a construction of a union BASE to the branch the payload satisfies.

        The guard is :meth:`BranchDispatchMixin._dispatching`'s own reading -- the base is
        the class that DECLARES ``_branch_models`` -- read off ``cls.__dict__`` directly
        because a metaclass may be asked about a class that is not a model at all during
        the package's own construction.  A branch, a consumer's refinement and every
        non-union class inherit the attribute rather than declaring it, so they take
        ``type.__call__`` unchanged.

        The validator asked is the base's own, which :meth:`
        BranchDispatchMixin.__get_pydantic_core_schema__` has made the union, so this path
        and ``model_validate`` are the same single-pass validation of the same payload --
        where the old ``__new__`` validated twice (once here, once in ``__init__``).
        """
        if cls.__dict__.get("_branch_models"):
            return cls.__pydantic_validator__.validate_python(data)
        return super().__call__(*args, **data)


def _the_extra_policy() -> Literal["allow", "forbid"]:
    """The ``extra`` policy for every emitted class, from the one place it is resolved.

    Imported inside the call rather than at module scope: ``adcp.types.base`` imports this
    module, so a module-scope import closes the cycle.
    """
    from adcp.types.base import _EXTRA_POLICY

    return _EXTRA_POLICY


#: Behaviour a document's class needs that the compiler CANNOT emit, keyed by the node the
#: class stands at and applied at class creation.
#:
#: **ONE ENTRY, AND ITS REASON IS THAT THE KEY IS IN ANOTHER DOCUMENT.** The compiler lowers
#: a choice to a parent and its branches, and where the document names a discriminator the
#: emitted parent dispatches on it. ``core/async-response-data.json`` is a 42-branch
#: ``anyOf`` whose key is ``task_type`` on the ENVELOPE that holds it
#: (``core/mcp-webhook-payload.json``, where the property is required), so no statement
#: inside the union can reach it and no discriminator patched into that document would
#: either. The dispatch is therefore a fact about one document's class and about a key in
#: another, which is the one shape the compiler has no node to emit from.
#:
#: **AND A CLASS-CREATION HOOK AND NOT AN IMPORT-TIME SWEEP.** The former host was
#: ``_forward_compat._apply_forward_compat``, which went with the generated tree it patched
#: and took this install with it -- leaving the derivation live, the module re-exported from
#: ``adcp.types``, and the validator wired to nothing. The alternative of installing it from
#: the facade is refused by the facade's own design: ``adcp.types`` is a lazy facade so that
#: importing it builds no Pydantic graph, and reaching the envelope class to patch it builds
#: one (``tests/test_import_memory.py`` budgets exactly that). A hook keyed on the node fires
#: when the class is created, which is when a consumer first asks for it, so every consumer
#: gets the same model whichever path reached it.
_HANDWRITTEN_BEHAVIOUR: Final = {
    ("core/mcp-webhook-payload.json", "#"): (
        "adcp.types.async_result_dispatch",
        "install_task_type_dispatch",
    ),
}


def _apply_handwritten_behaviour(cls: type[BaseModel]) -> None:
    """Apply :data:`_HANDWRITTEN_BEHAVIOUR` to ``cls``, if it has an entry.

    One dictionary lookup for every emitted class, and an import for the classes that
    have an entry. The module imported is one that reads the schema bundle lazily, so
    nothing here walks a model subtree.
    """
    at = cls.__dict__.get("__adcp_schema__")
    if at is None:
        return
    entry = _HANDWRITTEN_BEHAVIOUR.get((at.document, at.pointer))
    if entry is None:
        return
    module, attribute = entry
    getattr(importlib.import_module(module), attribute)(cls)


class AdCPBaseModel(SchemaBound, _UpstreamBaseModel, metaclass=_Dispatching):
    """The base every emitted CLASS inherits.

    **It DERIVES from upstream's `adcp.types.base.AdCPBaseModel`**, so the two spellings are
    one lineage rather than two (:data:`_UpstreamBaseModel`, `adcp-client-python-1zmw`).  The
    MRO is ``AdCPBaseModel -> SchemaBound -> RuleBound -> upstream's AdCPBaseModel ->
    BaseModel``, and it resolves for a reason that is measured rather than hoped: our
    metaclass :class:`_Dispatching` already DERIVES from pydantic's ``ModelMetaclass``, which
    is upstream's, so the derived metaclass is ours and there is no conflict; and upstream's
    ``AdCPBaseModel(BaseModel)`` declares no base of its own to fight ours.

    ``RuleBound`` is not restated in the base list even though it is in the MRO: §8's
    :class:`SchemaBound` already supplies it, and naming it twice would be one spelling of
    the same linearisation.


    What is left here is the one thing that is a class's and not a root model's: the
    ``extra`` policy §2 of the semantics document derives from
    ``additionalProperties`` ("absent -> ``ignore``").  The schema half and the rule
    tuple are :class:`SchemaBound`'s, which §8 shares between this and
    :class:`AdCPRootModel`.

    **The metaclass is :class:`_Dispatching`**, which carries ``Base(**data)`` -- the one
    of §4's five paths that no core schema reaches.  It was
    :meth:`BranchDispatchMixin.__new__` and that position could not separate a
    construction from an allocation; the metaclass's ``__call__`` is the route itself.
    """

    #: **THE POLICY IS READ, NOT HARDCODED, and section 2's row is why: "``extra`` follows
    #: the schema and nothing else".**  A document stating no ``additionalProperties``
    #: follows draft-07, and draft-07 ADMITS an undeclared key -- measured, not read:
    #: ``Draft7Validator({"type": "object", "properties": {"a": ...}})`` accepts
    #: ``{"a": "x", "b": 1}``.  So a class whose document is silent must KEEP the key, and
    #: ``extra="ignore"`` silently dropped it.
    #:
    #: **MEASURED over the emitted tree, which is what makes this a defect and not a
    #: preference:** 2,141 of 2,640 classes carry ``allow`` from a stated
    #: ``additionalProperties: true`` and 106 carry ``forbid`` from a stated ``false``,
    #: leaving **381 that state nothing and inherited this line**.  Every one of them
    #: parsed an undeclared key and discarded it on the dump -- narrower than its document
    #: on the round trip, which reading 1 forbids, and silent: a buyer relaying a payload
    #: from a newer peer lost a field with nothing raised.
    #:
    #: Read from ``adcp.types.base._EXTRA_POLICY``, which is the one place the flag is
    #: resolved (``ADCP_STRICT_VALIDATION`` gives ``forbid``), so this class and
    #: ``adcp.types.base.AdCPBaseModel`` cannot come apart -- they did, and changing one
    #: moved nothing in the emitted tree because the tree derives from THIS one.
    model_config = ConfigDict(extra=_the_extra_policy(), regex_engine=REGEX_ENGINE)

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        """Take the typed extras store's ``init=False`` specifier back off the class.

        **A subclass declaring a TYPED extras store has to say two things that cannot be
        said in one place**, and this is the second of them.  A document's
        ``additionalProperties`` schema reaches pydantic as
        ``__pydantic_extra__: dict[K, V]`` in the class body -- pydantic reads the
        ANNOTATION and nothing else (``_internal/_fields.py`` collects it off
        ``get_model_type_hints`` after ``is_valid_field_name`` has refused the dunder as a
        field).  A consumer's type checker reads the other half: ``BaseModel`` declares the
        same name as ``NoInitField(init=False)``, one of pydantic's own
        ``dataclass_transform(field_specifiers=…)``, so a bare re-declaration in a subclass
        puts the dunder BACK into the synthesised ``__init__`` as a required keyword-only
        argument -- and it is a dunder ``__init__`` must never be handed, so the class has
        no correct constructor call at all (``adcp-client-python-82m.53``, measured as 5
        public exports a consumer could not construct).  So the emitter writes
        ``= Field(init=False)``, which is that specifier in its public spelling.

        **The assignment then has to go, or the runtime moves.**  Pydantic plays exactly
        this trick for itself and undoes it in its metaclass -- ``ModelMetaclass.__new__``
        pops ``__pydantic_fields_set__``, ``__pydantic_extra__`` and
        ``__pydantic_private__`` out of the namespace, but only on the branch that builds
        ``BaseModel`` itself, so a subclass must do its own.  Left in place, the class
        attribute SHADOWS ``BaseModel``'s slot descriptor for the name: the store is then
        set through ``object.__setattr__`` into the instance ``__dict__``, beside the field
        values, instead of into its slot.  Measured on pydantic 2.13.5 against a bare
        declaration -- ``model_dump``, ``model_dump_json``, ``repr``, ``==``,
        ``model_fields_set``, ``deepcopy``, ``model_construct``, ``model_json_schema`` and
        the refusal of a wrong-typed extra are all identical either way; ``instance.__dict__``
        is the one read that is not.  ``tests/test_emit.py`` makes that read
        (``set(held.model_dump()) == set(held.__dict__)`` on a union base) and would NOT
        catch this today -- 0 of the 141 union bases declares a typed store -- which is the
        reason to take the attribute off rather than to leave it and wait: the store would
        be in the field dictionary on every one of these classes, and the first union base
        to declare one would redden a check about something else entirely.

        Here and not in :class:`SchemaBound`, because a typed extras store is a CLASS's and
        pydantic refuses ``extra`` on a ``RootModel`` at all -- the same split
        ``model_config`` above is on.  Called by pydantic for every proper subclass after
        the fields and the core schema are built, so nothing that reads the annotation has
        run after it; a class that declares no store has nothing in its own ``__dict__``
        under the name and this is one failed lookup.
        """
        super().__pydantic_init_subclass__(**kwargs)
        if "__pydantic_extra__" in cls.__dict__:
            delattr(cls, "__pydantic_extra__")
        _apply_handwritten_behaviour(cls)

    @model_validator(mode="before")
    @classmethod
    def _supply_the_pins_the_document_states(cls, payload: Any, info: ValidationInfo) -> Any:
        """:data:`PinnedDefault`'s other half: on the PYTHON route, a property the document
        pins to one value may be left out.

        :class:`_ThePinIsSupplied` carries the decision and the four routes it keys on.
        What is here is the one thing that could not be there: **a missing key is the
        MODEL's to see.**  Pydantic-core asks a FIELD's validator for a default and only
        ``with-default`` answers, so no annotation of the field can supply one -- measured,
        with the probe named in that class -- and this is the position where the payload
        still has a key set to read.

        **One validator on the base, over one mapping**, which is
        :meth:`adcp.types._runtime.RuleBound._enforce_adcp_rules`' own arrangement and its
        reason: a class with no pinned required property reads :func:`the_pins`' empty
        answer and returns on its first line, so every other class pays one cached lookup.

        ``info.mode`` and not a second reading of the route: pydantic-core says which of
        the two is running, and the JSON route is left exactly as the document wrote it.
        A payload that is not a mapping -- an instance being re-validated, a positional
        root -- has no key set to fold into and is handed on untouched.
        """
        if info.mode != "python" or _strict_validation():
            return payload
        #: The document's own pins first, then the branch state :func:`the_branch_status`
        #: derives where the document states none -- which cannot collide, because that
        #: function returns ``{}`` for any class ``the_pins`` already answers ``status`` for.
        pins = {**the_branch_status(cls), **the_pins(cls)}
        if not pins:
            return payload
        if not isinstance(payload, Mapping):
            return payload
        absent = {key: value for key, value in pins.items() if key not in payload}
        return {**payload, **absent} if absent else payload


class AdCPRootModel(SchemaBound, _UpstreamRootModel[Any]):
    """§4's third root shape: a root that is neither a class nor an alias.

    **It DERIVES from upstream's `adcp.types.base.AdCPRootModel`** rather than from
    ``RootModel`` directly, which is the same one-lineage reading :class:`AdCPBaseModel`
    carries -- and here it also PRESERVES a property upstream's class exists for.  Upstream's
    docstring: ``class X(RootModel[A | B])`` parametrizes a concrete class at the
    ``RootModel[...]`` expression and that class carries pydantic's DEFAULT config, so the
    whole union's validator is built right there, before ``X`` or any config ``X`` declares
    exists.  Their class carries ``defer_build=True``, so parametrizing it defers instead
    (#1694).  Taking it as our base inherits that config rather than shadowing it.


    ``docs/plan/architecture.md`` §8 declares it: "The semantics document's §4 now
    gives three shapes to a root model -- an array, a union mixing a scalar branch
    with a class branch, and a document stating no schema keyword -- and each must
    carry ``__adcp_schema__``, ``strict_validate`` and a rule tuple exactly as a
    class does, or a root model and a class disagree about what their document
    accepts.  So ``class AdCPRootModel(RootModel, RuleBound)`` joins
    ``AdCPBaseModel``."

    **Why a root model and not an alias for these three.**  §4 gives a root SCALAR a
    module-level ``Annotated`` alias, which has no class and so carries
    ``strict_validate`` as a module-level function (``strict_alias``).  That answer
    does not reach these three, and each for its own reason: a root ARRAY carries
    ``uniqueItems`` and ``contains``, which §2 hangs as RULES where no class sits
    above the value and an alias has no rule tuple; a MIXED root union has a class
    branch, and an alias cannot be a base for one; and a root stating no schema
    keyword at all admits every instance, which is a value and not an annotation a
    field can hold.  A root model carries all three, and it inherits the rule
    validator through :class:`SchemaBound`.

    ``RootModel[Any]`` and not bare ``RootModel``: a generic left unparameterised
    binds ``root`` to the type variable itself, and every emitted root model
    re-annotates ``root`` with the type its own document decides, which is what the
    renderer writes.  ``Any`` is what an unannotated root would admit anyway, so the
    parameter costs no accepted set and makes the base importable on its own -- which
    is what lets a document stating no schema keyword subclass it with no annotation
    of its own at all and still admit everything (§4's permissive root model).

    **Three facts about the MRO, each measured on the pinned pydantic rather than
    reasoned about**: the linearisation resolves with :class:`SchemaBound` first, so
    ``strict_validate`` is this class's and ``RootModel``'s construction half is
    reached through ``model_validate``; the rule validator FIRES, because
    ``_runtime.supplied`` reads ``__pydantic_fields_set__`` and a root model's one
    field is ``root`` -- so a rule keyed on ``"root"`` is evaluated exactly as a
    class's rule keyed on a property is; and ``model_json_schema()`` renders the ROOT
    TYPE's own schema with no wrapper object, so §8 of the semantics document pairs a
    root model against its document's node exactly as it pairs a class.
    ``tests/test_root_model.py`` is where each of the three is asserted.

    It declares ``regex_engine`` and not ``extra``: pydantic refuses an ``extra`` on
    a ``RootModel`` subclass, and a root model has no declared properties for the
    policy to be about -- while a ``pattern`` inside its root type needs the same
    engine every class and every alias uses, or this one shape's accepted set differs
    from its document's (:data:`REGEX_ENGINE`).
    """

    model_config = ConfigDict(regex_engine=REGEX_ENGINE)


#: The two errors a DISCRIMINATED union raises about the discriminating KEY rather than
#: about a branch: the key is absent, and the key's value names no branch.  Neither is a
#: draft-07 keyword and neither is a branch's own report, so
#: ``BranchDispatchMixin._no_branch`` answers both with the combinator.
_TAG_ERRORS = frozenset({"union_tag_not_found", "union_tag_invalid"})


def _deepest(error: Any) -> Any:
    """A combinator's error replaced by the BRANCH error that actually refused.

    **THE SCHEMA HALF'S VERSION OF ``ctx["branch_type"]``, and it is a FOURTH site.**
    ``BranchDispatchMixin`` carries a branch's own error type through ``ctx`` for a
    ``model_validate`` caller.  A ``strict_validate`` caller comes through here instead,
    where the cause is JSONSCHEMA's keyword -- and for ``anyOf``/``oneOf``/``not`` that
    keyword is the combinator, with the branch's own reason hanging off
    :attr:`jsonschema.ValidationError.context`.

    Measured on ``compliance/task-completion-data.json#``, whose ``accept`` IS
    ``strict_validate``: the witness is a URL at ``('targeting_resolution',
    'brief_targeting', 'property_list', 'agent_url')``, the refusal read ``anyOf`` with an
    EMPTY location and an empty ``ctx``, and the real cause -- the accepted ``AdCPUrl``
    narrowing -- appeared only in the message.  So the pair reported a taken decision as a
    defect, and three fixes aimed at the dispatch half moved it not at all because it never
    went through the dispatch half.

    The deepest context error by path length, which is jsonschema's own structure for "this
    is the one that failed": a combinator's ``context`` holds one error per branch, and the
    branch that got furthest is the one whose keyword a reader wants.  An error with no
    ``context`` is returned unchanged, which is every non-combinator refusal.
    """
    context = getattr(error, "context", None)
    if not context:
        return error
    return max((_deepest(inner) for inner in context), key=lambda e: len(list(e.absolute_path)))


@functools.cache
def _is_pydantic_error_kind(kind: str) -> bool:
    """Is ``kind`` one of pydantic's OWN error kinds, as opposed to one of ours?

    Read by :meth:`BranchDispatchMixin._line_error`, which rebuilds a branch's own line
    error so the dispatch can re-raise it at the document's position.  The two halves are
    rebuilt differently and the difference is not cosmetic: a kind pydantic knows is
    rebuilt BY ITS NAME, which regenerates that kind's message and its documentation URL
    verbatim from pydantic's own table, while a kind pydantic has never heard of -- our
    ``anyOf``, our ``required``, the group refusals the emitter writes -- has no entry
    there and has to be carried as a :class:`PydanticCustomError`.  Rebuilding a native
    kind as a custom error would publish ``msg`` with no ``url`` and lose the equality
    that makes this re-raise lossless.

    **DECIDED BY CONSTRUCTION AND NOT BY A LIST OF NAMES**, because a list is a second
    copy of pydantic's table and goes stale on a pin bump:
    ``ValidationError.from_exception_data`` already answers the question.  It raises
    ``KeyError('Invalid error type: ...')`` for a kind it does not define, and
    ``TypeError("StringTooShort: 'min_length' required in context")`` for one it DOES
    define and whose context this probe deliberately does not supply -- so the
    ``TypeError`` is a yes and only the ``KeyError`` is a no.  Measured on this pin: 104
    kinds answer yes, and ``anyOf``/``required`` answer no.

    Memoised, because a union's report names the same handful of kinds over and over and
    this probe allocates an exception to answer.
    """
    try:
        ValidationError.from_exception_data("", [InitErrorDetails(type=kind, loc=(), input=None)])
    except KeyError:
        return False
    except TypeError:
        return True
    return True


#: What :class:`BranchDispatchMixin` inherits, and the two spellings are the SAME CLASS
#: at runtime: a bare ``class X:`` already has ``object`` as its one base, so the
#: ``else`` arm is the declaration this file carried before the shipped package entered
#: the checker's scope and the MRO of every generated union root is unchanged.
#:
#: **To the CHECKER it says the thing the mixin's own docstring says**: the mixin is
#: never used alone -- the emitter writes ``class Root(BranchDispatchMixin,
#: AdCPBaseModel)`` and part 2 below reads ``__pydantic_validator__``, which belongs to
#: the model it is mixed into.  Declaring that attribute on the mixin instead would state
#: a DIFFERENT type for it than ``BaseModel`` does and make every generated union root an
#: incompatible-base error (measured: 345 of them); naming the base states the same one.
if TYPE_CHECKING:
    _MixedInto = BaseModel
else:
    _MixedInto = object


class BranchDispatchMixin(_MixedInto):
    """A union root's base: receiving a payload resolves it to the branch it satisfies.

    D2 makes a ``oneOf``/``anyOf`` root a base plus one subclass per branch, and the
    ROOT'S name binds the base -- so every referrer imports one symbol, and a caller can
    ``isinstance`` a received value against the arm it came back as.  Four parts, and each
    one exists because one of the others does not reach a path.  Each claim below was
    measured on this pydantic pin; the measurement is named beside it.

    **1. :meth:`__get_pydantic_core_schema__` installs the union as the VALIDATOR.**  That
    covers every path pydantic validates *through*: a nested field, a ``TypeAdapter``,
    ``model_validate``.  Overriding ``model_validate`` reaches one of those three, and most
    union roots are nested -- which is where an override leaves a document satisfying no
    branch to parse as a loose base.

    The schema returned is the base's OWN model schema wrapped in a function-wrap
    validator that dispatches to the union, rather than the union itself.  Both validate
    identically; the difference is what the class RENDERS.  A core schema that IS the union
    renders ``{"anyOf": [...]}`` and so states none of the root's own facts -- no ``type``,
    no ``description``, no ``additionalProperties`` -- and the verifier reads those
    off ``model_json_schema()``.  Measured: the union-as-top-schema form reports
    ``missing`` for ``/type`` and ``/description`` on every union root in the bundle, which
    is a model that drops a fact its document states.  A function-wrap takes its JSON
    schema from the schema it wraps, so wrapping the model schema states the root's facts
    and dispatches to the branches, and nothing has to put the document back into the model
    by hand.

    **2. :class:`_Dispatching.__call__` covers ``Base(**data)``**, which no schema can
    reach: ``BaseModel.__init__`` validates with ``self_instance=self``, so the object is
    already allocated when validation runs.  Measured without it: ``Base(kind="b")``
    returns a ``Base`` -- validation passes, the union matched, and the instance is still
    the base -- and pydantic warns ``A custom validator is returning a value other than
    self``.  The metaclass asks the base's own validator, which IS that union, so all five
    paths refuse and resolve identically, in ONE pass.

    **It was ``__new__`` and that position was wrong**, which is measured and not a matter
    of taste: ``__new__`` had to let ``model_construct``, ``copy`` and pickle through --
    all three reach ``cls.__new__(cls)`` with no arguments -- and it separated them from a
    construction by the payload's TRUTHINESS, so every union a branch of which admits
    ``{}`` handed the BASE back from ``Base(**data)`` while the other four paths returned
    the branch.  27 arms of this bundle, enumerated on
    ``adcp-client-python-nui0``.  :class:`_Dispatching` separates them by the ROUTE
    instead, which is the thing that actually differs.

    **3. The base is the class that DECLARES ``_branch_models``**
    (``"_branch_models" not in cls.__dict__``).  A class that inherits it gets its own
    shape back, and that is the whole of subclass support: a branch keeps its own schema,
    and so does a consumer's refinement declared elsewhere
    (``class GetProductsRequest(BuyerRequest, LibraryGetProductsRequest)``).  Membership
    (``cls in cls._branch_models``) is NOT sufficient -- it admits both "is a branch" and
    "is an unrelated subclass", and only the second matters once the schema is being
    replaced.

    **4. The union is the validator and never the serializer.**  Put it in the
    serialization slot and the class has no serializer for an instance of itself: the
    union's serializer matches no branch, falls back to inferring a model, finds the same
    union and recurses.  Measured: ``model_dump_json`` on a base instance raises
    ``PydanticSerializationError: Circular reference detected`` and ``model_dump()``
    silently returns the model INSTANCE instead of a dict.  So the slot carries a wrap
    serializer, and it is set on the schema the wrapper HOLDS -- when the base's own schema
    comes back as a ``definitions`` node the key goes on the node inside it, because a
    ``serialization`` key on a ``definitions`` node is not consulted.

    **What that serializer is, settled 2026-10-27: it dispatches on the instance's own
    class and each class serialises through its own plain model schema**
    (:meth:`_serialise_as_itself`, which carries the three measurements).  A branch
    serialises the branch's fields, a base serialises the base's, and there is no union
    in the slot at all -- no arm to fail to match and nothing to infer, which is why it
    terminates.  The two readings it replaces each lost data in one direction: the
    base's model schema alone dropped a branch's own fields through a base-typed field,
    and the branches' union with that schema last left a base instance matching no arm.

    The branches subclass the base, so they do not exist while the base is being built: the
    hook returns the base's own schema then, and the declaring module calls
    ``model_rebuild(force=True)`` after the branches are defined to install the union.

    Three facts the emitter writes onto the base because they are not recoverable at
    runtime:

    * :attr:`_ROOT_REQUIRED` -- the fields the ROOT requires, as opposed to the ones that
      select a branch.  A combinator refusal reports every absent field with the two kinds
      mixed together and no intersection over those errors separates them.
    * :attr:`_BRANCH_DISCRIMINATOR` -- the property whose ``const`` selects the branch.
      A class holds a ``Literal`` per branch and nothing at runtime says which of the
      branches' shared ``Literal`` fields the DOCUMENT discriminates on; the emitter
      derives it from the branches (§4) and writes the answer.
    * :meth:`_branch_combinator` -- ``anyOf`` or ``oneOf``.  A refusal has to name a JSON
      Schema keyword, and a document satisfying no branch fails each branch at FIELD
      validation, where pydantic reports ``missing`` -- which is not in that vocabulary.
      A method and not a field, for D7's reason: pydantic does not let a model field shadow
      an attribute of the same name, so a document with a property called
      ``_branch_combinator`` would read the wrong one.
    """

    #: The branch classes, assigned by the declaring module after they are defined.
    #: Declared here so an inheriting class does not find it in its OWN ``__dict__``.
    _branch_models: ClassVar[tuple[type[BaseModel], ...]] = ()
    #: The root's own required fields, which a branch refusal must not be blamed on.
    _ROOT_REQUIRED: ClassVar[tuple[str, ...]] = ()
    #: The property whose ``const`` selects the branch, where the branches pin one
    #: (§4's first dispatch source).  DERIVED by the emitter from the branches
    #: themselves -- ``codegen.lower.union.discriminator`` -- and never declared here,
    #: so a branch added upstream moves it.  Empty where the branches pin none, and the
    #: union is then undiscriminated: see :meth:`_branch_adapter`.
    _BRANCH_DISCRIMINATOR: ClassVar[str] = ""
    #: **THE SECOND DISPATCH CARRIER: the KEY SET per branch, where the branches differ
    #: only in which keys are PRESENT** (``adcp-client-python-j0fr``, the owner's
    #: correction of 2026-11-07).  Each entry pairs a branch class's own name with the
    #: :class:`adcp.types._runtime.Presence` clause its node states, in the document's
    #: branch order; empty at every union that dispatches on a key's VALUE.
    #:
    #: **IT IS A SECOND CARRIER AND NOT A WIDENING OF THE FIRST, because the two name
    #: different kinds of thing.**  :attr:`_BRANCH_DISCRIMINATOR` is a PROPERTY name
    #: whose ``const`` selects, and ``Field(discriminator=<name>)`` is pydantic's reading
    #: of exactly that.  Here there is no such property: §5's "the branches differ only
    #: in what is ``required``" case states ``required`` and a ``not`` over ``required``
    #: and nothing else, so no field's value identifies the branch and the thing that
    #: does is the payload's KEY SET.  Writing a key set into a field meant for a
    #: property name would make one slot mean two things, which is the reason
    #: :class:`adcp.types._runtime.ForbiddenGroups` is a kind beside
    #: :class:`adcp.types._runtime.RequiredGroups` rather than a field on it.
    #:
    #: **The PAIRING is explicit and not positional.**  The clause could have travelled
    #: as a tuple parallel to :attr:`_branch_models` -- and it must not, because a
    #: DISTRIBUTING branch contributes several products to that tuple and one clause to
    #: this one (``lower.union._products``), so the two lists are not the same length in
    #: general and a positional read would silently pair a clause with another branch's
    #: class.  The name is what :meth:`_branch_adapter` resolves against
    #: :attr:`_branch_models`, and a name resolving to nothing is an error there rather
    #: than a mis-dispatch here.
    _BRANCH_PRESENCE: ClassVar[tuple[tuple[str, Presence], ...]] = ()
    #: :meth:`_branch_adapter`'s memo, declared rather than only assigned, because the
    #: shipped package is under the checker (``[tool.mypy] files``) and an undeclared
    #: attribute there is an error §14 step 6 does not let an inline suppression answer.
    #: The DEFAULT is what the read at :meth:`_branch_adapter` actually relies on being
    #: absent from a subclass's own ``__dict__``, and a class-body default lands in the
    #: DECLARING class's ``__dict__`` alone -- so a branch still misses the base's memo
    #: and builds nothing of its own, exactly as before this line existed.
    _branch_adapter_cache: ClassVar[TypeAdapter[Any] | None] = None

    @classmethod
    def _branch_combinator(cls) -> str:
        """The document's own union keyword.  The emitter overrides this per base."""
        return "oneOf"

    @classmethod
    def _dispatching(cls) -> bool:
        """Is ``cls`` the base whose shape the union replaces?  See part 3."""
        return bool(cls.__dict__.get("_branch_models"))

    @classmethod
    def _branch_adapter(cls) -> TypeAdapter:
        """A ``TypeAdapter`` over the branches, built once and held on the base.

        Built lazily rather than as a bare ``SchemaValidator`` over the union core schema
        the hook assembles: that schema references the branch models through definitions
        held by the generator that is still running, so building a validator from it raises
        ``SchemaError: definition ... was never filled``.  A ``TypeAdapter`` generates a
        complete schema of its own, once per base.

        **:attr:`_BRANCH_DISCRIMINATOR` is what makes the KEY select the branch.**  §4's
        first dispatch source: where every branch pins one shared property to a distinct
        ``const``, the union carries ``Field(discriminator=<property>)``, so pydantic reads
        that one key and reports against the branch it names instead of reporting one
        ``missing`` per field per branch.  Empty where the branches pin none, and the union
        is then plain -- which is a statement about THIS bundle's unions and not a
        fallback policy: a root whose branches overlap and pin nothing refuses in the
        emitter (``codegen.lower.union.discriminator``) rather than reaching a plain union
        here, because a branch chosen by trying each and keeping the first that validates
        is decided by declaration order rather than by the payload.

        **:attr:`_BRANCH_PRESENCE` is the same guarantee where the SELECTING THING IS A
        KEY SET** (``adcp-client-python-j0fr``).  ``Field(discriminator=)`` names a
        property whose ``const`` selects and there is no such property at a union whose
        branches state ``required`` and a ``not`` over ``required`` alone, so the union
        carries pydantic's CALLABLE discriminator instead: :meth:`_presence_tag` is a
        total function from the payload's key set to a branch name, computed BEFORE any
        branch is tried, so declaration order is never consulted -- which is the
        requirement the const case meets through the key and §4's own sentence for both
        (``docs/plan/architecture.md``: "selection must be a function of the payload, not
        of the order the classes happen to be declared in").

        **A PLAIN UNION IS NOT SOUND HERE, and that is measured rather than preferred.**
        The two readings differ on the payload carrying BOTH keys, which the document
        refuses: the callable refuses it with no tag at every one of the 8 nodes, while a
        plain union's answer depends on ``additionalProperties`` -- a keyword with nothing
        to do with the exclusivity.  Measured over the 8: ``additionalProperties: true``
        at 6 (``core/catchment.json``, ``core/creative-asset.json``,
        ``core/creative-manifest.json``, both ``geo_proximity`` items and
        ``creative/list-creatives-response.json``) and ``false`` at 2 (the two
        ``core/frequency-cap-*-constraints.json``), so a plain union's correctness would
        be a function of that keyword at 6 of 8.

        **The ANNOTATED members are what carry the tag**, which is pydantic's own
        requirement for a callable discriminator and the reason the branch classes are
        subscripted here rather than handed over bare: the tag function answers with a
        name and pydantic needs that name on the member to find it.  Resolved through
        :attr:`_branch_models` by ``__name__``, which is unique module-wide (the emitter's
        own collision check), so :attr:`_BRANCH_PRESENCE`'s names and this base's branch
        classes cannot come apart silently -- a name resolving to nothing raises here.
        """
        got = cls.__dict__.get("_branch_adapter_cache")
        if got is None:
            # ``Union.__getitem__`` and not ``Union[...]``, because the SUBSCRIPT is a
            # type expression to a checker -- it reads ``cls._branch_models`` as the
            # name of a type and reports ``Name "cls._branch_models" is not defined``
            # -- while what is wanted here is the runtime call the subscript compiles
            # to.  ``typing``'s ``_tp_cache`` makes the two the identical object, so
            # this is the same union by identity and not merely an equal one.
            if cls._BRANCH_PRESENCE:
                by_name = {branch.__name__: branch for branch in cls._branch_models}
                tagged = tuple(
                    Annotated[by_name[name], Tag(name)]
                    for name, _ in cls._BRANCH_PRESENCE
                )
                got = TypeAdapter(
                    Annotated[
                        Union.__getitem__(tagged),  # at runtime
                        Discriminator(cls._presence_tag),
                    ]
                )
                cls._branch_adapter_cache = got
                return got
            union = Union.__getitem__(cls._branch_models)  # at runtime
            got = TypeAdapter(
                Annotated[union, Field(discriminator=cls._BRANCH_DISCRIMINATOR)]
                if cls._BRANCH_DISCRIMINATOR
                else union
            )
            cls._branch_adapter_cache = got
        return got

    @classmethod
    def _presence_tag(cls, value: Any) -> str | None:
        """Which branch the payload's KEY SET names, or ``None`` where it names none.

        :attr:`_BRANCH_PRESENCE`'s dispatch, and the whole of it.  Each clause is read by
        :meth:`adcp.types._runtime.Presence.holds` -- the same method
        :class:`adcp.types._runtime.PresenceGroups` reads to enforce the rule this
        emission replaces -- so the branch a payload reaches and the verdict the rule
        would have given are one reading of one clause and cannot disagree.

        **EXACTLY ONE clause, because the document's keyword is ``oneOf``.**  Zero
        clauses holding is a payload no branch describes and two is a payload the
        document refuses for satisfying two; both answer ``None``, which pydantic reports
        as ``union_tag_not_found`` and :meth:`_no_branch` restates in the document's own
        vocabulary (:meth:`_no_clause`).  Nothing is tried and discarded: this is
        computed before any branch validates, so there is no first match and no order.

        **A MODEL INSTANCE answers by its own class**, for the reason
        :meth:`_undetermined`'s mapping screen gives: pydantic validates a base-typed
        field from an already-constructed instance, and that instance has been through
        this dispatch once already.  Its key set is read by
        :func:`adcp.types._runtime.supplied` where it is NOT one of the branches -- a
        consumer's refinement of the base, which has no tag of its own -- so a subclass
        declared elsewhere dispatches on what it was given rather than on its name.

        A value that is neither answers ``None``: the branches of a presence union are
        object classes, so a scalar names no branch, and a refusal is the honest answer
        rather than a guess at one.

        **THE MAPPING ROUTE AND THE MODEL ROUTE READ A ``None`` DIFFERENTLY, AND THAT IS
        KNOWN, MEASURED AND DELIBERATELY LEFT -- IT IS NOT THIS METHOD'S TO CLOSE.**  The
        model route below is :func:`adcp.types._runtime.supplied`'s key set, and that
        function's whole subject is that *"a ``None`` at a null-refusing optional property
        is ABSENT, not present"*; ``frozenset(value)`` says the opposite about the same
        property.  Measured on ``core/creative-manifest.json``, whose branches are
        ``format_id`` XOR ``format_kind``: ``{…, "format_kind": None}`` is TAGGED
        ``CanonicalFormatManifest`` here and the same state as a model is untagged.

        **WHY IT IS NOT CLOSED HERE: THERE ARE THREE READERS OF THIS KEY SET AND ONLY ONE
        OF THEM IS THIS LINE.**  :meth:`_no_clause` and :meth:`_untagged` read it again,
        and :meth:`_no_clause`'s own docstring rests on this line's answer -- *"the kind is
        silent only where exactly one clause holds, and that payload got a tag and never
        reached this method"*.  Dropping the ``None`` here alone was tried and measured:
        the tag goes away, ``_no_clause`` still finds exactly one clause holding, the kind
        is silent, and the method returns a ``ValidationError`` WITH ZERO ROWS -- which
        pydantic reads as no error at all, so a nested ``CreativeManifest`` carrying
        ``format_kind: None`` was ACCEPTED inside
        ``creative/get-creative-delivery-response.json``.  Two SDK clauses record the
        opposite as a decision, with a ``rebuild-plan.md`` §6 citation
        (``tests/test_delivery_manifest_readback.py::test_delivery_refuses_an_explicitly_null_format_kind``),
        so the reading is the owner's to move and the repair is all three readers at once.

        :meth:`_admitted`'s screen does NOT reach a presence union for the same reason it
        does not reach a discriminated one -- *"a callable discriminator computes the branch
        from the payload's key set BEFORE any branch is tried"* -- so the absence reading
        stated there stops at the keyless bases and this line is unchanged by it.
        """
        if isinstance(value, Mapping):
            keys = frozenset(value)
        elif isinstance(value, BaseModel):
            named = {name for name, _ in cls._BRANCH_PRESENCE}
            if type(value).__name__ in named:
                return type(value).__name__
            keys = supplied(value)[0]
        else:
            return None
        held = [name for name, clause in cls._BRANCH_PRESENCE if clause.holds(keys)]
        return held[0] if len(held) == 1 else None

    @classmethod
    def __get_pydantic_core_schema__(cls, source: Any, handler: Any) -> Any:
        own = handler(source)
        if not cls._dispatching():
            return own
        # The branches are generated through the handler so their definitions are
        # registered in the schema this hook is contributing to; the VALIDATOR is the
        # adapter above, which is complete on its own.
        for branch in cls._branch_models:
            handler.generate_schema(branch)
        held = own["schema"] if own["type"] == "definitions" else own
        wrapped = core_schema.no_info_wrap_validator_function(
            lambda value, _handler: cls._dispatch(value),
            held,
            serialization=core_schema.wrap_serializer_function_ser_schema(
                cls._serialise_as_itself, schema=held, info_arg=True
            ),
        )
        return {**own, "schema": wrapped} if own["type"] == "definitions" else wrapped

    @classmethod
    def _serialise_as_itself(cls, value: Any, nested: Any, info: Any) -> Any:
        """§4's fourth mechanic: **a value serialises as what it is.**

        The serialiser dispatches on the INSTANCE'S OWN CLASS and each class serialises
        through its own plain model schema -- settled 2026-10-27, after both of the
        readings the mechanic's old sentence admitted were measured and both lost data.
        An instance of ``cls`` goes through ``nested``, which is the base's own plain
        model schema (the one the wrap validator holds); anything else is a branch or a
        consumer's refinement, and its own class's serialiser IS its own plain model
        schema, because this hook returns ``own`` unchanged for every class that does
        not DECLARE ``_branch_models`` (part 3).

        There is no union in this slot, which is why it terminates: no arm to fail to
        match and nothing to infer.  **Both of the readings it replaces were measured on
        this tree.**  With the base's model schema ALONE in the slot, a branch reached
        through a base-typed field came back as the base's fields and the branch's own
        were dropped silently.  With the branches' union plus that schema, a base
        instance matched no arm -- ``own["type"]`` is ``definitions`` for 12 of the 13
        field-carrying bases, so the base's arm is a ``definition-ref`` the union
        serialiser does not match an instance against -- and the fallback inferred a
        model, found this same class and recursed: ``PydanticSerializationError:
        Circular reference detected``.  A base instance is a legitimate value, because
        ``__new__`` covers ``Base(**data)`` and validates it, so the slot owes it an
        answer rather than treating it as unreachable.

        The branch's serialiser is asked in the MODE and with the flags this call is
        being made in, read off ``info``: a dispatch that dropped them would make
        ``model_dump_json`` of a base-typed field disagree with ``model_dump`` of the
        same value about dates, aliases and excluded keys.  ``exclude``/``include`` are
        not among them -- they are relative to the FIELD being serialised and pydantic
        has already applied this field's own -- which is the one place this dispatch is
        narrower than the schema it replaces.
        """
        if type(value) is cls:
            return nested(value)
        return type(value).__pydantic_serializer__.to_python(
            value,
            mode="json" if info.mode_is_json() else "python",
            by_alias=info.by_alias,
            exclude_unset=info.exclude_unset,
            exclude_defaults=info.exclude_defaults,
            exclude_none=info.exclude_none,
            round_trip=info.round_trip,
            context=info.context,
            serialize_as_any=info.serialize_as_any,
        )

    @classmethod
    def _unfielded_root_required(cls) -> tuple[str, ...]:
        """The names the ROOT requires that this base has NO FIELD for.

        §5's ``required`` row at ROOT beside a union records such a name in
        :attr:`_ROOT_REQUIRED` and declares no field for it, "because a field for either
        would shadow the branches' own typed declaration with whatever the root says
        about it, which is nothing".  The row rests on one premise -- "the branch classes
        hold the fields and their own requiredness is what refuses a payload omitting
        one" -- and where a branch declares the key NOWHERE, nothing refuses and the
        root's ``required`` is silently dropped.

        Measured (``adcp-client-python-82m.24``).  ``media-buy/buy-products-request.json``
        at ``#/anyOf/1/properties/account`` composes ``core/canonical-account-ref.json``
        and restates ``required: [brand, operator]`` over it.  The target declares
        ``brand`` and ``operator`` only inside its own ``/anyOf/1``, so the base
        ``Account`` has neither field and its ``/anyOf/0`` branch -- the ``account_id``
        arm -- declares neither either.  ``Account.model_validate({"account_id": "a1"})``
        therefore resolved to that branch and returned, where the document refuses the
        payload: ``allOf`` INTERSECTS, so an instance at that position carries every
        restated required key.

        **The refusal belongs HERE and not on a branch**, which is the same clause that
        put the names on the base: the root asserts about the instance every branch
        describes, so the fact is the root's whatever branch a payload would reach, and
        reported at the root it names the document's own ``required`` once instead of
        once per branch.

        **Scoped to the names with NO field, and that is what keeps the reporting of
        every other union where it was.**  A name the base DOES declare is already a
        required field there, so pydantic refuses its absence with ``missing`` at its own
        location and a second refusal would only rename the first.
        """
        return tuple(k for k in cls._ROOT_REQUIRED if k not in cls.model_fields)

    @classmethod
    def _dispatch(cls, value: Any) -> Any:
        absent = (
            [k for k in cls._unfielded_root_required() if k not in value]
            if isinstance(value, Mapping)
            else []
        )
        if absent:
            raise cls._required(value, absent)
        try:
            got = cls._branch_adapter().validate_python(value)
        except ValidationError as err:
            raise cls._no_branch(value, err) from None
        return cls._admitted(got, value)

    @classmethod
    def _admitted(cls, got: Any, value: Any) -> Any:
        """**THE BRANCH THE DOCUMENT ADMITS -- WHICH AN ``anyOf`` DECIDES AND DECLARATION
        ORDER DOES NOT.**

        ``adcp-client-python-84a9``, and the owner's ruling of 2026-11-06: *"if the
        discriminator is empty, I believe that's a schema error"*.  Where
        :attr:`_BRANCH_DISCRIMINATOR` is empty there is no key the document guarantees,
        so pydantic selects by a STRUCTURAL FIRST MATCH -- it tries the branches in
        declaration order and keeps the first whose CLASS admits the payload.  A branch
        class may be WIDER than its node (reading 2's declared widenings), so the first
        class that admits can be a branch the DOCUMENT refuses, and the caller would be
        handed an object of a type the document says the payload is not.

        **WHAT THE DOCUMENT IS ASKED IS "ANY BRANCH", NEVER "THE ONE PYDANTIC REACHED
        FIRST".**  An ``anyOf`` admits a payload exactly when SOME branch admits it, so a
        first match landing on a non-admitting branch is a fact about declaration order
        and not about the payload.  Measured on ``core/async-response-data.json`` (46
        branches), with the production screen :func:`_refuse_at` as the instrument:

            {"status": "completed", "message": …, "timestamp": …}   admitted at 15 of 46
            {"errors": [{"code": "NOT_FOUND", …}]}                  admitted at 15 of 46
            {"reason": "APPROVAL_REQUIRED"}                         admitted at 14 of 46

        The document ADMITS all three.  Refusing them refuses what the document accepts,
        which ``docs/plan/final-state.md`` reading 1 forbids -- and it was the second
        largest cause in upstream's behavioural suite at 21 failures, every one of them
        this document and two of its branches.

        So the walk continues: the branches are tried IN DECLARATION ORDER and the first
        whose DOCUMENT admits the payload is the answer.  That is not a second guess, and
        the reason is that the first match already rests on the same criterion -- of the
        228 committed branch payloads of the keyless bases, 46 reach a branch OTHER than
        the one they were drawn from and are KEPT because the document admits them there.
        "First in declaration order among the branches the document admits" was already
        the rule in force for those 46; applying it when the FIRST match is not among
        them is that same rule and not a new one.  A branch whose document admits the
        payload but whose class refuses it is skipped, which is reading 2's narrowing
        reporting itself.

        **AND THE REFUSAL SURVIVES WHERE IT IS THE ONLY TRUE ANSWER**
        (:meth:`_undetermined`): no branch's document admitting the payload is the
        document refusing it, and that is reported rather than answered with a type the
        document denies.

        **THE COMMON PATH COSTS WHAT IT COST.**  One document validation where the first
        match is admissible -- 223 of the 228 -- and the walk runs only on the path that
        previously raised.

        **Asked of a KEYLESS base only.**  With a key, pydantic validates against the one
        branch the key names and the answer is the document's own function of the
        instance; there is nothing selected by order and nothing to re-select.

        **AND A PRESENCE DISPATCH IS NOT KEYLESS** (:attr:`_BRANCH_PRESENCE`,
        ``adcp-client-python-j0fr``).  The premise here is "the branch is selected by a
        STRUCTURAL FIRST MATCH -- pydantic tries the branches in declaration order and
        keeps the first whose CLASS admits the payload".  A callable discriminator
        computes the branch from the payload's key set BEFORE any branch is tried, so
        there is no first match, no declaration order, and the branch the payload reaches
        is the one clause the document says holds -- the same clause
        :class:`adcp.types._runtime.PresenceGroups` would have enforced as a rule.  There
        is nothing selected by order, so the document is not asked.

        **AND ASKED OF A MAPPING ONLY, which is measured and not a precaution.**  A
        branch of an object union is an object class, so a WIRE payload reaching one is a
        mapping -- but pydantic also validates a base-typed field from an already
        constructed MODEL INSTANCE, and the document half grades JSON.  Without this
        guard ``tests/test_emit.py``'s
        ``test_a_union_base_instance_and_a_branch_each_serialise_as_what_they_are``
        refused ``A2UIBoundValueLiteralString(literalString='')`` with
        ``is not of type 'object'`` -- the schema's verdict about a Python object, which is
        a statement about the instrument and not about the payload.  An instance has
        already been through this dispatch once, so there is nothing selected by order on
        that path either.
        """
        if (
            cls._BRANCH_DISCRIMINATOR
            or cls._BRANCH_PRESENCE
            or not isinstance(value, Mapping)
        ):
            return got
        answered = type(got)
        refused = cls._document_refusal(answered, value)
        if refused is None:
            return got
        narrowed: ValidationError | None = None
        for branch in cls._branch_models:
            if branch is answered or cls._document_refusal(branch, value) is not None:
                continue
            try:
                return branch.model_validate(value)
            except ValidationError as err:
                # The document admits the payload HERE and the class does not: reading
                # 2's declared narrowing, reporting itself.  The next admissible branch
                # is asked -- and the FIRST such refusal is kept, because if none
                # answers it is the only true account of why this union refused.
                if narrowed is None:
                    narrowed = err
                continue
        #: **A BRANCH WHOSE DOCUMENT ADMITS AND WHOSE CLASS NARROWS IS THE REFUSAL, AND
        #: :meth:`_undetermined` IS NOT ABOUT IT.**  That method's own premise is "no
        #: branch's document admits this payload", and it is printed in the sentence a
        #: caller gets; where this loop skipped a branch at the ``except`` above, the
        #: premise is FALSE -- one branch's document admits, and the thing refusing is a
        #: narrowing reading 2 declared.
        #:
        #: Measured on ``compliance/task-completion-data.json#`` with the witness
        #: ``codegen.verify.witness.Construction.admits`` builds at it:
        #:
        #:     {"cache_scope": "public", "products": [], "status": "submitted",
        #:      "targeting_resolution": {"brief_targeting":
        #:          {"property_list": {"agent_url": "urn:ietf:rfc:3986", "list_id": "a"}}}}
        #:
        #: The document ADMITS it, at ``#/anyOf/0`` (``GetProductsCompletion``), whose
        #: class refuses the URN at ``format: uri`` -- ``AdCPUrl``'s accepted narrowing,
        #: DECLARED, and that branch's own pair grades ``admits=pass`` on the declaration.
        #: What a caller got instead was ``anyOf`` at ``loc=()`` saying *"no branch's
        #: document admits this payload; the branch that matched is #/anyOf/1
        #: (GetSignalsCompletion), which the document refuses: 'signals' is a required
        #: property"* -- a sentence about a branch the payload was never selected into,
        #: naming a key that is not the fault, at a position that is not the fault's, with
        #: the one true cause nowhere in it.
        #:
        #: Three pairs of ``verdicts.tsv`` read ``admits=fail:model_refused_admitted`` on
        #: that bare ``anyOf`` -- this document and the two
        #: ``compliance/comply-test-controller-request.json`` nodes that reference it --
        #: while every sibling row discharged against the same declaration.  The harness
        #: is not working around a message there (``harness._refusal_cause``'s rule is
        #: that the cause is pydantic's own ``type``): the type genuinely was the
        #: combinator's, because this arm threw the branch's error away.
        if narrowed is not None:
            raise cls._narrowed_branch(narrowed)
        raise cls._undetermined(answered, value, refused)

    @classmethod
    def _document_refusal(cls, branch: type, value: Any) -> ValidationError | None:
        """The branch's DOCUMENT asked about ``value``: its refusal, or ``None``.

        **The REASON is the document's, at the branch's own pointer**, read by the
        production schema half (:func:`_refuse_at`) and not by a second reading written
        here, so the sentence a caller gets is the sentence ``strict_validate`` on that
        very class gives.  ``None`` both where the document admits the payload and where
        the branch names no document -- a branch with no ``__adcp_schema__`` states
        nothing to ask, and a refusal written here would be this method's own opinion.

        **AN EXPLICIT ``None`` IS READ AS ITS KEY'S ABSENCE AS WELL AS AS A JSON ``null``,
        AND THE BRANCH IS ADMITTED WHERE THE DOCUMENT ADMITS EITHER.**  This SDK's own rule
        is that a ``None`` at an OPTIONAL property is absence -- §2's dump row omits it, the
        annotation is a plain ``T | None``, and :func:`adcp.types._runtime.supplied` drops it
        from the key set a document RULE is asked about -- while the screen handed the raw
        mapping to ``jsonschema``, which has one reading of ``None`` and it is ``null``.  So
        identical state got opposite verdicts, measured at ``3f38af631``:

            AssetVariant(asset_type="image", url=…, width=1, height=1)
                -> AssetVariantImage
            AssetVariant(asset_type="image", url=…, width=1, height=1, format=None)
                -> refused, "None is not of type 'string'"

        and the second dumps to the first, so the union refused a payload its own dump is
        valid for -- the SAME defect ``supplied``'s docstring records at the RULE layer
        (``core/wholesale-feed-webhook.json``, three failures), at the SCREEN.

        **THE TWO READINGS ARE NOT ALTERNATIVES TO CHOOSE BETWEEN: §2 ALREADY DECIDED IT PER
        PROPERTY, AND THIS SCREEN HAS NO PROPERTY.**  :func:`omits_null` is "a ``None`` here
        is absence" (optional, document refuses ``null``) and :func:`omits_none` is "a
        ``None`` here is a value the document states" (the 171 fields carrying
        :data:`OmittedWhenNone`); a REQUIRED property keeps its ``null``, which
        ``base._the_absence_rule`` does and this does not undo.  The screen is asked about a
        raw mapping before any branch is chosen, so it has no ``FieldInfo`` to read the
        marker off -- and asking the DOCUMENT under both readings resolves the same split
        from the same source: where the property's document admits a ``null`` the as-given
        reading answers, where it refuses one only the absence reading can, and where the
        property is required the absence reading says ``required`` and both refuse.

        **MONOTONE, which is what keeps the before/after diff one-directional**: the second
        question is asked only after the first refused, so no branch admitted before this
        stops being admitted, and the refusal REPORTED is still the as-given one -- the
        sentence every existing clause grades is unchanged.

        **AND IT CANNOT ADMIT A PAYLOAD A RULE REFUSES, which is the one place the
        document-level reading is wider than the per-field marker.**  A presence-keyed rule
        over a null-ADMITTING property would fire under the as-given reading and not under
        the absence one.  :meth:`_dispatch` has already run
        ``_branch_adapter().validate_python(value)`` before :meth:`_admitted` asks this, and
        that pass runs :meth:`RuleBound._enforce_adcp_rules` on the branch -- which reads
        presence through :func:`adcp.types._runtime.supplied`, the marker-correct reader.  So
        the rule layer still answers, with the marker, and this screen only decides WHICH
        BRANCH a construction lands in.

        **``strict_validate`` IS UNTOUCHED.**  It grades a WIRE payload, where a JSON
        ``null`` is a value somebody wrote; the absence rule is about a PYTHON ``None`` this
        SDK puts nowhere on the wire (``adcp.types.base.is_no_explicit_null``'s note at the
        marker's removal).  This method is reached only from :meth:`_admitted`, so the
        reading stops at the branch screen.
        """
        ref = branch.__dict__.get("__adcp_schema__") or getattr(
            branch, "__adcp_schema__", None
        )
        if ref is None:
            return None
        try:
            _refuse_at(ref, _with_the_pins_it_supplies(branch, value), branch.__name__,
                       module=branch.__module__)
        except ValidationError as err:
            if not _holds_an_explicit_none(value):
                return err
            try:
                _refuse_at(
                    ref,
                    _without_its_absent_keys(value),
                    branch.__name__,
                    module=branch.__module__,
                )
            except ValidationError:
                return err
            return None
        return None

    @classmethod
    def _narrowed_branch(cls, err: ValidationError) -> ValidationError:
        """The refusal of the branch whose DOCUMENT admits the payload, re-raised as ours.

        Reached from :meth:`_admitted` where a branch the document admits was skipped
        because its CLASS refused -- reading 2's declared narrowing -- and no later branch
        answered.  The branch's refusal is then the whole of why this union refused, so it
        is the refusal to report: :meth:`_undetermined`'s sentence is about the structural
        first match, which is a branch the payload was never selected into, and its
        premise ("no branch's document admits this payload") is not true on this path.

        **LOSSLESS, THROUGH :meth:`_line_error`, so the CAUSE survives and not just the
        sentence.**  ``url_parsing`` at ``('targeting_resolution', 'brief_targeting',
        'property_list', 'agent_url')`` is what a consumer's ``except`` logic over
        ``error["type"]`` needs and what ``harness._NARROWED_CAUSES`` matches a
        ``NARROWED`` declaration against; a combinator row typed ``anyOf`` with the cause
        inside ``msg`` serves neither (``adcp-client-python-vwgs``).  Every row of the
        branch's report comes across, at the branch's own ``loc`` -- which is a position in
        the caller's own payload, because the document admits the payload there.

        **THE TITLE IS OURS AND THE ROWS ARE THE BRANCH'S**, which is :meth:`_agreed`'s
        arrangement for the same reason: the object a caller called is this base, so the
        error names it, while the rows stay the branch's own rather than being renamed into
        a vocabulary the document does not use.

        ``reading`` names this arm for :meth:`_no_branch`'s reason -- every reading of
        these refusals has at some point been attributed by inference from the error's
        SHAPE, and three of them have been wrong.
        """
        return ValidationError.from_exception_data(
            cls.__name__,
            [
                cls._line_error(
                    {**row, "ctx": {**(row.get("ctx") or {}), "reading": "narrowed_branch"}}
                )
                for row in err.errors()
            ],
        )

    @classmethod
    def _undetermined(
        cls, answered: type, value: Any, refused: ValidationError
    ) -> ValidationError:
        """**NO BRANCH'S DOCUMENT ADMITS THE PAYLOAD**, reported at the document's pointer.

        Reached only when :meth:`_admitted`'s walk found no admissible branch, so the
        document refuses the payload at every one of them -- which is an ``anyOf``
        refusing it.  The sentence names the branch the STRUCTURE matched, because that is
        the branch a caller would otherwise have been handed, and quotes the document's
        own refusal there.

        **AND "NO ADMISSIBLE BRANCH" MEANS NO BRANCH THE DOCUMENT ADMITS -- NOT "NO BRANCH
        ANSWERED".**  The two came apart on the one path the sentence above is false for: a
        branch the document admits whose CLASS narrows is skipped by that walk and used to
        arrive here, where this message asserts the opposite of what the document says.
        :meth:`_narrowed_branch` is that path and it is taken first, so the premise printed
        here holds whenever it is printed.  Measured at three pairs of ``verdicts.tsv``;
        the reason is at :meth:`_admitted`'s own call site.

        **AND THE POSITION IS THE DOCUMENT'S TOO** (``adcp-client-python-jgsf``).  The
        message is an asset -- it names the branch, the absent discriminator and the
        document's own sentence -- and that is exactly why it was allowed to carry
        ``loc=()`` for as long as it did.  **A good sentence is not a location.**  A
        caller handed "no branch is determined" with an empty ``loc`` is no better off
        than one handed a type error with an empty ``loc``: ``core/error.json``'s
        ``Error.field`` is derived from the ``loc`` and is empty either way.  The
        document half already reports the pointer it refuses at
        (``_refuse``'s ``tuple(e.absolute_path)``), so the refusal is raised AT it.

        **AND THE ROW IS THE ONE THE PAYLOAD CAN BE LOOKED AT, WHICH IS :meth:`_present`'S
        OWN SCREEN AND NOT A SECOND READING.**  The document refuses this payload at EVERY
        branch, so the branch the structure matched reports more than one row: its own
        ``required`` for a key the payload does not carry, and the fault every branch
        agrees on.  ``errors()[0]`` is the document's order and not a ranking, so which of
        those came first was an accident of the matched branch -- and a ``required`` for an
        ABSENT key locates nothing in the caller's own document, which is the whole of
        :meth:`_present`'s argument and the reason :meth:`_common_position` screens the
        same rows the same way.  So the first row naming a position the payload actually
        HAS is the one reported, and ``errors()[0]`` stands where no row does (the
        required-group case, at the object itself).

        **MEASURED, AND IT IS THE PINNED DEFAULT THAT MADE IT VISIBLE**
        (``verdicts/a-pinned-default-is-the-documents-own.md``).
        ``media-buy/proposal-refinement.json#/oneOf/1/anyOf/5`` requires
        ``remove_media_buy_frequency_cap``, which the document pins to ``true``, so its
        CLASS now admits a payload omitting it and the structural first match moved there
        from ``#/oneOf/1/anyOf/0``.  Both branches' document refusals carry
        ``'0' is not of type 'number'`` at ``('constraints', 'total_budget', 'min')`` and
        only the new one carries a root ``required`` first, so the position a consumer got
        fell from that field to ``()`` with no branch, no document and no class having
        changed what they accept.  The row is chosen here rather than left to the order
        because the order is the one thing that is not an obligation.
        """
        ref = answered.__dict__.get("__adcp_schema__") or getattr(
            answered, "__adcp_schema__", None
        )
        rows = refused.errors()
        why = next(
            (row for row in rows if row["loc"] and cls._present(value, tuple(row["loc"]))),
            rows[0],
        )
        where = f"{ref.document}{ref.pointer} " if ref is not None else ""
        return ValidationError.from_exception_data(
            cls.__name__,
            [
                InitErrorDetails(
                    type=PydanticCustomError(
                        cls._branch_combinator(),
                        "{detail}",
                        {
                            "detail": (
                                f"this union states no discriminator its document "
                                f"guarantees, so the branch is selected by structure, and "
                                f"no branch's document admits this payload; the branch "
                                f"that matched is {where}({answered.__name__}), which the "
                                f"document refuses: {why['msg']}"
                            )
                        },
                    ),
                    loc=tuple(why["loc"]),
                    input=value,
                )
            ],
        )

    @classmethod
    def _required(cls, value: Any, absent: Sequence[str]) -> ValidationError:
        """``required`` at each absent key's own location: the document's own keyword.

        One construction, read by :meth:`_dispatch`'s own screen and by
        :meth:`_no_branch`'s root-required arm, so the two cannot come to report the same
        document fact two different ways.
        """
        return ValidationError.from_exception_data(
            cls.__name__,
            [
                InitErrorDetails(
                    type=PydanticCustomError(
                        "required",
                        "{detail}",
                        #: ``reading`` for :meth:`_no_branch`'s reason -- see its
                        #: ``agreed`` reading.
                        {"detail": f"{key!r} is a required property", "reading": "root_required"},
                    ),
                    loc=(key,),
                    input=value,
                )
                for key in absent
            ],
        )

    #: Pydantic's own labels for a union member and for a wrapped validator, which are
    #: RENDERINGS OF OUR MACHINERY and not positions in the payload.
    #:
    #: **A ``loc`` IS A WIRE FACT, so a segment naming a lambda is a defect in the wire.**
    #: ``core/error.json`` types ``Error.field`` as a JSONPath-lite pointer derived from the
    #: pydantic ``loc``, and a missing ``width`` inside a creative manifest reported::
    #:
    #:     ('assets', 'hero', 'function-wrap[<lambda>()]', 'width')
    #:
    #: which a consumer serialises as ``assets.hero.function-wrap[<lambda>()].width`` -- a
    #: path naming nothing in the document and nothing a caller can edit.  The lambda is
    #: :meth:`__get_pydantic_core_schema__`'s dispatch wrapper and the ``function-after`` is
    #: ``RuleBound._enforce_adcp_rules``; both sit between the caller's key and the field,
    #: so dropping them leaves the path the payload actually has.
    _INTERNAL_LOC = ("function-wrap[", "function-after[", "function-before[", "function-plain[")

    @classmethod
    def _wire_loc(cls, loc: tuple[Any, ...]) -> tuple[Any, ...]:
        """``loc`` with our own machinery's rendered names dropped."""
        return tuple(
            part
            for part in loc
            if not (isinstance(part, str) and part.startswith(cls._INTERNAL_LOC))
        )

    @classmethod
    @classmethod
    def _aimed_at(cls, value: Any, err: ValidationError) -> list[ErrorDetails] | None:
        """The one branch whose PINNED VALUES the payload matches, reported alone.

        **A UNION CAN BE KEYED ON A COMBINATION OF FIELDS EVEN WHERE NO SINGLE FIELD IS A
        DISCRIMINATOR**, and that is this method's whole subject.
        ``codegen.lower.union.discriminator`` requires one property to be SHARED, DISTINCT
        and GUARANTEED PRESENT across every branch, and ``media-buy/get-products-response
        .json`` fails the first clause twice: ``GetProductsUnchanged`` is keyed on
        ``unchanged`` and ``GetProductsResponseSubmitted`` pins nothing, so ``status`` is
        not a discriminator however clearly the other four pin it.  That derivation is
        right -- a discriminator is a TOTAL function from the instance to one branch, and
        these two branches leave it undefined.

        **BUT REPORTING A REFUSAL NEEDS NO TOTALITY.**  It needs only the branch the caller
        was writing, and the pins say which: a payload carrying ``status: "completed"``
        matches ``GetProductsSuccess``'s pin and no other branch's, so it is the one branch
        whose complaint a caller can act on.  Measured on one missing ``cache_scope``::

            before   8 errors over 6 branches, 5 of them about branches the caller never
                     meant: "#/oneOf/1 (GetProductsRejectedResponse): Field required" for
                     `reason`, "#/oneOf/2 (GetProductsFailed): Field required" for `errors`
            after    1 error -- cache_scope, at GetProductsSuccess

        **THE PINS ARE A COMBINATION AND NOT ONE KEY**, which is the generalisation the
        owner asked for: :func:`the_pins` answers a MAPPING per branch, so a branch keyed on
        two values (``{"unchanged": True, "cache_scope": …}``) is matched on both, and a
        branch is the answer only where EVERY pin it states is present in the payload with
        that value.  Where several branches match, or none does, there is no single branch
        to name and ``None`` sends the refusal back to the intersection.

        **IT NARROWS THE REPORT AND NEVER THE ACCEPTED SET.**  Every branch has already
        refused by the time this runs -- it is reached from :meth:`_no_branch`, after
        ``_branch_adapter().validate_python`` raised -- so no payload is admitted or refused
        differently.  What changes is which of the refusals a caller is shown, and a row
        that names the branch it came from is strictly more informative than six that do
        not.
        """
        if not isinstance(value, Mapping):
            return None
        matched = [
            branch
            for branch in cls._branch_models
            if (pinned := the_pins(branch))
            and all(key in value and value[key] == want for key, want in pinned.items())
        ]
        if len(matched) != 1:
            return None
        #: Pydantic labels each member of an untagged union with its own rendered name --
        #: ``function-after[_enforce_adcp_rules(), GetProductsSuccess]`` -- so the branch is
        #: found by its class name INSIDE that label and never by an index into
        #: ``_branch_models``: the two agree today and the label is what the rows carry.
        word = matched[0].__name__
        rows = [
            row
            for row in err.errors()
            if len(row["loc"]) > 1 and word in str(row["loc"][0])
        ]
        return [{**row, "loc": cls._wire_loc(tuple(row["loc"][1:]))} for row in rows] or None

    @classmethod
    def _agreed(cls, err: ValidationError) -> list[ErrorDetails]:
        """The refusals EVERY branch reports, at the position the branch reports them.

        ``adcp-client-python-jgsf``.  An ``anyOf`` refuses a payload exactly when every
        branch refuses it, so the branches' reports are not alternatives to choose
        between: **their INTERSECTION is the document's own refusal** and their
        difference is each branch's own requiredness.  Measured on
        ``core/create-media-buy-request.json``'s three branches with
        ``packages[0].targeting_overlay.geo_countries = [123]``: all three report
        ``string_type`` at ``('packages', 0, 'targeting_overlay', 'geo_countries', 0)``,
        and two add ``missing`` for the fields only they require
        (``total_budget``/``budget_allocation``, ``proposal_id``/``total_budget``).  The
        intersection is the one ``string_type``, which is the error upstream's own class
        raises for the same payload at the same pointer.

        **The BRANCH LABEL is the first segment and it is dropped, because it is pydantic's
        word and not the document's.**  A plain union prefixes each arm's errors with
        that arm's label -- here ``function-after[_enforce_adcp_rules(), <Branch>]`` --
        and the rest of the ``loc`` is the document's own pointer below the union's
        position.  So the arms are read off ``loc[0]`` and the agreement is computed over
        ``loc[1:]``.  A row with an EMPTY ``loc`` names no arm, so nothing can be
        attributed and this answers with nothing rather than guessing.

        **Agreement is a MULTISET and not a set**, measured: a native-JSON request with a
        repeated key reports the same ``(loc, type, msg)`` more than once per arm, and
        intersecting as sets would silently keep one.  Each key's multiplicity is the
        MINIMUM over the arms, and the rows come back in the FIRST arm's own order --
        which is the order the document's properties were validated in, and the order
        upstream's report carries.

        **ONLY THE POSITIONS BELOW THE UNION'S OWN, and that is what keeps the
        combinator's vocabulary where :meth:`_no_branch` argues it belongs.**  An
        agreement whose stripped ``loc`` is EMPTY is an agreement at the union's own
        position -- every arm saying "this is not an object of mine" and nothing about
        where -- and the combinator already says exactly that, in the document's keyword,
        at that same position.  So those rows are dropped here and :meth:`_no_branch`
        falls through to the keyword; what this method answers with is a pointer the
        branches locate BELOW the union, which is the thing the keyword cannot carry.

        **THE NUMBER OF BRANCHES IS NOT CONSULTED, deliberately.**  An earlier draft
        required ``len(arms) == len(cls._branch_models)`` before intersecting, and the
        condition is both unnecessary and the wrong shape: this method is only reached
        once the adapter has refused, which means every arm refused and every arm
        reported, and an intersection over MORE groups than there are branches -- a
        report that labels one arm twice -- can only make the result smaller.  A
        requirement that every union refusal names its position may not be conditional on
        a branch count.

        **AND BEFORE THE INTERSECTION, THE BRANCH THE PAYLOAD AIMED AT** -- which is what
        :meth:`_aimed_at` answers and the reason it had to exist.  The intersection keys on
        ``(loc, type, msg)``, so two branches refusing ``status`` at the same position with
        *"should be 'rejected'"* and *"should be 'failed'"* intersect to NOTHING, every
        branch's report survives, and one missing ``cache_scope`` was reported as eight
        errors naming all six branches.  A caller cannot act on that: five of the six
        branches are not the one they were writing.
        """
        arms: dict[Any, list[ErrorDetails]] = {}
        for row in err.errors():
            if not row["loc"]:
                return []
            arms.setdefault(row["loc"][0], []).append(row)

        def tally(part: Sequence[ErrorDetails]) -> dict[tuple[Any, ...], int]:
            out: dict[tuple[Any, ...], int] = {}
            for row in part:
                key = (tuple(row["loc"][1:]), row["type"], row["msg"])
                out[key] = out.get(key, 0) + 1
            return out

        parts = list(arms.values())
        shared = tally(parts[0])
        for part in parts[1:]:
            other = tally(part)
            shared = {k: min(n, other[k]) for k, n in shared.items() if k in other}
        agreed: list[ErrorDetails] = []
        for row in parts[0]:
            below = tuple(row["loc"][1:])
            key = (below, row["type"], row["msg"])
            if shared.get(key):
                shared[key] -= 1
                if below:
                    agreed.append({**row, "loc": cls._wire_loc(below)})
        return agreed

    #: How many branch reasons a refusal carries before it says how many it dropped.
    #:
    #: **A CAP WITH THE COUNT SAID, because a silent truncation reads as "that was all of
    #: it".**  ``MCPWebhookPayload`` has 46 branches and several rows each, and 46 arms'
    #: worth of reasons is a wall rather than a message -- which is the same thing
    #: :meth:`_agreed`'s intersection reading is for at that class.  Four is the branch
    #: count of the widest union this is the answer for in practice (3 at
    #: ``CreateMediaBuyRequest``, 2 at ``PostalArea``), so it truncates nothing the
    #: measured population needs and bounds the 46-branch case.
    _BRANCH_REASONS: ClassVar[int] = 4

    @classmethod
    def _each_branchs_reason(cls, err: ValidationError) -> list[InitErrorDetails]:
        """Each branch's OWN reason, attributed to the branch its DOCUMENT names.

        **Reached only where :meth:`_agreed` answered nothing**, which is the case that
        method's reading does not cover: an ``anyOf`` refuses when every branch refuses, so
        the intersection IS the document's refusal -- and where the branches share no
        position the intersection is empty and there is still a whole truth to tell.  It is
        not a guess between alternatives: *no branch admits, and here is what each one
        wanted*.  Pydantic's native ``anyOf`` reports exactly this; the collapse was ours.

        **THE SIGNATURE OF THE DEFECT WAS THAT A MORE COMPLETE PAYLOAD GOT A WORSE ERROR.**
        Measured on ``media-buy/create-media-buy-request.json``: a payload also missing
        ``idempotency_key``, ``brand``, ``start_time`` and ``end_time`` reported FOUR
        useful rows, because those four are required by all three branches and the
        intersection is non-empty.  Supply them and the message collapsed to the bare
        combinator row.

        **THE ATTRIBUTION IS THE DOCUMENT'S POINTER AND THE CLASS'S NAME**, so a reader can
        go to the node -- ``#/anyOf/1 (ExplicitPackagesWithSellerOptimizedAllocation)``.
        The arm is matched to its branch by the CLASS NAME pydantic puts in the label
        (``function-after[_enforce_adcp_rules(), <Branch>]``), not by position: a report
        that labels one arm twice would otherwise shift every attribution after it.  An arm
        this cannot resolve keeps its rows with no prefix rather than being dropped, because
        a reason with no branch name is still a reason.

        **AND THE ``loc`` IS THE BRANCH'S OWN, below the arm label.**  That is what makes
        ``core/error.json``'s ``Error.field`` derivable again, which is the half
        ``adcp-client-python-jgsf`` says a good sentence does not substitute for -- and the
        bare row had neither.
        """
        named: dict[str, tuple[str, str]] = {}
        for branch in cls._branch_models:
            ref = branch.__dict__.get("__adcp_schema__")
            named[branch.__name__] = (
                ref.pointer if ref is not None else "", branch.__name__
            )
        arms: dict[Any, list[ErrorDetails]] = {}
        for row in err.errors():
            if not row["loc"]:
                return []
            arms.setdefault(row["loc"][0], []).append(row)
        if len(arms) < 2:
            return []
        out: list[InitErrorDetails] = []
        shown = 0
        dropped_arms = 0
        dropped_rows = 0
        for label, rows in arms.items():
            if shown >= cls._BRANCH_REASONS:
                dropped_arms += 1
                dropped_rows += len(rows)
                continue
            where = next(
                (named[name] for name in named if name and name in str(label)), None
            )
            shown += 1
            for row in rows:
                below = tuple(row["loc"][1:])
                detail = row["msg"]
                if where is not None:
                    detail = f"{where[0]} ({where[1]}): {detail}"
                out.append(
                    InitErrorDetails(
                        type=PydanticCustomError(
                            cls._branch_combinator(),
                            "{detail}",
                            # **THE BRANCH'S OWN ERROR TYPE RIDES IN `ctx`, STRUCTURALLY**
                            # (`adcp-client-python-vwgs`).  `detail` is prose for a human
                            # and it was the ONLY thing carried, so every union refusal
                            # reached a reader as `type == "oneOf"` with the real cause --
                            # `url_parsing`, `missing`, `literal_error` -- buried in a
                            # message.  Measured: `AdCPAgentsAuthorization.model_validate(
                            # {"authoritative_location": "https://"})` raised two errors
                            # both typed `oneOf`, and the cause (no host) appeared nowhere
                            # else.
                            #
                            # Two readers are unblocked and the IMPORTANT one is the
                            # consumer: `except` logic over `error["type"]` could not tell
                            # a bad URL from a missing key, which is backwards for the
                            # field whose purpose is to be matched on.  The second is the
                            # verifier -- `harness._refusal_cause`'s rule is "the CAUSE is
                            # pydantic's own error `type` and never a substring of the
                            # message", so it could not work around this and should not
                            # try.  `branch_type` IS that string, carried rather than
                            # rendered.
                            #
                            # The combinator type is UNCHANGED and still right: where the
                            # branches share no position the refusal genuinely is the
                            # combinator's (`adcp-client-python-xuh7` fixed the worse
                            # version, a bare row with "no keyword, no position, no
                            # sentence", at 29 refusals).  This adds the machine-readable
                            # half beside the sentence.
                            {
                                "detail": detail,
                                "branch_type": row["type"],
                                "branch": where[1] if where is not None else str(label),
                                #: Which READING of :meth:`_no_branch` produced this
                                #: row.  See the ``agreed`` reading for why it travels.
                                "reading": "per_branch",
                            },
                        ),
                        loc=below,
                        input=row["input"],
                    )
                )
        if dropped_arms:
            out.append(
                InitErrorDetails(
                    type=PydanticCustomError(
                        cls._branch_combinator(),
                        "{detail}",
                        {
                            "detail": (
                                f"and {dropped_arms} more of this union's "
                                f"{len(cls._branch_models)} branches refused, with "
                                f"{dropped_rows} further reasons not shown"
                            )
                        },
                    ),
                    loc=(),
                    input=None,
                )
            )
        return out

    @classmethod
    def _present(cls, value: Any, loc: Sequence[int | str]) -> bool:
        """Does ``value`` actually HAVE the position ``loc`` names?

        The screen :meth:`_common_position` applies, and the whole of why it has a
        position to report at all.  A branch's ``missing`` names a key the payload does
        not carry: it is a statement about what is ABSENT and so locates nothing in the
        caller's own document, while a branch's ``string_type`` names a key the caller
        DID send and is a position they can go and look at.  Walked rather than tested
        with a pointer library, because a ``loc`` is a mapping key or a list index and
        those are the only two steps there are.
        """
        at = value
        for step in loc:
            if isinstance(at, Mapping):
                if step not in at:
                    return False
                at = at[step]
            elif isinstance(at, (list, tuple)) and isinstance(step, int):
                if step >= len(at):
                    return False
                at = at[step]
            else:
                return False
        return True

    @classmethod
    def _common_position(cls, value: Any, err: ValidationError) -> tuple[int | str, ...]:
        """The deepest position in the PAYLOAD that every reported refusal lies at or under.

        The combinator's own ``loc``, and the second half of ``adcp-client-python-jgsf``:
        a refusal that names a keyword rather than a branch's error still owes the caller
        a position.  Where :meth:`_agreed` finds no error the arms SHARE they may still
        agree on a PREFIX -- every arm faulting somewhere under ``('packages', 0)`` for
        different reasons -- and the combinator reported there is strictly more than the
        combinator reported at the union.

        **AND THE ROWS THAT NAME NOTHING THE PAYLOAD HAS ARE NOT IN THE PREFIX, which is
        the difference between a position and ``()``.**  Measured on
        ``a2ui/bound-value.json``, a four-branch ``oneOf`` of four alternative keys:
        ``{"path": <not a string>}`` makes the ``path`` arm report ``string_type`` at
        ``('path',)`` and each of the other three report ``missing`` for ITS own key --
        ``literalString``, ``literalNumber``, ``literalBoolean`` -- none of which the
        payload carries.  A prefix over all four is ``()``, and a prefix over the rows
        that name a position the payload actually HAS is ``('path',)``, which is where the
        caller's document and the document disagree.  **It is not a guess at which branch
        they meant**, which reading 3 forbids and :meth:`_undetermined` refuses to make:
        no branch is chosen and no object is returned, and the only claim is about where
        to look.  Measured over the branch positions the committed floor answers for,
        this screen is what takes 200 of them from ``()`` to a named position.

        ``()`` where nothing survives the screen, and that is the honest answer rather
        than a fallback: a payload every arm refuses for a key it does not carry is at
        fault as a WHOLE OBJECT -- ``core/create-media-buy-request.json``'s three
        required groups, satisfied by none -- and the object's own position is where
        upstream's own group validator reports it too.  Pydantic prefixes whatever path
        the dispatch was reached through onto it, so a nested union still tells a caller
        which field of theirs refused.

        **AND IT IS THE POSITIONS EVERY BRANCH COMPLAINS ABOUT, not every position any arm
        complains about** -- which is :meth:`_agreed`'s rule with the type and the message
        dropped, and it is what a ``oneOf`` of mutually exclusive keys needs.  Measured on
        ``a2ui/bound-value.json#/oneOf/4``, the arm admitting BOTH ``literalString`` and
        ``path``, with ``path`` broken: the both-keys arm reports ``string_type`` at
        ``('path',)``, the ``literalString``-only arm reports ``extra_forbidden`` at
        ``('path',)``, and the ``path``-only arm reports both that and
        ``extra_forbidden`` at ``('literalString',)``.  Every arm names ``('path',)`` and
        only one names ``('literalString',)``, so a prefix over the ROWS is ``()`` and the
        position every arm agrees on is ``path`` -- which is the one the caller broke.
        The arms disagree about the KEYWORD there, which is why :meth:`_agreed` passes it
        by and the combinator answers.

        **A TAG ERROR IS THE DISCRIMINATOR'S OWN POSITION, and that is the one case read
        off the class rather than off the report.**  ``union_tag_not_found`` and
        ``union_tag_invalid`` (:data:`_TAG_ERRORS`) are pydantic's two statements about
        the discriminating KEY rather than about a branch, and it reports them at the
        union with no position: the key is absent, or its value names no branch.  The key
        is :attr:`_BRANCH_DISCRIMINATOR` and the emitter wrote it there, so the position
        is exact and nothing is inferred -- measured on
        ``account/list-account-changes-response.json``, where a ``status`` that is not a
        string took the refusal from ``()`` to ``('status',)``.

        **AN BRANCH WITH NOTHING TO SAY ABOUT WHAT WAS SENT DOES NOT VOTE**, which the
        screen above makes true by construction: an arm whose every complaint is a
        ``missing`` for a key the payload does not carry contributes no position, so it
        neither names one nor vetoes the one the other arms agree on.  The alternative --
        letting it empty the intersection -- would put every union whose branches are
        alternative REQUIRED GROUPS back at ``()``, including the ones where the arms do
        agree about a field the caller broke.  Where NO arm has a present position the
        answer is ``()`` and that is the required-group case, reported at the object.

        The arm label is dropped before any of this, for :meth:`_agreed`'s reason.
        """
        rows = err.errors()
        if cls._BRANCH_DISCRIMINATOR and any(r["type"] in _TAG_ERRORS for r in rows):
            return (cls._BRANCH_DISCRIMINATOR,)
        arms: dict[Any, set[tuple[int | str, ...]]] = {}
        for row in rows:
            if not row["loc"]:
                return ()
            below = tuple(row["loc"][1:])
            if cls._present(value, below):
                arms.setdefault(row["loc"][0], set()).add(below)
        if not arms:
            return ()
        parts = list(arms.values())
        shared = set(parts[0]).intersection(*parts[1:])
        prefix: tuple[int | str, ...] | None = None
        for position in sorted(shared, key=lambda p: [str(s) for s in p]):
            if prefix is None:
                prefix = position
                continue
            keep = 0
            while keep < min(len(prefix), len(position)) and prefix[keep] == position[keep]:
                keep += 1
            prefix = prefix[:keep]
        return prefix or ()

    @classmethod
    def _line_error(cls, row: ErrorDetails) -> InitErrorDetails:
        """One reported error, back in the form ``from_exception_data`` takes.

        Lossless, and that is what it is for: :meth:`_agreed`'s rows are a BRANCH'S own
        errors and the dispatch re-raises them rather than renaming them, so ``type``,
        ``msg``, ``ctx``, ``input`` and ``url`` all have to come back out the way they
        went in.  Verified by round-trip over the kinds the suite's unions actually
        report -- ``string_type``, ``missing``, ``string_too_short``,
        ``string_pattern_mismatch``, ``extra_forbidden``, ``model_type``, and our own
        ``anyOf``.

        ``ctx`` is passed only when the row carried one: a native kind rebuilt with
        ``ctx={}`` reports ``'ctx': {}`` where the original reported no ``ctx`` key at
        all, which is a difference a whole-``errors()`` comparison sees.  For a kind
        pydantic does not define, the already-rendered ``msg`` is the template and the
        original ``ctx`` goes with it -- our custom errors are all written
        ``("{detail}", {"detail": ...})``, so the rendered text holds no placeholder left
        to substitute and the pair reproduces the original exactly.
        """
        loc = tuple(row["loc"])
        if _is_pydantic_error_kind(row["type"]):
            ctx = row.get("ctx")
            if ctx is None:
                return InitErrorDetails(type=row["type"], loc=loc, input=row["input"])
            return InitErrorDetails(type=row["type"], loc=loc, input=row["input"], ctx=ctx)
        return InitErrorDetails(
            #: ``reading`` is preserved where the row already names one -- a rebuilt
            #: row keeps whichever reading raised it, and ``_untagged`` adds its own.
            type=PydanticCustomError(row["type"], row["msg"], row.get("ctx")),
            loc=loc,
            input=row["input"],
        )

    @classmethod
    def _no_branch(cls, value: Any, err: ValidationError) -> ValidationError:
        """The refusal for a payload no branch admits, named in the DOCUMENT'S vocabulary.

        A root-required field that is absent is reported as ``required`` at its own
        location, because that is what the document refuses on and it is not the branches'
        doing.  Anything else is the combinator: the payload reached the union and no
        member took it.  ``err`` is not re-raised -- it carries one ``missing`` per field
        per branch, which names a keyword the document does not use.

        **Except where the union is DISCRIMINATED, and that exception is the whole point
        of deriving the discriminator** (§4: "the key alone selects the branch, so Pydantic
        reports against that branch rather than against all of them").  With
        :attr:`_BRANCH_DISCRIMINATOR` set, a payload whose key names a branch is validated
        against THAT branch and nothing else, so ``err`` is that branch's own report in the
        document's own vocabulary -- ``required`` for a field the branch requires, a
        ``const``'s ``literal_error`` for a value it pins -- and replacing it with
        "is not valid under any of the N branches" throws away the one thing the
        derivation bought.  The two errors pydantic raises about the KEY rather than about
        a branch (``union_tag_not_found``, ``union_tag_invalid``) are NOT a branch's
        report and are not a draft-07 keyword either, so they keep going through the
        combinator below.  Decided by the error TYPE and never by its message, for
        ``codegen.refusal.Kind``'s reason.

        **AND BEFORE THE COMBINATOR, THE POSITION THE BRANCHES AGREE TO REFUSE AT**
        (:meth:`_agreed`, ``adcp-client-python-jgsf``).  "``err`` is not re-raised"
        above is an argument about the errors a branch reports BECAUSE IT IS THAT
        BRANCH -- one ``missing`` per field per branch -- and it is sound about those.
        It is not an argument about an error EVERY branch reports at the SAME position:
        that one is not a branch's own doing but the document's, at a pointer every
        branch shares, and reporting the combinator at ``loc=()`` in its place throws
        the pointer away.  **The pointer is a WIRE fact**: ``core/error.json`` types
        ``Error.field`` as a JSONPath-lite pointer derived from the pydantic ``loc``, so
        an empty ``loc`` tells a caller the request is invalid and not where.  Where the
        branches agree on nothing the combinator is still the answer and the paragraph
        above is still the reason.

        **A PRESENCE DISPATCH READS BOTH BRANCHES, and its tag error has its own sentence**
        (:attr:`_BRANCH_PRESENCE`, :meth:`_no_clause`).  The exception above is "the key
        alone selected the branch, so ``err`` is that branch's own report", and it holds
        word for word of a key SET: the tag function picked one clause, pydantic
        validated that branch alone, and ``err`` is the branch's own ``required`` or type
        refusal.  The tag ERROR is the other half and it is not a branch's report either
        -- it is the combinator's, about how many clauses hold -- and the document states
        that fact in a vocabulary ``{len(branches)} branches`` does not have.
        """
        absent = (
            [k for k in cls._ROOT_REQUIRED if k not in value] if isinstance(value, Mapping) else []
        )
        tagged = any(e["type"] in _TAG_ERRORS for e in err.errors())
        if not absent and cls._BRANCH_PRESENCE and not tagged:
            return cls._untagged(err)
        if not absent and cls._BRANCH_DISCRIMINATOR and not tagged:
            return err
        if absent:
            return cls._required(value, absent)
        if cls._BRANCH_PRESENCE and tagged:
            return cls._no_clause(value)
        aimed = cls._aimed_at(value, err)
        agreed = aimed if aimed is not None else cls._agreed(err)
        if agreed:
            #: **THE READING IS NAMED IN THE ROW, because every reading of these refusals so
            #: far has been an inference from the error's SHAPE** (``adcp-client-python-vwgs``).
            #: :meth:`_no_branch` has seven readings and the row it returns does not say
            #: which one produced it, so the 5 pairs reporting a bare ``anyOf`` have now been
            #: attributed to three different sites across three rounds -- the per-branch
            #: report, the fallback, and this intersection -- and two of those readings
            #: were wrong.  The fallback was ruled out by MEASUREMENT only after a change
            #: to it moved nothing.
            #:
            #: So the reading travels with the refusal, which is the same move
            #: ``harness.PairReport.screen`` made for "which of three nodes did the checks
            #: screen against" -- a question that was also being answered by inference
            #: until the row carried it.  A consumer reading ``ctx['reading']`` learns which
            #: one refused them; a reader of ``verdicts.tsv`` learns it without
            #: instrumenting a build.
            #:
            #: ``_line_error`` passes a row's own ``ctx`` straight through, so this names
            #: the reading WITHOUT displacing whatever the intersected row already carried.
            return ValidationError.from_exception_data(
                cls.__name__,
                [
                    cls._line_error(
                        {**row, "ctx": {**(row.get("ctx") or {}), "reading": "agreed"}}
                    )
                    for row in agreed
                ],
            )
        #: **AN EMPTY INTERSECTION IS NOT AN EMPTY ANSWER** (``adcp-client-python-xuh7``).
        #: :meth:`_agreed` is right that the branches' INTERSECTION is the document's own
        #: refusal, and it answers ``[]`` where the branches share no position -- three
        #: disjoint reasons intersect to nothing.  Falling straight through to the bare
        #: combinator row there emitted ``anyOf () is not valid under any of the 3
        #: branches``: no keyword, no position, no sentence, at **29 refusals**.
        per_branch = cls._each_branchs_reason(err)
        if per_branch:
            return ValidationError.from_exception_data(cls.__name__, per_branch)
        #: **THE FALLBACK CARRIES THE BRANCH TYPE TOO, and here the cause is MOST
        #: determinate** (``adcp-client-python-vwgs``).  :meth:`_each_branchs_reason`
        #: declines at ``len(arms) < 2`` -- one arm's rows are not a per-branch report --
        #: and this row then said only "is not valid under any of the N branches".  So the
        #: case where exactly ONE position refused, which is the easiest of all to
        #: attribute, was the one that named no cause at all: 5 pairs reported
        #: ``model_refused_admitted`` on a bare ``anyOf`` while their SIBLING rows read
        #: ``anyOf:url_parsing`` and discharged against a declaration.
        #:
        #: ``rows[0]["type"]`` is pydantic's own string for that one refusal, carried the
        #: same way :meth:`_each_branchs_reason` carries it, so a consumer matching on
        #: ``ctx["branch_type"]`` gets one answer from both paths rather than one from each.
        return ValidationError.from_exception_data(
            cls.__name__,
            [
                InitErrorDetails(
                    type=PydanticCustomError(
                        cls._branch_combinator(),
                        "{detail}",
                        {
                            "detail": "is not valid under any of the "
                            f"{len(cls._branch_models)} branches",
                        },
                    ),
                    loc=cls._common_position(value, err),
                    input=value,
                )
            ],
        )

    @classmethod
    def _untagged(cls, err: ValidationError) -> ValidationError:
        """A presence branch's own report with the TAG segment taken off the front.

        **A CLASS NAME IS NOT A DOCUMENT POSITION, and pydantic puts one in front of
        every error a TAGGED union reports through** (``adcp-client-python-j0fr``).  The
        tag of a presence dispatch is the branch class's own name
        (:attr:`_BRANCH_PRESENCE`), so a refusal inside a branch comes back at
        ``('NamedFormatManifest', 'format_id', 'id')`` where the document's position is
        ``('format_id', 'id')`` -- and ``core/error.json``'s ``Error.field`` is derived
        from the ``loc``, so the segment would reach a caller as a step of their own
        payload that does not exist in it.

        **Measured, and it is why this method exists rather than the bare re-raise the
        const case takes.**  ``media-buy/build-creative-response.json`` holds six
        branches each pinning ``status``, and one of them carries a
        ``core/creative-manifest.json`` -- one of the 8 presence nodes.  With the tag left
        on, a broken ``creative_manifest.format_id.id`` came back at
        ``('creative_manifest', 'NamedFormatManifest', 'format_id', 'id')``; the OUTER
        union's :meth:`_agreed` walks each arm's reported position through the payload
        (:meth:`_present`) and that path indexes nothing, so the one arm that knew where
        the fault was contributed NO position and the five that merely object to ``status``
        agreed on ``('status',)``.  The refusal then named a field that is not wrong, which
        ``tests_emit/test_union_dispatch.py::test_a_union_refusal_names_the_position_it_refuses_at``
        reports as the hard failure it is.

        **The segment is IDENTIFIED and never counted**, which is the same rule
        ``test_union_dispatch._document_path`` states for the general case and the reason
        it can be exact here: the tags of this union are the branch NAMES, a closed set
        the base itself holds, so a leading segment is stripped when it IS one of them and
        left alone otherwise.  Nothing matches on a spelling, a capital or a
        ``tagged-union[`` prefix, and a document whose own property is spelled like one of
        our class names loses nothing -- the tag is only ever the FIRST segment of a row
        this union raised.

        The const case keeps the bare re-raise: its tag is the discriminating key's own
        VALUE, which the document states and which :attr:`_BRANCH_DISCRIMINATOR` names, so
        that path is measured green as it stands and is left exactly as it is.
        """
        names = {name for name, _ in cls._BRANCH_PRESENCE}
        rows = err.errors()
        if not any(row["loc"] and row["loc"][0] in names for row in rows):
            return err
        return ValidationError.from_exception_data(
            cls.__name__,
            [
                #: ``reading`` for :meth:`_no_branch`'s reason -- see its ``agreed`` reading.
                #: Merged into the row's own ``ctx`` so a native kind rebuilt here keeps
                #: whatever pydantic put there.
                cls._line_error(
                    {
                        **(
                            {**row, "loc": tuple(row["loc"][1:])}
                            if row["loc"] and row["loc"][0] in names
                            else row
                        ),
                        "ctx": {**(row.get("ctx") or {}), "reading": "untagged"},
                    }
                )
                for row in rows
            ],
        )

    @classmethod
    def _no_clause(cls, value: Any) -> ValidationError:
        """The refusal for a payload whose KEY SET names no branch, in the document's own
        words -- which are :class:`adcp.types._runtime.PresenceGroups`' words.

        **THE RULE THIS EMISSION REPLACED IS THE SENTENCE IT REPORTS WITH**, and that is
        the whole of this method (``adcp-client-python-j0fr``).  Before the owner's
        correction of 2026-11-07 these 8 nodes carried a ``PresenceGroups`` over the same
        clauses, whose refusal names the keyword, the count and every clause spelled out:
        *"2 of these clauses hold, the document admits exactly one: 'format_id' present
        and 'format_kind' absent; 'format_kind' present and 'format_id' absent"*.  The
        hierarchy is a better carrier for the EXCLUSIVITY -- it is structural rather than
        a runtime check -- and it is no carrier at all for the SENTENCE, which pydantic
        states as ``union_tag_not_found`` with an empty ``loc``.  So the kind is asked for
        its errors here, over the clauses the base already holds, rather than a second
        prose written beside it: one statement of the document's fact, which is what §11
        asks of every reading that has two readers.

        Both failing counts reach it and are distinguished by the count the kind itself
        reports: **zero** clauses holding is a payload no branch describes, and **two or
        more** is one the document refuses for satisfying two.

        ``loc`` is ``()`` and is the kind's own, which is where a ``oneOf`` over key
        presence belongs: the fault is the COMBINATION of keys and not any one of them,
        so there is no single property to name -- the same answer :meth:`_agreed` gives a
        required-group refusal, and the same one the rule gave at this node before.
        Pydantic prefixes whatever path the dispatch was reached through, so a nested
        union still tells a caller which field of theirs refused.

        **The error list cannot come back empty**, which is why there is no fallback arm:
        the kind is silent only where exactly one clause holds, and that payload got a
        tag and never reached this method.  A value that is not a mapping at all has the
        empty key set, and ``parse.presence_branches``' third condition -- every clause's
        required half is exactly one NON-EMPTY group -- is what makes every clause fail
        it, so the count is 0 and the ``oneOf`` arm states it.
        """
        kind = PresenceGroups(
            tuple(clause for _, clause in cls._BRANCH_PRESENCE), cls._branch_combinator()
        )
        keys, values = (
            (frozenset(value), value) if isinstance(value, Mapping) else (frozenset(), {})
        )
        return ValidationError.from_exception_data(
            cls.__name__,
            [
                InitErrorDetails(
                    #: ``reading`` for :meth:`_no_branch`'s reason -- see its ``agreed`` reading.
                    type=PydanticCustomError(
                        keyword, "{detail}", {"detail": detail, "reading": "no_clause"}
                    ),
                    loc=loc,
                    input=value,
                )
                for keyword, loc, detail, _ in kind.errors(keys, values)
            ],
        )

    # ``Base(**data)`` IS NOT HERE ANY MORE: it is :class:`_Dispatching.__call__`, which
    # carries the measurement for the move.  ``__new__`` had to separate a construction
    # from an allocation and the two arrive identically, so it separated them by the
    # payload's truthiness instead and handed the BASE back for every payload a branch
    # admits empty.
