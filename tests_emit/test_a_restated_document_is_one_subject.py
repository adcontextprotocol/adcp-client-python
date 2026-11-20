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

from codegen import bundle, keywords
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
