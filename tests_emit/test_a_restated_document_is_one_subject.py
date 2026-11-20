"""A nested body identical to a titled document's is THAT DOCUMENT, not a second subject.

``adcp-client-python-lfir`` / the restatement ticket.  The owner's ruling, 2026-11-20:
*"Resolve a nested body that matches a titled document to THAT DOCUMENT'S SYMBOL and the
second name never exists."*

**WHY IT IS THE FIX AND NOT A TIDY-UP.**  With the third disjunct in, §4's domain-collision
repetition does not settle, and the census bound names why::

    Collisions left per round: [16, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
    Still contested (1 in total):
      adcp.types.core.PerformanceFeedbackMetric wanted by
          core/performance-feedback-metric.json, core/performance-feedback.json

Fifteen of sixteen settle in ONE round and **one** name oscillates forever.  It oscillates
because ``core/performance-feedback.json#/properties/metric`` is named ``Metric``,
collides, lengthens with its document segment to ``PerformanceFeedbackMetric`` -- and
``core/performance-feedback-metric.json``'s own ROOT already holds that word, because
``pascal_case`` erases the ``-`` that distinguishes the two module paths.  A root cannot
yield, and §4's ladder has no third rung.

**AND THE LADDER RUNNING OUT IS THE SYMPTOM, NOT THE DEFECT.**  The two nodes are ONE
subject: the nested position restates the whole titled document, joined by no ``$ref``, and
once annotations are stripped they differ in exactly one key -- the ``$schema`` a nested
node cannot carry.  So the second name should never be minted, and then nothing collides,
nothing is lengthened, and no candidate is needed.

**THIS FILE IS THE POPULATION AND NOT THE FIX**, which needs an emission.  It pins what the
fix must cover so a bundle bump that adds a restatement is a named failure rather than a
silent return of the oscillation.

**WHAT A COLLAPSE STILL COSTS A COMPOSING MODULE, measured 2026-11-20 and NOT FIXED HERE:
the fix is one reader of ``ir.symbols``, in a file this lane does not hold.**

``ir.symbols`` is ``{decided.path} if decided.local and decided.path else set()`` -- the
LOCAL half of "every symbol a decided type names".  Before a collapse,
``core/forecast-point.json``'s ``coverage_rate`` was a class that module DECLARED, so its
``TypeRef`` was local, ``ir.symbols`` saw it, and ``lower.inherited._reused`` imported it
into every module re-using the field.  After the collapse the type is the home's symbol --
``TypeRef(path='ForecastRateRange', local=False)`` -- ``ir.symbols`` answers the EMPTY SET,
``_reused`` imports nothing, and ``core/signal_coverage_forecast.py`` writes
``coverage_rate: Annotated[ForecastRateRange, ...]`` with no import for the name.  Pydantic
resolves an inherited annotation in the SUBCLASS's module namespace, so
``class PointsItem(ForecastPoint)`` raises ``PydanticUndefinedAnnotation``.

Measured over the whole bundle: **exactly 1 module names an annotation symbol it neither
declares nor imports**, and **18 modules fail to import**, every one of them chained off
that one.  ``make gate`` reads 2,444 passed / 12 failed.  A prototype that imports the
NON-local half from ``Target.imports`` in ``_reused`` -- the base's own offer, which already
carries the symbol -- takes the gap to 0 modules and a full import sweep to **1,093 modules,
3,151 classes, 0 failures**.  It adds an import line and no ``model_rebuild``, so #1694's
deferred-rebuild rule and ``test_import_memory.py``'s RSS budget are untouched.

**AND THE GUARD WAS ALREADY WRITTEN AND ON NO PATH.**
``test_the_tree_imports.py::test_every_module_a_fresh_run_emits_imports_and_every_class_of_it_is_defined``
reports this per module and is green at trunk.  Nothing runs it: ``make gate`` is ONE node
id of ``test_the_grade_is_green.py``, ``make ci-local`` is lint, typecheck, ``make test``
(which is ``tests/`` only) and ``validate-generated``, and the one target that collects
``tests_emit/test_*.py`` is ``make emit-suite``, which the ``Makefile`` itself declares "RED
TODAY AND IS NOT IN ci-local".  So the obligation existed, was correct, and sat on no lane's
path -- which is why ``./check``'s ``emitted 1059 / refused 0`` was the only figure anyone
read.

**TWO CRITERIA, AND THE DIFFERENCE BETWEEN THEM IS THE WHOLE READING.**

* Over EVERY restatement -- scalars and enums included -- the owner measured **29
  documents at 134 positions**.
* Over the restatements that would declare a DUPLICATE CLASS -- a body with a property map
  or a combinator -- it is **14 documents at 36 positions**, and that is what this grades,
  because a titled SCALAR document restated inline is ``constraints.py``'s alias question
  and not a second class.  ``core/keyword-target.json`` at 3 agrees with the owner's table
  exactly; the difference is ``core/applicable-package-id.json`` and
  ``enums/outcome-target-cost-strength.json``, which are a scalar and an enum.
  The heaviest is ``core/canonical-metric-qualifier.json`` at **13** positions, which is
  13 duplicate classes of one subject on its own.

**AND THE STRIP SET IS DERIVED, WITH A SCREEN, BECAUSE WITHOUT THE SCREEN IT IS USELESS.**
Measured: annotation-stripped equality ALONE reports **52 documents at 50,110 positions**,
because a titled scalar document reduces to ``{"type": "string"}`` and matches every inline
string in the bundle -- ``core/brand-id.json`` alone "matches" 2,736 of them.  That is a
fact about the reader, and it is recorded here so the screen is not mistaken for a
convenience.
"""

from __future__ import annotations

import collections
import json

import fresh
import pytest

from codegen import bundle, emit, keywords
from codegen.keywords import Position

#: Keywords that state no fact about an instance, read off ``codegen/keywords.py``'s own
#: table rather than listed.  **The predicate is ``states_a_fact`` and NEVER ``rendered``**:
#: ``description`` is rendered as ``Field(description=…)`` and states no fact, which is
#: exactly the owner's "one type with two docstrings".
ANNOTATIONS = frozenset(
    keyword
    for position in Position
    for keyword in keywords.TABLE
    if (cell := keywords.cell(keyword, position)) is not None
    and not keywords.states_a_fact(cell.effect)
)

#: The descent, by the shape each keyword's value has.
_MAPPINGS = ("properties", "patternProperties", "$defs", "definitions")
_SINGLE = ("items", "additionalProperties", "contains", "not", "if", "then", "else")
_LISTS = ("oneOf", "anyOf", "allOf", "prefixItems")

#: What the owner measured over every restatement, scalars and enums included.
EVERY_RESTATEMENT = (29, 134)

#: What this file grades: the restatements that would declare a duplicate CLASS.
DUPLICATE_CLASSES = (14, 36)


def _stripped(node: object) -> object:
    if isinstance(node, dict):
        return {k: _stripped(v) for k, v in sorted(node.items()) if k not in ANNOTATIONS}
    if isinstance(node, list):
        return [_stripped(item) for item in node]
    return node


def _key(node: object) -> str:
    return json.dumps(_stripped(node), sort_keys=True, separators=(",", ":"))


def _declares_a_class(node: object) -> bool:
    """Is a CLASS declared from this body?  An object with fields, or a union.

    The screen that makes the reading mean something -- see the module docstring's 52 /
    50,110 measurement for what it costs to leave out.
    """
    return isinstance(node, dict) and bool(
        node.get("properties") or node.get("oneOf") or node.get("anyOf") or node.get("allOf")
    )


@pytest.fixture(scope="module")
def restatements() -> dict[str, list[tuple[str, str]]]:
    """titled document -> every OTHER position whose body is identical to its own."""
    documents = {
        document: json.loads((fresh.BUNDLE / document).read_text())
        for document in sorted(bundle.portable(fresh.BUNDLE))
    }
    titled: dict[str, list[str]] = {}
    for document, root in documents.items():
        if isinstance(root.get("title"), str) and _declares_a_class(root):
            titled.setdefault(_key(root), []).append(document)

    found: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)

    def walk(node: object, document: str, pointer: str) -> None:
        if isinstance(node, dict):
            if pointer != "#" and _declares_a_class(node):
                for owner in titled.get(_key(node), ()):
                    if owner != document:
                        found[owner].append((document, pointer))
            for keyword, value in node.items():
                if keyword in _MAPPINGS and isinstance(value, dict):
                    for key, sub in value.items():
                        walk(sub, document, f"{pointer}/{keyword}/{key}")
                elif keyword in _SINGLE:
                    walk(value, document, f"{pointer}/{keyword}")
                elif keyword in _LISTS and isinstance(value, list):
                    for index, item in enumerate(value):
                        walk(item, document, f"{pointer}/{keyword}/{index}")
        elif isinstance(node, list):
            for index, item in enumerate(node):
                walk(item, document, f"{pointer}/{index}")

    for document, root in documents.items():
        walk(root, document, "#")
    return dict(found)


def test_the_population_is_what_the_fix_must_cover(restatements) -> None:
    """The count is READ, so a bundle bump that adds a restatement is a named failure.

    Not an upper bound and not a floor: an EQUALITY, because a new restatement is a new
    duplicate class and a new chance for the census to stop settling, and a disappearing
    one means the fix landed or the bundle dropped a document. Either way it is a decision.
    """
    documents = len(restatements)
    positions = sum(len(where) for where in restatements.values())
    assert (documents, positions) == DUPLICATE_CLASSES, (
        f"{documents} titled document(s) are restated inline at {positions} position(s); "
        f"the fix was specified against {DUPLICATE_CLASSES[0]} at {DUPLICATE_CLASSES[1]}. "
        "A new one is a new duplicate class and a new chance for §4's repetition to stop "
        "settling -- re-measure, update the constant, and say in the commit which document "
        "moved.\n"
        + "\n".join(
            f"  {len(where):>3}x  {document}"
            for document, where in sorted(restatements.items(), key=lambda kv: -len(kv[1]))
        )
    )


def test_the_oscillating_pair_is_in_the_population(restatements) -> None:
    """The one name the census cannot settle is one of these, which is the whole argument.

    If this pair ever leaves the population while the census still fails, the diagnosis
    recorded in the module docstring is wrong and the trail must be re-read rather than
    the constant above re-fitted.
    """
    where = restatements.get("core/performance-feedback-metric.json")
    assert where == [("core/performance-feedback.json", "#/properties/metric")], (
        "core/performance-feedback-metric.json is restated at "
        f"{where}, and the census trail names exactly that pair as the one collision it "
        "cannot settle. The two readings have come apart."
    )


def test_a_scalar_restatement_is_not_in_this_population(restatements) -> None:
    """The screen holds: a titled SCALAR document is not graded here.

    ``core/applicable-package-id.json`` is restated 7 times by the owner's own table and
    is a scalar, so it is `constraints.py`'s alias question and not a duplicate class. If
    it appears here the screen has stopped screening and the 50,110-position reading is
    back.
    """
    for scalar in (
        "core/applicable-package-id.json",
        "core/reporting-delivery-offering-id.json",
        "enums/outcome-target-cost-strength.json",
    ):
        assert scalar not in restatements, (
            f"{scalar} is a titled scalar or enum document and has appeared in the "
            "duplicate-CLASS population; the `_declares_a_class` screen is not holding"
        )


# --------------------------------------------------------------------------- #
# the AGREEMENT: a key two titled documents claim, settled or refused
# --------------------------------------------------------------------------- #
#: What ``emit.restated_documents`` answers over bundle 3.2: the positions that RESOLVE to
#: a titled document, the positions a contested key leaves alone, and the positions whose
#: collapse would unname a node another document spells.
#:
#: The agreement PAIRS 31, which is 30 plus the one the census cannot settle without (see
#: :data:`THE_OSCILLATING_PAIR`); the screen then declines 2 of those 31, so 29 collapse.
PAIRED, CONTESTED, DECLINED = 29, 1, 2

#: The contested position, with both claimants, named rather than counted: a count alone
#: cannot tell "the bundle grew a second ambiguous key" from "the agreement stopped
#: selecting at the one it used to refuse".
THE_CONTESTED_POSITION = (
    ("creative/get-creative-features-response.json", "/oneOf/2"),
    (
        "core/async-response-refs/creative/get-creative-features-async-response-submitted.json",
        "creative/get-creative-features-async-response-submitted.json",
    ),
)

#: The position the agreement RESOLVES, and the claimant it selects.  This is the pair the
#: census trail in this module's docstring names.
THE_OSCILLATING_PAIR = (
    ("core/performance-feedback.json", "/properties/metric"),
    "core/performance-feedback-metric.json",
)

#: The two positions the screen declines, each with the pointer the collapse would have
#: unnamed -- NAMED and not counted, because the two are the screen's two different
#: readings and a count cannot tell which of them stopped holding.
THE_DECLINED_POSITIONS = {
    ("core/committed-metric.json", "/oneOf/1/properties/qualifier"): (
        "/oneOf/1/properties/qualifier"
    ),
    ("core/reporting-dataset-share-destination.json", "/oneOf/1/properties/recipient"): (
        "/definitions/ReportingCloud"
    ),
}


@pytest.fixture(scope="module")
def restated() -> emit.Restated:
    return emit.restated_documents(fresh.BUNDLE)


def test_the_agreement_quotes_the_ruling(restated: emit.Restated) -> None:
    """The ruling is one string, so the code and this failure report the same sentence."""
    stated = emit.AGREEMENT_SETTLES_A_CONTESTED_KEY
    assert "EXACTLY ONE" in stated and "no first match" in stated and "status quo" in stated, (
        "emit.AGREEMENT_SETTLES_A_CONTESTED_KEY no longer states the three halves of the "
        f"owner's ruling of 2026-11-20 -- select exactly one, never by order, and the "
        f"refusal is the status quo:\n{stated}"
    )


def test_the_population_the_agreement_settles(restated: emit.Restated) -> None:
    """An EQUALITY on both counts, for ``DUPLICATE_CLASSES``' reason.

    A pairing that disappears is a duplicate class returning and a new chance for §4's
    repetition to stop settling; a contested position appearing is a subject the ruling
    declined to pick, which is the owner's and not a constant to re-fit.
    """
    measured = (len(restated.paired), len(restated.contested), len(restated.declined))
    assert measured == (PAIRED, CONTESTED, DECLINED), (
        f"emit.restated_documents answers {measured[0]} paired, {measured[1]} contested "
        f"and {measured[2]} declined; it was specified against {PAIRED}, {CONTESTED} and "
        f"{DECLINED}. Re-measure and say in the commit which position moved and which "
        "way.\n"
        + "\n".join(
            f"  contested  {document}#{pointer} claimed by {', '.join(claimants)}"
            for (document, pointer), claimants in sorted(restated.contested.items())
        )
        + "\n".join(
            f"  declined   {document}#{pointer} would unname {unnamed}"
            for (document, pointer), unnamed in sorted(restated.declined.items())
        )
    )


def test_the_oscillating_pair_resolves(restated: emit.Restated) -> None:
    """The whole point: the node that mints ``PerformanceFeedbackMetric`` stops minting it.

    §4 derives ``Metric`` and ``PerformanceFeedbackMetric`` for this node, exactly one
    claimant answers, and so the second name never exists. If this pairing goes the census
    returns to the ``[16, 1, 1, 1, ...]`` trail in this module's docstring.
    """
    position, home = THE_OSCILLATING_PAIR
    assert restated.paired.get(position) == home, (
        f"{position[0]}#{position[1]} resolves to {restated.paired.get(position)!r} and "
        f"not to {home!r}. Its key is claimed by core/missing-metric.json as well, so the "
        "agreement is what selects -- and selecting nothing here is the oscillation back."
    )


def test_the_contested_position_refuses_rather_than_choosing(restated: emit.Restated) -> None:
    """Two claimants of ONE name is not one claimant, so the ruling declines.

    Both documents are named ``get-creative-features-async-response-submitted.json``, carry
    the title "Get Creative Features - Submitted" and derive ``GetCreativeFeaturesSubmitted``
    -- so the agreement cannot separate them and anything that did would be picking by
    path order. The position keeps the name it has today.
    """
    position, claimants = THE_CONTESTED_POSITION
    assert restated.contested.get(position) == claimants, (
        f"{position[0]}#{position[1]} is recorded as contested by "
        f"{restated.contested.get(position)}, not by the two documents that share a "
        "basename and a title. Either the bundle moved one of them or the agreement has "
        "started selecting between claimants it cannot distinguish."
    )
    assert position not in restated.paired, (
        f"{position[0]}#{position[1]} is BOTH paired and contested, which the ruling's "
        "'exactly one or refuse' forbids: a refusal is the status quo and a pairing is a "
        "resolution, and a position cannot be both."
    )


def test_the_screen_quotes_its_own_rule(restated: emit.Restated) -> None:
    """One string for the screen too, for the agreement's reason."""
    stated = emit.A_NODE_THE_BUNDLE_REACHES_IS_NOT_COLLAPSED
    assert "DECLARES" in stated and "definitions entry" in stated, (
        "emit.A_NODE_THE_BUNDLE_REACHES_IS_NOT_COLLAPSED no longer states both readings "
        f"-- the position itself, and the orphaned definitions entry:\n{stated}"
    )


def test_a_position_the_bundle_reaches_is_not_collapsed(restated: emit.Restated) -> None:
    """The two declined positions are exactly these, and neither is paired.

    Both are measured and both are a cross-document ``$ref`` that would resolve to
    nothing. Without this screen ``./check`` reads ``emitted 1033 / refused 26`` -- 2
    primary and 24 chained -- and the referring documents are charged for a collapse in a
    document neither of them mentions.
    """
    assert dict(restated.declined) == THE_DECLINED_POSITIONS, (
        "the screen declines "
        f"{dict(restated.declined)}, not the two positions it was measured over. A new "
        "one is a new pairing that would unname a referenced node; a missing one is "
        "either a bundle that stopped spelling the pointer -- then the pairing should "
        "appear in `paired` and the count above move -- or a screen that stopped "
        "screening, which is 26 deferred documents."
    )
    for position in THE_DECLINED_POSITIONS:
        assert position not in restated.paired, (
            f"{position[0]}#{position[1]} is declined AND paired; a declined position "
            "keeps its own class, so it must not also bind another document's symbol."
        )
