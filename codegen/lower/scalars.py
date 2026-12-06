"""§5's scalar rows: one ``type`` word, ``null``, and a node with no kind at all.

Three of ``docs/plan/architecture.md`` §5's twelve arms, and the three that were the
tail of the per-node dispatch rather than a lowering of their own: a SCALAR carries its
constraint facts in the document's spelling and its ``format``, a ``null`` node carries
nothing, and a TYPELESS node is "a ``not`` over a value, or nothing".

**``format`` selects a type and the alias module names a constrained one, so this module
owns both tables.**  They were ``emit``'s because the scalar tail was, and §14 step 5
moves a handler to ``lower/<kind>.py``; nothing about either changed in the move, and the
reasoning each carries is the measurement that put it there.

:func:`name_the_constraint` is read by ``compiler.carried`` for the three positions with
no field of their own -- an array's ELEM, a mapping's MAPV and a union BRANCH -- which is
why it is here beside the resolution it shares rather than in the module that asks.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any

from adcp.types._base import Reason
from codegen import compiler, ir, keywords
from codegen import constraints as constraints_module
from codegen.compiler import SCALAR, Module, check_keywords
from codegen.keywords import Position
from codegen.refusal import Kind, Refusal
from codegen.schema import nodes

#: **``format`` SELECTS A TYPE, and the schema half asserts it** (D5).
#:
#: ``format: date-time`` references RFC 3339, where the time offset is MANDATORY,
#: so the document itself requires a timezone and ``AwareDatetime`` states the
#: document's own rule rather than a stricter one.  That reading only holds
#: because the schema half now PASSES A FORMAT CHECKER (``_base._refuse``,
#: ``harness._validating``): a draft-07 ``format`` that nothing checks asserts
#: nothing, and a type derived from one would be narrower than its document as
#: graded -- which is the state a previous lane correctly backed these types out
#: of, and the apparent disagreement was in the validator the schema half ran
#: rather than in the types.
#: Measured both ways on the same checker: of six RFC 3339 edge values --
#: offsetless, lowercase ``t``/``z``, a leap second, a ``+05:30`` offset,
#: nanosecond precision -- ``AwareDatetime`` and ``rfc3339-validator`` agree on
#: all six, including refusing the leap second.
#:
#: A row exists only where the draft's own checker can DECIDE the format, which
#: :func:`asserted_formats` reads off the document's declared draft.  So removing
#: ``rfc3339-validator`` from the dependencies does not leave an unasserted
#: narrowing behind: the row stops selecting and the node falls back to its own
#: scalar type with the format as an annotation.
#:
#: **``uri`` SELECTS ITS TYPE FROM THE NODE, which is why this table holds
#: choosers rather than paths.**  D5 makes a ``format: uri`` field's type follow the
#: DOCUMENT'S OWN PATTERN -- ``AdCPUrl`` where the document restricts the scheme to
#: https, ``HttpUrl`` everywhere else -- so the answer is a function of the node and
#: not of the format alone.  ``date-time`` and ``date`` ignore their node, and they
#: are expressed as choosers too rather than as a second shape beside one: a table
#: with two kinds of value is a table every reader has to case-split.
#:
#: The former entry read ``uri`` -> ``AdCPUrl`` and it was WRONG, measured. D5 now
#: records the whole of it; the short form is below.
#:
#: **``AdCPUrl`` everywhere narrowed the SDK below the pinned spec.**  ``format: uri``
#: references RFC 3986, which admits every scheme, so a bare
#: ``{"type": "string", "format": "uri"}`` admits ``https://``, ``http://``, ``urn:``
#: and ``file:///`` alike -- and ``AdCPUrl`` refuses three of the four. Measured at
#: **228 of the bundle's 300 ``uri`` positions, in 128 of 160 documents**, and at
#: **26 of 27** positions in documents the emitter emits. End to end on a shipped
#: class: ``core/placement-evidence.json#/properties/url`` states only the bare pair,
#: the document admits ``{"url": "http://x.example/p"}``, and
#: ``PlacementEvidence.strict_validate`` raised ``URL scheme should be 'https'``.
#:
#: **No check saw it**, which is why it stood: the accepts draw is the instrument that
#: names a class narrower than its document, and it only ever offered the one scheme --
#: ``hypothesis_jsonschema``'s ``uri`` strategy drew ``https`` in 200 of 200
#: derandomized examples, so the three schemes ``AdCPUrl`` refuses never reached a
#: constructor; and ``format`` is not a step keyword, so ``steps()`` returns ``[]``.
#: That instrument gap is ``salesagent-j3k2l.10``'s, not this module's.
#:
#: **``HttpUrl``'s two ceilings are accepted deliberately and named at D5**: it still
#: refuses ``urn:`` and ``file:``, so 227 of 300 positions stay narrower than their
#: document, and it carries a ``maxLength: 2083`` and a ``minLength: 1`` no document
#: states -- bounds the constructor enforces, so a document admitting a URI outside
#: them is a narrowing the accepts draw names by value.
#:
#: What follows is the reasoning for the type being ours rather than pydantic's at
#: the https branch, which the amendment did not change.  D5 admits
#: a STANDARD type only when it states the document's own facts AND accepts the
#: document's own set, and no pydantic URL type passes: ``AnyUrl`` and
#: ``AnyHttpUrl`` both render a ``minLength: 1`` no ``format: uri`` document
#: states, ``HttpUrl`` adds a ``maxLength: 2083`` as well, and all three admit
#: ``http://``.  So the type is one we emit --
#: ``Annotated[AnyUrl, UrlConstraints(allowed_schemes=["https"])]``, declared once
#: in ``codegen.constraints`` -- and the ``minLength: 1`` it renders is left where a
#: reader can see it rather than hidden with a ``WithJsonSchema``, which would make
#: the model's rendered schema disagree with what the annotation enforces.
#:
#: **AND THE DOCUMENT'S OWN ``pattern`` DOES NOT "STAY WITH THE SCHEMA HALF" -- THAT
#: SENTENCE STOOD HERE AND WAS A SILENT WIDENING** (``adcp-client-python-bgyd``).  It read:
#: "the bundle states eight distinct patterns across 73 of its 300 ``uri`` uses and
#: ``UrlConstraints`` expresses only the first (``^https://``, at 47 sites), so letting the
#: field type vary by how strict a schema author happened to be is what this avoids.
#: ``strict_validate`` applies the document before the constructor runs, so nothing
#: widens."  The last clause is true of the ENTRY POINT and false of the CLASS: a consumer
#: who CONSTRUCTS got a field with the keyword nowhere in it, and ``__adcp_approximations__``
#: carried no entry for the drop.  :func:`selects_a_url_type` is the rule now -- a format
#: selects a type only where the type states every assertion the node makes -- and the
#: "letting the field type vary" the old sentence avoided is exactly what the document
#: asks for: a node that asserts more gets a type that states more.
#:
#: Each value is ``(node) -> dotted path``.  ``date-time`` and ``date`` ignore the
#: node; ``uri`` is ``constraints.url_type``, which reads the document's own
#: ``pattern``.
FORMAT_TYPES: dict[str, Callable[[Mapping[str, Any]], str]] = {
    #: ``WireDatetime`` and not ``AwareDatetime``: same parser, same accepted set --
    #: measured, both refuse a naive ``2026-09-02T00:00:00`` and accept the aware
    #: spellings -- and it serializes the text it was parsed from, where ``AwareDatetime``
    #: rewrites ``2026-10-01T00:00:00.000+00:00`` to ``2026-10-01T00:00:00Z`` and changes
    #: the digested bytes (#1610).  It SUBCLASSES ``datetime.datetime``, so ``.year``,
    #: ``.tzinfo``, arithmetic and ``isinstance`` are unchanged for a consumer.
    "date-time": lambda node: "adcp.types._wire.WireDatetime",
    "date": lambda node: "datetime.date",
    "uri": constraints_module.url_type,
    #: ``WireUuid`` for ``date-time``'s reason and by the owner's decision -- "use
    #: WireUuid, because it normalizes and refuses non-uuid".  It SUBCLASSES
    #: ``uuid.UUID`` and serializes the text it parsed, so a digest over the entry's
    #: declared fields survives a parse-and-dump (#1610).  Measured against
    #: ``jsonschema``'s own ``is_uuid`` on both sides: ``not-a-uuid``, ``''`` and ``123``
    #: refused by both, a v7 UUID admitted by both.
    #:
    #: **AND IT NOW SELECTS AT ALL 18 SITES, BY THE OWNER'S RULING OF 2026-11-20**
    #: (:data:`RULED_ON_REGARDLESS_OF_THE_DRAFT`).  His words, twice: *"use WireUuid,
    #: because it normalizes and refuses non-uuid"*, and *"we have a type for format: uuid,
    #: WireUuid, which should be used.  We have it elsewhere."*  What follows is the reading
    #: this entry was waiting for and the paragraphs below are kept as the record of why it
    #: waited -- they are no longer the live answer.  The NARROWING it costs is declared at
    #: every node it reaches (``ir.NARROWED``, at the selection site), because §8 admits a
    #: narrowing only with a declaration and §2 is blunt about the alternative: "an accepted
    #: narrowing with no declaration is indistinguishable from a defect".
    #:
    #: **WHAT HELD IT BACK, measured 2026-11-16 at 0 fields.**  The gate was
    #: ``fmt in mod.asserted`` alone,
    #: and :func:`emit.asserted_formats` reads the DOCUMENT'S OWN draft --
    #: ``validator_for(doc).FORMAT_CHECKER`` -- which for draft-07 has no ``uuid``
    #: checker at all; ``uuid`` entered the vocabulary in 2019-09.  So ``format: uuid``
    #: rides as ``json_schema_extra`` and the class stays exactly as wide as its
    #: document.  That is §2's direction and not a gap.
    #:
    #: **THE REASON IS THE SEVEN DOCUMENTS THAT STATE IT AND NOT THE WHOLE BUNDLE'S
    #: DRAFT**, which is the correction of the sentence that stood here ("Every document
    #: here is draft-07").  Re-measured 2026-11-20 over the patched bundle's 1,630
    #: documents: **1,177 declare draft-07, 399 declare 2020-12**, 53 declare no
    #: ``$schema`` and one names the manifest schema -- and a 2020-12 checker DOES assert
    #: ``uuid``.  All 7 documents stating ``format: uuid`` are in the first group, so the
    #: conclusion holds where it is applied and the premise did not: a 2020-12 document
    #: stating the format would select ``WireUuid`` tomorrow, which is this entry's
    #: purpose.  ``tests_emit/test_the_rule_tables_agree.py`` reads the census per
    #: DOCUMENT for exactly that reason -- a union over the bundle's asserted sets
    #: contains ``uuid`` and concludes the opposite of the truth.
    #:
    #: It was kept because the entry is the RIGHT answer the moment a document's draft
    #: asserts the format, and because the alternative -- enforcing it anyway -- is a
    #: NARROWING of a draft-07 document that §2 then requires declared.  That is the path
    #: taken: the ruling is the owner's and the declaration is minted rather than skipped.
    #: ``src/adcp/validation/schema_loader._build_format_checker`` builds the GLOBAL
    #: ``FormatChecker()``, which does assert ``uuid``, so the SDK's two shipped
    #: validators disagree about this one format and
    #: ``tests/conformance/test_schema_model_parity.py`` reported it -- 5 divergences on
    #: ``context_match/property_rid``, our model accepting ``'yes'``, ``'true'``, ``''``
    #: and ``'!!NOT-VALID!!'`` where the bundled schema refuses them.  Which side moves was
    #: the owner's call and he has made it: the MODEL moves, which closes the divergence
    #: because the global ``FormatChecker`` the SDK ships does assert ``uuid``.
    #:
    #: **AND IT IS NOT THE ONLY ONE: the drift is THREE formats, not one.**  Measured per
    #: document: ``uri-template`` in 52 documents (199 nodes) and ``hostname`` in 18 (49
    #: nodes) are stated by the bundle, asserted by the runtime's global
    #: ``FormatChecker`` and by no stating document's own draft, and have no entry in this
    #: table at all -- so at those nodes the class accepts what the bundled schema
    #: refuses, which is the shape the ``format: email`` defect had.  Neither is a
    #: ``FORMAT_TYPES`` entry waiting to be written: the repair is the same decision
    #: ``uuid``'s is, and it is the owner's.  **They are NOT covered by this ruling**,
    #: which names ``uuid`` and nothing else: the gate is right for every other format,
    #: because it is what stops the SDK asserting a constraint a draft does not define.
    #: ``adcp-client-python-ahbe``.
    "uuid": lambda node: "adcp.types._wire.WireUuid",
    #: ``format: email`` as the BUNDLED SCHEMA grades it, which is ``jsonschema``'s
    #: ``is_email`` -- ``"@" in instance``.  ``constraints.EmailAddress`` carries the
    #: reading and the reason ``EmailStr`` is not it: that would be NARROWER than the
    #: document (``adcp-client-python-87ll``) and would reverse the parity failure rather
    #: than close it.
    "email": lambda node: f"{constraints_module.MODULE}.{constraints_module.EMAIL}",
}

#: **THE ONE FORMAT THE OWNER HAS RULED SELECTS ITS TYPE WHATEVER THE STATING DOCUMENT'S
#: DRAFT ASSERTS**, and it is a SET OF ONE rather than a relaxed gate.
#:
#: The gate is ``fmt in mod.asserted`` and it is RIGHT: ``emit.asserted_formats`` reads the
#: stating document's own declared draft, so a format the draft defines no checker for
#: asserts nothing and a type derived from one would be narrower than the document as
#: graded.  That is what stops the SDK asserting a constraint a draft does not define, and
#: this does not loosen it -- every other format keeps selecting on its own document's
#: draft.
#:
#: **``uuid`` IS THE EXCEPTION AND THE OWNER MADE IT, 2026-11-20, TWICE AND UNPROMPTED**:
#: *"use WireUuid, because it normalizes and refuses non-uuid"*, and *"we have a type for
#: format: uuid, WireUuid, which should be used.  We have it elsewhere."*  ``uuid`` entered
#: the vocabulary in 2019-09 and all 7 documents stating it declare draft-07, so the gate
#: withheld the row at every one of the 18 sites: measured, ``WireUuid`` was used at 0
#: emitted sites while ``WireDatetime`` was used at 179.
#:
#: **IT IS GROUNDED IN §2's SDK-PURPOSE RULING AND NOT IN A PREFERENCE.**  "There is no need
#: or value in being schema faithful if it creates inconsistent or strange SDK behaviour";
#: the class takes the ergonomic shape and ``strict_validate`` carries the wire rule.  A
#: developer handed a UUID field wants a ``uuid.UUID``, and the SDK's own shipped runtime
#: agrees: ``validation.schema_loader._build_format_checker`` builds a global
#: ``FormatChecker()`` that DOES assert ``uuid``, so the two shipped validators disagreed
#: about this one format and the model is the side that moves.
#:
#: **A NARROWING IS DECLARED AT EVERY NODE IT REACHES** (``ir.NARROWED``, minted at the
#: selection site).  §8 admits a narrowing only with a declaration, and §2 says why in one
#: line: "an accepted narrowing with no declaration is indistinguishable from a defect".
#:
#: **AND IT IS NOT A PLACE TO ADD THE OTHER TWO.**  ``uri-template`` (52 documents, 199
#: nodes) and ``hostname`` (18 documents, 49 nodes) have the same shape -- stated by the
#: bundle, asserted by the runtime's global checker and by no stating document's draft --
#: and they have no ``FORMAT_TYPES`` row at all.  Their repair is the same DECISION this
#: was and it has not been taken, so a name joins this set when the owner rules on it and
#: never because it resembles one that is here (``adcp-client-python-ahbe``).
RULED_ON_REGARDLESS_OF_THE_DRAFT = frozenset({"uuid"})


#: The two carriers that ARE URL types, which is what :data:`URL_FORMATS` means.
#: ``constraints.url_type`` answers one of these for every node -- ``AdCPUrl`` where the
#: document pins the scheme to https, ``HostedUrl`` everywhere else -- so naming them is
#: naming the answer and not a second list of formats.
_URL_CARRIERS = frozenset(
    f"{constraints_module.MODULE}.{name}"
    for name in (constraints_module.URL, constraints_module.HIERARCHICAL)
)

#: The formats whose selected type is a URL type, which is what the one refusal
#: below is gated on.  DERIVED by asking each chooser rather than listed, so a second
#: list to keep in step would be a second place for this to drift.
#:
#: **THE PROXY USED TO BE "answers inside the alias module's namespace" AND IT BROKE THE
#: DAY A SECOND FORMAT ANSWERED THERE** (2026-11-17).  ``uri`` was the only chooser
#: naming ``adcp.types.constraints.*``, so the prefix test and "is a URL type" were the
#: same set by accident.  Adding ``email`` -> ``constraints.EmailAddress`` silently put
#: ``email`` in this set, which handed it to :func:`selects_a_url_type` -- the URL rule,
#: "a format selects a type only where the type states every assertion the node makes".
#: ``EmailAddress`` states no bound, so at every email node carrying a ``maxLength`` the
#: selection was REFUSED and the node fell back to a constrained ``str`` with the format
#: riding as ``json_schema_extra``, which enforces nothing. Measured: 53 of the bundle's
#: 275 email nodes carry a bound, and three shipped fields took it --
#: ``adagents.Contact.email``, ``brand``'s and ``core/business-entity``'s -- each
#: accepting ``'!!NOT-VALID!!'`` while the bare-shape fields refused it.
#:
#: So the membership test is now the CARRIER's identity, which is what the name says.
URL_FORMATS = frozenset(
    fmt for fmt, choose in FORMAT_TYPES.items() if choose({}) in _URL_CARRIERS
)


def _named_alias(
    path: str,
    kind: str,
    constraints: Mapping[str, Any],
    mod: compiler.Module,
    fmt: str | None = None,
) -> ir.TypeRef:
    """One resolved shape's :class:`ir.TypeRef`, with the alias recorded.

    The record and the type go together or they do not go: an alias referenced and not
    recorded is an ``ImportError`` in the written tree, and one recorded and not
    referenced is a line in a public module nothing reads.  Shared by the two callers
    that resolve a shape -- the scalar tail of :func:`lower` and
    :func:`name_the_constraint` -- so there is one place that pairs them.

    Only an alias in ``adcp.types.constraints`` is recorded: rung 2 resolves to a
    pydantic name, which that module does not declare and ``Type``'s dotted path
    imports directly.

    A CONTAINER alias is generic, so its arguments come with it
    (``NonEmptyList[MediaBuyStatus]``): ``of`` carries the decided types and
    ``ir.TypeRef``'s ``alias`` container writes the subscript.
    """
    if path.startswith(f"{constraints_module.MODULE}."):
        constraints_module.record(
            mod.aliases, path.rsplit(".", 1)[1], kind, constraints, format=fmt
        )
    return ir.TypeRef(path)


def name_the_constraint(decided: ir.Decided, mod: compiler.Module) -> ir.TypeRef | None:
    """Section 2's NAMED carrier for a decided node whose position has no field.

    ``compiler.carried`` asks this at the three positions that cannot hold a fact on a
    field of their own -- an array's ELEM, a mapping's MAPV and a union BRANCH -- and
    refuses when it answers ``None``.  It is HERE, and ``compiler.carried`` defers the
    import of it to call time, because the names are ``codegen.constraints``'s and
    that module imports ``compiler``: a module-level import from ``compiler`` would
    close that cycle.  It used to be carried on :class:`compiler.Module` as a callable
    for a second reason as well -- ``codegen.emit`` was unnameable while ``runpy``
    bound it twice -- and ``codegen/__main__.py`` retired that half.

    **It does not re-read the node, and that is deliberate.**  Everything it needs is
    on the :class:`codegen.ir.Decided` the walk already produced -- the scalar's own type word is
    recoverable from :data:`SCALAR`, a container names itself in ``Type.container`` --
    so there is no second reading of a node's constraints to disagree with
    :func:`lower`'s.

    Two shapes reach it, and they are the two that can arrive with a fact still on
    them:

    * a bare SCALAR carrying a ``format`` no type was selected for.  Constraints
      alone never arrive here, because :func:`lower` has already resolved a
      spellable scalar shape to an alias -- what arrives with constraints on it is a
      shape the alias module declined, and the answer is the same ``None``.
    * a CONTAINER carrying its own bound: ``minItems``/``maxItems`` on a list,
      ``minProperties``/``maxProperties`` on a mapping.  The alias is GENERIC and the
      container's own contents are its arguments, which is what lets it be named at
      all (``constraints.CONTAINER``).
    """
    kind = _CONTAINER_WORD.get(decided.type.container) or _SCALAR_WORD.get(decided.type.path)
    if kind is None:
        return None
    path = constraints_module.resolve(
        kind, decided.constraints, format=decided.format, named=mod.constrained
    )
    if path is None:
        return None
    inner = _named_alias(path, kind, decided.constraints, mod, fmt=decided.format)
    if kind not in constraints_module.CONTAINER:
        return inner
    args = decided.type.of if decided.type.key is None else (decided.type.key, *decided.type.of)
    return ir.TypeRef(path=inner.path, container="alias", of=args)


#: The document's own type word for each container ``Type.container`` names, and for
#: each scalar path :data:`SCALAR` maps to.  Both are inversions and both are written
#: here rather than at the call site, so the two spellings of a type have ONE mapping
#: between them (``constraints.SCALAR_PATH`` is the same arrangement one module over).
#: ``union`` is absent: a union is not a node's own type word, so a union carrying a
#: constraint has no shape for this module to name and refuses.
_CONTAINER_WORD = {"list": "array", "dict": "object"}
_SCALAR_WORD = {path: word for word, path in SCALAR.items()}


# --------------------------------------------------------------------------- #
# the three rows
# --------------------------------------------------------------------------- #
def lower(node: nodes.Scalar, mod: Module) -> ir.Decided | Refusal:
    """One scalar type word: the constraint facts on the TYPE, and the format.

    §2: **constraints bind to the type, not the field.**  A constrained scalar is
    resolved to a NAME -- a standard pydantic type where one says exactly this, an alias
    in ``adcp.types.constraints`` otherwise -- so the same shape in two documents is the
    same symbol with no census over the run, and a bound reached through a list, a mapping
    value or a union branch has somewhere to live.

    ``node.facts`` is the classification ``ir.FACTS`` was: a key whose cell LOWERS at this
    node's position, that holds no subschema, and that this node's own TYPE WORD can carry
    (``schema.parse.BRANCH``).  The parser states it once, from the table, at the position --
    which is what §11 asks for and what no column of §3 could answer on its own.
    """
    word = node.word
    if word not in SCALAR:
        return Refusal("type", node.pointer, f"unknown type {word!r}", kind=Kind.VERDICT)
    # ``rules.ON_A_VALUE`` is the step-7 keyword that can land on a node with no object to
    # carry a rule tuple: a ``not`` over a ``const`` or an ``enum`` is an excluded VALUE.
    # **It is ENFORCED now and no longer only carried**, which is §5's ``not`` row -- "Over
    # a ``const`` or ``enum`` → a ``NotValue`` after-validator on the value's own annotated
    # type" -- and §2's "where no class sits above the value": there is no class-level kind
    # for a statement about a VALUE, so this is the only half of §2 the shape can take, at
    # every position.  :class:`adcp.types._runtime.ForbiddenGroups` is the keyword's other
    # shape and reads ``not`` over ``required``.
    #
    # Nothing is RENDERED for it: ``not``'s cell is ``rendered=False``, and the validator
    # narrows the CONSTRUCTOR alone, which is the direction D4 permits.
    # ``strict_validate`` enforced it from the document all along.
    from codegen.lower import rules as lower_rules

    refused = check_keywords(
        node, {"type", "format", *node.facts, *lower_rules.ON_A_VALUE}, mod=mod
    )
    if refused is not None:
        return refused
    bound = lower_rules.on_a_value(node.rules)
    constraints = dict(node.facts)
    fmt = node.format
    # A format SELECTS a type where one is named for it and the document's own draft can
    # decide it (D5, and the comment above FORMAT_TYPES).  The type then states the format
    # in its own rendered schema, so ``format`` is left unset here and the compiler adds no
    # annotation -- which is what keeps the fact in exactly one place.  Where no type is
    # selected the format rides as an annotation on the node's own scalar type, so the
    # document's keyword is carried either way.
    # **A ``uri`` beside another string constraint KEEPS BOTH HALVES, and the row's own
    # fallback is what keeps them** (§14 step 9, and §5's group (a)): "The ``format`` row
    # refuses a ``uri`` beside a string constraint because a URL type carries none.  The
    # row's own fallback already answers it: the type is the constrained ``str`` and the
    # ``format`` rides as ``json_schema_extra={"format": "uri"}``.  Both facts are kept
    # and neither half narrows; what is given up is the URL type's parsing, which is not
    # an acceptance fact."
    #
    # So the URL type is not SELECTED here and the two lines below -- the row's second
    # and third choices, which every other unselected format already takes -- answer: a
    # named alias in ``adcp.types.constraints`` for the bound, with ``format`` set, which
    # ``render._field`` puts in ``json_schema_extra`` -- so both of the document's facts
    # are carried.  The refusal this replaced said the keyword would be dropped with
    # nothing left to record it, and that was true of the URL type it was about: pydantic
    # refuses to apply a string constraint to one, so the bound had nowhere to go.  It has
    # somewhere to go on a ``str``.
    #
    # ``pattern`` IS in this set, and that it was not was ``adcp-client-python-bgyd``:
    # §5's ``pattern`` row read "On ``format: uri`` -> selects the type instead, and the
    # pattern stays with the schema half", which made the ONE keyword the fallback could
    # not carry the one keyword the row handed to the type.  The pattern did not stay
    # anywhere a consumer who CONSTRUCTS can reach, and no declaration said so.  The rule
    # is now :func:`selects_a_url_type`'s one sentence over the keyword PAIR -- a format
    # selects a type only where the type states every assertion the node makes -- and the
    # only ``uri`` pattern a URL type states is ``^https://``, which is what ``AdCPUrl``'s
    # ``allowed_schemes`` IS (``constraints.expressed_by_url_type``).
    if (
        fmt is not None
        and (fmt in mod.asserted or fmt in RULED_ON_REGARDLESS_OF_THE_DRAFT)
        and fmt in FORMAT_TYPES
        and (fmt not in URL_FORMATS or selects_a_url_type(fmt, constraints))
    ):
        selected = FORMAT_TYPES[fmt](node.facts)
        if fmt in URL_FORMATS:
            # **THE 26 NODES WHERE THE CARRIER WINS AND A KEYWORD IS LOST, DECLARED HERE.**
            # :func:`selects_a_url_type` now always selects at a URL format, so every
            # assertion the carrier cannot state is a WIDENING and §8 admits a widening only
            # with a declaration.  ``expressed_by_url_type`` is still the authority on which
            # keywords the carrier DOES state -- ``^https://`` is ``AdCPUrl``'s
            # ``allowed_schemes`` -- so the leftover is exactly what it does not.
            # **ONLY ``pattern``, because it is the only keyword the carrier cannot state AT
            # ALL.**  ``maxLength`` is not dropped -- ``UrlConstraints(max_length=2083)`` is
            # on both carriers, so a document's tighter bound is REPLACED by a looser one
            # and the node's own cap is already the subject of the NARROWED declaration
            # below (``the-selected-type-refuses-more-than-the-node``).  Declaring it WIDENED
            # as well put a fact the class half-carries into a proof obligation the harness
            # cannot discharge: ``check_widening`` has to draw a value the document refuses
            # and the class admits, which for a cap means a 2,000-character URL, and it
            # reported ``unproved_widening`` at 4 pairs.  §2's own words for that shape: "a
            # declaration about nothing, which §2 calls an allowlist wearing a measurement".
            over = {
                keyword: node.facts[keyword]
                for keyword in ("pattern",)
                if keyword in constraints
                and keyword in node.facts
                and keyword not in constraints_module.expressed_by_url_type(node.facts)
            }
            # **ONE DECLARATION PER KEYWORD, because a declaration's identity is (stating
            # document, stating pointer, KEYWORD)** and ``harness.check_widening`` discharges
            # it by reading that keyword at that node.  A combined ``"maxLength, pattern"``
            # names no site the document states and the build refuses it outright -- which it
            # did, at ``core/reporting-delivery-capabilities.json#/properties/
            # operations_contact/properties/url``, the first node with two leftovers.
            for keyword, value in over.items():
                from codegen.lower import approximate

                approximate.declare(
                    mod,
                    node.pointer,
                    keyword,
                    node.position,
                    {keyword: value},
                    Reason.THE_CARRIER_CANNOT_STATE_THE_KEYWORD,
                    kind=ir.WIDENED,
                )
        if fmt in RULED_ON_REGARDLESS_OF_THE_DRAFT:
            # **THE NARROWING THIS RULING COSTS, DECLARED AT EVERY NODE IT REACHES**
            # (§8: a narrowing is admissible only with a declaration; and §2's own reason,
            # "an accepted narrowing with no declaration is indistinguishable from a
            # defect").  The type REFUSES a string the stating document admits -- the
            # draft the document declares defines no ``uuid`` checker, so
            # ``{"type": "string", "format": "uuid"}`` accepts ``'yes'`` on the wire and
            # ``WireUuid`` does not.  The ``fact`` is the constraint the TYPE adds and not
            # one the document states, which is what ``NARROWED`` means at the kind and
            # the opposite of a widening's.
            from codegen.lower import approximate

            approximate.declare(
                mod,
                node.pointer,
                "format",
                node.position,
                {"format": fmt},
                Reason.THE_TYPE_CHECKS_AN_UNCHECKED_FORMAT,
                kind=ir.NARROWED,
            )
        if fmt in URL_FORMATS:
            # **THE URL TYPE'S OWN BOUNDS ARE A DECIDED NARROWING, AND THIS IS WHERE THEY
            # ARE DECLARED** (``adcp-client-python-fq8d``; §2 "The two URL types, and the
            # cap that comes with them").  ``AdCPUrl`` is ``HttpUrl``, whose
            # ``UrlConstraints(max_length=2083)`` refuses a longer URL at 55 nodes that
            # state no ``maxLength`` of their own -- and the plan ACCEPTS that in capitals.
            # An accepted narrowing with no declaration is indistinguishable from a defect:
            # before this it arrived at the verifier as 218 ``model_refused_admitted``
            # pairs, and was twice reported to the owner as a decision he had not taken.
            #
            # **DECLARED ONLY WHERE THE DOCUMENT DOES NOT ALREADY SAY IT, which is what
            # keeps the declaration true.**  Two of the 57 state ``maxLength: 2048`` --
            # TIGHTER than the type's -- so at those the type narrows nothing and a
            # declaration would be ``unproved``: a declaration about nothing, which §2
            # calls "an allowlist wearing a measurement".
            #
            # ``fact`` is the constraint the ANNOTATION adds and not one the document
            # states, which is the opposite of a widening's ``fact`` and is why
            # :data:`adcp.types._base.NARROWED` says so at the kind.
            # Imported HERE and not at module scope, which is this module's existing
            # rule for this name (see the other call site): ``codegen.lower.approximate``
            # imports ``codegen.ir`` and the lower modules import each other, so a
            # module-level import makes a cycle the compiler cannot resolve.
            from codegen.lower import approximate

            added = constraints_module.narrowed_by_url_type(selected)
            for keyword, value in sorted(added.items()):
                # **"ALREADY SAID IT" IS A COMPARISON, ONLY A BOUND HAS ONE, AND THE
                # COMPARISON RUNS THE WAY THE BOUND DOES.**  Two of the 57 AdCP addresses
                # state ``maxLength: 2048`` -- TIGHTER than the type's -- so there the type
                # narrows nothing and a declaration would be ``unproved``: a declaration
                # about nothing, which §2 calls "an allowlist wearing a measurement".
                #
                # ``maxLength`` is an UPPER bound and ``minLength`` a LOWER one, so
                # "already at least as tight" is ``stated <= value`` for one and
                # ``stated >= value`` for the other.  One direction for both declared a
                # document stating ``minLength: 5`` as narrowed by a type whose own floor
                # is 1 -- the type is LOOSER there, and the declaration claimed a
                # narrowing the annotation does not make.
                #
                # ``format``'s fact is a mapping of what the type refuses
                # (``host_required``, ``allowed_schemes``) and no document states that, so
                # there is nothing to compare and the declaration always stands.
                stated = node.facts.get(keyword)
                if isinstance(stated, int | float) and isinstance(value, int | float):
                    tighter = stated <= value if keyword.startswith("max") else stated >= value
                    if tighter:
                        continue
                approximate.declare(
                    mod,
                    node.pointer,
                    keyword,
                    node.position,
                    {keyword: value},
                    Reason.THE_SELECTED_TYPE_REFUSES_MORE_THAN_THE_NODE,
                    kind=ir.NARROWED,
                )
            return ir.Decided(ir.TypeRef(selected, validators=bound))
        return ir.Decided(ir.TypeRef(selected, validators=bound), constraints)
    # **A FORMAT BESIDE A CONSTRAINT IS ONE SHAPE, AND THE NAMED TYPE STATES ALL OF IT.**
    # §5's ``format`` row rides an unselected format on the FIELD as
    # ``json_schema_extra={"format": …}``, with the ELEM/MAPV override "with no type
    # selected -> a named alias carries it" -- and a field is exactly what an ELEM, a MAPV
    # and a BRANCH do not have.  Resolving the CONSTRAINTS alone and leaving the format on
    # the :class:`ir.Decided` satisfies the row at a PROP and breaks at those three:
    # ``compiler.carried`` then asks :func:`name_the_constraint` about a node whose type is
    # already the alias path, which no scalar word maps to, and the answer is ``None`` --
    # a DEFERRED refusal for a shape the alias module can in fact spell.  Measured: with
    # the ``pattern`` exemption lifted and this line unchanged, 39 documents stopped
    # emitting on two primary refusals -- ``core/attestation-capabilities.json`` at
    # ``/properties/accepted_issuers/items/properties/credential_origins/items`` (an ELEM)
    # and ``core/macro-bearing-url.json#/anyOf/1`` (a BRANCH).
    #
    # So the format joins the lookup wherever a constraint is there to join it, and the
    # named type then carries both facts at every position -- ``render.alias`` renders an
    # alias through the same ``_field`` a property gets, so the ``json_schema_extra``
    # reaches the rendered schema from inside the alias exactly as it did from the field.
    # A format with NOTHING beside it keeps the row's default and rides on the field: the
    # lookup is for a SHAPE, and a bare format is not one.
    shaped = fmt if constraints else None
    path = constraints_module.resolve(word, constraints, format=shaped, named=mod.constrained)
    if path is not None:
        # **The rule goes on THIS SITE's type and never on the shared alias.**  An alias
        # in ``adcp.types.constraints`` names a CONSTRAINT and is reached by every node
        # stating that constraint, so a validator written into its declaration would
        # narrow every other site -- which is the one direction D4 does not permit.  The
        # alias is the inner type and the ``Annotated`` around it is this node's own.
        return ir.Decided(
            replace(_named_alias(path, word, constraints, mod, fmt=shaped), validators=bound),
            format=None if shaped is not None else fmt,
        )
    return ir.Decided(ir.TypeRef(SCALAR[word], validators=bound), constraints, format=fmt)


def selects_a_url_type(fmt: str | None, constraints: Mapping[str, Any]) -> bool:
    """Does a ``uri`` format select a URL TYPE here, or take the row's own fallback?

    **THE RULE IS OVER THE KEYWORD PAIR AND NOT OVER A LIST OF KEYWORDS: a ``format``
    selects a type only where the type it selects STATES EVERY ASSERTION THE NODE MAKES.**
    §5's ``format`` row names a URL type for ``uri``; §5's group (a) says what happens
    where the node asserts something beside it: "the type is the constrained ``str`` and
    the ``format`` rides as ``json_schema_extra={"format": "uri"}``.  Both facts are kept
    and neither half narrows; what is given up is the URL type's parsing, which is not an
    acceptance fact."  pydantic refuses to apply a string constraint to a URL type at all,
    so the two readings are exclusive and this is the one function that says which fires.
    Which assertions the selected type does state is
    ``constraints.expressed_by_url_type``'s answer, so this function holds no keyword name
    and the type that carries a keyword is the one place that says so.

    **``pattern`` USED TO BE EXEMPTED HERE AND THE EXEMPTION WAS A SILENT WIDENING**
    (``adcp-client-python-bgyd``).  §5's ``pattern`` row read "On ``format: uri`` →
    selects the type instead, and the pattern stays with the schema half", and the second
    clause is only true of the schema half: ``strict_validate`` applies the document, and a
    caller who CONSTRUCTS gets a class with the keyword nowhere -- no ``Field(pattern=…)``,
    no ``pattern`` in the rendered schema, and **no ``__adcp_approximations__`` entry
    either**, because the handler returned a type rather than declaring a drop.  Measured
    on ``core/reference-renderer.json#/properties/provenance/properties/source_repository``,
    whose document is ``{"type": "string", "format": "uri", "pattern":
    "^https://github\\.com/"}`` and whose own description calls the field an ALLOWLIST: the
    emitted class round-tripped ``http://evil.example/repo``,
    ``https://github.com.evil.example/repo``, ``https://user@github.com/repo`` and
    ``https://github.com:444/repo``, every one of which the document refuses.

    The two facts were never alternatives for the ROW -- a bound beside a ``uri`` already
    took the fallback and kept both -- and they are not alternatives for a ``pattern``
    either.  They are alternatives for the TYPE, and the measurement is why: there is no
    annotation that puts a ``pattern`` on a URL type, and the one shape that keeps the type
    -- an after-validator matching the regex against the URL's own ``str`` -- reads the
    NORMALISED value and so admits ``https://github.com``, which that pattern refuses and
    which ``HttpUrl`` rewrites to ``https://github.com/``.  A route that widens at the very
    field the row is about is not a way of keeping both.

    **Declared at module scope because a CHECK asks it too.**  ``tests/test_emit.py``'s
    format check derives the type a format selects from :data:`FORMAT_TYPES` and asserts
    the module imports it, so it needs the same answer to "is a type selected here" --
    and a second reading of that is how a check comes to grade a document against a
    compiler nobody runs.  One function, two readers.
    """
    if fmt is None or fmt not in URL_FORMATS:
        return False
    # **THE CARRIER ALWAYS WINS AT A URL FORMAT, AND THE LEFTOVER IS DECLARED** -- the
    # owner's ruling of 2026-12-05: *"for the developer experience it is important to have
    # all of them expressed as the pydantic type.  Every place we do not do this is a
    # mistake"*, and *"we declare widenings and narrowings whatever the fuck we need, so
    # that in the application I actually work with the pydantic URL types."*
    #
    # What stood here returned ``not (set(constraints) -
    # constraints_module.expressed_by_url_type(constraints))`` -- the keyword-pair rule
    # above -- so a node asserting anything the carrier cannot state gave up the carrier and
    # became a constrained ``str``.  Measured over the patched bundle's 1,059 portable
    # documents, that is **26 source nodes**: 22 whose leftover is ``pattern`` alone, 4
    # whose leftover is ``maxLength`` + ``pattern``, against 228 where the carrier already
    # states everything.  Those 26 are the whole of the owner's "every place we do not do
    # this", and at each of them a consumer held a ``str`` and converted, compared and
    # re-checked downstream -- which is the one thing these types exist to remove.
    #
    # **AND THE OBJECTION THIS REPLACES WAS SOUND WHEN IT WAS WRITTEN AND IS NOT NOW.**  The
    # docstring above refuses the keep-the-carrier route because "the one shape that keeps
    # the type -- an after-validator matching the regex against the URL's own ``str`` --
    # reads the NORMALISED value and so admits ``https://github.com``, which that pattern
    # refuses and which ``HttpUrl`` rewrites to ``https://github.com/``".  Both carriers are
    # built on :class:`adcp.types._wire.WireAnyUrl`, which serialises THE WIRE TEXT whenever
    # ``adcp._formats.is_plain_uri`` accepts it -- measured, ``https://a.com``,
    # ``https://a.com/``, ``HTTPS://a.com`` and ``https://A.CoM`` all come back
    # byte-for-byte -- so there is no normalisation for such a validator to misread.  And
    # the ruling asks for no validator at all: the ``pattern`` is DECLARED away and
    # ``strict_validate`` carries it, which is CLAUDE.md §2's own division ("the class takes
    # the ergonomic shape and ``strict_validate`` carries the rule").
    #
    # The cost, at those 26 nodes and nowhere else: the CLASS admits values the document
    # refuses -- ``https://github.com.evil.example/repo``, ``https://user@github.com/repo``
    # and ``https://github.com:444/repo`` for the github pattern, the path and query forms
    # for the origin one.  The accepted set over DOCUMENTS does not move, because
    # ``strict_validate`` still reads the pattern; what moves is the constructor's, which is
    # the half §2 frees.  :func:`_declare_the_carriers_leftover` names the dropped keyword at
    # every one of them, so none of it is silent.
    return True


def null(node: nodes.Null, mod: Module) -> ir.Decided | Refusal:
    """``type: null``: nothing, which is ``None``."""
    refused = check_keywords(node, {"type"}, mod=mod)
    if refused is not None:
        return refused
    return ir.Decided(ir.TypeRef("None"))


def no_type_to_lower_onto(refused: Refusal, node: nodes.Typeless) -> Refusal:
    """The screen's refusal with the TYPELESS row's own sentence, where the key lowers.

    §5's ``type`` row gives a node stating no word ``Any``, and ``Any`` is not a type a
    fact binds to: §2's "constraints bind to the type, not the field" has no type here to
    bind to, no class above the value and no container to put the fact inside.  So the
    keyword is neither lowered nor deferrable to "a later D2 row" -- it already lowers at
    every position the walk decides a node at, which is what makes that sentence a promise
    of a row nobody will write.  What clears it is §2's LADDER, at the rung the cell itself
    names (:attr:`codegen.keywords.Cell.widens_to`), and the rung is §5(b)'s widening row
    rather than this one: a widening is DECLARED, and minting a declaration in a lowering
    is how a drop comes to be attributed to a document that states its fact plainly.

    **The kind travels unchanged and the CELL decides which keys this answers for.**  The
    screen already derived the kind from the table (``compiler.kind_for``), so nothing is
    minted here; and the test is ``keywords.lowers``, never the refusal's own sentence --
    a key with NO ROW keeps the words §3 gives it, because this row has nothing to add
    about it.

    Measured over the 1,054 portable documents: one node reaches it,
    ``compliance/comply-test-controller-response.json`` at
    ``/oneOf/6/properties/recorded_calls/items/properties/payload``, which states a
    ``maxLength`` and no ``type`` -- its description says the value is "object when
    content_type is JSON-shaped ... string otherwise", so the bound is the string arm's
    and the document states no arms.
    """
    answer = keywords.cell(refused.keyword, node.position)
    if answer is None or not keywords.lowers(answer):
        return refused
    return Refusal(
        refused.keyword,
        refused.pointer,
        "a typeless node is Any (§5's type row, 'absent -> Any') and Any is no type to "
        "lower onto: the keyword binds to a type, a class or a container and this node "
        f"names none, so what clears it is §2's ladder at rung {answer.widens_to} -- "
        "§5(b)'s widening row, which declares the drop, and not this one",
        kind=refused.kind,
    )


def typeless(node: nodes.Typeless, mod: Module) -> ir.Decided | Refusal:
    """No type and no kind keyword: a ``not`` over a value, or nothing.

    **At ROOT the answer is §4's third root shape, and both of the refusals that stood
    here are gone** (§14 step 9).  §4's table's last row is "a root stating no schema
    keyword at all -> a permissive root model", and §5's group (a) gives a root stating
    only ``if``/``then`` the same shape with the conditional as a rule.  So one arm
    answers both, which is what the two shapes always were: a root with no kind keyword,
    once with a rule to carry and once without.
    """
    from codegen.lower import approximate
    from codegen.lower import rules as lower_rules

    if node.position is Position.ROOT:
        # **§4: "a root stating no schema keyword at all -> a permissive root model",
        # and it is FAITHFUL rather than wide.**  §4's own reasoning: "Read by its own
        # declared draft it is the empty schema: draft-07 ignores an unknown key, so the
        # document admits every instance, and a permissive root model is faithful to it
        # rather than wide."  Measured on ``core/asset-group-vocabulary.json``, which
        # declares draft-07 and whose keys are not schema keywords:
        # ``Draft7Validator`` accepts ``42``, ``"x"``, ``null``, an object and an array,
        # so ``root: Any`` is exactly as wide as the document.  §5(b)'s row for this was
        # MOVED to group (a) on 2026-10-26 for that reason, and it therefore carries NO
        # approximation -- "a permissive root model over a document that constrains
        # nothing DROPS nothing, so there is no fact to declare": a declaration here
        # would be an obligation with no fact at the pointer for
        # ``harness.check_widening`` to draw against.
        #
        # **And a root stating only ``if``/``then`` is the same shape with a RULE.**
        # §5's group (a): "The conditional is a rule, and §2 hangs a rule with no class
        # above it on the value's own type: the root is a permissive root model carrying
        # ``ConditionalRequired``.  The document states a conditional and nothing else,
        # and so does the model."  The conditional is read by the same
        # ``lower.rules.lower`` every class's is, off the rule sources the parser
        # classified from the table -- so there is no second reading of what an ``if``
        # compiles to, and the root model's tuple carries it exactly as a class's would.
        #
        # The upstream issue a registry document earns -- the schema should say more
        # than it does -- stands and is the issue list's, not a declaration's (§5(b)).
        stated = compiler.rules_at(
            node, position=Position.ROOT, resolve=mod.resolve_node, root=mod.record
        )
        refused = check_keywords(node, {*stated.screen, *lower_rules.ON_A_VALUE}, mod=mod)
        if refused is not None:
            return refused
        return compiler.declare_root_model(
            mod,
            node.pointer,
            node,
            # §4's "permissive": the empty schema admits every instance, and ``Any`` is
            # that set -- the same reading §4's typeless row gives a typeless node at
            # every other position, which the last line of this function returns.
            ir.TypeRef("typing.Any"),
            rules=stated.rules,
        )
    # **THE ``type`` ROW'S OWN LAST CLAUSE, which is this row's and not a later one's.**
    # §5's ``type`` cell reads "Absent -> ``Any``; absent beside ``properties`` -> an
    # object, where an enclosing node applies ``type: object`` to the same instance, and
    # refused otherwise", and a :class:`nodes.Typeless` node STATING ``properties`` is
    # exactly that last word: the parser's ``type``-absent arm hands the node to the
    # object row at ROOT, at a branch of a root union and wherever
    # ``bundle.constrained_to_object`` puts the pointer in the applied set, so reaching
    # this function with a property map means no enclosing node applies the word.
    #
    # The screen below would otherwise answer for the three object-shaped keywords with
    # "a later D2 row does" -- and there is no later row, because ``properties``,
    # ``required`` and ``additionalProperties`` each have a lowering cell at this
    # position and lower everywhere a class is reached.  What is missing is the CLASS,
    # and the row says why one cannot be built: read by its own draft the node admits
    # every non-object as well, so a class is narrower than the document and ``Any`` is
    # wider, and §2 admits neither direction silently.
    #
    # **The ANSWER is ``lower.objects.lower_object``'s, because the obstruction is the same
    # one**: that row refuses the identical shape where the parser does reach the object
    # kind (a ROOT, a branch of a root union), on the same keyword, and
    # ``test_an_object_node_with_properties_and_no_type_refuses_because_it_admits_a_non_object``
    # is where it is graded.  One shape, one keyword, one direction.
    #
    # **The WORDING is deliberately not that row's**, and the reason is a measurement
    # rather than taste: ``test_applied_schema.py``'s
    # ``test_no_document_in_the_bundle_reaches_the_refusal_any_more`` identifies
    # ``lower_object``'s arm by its text ("nothing enclosing it") and asserts its
    # population is 0 over the whole bundle.  That row's population IS 0 -- the parser
    # only reaches the object kind at a position something applies the word at, or at a
    # ROOT, and no portable root states a bare property map -- and a shared sentence would
    # make the measurement ambiguous between two rows instead of wrong about one.
    #
    # Reported on ``type``, which is the keyword that is the reason -- the node's own
    # declaration is complete and it is the absent word that refuses it -- and with the
    # KIND the table gives that keyword at this position (``compiler.kind_for``), so no
    # kind is minted here.  **That makes it a DEFERRAL where ``lower_object``'s is a
    # VERDICT, and the difference is not this row's to settle**: ``type``'s cell is a
    # lowering effect at all nine positions, so ``kind_for`` can only answer DEFERRED for
    # it, while ``lower_object`` mints its kind at the raise site.  The derivation is the
    # half §3 asks for, so it is the half kept here, and the disagreement is reported as
    # a request rather than closed by minting a sixteenth hand-written verdict.
    #
    # Measured over the 1,054 portable documents: the one document this reaches is
    # ``protocol/get-adcp-capabilities-response.json``, at a branch of a NESTED union
    # whose own ``items`` states no type word either.
    if "properties" in node.declares:
        return Refusal(
            "type",
            node.pointer,
            "a node declaring properties must declare type: object and this one declares "
            "no type word at all, with no enclosing node applying one to the same "
            "instance: the document admits a non-object that no class can, and the Any "
            "every other typeless node takes is wider than the properties it declares "
            "(§5's type row, 'refused otherwise')",
            kind=compiler.kind_for("type", node.position),
        )
    # ``rules.ON_A_VALUE`` for :func:`lower`'s reason, which does not depend on the type
    # word being present: a ``not`` is a statement about which VALUES the node admits, so
    # D4 leaves it to the schema half, and a node with no ``type`` has no less of a value
    # than a node with one.
    # **The refusal that stood here was DELETED as dead code, and the sentence the screen
    # answered with in its place was wrong.**  It read ``set(node) & set(ir.FACTS)`` and
    # answered "a typeless node carrying a constraint has nothing to apply it to", as a
    # VERDICT -- and the screen does refuse those eleven keywords first, by name, as the
    # DEFERRAL ``kind_for`` reads off the cell.  What was lost with the arm is the WHY:
    # the screen's own sentence is "a later D2 row does", and there is no later row for a
    # ``maxLength`` -- the keyword lowers at every position the walk decides a node at.
    # :func:`no_type_to_lower_onto` is the deleted arm's sentence restored WITHOUT its
    # minted kind, which is what the arm got wrong and the screen got right.
    #
    # **AND THE SENTENCE IS NOW ANSWERED FOR THE KEYWORDS THIS ROW CAN DECLARE.**  It
    # named the answer and did not give it: "what clears it is §2's ladder at rung
    # KEYWORD -- §5(b)'s widening row, which declares the drop, and not this one".  Row
    # ``10l.35`` turned that into a numbered request, and §5(b) is this row's after all:
    # a widening is declared BY THE HANDLER THAT DROPS THE FACT -- ``approximate.declare``
    # is "the ONE place a widening is minted" (architecture §2) and reads the rung off the
    # cell, so declaring here mints nothing and chooses nothing.  What §5(b) forbids is a
    # handler writing its own rung or its own attribution, and this writes neither.
    #
    # The facts are :attr:`nodes.Typeless.facts`, by ``parse.value_facts`` -- the same
    # derivation every value-carrying kind uses -- so the keyword set is the TABLE's at
    # this position and not a list kept here, and the VALUE each declaration names is the
    # document's own, which is §9's rule ("never approximate on a keyword the walk itself
    # inserted").  Document order, because ``value_facts`` reads the declaration in it and
    # §6 makes the report a function of the document.
    refused = check_keywords(node, {*lower_rules.ON_A_VALUE, *node.facts}, mod=mod)
    if refused is not None:
        return no_type_to_lower_onto(refused, node)
    # Measured over the 1,054 portable documents: **one** node reaches this loop,
    # ``compliance/comply-test-controller-response.json`` at
    # ``/oneOf/6/properties/recorded_calls/items/properties/payload``, which states a
    # ``maxLength: 65536`` and no ``type`` -- its description says the value is "object
    # when content_type is JSON-shaped ... string otherwise", so the bound is the string
    # arm's and the document states no arms.  The widening drops the bound and keeps
    # ``Any``, which is what rung KEYWORD IS ("drop the one keyword, keep the type"), and
    # the attribution is OURS at the cell's own address because the document states its
    # fact plainly -- there is nothing upstream to file.
    for keyword, fact in node.facts.items():
        approximate.declare(
            mod,
            node.pointer,
            keyword,
            node.position,
            fact,
            Reason.NO_TYPE_TO_CARRY_THE_FACT,
        )
    # **THE ANCESTOR'S TYPE IS NOT DECLARED HERE, AND THE REASON IS WHAT ``applied``
    # MEANS** (``adcp-client-python-s4bd``; §2 "A branch's property keeps ``Any``").  §2
    # accepts that widening and §2's own rule is that an accepted widening is DECLARED, so
    # a declaration belongs somewhere -- and it is not this site.  Measured: a
    # ``declare(... "type", {"type": node.applied})`` written here fired **0 times** over
    # all 1,059 portable documents, leaving ``approximated`` at 813 exactly.
    #
    # :attr:`nodes.Base.applied` is "the OTHER fact an enclosing node states about the SAME
    # instance: the ``type`` word" -- ``parse.py``'s own sentence, for "a ``type: object``
    # beside ``oneOf`` is a union whose branches inherit the applied word".  The widening
    # §2 accepts is a different relation: ``core/postal-country-system.json``'s branch
    # states ``properties.country`` and the ROOT states ``properties.country`` too, and
    # those are the same INSTANCE reached by two sibling PATHS, not an enclosing node and
    # the instance it encloses.  ``applied`` does not carry it, correctly.
    #
    # So the declaration needs a reader this site does not have: what every position
    # applying to THIS property says about it.  That is the same two-conjunction problem
    # ``adcp-client-python-01p4`` is about in the verifier, one layer over in the lowering,
    # and it is recorded rather than approximated with a fact that is not the document's.
    # §4's typeless row, with §5's ``not`` row on it where the document states one: a
    # typeless node is ``Any``, and ``Annotated[Any, AfterValidator(NotValue(…)))]`` is
    # ``Any`` minus the values the document excludes, which is the document's own reading
    # -- ``{"not": {"const": v}}`` admits every instance but ``v``.
    return ir.Decided(ir.TypeRef("typing.Any", validators=lower_rules.on_a_value(node.rules)))
