"""``survey/query.py``'s own guards: the five wrong figures, each made impossible here.

**THE TOOL EXISTS BECAUSE FIVE CENSUSES IN ONE SESSION WERE WRONG**
(``adcp-client-python-6id4``), and every one of them was wrong SILENTLY.  So the thing worth
asserting is not that a query returns a number -- it is that each of the five ways a number
went wrong now either cannot happen or is visible in the answer:

==============================  ===========================================================
how a figure went wrong         what this file asserts about it
==============================  ===========================================================
the wrong POPULATION            the population is ``catalogue.stating``, 1,020 documents,
                                not an ``rglob`` that counts the ``bundled/`` copies
the wrong WALK                  a keyword-named key inside ``examples``/``default`` is DATA
                                and is not selected
no CLASS MAPPING                every model in the emitted tree carries ``__adcp_schema__``,
                                and a model without one RAISES instead of becoming a row
the wrong SURFACE               a field's behaviour is in the ANNOTATION, so the three
                                surfaces are separate columns and never one
"ours" that was UPSTREAM's      a node with no class of ours is reported, and the row says
                                whose class the source table named
==============================  ===========================================================

And the two traps the tool found in ITSELF while being written, both of which are the same
class of error one layer out, and both now measured rather than avoided: a node with no
class is the NORMAL case (18,544 of 21,059) so reporting it bare would bury the signal; and
a record INLINES a remote ``$ref``, so a per-node count is not a count of subjects.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="module")
def q():
    from survey import query

    return query


def test_the_population_is_the_compilers_own_and_not_a_directory_walk(q) -> None:
    """1,020 documents -- ``catalogue.stating``, not ``rglob`` over the bundle.

    The figure this replaces is 14,662 nested unions, which was 503: an ``rglob`` counted
    the ``bundled/`` inlined copy of every subject beside the subject.  So the assertion is
    that the population is the compiler's own list and that it holds no ``bundled/`` path.
    """
    documents = q.documents()
    assert len(documents) == 1020, f"the stating population moved: {len(documents)}"
    assert not [
        d for d in documents if "bundled/" in d
    ], "a bundled/ copy is in the population, which is how 503 became 14,662"


def test_a_model_with_no_node_raises_and_is_never_a_row(q) -> None:
    """The owner's correction: a class with no node is impossible, so FAIL LOUDLY.

    A reported row would make an EMITTER defect look like a query limitation and the reader
    would act on the wrong one.  The index is built here -- if any model in the emitted tree
    carried no ``__adcp_schema__`` this call would raise :class:`query.EmitterDefect`, so
    the passing of this test IS the assertion.  ``Reason`` must not carry the alternative.
    """
    index = q.class_index()
    assert len(index) > 2000, f"the index is implausibly small: {len(index)}"
    assert not hasattr(q.Reason, "CLASS_HAS_NO_NODE"), (
        "a class with no node is an emitter defect and may not be reportable as a query "
        "refusal -- that is the distinction EmitterDefect exists to keep"
    )
    assert issubclass(q.EmitterDefect, Exception)


def test_a_node_with_no_class_is_only_a_row_where_the_position_owes_one(q) -> None:
    """18,544 of 21,059 nodes have no class and are MEANT not to (§3a).

    So ``owes_a_class`` is what makes ``NODE_HAS_NO_CLASS`` mean anything: a ``RULE``
    position mints nothing by §3a's own sentence, and a node stating only a rule must come
    back as an ANSWER carrying ``owes_a_class: False`` rather than as a refusal.
    """
    from codegen import keywords

    assert (
        q.owes_a_class({"oneOf": [{}, {}]}, keywords.Position.RULE) is False
    ), "a RULE position mints nothing -- §3a -- so it can never owe a class"
    assert q.owes_a_class({"properties": {"a": {}}}, keywords.Position.PROP) is True


def test_the_three_surfaces_are_separate_and_a_default_is_not_a_behaviour(q) -> None:
    """``PinnedDefault`` and ``OmittedWhenNone`` live in the ANNOTATION.

    "369 of 373 branch discriminators lack a default" was FALSE because it read
    ``FieldInfo.default``; the mechanism is a marker in the annotation.  So the constructor
    surface must report the markers, and the three surfaces must be distinct members rather
    than one blended reading.

    **TWO MARKERS AND NOT THREE, AND THE WITNESS MOVED WITH THE THIRD.**  This clause read
    ``Product.format_ids`` and required ``OmittedNotNull`` in its markers; the owner removed
    that marker on 2026-11-26 (*"we are using strict validate for these and similar
    purposes"*), so ``format_ids`` is a bare ``T | None = None`` and no annotation in the
    tree spells the word.  §2's dump row is ``adcp.types.base._the_absence_rule``'s now --
    once per model, off requiredness -- which is a BEHAVIOUR this surface deliberately does
    not report, because it is not in the annotation.

    So BOTH surviving markers are asked, one witness each, because the lesson is about the
    reader and not about one field: a marker with a ``= None`` default beside it
    (``OmittedWhenNone``), and one on a REQUIRED field whose default is
    ``PydanticUndefined`` (``PinnedDefault``) -- which is the shape the 369-of-373 figure
    got wrong in the first place.
    """
    from adcp.types._schemas.aao.agent_publishers import (
        AAODirectoryAgentPublishersInverseLookupResponse as Paged,
    )
    from adcp.types._schemas.core.postal_country_system import AUPostcode

    assert {str(s) for s in q.Surface} == {"document", "constructor", "published", "validation"}

    held = q.constructor(Paged, {})["fields"]["next_cursor"]
    assert "OmittedWhenNone" in held["markers"], (
        "the annotation marker is the behaviour and this surface must report it"
    )
    assert held["default"] is not None, (
        "and the default is reported BESIDE it, not instead of it -- the two disagree here, "
        "which is the whole lesson"
    )

    pinned = q.constructor(AUPostcode, {})["fields"]["country"]
    assert "PinnedDefault" in pinned["markers"], pinned
    assert pinned["required"] is True, (
        "a pinned property is REQUIRED and the Python route supplies its one value; a "
        "reader that took the marker for a `default` would report it optional"
    )


def test_a_row_says_which_rule_found_its_class_and_how_far_up_it_looked(q) -> None:
    """An enclosing-class answer must never read as a node-class answer.

    ``const_on_an_optional_property`` selects 9,010 nodes and ZERO carry a class, because a
    property node is a scalar and the compiler emits a class for an object.  The useful
    answer is the enclosing class and asking for it is a CHOICE: every row carries
    ``resolved_by`` and ``segments_up`` so the two readings cannot be added together.
    """
    assert {str(r) for r in q.Resolve} == {"node", "enclosing"}
    row = q.Row("d", "#/properties/x", "C", q.Surface.DOCUMENT)
    assert row.resolved_by is q.Resolve.NODE and row.segments_up == 0
    assert "resolved_by" in row.as_json() and "segments_up" in row.as_json()


def test_a_row_carries_the_subject_so_a_node_count_is_not_read_as_a_subject_count(q) -> None:
    """``bundle.record`` inlines a remote ``$ref``, so one subject recurs per document.

    Measured on ``discriminator_beside_a_combinator``: 1,373 rows over 1,011 distinct
    subjects, and on ``enum_admits_more_than_one``: 15,983 rows over 1,265.  A per-node
    count over records is therefore NOT a count of subjects -- the same unit error as
    counting the ``bundled/`` copies -- so the subject hash is on the row and both counts
    are printed.
    """
    one = q._subject({"oneOf": [{"const": "a"}, {"const": "b"}]})
    same = q._subject({"oneOf": [{"const": "a"}, {"const": "b"}]})
    other = q._subject({"oneOf": [{"const": "a"}]})
    assert one == same, "one subject must hash to one value however often it is walked"
    assert one != other
    assert q.Row("d", "#", None, q.Surface.DOCUMENT).as_json()["subject"] == ""


def test_whose_class_is_asked_because_867_pairs_never_said(q) -> None:
    """The fourth question, added after the 0z0u category error.

    237 of those rows were UPSTREAM's classes -- the table's own columns spell
    ``adcp.types.domains.*`` -- and all 867 were reported as ours.  So the reading is off
    the dotted path and never assumed.
    """
    assert q.whose("adcp.types.domains.brand.search_brands_response.SearchBrandsResponse") == (
        "upstream"
    )
    assert q.whose("adcp.types._schemas.core.product.Product") == "ours"
    assert q.whose("something.else.Entirely") == "unknown"


def test_the_strip_and_the_form_are_named_because_each_changes_the_answer(q) -> None:
    """A restatement question has no answer until you name the strip and the form.

    `adcp-client-python-t7va` asks which nested nodes restate a titled document. The figure
    moves by two orders of magnitude across readings that all sound like "strip the
    annotations", so the tool makes both choices explicit and records what each one gives.
    """
    assert set(q.STRIPS) == {
        "documentation",
        "documentation-and-schema",
        "admission-neutral",
        "annotations",
    }
    assert q.CHANGES_ADMISSION == {"default", "discriminator"}, (
        "these two names change what a node admits in this project, so an "
        "admission-neutral strip keeps them"
    )
    body = {"title": "T", "$schema": "s", "type": "string", "default": "d"}
    assert q.stripped(body, "documentation") == {"$schema": "s", "type": "string", "default": "d"}
    assert q.stripped(body, "documentation-and-schema") == {"type": "string", "default": "d"}
    assert q.stripped(body, "admission-neutral") == {"type": "string", "default": "d"}
    assert q.stripped(body, "annotations") == {"type": "string"}


def test_pydantic_undefined_never_reaches_a_reader_as_a_default(q) -> None:
    """`PydanticUndefined` is the absence of a default, not a default.

    The first tally over `adcp-client-python-0z0u`'s 50 rows read the sentinel as a value
    and reported 50 of 50 carrying a default on the constructor surface. The true figure is
    zero. `is_required()` is the question this reader asks.
    """
    from adcp.types._schemas.core.product import Product

    held = q.where_the_default_lives(Product, "format_ids")
    assert held["constructor"]["default"] != "PydanticUndefined"
    assert set(held) == {"field", "constructor", "published", "validation"}

    required = q.where_the_default_lives(
        __import__(
            "adcp.types._schemas.account.list_accounts_response",
            fromlist=["ListAccountsResponse"],
        ).ListAccountsResponse,
        "status",
    )
    assert required["constructor"]["required"] is True
    assert required["constructor"]["carries_a_default"] is False
    assert required["constructor"]["default"] == "no default"
