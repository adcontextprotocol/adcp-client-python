"""§8 sentence 3b read in the POSITIVE direction: an IMMATERIAL clause, and a COMPLEMENT
at a property declaration.

``docs/plan/rebuild-plan.md`` §8 sentence 3b (decided 2026-11-03) derives two things and
``tests/test_negated_condition.py`` grades one of them.  That file is about the NEGATIVE
direction -- ``not: {required: [k], properties: {k: {const: v}}}``, where the De Morgan
step produces the immaterial state -- and the sentence is more general than the one
reading:

    **Presence becomes three-state -- must be present, must be absent, immaterial -- and
    the value set gains its complement.**

**Both halves had a POSITIVE-direction site in this bundle, and both declared an
approximation until this row.**  The declaration was the only instrument that saw them,
because every one of them PASSES: a model wider than its document is permitted by §2, so
a dropped conditional moves no verdict and nothing but the declaration reports it.
(*Had*: the complemented half's one site was scoped away by ``patches/9302`` and its
carrier is a fixture bundle now -- the section before last says where and why.)

* **THE IMMATERIAL CLAUSE.**  ``if: {properties: {k: {const: v}}}`` with no ``required``
  is draft-07's *"k is absent, or k is present and equals v"*, because a ``properties``
  entry constrains an instance only where the key is there.  That is the IMMATERIAL state
  exactly.  ``lower.rules._clauses`` refused to mint it in the positive direction -- its
  own comment said *"a clause cannot say 'absent or one of these'"*, which was the
  two-state flag speaking -- so **35 conditions of this bundle, in 6 documents, declared
  a fact the vocabulary could already carry**; 25 of the 35 are one ``scenario`` key under
  ``compliance/comply-test-controller-request.json``.
* **THE COMPLEMENT AT A PROPERTY DECLARATION.**
  ``properties: {k: {not: {const: v}}}`` beside ``required: [k]`` is *"k is present and k
  is not v"* -- the key, presence REQUIRED, ``v`` FORBIDDEN.  ``media-buy/get-products-response.json#/allOf/2``
  WAS the one site the bundle stated it at, and the ``Match`` field that carries it was
  already there: what was missing was the one function that reads a ``not`` at a property
  declaration (``lower.rules._excluded``).

**THE OBLIGATION THIS FILE HOLDS IS CONNECTEDNESS, AND IT IS A STRICTER ONE THAN A
DECLARATION.**  A rule that is present but unreached is worse than a declaration, because
the declaration at least says the fact is missing.  So each form is graded twice:

* by IDENTITY -- the rule the bundle's own condition reduces to is bound on a class a
  consumer imports (:func:`test_every_rule_the_two_forms_mint_is_bound_on_a_class_of_the_tree`);
* by VALUE -- a payload that violates the consequent is REFUSED by the class with this
  rule's own sentence in the refusal, and the document refuses it too; and a payload that
  breaks the condition is ADMITTED
  (:func:`test_each_form_refuses_a_payload_its_document_refuses_and_admits_one_it_admits`).

**AND THE DECISIVE VALUE IS THE ABSENT ONE.**  For the immaterial form the witness that
could not exist before is the instance with the key REMOVED: the condition holds by
ABSENCE, so the consequent applies, and a ``present=True`` clause would not fire there.
A row that quietly narrowed the immaterial state back to the two-state flag would pass
every other assertion here and fail that one.

**NO PAYLOAD IS HAND-WRITTEN.**  Every one is the construction's own witness for the
pair (:meth:`codegen.verify.witness.Construction.applied`, read through
``tests_emit/constructed.whole`) with keys the RULE names set to values the DOCUMENT
states for them -- the ``const`` or
``enum`` the condition pins, the value the complement forbids, or the key removed.  The
document is the arbiter in both directions: a candidate is asserted refused by the class
only where ``conforms`` says the document refuses it.

**AND THE COMPLEMENTED FORM'S SITE IS A FIXTURE BUNDLE NOW, BECAUSE A PATCH SET EMPTIED THE
REAL ONE** (``adcp-client-python-lxjj``).  ``patches/9302`` scoped
``media-buy/get-products-response.json#/allOf/2``'s ``if`` from ``{"not": {"const":
"rejected"}}`` to ``{"enum": ["completed", "failed"]}`` -- closing
adcontextprotocol/adcp#9353 -- and **that node WAS the entire complemented population**.
Measured 2026-12-06 over the bundle a run reads:

    _conditions(negated=False) -> {'immaterial presence': 53}   complemented: 0
    _conditions(negated=True)  -> {'immaterial presence': 1}    complemented: 0

The negative direction is not a way out and was checked because :func:`form_of`'s own
docstring names ``_complement`` as that direction's output: it supplies none.  The bundle
still holds 17 ``not``-over-a-value-set NODES, and every one of them is an ``allOf``
refinement on a property VALUE rather than an ``if`` CONDITION -- which is the population
this file ranges over.

**NEITHER AN XFAIL NOR A DELETION, and the clause's own words are why**: *"a form with no
site is a reduction nothing exercises, and the two tests below would then pass by looping
over nothing."*  An xfail converts a real coverage loss into a silent one; a deletion
removes the only grading of a lowering **the compiler still implements and the PUBLISHED
bundle still states**.  And pointing this module at the published bundle is not available
either -- :data:`BUNDLE`'s own docstring argues against exactly that, measured at 211 of
1,054 shared documents differing.

So the site is ``tests_emit/fixtures/complemented-condition.json``, emitted through the
production compiler into a bundle of its own
(:func:`_fixture_bundle`, :func:`_fixture_pairs`).  Three properties make it a carrier and
not a second answer, and each is asserted rather than described:

* its SHAPE is the published document's own -- an ``if`` requiring a key and reading a
  ``not`` over a ``const`` at that key's declaration, a ``then`` forbidding two names
  through a ``not`` over an ``anyOf`` of single-name ``required`` groups -- so what is
  graded is the reduction the bundle exercised and not a shape invented to be gradeable;
* it states the COMPLEMENTED form and NOTHING ELSE
  (:func:`test_the_fixture_states_the_complemented_form_and_nothing_else`), so it cannot
  mask the real bundle losing the immaterial form as well;
* the REAL BUNDLE is still asserted to state the immaterial form, by name, in
  :func:`test_the_population_is_the_two_forms_and_each_form_has_a_stating_site` -- which
  is the half a fixture could otherwise quietly answer for.

``tests_emit/test_an_asserting_override_may_only_narrow.py`` and
``tests_emit/test_nested_union_sibling.py`` are the precedents for the bundle, and the
document is a committed JSON file rather than a dict literal for one reason they do not
have: it is static, so ``python -m survey probe_emission --document
tests_emit/fixtures/complemented-condition.json`` measures the same BYTES this module
compiles, and the emitted module lands in ``test-results/probe-emission/`` where a reader
can see the rule.
"""

from __future__ import annotations

import atexit
import collections
import functools
import importlib
import shutil
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import compared
import constructed
import fresh
import required_bundle
import test_emit as TE
from nodeset import claimed, partitions
from pydantic import ValidationError

from adcp.types._runtime import ConditionalRequired, Match, NegatedConditional, bound_rules
from codegen import bundle, emit, harness
from codegen.lower import rules
from codegen.verify import witness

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

#: The two forms this row lowers, as a predicate on ONE clause.  Named rather than spelled
#: at each reader, because the population test and the value test must range over the same
#: thing or the second grades a subset of the first and nothing says so.
IMMATERIAL, COMPLEMENTED = "immaterial presence", "complemented value set"

#: The state of an immaterial clause that NO two-state flag can reach: the key did not
#: arrive, and the condition holds anyway.  Named because the value test counts it apart
#: from every other witness and a literal spelled twice is a literal that goes stale.
ABSENT = "the key ABSENT"


def form_of(clause: Match) -> str | None:
    """Which of the two forms this clause is, or ``None`` where it is neither.

    ``present is None`` is the state §8 sentence 3b adds, and ``forbidden is not None``
    beside ``present is True`` is the complement read at a property declaration.  A clause
    that is immaterial AND complemented is the NEGATIVE direction's own output
    (``_complement``, graded by ``tests/test_negated_condition.py``) and is reported as
    :data:`IMMATERIAL`, because that is the state this row has to keep reachable.
    """
    if clause.present is None:
        return IMMATERIAL
    if clause.forbidden is not None:
        return COMPLEMENTED
    return None


def _conditions_at(
    at: Path, documents: Iterable[str], negated: bool
) -> dict[tuple[str, str], Any]:
    """Every ``(document, pointer)`` of ``at`` whose ``if`` reduces to one of the forms.

    Read off the SOURCE bundle through ``bundle.nodes_at`` -- the one walk -- and through
    ``lower.rules._clauses`` at the document's own root, so the population is a function of
    the bundle and of the reduction and not of a literal in this file.

    **The condition's own keys decide the DIRECTION, and the two are kept apart because
    one RULE VALUE cannot say which it came from.**  A condition that is exactly a ``not``
    is the NEGATIVE direction -- ``tests/test_negated_condition.py``'s population -- and
    ``_complement`` produces an immaterial clause there too, so a reader asking "is this
    bound rule one this row lowers" has to ask it of the positive population alone.
    ``negated=True`` is the other half, read by the same walk so the two cannot drift.

    **The BUNDLE is a parameter so that the fixture's site is read by THIS walk and not by
    a second one.**  Two readings of "what does an ``if`` reduce to" would disagree the
    moment the reduction moved, and the fixture exists precisely to be graded by the same
    derivation the real bundle is -- which is also why the fixture document is compiled
    rather than its clause list written down.
    """
    found: dict[tuple[str, str], Any] = {}
    for document in documents:
        root = bundle.read(at, document)
        for pointer, node, _ in bundle.nodes_at(root):
            condition = node.get("if")
            if not isinstance(condition, dict):
                continue
            if (set(rules._keys(condition)) == {"not"}) is not negated:
                continue
            read = rules._clauses(condition, root)
            if read is None:
                continue
            forms = {form_of(Match(*clause)) for clause in read} - {None}
            if forms:
                found[document, pointer] = (read, sorted(forms))
    return found


#: Cached because every reader below asks for the whole population and the walk is over
#: 1,059 documents: :func:`_minted` is called by :func:`_bound` and again by the stray
#: reading, and ``_bound`` itself is called by three tests.  The returned dict is SHARED --
#: read it, do not mutate it -- which is ``tests_emit/compared.pairs``' own rule for the
#: same reason.
@functools.cache
def _conditions(negated: bool = False) -> dict[tuple[str, str], Any]:
    """The REAL bundle's conditions of the two forms: :data:`BUNDLE`'s portable documents."""
    return _conditions_at(BUNDLE, sorted(bundle.portable(BUNDLE)), negated)


@functools.cache
def _fixture_conditions(negated: bool = False) -> dict[tuple[str, str], Any]:
    """The FIXTURE bundle's conditions of the two forms, by the same walk."""
    return _conditions_at(_fixture_bundle(), [FIXTURE_DOCUMENT], negated)


def _stated(negated: bool = False) -> dict[tuple[str, str], Any]:
    """**The population every check of this file ranges over: both sites' conditions.**

    The two keys cannot collide -- :data:`FIXTURE_DOCUMENT` is no document of the bundle,
    which :func:`test_the_fixture_states_the_complemented_form_and_nothing_else` asserts --
    so the merge loses nothing and
    :func:`test_the_population_is_the_two_forms_and_each_form_has_a_stating_site`
    partitions it back by which bundle stated what.
    """
    return {**_conditions(negated), **_fixture_conditions(negated)}


def _minted(negated: bool = False) -> set[tuple[Match, ...]]:
    """The ``when`` of every rule the reduction mints in one direction, over both sites."""
    return {
        tuple(Match(*clause) for clause in read)
        for read, _ in _stated(negated).values()
    }


# --------------------------------------------------------------------------- #
# THE COMPLEMENTED FORM'S SITE: one fixture document, through the production compiler
# --------------------------------------------------------------------------- #
#: The fixture document, as a committed file.  See the module docstring for why it is a
#: file and not a dict literal: it is static, so ``survey/probe_emission`` can be pointed
#: at the same BYTES this module compiles.
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "complemented-condition.json"

#: Its name inside the fixture bundle, which is the ``document`` every ``SchemaRef`` the
#: emission writes for it carries.
FIXTURE_DOCUMENT = FIXTURE.name


@functools.cache
def _fixture_bundle() -> Path:
    """A bundle directory holding :data:`FIXTURE` and the closure the compiler needs.

    **THE FIXTURE CARRIES THE CLOSURE** (the owner, 2026-11-25): ``codegen/bundle.py`` and
    ``codegen/overrides.py`` each read part of a bundle UNCONDITIONALLY, so a directory
    holding one document is a ``BuildFailure`` rather than an empty answer.
    ``required_bundle.prepare`` computes that set rather than listing it and names two
    documents of the copied closure in the registry -- which is what keeps this document a
    plain object rather than an ``AdcpRequest``, and so keeps the class this file grades the
    class the reduction's own lowering produced and nothing a task base added.

    Built once per process and removed at exit: the bundle is read by the walk, by the
    emission and by ``harness.conforms``, and three copies of it would be three answers.
    """
    at = Path(tempfile.mkdtemp(prefix="complemented-condition-"))
    atexit.register(shutil.rmtree, at, True)
    required_bundle.prepare(at, BUNDLE)
    (at / FIXTURE_DOCUMENT).write_text(FIXTURE.read_text())
    return at


@functools.cache
def _fixture_emitted() -> emit.Emitted:
    """``emit.emit`` over the fixture bundle, for the fixture document ALONE.

    The population is the one document and never ``bundle.portable``: the closure is on
    disk for the compiler to read, not in the set under grade, which is
    ``tests_emit/cells.compile_probe``'s own arrangement and for its measured reason.
    """
    return emit.emit(_fixture_bundle(), [FIXTURE_DOCUMENT])


@functools.cache
def _fixture_pairs() -> tuple[tuple[Any, type], ...]:
    """``(the ref the class declares, the class)`` for every class the fixture emits.

    **The WRITTEN package and an IMPORT, never the rendered text**, which is
    ``tests_emit/test_nested_union_sibling._declared``'s reading and for its reason: a
    class carrying a rule tuple is exactly the shape that can render and not run, and what
    this file needs off the class is ``_adcp_rules`` as an OBJECT -- ``bound_rules`` reads
    the MRO, and a string cannot be asked.

    The tree is left on disk for the process's lifetime rather than removed here: the
    classes it defines are handed payloads by
    :func:`test_each_form_refuses_a_payload_its_document_refuses_and_admits_one_it_admits`,
    which runs after this returns.
    """
    out = _fixture_emitted()
    assert not out.refusals, out.refusals
    at = Path(tempfile.mkdtemp(prefix="complemented-condition-pkg-"))
    atexit.register(shutil.rmtree, at, True)
    emit.write(out, at / "pkg", None)
    sys.path.insert(0, str(at))
    try:
        for name in [n for n in sys.modules if n == "pkg" or n.startswith("pkg.")]:
            del sys.modules[name]
        module = importlib.import_module(
            "pkg." + emit.module_path(FIXTURE_DOCUMENT).replace("/", ".")
        )
    finally:
        sys.path.remove(str(at))
    return tuple(
        (value.__adcp_schema__, value)
        for value in vars(module).values()
        if isinstance(value, type)
        and getattr(value, "__adcp_schema__", None) is not None
        and value.__adcp_schema__.document == FIXTURE_DOCUMENT
    )


def _fixture_root() -> Any:
    """The fixture document as the COMPILER read it, which is what ``conforms`` is asked.

    The pair's ``schema`` for a class at a document's root pointer is the document itself,
    and this document states no ``$ref`` -- which
    :func:`test_the_fixture_states_the_complemented_form_and_nothing_else` asserts, so the
    record and the document are the same mapping and no reader has to choose between them.
    """
    return bundle.read(_fixture_bundle(), FIXTURE_DOCUMENT)


@functools.cache
def _fixture_instance() -> Any:
    """The CONSTRUCTION's own witness for the fixture pair, or ``None``.

    :class:`codegen.verify.witness.Construction` over this one record, which is the same
    class ``tests_emit/constructed.whole`` holds for the bundle -- so the module's "no
    payload is hand-written" rule reaches the fixture too.  A second ``Construction`` is
    not a second reading here: ``constructed.whole`` is keyed on the bundle's records and
    holds no entry for a document the bundle does not have, so there is nothing to share.
    """
    record = bundle.record(_fixture_bundle(), FIXTURE_DOCUMENT, {FIXTURE_DOCUMENT})
    if not isinstance(record, dict):
        return None
    built = witness.Construction({FIXTURE_DOCUMENT: record}).applied(FIXTURE_DOCUMENT, "")
    return built.value if built.held and isinstance(built.value, dict) else None


def test_the_fixture_states_the_complemented_form_and_nothing_else() -> None:
    """**THE FIXTURE'S OWN OBLIGATION, because a carrier that drifts is a silent gap.**

    Five claims, and each one closes a way this file could pass while grading less than it
    says:

    * the fixture document is NO document of the bundle, so :func:`_stated`'s merge loses
      nothing and the population below is a real partition;
    * the compiler EMITS it and refuses nothing, so the class the rest of this file grades
      exists;
    * it declares no approximation -- §7's record -- so the form reaches the class rather
      than reaching a declaration that says it did not;
    * every form its conditions reduce to is :data:`COMPLEMENTED` and the immaterial form
      is NOT among them.  **This is the clause that stops the fixture answering for the
      real bundle**: were it to state the immaterial form too, the bundle could lose that
      form and
      :func:`test_the_population_is_the_two_forms_and_each_form_has_a_stating_site` would
      still be green;
    * it states no ``$ref``, so :func:`_fixture_root` and the record are one mapping.
    """
    assert FIXTURE_DOCUMENT not in set(bundle.portable(BUNDLE)), FIXTURE_DOCUMENT
    out = _fixture_emitted()
    assert not out.refusals, out.refusals
    assert FIXTURE_DOCUMENT in out.emitted, sorted(out.emitted)
    assert out.approximations.get(FIXTURE_DOCUMENT, ()) == (), out.approximations.get(
        FIXTURE_DOCUMENT
    )
    stated = claimed("the fixture's conditions of the two forms", _fixture_conditions())
    assert stated == {(FIXTURE_DOCUMENT, "/allOf/0")}, sorted(stated)
    forms = {form for _, shapes in _fixture_conditions().values() for form in shapes}
    assert forms == {COMPLEMENTED}, sorted(forms)
    assert _fixture_conditions(negated=True) == {}, _fixture_conditions(negated=True)
    assert "$ref" not in FIXTURE.read_text(), "the fixture references another document"
    # The CLASS, and the rule on it: one pair, one conditional rule, one complemented
    # clause.  Asserted here as the fixture's shape so that a failure in the connectedness
    # and value checks below is about the TREE and not about the carrier.
    paired = claimed("the fixture's pairs", _fixture_pairs())
    (ref, model), = paired
    assert ref.document == FIXTURE_DOCUMENT and ref.pointer == "#", ref
    carried = [
        rule
        for rule in bound_rules(model)
        if isinstance(rule, (ConditionalRequired, NegatedConditional))
    ]
    assert len(carried) == 1, carried
    assert [form_of(clause) for clause in carried[0].when] == [COMPLEMENTED], carried
    # And the consequent states a presence fact, or no rule would have been minted at all
    # and the value half below would have nothing to violate.
    assert carried[0].require or carried[0].forbid, carried


def _carriers() -> list[tuple[Any, type]]:
    """``(ref, class)`` for every class this file grades: the TREE's, then the FIXTURE's.

    One list, because the two obligations are the same obligation -- a rule the reduction
    mints must be bound on a class a consumer can hand a payload to -- and a check that
    ranged over one of them would be grading a subset and saying it graded the forms.
    """
    return [
        (paired.ref, paired.model)
        for paired in compared.pairs()
        if isinstance(paired.model, type)
    ] + list(_fixture_pairs())


def _bound() -> dict[str, list[tuple[Any, Any]]]:
    """Every conditional rule a graded class binds that carries one of the two forms.

    ``(the pair's ref, the rule)`` per form, over ``bound_rules`` -- the MRO read, not an
    attribute read -- so a rule a union root states and a branch shadows is still seen.
    The tree is the one a fresh run emits, which ``tests/fresh.py`` binds; this is the
    CONNECTEDNESS half and reading the committed artifact would grade a different tree.

    **Restricted to the POSITIVE direction**, by :func:`_minted`: the one rule the bundle
    states in the negative direction (``formats/canonical/_base.json#/properties/slots/items``)
    carries an immaterial clause as well, and it is graded by
    ``tests/test_negated_condition.py``.  Asserted to be exactly that one below, so the
    restriction cannot quietly drop a positive rule.

    **The classes are :func:`_carriers`' and so include the FIXTURE's**, which is where the
    complemented form's rule lands now that ``patches/9302`` emptied the bundle's one site.
    The same restriction applies to it and for the same reason -- it is read through
    :func:`_minted`, whose population is both bundles' conditions -- so a fixture whose
    emission minted some other clause would not reach this dict at all and
    :func:`test_the_fixture_states_the_complemented_form_and_nothing_else` names it.
    """
    positive = _minted()
    out: dict[str, list[tuple[Any, Any]]] = collections.defaultdict(list)
    for ref, model in _carriers():
        for rule in bound_rules(model):
            if not isinstance(rule, (ConditionalRequired, NegatedConditional)):
                continue
            if rule.when not in positive:
                continue
            for form in {form_of(clause) for clause in rule.when} - {None}:
                out[form].append((ref, rule))
    return out


def test_the_population_is_the_two_forms_and_each_form_has_a_stating_site() -> None:
    """Both forms have a positive-direction site, and WHICH bundle states each is named.

    **NEITHER A COUNT NOR A SET LITERAL, and that is the decision rather than a gap.**
    The SITES are graded by ``tests/test_the_declared_backlog.py``, whose pin is what fell
    by 36 when these started lowering, so a second literal of the same population here
    would be a second answer to one question -- and a census pinned with ``==`` is what
    ``tests/test_every_check_names_its_set.py``'s first rule forbids outright.  The
    figures are stated in this module's docstring as measurements: **53 immaterial
    conditions in the bundle and 1 complemented one in the fixture**, 35 and 1 of which
    carry a consequent that states a presence fact and therefore mint a rule.

    What this asserts is that neither form has an EMPTY population -- a form with no site
    is a reduction nothing exercises, and the two tests below would then pass by looping
    over nothing.

    **AND IT WAS NAMED ``..._and_the_bundle_states_both`` UNTIL 2026-12-06, WHICH STOPPED
    BEING TRUE WHEN ``patches/9302`` LANDED** (``adcp-client-python-lxjj``).  The name is
    what gets read, so it moved with the fact rather than being left as a sentence the body
    refutes.  The two halves the new name is about are asserted separately and that is the
    point of the partition below:

    * the population PARTITIONS by stating bundle, so a reader sees that the complemented
      form's one site is the fixture's and that the bundle supplies every other;
    * the REAL BUNDLE is still asserted to state the immaterial form.  Without that clause
      a fixture stating both forms would let the bundle lose the immaterial one in silence,
      which is the hazard a fixture introduces and the reason it is closed from both ends
      (the other end is
      :func:`test_the_fixture_states_the_complemented_form_and_nothing_else`).
    """
    from_the_bundle = _conditions()
    from_the_fixture = _fixture_conditions()
    stated = _stated()
    claimed("positive-direction conditions of the two forms", stated)
    partitions(
        set(stated),
        the_bundle=set(from_the_bundle),
        the_fixture=set(from_the_fixture),
    )
    by_form = collections.Counter(
        form for _, forms in stated.values() for form in forms
    )
    assert set(by_form) == {IMMATERIAL, COMPLEMENTED}, (
        by_form,
        sorted({document for document, _ in stated}),
    )
    # The bundle's own half, named: the immaterial form is the bundle's and the fixture
    # answers for nothing it states.
    assert IMMATERIAL in {
        form for _, forms in from_the_bundle.values() for form in forms
    }, (
        "the BUNDLE no longer states the immaterial form either: the fixture carries the "
        "complemented one only, so this is a second form needing a site and not a figure "
        "to re-pin"
    )


def test_every_rule_the_two_forms_mint_is_bound_on_a_class_of_the_tree() -> None:
    """CONNECTEDNESS by identity: each form reaches a class a consumer imports.

    **A rule that is present but unreached is worse than a declaration**, so the claim is
    not that the reduction returns a clause -- that is
    :func:`test_the_population_is_the_two_forms_and_each_form_has_a_stating_site` -- but
    that the rule it reduces to is in some emitted class's ``_adcp_rules``, where
    ``RuleBound``'s one validator reads it.

    Not a site-by-site equality with the bundle population, and the reason is measured:
    the reduction reads a condition at every node of the bundle, and a condition whose
    BRANCH states no presence fact yields no rule at all (``lower.rules._branch``) -- 14 of
    the 54 immaterial conditions are such a node, every one of them a ``then`` that
    narrows a value and nothing else, which §5 compiles to nothing on the model and whose
    ceiling ``lower.rules``' own docstring names.  So the obligation is stated over the
    rules, in both directions: every bound rule of a form must be one the reduction mints
    somewhere, and every form must have bound rules.
    """
    bound = _bound()
    for form in (IMMATERIAL, COMPLEMENTED):
        rows = claimed(f"rules bound on a class carrying a {form} clause", bound[form])
        assert rows, f"{form} reaches no class of the tree: the rule is unconnected"
    # **35 + 1 = 36 DISTINCT RULES, WHICH IS THE NUMBER OF DECLARATIONS THAT LEFT**
    # ``tests/test_the_declared_backlog.py``'s pin in the same commit (128 facts in 63
    # documents -> 92 in 58).  The two figures are the same fact read from the two ends: a
    # rule arrived exactly where a declaration left, and nothing arrived in the pin.  **The
    # figure is NOT asserted here**, because that pin is the instrument that holds it and a
    # census pinned with ``==`` is ``test_every_check_names_its_set``'s first rule; what is
    # asserted is the relation that makes the two figures the same fact -- every bound rule
    # of these forms is one the bundle's own conditions reduce to, below.
    #
    # EVERY conditional rule of the tree carrying one of the forms is one of the two
    # directions' own, so the restriction in :func:`_bound` cannot hide a rule that came
    # from neither -- a clause state nothing in the bundle reduces to would be a value the
    # walk invented, which §9 forbids by name.
    #
    # Over :func:`_carriers`, so the FIXTURE's class is held to the same claim: a rule it
    # bound that no condition of either bundle reduces to would be the fixture grading
    # something other than the form it is here for, and that is louder as a named stray
    # than as a quietly different clause the dict above still counts.
    directions = _minted() | _minted(negated=True)
    stray = [
        f"{ref.document}{ref.pointer}: {rule!r}"
        for ref, model in _carriers()
        for rule in bound_rules(model)
        if isinstance(rule, (ConditionalRequired, NegatedConditional))
        and {form_of(clause) for clause in rule.when} - {None}
        and rule.when not in directions
    ]
    assert stray == [], {"rules of these forms no condition of the bundle reduces to": stray}


def test_the_immaterial_state_is_the_one_the_document_states_and_no_pair_distinguishes_it() -> None:
    """The clause the reduction MINTED carries the immaterial state, asserted on the clause.

    **This is where the three-state presence is graded, and the reason it is here rather
    than at a payload is measured.**  Over the 39 bindings of the immaterial form, the
    condition's key is a REQUIRED FIELD of the class the rule lands on in **39 of 39** --
    the enclosing document requires it, through its own ``required`` or through a
    composition -- so no payload a consumer can offer ``model_validate`` reaches the arm
    where the key is absent: pydantic refuses at the field layer first.  On this bundle a
    ``present=True`` clause would therefore be observationally EQUAL to the immaterial one
    at every one of the 36 rules.

    **That does not make the state a matter of taste, and it is not asserted as one.**  The
    document's condition is *"k absent, or k present and in this set"* and the clause has to
    SAY that, because the next document to state the same condition at a position that does
    not require the key would be read wrongly by a ``present=True`` clause -- it would hold
    at fewer instances than the document's condition, the consequent would go unenforced,
    and the class would silently widen with nothing declaring it.  So the claim graded here
    is the clause's own: every immaterial clause the reduction mints admits the ABSENT
    instance, and the ``present=True`` reading of the same clause refuses it.

    The clauses are the BUNDLE's -- :func:`_minted` reads them off the documents through the
    reduction -- so this is not a unit test of ``Match`` (``tests/test_negated_condition.py``
    holds that) but the same assertion made of the values this row actually emits.
    """
    clauses = [
        clause
        for when in _minted()
        for clause in when
        if form_of(clause) == IMMATERIAL
    ]
    assert claimed("immaterial clauses the reduction mints", clauses)
    wrong = []
    for clause in clauses:
        if clause.holds(frozenset(), {}) is not True:
            wrong.append(f"{clause!r} refuses the ABSENT instance")
        if Match(clause.key, True, clause.allowed, clause.forbidden).holds(frozenset(), {}):
            wrong.append(f"{clause!r} is not distinguished from present=True")
        if clause.allowed is not None:
            held = frozenset({clause.key})
            if clause.holds(held, {clause.key: clause.allowed[0]}) is not True:
                wrong.append(f"{clause!r} refuses the value its condition pins")
            if clause.holds(held, {clause.key: _ALIEN}) is not False:
                wrong.append(f"{clause!r} holds of a value its condition does not pin")
    assert wrong == [], wrong


#: A value no ``const`` or ``enum`` of this bundle names, for the one assertion that needs
#: a value OUTSIDE a condition's set.  Not a payload: it never reaches a class, only
#: :meth:`Match.holds`, whose comparison is ``in`` over the document's own tuple.
_ALIEN = object()


def _accepted(graded: TE.Graded) -> Any | None:
    """The construction's own witness for this pair, or ``None``.

    :meth:`codegen.verify.witness.Construction.applied` over the pair's document and
    pointer, read through ``tests_emit/constructed.whole`` so this is the ONE
    construction every other reader of the tree fills (the memo is on the instance, and
    a module building its own forfeits every hit above it).  What stood here replayed the
    committed accepts floor's drawn instance; the floor and the draw it held went with
    the sampler (``adcp-client-python-hzio.5``), and the construction is the production
    source of instances now.  ``None`` where the construction answers no value -- which
    the caller reports rather than skipping silently.
    """
    pair = TE.pair_of(graded)
    local = witness._local(pair.ref.pointer)
    if local is None or pair.ref.document not in constructed.records():
        return None
    try:
        built = constructed.whole().applied(pair.ref.document, local)
    except Exception:  # noqa: BLE001 -- a node this suite cannot reach has no witness
        return None
    return built.value if built.held and isinstance(built.value, dict) else None


def _a_value_the_document_states(node: Any, key: str) -> Any:
    """A value for ``key`` taken from what the DOCUMENT declares for it.

    Needed only for a consequent that FORBIDS a key: violating such a consequent means
    supplying the key, and the value has to come from somewhere.  It comes from the
    document -- the ``const`` or the first ``enum`` member where the declaration pins one,
    otherwise the empty value of the ``type`` it states -- so nothing here is a value this
    file invented.  ``None`` where the document states no type to build one from, and the
    caller then has no witness for that name and says so.
    """
    declared = (node.get("properties") or {}).get(key)
    if not isinstance(declared, dict):
        return None
    if "const" in declared:
        return declared["const"]
    members = declared.get("enum")
    if isinstance(members, list) and members:
        return members[0]
    return {"string": "", "integer": 0, "number": 0.0, "boolean": False, "array": [], "object": {}}.get(
        declared.get("type")
    )


def _holds(instance: dict, clause: Match) -> list[tuple[str, dict]]:
    """Payloads in which ``clause`` HOLDS, derived from one the class already accepted.

    One per state the clause admits, named by the state, because the states are what §8
    sentence 3b is about and a single payload would grade one of them:

    * a VALUE the clause admits -- the ``const`` or the first ``enum`` member the condition
      pins, or the instance's own value where the clause only forbids and that value is not
      forbidden;
    * the key ABSENT, for an IMMATERIAL clause only.  **This is the state that could not
      exist before**: the condition holds because the key did not arrive, and a
      ``present=True`` clause does not fire there.
    """
    out: list[tuple[str, dict]] = []
    if clause.allowed is not None:
        out.append(("a value the condition pins", {**instance, clause.key: clause.allowed[0]}))
    elif clause.forbidden is not None and instance.get(clause.key) not in clause.forbidden:
        out.append(("the drawn value, which the condition does not forbid", dict(instance)))
    if clause.present is None:
        out.append(
            (ABSENT, {k: v for k, v in instance.items() if k != clause.key})
        )
    return out


def _breaks(instance: dict, clause: Match) -> list[tuple[str, dict]]:
    """Payloads in which ``clause`` FAILS, derived the same way.

    The complement's forbidden value is the one state that breaks a complemented clause,
    and a ``present=True`` clause is broken by the key's absence.  A clause pinning a value
    set is broken by the instance's OWN value where the draw did not happen to pin it --
    taken from the draw rather than invented, so the payload stays one the document admits.
    """
    out: list[tuple[str, dict]] = []
    if clause.forbidden is not None:
        out.append(("the value the condition forbids", {**instance, clause.key: clause.forbidden[0]}))
    if clause.allowed is not None and instance.get(clause.key) not in clause.allowed:
        if clause.key in instance:
            out.append(("the drawn value, which the condition does not pin", dict(instance)))
    if clause.present is True:
        out.append(("the required key ABSENT", {k: v for k, v in instance.items() if k != clause.key}))
    return out


def _violations(node: Any, instance: dict, rule: Any) -> list[tuple[str, dict]]:
    """Payloads violating ``rule``'s CONSEQUENT: a required name dropped, a forbidden one added."""
    out: list[tuple[str, dict]] = []
    for name in rule.require:
        if name in instance:
            continue  # the draw supplied it, so dropping it is the witness below
        out.append((f"without the required {name!r}", dict(instance)))
    for name in rule.require:
        if name in instance:
            out.append((f"without the required {name!r}", {k: v for k, v in instance.items() if k != name}))
    for name in rule.forbid:
        value = _a_value_the_document_states(node, name)
        if value is not None or name in (node.get("properties") or {}):
            out.append((f"carrying the forbidden {name!r}", {**instance, name: value}))
    return out


#: The sentence every conditional rule writes into its own refusal
#: (``_runtime.ConditionalRequired.errors``), which is how a refusal is attributed to THIS
#: rule rather than to any other thing the class might have refused the payload for.
#: Two words and not the whole message, because the condition's own text follows them.
SENTENCES = ("required when", "forbidden when")


def _refused_by_the_rule(model: type, payload: dict) -> tuple[bool, list[str]]:
    """Did the CLASS refuse ``payload``, and did a conditional rule's own sentence say so?

    ``model_validate`` and not the pair's entry point: §2 gives acceptance to the schema
    half, and the question reading 1 asks is what a consumer who CONSTRUCTS gets.  The
    messages are returned beside the answer so a failure names what the class actually
    said.
    """
    try:
        model.model_validate(payload)
    except ValidationError as error:
        said = [str(one.get("msg", "")) for one in error.errors()]
        return True, said
    return False, []


def test_each_form_refuses_a_payload_its_document_refuses_and_admits_one_it_admits() -> None:
    """CONNECTEDNESS by VALUE, per form, over the committed accepts floor.

    Three claims, and the DOCUMENT is the arbiter of which apply:

    * **AGREEMENT.** A payload in which the condition holds and the consequent is violated
      is one the document refuses (``conforms`` is asked first, so a candidate the document
      admits is never asserted against), and the class must refuse it.  A class ADMITTING
      one is reading 1 failing in §8 sentence 1's second direction -- *a value the document
      refuses and the class admits* -- and is the defect this file exists to catch.
    * **ATTRIBUTION.** Agreement alone does not prove the RULE: a class can refuse the same
      payload at the field layer, and where the condition's key is itself an unconditionally
      required FIELD, removing it is refused there and the after-validator never runs at
      all.  So each form must produce at least one refusal carrying this rule's OWN sentence
      (:data:`SENTENCES`), which is the rule firing and nothing else.
    * **NO NARROWING.** A payload in which the condition is BROKEN and which the document
      admits must be admitted, and in particular must not carry the rule's sentence: a rule
      firing where the document's conditional does not is the narrowing §2 forbids outright,
      and it is the one outcome worse than the widening this row removes.

    **The ABSENT state is required to reach a payload and is NOT required to be
    attributed, and the difference is a MEASUREMENT rather than a concession**: in all 39
    bindings of the immaterial form, the condition's key is a REQUIRED FIELD of the class
    that carries the rule, so removing it is refused at the field layer and the
    after-validator never runs.  That is asserted from the other side by
    :func:`test_the_immaterial_state_is_the_one_the_document_states_and_no_pair_distinguishes_it`,
    which is where the state itself is graded -- on the clause the reduction minted from
    the document.

    **THE COMPLEMENTED FORM'S PAIR IS THE FIXTURE'S, and it is graded by the same three
    claims through the same three helpers.**  What changes is only where the triple
    *(class, node, witness)* comes from: a bundle pair takes it from ``TE.graded`` and
    ``tests_emit/constructed.whole``, and the fixture's takes it from
    :func:`_fixture_pairs`, :func:`_fixture_root` and :func:`_fixture_instance` -- a
    :class:`codegen.verify.witness.Construction` over the fixture's own record, so the
    module's "no payload is hand-written" rule holds on both sides.
    """
    bound = {
        ref: rule
        for form in (IMMATERIAL, COMPLEMENTED)
        for ref, rule in _bound()[form]
    }
    graded = {f"{g.ref.document}{g.ref.pointer}": g for g in TE.graded()}
    fixture = {f"{ref.document}{ref.pointer}": model for ref, model in _fixture_pairs()}
    attributed: dict[str, list[str]] = collections.defaultdict(list)
    agreed: dict[str, list[str]] = collections.defaultdict(list)
    admitted: dict[str, list[str]] = collections.defaultdict(list)
    disagreed: list[Any] = []
    no_instance: list[str] = []

    for ref, rule in sorted(bound.items(), key=lambda kv: f"{kv[0].document}{kv[0].pointer}"):
        name = f"{ref.document}{ref.pointer}"
        if name in fixture:
            model, schema = fixture[name], _fixture_root()
            instance = _fixture_instance()
        else:
            row = graded.get(name)
            if row is None:
                continue
            instance = _accepted(row)
            model, schema = row.model, TE.pair_of(row).schema
        if instance is None:
            no_instance.append(name)
            continue
        if not isinstance(model, type):
            continue
        forms = {form_of(clause) for clause in rule.when} - {None}
        # **THE DRAWN INSTANCE ITSELF IS THE FIRST no-narrowing WITNESS**, and it is the
        # one every rule has: the accepts check already proved the class admits it, so what
        # this adds is the ATTRIBUTION -- the rule must not be among the reasons, because
        # the document admits this payload and a rule refusing it is the narrowing §2
        # forbids outright.  For a complemented clause it is also the only such witness the
        # bundle offers: breaking *"status is not rejected"* means SAYING ``rejected``, and
        # the document's own ``else`` arm then refuses the payload for its own reasons.
        if harness.conforms(schema, instance) is not False:
            said, messages = _refused_by_the_rule(model, instance)
            if said and any(one.startswith(SENTENCES) for one in messages):
                disagreed.append(
                    {
                        "pair": name,
                        "rule": repr(rule),
                        "the document ADMITS": "the drawn instance",
                        "and the rule refused it": messages,
                    }
                )
            else:
                for form in forms:
                    admitted[form].append(f"{name}: the drawn instance")
        for clause in rule.when:
            form = form_of(clause)
            if form is None:
                continue
            for state, held in _holds(instance, clause):
                for how, candidate in _violations(schema, held, rule):
                    if harness.conforms(schema, candidate) is not False:
                        continue  # the document admits it: there is nothing to refuse
                    said, messages = _refused_by_the_rule(model, candidate)
                    if not said:
                        disagreed.append(
                            {
                                "pair": name,
                                "rule": repr(rule),
                                "the document refuses": f"{state}, {how}",
                                "and the class ADMITTED it": "the model is wider",
                            }
                        )
                        continue
                    agreed[form].append(f"{name}: {state}, {how}")
                    if state == ABSENT:
                        agreed[f"{form} / absent"].append(f"{name}: {how}")
                    if any(one.startswith(SENTENCES) for one in messages):
                        attributed[form].append(f"{name}: {state}, {how}")
            for state, broken in _breaks(instance, clause):
                if harness.conforms(schema, broken) is False:
                    continue  # the document refuses it for some other reason
                said, messages = _refused_by_the_rule(model, broken)
                if said and any(one.startswith(SENTENCES) for one in messages):
                    disagreed.append(
                        {
                            "pair": name,
                            "rule": repr(rule),
                            "the document ADMITS": state,
                            "and the rule refused it": messages,
                        }
                    )
                    continue
                admitted[form].append(f"{name}: {state}")
        assert forms, (name, rule)

    assert disagreed == [], disagreed
    assert no_instance == [], {"pairs with no held accepts instance": no_instance}
    witnesses = {key: len(value) for key, value in sorted(attributed.items())}
    assert agreed[IMMATERIAL] and agreed[COMPLEMENTED], {
        key: len(value) for key, value in sorted(agreed.items())
    }
    assert attributed[IMMATERIAL] and attributed[COMPLEMENTED], witnesses
    assert agreed[f"{IMMATERIAL} / absent"], {
        "the immaterial clause's ABSENT state reached no payload at all": witnesses
    }
    assert admitted[IMMATERIAL] and admitted[COMPLEMENTED], {
        key: len(value) for key, value in sorted(admitted.items())
    }
