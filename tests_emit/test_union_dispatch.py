"""§4's FIRST dispatch source, and the one thing a consumer of a union root meets.

``docs/plan/final-state.md`` reading 3: "A payload offered to a union base resolves to
its branch, for every payload the document admits.  The dispatch key is one that
**determines** the branch, which requires the document to guarantee its presence in
every instance it admits -- pinning a key is not determining it.  **Decided by**
constructing every union base's dispatch over the whole tree and requiring that none
raises, plus: no union dispatches on a key its document lets an instance omit."

Both halves are here, and the first is the one that catches a root a consumer cannot use
at all: ``Field(discriminator=<key>)`` over an ``Optional[Literal[...]]`` is refused by
pydantic when the ADAPTER IS BUILT, not when a payload arrives, so every
``model_validate`` on such a root raises ``PydanticUserError`` before validating
anything.  ``media-buy/refine-proposals-response.json`` was one
(``adcp-client-python-82m.23``), and nothing else in this suite saw it: the module
imports, every branch class validates, and ``./check`` counts the document as emitted
and unrefused.  Only a draw through the ROOT meets it.

**NEITHER HALF ASSERTS CODE SHAPE.**  The first constructs the dispatch and requires no
exception; the second reads the document and compares it with the key the class carries.
``_BRANCH_DISCRIMINATOR`` is read because it IS the ``Field(discriminator=)`` the base
installs (``BranchDispatchMixin._branch_adapter``) and there is nothing else at runtime
that names the key.

**THERE IS A SECOND DISPATCH SOURCE AND IT IS NOT A SECOND KEY**
(``adcp-client-python-j0fr``, the owner's correction of 2026-11-07).  Where the branches
differ only in which keys are PRESENT, no property's value identifies the branch, and the
base carries ``_BRANCH_PRESENCE`` -- a clause per branch -- out of which it builds
pydantic's CALLABLE discriminator.  It is read here for the first half's reason: it IS the
``Discriminator(...)`` the base installs.  The second half -- "no union dispatches on a
key its document lets an instance omit" -- is about a key, and a presence dispatch names
none, so that clause's population is the keyed bases and says nothing about these.
Measured in the tree: 151 union bases declaring a branch list, **83 dispatching on a key's
value, 10 on a key set, 58 on neither**.

**THE DOCUMENT SIDE IS THE DOCUMENT OF RECORD** (``bundle.record``, §9), so a branch
that is a bare ``$ref`` has its target's ``required`` where the branch sits and this file
resolves nothing of its own.

The payload rows for ``adcp-client-python-82m.23`` and ``.24`` are at the end.  Each is a
claim about an ACCEPTED SET, so ``jsonschema`` states it first and the class is then
asked to agree -- a class wider than its document is what both rows were.
"""

from __future__ import annotations

import collections
import importlib
import pkgutil
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import fresh
import jsonschema
import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

import adcp.types._schemas as schemas_pkg
import constructed
from adcp.types._base import BranchDispatchMixin, applied_schema, through_the_store
from codegen import bundle
from codegen.verify import witness
from nodeset import claimed, partitions, ratchet

REPO = Path(__file__).resolve().parents[1]
#: **The bundle a run reads, taken from the ONE declaration of it**
#: (``adcp-client-python-lzzj.11.1``).  This module held its own PUBLISHED literal while
#: every class it grades was emitted from the PATCHED bundle, so its two halves ranged over
#: two different document sets.  Measured against ``fresh.PUBLISHED``: the published
#: directory is portable over 1,054 documents and the run's over 1,059, the five only the
#: patched one holds are documents ``patches/8525`` ADDS, and of the 1,054 they share 211
#: differ -- 200 of those beyond ``$schema``/``title``/``description``.  So the published
#: path is ``adcp-client-python-fr4r``'s lookup error waiting at whichever clause names a
#: document first, and a quietly different answer at each of the others.
BUNDLE = fresh.BUNDLE
#: The two union keywords, in the order §5 reads them.  A node states at most one of
#: them: the bundle holds 0 nodes stating both, and ``lower_union.keyword`` refuses one.
UNION = ("oneOf", "anyOf")


def _records() -> dict[str, dict]:
    """Every portable document as its document of record -- ``tests_emit/constructed.py``'s.

    **ONE derivation and not this module's own**, which is that file's own rule: the
    construction below is keyed on ``(document, pointer, stack)`` and holds its memo on
    the instance, so a module that rebuilt the records would hand the construction a
    second set of equal-but-not-identical mappings and *"every memo above it stops
    hitting"* (``codegen.verify.witness.Construction``'s reader rule, §9).  It also
    reported two readings of one number, which ``tests/nodeset.py`` names as how a verdict
    comes to disagree with the gate it cites.

    The derivation is unchanged -- ``bundle.record`` over ``bundle.portable(BUNDLE)``,
    keeping the documents the record answers for -- so what moves is who owns it.
    """
    return constructed.records()


def _at(root: Any, pointer: str) -> Any:
    """The node ``pointer`` names in a document of RECORD, READ THROUGH ITS STORAGE.

    ``docs/plan/architecture.md``, "A READER ASKING WHAT THE DOCUMENT STATES READS
    THROUGH THE STORAGE": the record holds each distinct subtree once and references the
    entry at every occurrence, so **a reference to a storage entry is not a fact the
    document states -- it is where the fact is kept.**  Every question this file asks is
    semantic (what does this document require at this pointer, what does it admit there),
    so every walk here dereferences.

    **The dereference is the package's own seam and not a second reading written here**,
    which is the other half of that section: ``through_the_store`` for the hop a DESCENT
    crosses -- a pointer that walked into the inlined text walks into a reference now, and
    that function is what makes the two the same pointer -- and ``bundle.expanded`` for the
    node handed back.

    The node is handed back EXPANDED because every caller here makes it the ROOT of a
    ``jsonschema.Draft7Validator``, where a surviving ``#/definitions/Shared<N>`` resolves
    against the node rather than against the record and raises ``PointerToNowhere``.  That
    is what three checks did on the merged tree, and the classes they grade were right:
    ``Account._ROOT_REQUIRED`` is ``('brand', 'operator')`` and the arm's ``required`` is
    ``['status', 'task_id']``.  The stored form is the record's and is not the thing to
    change; the raw walk was.
    """
    node = root
    for part in [p for p in pointer.lstrip("#").split("/") if p]:
        node = through_the_store(node, root)
        node = node[int(part)] if isinstance(node, list) else node[part]
    return bundle.expanded(node, root)


def _union_node(node: Any) -> dict | None:
    """The node that states the combinator, found from the one a CLASS is cut at.

    A union root reached through an ``allOf`` conjunct is a class at the COMPOSING
    node's pointer, so the keyword is one hop down -- and the record has already inlined
    the reference, which is why this descends ``allOf`` and nothing else.
    """
    if not isinstance(node, dict):
        return None
    if any(kw in node for kw in UNION):
        return node
    for conjunct in node.get("allOf") or []:
        found = _union_node(conjunct)
        if found is not None:
            return found
    return None


def _required_names(node: Any, root: Any) -> frozenset[str]:
    """Every name this declaration requires ON ITS OWN, through its ``allOf`` conjuncts
    and through a LOCAL ``$ref``.

    ``codegen.lower.union.requires``' reading of a branch, on the document side: a
    ``required`` inside a conjunct requires those names just as much, because draft-07
    applies a conjunct to the same instance, and a bare ``$ref`` branch requires what its
    TARGET requires -- which is where that branch's fields come from (§4's two bases).

    **The LOCAL pointer is followed and the absolute one is already gone**: the record
    inlines every cross-document reference and leaves a ``#/definitions/x`` alone, so
    ``core/requirements/catalog-field-binding.json``'s two branches are each
    ``{"$ref": "#/definitions/<X>"}`` and the ``kind`` they pin is required by the ENTRY.
    Read without this hop they look like branches requiring nothing, and the check
    reports a defect the document does not have.
    """
    if not isinstance(node, dict):
        return frozenset()
    names = frozenset(n for n in (node.get("required") or []) if isinstance(n, str))
    for conjunct in node.get("allOf") or []:
        names |= _required_names(conjunct, root)
    ref = node.get("$ref")
    if isinstance(ref, str) and ref.startswith("#"):
        names |= _required_names(_at(root, ref), root)
    return names


def _mixin_classes(package: Any) -> dict[str, type[BaseModel]]:
    """Every class of a tree rooted at ``package`` that carries
    :class:`BranchDispatchMixin`.

    Keyed by its qualified name, which is what a failure has to report: a base and the
    branches that inherit its ``_branch_adapter`` fail together, so the three names tell
    a reader which base the one defect is.

    **A PACKAGE ROOT IS A DOCUMENT'S MODULE, so ``ispkg`` is NOT a screen here**
    (``adcp-client-python-bxu``, the reading, and ``-5uz``, this site).
    ``emit.module_file``'s layout rule writes a document whose own path is also a
    DIRECTORY of the bundle to ``<path>/__init__.py``, so ``brand.json``'s module is
    ``adcp.types._schemas.brand`` and ``pkgutil`` reports it as a package.  Screening
    those out put 31 of the tree's 1,088 modules outside reading 3 -- 30 empty layout
    markers and ``brand/__init__.py``, which carries 111 class statements, 68 pydantic
    classes and 44 enums -- so a union base or branch declared by ``brand.json`` was
    never asked to construct its dispatch.

    **MEASURED HERE, which is what says the screen cost this file a reading and not only
    a module count**: with it, 718 classes carry the mixin; without it, 728.  The ten are
    ``brand``'s, and one of them -- ``ColorRef`` -- is a base CARRYING A DISPATCH KEY, so
    1 of this file's 83 keyed bases was never compared against the key its document
    guarantees (:func:`test_no_union_dispatches_on_a_key_its_document_lets_an_instance_omit`).
    That second gate's OTHER half is sighted: ``_records`` ranges over
    ``bundle.portable``, which holds ``brand.json``.  It is a LOOKUP and not a
    denominator, though, so a sighted document side cannot notice a class side that is
    short -- the enumeration here is the only thing either gate ranges over.

    Recursion was never what the screen cost: ``walk_packages`` descends into a package
    whether or not the caller keeps its ``ispkg`` entry, so what was lost is exactly the
    package's OWN ``__init__.py`` body.  The tree's own root is outside this walk by
    construction and nothing is lost there -- ``walk_packages`` enumerates a package's
    CHILDREN, and a package's ``__init__`` IS the package -- and ``_schemas/__init__.py``
    is the empty marker ``emit.write`` writes.

    **The package is a PARAMETER** so that the reading can be run over a tree built to
    carry a known defect, which is the only thing that says it reaches one:
    :func:`test_the_dispatch_reading_reaches_a_union_base_a_package_root_declares` is
    that A/B, and the real tree is green either way.
    """
    names = sorted(
        info.name
        for info in pkgutil.walk_packages(package.__path__, package.__name__ + ".")
    )
    out: dict[str, type[BaseModel]] = {}
    for name in names:
        module = importlib.import_module(name)
        for value in vars(module).values():
            if (
                isinstance(value, type)
                and issubclass(value, BaseModel)
                and issubclass(value, BranchDispatchMixin)
                and value.__module__ == name
            ):
                out[f"{name}.{value.__name__}"] = value
    return out


def _emitted_mixin_classes() -> dict[str, type[BaseModel]]:
    """:func:`_mixin_classes` over the tree a fresh run emits, which is what §4 grades."""
    return _mixin_classes(schemas_pkg)


def _dispatch_failures(classes: dict[str, type[BaseModel]]) -> dict[str, str]:
    """Every class whose dispatch does not CONSTRUCT, with pydantic's own reason.

    **The failure is collected and not raised**, because the obligation is over every
    class and the first raising one would otherwise hide the rest -- which is the defect
    ``adcp-client-python-82m.23`` records from the other side: pydantic's message names
    the first branch it INSPECTS rather than the branch at fault, so a reader following
    one traceback goes to the wrong class.  The whole list is the finding.
    """
    raised: dict[str, str] = {}
    for name in sorted(classes):
        try:
            classes[name]._branch_adapter()
        except Exception as why:  # the failure IS the finding
            raised[name] = f"{type(why).__name__}: {why}"
    return raised


def test_every_union_bases_dispatch_constructs() -> None:
    """Reading 3's first half: constructing the dispatch raises for no class.

    **The FAILURE IS COLLECTED AND NOT RAISED**, because the obligation is over every
    class and the first raising one would otherwise hide the rest -- which is the defect
    82m.23 records from the other side: pydantic's message names the first branch it
    INSPECTS (``RefineProposalsResponseCompleted``, the one that IS pinned) rather than
    the branch at fault, so a reader following one traceback goes to the wrong class.
    The whole list is the finding.

    Ranged over every class carrying the mixin and not over the bases alone, for the
    same reason: ``_branch_adapter`` is inherited, so a branch of a broken base raises
    too, and a population of bases would report the one defect as one line where the
    consumer meets three.

    **THIS GATE HAS NO SECOND DERIVATION**, which is why the one below exists.  It is an
    absence over one enumeration -- nothing else here says how many union bases the
    bundle states -- so a walk that cannot see part of the tree reports green for free on
    that part and no equality disagrees.  ``claimed`` refuses only an EMPTY population.
    """
    classes = _emitted_mixin_classes()
    population = claimed("classes carrying BranchDispatchMixin", classes)
    raised = _dispatch_failures({name: classes[name] for name in population})
    assert raised == {}, raised


def _declaring_bases() -> dict[str, type[BaseModel]]:
    """Every emitted class that DECLARES a branch list, which is what a union base is.

    ``_branch_models`` is inherited, so ``__dict__`` and not ``getattr``: a branch of a
    base carries the attribute and is not a base, and the distinction is the one
    ``test_a_consumers_subclass_of_a_union_base_keeps_its_own_schema`` is about.
    """
    classes = _emitted_mixin_classes()
    return {n: c for n, c in classes.items() if c.__dict__.get("_branch_models")}


def _dispatched_to(branch: type, got: type) -> bool:
    """Is ``got`` the class dispatch reaches from ``branch``?

    ``branch`` itself, or a class one of the union bases beneath it names in its OWN
    ``_branch_models`` -- transitively, because §5's nested row makes a branch that
    composes a union a BASE of its own and the hook fires again inside it.  That second
    hop is ``adcp-client-python-1bj``: ``adagents.json``'s
    ``AdCPAgentsAuthorizationCommunityFormatRegistry`` is the root's ``#/oneOf/1`` and the
    class a payload drawn from it comes back as is ``…CommunityFormatRegistryBranch0``,
    declared at ``#/oneOf/1/allOf/0/anyOf/0`` -- a branch OF that branch, reached by
    dispatch, which is this reading holding at a nested root and not failing at the outer
    one.  The other root branch, ``…AuthoritativeLocation``, REFUSES that payload and the
    document refuses it at ``#/oneOf/0`` on ``'authoritative_location' is a required
    property``, so the two branches do not overlap and the hop is the only admissible
    answer -- which is the measurement that closed that row.

    The walk is over the DECLARED lists and never ``issubclass``, which would admit a
    consumer's unrelated refinement and so would stop the check grading the dispatch at
    all.

    **This is a SECOND SPELLING of ``tests/test_emit.py``'s ``_dispatched_to`` and that is
    ``adcp-client-python-mz8l``'s row**, not a decision taken here: the relation belongs
    beside ``_branch_models``, which ``adcp/types/_base.py`` declares, and moving it is a
    change to a file two other lanes are live in.
    """
    seen: set[type] = set()
    frontier = [branch]
    while frontier:
        at = frontier.pop()
        if at is got:
            return True
        if at in seen:
            continue
        seen.add(at)
        frontier += list(at.__dict__.get("_branch_models", ()))
    return False


def _admits(root: dict, pointer: str, payload: Any) -> str:
    """``""`` where the document admits ``payload`` at ``pointer``, else its first reason.

    **The document side is ``_base.applied_schema``**, which is §8's pairing rule -- "a
    branch class of a root union is paired with its branch node read UNDER THE ROOT'S
    SIBLINGS" -- and not a reading written here.  Asked at ``"#"`` it is the whole
    document, which is the screen reading 3's own sentence names: *for every payload the
    document admits*.

    **The RESOLUTION SCOPE is the document and the SCHEMA is the node, spelled the way
    ``_base._refuse_at`` spells it** -- ``validator(scope).evolve(schema=node)`` -- so a
    local ``$ref`` the record leaves alone resolves against the document and this file
    states no second reading of what a refusal is.  The format checker comes with it for
    the same reason: it is the set the production path asserts under.
    """
    node = applied_schema(root, pointer)
    validator = jsonschema.validators.validator_for(root, jsonschema.Draft7Validator)
    at_the_node = validator(root, format_checker=validator.FORMAT_CHECKER).evolve(schema=node)
    errors = sorted(
        at_the_node.iter_errors(payload), key=lambda e: [str(p) for p in e.absolute_path]
    )
    return "" if not errors else errors[0].message[:160]


def _branch_sites(base: type) -> collections.Counter[tuple[str, str]]:
    """How many of ``base``'s branch CLASSES are stamped at each ``(document, pointer)``.

    **A POSITION IS NOT ALWAYS A BRANCH IDENTITY, and the census below cannot ask its own
    question where it is not.**  Every clause here draws a witness at a branch's own
    ``__adcp_schema__`` and then asks what the dispatch did with it; "the branch it was
    drawn from" presupposes that the position names ONE branch.  Measured over this tree:
    151 bases declare 609 branch models over **552 distinct positions**, and 13 of those
    positions carry more than one branch class -- ``core/package-format-snapshot.json``'s
    ``#/allOf/0`` carries all SIXTEEN, because the sixteen arms the document states at
    ``#/allOf/0/oneOf/0..15`` ("Image Format Declaration", "HTML5 Format Declaration", …)
    are each emitted as a class stamped at their PARENT.

    A witness at such a position was drawn from the shared node and from no branch in
    particular, so exactly one of the sixteen can come back and the other fifteen would be
    recorded as a dispatch that missed its branch.  That is not a fact about the dispatch:
    one value cannot resolve to sixteen classes, and a clause asserting it would be
    unsatisfiable by construction.

    **AND THE STAMP IS ALREADY GRADED, WHICH IS WHY NOTHING HERE ASSERTS IT.**
    ``tests_emit/test_one_node_is_one_declaration.py::test_one_schema_node_is_declared_by_at_most_one_class``
    ranges over the nodes, counts class OBJECTS, and is RED on exactly these 13 pointers.
    Re-asserting it here would be the two-derivations defect ``tests/nodeset.py`` names;
    naming the cell and leaving the assertion where it lives is the alternative.  The 13
    are reported in their own partition cell by every clause below.
    """
    counted: collections.Counter[tuple[str, str]] = collections.Counter()
    for branch in base.__dict__["_branch_models"]:
        ref = branch.__dict__["__adcp_schema__"]
        counted[(ref.document, ref.pointer)] += 1
    return counted


def _witness_at(document: str, pointer: str) -> tuple[Any, str]:
    """The CONSTRUCTED witness at a branch position: ``(value, "")`` or ``(None, reason)``.

    **THIS IS WHAT ``./check`` READS, and that is the whole of why it is here.**  What
    stood in its place was a lookup into ``tests_emit/accepts-corpus`` under
    ``harness.corpus_key({document, pointer, admits})`` -- a hash addressing a hypothesis
    DRAW held between runs.  The corpus was deleted by decision: the verifier's three
    checks ARE the grading path now, with no corpus, no cache, no budget, no depth cap and
    no example count, so ``cold == warm``.  The three clauses below kept calling
    ``harness.corpus_key`` and have raised ``AttributeError`` at their first line ever
    since -- §9's own warning arriving, *a gate that cannot run reports nothing while
    looking like a gate*.

    :meth:`codegen.verify.witness.Construction.applied` is the entry point and not
    :meth:`~codegen.verify.witness.Construction.value`, for the reason ``applied``'s own
    docstring states: ``value`` builds what a NODE's keywords state, ``applied`` builds
    what the node states UNDER THE CONJUNCTION THAT REACHES IT, which is the subject
    ``SchemaBound.strict_validate`` validates a class against.  A branch at ``#/anyOf/1``
    of a document whose root requires keys outside the ``anyOf`` is exactly that case: the
    downward reading's value is refused by the document at ``#`` and grades nothing, while
    the upward one is the payload a consumer of that branch actually holds.  Measured over
    this tree, it is the difference between 552 witnesses and 552 witnesses of which far
    fewer survive the document's own screen.

    **ONE construction and no cap**, read through ``tests_emit/constructed.py`` so that
    this module's 552 positions hit the same memo every other reader of the tree fills.
    The pointer travels WITH the call and no subtree is copied, which is the reader rule
    beside §9's identity rule.

    **A pointer the record does not hold is a FINDING and never a silent absence.**  A
    floor MISS used to be a legitimate "not offered" -- a pair the store had never been
    given -- and the partition had an ``unheld`` cell for it.  A construction does not
    miss that way: it either builds a witness or it names a reason, and both are answers
    about the NODE.  So the reason is carried back here and the caller records it as a
    defect rather than as missing data.  ``witness._local`` is the ONE reading of the two
    pointer spellings, shared with ``tests_emit/test_witness_applied.py``: a ``SchemaRef``
    spells ``#`` and ``#/oneOf/0`` where the record's pointer space spells ``""`` and
    ``/oneOf/0``, and two spellings of that mapping is how a grader and a construction come
    to disagree about which node a class names.
    """
    local = witness._local(pointer)
    if local is None or document not in constructed.records():
        return None, f"{pointer} is not a pointer of a graded record"
    try:
        built = constructed.whole().applied(document, local)
    except Exception as why:  # noqa: BLE001 -- a pointer the record cannot reach is a finding
        return None, f"{type(why).__name__}: {why}"
    if not built.held:
        return None, built.reason or str(built.source)
    return built.value, ""


def _declares_the_widening(base: type) -> bool:
    """Does this base DECLARE that which branch an overlapping payload becomes is dropped?

    §4's own answer for a union matching none of the three dispatch sources: "a union
    matching none of the three emits a plain ``A | B`` over its branches and declares a
    **WIDENED** approximation at the union's pointer where the combinator is ``oneOf``,
    and nothing at all where it is ``anyOf``".  Read off the CLASS's own
    ``__adcp_approximations__`` -- the declaration a consumer of the wheel can see --
    rather than off a compile, so the exemption below is one the TREE states and not one
    this file grants.

    **IT ASKED FOR ``UNDERDETERMINED`` UNTIL 2026-11-18, AND SO COULD NEVER FIRE.**  The
    2026-11-16 correction to ``codegen/lower/union.py`` pointed both of its minting sites
    at ``WIDENED`` for ``oneOf`` and at nothing for ``anyOf``, which is §4's sentence
    above.  Measured on the fresh tree at this commit: **820** approximation entries over
    752 emitted classes, ``WIDENED`` 344 and ``NARROWED`` 476 and ``UNDERDETERMINED``
    **0** -- and 0 over the 149 declaring bases, whose 141 entries are 55 ``WIDENED`` and
    86 ``NARROWED``.  So the exit this clause offers an inseparable ``oneOf`` was shut:
    no base in the tree can take it, and the only reason nothing reddened is that the 42
    payloads landing elsewhere are all ``anyOf`` and leave by
    :func:`_owes_no_declaration`.  An exit a genuinely inseparable ``oneOf`` needs is
    kept, pointed at what is minted.

    **AND IT IS THE DECLARATION AT THE UNION'S OWN POINTER, NOT ANY WIDENING THE CLASS
    CARRIES**, which is why ``kind`` alone is not the question.  A union base carries
    every declaration its node and its conjuncts took: of the 149, **33** carry some
    ``WIDENED`` entry (27 ``oneOf``, 6 ``anyOf``) and most of those sit at ``if``,
    ``maxLength`` and ``properties`` pointers that say nothing about which branch a
    payload becomes.  Asked at the union's pointer -- ``<the base's pointer>/<the
    combinator>``, the spelling ``codegen/lower/union.py`` mints at, with the keyword the
    document writes there -- it matches **10**, all ``oneOf``.  Taking the kind alone
    would hand the exemption to 23 more bases for a widening one keyword away, which is
    the shape of the exemption ``adcp-client-python-84a9`` had removed.
    """
    ref = base.__dict__.get("__adcp_schema__") or base.__adcp_schema__
    keyword = base._branch_combinator()  # type: ignore[attr-defined]
    at = ("#" + ref.pointer.lstrip("#")).rstrip("/") + "/" + keyword
    return any(
        a.kind == "WIDENED"
        and a.document == ref.document
        and a.pointer == at
        and a.keyword == keyword
        for a in getattr(base, "__adcp_approximations__", ())
    )


def _owes_no_declaration(base: type) -> bool:
    """Does §4 leave this base with NOTHING to declare, so no declaration can be read?

    §4 decides what each combinator declares, and both statements of it say the same
    sentence -- ``docs/plan/rebuild-plan.md``'s union section, *"a union matching none of
    the three emits a plain ``A | B`` over its branches and declares a WIDENED
    approximation at the union's pointer where the combinator is ``oneOf``, and nothing
    at all where it is ``anyOf``"*, and ``docs/plan/architecture.md``'s IR section,
    *"Where it is ``anyOf`` it declares nothing: the model admits exactly what the
    document admits, and the only loss -- which branch an overlapping payload becomes --
    is observable by no witness and no dump."*  ``A | B`` admits the union of the
    branches, which is exactly what "at least one branch matches" admits, so **nothing
    widens and nothing narrows** and there is no dropped fact for an annotation to carry.
    ``codegen/lower/union.py`` implements that at BOTH of its minting sites, each guarded
    on the keyword (corrected 2026-11-16, when the sites declared ``UNDERDETERMINED`` for
    both combinators and 13 ``anyOf`` pointers carried a declaration §4 forbids).

    **SO AN INSEPARABLE ``anyOf`` CAN TAKE NEITHER OF THE TWO EXITS THIS CLAUSE OFFERED**,
    which is the third case and not a loosening of the other two.  It cannot dispatch to
    the branch its payload was drawn from, because there is no such branch to reach: the
    branches of ``core/async-response-data.json`` are 42 titled ``$ref``\\ s to operation
    response documents that all share ``{status, task_id}``, so ``{'status':
    'submitted', 'task_id': 'a'}`` satisfies many at once and which one pydantic answers
    with is declaration order.  And it cannot carry the declaration :func:`_declares_the_widening`
    reads, because §4 forbids minting one here -- a base that declares nothing is not,
    at an ``anyOf``, a base that failed to declare something.

    **WHAT IS ASKED INSTEAD IS NOT WEAKER, AND THE TWO REMAINING CONDITIONS ARE WHERE THE
    CHECK'S VALUE IS.**  The honest question at an inseparable ``anyOf`` is whether the
    branch it dispatched to ALSO admits the payload -- which the caller below asks of the
    DOCUMENT at the answering branch's own pointer, exactly as it does under a declared
    widening.  "A branch the document admits" is a long way from "any branch at all": a
    landing the document REFUSES stays in ``wrong`` whatever the combinator is, and so
    does a landing outside the base's own branch list.  Measured on this tree, 0 of the
    42 land on a branch the document refuses and 0 land outside the branch list, so the
    exemption is spent entirely on the case §4 describes.

    **Read off the CLASS and not off a compile**, for :func:`_declares_the_widening`'s reason:
    ``_branch_combinator`` is the document's own keyword as the emitter wrote it onto the
    base (``adcp.types._base.BranchDispatchMixin``), so this is the tree's own statement
    of which combinator it lowered, not this file's second reading of the bundle.

    **This exempts NOTHING about ``oneOf``.**  "Exactly one" refuses the instance that
    matches two branches and ``A | B`` admits it, so an inseparable ``oneOf`` DOES drop a
    fact, does owe a declaration, and keeps both of the original exits -- dispatch
    exactly, or declare.  That is the stricter case and it is untouched.
    """
    return base._branch_combinator() == "anyOf"  # type: ignore[attr-defined,no-any-return]


def _answering_pointer(base: type, got: type) -> str:
    """The pointer the class that ANSWERED a dispatch carries, as a document pointer.

    Read off the class's own ``__adcp_schema__`` and not off the branch list's index,
    because the answering class may be a branch OF a branch (``adcp-client-python-1bj``)
    and its pointer is then nested.  ``base`` is unused and kept so that a caller holding
    both reads as asking a question about the pair.
    """
    del base
    ref = got.__dict__.get("__adcp_schema__") or got.__adcp_schema__
    return "#" + ref.pointer.lstrip("#")


def _branches_the_document_admits(base: type, root: dict, payload: Any) -> list[str]:
    """The branch pointers of ``base`` whose own node the DOCUMENT admits ``payload`` at.

    The question ``adcp-client-python-1bj`` says has to be asked before any landing is
    called a defect, asked of EVERY branch rather than of the two the verdict names: a
    dispatch that answers with one of several admissible branches has dropped the fact
    the WIDENED declaration at the combinator says is dropped, and a dispatch
    that REFUSES where exactly one branch is admissible has thrown away an answer the
    document determined.  Those are different outcomes and the count is what separates
    them.

    **It also refutes one sentence of ``adcp-client-python-84a9``, which is why it is
    derived here rather than taken from that row.**  84a9 reads "the branches do NOT
    overlap in the DOCUMENT for these four payloads -- the document names exactly one
    admissible branch each".  Measured over the documents of record, the document admits
    17, 16, 16 and 32 of ``core/async-response-data.json``'s 42 branches for those four
    payloads.  So THE DOCUMENT ADMITS THEM, which is what an ``anyOf`` over an admitting
    branch means, and a dispatch that refused them refused what the document accepts.
    What answers them is not "the document's branch" -- there is no such singular thing
    where the document admits 17 -- but the FIRST in declaration order among the branches
    this function names, which is the criterion the dispatch already applied wherever the
    structural first match happened to land on one of them.
    """
    return [
        pointer
        for branch in base.__dict__["_branch_models"]
        if not _admits(root, (pointer := _answering_pointer(base, branch)), payload)
    ]


def test_a_payload_the_document_admits_dispatches_to_the_branch_it_was_drawn_from() -> None:
    """Reading 3's SENTENCE, graded on behaviour: offer a payload, read the class back.

    "A payload offered to a union base resolves to its branch, for every payload the
    document admits."  :func:`test_every_union_bases_dispatch_constructs` grades the
    decider's first conjunct -- the dispatch CONSTRUCTS -- and that is not this: a base
    whose adapter builds can still hand a caller an object that is not what it was given,
    silently, which is worse than a refusal.  So this one offers a VALUE and asserts the
    TYPE that comes back.

    **THE PAYLOAD IS CONSTRUCTED, AND THAT IS WHAT ``./check`` READS** (:func:`_witness_at`).
    It is :meth:`codegen.verify.witness.Construction.applied`'s value at the BRANCH's own
    pointer -- the node read under the conjunction that reaches it, which is the subject
    ``SchemaBound.strict_validate`` validates that branch's class against.  DERIVED, so
    this cannot pass by hand-picking an instance that happens to resolve; a function of
    ``(document, pointer)`` and of nothing else, so every lane and CI grade the same
    witness with no store to go stale and ``cold == warm``.

    What stood here was a lookup into ``tests_emit/accepts-corpus`` under
    ``harness.corpus_key``, and this clause has raised ``AttributeError`` at that line
    since the corpus was deleted -- red for weeks while reporting nothing, which is §9's
    own warning about a gate that cannot run.

    **THE VERDICT IS COMPARED BY REASON AND NOT ONLY BY OUTCOME**, which is the whole of
    why the exemption below is small enough to state.  A payload landing on another branch
    is not automatically a defect: where the DOCUMENT admits that other branch too, the
    branches overlap and §4's own answer is already written down -- "a union matching none
    of the three emits a plain ``A | B`` over its branches and declares a WIDENED
    approximation at the union's pointer where the combinator is ``oneOf``", and "WHICH
    branch an overlapping payload becomes is the fact dropped".  So the exemption is the
    base's OWN DECLARATION
    (:func:`_declares_the_widening`), read off the class a consumer holds; a base that declares
    nothing gets no exemption, and a base that declares one must still land INSIDE its own
    branch list.

    **AND THERE IS A THIRD CASE THIS CLAUSE HAD NO EXIT FOR, WHICH IS §4's OWN ``anyOf``
    SENTENCE AND NOT A LOOSENING** (:func:`_owes_no_declaration`, 2026-11-17).  §4 decides
    what each combinator declares -- "a WIDENED approximation at the union's pointer where
    the combinator is ``oneOf``, and **nothing at all where it is ``anyOf``**" -- because
    ``A | B`` admits exactly what "at least one" admits, so an ``anyOf`` drops no fact and
    owes no declaration.  Both the exits above are then shut at an inseparable ``anyOf``:
    the payload satisfies many branches at once so "the branch it was drawn from" is not
    reachable, and the declaration the other exit reads is one §4 forbids this emission
    to mint.  Asking for it anyway reported the EMISSION as a defect for obeying its own
    decision -- which is ``CLAUDE.md``'s opening rule arriving from the check's side: the
    defect a decision gets rediscovered as.

    **THE THIRD EXIT IS NOT "ANY BRANCH", AND THE DIFFERENCE IS THE WHOLE OF THE CLAUSE'S
    VALUE.**  What is asked at an ``anyOf`` is the same last question asked under a
    declared widening -- does the DOCUMENT admit the payload at the ANSWERING branch's own
    pointer -- and the two conditions before it are unchanged: a landing outside the base's
    own branch list is ``wrong``, and a landing the document REFUSES is ``wrong``, whatever
    the combinator.  ``oneOf`` keeps both original exits and is untouched: "exactly one"
    refuses the instance that matches two branches, ``A | B`` admits it, so an inseparable
    ``oneOf`` DOES drop a fact and must dispatch exactly or declare.

    **AND THE EXEMPTION A DECLARED WIDENING USED TO BUY IS GONE, which is
    ``adcp-client-python-84a9`` answered by the owner's ruling of 2026-11-06** -- *"if the
    discriminator is empty, I believe that's a schema error"*, and a dispatch must not
    guess where the document gives it nothing to dispatch on.  A landing the document
    REFUSES at the answering branch is now ``wrong`` whatever any document declares, and
    nothing is exempted for being widened one document away.  What takes its place is the
    REFUSAL the keyless dispatch now raises
    (``adcp.types._base.BranchDispatchMixin._undetermined``) and the one obligation a
    refusal owes: **where the document admits exactly ONE branch, the dispatch may not
    refuse** -- it had an answer the document determined and threw it away.  Over 0 or 2
    or more admissible branches there is no such answer and the refusal is the only thing
    that is not a guess.

    **Measured on this bundle at this commit** (``NODESET_CENSUS``, 2026-11-17): 149 bases
    declaring 605 branch models over 550 distinct branch positions, of which 539 name
    exactly one branch class and 11 carry several (:func:`_branch_sites`).  The
    construction builds a witness at **all 539** -- 0 approximated, 0 unreachable, which is
    what ``without_a_witness`` below would report.  Of the 539, 472 the document admits at
    its ROOT, and the 67 it refuses are not what this reading is about --
    ``trusted-match/provider-registration.json`` is the instructive one, where the root's
    ``if``/``then`` requires ``countries``, the value built at ``#/anyOf/1`` is admitted by
    that branch node and refused by the document, and the base refuses it correctly.  Of
    the 472: **430 reach the branch they were drawn from or a branch of it, 42 land on a
    branch the document ALSO admits, and 0 are refused by the base.**

    **THE 42 ARE ALL ``anyOf`` AND NOT ONE OF THEM IS A DECLARED WIDENING**, which is the
    measurement :func:`_owes_no_declaration` was written for and the reason the exemption
    had to be read off the COMBINATOR rather than off a declaration.  They sit in two
    documents -- 31 at ``core/async-response-data.json``'s 42-branch ``anyOf``, whose
    branches are titled ``$ref``\\ s to operation response documents that all share
    ``{status, task_id}``, and 11 at ``core/requirements/asset-requirements.json``'s
    12-branch ``anyOf`` -- and **0 of the 42 declare anything at the union's pointer**,
    because ``codegen/lower/union.py`` mints nothing at an ``anyOf`` and §4 is what tells
    it not to.  The two figures this clause's value rests on are both **0**: 0 of the 42 land
    outside the base's own branch list, and **0 of the 42 land on a branch the DOCUMENT
    refuses**.  Of the 149 bases, 131 are ``oneOf`` and 18 ``anyOf``, and no ``oneOf``
    base lands elsewhere at all -- so the stricter clause is not merely preserved here,
    it is the one nothing currently needs.

    **"0 are refused by the base"** is the figure worth reading beside
    ``adcp-client-python-84a9``.  The four
    payloads of that row were refused by the base, each drawn at a branch of
    ``core/async-response-data.json``'s 42-branch ``anyOf``, because the corpus's draw at a
    branch satisfied the branch node alone and the document then refused it at ``#`` on
    ``'errors' is a required property`` or ``'products' is a required property``.  The
    upward reading does not produce such a value: a witness built under the conjunction
    that reaches the branch satisfies the root's own ``required`` too, so the four are
    admitted and dispatch to their own branches, and ``refused_as_undetermined`` is empty.
    The obligation a refusal owes is still asserted below for whenever one occurs.

    **AND NONE OF THOSE NUMBERS IS ASSERTED, which is deliberate and is this suite's own
    rule** (``tests/test_every_check_names_its_set.py``: a check may not pin a census as an
    equality).  The non-vacuity defence this clause needs is real all the same, and it is
    the LESSON of the weeks this clause spent raising ``AttributeError``: a derivation that
    stops answering must not be able to leave the assertions holding over an empty loop.
    So it is :func:`claimed` and :func:`partitions` instead: the bases are named, the
    positions naming one branch are named, and both the screen and the outcome are
    PARTITIONS -- every branch position names one branch class or several, every position
    naming one is admitted-or-refused by the document, and every admitted payload reached
    its branch or landed elsewhere under a declaration.  Measured: a construction that
    answered nothing takes this clause to ``empty set of nodes -- every assertion over it
    holds vacuously`` rather than to green.

    **AND A POSITION THE CONSTRUCTION CANNOT ANSWER FOR IS ASSERTED, NOT CELLED**
    (``without_a_witness``).  It is 0 of 539 today.  It is not a partition cell because a
    cell that grows absorbs a regression and because "cannot build a witness here" is a
    statement about the node with no cap behind it to excuse it -- it names the document,
    the pointer and the construction's own reason.
    """
    bases = _declaring_bases()
    graded_bases = claimed("emitted union bases declaring a branch list", bases)
    records = _records()

    positions: set[tuple[str, str]] = set()
    names_one_branch: set[tuple[str, str]] = set()
    several_branch_classes_are_stamped_here: set[tuple[str, str]] = set()
    admitted: set[tuple[str, str]] = set()
    refused_by_the_document: set[tuple[str, str]] = set()
    reached_its_branch: set[tuple[str, str]] = set()
    elsewhere_the_document_also_admits: set[tuple[str, str]] = set()
    refused_as_undetermined: set[tuple[str, str]] = set()
    without_a_witness: dict[str, tuple[str, str, str]] = {}
    wrong: dict[str, tuple[str, str, str, str]] = {}
    for name in sorted(graded_bases):
        base = bases[name]
        stamped = _branch_sites(base)
        for branch in base.__dict__["_branch_models"]:
            ref = branch.__dict__["__adcp_schema__"]
            site = (ref.document, ref.pointer)
            positions.add(site)
            if stamped[site] > 1:
                # The position names no ONE branch, so "the branch it was drawn from" has
                # no referent here (:func:`_branch_sites`).
                several_branch_classes_are_stamped_here.add(site)
                continue
            names_one_branch.add(site)
            payload, why = _witness_at(ref.document, ref.pointer)
            if payload is None:
                # **NOT AN ABSENCE OF DATA.**  A floor MISS was a pair the store had never
                # been given; a construction with no cap either builds a witness or names
                # what it could not read, and that is a finding about the NODE.
                without_a_witness[f"{name} <- {branch.__name__}"] = (
                    ref.document,
                    ref.pointer,
                    why,
                )
                continue
            root = records[ref.document]
            if _admits(root, "#", payload):
                # Not a payload the DOCUMENT admits, so not what this reading is about.
                refused_by_the_document.add(site)
                continue
            admitted.add(site)
            try:
                got = type(base.model_validate(payload))
            except ValidationError:
                # **THE KEYLESS DISPATCH REFUSED RATHER THAN GUESSED**
                # (``adcp.types._base.BranchDispatchMixin._undetermined``,
                # ``adcp-client-python-84a9``).  The one obligation a refusal owes is that
                # the document determined no branch: where it admits exactly ONE, the
                # dispatch had the answer and threw it away, and that is a defect of ours
                # whatever the document does.
                where = f"{name} <- {branch.__name__} -> REFUSED"
                determined = _branches_the_document_admits(base, root, payload)
                if len(determined) == 1:
                    wrong[where] = (
                        ref.document,
                        ref.pointer,
                        "the document admits exactly one branch "
                        f"({determined[0]}) and the dispatch refused",
                        repr(payload)[:200],
                    )
                else:
                    refused_as_undetermined.add(site)
                continue
            if _dispatched_to(branch, got):
                reached_its_branch.add(site)
                continue
            where = f"{name} <- {branch.__name__} -> {got.__name__}"
            if not (_declares_the_widening(base) or _owes_no_declaration(base)):
                wrong[where] = (
                    ref.document,
                    ref.pointer,
                    "no WIDENED declaration at the union's pointer",
                    repr(payload)[:200],
                )
            elif not any(
                _dispatched_to(other, got) for other in base.__dict__["_branch_models"]
            ):
                wrong[where] = (
                    ref.document,
                    ref.pointer,
                    "outside the base's own branch list",
                    repr(payload)[:200],
                )
            elif not _admits(root, _answering_pointer(base, got), payload):
                # The branches OVERLAP in the document, and the answering branch is one the
                # DOCUMENT admits -- which is the one question an inseparable union can be
                # asked.  Under a ``oneOf`` the base's own WIDENED declaration says
                # it in its own words, "WHICH branch an overlapping payload becomes is the
                # fact dropped"; under an ``anyOf`` §4 says there is no fact to drop and so
                # nothing to declare (:func:`_owes_no_declaration`).  Both reach here only
                # after the document has admitted the branch that answered.
                elsewhere_the_document_also_admits.add(site)
            else:
                # **A LANDING THE DOCUMENT REFUSES IS A WRONG OBJECT IN A CALLER'S HANDS,
                # and nothing exempts it** (``adcp-client-python-84a9``, the owner's ruling
                # of 2026-11-06).  A declared widening one document away used to: the
                # answering branch is a bare ``$ref``, its class inherits a root declaring
                # ``WIDENED`` at ``#``, and the keyless dispatch SELECTS with
                # ``model_validate`` -- the wide verdict -- so a structural first match
                # reached a branch the document gives to someone else.  The exemption is
                # removed rather than narrowed, and what answers the four payloads it
                # covered is the dispatch's own refusal above.
                wrong[where] = (
                    ref.document,
                    ref.pointer,
                    "the document REFUSES the answering branch "
                    f"({_answering_pointer(base, got)}): "
                    f"{_admits(root, _answering_pointer(base, got), payload)}",
                    repr(payload)[:200],
                )
    assert without_a_witness == {}, without_a_witness
    assert wrong == {}, wrong
    claimed("branch positions a union base names", positions)
    claimed("branch positions naming exactly one branch class", names_one_branch)
    partitions(
        positions,
        names_one_branch=names_one_branch,
        several_branch_classes_are_stamped_here=several_branch_classes_are_stamped_here,
    )
    partitions(
        names_one_branch,
        admitted=admitted,
        refused_by_the_document=refused_by_the_document,
    )
    claimed("branch payloads the document admits at its root", admitted)
    partitions(
        admitted,
        reached_its_branch=reached_its_branch,
        elsewhere_the_document_also_admits=elsewhere_the_document_also_admits,
        refused_as_undetermined=refused_as_undetermined,
    )
    claimed("branch payloads that reached their own branch", reached_its_branch)


# --------------------------------------------------------------------------- #
# adcp-client-python-84a9: a keyless dispatch, and the four payloads it answered wrong
# --------------------------------------------------------------------------- #
ASYNC = "core/async-response-data.json"

#: The owner's own payload, 2026-11-06: *"The failure payload has to be a get-products
#: error response.  Why does it get differently?"*  It is the committed accepts floor's
#: instance at ``core/async-response-data.json#/anyOf/18`` -- a ``create_media_buy``
#: FAILURE -- and it is spelled here rather than read from the store because a row has to
#: carry its own evidence (``adcp-client-python``'s memory on a bead citing lane scratch).
A_CREATE_MEDIA_BUY_FAILURE = {
    "confirmed_at": None,
    "media_buy_id": "",
    "packages": [],
    "revision": 1,
    "status": "failed",
}
#: The CONTROL, and the floor's instance at ``#/anyOf/0`` itself: a payload the document
#: ADMITS at that branch comes back as that branch, so the row below is a narrowing of the
#: dispatch and not a closing of the base.
A_GET_PRODUCTS_RESPONSE = {
    "cache_scope": "public",
    "status": "failed",
    "unchanged": True,
    "wholesale_feed_version": "",
}


@pytest.mark.xfail(
    reason=(
        "DISPATCH ERROR-MAPPING (adcp-client-python-q5w8): the union discriminates "
        "correctly for VALID payloads (the 9302 schema patch made the "
        "(asset_type, delivery_type) pair distinct), but the REFUSAL still does not "
        "name the fault position -- the dispatch aggregates every branch's refusal "
        "instead of mapping a union's ValidationError back to the named branch and "
        "field. The schema formulation is now derivable; the error-mapping layer is "
        "the follow-up."
    ),
    strict=False,
)
def test_a_keyless_dispatch_answers_with_a_branch_the_document_admits() -> None:
    """``adcp-client-python-84a9``, graded by a VALUE on both sides.

    ``core/async-response-data.json``'s root is a 42-branch ``anyOf`` whose branches pin
    no property the document guarantees, so ``_BRANCH_DISCRIMINATOR`` is ``""`` and the
    branch is selected by a structural first match.  ``#/anyOf/0`` is a bare ``$ref`` to
    ``media-buy/get-products-response.json``, whose root DECLARES ``('#', 'WIDENED',
    'if')`` -- its ``if``/``then``/``else`` chain is what requires ``errors`` on a failed
    response, a rule ``model_validate`` does not apply -- so the branch class admits
    payloads its own node refuses and the first match reached it.

    **THE DOCUMENT ADMITS THIS PAYLOAD, AND THAT SETTLES IT.**  An ``anyOf`` admits a
    payload exactly when SOME branch admits it, so the question is never "does the branch
    pydantic reached first admit it" -- which is a fact about declaration order.  This
    very payload is admitted at the ROOT (asserted below) and at ``#/anyOf/18``, the
    branch it was drawn from, so a class that refused it refused what its document
    accepts: reading 1, and 21 failures in upstream's behavioural suite, all on this
    document.

    **The four facts, each a value and not a structure.**  The document admits the payload
    at its ROOT; the document REFUSES it at ``#/anyOf/0``, where the structural first
    match lands; the class at ``#/anyOf/0`` agrees with its document, because
    ``strict_validate`` refuses it with THAT SAME reason while ``model_validate`` admits;
    and the BASE therefore walks on and answers with a branch whose DOCUMENT admits it.

    **It is not ``adcp-client-python-1bj``**, where the other root branch REFUSED the
    payload and the hop was the only admissible answer.  Here the DRAWN branch
    (``#/anyOf/18``) admits on both sides and ``#/anyOf/0`` refuses on both sides, so the
    class is right and the FIRST MATCH was wrong.

    **And the walk is not a second guess**: the branch answered is required to be one
    :func:`_branches_the_document_admits` names, which is the same criterion the dispatch
    already applied to the 46 of 228 committed branch payloads that land on a branch other
    than the one they were drawn from and are kept.

    **The control** is the floor's own instance at ``#/anyOf/0``: a payload the document
    admits THERE still comes back as that branch, so the walk reaches only the payloads
    the first match got wrong.
    """
    root = _records()[ASYNC]
    module = importlib.import_module("adcp.types._schemas.core.async_response_data")
    base = module.AdCPAsyncResponseData
    at_zero = next(
        b for b in base.__dict__["_branch_models"] if b.__adcp_schema__.pointer == "#/anyOf/0"
    )

    # The document's own verdicts, with their reasons, on both sides of the dispatch.
    assert _admits(root, "#", A_CREATE_MEDIA_BUY_FAILURE) == ""
    assert _admits(root, "#/anyOf/18", A_CREATE_MEDIA_BUY_FAILURE) == ""
    assert (
        "'errors' is a required property"
        in _admits(root, "#/anyOf/0", A_CREATE_MEDIA_BUY_FAILURE)
    )

    # The CLASS at #/anyOf/0 agrees with its document and only the wide verdict admits,
    # which is the widening arriving at a dispatch.
    assert isinstance(
        at_zero.model_validate(A_CREATE_MEDIA_BUY_FAILURE), at_zero
    ), "the branch class's wide verdict is the premise of this row"
    with pytest.raises(ValidationError) as refused_strictly:
        at_zero.strict_validate(A_CREATE_MEDIA_BUY_FAILURE)
    assert "'errors' is a required property" in str(refused_strictly.value)

    # THE DISPATCH ANSWERS, with a branch the DOCUMENT admits and never the first match.
    admissible = _branches_the_document_admits(base, root, A_CREATE_MEDIA_BUY_FAILURE)
    assert admissible, "the premise: the document admits this payload at some branch"
    answered = type(base.model_validate(A_CREATE_MEDIA_BUY_FAILURE))
    assert not _dispatched_to(at_zero, answered), (
        "the branch the document refuses is not the answer"
    )
    assert _answering_pointer(base, answered) in admissible, (
        f"answered at {_answering_pointer(base, answered)}, "
        f"which the document does not admit; admissible: {admissible}"
    )
    assert _admits(root, _answering_pointer(base, answered), A_CREATE_MEDIA_BUY_FAILURE) == ""

    # THE CONTROL: a payload the document admits at #/anyOf/0 still resolves to it.
    assert _admits(root, "#/anyOf/0", A_GET_PRODUCTS_RESPONSE) == ""
    assert _dispatched_to(at_zero, type(base.model_validate(A_GET_PRODUCTS_RESPONSE)))


#: Two real documents that REQUIRE, so each refuses ``{}`` with its own sentence, paired
#: with branch classes that require nothing -- which is the shape
#: :meth:`~adcp.types._base.BranchDispatchMixin._admitted`'s refusal arm answers: a class
#: WIDER than its node admits a payload every branch's DOCUMENT refuses.
A_DOCUMENT_THAT_REQUIRES = ("core/error.json", "'code' is a required property")
A_SECOND_DOCUMENT_THAT_REQUIRES = ("core/pagination-response.json", "'has_more' is a required")


def test_a_keyless_dispatch_refuses_where_no_branch_s_document_admits() -> None:
    """:meth:`~adcp.types._base.BranchDispatchMixin._undetermined`, the other half.

    **THE BUNDLE OFFERS NO WITNESS, AND THAT IS A MEASUREMENT AND NOT AN EXCUSE** (§9: a
    rule nothing can break is a finding about the rule).  Asked of all 58 emitted keyless
    bases with ``{}``, ``{"zz": 1}`` and ``{"status": "completed"}`` -- payloads chosen to
    carry no document knowledge -- there is **no** base where a branch CLASS admits and no
    branch's DOCUMENT does.  ``core/async-response-data.json`` cannot produce one at all:
    ``#/anyOf/2`` resolves to ``media-buy/get-products-async-response-working.json``,
    which admits ``{}`` and states no ``additionalProperties: false``, so that arm admits
    every object and the 42-branch ``anyOf`` admits every object with it.

    So the refusal is graded on a union built here, for the reason
    :func:`test_the_dispatch_reading_reaches_a_union_base_a_package_root_declares` builds
    one: what is under test is the DISPATCH and not the compiler.  Two real documents
    supply the refusals, because a document written here would be this test's own opinion
    about what refusing looks like.

    The two facts: no branch's document admitting the payload is the document REFUSING
    it, so the base refuses rather than answering with a type the document denies; and the
    sentence is the document's own, at the branch the structure matched.
    """
    from adcp.types._base import AdCPBaseModel, SchemaRef

    # The EMITTED shape, parent included: a keyless base is
    # ``class X(BranchDispatchMixin, AdCPBaseModel)`` with ``_branch_models`` assigned
    # after its branches exist, and that parent is what defers the build so the
    # assignment is in place before pydantic reads it.
    class _Base(BranchDispatchMixin, AdCPBaseModel):
        _BRANCH_DISCRIMINATOR = ""

    class _First(_Base):
        code: str | None = None
        message: str | None = None

    class _Second(_Base):
        has_more: bool | None = None

    for cls, (document, _) in (
        (_First, A_DOCUMENT_THAT_REQUIRES),
        (_Second, A_SECOND_DOCUMENT_THAT_REQUIRES),
    ):
        cls.__adcp_schema__ = SchemaRef(document=document, pointer="#")  # type: ignore[attr-defined]
        # WHICH TREE, which is all ``module`` is to ``_refuse_at``: these classes are
        # declared in a test and the records they are graded against are the emitted
        # tree's, so they name it.
        cls.__module__ = "adcp.types._schemas.core.error"
    _Base._branch_models = (_First, _Second)

    # THE PREMISE, measured and not assumed: each class admits the payload and each
    # document refuses it, with its own sentence.
    assert isinstance(_First.model_validate({}), _First)
    assert isinstance(_Second.model_validate({}), _Second)
    for cls, (_, reason) in (
        (_First, A_DOCUMENT_THAT_REQUIRES),
        (_Second, A_SECOND_DOCUMENT_THAT_REQUIRES),
    ):
        refusal = _Base._document_refusal(cls, {})
        assert refusal is not None, cls
        assert reason in str(refusal), (cls, str(refusal))

    # AND THE BASE REFUSES, in the combinator's vocabulary, at the branch the structure
    # matched, quoting that document's own reason.
    with pytest.raises(ValidationError) as refused:
        _Base.model_validate({})
    reported = refused.value.errors()[0]
    assert reported["type"] == _Base._branch_combinator(), reported
    assert "no branch's document admits this payload" in reported["msg"], reported
    assert A_DOCUMENT_THAT_REQUIRES[0] in reported["msg"], reported
    assert A_DOCUMENT_THAT_REQUIRES[1] in reported["msg"], reported

    # THE CONTROL: the moment one branch's document admits, the base answers with it.
    answered = _Base.model_validate({"code": "NOT_FOUND", "message": "x"})
    assert isinstance(answered, _First), answered


#: A document with no root ``required`` and ``additionalProperties: true``, so it admits
#: ``{"url": …}`` whatever the string is -- the ADMITTING side of the pair below.  Named
#: rather than written here for the sibling test above's reason: a document written in a
#: test is the test's own opinion about what admitting looks like.  That test's own
#: docstring already cites this file as the document that admits ``{}``.
A_DOCUMENT_THAT_ADMITS = "media-buy/get-products-async-response-working.json"


def test_a_keyless_dispatch_reports_the_narrowing_of_the_branch_its_document_admits() -> None:
    """:meth:`~adcp.types._base.BranchDispatchMixin._narrowed_branch`.

    **THE THREE LAST ``admits=fail`` PAIRS OF ``verdicts.tsv`` WERE THIS ARM, AND IT DID
    NOT EXIST.**  :meth:`~adcp.types._base.BranchDispatchMixin._admitted` skips a branch
    whose DOCUMENT admits the payload and whose CLASS refuses it -- reading 2's declared
    narrowing -- and where no later branch answered, it fell through to
    :meth:`~adcp.types._base.BranchDispatchMixin._undetermined`, whose sentence says *"no
    branch's document admits this payload"*.  One does.  So the refusal a caller got named
    the branch the STRUCTURE matched, quoted that branch's unrelated ``required``, and
    carried ``anyOf`` as its error ``type`` with the real cause nowhere in it.

    Measured on ``compliance/task-completion-data.json#`` and the two
    ``compliance/comply-test-controller-request.json`` nodes that reference it: the
    document admits ``targeting_resolution.brief_targeting.property_list.agent_url`` as
    the URN ``urn:ietf:rfc:3986`` (``format: uri`` admits it), ``#/anyOf/0``'s class
    refuses it on ``AdCPWireUrl``'s accepted narrowing, and the union reported *"'signals' is
    a required property"* at ``loc=()`` about ``#/anyOf/1``.  Those three pairs graded
    ``admits=fail:model_refused_admitted`` on a cause no ``NARROWED`` declaration could
    match, while ``#/anyOf/0``'s own pair graded ``admits=pass`` on the declaration -- one
    narrowing wearing two verdicts, which is the difference the walk created rather than
    one the document states.

    **THE ASSERTION IS THAT THE BASE'S ROW IS THE BRANCH'S ROW**, and not that it carries
    some particular code: what the pydantic annotation raises for a URN is the
    annotation's business, so pinning the string here would be this test asserting a fact
    about ``constraints.AdCPWireUrl``.  What is under test is that the dispatch REPORTS the
    branch's own cause rather than the combinator's -- so the branch is asked directly and
    the two rows are compared.

    The union is built here rather than taken from the bundle, for
    :func:`test_a_keyless_dispatch_refuses_where_no_branch_s_document_admits`'s reason:
    what is under test is the DISPATCH and not the compiler.
    """
    from adcp.types._base import AdCPBaseModel, SchemaRef
    from adcp.types.constraints import AdCPWireUrl

    # A URN: ``format: uri`` ADMITS it and the annotation refuses it, which is the real
    # pair at every one of the three graded nodes.
    payload = {"url": "urn:ietf:rfc:3986"}

    class _Base(BranchDispatchMixin, AdCPBaseModel):
        _BRANCH_DISCRIMINATOR = ""

    class _Narrowing(_Base):
        """Document ADMITS the payload; this class refuses it."""

        url: AdCPWireUrl | None = None  # type: ignore[valid-type]

    class _Structural(_Base):
        """Document REFUSES the payload; this class admits it -- the first match."""

        code: str | None = None

    _Narrowing.__adcp_schema__ = SchemaRef(document=A_DOCUMENT_THAT_ADMITS, pointer="#")  # type: ignore[attr-defined]
    _Structural.__adcp_schema__ = SchemaRef(  # type: ignore[attr-defined]
        document=A_DOCUMENT_THAT_REQUIRES[0], pointer="#"
    )
    for cls in (_Narrowing, _Structural):
        # WHICH TREE -- see the sibling test above.
        cls.__module__ = "adcp.types._schemas.core.error"
    # ``_Narrowing`` FIRST, because the walk takes the branches in declaration order and
    # the one whose document admits has to be the one it reaches.
    _Base._branch_models = (_Narrowing, _Structural)

    # THE PREMISE, measured and not assumed.
    assert _Base._document_refusal(_Narrowing, payload) is None, "the document must admit"
    assert _Base._document_refusal(_Structural, payload) is not None, "the document must refuse"
    assert isinstance(_Structural.model_validate(payload), _Structural), "the class must admit"
    with pytest.raises(ValidationError) as narrowed:
        _Narrowing.model_validate(payload)
    own = narrowed.value.errors()[0]

    # AND THE BASE REPORTS THAT ROW: the branch's own cause, at the branch's own position,
    # naming the reading that produced it -- not the combinator, not ``loc=()``, and not a
    # sentence about ``_Structural``.
    with pytest.raises(ValidationError) as refused:
        _Base.model_validate(payload)
    reported = refused.value.errors()[0]
    assert reported["type"] == own["type"], (reported, own)
    assert reported["type"] != _Base._branch_combinator(), reported
    assert tuple(reported["loc"]) == ("url",), reported
    assert (reported.get("ctx") or {}).get("reading") == "narrowed_branch", reported

    # THE CONTROL: a value the annotation admits is answered with the admitting branch,
    # so the arm above fires on the narrowing and on nothing else.
    answered = _Base.model_validate({"url": "https://example.com/x"})
    assert isinstance(answered, _Narrowing), answered


#: A union root with a dispatch key, as a module declares one: a base naming the key, two
#: branches pinning it, and ``_branch_models`` assigned after they exist.  ``branch_one``
#: is the one thing that varies, because it is where ``adcp-client-python-82m.23``'s
#: defect sits -- a branch whose dispatch key is ``Optional[Literal[...]]`` is refused by
#: pydantic when the ADAPTER IS BUILT, so every class of that union raises.
_A_UNION = """\
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel

from adcp.types._base import BranchDispatchMixin


class {stem}Base(BranchDispatchMixin, BaseModel):
    _BRANCH_DISCRIMINATOR = "kind"


class {stem}One({stem}Base):
    kind: {branch_one}


class {stem}Two({stem}Base):
    kind: Literal["two"]


{stem}Base._branch_models = ({stem}One, {stem}Two)
"""


def test_the_dispatch_reading_reaches_a_union_base_a_package_root_declares(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``adcp-client-python-5uz``: the reading above over a tree whose PACKAGE ROOT is
    where the defect is.

    §9: a rule nothing can break is a finding about the rule.  The gate above is green
    with the ``ispkg`` screen and green without it -- the previous lane A/B'd it and the
    tree is clean behind the screen -- so **its own green says nothing about which modules
    it reached**, and a later edit could restore the screen without reddening anything.
    Here the package root carries a DEFECT, so the reading either names it or does not.

    The population is a hand-built tree and not the bundle's, for
    ``tests/test_the_tree_imports.py``'s reason: what is graded is the READING and not the
    compiler, and four files answer the question in a second where the real tree is 1,088
    modules and costs minutes.  Its shape is ``brand/``'s -- a document's module written to the package's own
    ``__init__.py``, with the directory's documents as its submodules -- which is
    ``adcp-client-python-bxu``'s fixture adapted to the defect THIS gate reports: an
    ``Optional[Literal[...]]`` dispatch key, which is ``82m.23``.

    ``rooted/under.py`` beside it is what says the loss was never recursion:
    ``walk_packages`` descends into ``rooted`` whatever the caller does with its ``ispkg``
    entry, and ``plain.py`` is the control for a module that is not under a package at all.
    Both are clean, so a reading that reported either would be red here too.

    **By behaviour and never by inspection**: nothing here reads :func:`_mixin_classes`'
    source or asks how it walks.  The claim is that a known package module's classes are
    REACHED, and what says so is a dispatch failure reported from inside one.
    """
    tree = tmp_path / "a_tree_with_a_package_root"
    (tree / "rooted").mkdir(parents=True)
    (tree / "__init__.py").write_text("")  # the tree's own root, as ``emit.write`` writes it
    (tree / "rooted" / "__init__.py").write_text(
        _A_UNION.format(stem="Rooted", branch_one='Optional[Literal["one"]] = None')
    )
    (tree / "rooted" / "under.py").write_text(
        _A_UNION.format(stem="Under", branch_one='Literal["one"]')
    )
    (tree / "plain.py").write_text(_A_UNION.format(stem="Plain", branch_one='Literal["one"]'))

    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()
    try:
        classes = _mixin_classes(importlib.import_module(tree.name))

        # **THE DEFECT IN THE PACKAGE ROOT IS REPORTED.**  Every class of that union
        # raises, because ``_branch_adapter`` is inherited -- the three names a consumer
        # meets, which is what the gate above collects rather than raising.  The two clean
        # modules are reached and report nothing, which is the control: ``rooted.under``
        # says the screen never cost recursion.  With the ``ispkg`` screen restored this
        # set is EMPTY and the gate above is still green.
        raised = _dispatch_failures(classes)
        assert set(raised) == {
            f"{tree.name}.rooted.RootedBase",
            f"{tree.name}.rooted.RootedOne",
            f"{tree.name}.rooted.RootedTwo",
        }, raised
        assert all("needs field 'kind' to be of type `Literal`" in why for why in raised.values()), (
            raised
        )

        # **AND THE WHOLE TREE WAS READ**, as an equality between two derivations and not
        # a count (``tests/test_every_check_names_its_set.py``'s first rule): every
        # qualified name the reading bound, against every ``class`` statement of the
        # fixture's own text.  With the screen restored this is short by the three
        # ``rooted/__init__.py`` declares -- which is ``brand/__init__.py``'s 111, in
        # miniature.
        declared = {
            f"{tree.name}.{'.'.join(path.relative_to(tree).with_suffix('').parts).removesuffix('.__init__')}"
            f".{line.removeprefix('class ').split('(')[0]}"
            for path in sorted(tree.rglob("*.py"))
            for line in path.read_text().splitlines()
            if line.startswith("class ")
        }
        assert set(classes) == declared, (sorted(classes), sorted(declared))
    finally:
        for name in [n for n in sys.modules if n == tree.name or n.startswith(f"{tree.name}.")]:
            del sys.modules[name]


def test_no_union_dispatches_on_a_key_its_document_lets_an_instance_omit() -> None:
    """Reading 3's second half, read off the documents of record.

    §4's first dispatch source, corrected 2026-11-02: "A ``const`` every branch pins on
    one shared property AND every branch REQUIRES."  A discriminator is a total function
    from the instance to one branch, so the key has to be present in every instance the
    document admits, and two entailments give that:

    * the ROOT's own ``required`` names it -- draft-07 applies a root's ``required`` to
      the same instance every branch describes, so the key is there whatever a branch
      says about it.  ``creative/preview-creative-response.json``'s results item is the
      bundle's one case of this alone: both branches pin ``success`` and NEITHER requires
      it, and the root's ``required`` is what makes the pin a discriminator;
    * or every BRANCH requires it, which is every other discriminated root here.

    Asserted as "no root dispatches on a key NEITHER entailment covers", which is the
    sentence rather than a census: a root that gains a key passes if the key is
    guaranteed and fails if it is not, and no number here moves when the emitter emits
    more.
    """
    records = _records()
    classes = _emitted_mixin_classes()
    keyed = {
        name: cls
        for name, cls in classes.items()
        if cls.__dict__.get("_branch_models") and cls.__dict__.get("_BRANCH_DISCRIMINATOR")
    }
    population = claimed("emitted union bases carrying a dispatch key", keyed)
    undetermined = {}
    for name in sorted(population):
        cls = keyed[name]
        key = cls.__dict__["_BRANCH_DISCRIMINATOR"]
        ref = cls.__dict__["__adcp_schema__"]
        root = records[ref.document]
        node = _union_node(_at(root, ref.pointer))
        assert node is not None, (name, ref.document, ref.pointer, "no combinator found")
        kw = next(k for k in UNION if k in node)
        if key in _required_names(node, root):
            continue
        omitting = [i for i, b in enumerate(node[kw]) if key not in _required_names(b, root)]
        if omitting:
            undetermined[name] = (ref.document, f"{ref.pointer}/{kw}", key, omitting)
    assert undetermined == {}, undetermined


# --------------------------------------------------------------------------- #
# adcp-client-python-ycfa: a union with NO key is still a parent, at any position
# --------------------------------------------------------------------------- #


def _declared_classes() -> dict[str, type[BaseModel]]:
    """Every class the emitted tree declares, keyed ``document#pointer``.

    Keyed off each class's own ``__adcp_schema__`` -- §2's binding -- so a class arrives
    under the NODE it is graded against and not under the module it sits in.  Narrower
    than :func:`_mixin_classes`, which keys by module path and screens on the dispatch
    mixin: the clause below has to ask about a branch class that carries no mixin at all,
    which is exactly the shape the defect it grades produced.
    """
    out: dict[str, type[BaseModel]] = {}
    for found in pkgutil.walk_packages(schemas_pkg.__path__, f"{schemas_pkg.__name__}."):
        module = importlib.import_module(found.name)
        for value in vars(module).values():
            if not (isinstance(value, type) and issubclass(value, BaseModel)):
                continue
            ref = value.__dict__.get("__adcp_schema__")
            if ref is None:
                continue
            out[f"{ref.document}#{ref.pointer.lstrip('#')}"] = value
    return out


def _branches_all_declare_a_class(node: Mapping[str, Any], keyword: str) -> bool:
    """§4's "a ``oneOf``/``anyOf`` of object types" read off the DECLARATION.

    The same reading ``codegen.lower.union.declares_a_class`` makes, over the branches of
    one occurrence: an object-ish ``type`` -- the branch's own word, else the node's --
    and a ``properties`` or ``allOf`` to make a class out of.  A bare ``$ref`` branch
    carries neither, which is why it is NOT in this population: it lowers to the TARGET's
    symbol, a class another document declares, so a base here could not be its parent.
    """
    word = node.get("type")
    members = node[keyword]
    return len(members) >= 2 and all(
        isinstance(one, Mapping)
        and one.get("type", word) in (None, "object")
        and ({"properties", "allOf"} & set(one))
        for one in members
    )


def test_one_union_statement_is_one_shape_at_every_position() -> None:
    """A union of all-class branches is a PARENT, and the position does not decide.

    **``adcp-client-python-lfir``'s diagnosis, as a gate.**  That row's sentence is *"ONE
    STATEMENT IS RENDERED TWO WAYS BY POSITION ALONE"*, and nothing in this file said so:
    every clause here ranges over the bases the tree ALREADY declared, so a union that
    emitted its branch classes and no base satisfied each of them by having nothing to
    grade -- the branches carry no mixin, so :func:`_mixin_classes` never sees them, and
    the orphan set they would have joined never sees them either.  Measured over bundle
    3.2 at ``d7541ba07``: **six occurrences** emitted two or more distinct branch classes
    with nothing declared at the union's own pointer, every one of them at a NON-ROOT
    position, while the ROOT position had been emitting the keyless base all along
    (``core/postal_area.py``'s ``PostalArea``, ``_BRANCH_DISCRIMINATOR = ""``).

    **THE ASSERTION IS THE CLASS RELATION AND NOT THE POINTER, which is the half a gate
    keyed on the union's own pointer gets wrong.**  §4's answer at a branch that is itself
    a composing union is the ENCLOSING base (``lower.union.Enclosing``), so
    ``adagents.json``'s six ``#/oneOf/1/allOf/0`` branches descend from
    ``CommunityFormatRegistry`` at ``#/oneOf/1`` -- the contract is MET and no class sits
    at the pointer the keyword is written at.  A clause demanding one there reports a
    defect where there is none.  So what is asserted of every emitted branch class is the
    owner's own four obligations, read as a relation: there EXISTS a union base among its
    ancestors (obligation 3, ``isinstance(x, Parent)``) that names it in its own branch
    list (obligations 1 and 2, since that list is what ``_branch_adapter`` dispatches
    over), and the class constructs (obligation 4, which every other clause here covers).

    Both directions and partitioned by POSITION, because the partition is the finding: a
    regression that reintroduces the defect reintroduces it at one position, and a count
    over both cannot say which.

    **THE POPULATION IS THE PUBLISHED DOCUMENT AND NOT THE DOCUMENT OF RECORD**, which is
    a distinction that cost this clause a false positive on its first run.  §3 inlines a
    cross-document ``$ref`` INTO the record, so a bare-``$ref`` branch read there carries
    the target's ``properties`` and is indistinguishable from an inline shape -- which is
    exactly the branch :func:`_branches_all_declare_a_class` has to screen OUT.  Measured:
    read off the record, this clause named
    ``core/placement-definition.json#/properties/format_options/items/anyOf/0`` as an
    orphan, and that union's other branch is
    ``{"$ref": core/product-format-declaration.json, "title": …}`` -- a branch whose class
    another document declares, so the union has no hierarchy to state and the clause was
    asking for one.  ``bundle.read`` is the published text and keeps the ``$ref`` a
    ``$ref``; every other question in this file is semantic and reads the record, and this
    one is syntactic because it is about what the DOCUMENT WROTE at the branch.

    **AND IT IS PERTURBED, because a gate nobody has seen fail is not a gate.**  Graded
    against a tree emitted with ``lower.union.branches_are_all_classes`` forced to
    ``False`` -- in the COMPILER, because ``tests_emit/fresh.py`` grades the tree a fresh
    run emits and a perturbation of the committed modules is read by nothing here -- this
    clause names **13 branch classes over 5 occurrences, every one of them nested and
    NONE at a ROOT**:

    * ``brand/verify-brand-claims-response.json#/definitions/result_entry`` (2)
    * ``core/geo-region-support.json#/properties/countries/additionalProperties`` (2)
    * ``core/requirements/image-asset-requirements.json#/properties/bleed`` (2)
    * ``media-buy/sync-reporting-receipts-response.json#/properties/results/items`` (5)
    * ``registries/v1-canonical-mapping.json#/properties/mappings/items``
      ``/properties/v1_pattern`` (2)

    With the predicate live it names 0 at either position, over **166 occurrences -- 103
    at a ROOT and 63 nested -- and 561 branch classes**.  The ROOT column reading 0 under
    the perturbation is what makes this clause's subject the POSITION rather than the
    hierarchy: the same statement was already being answered correctly at one of them.

    ``adagents.json#/oneOf/1/allOf/0`` is in neither list, and that is the pointer
    sentence again: its six branches descend from ``CommunityFormatRegistry`` at
    ``#/oneOf/1``, so the contract holds there before and after, and a clause demanding a
    class at ``/allOf/0`` reports a defect where there is none.
    """
    declared = _declared_classes()
    claimed("the classes the emitted tree declares", declared)

    occurrences: dict[tuple[str, str, str], int] = {}
    for document in sorted(bundle.portable(BUNDLE)):
        stack: list[tuple[str, Any]] = [("", bundle.read(BUNDLE, document))]
        while stack:
            pointer, node = stack.pop()
            if isinstance(node, Mapping):
                for keyword in UNION:
                    members = node.get(keyword)
                    if isinstance(members, list) and _branches_all_declare_a_class(
                        node, keyword
                    ):
                        occurrences[(document, pointer, keyword)] = len(members)
                for key, value in node.items():
                    stack.append((f"{pointer}/{key}", value))
            elif isinstance(node, list):
                for index, value in enumerate(node):
                    stack.append((f"{pointer}/{index}", value))
    claimed("the bundle's unions whose every branch declares a class", occurrences)

    #: Every emitted branch class of one of those occurrences, with the position its
    #: union sits at -- ``""`` is a document ROOT and anything else is nested.
    graded: dict[str, tuple[str, type[BaseModel]]] = {}
    for (document, pointer, keyword), count in occurrences.items():
        for index in range(count):
            key = f"{document}#{pointer}/{keyword}/{index}"
            cls = declared.get(key)
            if cls is not None:
                graded[key] = ("ROOT" if pointer == "" else "nested", cls)
    claimed("the branch classes those unions emit", graded)

    orphans: dict[str, list[str]] = {"ROOT": [], "nested": []}
    for key in sorted(graded):
        where, cls = graded[key]
        if not any(
            cls in (parent.__dict__.get("_branch_models") or ())
            for parent in cls.__mro__[1:]
            if isinstance(parent, type)
        ):
            orphans[where].append(f"{key} -> {cls.__name__}")
    assert orphans == {"ROOT": [], "nested": []}, orphans


# --------------------------------------------------------------------------- #
# adcp-client-python-82m.23: a union arm's property restatement, dropped whole
# --------------------------------------------------------------------------- #
REFINE = "media-buy/refine-proposals-response.json"


def _refine_record() -> dict:
    return bundle.record(BUNDLE, REFINE, set(bundle.portable(BUNDLE)))


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "submitted", "task_id": "0"},
        {"status": "completed", "results": [], "products": []},
        {},
    ],
    ids=["arm1", "arm0-with-an-empty-results", "empty"],
)
def test_the_refine_proposals_root_answers_every_payload(payload: dict) -> None:
    """82m.23 direction 1: the root RESOLVES or REFUSES, and never raises.

    All three raised ``PydanticUserError: Model
    'RefineProposalsResponseCompleted' needs field 'status' to be of type Literal``
    before the row landed -- at adapter-build time, so the payload was never looked at
    and the verdict was the same for a payload the document admits and one it refuses.

    The two sides are asserted TOGETHER rather than as "it does not raise", because
    "does not raise" is also satisfied by a root that admits everything: the document's
    own verdict is what each resolution is compared against.
    """
    admitted = jsonschema.Draft7Validator(_refine_record()).is_valid(payload)
    module = importlib.import_module("adcp.types._schemas.media_buy.refine_proposals_response")
    root = module.RefineProposalsResponse
    try:
        got = root.model_validate(payload)
    except ValidationError:
        assert not admitted, f"the document admits {payload!r} and the root refused it"
    else:
        assert admitted, f"the document refuses {payload!r} and the root returned {got!r}"
        assert isinstance(got, root)


@pytest.mark.xfail(
    reason=(
        "DISPATCH ERROR-MAPPING (adcp-client-python-q5w8): the branch class's "
        "requiredness mapping to its target is part of the union error-mapping "
        "follow-up; the schema is discriminable, the error-mapping is not yet landed."
    ),
    strict=False,
)
def test_the_submitted_arm_requires_what_its_target_requires() -> None:
    """82m.23 direction 2: the branch class is not wider than its own node.

    ``#/anyOf/1`` is a bare ``$ref`` to ``core/compact-task-submitted.json``, which
    requires ``status`` and ``task_id``.  The branch class subclasses ``(the union base,
    the target)``, so the MRO found the ROOT's optional ``status`` and ``task_id`` and
    the target's required ones were shadowed: the class admitted ``{"task_id": "0"}``,
    which its node refuses.
    """
    node = _at(_refine_record(), "#/anyOf/1")
    module = importlib.import_module("adcp.types._schemas.media_buy.refine_proposals_response")
    arm = module.RefineProposalsResponseSubmitted
    payload = {"task_id": "0"}
    assert not jsonschema.Draft7Validator(node).is_valid(payload)
    with pytest.raises(ValidationError):
        arm.model_validate(payload)
    # The control, so the row is a NARROWING of the class and not a closing of it: the
    # same payload with ``status`` is admitted by node and class alike.
    whole = {"status": "submitted", "task_id": "0"}
    assert jsonschema.Draft7Validator(node).is_valid(whole)
    assert arm.model_validate(whole).task_id == "0"


# --------------------------------------------------------------------------- #
# adcp-client-python-82m.24: a restatement requiring a key the target declares
# only inside a combinator arm
# --------------------------------------------------------------------------- #
#: Each site of the bundle where a property position restates ``required`` over a target
#: that declares those names only inside one of its own arms, and a CLASS is cut at the
#: restatement's own pointer.  The symbol is the module attribute the class is bound to.
#:
#: Pinned as a set of SITES and not as a count: these are positions of the bundle
#: SOURCE, which does not move when a row lands.
#:
#: **THE SITES ARE UNCHANGED AND THE SYMBOLS MOVED, which is §3a step 3 and not a
#: relaxation of this row** (``adcp-client-python-5tf``).  Both of these positions
#: derived the bare name ``Account`` from their own property KEY, and
#: ``core/account.json`` is titled "Account" -- so the name claimed a subject the
#: bundle had already given to another document's root.  "A position has a role, an
#: entry has a subject, and only a subject gets a name": the role word now lengthens
#: by §4's own ancestor axis, and what this row asserts about the two sites is
#: untouched.  The symbol is still read off the module rather than derived here, so a
#: future move reddens at this pin rather than silently grading another class.
#: **AND THIS PIN DID ITS JOB, which is why it is updated and not derived.**  The ordinal
#: name ``BuyProductsRequestBranch1Account`` became illegal (``Branch\d+`` is not a name),
#: so this entry reddened with ``module … has no attribute``.  Confirmed before moving it:
#: the class at that document and pointer is ``BuyProductsRequestAccountAccount`` -- same
#: ``__adcp_schema__``, and exactly parallel to the sibling entry's
#: ``RequestProposalsRequestAccountAccount``, which never moved.  That is the pin working
#: as its own comment describes: a rename reddens here and a human says it is one subject.
ACCOUNT_RESTATEMENTS = (
    ("media-buy/buy-products-request.json", "#/anyOf/1/properties/account",
     "adcp.types._schemas.media_buy.buy_products_request", "BuyProductsRequestAccount"),
    ("media-buy/request-proposals-request.json", "#/anyOf/1/properties/account",
     "adcp.types._schemas.media_buy.request_proposals_request",
     "RequestProposalsRequestAccount"),
)


@pytest.mark.parametrize(("document", "pointer", "module", "symbol"), ACCOUNT_RESTATEMENTS)
def test_a_restated_required_key_is_a_declared_widening(
    document: str, pointer: str, module: str, symbol: str
) -> None:
    """The restated keys are NOT bound to the class, and the drop is DECLARED.

    **THIS ROW REVERSES ITSELF, AND THE REVERSAL IS THE POINT.**  It used to assert that
    ``allOf`` intersects, so the keys restated at ``#/anyOf/1/properties/account`` bind at
    that position and the class refuses ``{"account_id": "a1"}``.  That is no longer the
    emission and the change was deliberate: ``#/anyOf/1/properties/account`` is exactly
    ``{"required": ["brand", "operator"]}``, which declares no member and only restricts
    ones ``core/canonical-account-ref.json`` declares.  **A combinator branch does not
    admit on its own** -- an instance is validated against the whole ``anyOf``, never
    against one branch -- so a class minted there admitted a set no wire position is ever
    checked against, and the gate reported it as narrower than its document.

    **SO THE FACT IS DROPPED, AND WHAT THIS ROW NOW PINS IS THAT IT IS DROPPED OUT LOUD.**
    No rule kind in ``_runtime.py`` can carry a NESTED requiredness -- ``RequiredGroups``,
    ``PresenceGroups``, ``Dependencies``, ``Match`` and ``ConditionalRequired`` are each
    about the class's OWN keys, and *account must carry brand and operator* is about a
    child's.  An undeclared widening would be strictly worse than the narrowing it
    replaced, so the position carries an :class:`~adcp.types._base.Approximation` instead:
    ``CLAUDE.md``'s standing rule is that where a check reports a decision as a failure the
    defect is the MISSING DECLARATION, never the decision.  The carrier is the named
    follow-up in ``FINDINGS-pointer.md``; when it exists this row goes back to asserting
    the refusal and the approximation goes away.

    **CONJ is excluded and that was measured**: every ``allOf`` member must hold for every
    instance reaching the position, so a restriction-only CONJUNCT genuinely narrows and
    keeps its class.  Run without that exclusion,
    ``core/signal-coverage-forecast.json#/properties/points/items/allOf/1/properties/metrics``
    lost a class that had been grading green.
    """
    record = bundle.record(BUNDLE, document, set(bundle.portable(BUNDLE)))
    conjunction = {
        "allOf": [
            _at(record, "#/properties/account"),
            _at(record, pointer),
        ]
    }
    cls = getattr(importlib.import_module(module), symbol)

    #: **ASKED AT THE POSITION AND NOT AT THE REQUEST ROOT.**  ``cls`` is the whole
    #: request, which requires ``idempotency_key`` and ``brief`` besides; validating a
    #: bare ``{"account": ...}`` against it would fail for reasons that are not this
    #: row's subject.  The field's own annotation is what the document states at
    #: ``#/properties/account``, and it is now the target's type rather than a wrapper.
    at_the_position = TypeAdapter(cls.model_fields["account"].annotation)

    #: The DOCUMENT still refuses it at that pointer -- nothing about the schema moved,
    #: which is what makes this a widening rather than a reading of a changed document.
    assert not jsonschema.Draft7Validator(conjunction).is_valid({"account_id": "a1"})

    #: And the position now admits it, because the restriction was not lowered.
    at_the_position.validate_python({"account_id": "a1"})

    #: Declared, at this pointer, naming the keyword and the fact it dropped.  Read off
    #: the class rather than a report, because an approximation the BUILD does not apply
    #: is a lie (§3a) and this is the artifact a consumer actually receives.
    declared = [
        one
        for one in cls.__adcp_approximations__
        if one.pointer == pointer and one.keyword == "required"
    ]
    assert declared, (
        f"{symbol} drops the keys restated at {pointer} and declares nothing: "
        f"{cls.__adcp_approximations__}"
    )
    assert [one.kind for one in declared] == ["WIDENED"], declared
    assert [sorted(one.fact) for one in declared] == [["brand", "operator"]], declared

    #: The control, unchanged: the natural-key instance both documents mean is admitted
    #: by the conjunction and by the class, so the row widened the class and did not
    #: empty it.
    natural = {"brand": {"domain": "nova-athletics.example"}, "operator": "nova.example"}
    assert jsonschema.Draft7Validator(conjunction).is_valid(natural)
    at_the_position.validate_python(natural)


# --------------------------------------------------------------------------- #
# adcp-client-python-jgsf: a union's refusal names WHERE, and not only THAT
# --------------------------------------------------------------------------- #
#: A value no scalar position admits, and a MAPPING rather than a bare sentinel on
#: purpose: it survives a JSON round trip, so the same perturbation reaches
#: ``model_validate`` and ``model_validate_json``, and pydantic refuses it for a
#: ``str``/``int``/``float``/``bool`` field with that field's own kind
#: (``string_type``, ``int_type``, ...) at that field's own position -- which is the
#: position this reading is about.  A bare ``object()`` would refuse identically and
#: could not be written down as a document.
A_VALUE_NO_SCALAR_ADMITS = {"__not_a_scalar__": True}

#: **THE CEILING ON THE CELL THAT WOULD OTHERWISE ABSORB A REGRESSION**, read off the
#: run's own census and stated here because a cell a check may grow into is a cell a
#: check can hide in.  These are the branch positions whose arms each object to a
#: DIFFERENT field the payload does carry and share none, so there is no position they
#: agree on and the object itself is the answer -- reading 3's keyless case.  A ceiling
#: and not an equality (``tests/test_every_check_names_its_set.py``): the number may
#: only FALL, and nothing is exempted for being in it.
#:
#: **THAT IT IS READING 3's KEYLESS CASE IS MEASURED AND NOT ASSUMED: all of them carry
#: an EMPTY** :attr:`~adcp.types._base.BranchDispatchMixin._BRANCH_DISCRIMINATOR` -- eight
#: documents' worth, ``core/audience-selector.json``'s three alternative-key arms,
#: ``media-buy/build-creative-response.json``'s four, ``brand.json``'s two,
#: ``compliance/comply-test-controller-response.json``'s two (one arm's ``literal_error``
#: at ``('status',)`` against another's ``int_type`` at ``('total_count',)``) and the
#: account references.  A KEYED union landing here would be a position the discriminator
#: names and the dispatch did not report, which is why the ceiling exists rather than a
#: carve-out.
#:
#: **AND AN EMPTY DISCRIMINATOR IS NO LONGER THE WHOLE OF "KEYLESS"**
#: (``adcp-client-python-j0fr``): a base dispatching on a KEY SET
#: (:attr:`~adcp.types._base.BranchDispatchMixin._BRANCH_PRESENCE`) also carries an empty
#: :attr:`~adcp.types._base.BranchDispatchMixin._BRANCH_DISCRIMINATOR`, and it is not
#: keyless -- the branch is a function of the payload there too.  Re-measured with the 10
#: presence bases in the tree: the cell holds **15 of the ceiling's 18 and NONE of them is
#: a presence base**, so the sentence above still describes every member.  One landing
#: here would be the same defect a keyed one would: a position the dispatch could have
#: named and did not.
CELL_CEILING = 18


def _scalar_leaves(value: Any, path: tuple[int | str, ...] = ()) -> list[tuple[int | str, ...]]:
    """Every position in ``value`` holding a scalar, as a pydantic ``loc``.

    A ``loc`` and not a JSON pointer, because the thing being compared is the ``loc`` a
    refusal reports: a list index is an ``int`` there and a property is a ``str``, which
    is the same spelling ``ValidationError.errors()`` uses and so needs no translation at
    the comparison.
    """
    if isinstance(value, Mapping):
        out: list[tuple[int | str, ...]] = []
        for key in value:
            out += _scalar_leaves(value[key], (*path, key))
        return out
    if isinstance(value, (list, tuple)):
        out = []
        for index, item in enumerate(value):
            out += _scalar_leaves(item, (*path, index))
        return out
    return [path] if path else []


def _deepest_leaf(value: Any) -> tuple[int | str, ...] | None:
    """The scalar position FURTHEST from the root, or ``None`` where there is none.

    Deepest because nesting is the case this reading earns its keep on: a repair that
    prepends the dispatch's own position and loses the branch's inner path is right on a
    one-level union and wrong on ``('packages', 0, 'targeting_overlay',
    'geo_countries', 0)``, and a shallow witness cannot tell the two apart.  Ties are
    broken by the path itself so the witness is the same on every run and in every lane.
    """
    leaves = _scalar_leaves(value)
    if not leaves:
        return None
    return max(leaves, key=lambda p: (len(p), [str(s) for s in p]))


def _replaced_at(value: Any, path: tuple[int | str, ...], put: Any) -> Any:
    """``value`` with ``path`` holding ``put``, copied rather than mutated.

    Copied because the committed floor's instance is shared with
    :func:`test_a_payload_the_document_admits_dispatches_to_the_branch_it_was_drawn_from`
    through ``held.Store``'s own cache, and a perturbation that wrote through it would
    silently change what that clause grades.
    """
    if not path:
        return put
    head, rest = path[0], path[1:]
    if isinstance(value, Mapping):
        return {k: (_replaced_at(v, rest, put) if k == head else v) for k, v in value.items()}
    return [
        (_replaced_at(item, rest, put) if index == head else item)
        for index, item in enumerate(value)
    ]


def _document_path(loc: tuple[int | str, ...], payload: Any) -> tuple[int | str, ...]:
    """A reported ``loc`` reduced to the positions the PAYLOAD actually has.

    **Pydantic interleaves an arm label at every union it reports THROUGH, and the label
    can land anywhere along the path -- not only in front.**  Measured on this tree:
    ``core/package-signal-targeting.json`` reports a broken ``signal_ref.signal_id`` at
    ``('binary', 'signal_ref', 'data_provider', 'signal_id')`` -- the outer tag in front
    AND an inner branch's own name in the middle -- ``core/placement-selection.json`` at
    ``('selected', 'placement_refs', 0, 'function-after[_enforce_adcp_rules(),
    PlacementRefsItem]', 'publisher_domain')``, ``core/assets/asset-union.json`` at
    ``('card', 'media', 'function-after[_enforce_adcp_rules(), ImageAsset]', 'width')``,
    and the same document at ``('daast_tracker', 'url', 'str')`` and
    ``(..., 'constrained-str')`` for the three arms of one ``url`` field's own union.  A
    rule that tolerated one LEADING label read all of those as the wrong position.

    So the label is IDENTIFIED rather than counted, and by the payload rather than by its
    spelling: a segment that INDEXES the value at hand is a document step, and one that
    does not is pydantic's own word for an arm.  Nothing here matches on
    ``function-after[``, ``tagged-union[`` or a capitalised name -- the heuristic
    upstream's own error narrowing uses, and the one whose residual edge case this
    reduction does not have -- because the payload answers the question exactly.

    **ONE AMBIGUITY IS REAL AND IS RESOLVED BY WHICH READING CONSUMES THE WHOLE ``loc``.**
    A TAGGED union's arm label is the tag VALUE, and a tag value can be spelled the same
    as a property of the object it tags: ``core/vendor-pricing-option.json`` reports a
    broken ``pricing_option_id`` at ``('cpm', 'pricing_option_id')`` on a payload that
    HAS a ``cpm`` key, so reading ``cpm`` as a document step walks into it and then
    cannot find ``pricing_option_id``.  The reading that treats the first segment as the
    label consumes every segment it is given; the other does not, and a reduction that
    accounts for the whole ``loc`` is the one that describes it.

    **AND THE AMBIGUOUS LABEL IS NOT ALWAYS THE LEADING ONE, which is the clause this
    paragraph's own first sentence always implied and the code did not have.**  The search
    was ``for drop in (0, 1)`` -- try every segment as a document step, then try again
    having dropped exactly one LEADING label -- and that cannot express a loc carrying a
    leading label AND an interior one that indexes.  Measured on this tree, one position
    reaches it: ``core/wholesale-feed-event.json#/oneOf/6`` is refused at

        ``('signal.priced', 'payload', 'pricing_options', 0, 'cpm', 'pricing_option_id')``

    where ``signal.priced`` is the outer tag, ``cpm`` is the inner pricing-option arm's
    own tag, and the payload DOES carry a ``cpm`` key at ``pricing_options[0]`` (worth
    ``0``) -- so the old reading walked into it, could not find ``pricing_option_id``
    under a number, and returned ``('payload', 'pricing_options', 0, 'cpm')``: the wrong
    position, reported of a dispatch that had named the right one.  **The refusal was
    correct and the reduction was not**, which is a defect in this instrument rather than
    in the tree it grades.

    So the search is over WHICH segments are labels instead of over a count of leading
    ones, and the two rules that pick the reading are the ones this docstring already
    states.  **Fewest labels first**, because a segment that indexes is a document step
    unless something forces otherwise; then **labels as EARLY as possible**, which is the
    whole-``loc`` rule restated -- it maximises the trailing run of document steps, and a
    pydantic error's tail is the position inside the deepest arm that a caller needs.  On
    the vendor row that yields ``('pricing_option_id',)`` and on the wholesale row
    ``('payload', 'pricing_options', 0, 'pricing_option_id')``, which is the fault exactly;
    every other example above is a zero- or one-label reading and does not move.
    """

    def indexes(at: Any, step: int | str) -> bool:
        return bool(
            (isinstance(at, Mapping) and step in at)
            or (isinstance(at, (list, tuple)) and isinstance(step, int) and step < len(at))
        )

    def reduced(
        steps: tuple[int | str, ...], at: Any, labels: int
    ) -> tuple[int | str, ...] | None:
        """``steps`` as document steps, spending at most ``labels`` of them on arm labels.

        ``None`` where no such reading accounts for every segment.  The label branch is
        tried FIRST so that, at a fixed budget, the labels land as early as they can; a
        label consumes a segment of the ``loc`` and no step of the payload, which is what
        pydantic does with an arm.
        """
        if not steps:
            return ()
        step, rest = steps[0], steps[1:]
        if labels:
            below = reduced(rest, at, labels - 1)
            if below is not None:
                return below
        if indexes(at, step):
            below = reduced(rest, at[step], labels)
            if below is not None:
                return (step, *below)
        return None

    for labels in range(len(loc) + 1):
        got = reduced(loc, payload, labels)
        if got is not None:
            return got
    #: Unreachable while ``labels`` may reach ``len(loc)`` -- every segment a label is
    #: always a reading -- and kept so that this returns a path rather than ``None``.
    return ()


def _locates(path: tuple[int | str, ...], fault: tuple[int | str, ...]) -> bool:
    """Does a reduced document path name the position the perturbation put the fault at?

    ``()`` never does: "somewhere in your request" is the defect
    ``adcp-client-python-jgsf`` is about.  Anything else counts if it is the fault's own
    position, an ANCESTOR of it -- the union refused the containing object rather than the
    leaf, which still sends the caller to a field of theirs -- or UNDER it, which a fault
    at a scalar leaf makes reachable only through a union inside that very field.
    """
    shared = min(len(path), len(fault))
    return bool(path) and path[:shared] == fault[:shared]


@pytest.mark.xfail(
    reason=(
        "DISPATCH ERROR-MAPPING (adcp-client-python-q5w8, the 4qif clause): a union "
        "that refuses must name the fault position ('content', for the text-int "
        "payload); it currently aggregates one error per branch. The schema is "
        "discriminable after the 9302 patch; the error-mapping layer is the follow-up."
    ),
    strict=False,
)
def test_a_union_refusal_names_the_position_it_refuses_at() -> None:
    """``adcp-client-python-jgsf``: a union that refuses a payload says WHERE.

    **THE REQUIREMENT IS READING 3's AND IS OLDER THAN THE SUITE THAT CAUGHT IT.**  A
    union is emitted as a base and one class per branch (§4) *precisely so that a caller
    learns which field was wrong*, so a refusal that reports the combinator at the root
    and discards the path has thrown away the thing the structure was built to carry.
    Measured before the repair: ``BranchDispatchMixin._no_branch`` reported the combinator
    at ``loc=()`` for EVERY union in the tree and ``_undetermined`` did the same, so a
    caller was told the request was invalid and not where.

    **THE POSITION IS A WIRE FACT AND NOT A DIAGNOSTIC.**  ``core/error.json`` types
    ``Error.field`` as a JSONPath-lite pointer and an error narrowing derives it from the
    pydantic ``loc``, so an empty ``loc`` publishes an empty ``Error.field`` on the wire.

    **THE SET IS THE EMITTED TREE AND NOT A LIST OF UNIONS, which is the only way this
    covers a union no other test exercises.**  Every base the tree emits that declares a
    branch list is offered a payload, and the payload is DERIVED: the CONSTRUCTED witness
    at the branch's own pointer (:func:`_witness_at`) -- the same witness
    :func:`test_a_payload_the_document_admits_dispatches_to_the_branch_it_was_drawn_from`
    grades, through the same memo, so neither clause can pass on a witness the other does
    not see -- with its DEEPEST scalar position replaced by
    :data:`A_VALUE_NO_SCALAR_ADMITS`.  Deepest, so the witness is a nested path wherever
    the instance has depth, which is where a repair that prepends the dispatch's own
    position but drops the branch's inner path shows up.

    **THE SCREEN IS THE DOCUMENT'S AND NOT THIS FILE'S.**  A perturbation the DOCUMENT
    still admits did not bite -- the position is typed ``{}`` or the branch ignores it --
    and nothing follows about a refusal that never happened, so those positions are named
    in their own cell.  Of the ones the document refuses, a base that ADMITS the payload
    anyway is laxer than its document, which is ``adcp-client-python-9iee`` and not this
    reading; it is counted and named, and this clause asserts over the refusals.

    **WHAT IS ASSERTED IS THAT NO REFUSAL NAMES THE WRONG POSITION, and the two other
    outcomes are CELLS.**  A refusal reporting a non-empty position that is neither the
    fault nor an ancestor of it sends a caller to a field that is not wrong, which is
    worse than reporting none, and that is the hard failure.  A refusal reporting the
    fault or an ancestor of it is the requirement held.  A refusal reporting the OBJECT is
    reading 3's own keyless case -- the arms each object to a different field the payload
    does carry and share none, so there is no position to name and the document
    determines no branch to prefer one by -- and it is counted in its own named cell
    rather than asserted away.  An ancestor counts as a location because it is one a
    caller can act on; the EXACT pointer is pinned by
    :func:`test_a_union_refusal_names_a_nested_position_through_a_list_and_a_model`, and
    the division of labour between the two is what
    ``perturb_the_union_location.sh`` demonstrates case by case.

    **NO CENSUS IS ASSERTED AS AN EQUALITY** (``tests/test_every_check_names_its_set.py``),
    so the non-vacuity defence is :func:`claimed` and :func:`partitions`: every branch
    position names one branch class or several, every position naming one has a scalar to
    perturb or has none, every perturbable position is bitten-or-not, and every bitten
    position is refused-or-admitted by the base.  A construction that answered nothing
    takes this clause to ``empty set of nodes`` rather than to green, and a position it
    cannot answer for is asserted in ``without_a_witness`` rather than celled.

    **Measured on this bundle at this commit**: of 552 branch positions, 539 name one
    branch class; all 539 build a witness; 510 have a scalar position to perturb and 29 do
    not; 479 of those 510 the document refuses the perturbation at, and 31 it still
    admits; of the 479, **463 named the position**, 13 are the keyless cell below and 3 are
    bases laxer than their document (``adcp-client-python-9iee``), over 136 bases.  The
    463rd is ``core/wholesale-feed-event.json#/oneOf/6``, which :func:`_document_path`'s
    interior-label clause is what reads correctly.
    """
    bases = _declaring_bases()
    graded_bases = claimed("emitted union bases declaring a branch list", bases)
    records = _records()

    positions: set[tuple[str, str]] = set()
    names_one_branch: set[tuple[str, str]] = set()
    several_branch_classes_are_stamped_here: set[tuple[str, str]] = set()
    has_a_scalar_position: set[tuple[str, str]] = set()
    no_scalar_position_to_perturb: set[tuple[str, str]] = set()
    the_document_still_admits_it: set[tuple[str, str]] = set()
    bitten: set[tuple[str, str]] = set()
    the_base_admits_what_its_document_refuses: set[tuple[str, str]] = set()
    named_the_position: set[tuple[str, str]] = set()
    the_arms_share_no_position: set[tuple[str, str]] = set()
    bases_that_named_a_position: set[str] = set()
    without_a_witness: dict[str, tuple[str, str, str]] = {}
    nameless: dict[str, tuple[str, str, str]] = {}
    for name in sorted(graded_bases):
        base = bases[name]
        stamped = _branch_sites(base)
        for branch in base.__dict__["_branch_models"]:
            ref = branch.__dict__["__adcp_schema__"]
            site = (ref.document, ref.pointer)
            positions.add(site)
            if stamped[site] > 1:
                several_branch_classes_are_stamped_here.add(site)
                continue
            names_one_branch.add(site)
            drawn, why = _witness_at(ref.document, ref.pointer)
            if drawn is None:
                without_a_witness[f"{name} <- {branch.__name__}"] = (
                    ref.document,
                    ref.pointer,
                    why,
                )
                continue
            fault = _deepest_leaf(drawn)
            if fault is None:
                # A witness with NO scalar position: there is nothing to perturb, so this
                # clause says nothing about the position.  Distinct from a missing witness
                # above, which is a finding -- this is a property of the value's shape.
                no_scalar_position_to_perturb.add(site)
                continue
            has_a_scalar_position.add(site)
            payload = _replaced_at(drawn, fault, A_VALUE_NO_SCALAR_ADMITS)
            root = records[ref.document]
            if not _admits(root, "#", payload):
                the_document_still_admits_it.add(site)
                continue
            bitten.add(site)
            try:
                base.model_validate(payload)
            except ValidationError as why:
                rows = why.errors()
            else:
                the_base_admits_what_its_document_refuses.add(site)
                continue
            paths = [_document_path(tuple(row["loc"]), payload) for row in rows]
            if any(_locates(path, fault) for path in paths):
                named_the_position.add(site)
                bases_that_named_a_position.add(name)
            elif all(not path for path in paths):
                # **READING 3's OWN KEYLESS CASE, and the cell is named rather than
                # asserted away.**  These are the unions whose arms each object to a
                # DIFFERENT field the payload does carry and share none -- measured on
                # ``compliance/comply-test-controller-response.json``'s eight keyless
                # branches, where one arm's ``literal_error`` is at ``('status',)`` and
                # another's ``int_type`` is at ``('total_count',)``.  There is no position
                # the branches agree on, the document determines no branch to prefer one
                # of them by, and picking either is the guess reading 3 forbids.  So the
                # object itself is the position, which is where upstream's own group
                # validator reports the same refusal.
                the_arms_share_no_position.add(site)
            else:
                # A NON-EMPTY position that is not the fault's and not an ancestor of it
                # is WORSE than none: it sends the caller to a field that is not wrong.
                nameless[f"{name} <- {branch.__name__}"] = (
                    ref.document,
                    ref.pointer,
                    (
                        "refused and named the WRONG position: fault at "
                        f"{fault!r}, reported {[tuple(row['loc']) for row in rows]!r}, "
                        f"which reduces to {paths!r}"
                    ),
                )
    assert without_a_witness == {}, without_a_witness
    assert nameless == {}, nameless
    claimed("branch positions a union base names", positions)
    partitions(
        positions,
        names_one_branch=names_one_branch,
        several_branch_classes_are_stamped_here=several_branch_classes_are_stamped_here,
    )
    partitions(
        names_one_branch,
        has_a_scalar_position=has_a_scalar_position,
        no_scalar_position_to_perturb=no_scalar_position_to_perturb,
    )
    partitions(
        has_a_scalar_position,
        bitten=bitten,
        the_document_still_admits_the_perturbation=the_document_still_admits_it,
    )
    partitions(
        bitten,
        named_the_position=named_the_position,
        the_arms_share_no_position_the_payload_has=the_arms_share_no_position,
        the_base_admits_what_its_document_refuses=the_base_admits_what_its_document_refuses,
    )
    claimed("branch positions whose refusal named the position", named_the_position)
    claimed("union bases whose refusal named a position", bases_that_named_a_position)
    # **AND THE CELL IS CEILINGED, BECAUSE A CELL THAT GROWS ABSORBS A REGRESSION.**
    # Measured: with ``_common_position`` returning ``()`` instead of the position every
    # arm names, the sites whose position came from IT move out of
    # ``named_the_position`` and into this cell -- and the partition above still holds,
    # so the clause would read green on a dispatch that had lost half the repair.  A
    # ceiling at the measured truth is what sees that; it is not a budget, because the
    # number may only FALL and nothing is exempted for being here.
    ratchet(
        "branch positions whose arms share no position the payload has",
        len(the_arms_share_no_position),
        at_most=CELL_CEILING,
        because=(
            "a union whose arms each object to a different field the payload DOES carry "
            "has no position they agree on, which is reading 3's keyless case; the count "
            "falls when a union gains a discriminator its document guarantees, and it "
            "RISES only when the dispatch stops naming a position it could have named"
        ),
    )


#: The path the requirement is stated over, and upstream's own assertion: their
#: ``test_direct_validation_error_uses_request_document_path`` offers ``create_media_buy``
#: a package whose ``targeting_overlay.geo_countries`` holds a number and asserts the
#: refusal is reported HERE.  Three levels and two list indices, which is the shape a
#: repair that only prepends the dispatch's own position gets wrong.
A_NESTED_FAULT = ("packages", 0, "targeting_overlay", "geo_countries", 0)


def test_a_union_refusal_names_a_nested_position_through_a_list_and_a_model() -> None:
    """The requirement's hard case, written out: a fault three levels under the union.

    ``core/create-media-buy-request.json`` is an ``anyOf`` of three branches and the
    class a consumer holds is the BASE, so every payload offered to it goes through
    :meth:`adcp.types._base.BranchDispatchMixin._dispatch`.  The fault is at
    :data:`A_NESTED_FAULT` -- into a list, into a nested model, into another list -- and
    all three branches report it at that same position while two of them ALSO report the
    fields only they require (``total_budget``/``budget_allocation``,
    ``proposal_id``/``total_budget``).  So the refusal is the intersection: the one error
    the branches agree on, at the pointer they agree on, which is the error upstream's own
    class raises for the same payload.

    **AND THE SECOND HALF IS THE PREPEND, which the one-level case cannot see.**  The
    same base reached through an enclosing list field must report the enclosing path AND
    keep the branch's inner one, so the assertion below is made twice: at the root, and
    under a ``list[...]`` field of another model.
    """
    cls = importlib.import_module(
        "adcp.types._schemas.media_buy.create_media_buy_request"
    ).CreateMediaBuyRequest
    assert cls.__dict__.get("_branch_models"), "the row is about a DISPATCHING base"
    payload = {
        "adcp_version": "3.2",
        "idempotency_key": "targeting-error-1181",
        "account": {"account_id": "account-1"},
        "brand": {"brand_id": "brand_1", "domain": "brand.example"},
        "start_time": "2026-10-01T00:00:00Z",
        "end_time": "2026-10-31T00:00:00Z",
        "packages": [
            {
                "product_id": "product-1",
                "pricing_option_id": "price-1",
                "budget": 1000,
                "targeting_overlay": {"geo_countries": [123]},
            }
        ],
    }
    with pytest.raises(ValidationError) as refused:
        cls.model_validate(payload)
    assert refused.value.errors(include_input=False, include_context=False, include_url=False) == [
        {
            "type": "string_type",
            "loc": A_NESTED_FAULT,
            "msg": "Input should be a valid string",
        }
    ]

    class Enclosing(BaseModel):
        requests: list[cls]  # type: ignore[valid-type]

    with pytest.raises(ValidationError) as nested:
        Enclosing.model_validate({"requests": [payload]})
    assert [tuple(row["loc"]) for row in nested.value.errors()] == [("requests", 0, *A_NESTED_FAULT)]


#: Offered at a scalar position to find the payloads that reach
#: :meth:`adcp.types._base.BranchDispatchMixin._undetermined` -- the keyless screen, which
#: fires where a branch CLASS admits a payload its own node REFUSES (reading 2's declared
#: widenings).  Three generic values and no document knowledge: ``""`` and ``"0"`` violate
#: the ``minLength``, ``pattern``, ``format`` and ``enum`` a widened annotation does not
#: carry, and ``"not-a-value"`` violates a ``const``.  **Which of them lands is MEASURED
#: and not assumed**: a payload counts only once the document has refused it and the
#: screen has answered, so a value that reaches neither contributes nothing rather than a
#: false witness.
A_VALUE_A_WIDENED_CLASS_STILL_ADMITS = ("", "0", "not-a-value")


def test_a_keyless_dispatch_refusal_names_the_position_the_document_refuses_at() -> None:
    """``adcp-client-python-jgsf``, over :meth:`BranchDispatchMixin._undetermined`.

    **A GOOD SENTENCE IS NOT A LOCATION, and that screen's sentence is very good**: it
    names the branch a structural first match reached, says the union states no
    discriminator its document guarantees, and quotes the document's own reason.  That
    is exactly why it was allowed to carry ``loc=()`` for as long as it did.  A caller
    handed "no branch is determined" with an empty ``loc`` is no better off than one
    handed a type error with an empty ``loc``, because ``core/error.json``'s
    ``Error.field`` is derived from the ``loc`` and is empty either way.  Reading 3 now
    says so: "the message and the location are separate obligations and neither excuses
    the other".

    **AND THE 84a9 WITNESS CANNOT SEE IT, which is why this clause exists beside that
    one.**  Measured: the four payloads
    :func:`test_a_keyless_dispatch_refuses_rather_than_answering_with_a_branch_the_document_refuses`
    is about are each refused by the document at the ROOT, on ``'errors' is a required
    property`` or ``'products' is a required property``, so the document's own pointer
    for them IS ``()`` and a dispatch that discarded the pointer and one that reports it
    give the same answer.  A perturbation of ``_undetermined``'s ``loc`` therefore reads
    GREEN against that row, which is the worthless-guard shape.

    So the witnesses are DERIVED: every keyless base's branch position that names one
    branch class, with the CONSTRUCTED witness there (:func:`_witness_at`) having a scalar
    position replaced by one of :data:`A_VALUE_A_WIDENED_CLASS_STILL_ADMITS`, keeping only
    the payloads where the DOCUMENT refuses and the screen answers.  Measured on this
    bundle at this commit: 58 keyless bases, **16 branch positions reach the screen and all
    16 name the position**.

    The deepest positions are tried first and the search stops at the first witness per
    branch position, so the cost is bounded by the positions and not by the product.

    **THE POPULATION IS THE SCREEN'S OWN GATE AND NOT HALF OF IT**
    (``adcp-client-python-j0fr``).  :meth:`~adcp.types._base.BranchDispatchMixin._undetermined`
    answers for a base with NEITHER dispatch -- it returns ``None`` where
    ``_BRANCH_DISCRIMINATOR`` is set AND where :attr:`~adcp.types._base.BranchDispatchMixin._BRANCH_PRESENCE`
    is, because a callable discriminator computes the branch from the payload's key set
    before any branch is tried and there is no structural first match to screen.  Asked of
    the key alone, this clause would range over the 10 presence bases the screen never
    answers for and record their un-run checks as a position it did not have to name,
    which is the vacuity the derivation above exists to avoid.
    """
    bases = {
        n: c
        for n, c in _declaring_bases().items()
        if not c._BRANCH_DISCRIMINATOR and not c._BRANCH_PRESENCE
    }
    graded = claimed("emitted union bases with NO dispatch key", bases)
    records = _records()

    reached: set[tuple[str, str]] = set()
    named_the_position: set[tuple[str, str]] = set()
    without_a_witness: dict[str, tuple[str, str, str]] = {}
    nameless: dict[str, tuple[str, str, str]] = {}
    for name in sorted(graded):
        base = bases[name]
        stamped = _branch_sites(base)
        for branch in base.__dict__["_branch_models"]:
            ref = branch.__dict__["__adcp_schema__"]
            site = (ref.document, ref.pointer)
            if stamped[site] > 1:
                # No ONE branch at this position (:func:`_branch_sites`), so the screen's
                # structural first match has no branch to be screened against.
                continue
            drawn, why = _witness_at(ref.document, ref.pointer)
            if drawn is None:
                without_a_witness[f"{name} <- {branch.__name__}"] = (
                    ref.document,
                    ref.pointer,
                    why,
                )
                continue
            root = records[ref.document]
            leaves = sorted(_scalar_leaves(drawn), key=lambda p: (-len(p), [str(s) for s in p]))
            for leaf in leaves[:3]:
                for put in A_VALUE_A_WIDENED_CLASS_STILL_ADMITS:
                    payload = _replaced_at(drawn, leaf, put)
                    if not _admits(root, "#", payload):
                        continue  # the document admits it: nothing for the screen to do
                    try:
                        base.model_validate(payload)
                    except ValidationError as why:
                        rows = why.errors()
                    else:
                        continue  # no refusal at all, which is adcp-client-python-9iee
                    if not any("no discriminator" in row["msg"] for row in rows):
                        continue  # refused by a branch or by the combinator, not the screen
                    reached.add(site)
                    paths = [_document_path(tuple(row["loc"]), payload) for row in rows]
                    if any(_locates(path, leaf) for path in paths):
                        named_the_position.add(site)
                    else:
                        nameless[f"{name} <- {branch.__name__}"] = (
                            ref.document,
                            ref.pointer,
                            (
                                "the keyless screen refused and named no position: "
                                f"document refuses at {leaf!r}, reported "
                                f"{[tuple(row['loc']) for row in rows]!r}"
                            ),
                        )
                    break
                if site in reached:
                    break
    assert without_a_witness == {}, without_a_witness
    assert nameless == {}, nameless
    claimed("branch positions whose keyless dispatch reached the undetermined screen", reached)
    partitions(reached, named_the_position=named_the_position)
