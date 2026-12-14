"""Query the DOCUMENT, resolve to the emitted CLASS, and report the facts asked of each.

**THE OWNER, 2026-11-20** (``adcp-client-python-6id4``): *"You write the manual scripts
which produce something which is wrong around 50% of the time... we need some way to query
the schema or query the emitted classes for this kind of defect. Query the schema for these
instances is easier, because we can use some query language. And when we find the schemas,
we can deterministically find which classes are emitted according to those schemas and just
read those classes."*

**THE EVIDENCE IS FIVE WRONG FIGURES IN ONE SESSION, each from a hand-rolled census, and
each killed by a piece that already existed.**  This module is those pieces wired together
once, so the next question is a PREDICATE and not a new script:

===========================  ===================================================
the wrong figure             what it actually was, and what prevents it here
===========================  ===================================================
14,662 nested unions         **503.**  ``rglob`` counted the ``bundled/`` inlined
                             copies.  :func:`documents` is ``catalogue.stating``.
630 parity divergences       **5 over one tool.**
8 "contradicts"              **1 ours**; 4 were upstream-only with no class of
                             ours.  :func:`query` reports a node with no class as
                             a ROW, so that cannot be silent.
369 of 373 branch            **FALSE.**  Read ``FieldInfo.default``; the mechanism
discriminators "lack a       is the ``PinnedDefault`` MARKER in the annotation,
default"                     used 829 times.  :func:`constructor` reads the
                             annotation and :data:`MARKERS` names them.
237 collapsed-disjunction    **ZERO of ours.**  That TSV censuses UPSTREAM's
pairs                        classes and its own ``upstream``/``whence`` columns
                             say so.  :func:`ours_only` is the screen.
===========================  ===================================================

**THE FOUR PIECES, none of them new.**

population   :func:`documents` -- ``catalogue.stating(bundle)``, the 1,020 documents the
             compiler emits FROM.  Never ``rglob`` over the bundle directory, which also
             holds the ``bundled/`` inlined copies of the same subjects.
walk         :func:`nodes` -- ``bundle.nodes_at``, the ONE walk, which does not descend into
             ``examples`` or ``default`` where a key named like a keyword is DATA.
mapping      :func:`class_index` -- ``__adcp_schema__`` is a ``ClassVar[SchemaRef]`` on
             every emitted class, so node -> class is DETERMINATE and needs no guessing.
             The inverse index is one walk of ``src/adcp/types/_schemas``.
surface      :class:`Surface` -- the CONSTRUCTOR, the PUBLISHED SCHEMA and VALIDATION are
             three different readings and are asked separately.  **A field's behaviour is
             not ``FieldInfo.default``**: ``PinnedDefault``, ``OmittedNotNull`` and
             ``OmittedWhenNone`` live in the ANNOTATION, which is how "369 of 373 lack a
             default" came to be false.

**AND IT REFUSES TO ANSWER RATHER THAN GUESS.**  A node with no class, a class with no
node, a surface a query cannot reach: each is a reported :class:`Row` carrying a
:class:`Reason`, never an omission and never a zero.  All five figures above were SILENT --
nothing said "this population is not the one you think" -- so a query that cannot answer
must say so in the same table as the answers.

Usage::

    # the predicates that ship, with their populations
    ./.venv/bin/python survey/query.py --list

    # a predicate over the document, resolved to classes
    PYTHONPATH=.:src ./.venv/bin/python survey/query.py \\
        --predicate enum_admits_more_than_one --surface published \\
        --report test-results/q-enum.json

    # the screen the 237 should have had: which rows name a class of OURS at all
    PYTHONPATH=.:src ./.venv/bin/python survey/query.py \\
        --predicate invented_value_rows --report test-results/q-0z0u.json
"""

from __future__ import annotations

import argparse
import collections
import enum
import importlib
import json
import pathlib
import sys
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: The bundle every figure in this repository is measured against.  An argument, because D9
#: forbids a version literal in ``codegen/``; a DEFAULT, because a query whose population
#: depends on which bundle the caller remembered is the first wrong figure again.
#:
#: **MOVED WITH THE BUILD, and a pin left behind does not read as stale -- it RAISES.**
#: ``nodes`` hands this to ``patch.for_build``, and four sets of ``patch.BUILD`` REPLACE a
#: document whose ``AUTHORED_AGAINST`` digest is 3.3's, so a 3.2 default made every
#: instrument built on this module die inside the patch layer rather than measure anything:
#: ``python -m survey enum_widening`` was unrunnable for that reason alone.
BUNDLE = ROOT / "schemas" / "cache" / "3.3"

#: Where the compiler writes, and therefore where :func:`class_index` reads.
EMITTED = "adcp.types._schemas"

#: The annotation markers that decide a field's behaviour, named so a query can say which
#: one it found.  ``FieldInfo.default`` is NOT the behaviour: ``Product.format_ids`` carries
#: ``default=None`` and ``metadata=[OmittedNotNull]``, and reading only the first is how
#: "369 of 373 branch discriminators lack a default" was reported for a tree that pins 829
#: of them in the annotation.
MARKERS = ("PinnedDefault", "OmittedWhenNone")


class Surface(enum.StrEnum):
    """Which reading a row's facts came from.  Never two at once in one column."""

    #: the document alone; no class is consulted
    DOCUMENT = "document"
    #: construction: does omission work, and what lands in ``model_fields_set``
    CONSTRUCTOR = "constructor"
    #: ``model_json_schema()`` -- what the class PUBLISHES about itself
    PUBLISHED = "published"
    #: ``model_validate`` and ``strict_validate`` -- what the class ACCEPTS
    VALIDATION = "validation"


class Resolve(enum.StrEnum):
    """WHICH node's class answers for a selected node, stated and never inferred.

    ``NODE`` is the only rule that needs no justification: the class whose
    ``__adcp_schema__`` names this very pointer.

    ``ENCLOSING`` is for a predicate that selects a node the compiler emits no class FOR --
    a ``const`` on a property, a ``minLength`` on a string -- where the question is really
    about the object that CONTAINS it.  Measured: ``const_on_an_optional_property`` selects
    9,010 nodes and **0** of them carry a class, because the compiler emits a class for an
    OBJECT node and a property node is a scalar.  Under ``NODE`` that is 9,010 honest
    refusals; the useful answer is the enclosing class, and asking for it must be a CHOICE
    rather than a fallback -- a tool that silently walked up would be reporting a fact about
    the parent under the child's pointer, which is the conflation that made "369 of 373
    branch discriminators lack a default" sound measured.

    Every row says which rule found its class (``resolved_by``) and how far up it looked
    (``segments_up``), so the two readings can never be added together by mistake.
    """

    NODE = "node"
    ENCLOSING = "enclosing"


class Reason(enum.StrEnum):
    """Why a row carries no facts.  A refusal is a row, which is the whole point."""

    #: A node at a position that OWES a class and has none.  Reported only there:
    #: :func:`owes_a_class` carries the measurement that makes the bare reading useless --
    #: 18,544 of 21,059 nodes have no class and are MEANT not to.
    NODE_HAS_NO_CLASS = "node_has_no_class"
    NODE_NOT_IN_POPULATION = "node_not_in_population"
    SURFACE_UNREACHABLE = "surface_unreachable"
    TWO_CLASSES_AT_ONE_NODE = "two_classes_at_one_node"


@dataclass(frozen=True)
class Row:
    """One answer, or one refusal.  ``facts`` is empty exactly when ``reason`` is set."""

    document: str
    pointer: str
    cls: str | None
    surface: Surface
    facts: Mapping[str, Any] = field(default_factory=dict)
    reason: Reason | None = None
    detail: str = ""
    #: WHICH rule found the class, and how far up the pointer it had to look.  Recorded on
    #: every row because an enclosing-class answer read as a node-class answer is the
    #: conflation :class:`Resolve` carries the measurement about.
    resolved_by: Resolve = Resolve.NODE
    segments_up: int = 0
    #: A stable hash of the NODE's own content.  **``bundle.record`` INLINES a remote
    #: ``$ref``, so one shared subject appears once per referencing document** -- measured
    #: on ``discriminator_beside_a_combinator``: 1,305 rows over 243 distinct subjects, the
    #: heaviest being one ``items`` node reached from 178 documents.  A per-node count over
    #: records is therefore NOT a count of subjects, and reporting one as the other is the
    #: same unit error as counting the ``bundled/`` copies.  Both counts are printed.
    subject: str = ""

    def as_json(self) -> dict[str, Any]:
        return {
            "document": self.document,
            "pointer": self.pointer,
            "class": self.cls,
            "surface": str(self.surface),
            "facts": dict(self.facts),
            "reason": str(self.reason) if self.reason else None,
            "detail": self.detail,
            "resolved_by": str(self.resolved_by),
            "segments_up": self.segments_up,
            "subject": self.subject,
        }


# -- the four pieces ------------------------------------------------------------------ #
def documents(bundle_dir: pathlib.Path = BUNDLE) -> list[str]:
    """The documents the compiler emits FROM -- ``catalogue.stating``, nothing else.

    1,020 on bundle 3.2.  The number this replaces is 14,662, which an ``rglob`` over the
    bundle directory produced by counting the ``bundled/`` inlined copy of every subject
    beside the subject.
    """
    from codegen import catalogue, patch

    return catalogue.stating(patch.for_build(bundle_dir))


def _subject(node: Mapping[str, Any]) -> str:
    """A stable short hash of a node's own content, so one SUBJECT counts once.

    :attr:`Row.subject` carries why: ``bundle.record`` inlines a remote ``$ref``, so the
    same subject is walked once per referencing document.
    """
    import hashlib

    return hashlib.sha256(
        json.dumps(node, sort_keys=True, default=str).encode()
    ).hexdigest()[:12]


def owes_a_class(node: Mapping[str, Any], position: Any) -> bool:
    """Does the compiler owe a CLASS at this node, by the keyword table's own cells?

    **THE BARE "NO CLASS HERE" READING IS USELESS AND WOULD BURY THE SIGNAL**, which the
    owner measured when correcting this module's first draft: over the 1,020 documents there
    are **21,059 nodes and 2,515 that carry a class, so 18,544 -- 88% -- have no class and
    are MEANT not to.**  ``docs/plan/architecture.md`` §3a is why: 19,411 branches state
    only a RULE and mint nothing, and ``DEF``/``ELEM`` keep the default cell because the
    subject there is a definitions section or an array's items.  Reporting all 18,544 would
    hide the handful that matter -- the same failure as a silent count, pointing the other
    way.

    So the question is asked of ``keywords.cell(word, position)``, the table §5 and §3a are
    the rendering of: a node owes a class where one of the keywords it STATES has a cell at
    this position whose own ``compiles`` sentence says it compiles to a class.  Derived from
    the table rather than restated here, so a cell that changes changes this with nothing
    edited; and ``RULE`` is excluded outright because §3a's sentence about it is that it
    mints nothing.

    The residue is the measurement that grades this rule: every node it says OWES a class
    and that has none is a reported row, so a rule that is too generous shows up as a pile
    of rows rather than as a confident number.
    """
    from codegen import keywords

    if position is keywords.Position.RULE:
        return False
    for word in node:
        cell = keywords.cell(word, position)
        if cell is None:
            continue
        if "class" in (cell.compiles or "") and "nothing" not in (cell.compiles or ""):
            return True
    return False


def nodes(
    bundle_dir: pathlib.Path = BUNDLE,
    only: Mapping[str, Any] | None = None,
    form: str = "record",
) -> Iterator[tuple[str, str, dict[str, Any], Any]]:
    """``(document, pointer, node)`` for every node of every stating document.

    ``bundle.nodes_at`` is the ONE walk and it is the reason a key named like a keyword
    inside ``examples`` or ``default`` is not read as a keyword -- that data is where a
    hand-rolled recursion finds "a ``const``" that is somebody's example payload.

    The pointer is normalised to the ``#``-prefixed spelling ``__adcp_schema__`` uses, so
    the walk and the index join without either side being re-spelled at the call site.
    """
    from codegen import bundle, patch

    bundle_dir = patch.for_build(bundle_dir)
    known = set(documents(bundle_dir))
    for document in sorted(known if only is None else (d for d in known if d in only)):
        if form == "published":
            #: **THE PUBLISHED TEXT, WHICH IS A DIFFERENT QUESTION FROM THE RECORD.**
            #: `bundle.record` inlines a REMOTE reference and leaves a LOCAL one, so one
            #: subject reads differently at a document root (a `$ref` into `definitions`)
            #: and at a nested position (the target, expanded). A question about what the
            #: BUNDLE states asks the published file; a question about what the COMPILER
            #: walks asks the record. Measured on
            #: `core/performance-feedback.json#/properties/metric`: the two forms are not
            #: equal to the restated document in the record form and are equal in the
            #: published form, so the form decides the answer and the caller names it.
            record = json.loads((bundle_dir / document).read_text())
        else:
            record = bundle.record(bundle_dir, document, known)
        if not isinstance(record, dict):
            continue
        for pointer, node, position in bundle.nodes_at(record):
            yield document, f"#{pointer}", node, position


class EmitterDefect(Exception):
    """A class in the emitted tree with no node.  **FAILS LOUDLY and is never a row.**

    The owner, 2026-11-20, correcting this module's first draft: a class with no node is
    impossible, so a reported row would make an EMITTER defect look like a query
    limitation -- and the reader would act on the wrong one.

    **MEASURED, AND THE POPULATION IS NARROWER THAN THE FIGURE FIRST GIVEN.**  Of the 3,075
    classes declared at module scope across the 1,094 files of ``_schemas/**``, **2,323
    carry a ``__adcp_schema__`` and 884 do not -- and every one of the 884 is an ``Enum``,
    zero are ``BaseModel`` or ``RootModel``.**  So the assertion holds exactly where the
    owner says it does, over the models, and an enum carrying no ref is the design rather
    than an exception to it: a Python enum mints no schema subject of its own.
    """


def class_index(package: str = EMITTED) -> dict[tuple[str, str], list[type]]:
    """``(document, pointer) -> the emitted classes that carry it`` -- one walk, no guessing.

    ``__adcp_schema__`` is a ``ClassVar[SchemaRef]`` the emitter stamps on every class, so
    this is a READING and not a heuristic: no name matching, no path arithmetic, nothing a
    rename can break silently.

    Keyed on the class's DEFINING module so a re-export does not enter twice, and the value
    is a LIST because a node can carry more than one class -- which :func:`query` reports as
    :attr:`Reason.TWO_CLASSES_AT_ONE_NODE` rather than picking one.

    **AND A MODEL WITH NO NODE RAISES :class:`EmitterDefect` HERE, rather than becoming a
    row.**  That is the owner's correction of this module's first draft and it is the one
    refusal that must NOT be data: see that class for the measurement scoping it to models.

    THE THREE FIGURES THIS INDEX HAS, so none of them can be quoted as another (every one
    measured on this tree):

    =====  ============================================================================
    3,075  classes declared at module scope in ``_schemas/**``
    2,323  of those carrying ``__adcp_schema__`` -- the other 884 are all ``Enum``
    2,269  distinct ``(document, pointer)`` keys they land on; 54 keys carry more than one
    2,515  distinct ``SchemaRef`` values in the emitted TEXT -- 246 more than the runtime has,
           and those are refs written beside a type ALIAS rather than a class
           (``core/brand-id.json#`` -> ``BrandId``, an ``Annotated[str, ...]``), so no
           class carries them and the index correctly does not claim one
    =====  ============================================================================
    """
    import pydantic

    importlib.import_module("adcp.types._surface._flat")  # realise the emitted tree
    out: dict[tuple[str, str], list[type]] = collections.defaultdict(list)
    seen: set[int] = set()
    nodeless: list[str] = []
    for name, module in sorted(sys.modules.items()):
        if module is None or not name.startswith(package):
            continue
        for value in list(vars(module).values()):
            if not isinstance(value, type) or getattr(value, "__module__", None) != name:
                continue
            if id(value) in seen:
                continue
            seen.add(id(value))
            ref = getattr(value, "__adcp_schema__", None)
            if ref is None:
                if issubclass(value, (pydantic.BaseModel, pydantic.RootModel)):
                    nodeless.append(f"{name}.{value.__name__}")
                continue
            out[(ref.document, ref.pointer)].append(value)
    if nodeless:
        raise EmitterDefect(
            f"{len(nodeless)} model(s) in {package} carry no __adcp_schema__, which the "
            f"emitter makes impossible: {nodeless[:5]}. This is a defect of the EMISSION "
            "and not of this query -- it is raised rather than reported so the two cannot "
            "be confused."
        )
    return dict(out)


def _found(
    index: Mapping[tuple[str, str], list[type]], document: str, pointer: str, rule: Resolve
) -> tuple[list[type], int]:
    """The classes answering for ``(document, pointer)`` under ``rule``, and the distance.

    ``ENCLOSING`` walks the pointer up one segment at a time and stops at the FIRST node
    that carries a class, which is the nearest enclosing subject.  It never crosses into
    another document and it never invents: a pointer that reaches ``#`` with nothing found
    is still a refusal.
    """
    held = index.get((document, pointer), [])
    if held or rule is Resolve.NODE:
        return held, 0
    parts = pointer.split("/")
    for up in range(1, len(parts)):
        above = "/".join(parts[:-up]) or "#"
        held = index.get((document, above), [])
        if held:
            return held, up
    return [], 0


# -- the three class surfaces, asked separately ---------------------------------------- #
def constructor(cls: type, node: Mapping[str, Any]) -> dict[str, Any]:
    """What CONSTRUCTION says: whether omission works, and what the annotation marks.

    Reads ``FieldInfo.metadata`` for :data:`MARKERS` and reports ``default`` BESIDE them
    rather than instead of them -- the two disagree constantly and the annotation is the one
    that decides.  ``model_fields_set`` after an omitting construction is the other half: a
    field a marker pins is SET without the caller supplying it, which is the behaviour a
    ``default`` reading cannot see.
    """
    fields: dict[str, Any] = {}
    for name, info in cls.model_fields.items():
        #: **THE MARKER IS READ BY ITS OWN PRINTED NAME AND NOT BY ITS CLASS**, which this
        #: module's own guard caught: a marker's ``type(...).__name__`` is a PRIVATE class
        #: (``OmittedWhenNone``'s is ``_TheDocumentAdmitsANull``), so matching on the class
        #: name found nothing and would have reported "no markers" for a tree that uses them
        #: 829 times -- the same mistake as reading ``FieldInfo.default``, made by the reader
        #: written to prevent it.  The class name is kept beside the match so a renamed
        #: private class is visible rather than silent.
        #:
        #: ``OmittedNotNull`` is no longer one of them: §2's dump row is stated once per
        #: model now (``adcp.types.base._the_absence_rule``) rather than by 7,720 field
        #: markers, so the absence rule is no longer readable off a field's metadata at all
        #: -- ``adcp.types._base.omits_null`` is the predicate that answers for it.
        seen = [(repr(m), type(m).__name__) for m in (info.metadata or [])]
        fields[name] = {
            "required": info.is_required(),
            "default": None if info.default is ... else repr(info.default)[:60],
            "markers": sorted({shown for shown, _cls in seen if shown in MARKERS}),
            "annotation_metadata": sorted({f"{shown} ({cls})" for shown, cls in seen}),
        }
    built: dict[str, Any] = {"omission": None, "fields_set": None}
    try:
        instance = cls.model_construct()
        built["fields_set"] = sorted(instance.model_fields_set)
    except Exception as why:
        built["fields_set"] = f"<{type(why).__name__}>"
    try:
        cls()
        built["omission"] = "accepted"
    except Exception as why:
        built["omission"] = f"{type(why).__name__}"
    return {"fields": fields, **built}


def published(cls: type, node: Mapping[str, Any]) -> dict[str, Any]:
    """What the class PUBLISHES about itself -- ``model_json_schema()``, a third surface.

    Not the document and not the constructor: a field the annotation pins appears here as a
    ``default`` the DOCUMENT may not state, and a field the document requires can appear
    here as optional.  A query that wants either must ask for this surface by name.
    """
    try:
        schema = cls.model_json_schema()
    except Exception as why:
        raise Unreachable(f"model_json_schema raised {type(why).__name__}: {why}") from why
    return {
        "required": sorted(schema.get("required", [])),
        "properties": sorted(schema.get("properties", {})),
        "defaults": {
            k: repr(v["default"])[:40]
            for k, v in sorted(schema.get("properties", {}).items())
            if isinstance(v, dict) and "default" in v
        },
        "additionalProperties": schema.get("additionalProperties"),
    }


def validation(cls: type, node: Mapping[str, Any], payload: Any = None) -> dict[str, Any]:
    """What the class ACCEPTS -- ``model_validate`` beside ``strict_validate``.

    Both, because they are different authorities: the first is the class's own annotation
    and the second is the DOCUMENT asked through ``adcp.types._base``.  A query reporting
    one as the other is the conflation this module exists to stop.
    """
    out: dict[str, Any] = {}
    for label, call in (
        ("model_validate", getattr(cls, "model_validate", None)),
        ("strict_validate", getattr(cls, "strict_validate", None)),
    ):
        if call is None:
            out[label] = "<absent>"
            continue
        try:
            call({} if payload is None else payload)
            out[label] = "accepted"
        except Exception as why:
            out[label] = f"{type(why).__name__}"
    return out


class Unreachable(Exception):
    """A surface this query cannot reach for this class, reported and never guessed."""


SURFACES: dict[Surface, Callable[..., dict[str, Any]]] = {
    Surface.CONSTRUCTOR: constructor,
    Surface.PUBLISHED: published,
    Surface.VALIDATION: validation,
}


# -- the query ------------------------------------------------------------------------- #
def query(
    predicate: Callable[[str, str, Mapping[str, Any]], Any],
    *,
    bundle_dir: pathlib.Path = BUNDLE,
    surface: Surface = Surface.DOCUMENT,
    resolve: Resolve = Resolve.NODE,
    index: Mapping[tuple[str, str], list[type]] | None = None,
    form: str = "record",
) -> list[Row]:
    """Every node the predicate selects, resolved to its class, with the facts asked.

    ``predicate(document, pointer, node)`` returns falsy to skip, ``True`` to select with no
    facts of its own, or a mapping of facts to record.  It is written over the DOCUMENT,
    which is the half a query language is for; the class half is read off the index.

    A selected node with no class is a ROW: ``Reason.NODE_HAS_NO_CLASS``.  That is the
    screen the "8 contradicts" and "237 collapsed-disjunction" figures lacked -- four and
    all 237 of those were upstream classes with no class of ours, and nothing said so.
    """
    index = class_index() if index is None else index
    rows: list[Row] = []
    for document, pointer, node, position in nodes(bundle_dir, form=form):
        asked = predicate(document, pointer, node)
        if not asked:
            continue
        facts = dict(asked) if isinstance(asked, Mapping) else {}
        subject = _subject(node)
        found, up = _found(index, document, pointer, resolve)
        if not found:
            #: **A NODE WITH NO CLASS IS ONLY A ROW WHERE THE POSITION OWES ONE.**
            #: :func:`owes_a_class` carries the 18,544-of-21,059 measurement that makes the
            #: bare reading noise; a node that owes nothing is answered with the fact that
            #: it owes nothing, which is an ANSWER and not a refusal.
            if owes_a_class(node, position):
                rows.append(
                    Row(document, pointer, None, surface, facts, Reason.NODE_HAS_NO_CLASS,
                        detail=f"position {getattr(position, 'name', position)}",
                        resolved_by=resolve, subject=subject)
                )
            else:
                rows.append(
                    Row(document, pointer, None, surface,
                        {**facts, "owes_a_class": False,
                         "position": getattr(position, "name", str(position))},
                        resolved_by=resolve, subject=subject)
                )
            continue
        if len(found) > 1:
            rows.append(
                Row(
                    document,
                    pointer,
                    ", ".join(sorted(c.__name__ for c in found)),
                    surface,
                    facts,
                    Reason.TWO_CLASSES_AT_ONE_NODE,
                    resolved_by=resolve,
                    segments_up=up,
                    subject=subject,
                )
            )
            continue
        cls = found[0]
        if surface is Surface.DOCUMENT:
            rows.append(Row(document, pointer, cls.__name__, surface, facts,
                            resolved_by=resolve, segments_up=up, subject=subject))
            continue
        try:
            facts = {**facts, **SURFACES[surface](cls, node)}
        except Unreachable as why:
            rows.append(
                Row(document, pointer, cls.__name__, surface, facts,
                    Reason.SURFACE_UNREACHABLE, str(why), resolve, up, subject)
            )
            continue
        except Exception as why:  # a surface that raised something else is still a row
            rows.append(
                Row(document, pointer, cls.__name__, surface, facts,
                    Reason.SURFACE_UNREACHABLE, f"{type(why).__name__}: {why}"[:200],
                    resolve, up, subject)
            )
            continue
        rows.append(Row(document, pointer, cls.__name__, surface, facts,
                        resolved_by=resolve, segments_up=up, subject=subject))
    return rows


def whose(name: str) -> str:
    """OURS, UPSTREAM's, or neither -- the fourth question, added after the 0z0u error.

    867 pairs were reported as defects of ours and **not one of them said whose class it
    was**; 237 of them were upstream's, which that table's own ``upstream`` and ``whence``
    columns spell as ``adcp.types.domains.*``.  So a dotted class name is read here rather
    than assumed: ``adcp.types.domains`` is UPSTREAM's generated tree, which this project
    does not emit, and ``adcp.types._schemas`` is ours.
    """
    if name.startswith("adcp.types.domains"):
        return "upstream"
    if name.startswith("adcp.types._schemas") or name.startswith("adcp.types."):
        return "ours"
    return "unknown"


def where_the_default_lives(cls: type, field: str) -> dict[str, Any]:
    """Which of the three surfaces carries a default for `field`, asked one at a time.

    The sanitise lane landed a fix where the defect sat on the PUBLISHED surface alone and
    the Python surface was correct, so a row naming "a default" without naming the surface
    names nothing actionable. Each surface answers for itself:

    constructor
    :   The field is set after `model_construct()` with nothing supplied, or its annotation
        carries a marker. `FieldInfo.default` is reported beside the marker, never instead
        of it.

    published
    :   `model_json_schema()` states a `default` for the property.

    validation
    :   `model_validate({})` fills the field, which is the behaviour a caller sending an
        empty body sees.
    """
    from pydantic_core import PydanticUndefined

    out: dict[str, Any] = {"field": field}
    info = cls.model_fields.get(field)
    if info is None:
        out["constructor"] = "no such field on the class"
    else:
        #: **`PydanticUndefined` IS NOT A DEFAULT, and printing it as one invites the
        #: misreading this function exists to prevent.** The first tally over these 50 rows
        #: read `default: PydanticUndefined` as "a default is present" and reported 50 of 50
        #: carrying one on the constructor surface; the true figure is zero. `is_required()`
        #: is the question, and the sentinel never reaches a reader.
        marks = sorted({repr(m) for m in (info.metadata or [])} & set(MARKERS))
        has_default = not info.is_required() and info.default is not PydanticUndefined
        out["constructor"] = {
            "required": info.is_required(),
            "default": repr(info.default)[:40] if has_default else "no default",
            "markers": marks,
            "carries_a_default": bool(has_default or marks),
        }
    try:
        schema = cls.model_json_schema()
        prop = schema.get("properties", {}).get(field, {})
        out["published"] = (
            {"default": repr(prop["default"])[:40]} if "default" in prop else "no default"
        )
    except Exception as why:
        out["published"] = f"unreachable: {type(why).__name__}"
    try:
        held = cls.model_validate({})
        out["validation"] = (
            {"filled": repr(getattr(held, field, None))[:40]}
            if field in held.model_fields_set
            else "not filled"
        )
    except Exception as why:
        out["validation"] = f"refuses an empty body: {type(why).__name__}"
    return out


def ours_only(pairs: Mapping[tuple[str, str], Any], surfaces: bool = False) -> list[Row]:
    """Which of ``pairs`` (document, pointer) names a class of OURS -- the missing screen.

    This is the one the "237 collapsed-disjunction pairs" needed: that TSV's own ``upstream``
    and ``whence`` columns name an ``adcp.types.domains.*`` class, which is UPSTREAM's tree,
    and every row was reported as ours.  A pair with no class here is a row with
    :attr:`Reason.NODE_HAS_NO_CLASS`, so the answer cannot be a silent zero.
    """
    index = class_index()
    known = set(documents())
    out: list[Row] = []
    for (document, pointer), facts in sorted(pairs.items()):
        shown = dict(facts) if isinstance(facts, Mapping) else {"row": facts}
        if isinstance(facts, Mapping) and facts.get("upstream_class"):
            shown["whose_class_the_row_named"] = whose(str(facts["upstream_class"]))
        if document not in known:
            out.append(
                Row(document, pointer, None, Surface.DOCUMENT, shown,
                    Reason.NODE_NOT_IN_POPULATION,
                    "not one of catalogue.stating's documents")
            )
            continue
        found = index.get((document, pointer), [])
        if not found:
            out.append(
                Row(document, pointer, None, Surface.DOCUMENT, shown,
                    Reason.NODE_HAS_NO_CLASS)
            )
            continue
        if surfaces and len(found) == 1 and isinstance(facts, Mapping) and facts.get("field"):
            shown["surfaces"] = where_the_default_lives(found[0], str(facts["field"]))
        out.append(
            Row(document, pointer, ", ".join(sorted(c.__name__ for c in found)),
                Surface.DOCUMENT, shown)
        )
    return out


# -- the predicates that ship ---------------------------------------------------------- #
def enum_admits_more_than_one(document: str, pointer: str, node: Mapping[str, Any]) -> Any:
    held = node.get("enum")
    if isinstance(held, list) and len(held) > 1:
        return {"members": len(held)}
    return False


def const_on_an_optional_property(document: str, pointer: str, node: Mapping[str, Any]) -> Any:
    """A ``const`` the enclosing object does NOT require -- the pinned-default question.

    Read off the PARENT's ``required``, which is why the pointer and not only the node is
    passed to a predicate: a ``const`` is a statement about a value and "optional" is a
    statement one level up.
    """
    if "const" not in node:
        return False
    parts = pointer.split("/")
    if len(parts) < 3 or parts[-2] != "properties":
        return False
    return {"const": repr(node["const"])[:40], "property": parts[-1]}


def discriminator_beside_a_combinator(
    document: str, pointer: str, node: Mapping[str, Any]
) -> Any:
    for word in ("oneOf", "anyOf", "allOf"):
        if isinstance(node.get(word), list) and "discriminator" in node:
            return {"combinator": word, "branches": len(node[word])}
    return False


#: The three strips a restatement question can ask, because the answer changes with the set
#: and a caller must name which one it means. Measured on
#: `adcp-client-python-t7va`'s own population, published form:
#:
#: ========================  =====  ==================================================
#: strip                      rows  why it reads that way
#: ========================  =====  ==================================================
#: `documentation`               0  a document root carries `$schema` and a nested
#:                                  restatement does not, so nothing ever matches
#: `documentation-and-schema`  134  the row's own reading: annotations that cannot
#:                                  change what a node admits, and `$schema`
#: `annotations`            29,740  `codegen.keywords.ANNOTATIONS` also drops `default`,
#:                                  `discriminator` and every `x-` key, so a bare
#:                                  `{"type": "string"}` matches every titled scalar
#: ========================  =====  ==================================================
STRIPS = {
    "documentation": frozenset({"title", "description", "examples"}),
    "documentation-and-schema": frozenset(
        {"title", "description", "examples", "$schema", "$id", "$comment"}
    ),
    #: `codegen.keywords.ANNOTATIONS` minus the two names that DO change what a node
    #: admits in this project: `default`, which the pinned-default decision gives force to,
    #: and `discriminator`, which selects a branch. Everything else in that set is
    #: documentation or provenance, so two bodies differing only there state one subject.
    #: `enumDescriptions` is the name that decides the figure: without it,
    #: `enums/outcome-target-cost-strength.json` reads 0 restating positions instead of 3.
    "admission-neutral": None,
    "annotations": None,  # codegen.keywords.ANNOTATIONS, plus every `x-` key
}

#: The two names `admission-neutral` keeps, with the decision that gives each one force.
CHANGES_ADMISSION = frozenset({"default", "discriminator"})


def stripped(node: Mapping[str, Any], strip: str = "documentation-and-schema") -> Any:
    """``node`` without the keys that cannot change what it admits.

    `STRIPS` names the three sets and carries the measurement that separates them. The
    `annotations` set is `codegen.keywords.ANNOTATIONS` plus every `x-` key, which is the
    repository's own reading and the same screen `codegen/catalogue.py` applies.
    """
    from codegen import keywords

    wide = strip == "annotations"
    if wide:
        drop = keywords.ANNOTATIONS
    elif strip == "admission-neutral":
        drop = keywords.ANNOTATIONS - CHANGES_ADMISSION
    else:
        drop = STRIPS[strip]
    if isinstance(node, Mapping):
        return {
            key: stripped(value, strip)
            for key, value in sorted(node.items())
            if key not in drop and not (wide and key.startswith("x-"))
        }
    if isinstance(node, list):
        return [stripped(v, strip) for v in node]
    return node


def titled_bodies(
    bundle_dir: pathlib.Path = BUNDLE,
    strip: str = "documentation-and-schema",
    form: str = "record",
) -> dict[str, list[str]]:
    """``hash of a stripped root body -> the titled documents that state it``.

    A document counts as titled when its root carries a `title`, which is what makes it a
    named subject a nested restatement can be resolved to.
    """
    out: dict[str, list[str]] = collections.defaultdict(list)
    for document, pointer, node, _position in nodes(bundle_dir, form=form):
        if pointer != "#" or not node.get("title"):
            continue
        out[_subject(stripped(node, strip))].append(document)
    return dict(out)


def restates_a_titled_document(
    bodies: Mapping[str, list[str]], strip: str = "documentation-and-schema"
) -> Callable[[str, str, Mapping[str, Any]], Any]:
    """A predicate selecting a NESTED node whose stripped body equals a titled document's.

    `adcp-client-python-t7va` asks this question: the bundle restates a titled document as
    the whole body of a node somewhere else, joined to it by no `$ref`, so the compiler
    mints a second class for one subject.

    The predicate skips a document's own root and skips a node carrying a `$ref`, because a
    reference already resolves to the document and states no second subject.
    """

    def predicate(document: str, pointer: str, node: Mapping[str, Any]) -> Any:
        if pointer == "#" or "$ref" in node:
            return False
        held = bodies.get(_subject(stripped(node, strip)))
        if not held or (len(held) == 1 and held[0] == document):
            return False
        return {"restates": ", ".join(sorted(held)), "restated_documents": len(held)}

    return predicate


def restating_positions(
    bundle_dir: pathlib.Path = BUNDLE,
    strip: str = "documentation-and-schema",
    form: str = "record",
) -> list[Row]:
    """Every restating position, with the class at it and the class at the restated root.

    The question that decides `adcp-client-python-t7va`: a restating position is a duplicate
    public name only when our tree emits a class there AND that class differs from the one
    at the restated document's root. Where our tree already resolves the position to the
    document's class, the position costs nothing and the headline count overstates the work.

    Each row carries `verdict`, which is one of the following values:

    duplicate_name
    :   Our tree emits a class at the position and a different class at the restated root.

    resolves_to_the_document
    :   Both positions carry the same class, so the subject has one name.

    no_class_at_the_position
    :   Our tree emits nothing at the position, so no name is duplicated.

    no_class_at_the_restated_root
    :   The document's own root carries no class, so the comparison has no second side.
    """
    bodies = titled_bodies(bundle_dir, strip, form)
    index = class_index()
    rows = query(
        restates_a_titled_document(bodies, strip),
        bundle_dir=bundle_dir,
        surface=Surface.DOCUMENT,
        index=index,
        form=form,
    )
    out: list[Row] = []
    for row in rows:
        restated = sorted(str(row.facts.get("restates", "")).split(", "))
        roots = [c.__name__ for d in restated for c in index.get((d, "#"), [])]
        here = row.cls
        if not roots:
            verdict = "no_class_at_the_restated_root"
        elif here is None:
            verdict = "no_class_at_the_position"
        elif here in roots:
            verdict = "resolves_to_the_document"
        else:
            verdict = "duplicate_name"
        out.append(
            Row(
                row.document,
                row.pointer,
                here,
                row.surface,
                {**row.facts, "root_class": ", ".join(sorted(set(roots))), "verdict": verdict},
                row.reason,
                row.detail,
                row.resolved_by,
                row.segments_up,
                row.subject,
            )
        )
    return out


def union_with_branches(document: str, pointer: str, node: Mapping[str, Any]) -> Any:
    """A node stating a `oneOf` or `anyOf` with two or more branches.

    `adcp-client-python-ycfa` asks how many such nodes have no class of ours at the union's
    own pointer, which is the question `query` answers for every predicate: the row reads
    `node_has_no_class`, and the branch classes under it are a separate reading.

    Measured at trunk over the published form, restricted to the unions whose own branch
    pointers carry two or more classes: 176 union pointers, of which 139 carry a class at
    the union pointer and **37 carry nothing**, 18 of those 37 under a `discriminator`. The
    row's 48 is that 37, and 176 is its 179.
    """
    for word in ("oneOf", "anyOf"):
        held = node.get(word)
        if isinstance(held, list) and len(held) >= 2:
            return {
                "combinator": word,
                "branches": len(held),
                "discriminator": bool(node.get("discriminator")),
            }
    return False


def properties_beside_a_combinator(
    document: str, pointer: str, node: Mapping[str, Any]
) -> Any:
    """A node stating `properties` AND a `oneOf`/`anyOf` at the same level.

    **THESE KEYWORDS ARE CONJUNCTIVE AND THE EMITTED PARENT HAS TO CARRY BOTH HALVES.**
    JSON Schema evaluates every keyword of a node against the whole instance, so
    `{properties: P, oneOf: [A, B]}` admits an instance satisfying `P` AND one of `A`
    or `B`. The properties are therefore every branch's, and a developer holding the
    PARENT is entitled to read one off it.

    Found at `media-buy/get-reporting-status-response.json#`, which states 25 properties
    beside a two-branch `oneOf`: the emitted `GetReportingStatusResponse` carries 15
    fields and **22 of the 25 are on `SuccessfulLookup` alone**, so `FailedLookup` and
    the parent cannot type `account_id`, `periods`, `receipts` or `coverage`. Acceptance
    survives it -- the document's `additionalProperties: true` and the tree's
    `extra='allow'` keep the values, in `__pydantic_extra__` -- so no refusal reports it
    and the loss is entirely in the TYPED surface.

    `union_parent_fields` cannot answer this and is not wrong to miss it: it intersects
    the BRANCHES and asks what the parent omits of that, so a property the document
    states at the root and the compiler put on one branch is outside its population
    (`missing_from_parent` is `[]` for exactly this row, in two consecutive runs).
    The question here is the parent against its DOCUMENT, which is a different join.

    Facts are the document's side only, because a predicate is handed no class. Run with
    ``--surface constructor`` and the row carries the class's fields beside them, which
    is the join the artifact exists to make readable.
    """
    held = node.get("properties")
    if not isinstance(held, Mapping) or not held:
        return False
    for word in ("oneOf", "anyOf"):
        branches = node.get(word)
        if isinstance(branches, list) and len(branches) >= 2:
            return {
                "combinator": word,
                "branches": len(branches),
                "stated_properties": len(held),
                "properties": ",".join(sorted(held)),
                "required": ",".join(sorted(node.get("required") or ())),
            }
    return False


def inside_a_rule_region(document: str, pointer: str, node: Mapping[str, Any]) -> Any:
    """A node under an `if`, `then`, `else` or `not`, at any depth.

    §3a states that a RULE position mints no type, so a node inside an `if`, `then`, `else`
    or `not` is not a stating position of any layer. A screen that reads a node's OWN
    position misses the descendants: a node at `#/oneOf/1/not/anyOf/1` sits inside a `not`
    and its own position is BRANCH. The facts record the rule keywords in the pointer and
    the depth below the deepest one, so the one-step reading and the whole-path reading are
    separable in the output.

    **THIS DOES NOT ANSWER `adcp-client-python-q5g`, AND THAT IS MEASURED.** The row's unit
    is §3a's pending-set entries, of which 26 are bare over 88 positions; this predicate
    selects 33,103 rows over 6,776 subjects, because every node under a rule qualifies
    whether or not any layer groups it. Read q5g's figure off `tests_emit/judgment.py`
    through `judged(catalogue.Admitted(BUNDLE), emit.standing_order(BUNDLE))`, which is what
    `tests_emit/test_judgment_table.py` ratchets. Use this predicate for the region, not for
    the row.
    """
    parts = pointer.split("/")
    rules = [seg for seg in parts if seg in ("if", "then", "else", "not")]
    if not rules:
        return False
    deepest = max(i for i, seg in enumerate(parts) if seg in ("if", "then", "else", "not"))
    return {
        "rule_keywords": ", ".join(rules),
        "depth_below_rule": len(parts) - 1 - deepest,
    }


PREDICATES: dict[str, Callable[..., Any]] = {
    "union_with_branches": union_with_branches,
    "properties_beside_a_combinator": properties_beside_a_combinator,
    "inside_a_rule_region": inside_a_rule_region,
    "enum_admits_more_than_one": enum_admits_more_than_one,
    "const_on_an_optional_property": const_on_an_optional_property,
    "discriminator_beside_a_combinator": discriminator_beside_a_combinator,
}


def invented_value_rows(table: pathlib.Path) -> dict[tuple[str, str], Any]:
    """``adcp-client-python-0z0u``'s ``invented-value`` rows, keyed for :func:`ours_only`.

    **THE ``pointer`` CELL HOLDS SEVERAL POINTERS AT 62 OF THE 145 ROWS, COMMA-JOINED**, and
    reading it as one is a figure about the parsing rather than about the tree.  Caught by
    this module's own output on its first run: the pointer-shape tally printed
    ``#,/allOf/N,/allOf/N`` 39 times, a string no ``__adcp_schema__`` can ever equal, so
    every one of those rows would have reported ``node_has_no_class`` for a reason that was
    mine.  That is the exact failure mode this file exists to stop, one layer out, and it is
    recorded here rather than fixed quietly: **a composite key is a wrong population too.**

    Each pointer of a multi-pointer cell becomes its own entry, because the cell means "the
    conjunction states this field at these positions" -- several nodes, one claim.
    """
    rows: dict[tuple[str, str], Any] = {}
    lines = table.read_text().splitlines()
    names = lines[0].split("\t")
    for line in lines[1:]:
        cells = dict(zip(names, line.split("\t")))
        if cells.get("kind") != "invented-value":
            continue
        pointers = [p.strip() for p in (cells.get("pointer") or "").split(",") if p.strip()]
        for pointer in pointers or [""]:
            rows[(cells["document"], pointer)] = {
                "field": cells.get("field"),
                "upstream_class": cells.get("upstream"),
                "document_states": cells.get("document_states"),
                "cell_held_pointers": len(pointers),
            }
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="query", description=__doc__)
    ap.add_argument("--predicate", help="a predicate name, or `invented_value_rows`")
    ap.add_argument("--surface", type=Surface, choices=list(Surface), default=Surface.DOCUMENT)
    ap.add_argument(
        "--resolve",
        type=Resolve,
        choices=list(Resolve),
        default=Resolve.NODE,
        help="which node's class answers: the node itself, or the nearest ENCLOSING one "
        "(every row records which rule found it and how far up)",
    )
    ap.add_argument("--bundle", type=pathlib.Path, default=BUNDLE)
    ap.add_argument(
        "--table",
        type=pathlib.Path,
        default=ROOT / "survey" / "invented-defaults-9.6.1.tsv",
        help="the TSV `invented_value_rows` reads",
    )
    ap.add_argument("--report", type=pathlib.Path)
    ap.add_argument(
        "--strip",
        choices=tuple(STRIPS),
        default="documentation-and-schema",
        help="which keys to drop before comparing two bodies; STRIPS carries the figure "
        "each set produces",
    )
    ap.add_argument(
        "--form",
        choices=("record", "published"),
        default="record",
        help="read the compiler's RECORD (remote references inlined) or the bundle's "
        "PUBLISHED text; the two answer different questions",
    )
    ap.add_argument("--list", action="store_true", help="the predicates that ship")
    ns = ap.parse_args(argv)
    if ns.list or not ns.predicate:
        print("predicates over the DOCUMENT (resolved to classes through __adcp_schema__):")
        for name in PREDICATES:
            print(f"  {name}")
        print("  restates_a_titled_document (adcp-client-python-t7va, with the class pair)")
        print("  invented_value_rows        (adcp-client-python-0z0u's 145, screened)")
        print(f"\nsurfaces: {', '.join(str(s) for s in Surface)}")
        print(f"resolve : {', '.join(str(r) for r in Resolve)}")
        return 0

    if ns.predicate == "restates_a_titled_document":
        rows = restating_positions(ns.bundle, strip=ns.strip, form=ns.form)
    elif ns.predicate == "invented_value_rows":
        rows = ours_only(invented_value_rows(ns.table), surfaces=True)
    else:
        rows = query(
            PREDICATES[ns.predicate],
            bundle_dir=ns.bundle,
            surface=ns.surface,
            resolve=ns.resolve,
            form=ns.form,
        )

    answered = [r for r in rows if r.reason is None]
    print(f"predicate {ns.predicate}  surface {ns.surface}  resolve {ns.resolve}  "
          f"form {ns.form}  strip {ns.strip}")
    print(f"  rows            : {len(rows)}")
    print(f"  distinct SUBJECTS: {len({r.subject for r in rows if r.subject})}"
          "   (a record inlines a remote $ref, so one subject recurs per document)")
    print(f"  ANSWERED        : {len(answered)}")
    for reason in Reason:
        held = [r for r in rows if r.reason is reason]
        if held:
            print(f"  {str(reason):24}: {len(held)}")
    if ns.report:
        ns.report.parent.mkdir(parents=True, exist_ok=True)
        ns.report.write_text(
            json.dumps(
                {
                    "predicate": ns.predicate,
                    "surface": str(ns.surface),
                    "resolve": str(ns.resolve),
                    "documents_in_population": len(documents(ns.bundle)),
                    "rows": [r.as_json() for r in rows],
                },
                indent=1,
            )
        )
        print(f"  -> {ns.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
