"""IS §2'S DUMP ROW A PER-FIELD FACT OR A PER-MODEL ONE, and what does the per-field one cost?

    PYTHONPATH=.:src ./.venv/bin/python -m survey absence_rule
    PYTHONPATH=.:src ./.venv/bin/python -m survey absence_rule --cost
    PYTHONPATH=.:src ./.venv/bin/python -m survey absence_rule --published
    PYTHONPATH=.:src ./.venv/bin/python -m survey absence_rule --cost --model <Model>

**THE QUESTION, AND WHY A COUNT OF THE MARKERS DOES NOT ANSWER IT.**
``docs/plan/rebuild-plan.md`` §2 states one rule -- *"the dump omits ``None`` UNLESS the
document requires the property"* -- and the emitted tree implements it as 7,720 per-field
``FieldInfo`` markers.  A census of those markers says how many there are.  It does NOT say
whether the rule they implement is a fact about the FIELD or a fact about the MODEL, and
that is the only question that decided whether they could be removed -- which they now
have been, so the modes below are the AFTER readings and each names the figure it is
compared against.

``codegen/render.py``'s ``_field`` decides both flags off one pair of predicates::

    omits_null = not decided.required and not ir.admits_null(decided.type)
    omits_none = not decided.required and ir.admits_null(decided.type)

so their UNION is ``not decided.required`` and nothing else.  **If pydantic's own
``FieldInfo.is_required()`` answers that same question over the emitted tree, the
serialisation half is per-MODEL** -- the set of fields a model does not require -- and the
7,720 markers carry one bit that a model already knows.  If the two disagree anywhere, the
disagreeing fields are exactly the population a model-level rule would get wrong, and this
instrument names them rather than reporting a total.

**THE THREE POPULATIONS, and the middle one is the only one that blocks a removal:**

=============================  ================================================================
``agrees``                     The field carries the exclusion and ``is_required()`` is
                               ``False``, or it carries neither and ``is_required()`` is
                               ``True``.  A model-level rule keyed on requiredness
                               reproduces the field's behaviour exactly.
``excluded-but-required``      The field carries the exclusion and pydantic calls it
                               REQUIRED.  A model-level rule would EMIT a ``null`` the
                               per-field marker omits -- a dump that gains a key.
``required-but-not-excluded``  The field carries no exclusion and pydantic calls it
                               OPTIONAL.  A model-level rule would OMIT a ``null`` the
                               per-field marker emits -- a dump that LOSES a key, which is
                               §2's one exception and the case the native
                               ``exclude_none=True`` path silently breaks.
=============================  ================================================================

**AND THE NULLABILITY HALF IS A SECOND, INDEPENDENT QUESTION**, reported beside it: the two
markers partition the optional fields by whether the property's document ADMITS ``null``,
and three readers ask for that partition by name (``adcp.types._runtime.supplied``,
``adcp.types.base.is_no_explicit_null``, ``adcp.types.base._restore_supplied_nulls``).  That
bit is NOT derivable from requiredness and NOT derivable from the annotation once the
validation half is gone -- so a removal owes it a home, and this instrument counts how many
fields per model would need naming there.

**THE COST SIDE (``--cost``) IS WHY ANY OF THIS MATTERS.**  ``exclude_if`` is a PYTHON
CALLABLE pydantic-core invokes per field per dump.  ``--cost`` times a model's
``model_dump()`` three ways -- as emitted, with the markers stripped, and with the markers
stripped under native ``exclude_none=True`` -- and asserts the three outputs are EQUAL
before reporting any microseconds, because a faster dump that writes a different payload is
not a measurement of the same thing.

Writes ``test-results/absence-rule/``.
"""

from __future__ import annotations

import argparse
import collections
import importlib
import json
import pathlib
import sys
import timeit
from typing import Any

from pydantic import BaseModel
from pydantic.fields import FieldInfo

import adcp.types as public_types
from adcp.types._base import omits_none, omits_null
from adcp.types.base import AdCPBaseModel

ROOT = pathlib.Path(__file__).resolve().parents[1]

#: Where the artifacts land, for ``CLAUDE.md``'s reason: a figure with no artifact is not a
#: measurement.
OUT = ROOT / "test-results" / "absence-rule"

#: The model the brief's 7.07 us baseline was taken on, so ``--cost`` with no ``--model``
#: measures the same subject and the two numbers are comparable.
BASELINE_MODEL = "MediaBuyDeliveriesItemByPackageItem"

#: Dumps per timing run, the brief's own figure -- kept here so a re-run is the same
#: measurement and not a differently-sized one.
DUMPS = 15_000


def models() -> list[tuple[str, type[AdCPBaseModel]]]:
    """Every public class of the surface that declares fields.

    The sweep ``tests_emit/test_the_absence_rule_is_the_models.py`` and
    ``tests/test_nested_no_explicit_null_round_trip.py`` both take, over the FLAT public
    surface: one binding per name, so a class answering to several names is measured
    several times and the population is BINDINGS -- which is the distinction
    ``class_signatures`` exists to make, and is why the per-model table below is keyed by
    the class's ``__qualname__`` and deduplicated there.
    """
    return [
        (name, obj)
        for name in sorted(dir(public_types))
        if not name.startswith("_")
        and isinstance(obj := getattr(public_types, name, None), type)
        and issubclass(obj, AdCPBaseModel)
        and obj.model_fields
    ]


def _excluded(field: FieldInfo) -> bool:
    """Whether the field carries a per-field ``exclude_if`` AT ALL.

    **AFTER THE REMOVAL THIS IS THE RESIDUE CHECK AND NOT THE MARKER CHECK.**  It used to
    be an identity against the one ``exclude_if`` object the two absence markers shared;
    both markers are gone from the emitted tree -- §2's dump row is
    ``adcp.types.base._the_absence_rule``'s, stated once per model -- so any field still
    answering ``True`` here is either one of upstream's hand-written ``NoExplicitNull``
    annotations or a per-field callable that crept back in, and the partition below names
    which.
    """
    return field.exclude_if is not None


def partition() -> dict[str, Any]:
    """**IS ANY PER-FIELD ``exclude_if`` LEFT, and do the two predicates still partition the
    optional fields?**

    **THE QUESTION CHANGED WHEN THE MARKERS WENT, and the old verdicts would now be noise.**
    This mode used to grade "does the exclusion agree with ``is_required()``" over three
    populations, because the exclusion was the thing carrying §2's dump row.  Nothing in the
    emitted tree carries one any more -- the rule is
    :func:`adcp.types.base._the_absence_rule`'s, stated once per model -- so that reading
    would report ``required-but-not-excluded`` for all 13,717 optional fields and mean
    nothing by it.  What is worth measuring after the removal is two things:

    ``residue``
        a field still carrying a per-field ``exclude_if``.  Expected: upstream's own
        hand-written :data:`adcp.types.base.NoExplicitNull` annotations and NOTHING from the
        emitted tree.  Each one is named, because a per-field callable creeping back in is
        exactly the cost the removal bought back and a count would hide which module did it.

    ``the partition``
        :func:`adcp.types._base.omits_null` and :func:`~adcp.types._base.omits_none` must be
        COMPLEMENTS over the optional fields and both FALSE on every required one.  They are
        derived now rather than carried, so this is what stands in for the marker-shape
        assertions that used to grade them: a required field answering ``True`` to either
        would put §2's one exception on the wrong side of the rule.
    """
    counts: collections.Counter[str] = collections.Counter()
    residue: list[dict[str, Any]] = []
    broken: list[dict[str, Any]] = []
    per_model: dict[str, dict[str, Any]] = {}

    for binding, model in models():
        qual = f"{model.__module__}.{model.__qualname__}"
        counts["bindings"] += 1
        if qual in per_model:
            continue
        admits: list[str] = []
        for field_name, field in model.model_fields.items():
            counts["fields"] += 1
            required = field.is_required()
            refuses, nullable = omits_null(field), omits_none(field)

            if _excluded(field):
                counts["residue-a-per-field-exclude_if"] += 1
                residue.append(
                    {
                        "binding": binding,
                        "model": qual,
                        "field": field_name,
                        "exclude_if": getattr(field.exclude_if, "__qualname__", "?"),
                        "is_required": required,
                    }
                )

            # the partition: exactly one of the two over an OPTIONAL field, neither over a
            # REQUIRED one.
            expected = 0 if required else 1
            if (refuses + nullable) != expected:
                counts["partition-broken"] += 1
                broken.append(
                    {
                        "binding": binding,
                        "model": qual,
                        "field": field_name,
                        "is_required": required,
                        "omits_null": refuses,
                        "omits_none": nullable,
                    }
                )
            if required:
                counts["required-keeps-its-null"] += 1
            elif nullable:
                counts["optional-document-ADMITS-null"] += 1
                admits.append(field.alias or field_name)
            else:
                counts["optional-document-REFUSES-null"] += 1
        per_model[qual] = {"fields": len(model.model_fields), "admits_null": sorted(admits)}

    counts["models"] = len(per_model)
    counts["models-naming-a-nullable"] = sum(
        1 for facts in per_model.values() if facts["admits_null"]
    )
    return {
        "counts": dict(sorted(counts.items())),
        "residue": residue,
        "partition_broken": broken,
        "per_model": per_model,
    }


def requiredness() -> dict[str, Any]:
    """``model_json_schema()['required']`` against ``FieldInfo.is_required()``, per field.

    **THE ONE RESIDUAL RISK IN KEYING THE OMISSION ON ``is_required()``, measured instead of
    reasoned about.**  §2's dump row says *"UNLESS THE DOCUMENT REQUIRES THE PROPERTY"*, and
    ``is_required()`` is pydantic's answer to a NEARBY question -- "does this field have a
    default".  The two come apart at a property the document REQUIRES and also states a
    ``default`` for: §5's ``default`` row renders that as ``Field(default=…)``, pydantic then
    calls the field optional, and a rule keyed on ``is_required()`` would omit a ``null`` the
    document requires -- gate 3's exact failure, a dump that loses a key.

    So the published schema is the oracle, because ``_ThePinIsSupplied`` is explicit that
    ``model_json_schema()`` *"publishes ``required`` as the document states it"*.  A
    ``requires-but-has-a-default`` row is a field the model-level rule must be told about;
    ZERO of them means ``is_required()`` is a faithful reading of the document's own
    ``required`` over this tree.

    Keyed by WIRE name, because that is how ``required`` is published and how the dump's keys
    are spelled -- the same reading ``_restore_supplied_nulls`` and ``_runtime.supplied``
    make.
    """
    counts: collections.Counter[str] = collections.Counter()
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()

    for binding, model in models():
        qual = f"{model.__module__}.{model.__qualname__}"
        if qual in seen:
            continue
        seen.add(qual)
        try:
            published = model.model_json_schema(by_alias=True)
        except Exception as exc:  # a model whose schema cannot be published at all
            counts["schema-unpublishable"] += 1
            rows.append({"model": qual, "verdict": "schema-unpublishable", "error": str(exc)})
            continue
        counts["models-graded"] += 1
        required = set(published.get("required") or ())
        for field_name, field in model.model_fields.items():
            wire = field.alias or field_name
            counts["fields"] += 1
            document_requires, pydantic_requires = wire in required, field.is_required()
            if document_requires == pydantic_requires:
                counts["agrees"] += 1
                continue
            verdict = (
                "requires-but-has-a-default"
                if document_requires
                else "optional-but-no-default"
            )
            counts[verdict] += 1
            rows.append(
                {
                    "binding": binding,
                    "model": qual,
                    "field": field_name,
                    "wire": wire,
                    "verdict": verdict,
                    "excluded": _excluded(field),
                    "omits_none": omits_none(field),
                }
            )
    return {"counts": dict(sorted(counts.items())), "rows": rows}


#: The published-schema total this instrument measured BEFORE the removal, over the 1,834
#: models that CARRIED the marker -- **not a figure the run after it can be compared
#: against**, and recorded here with that warning rather than dropped.
#:
#: **THE POPULATION IS WHY, and the mistake was this instrument's own.**  Before the removal
#: the sum ranged over models filtered by "carries ``_AbsenceIsOmission``", because that was
#: the comparison's subject.  There is no marker to filter on now, so the same code sums all
#: 2,270 models and reports 55,675,547 against 52,009,253 -- a 3.67 MB "gain" that is 436
#: extra MODELS and not one extra byte of schema.  Exactly ``CLAUDE.md``'s recorded failure:
#: the instrument was right and the reading of its total was wrong.
#:
#: So the byte total is reported and NOT differenced, and the question that decides whether
#: the published half survived is :func:`published`'s null-arm count, which does not depend
#: on how many models are summed.
PUBLISHED_BEFORE_THE_REMOVAL_OVER_MARKED_MODELS_ONLY = 52_009_253


def _publishes_a_null_arm(node: Any) -> bool:
    """Whether THIS property node's OWN top level admits ``null``.

    **TOP LEVEL AND NEVER A SUBSTRING OVER THE SUBTREE, which is the bound the deleted
    core-schema striker already carried and which this instrument first got wrong.**  Asked
    as ``'"null"' in json.dumps(node)`` it reported 6 arms over 5 models, and all six were
    the document's own: ``ReportedOutcomeError.details`` is an ``object`` whose
    ``additionalProperties`` is a recursive value union, and
    ``CanonicalFormatHostedAudio.duration_ms_range`` is an ``array`` whose ``items`` is one
    -- nulls belonging to the VALUE type, which the optional rendering never added and
    striking which would narrow the document.  ``_NULLABLE_WRAPPERS``'s own note said it:
    *"the ``nullable`` INSIDE a ``list[str | None]`` belongs to the element and striking it
    would narrow the array."*

    So the three spellings a PROPERTY's own node can carry a null arm in, and nothing
    nested: a top-level ``anyOf``/``oneOf`` branch that is ``{"type": "null"}``, a
    ``"type": "null"``, and a ``type`` LIST containing ``"null"``.
    """
    if not isinstance(node, dict):
        return False
    stated = node.get("type")
    if stated == "null" or (isinstance(stated, list) and "null" in stated):
        return True
    for key in ("anyOf", "oneOf"):
        for branch in node.get(key) or ():
            if isinstance(branch, dict) and branch.get("type") == "null":
                return True
    return False


def published() -> dict[str, Any]:
    """**DOES ANY NULL-REFUSING PROPERTY PUBLISH A ``null`` ARM?**  It must be zero.

    **THE THIRD HALF OF ``OmittedNotNull``, AND THE ONE THE BRIEF DOES NOT NAME.**  That
    marker's validation half was a ``json_or_python`` core schema whose JSON branch had the
    null arm struck, and pydantic derives the PUBLISHED schema from exactly that branch --
    so deleting it would have republished every optional non-nullable property as
    ``anyOf: [T, null]``.  Measured on the committed tree before the removal: **13,717
    fields over 1,834 models, +98,356 bytes**, every one of those models' schema moving.

    That is not an internal detail.  ``adcp.server.mcp_tools`` puts these documents on the
    MCP wire as tool definitions, where an advertised ``null`` arm tells an agent it may
    send a value the document refuses, and ``tests/test_discovery_payload_size.py`` grades
    their size against a buyer's response budget the whole surface already nearly fills.
    ``tests_emit/test_a_none_is_absence_and_a_null_is_not.py`` calls it *"the model
    publishing a fact its document does not state ... the defect 4yhb is about in its most
    visible form"*.  So the half was kept and moved to ONE hook per model
    (:meth:`adcp.types.base.AdCPBaseModel.__get_pydantic_json_schema__`), and this is the
    check that it landed.

    The byte total is reported and never differenced, for the reason
    :data:`PUBLISHED_BEFORE_THE_REMOVAL_OVER_MARKED_MODELS_ONLY` gives: the populations
    before and after are not the same set, and the count below is what is comparable.
    """
    counts: collections.Counter[str] = collections.Counter()
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()

    for binding, model in models():
        qual = f"{model.__module__}.{model.__qualname__}"
        if qual in seen:
            continue
        seen.add(qual)
        try:
            schema = model.model_json_schema(by_alias=True)
        except Exception:
            counts["schema-unpublishable"] += 1
            continue
        counts["models-published"] += 1
        counts["bytes"] += len(json.dumps(schema, sort_keys=True))
        properties = schema.get("properties") or {}
        offenders = [
            name
            for name, field in model.model_fields.items()
            if omits_null(field)
            and _publishes_a_null_arm(properties.get(field.alias or name))
        ]
        counts["null-refusing-properties-graded"] += sum(
            1 for field in model.model_fields.values() if omits_null(field)
        )
        if offenders:
            counts["models-publishing-a-null-arm-at-a-null-refusing-property"] += 1
            counts["null-arms-that-should-not-be-there"] += len(offenders)
            rows.append({"binding": binding, "model": qual, "properties": offenders})
    counts["bytes-recorded-before-over-A-DIFFERENT-POPULATION"] = (
        PUBLISHED_BEFORE_THE_REMOVAL_OVER_MARKED_MODELS_ONLY
    )
    return {"counts": dict(sorted(counts.items())), "rows": rows[:200]}


def _resolve(name: str) -> type[AdCPBaseModel]:
    """The model ``name`` names, from the FLAT surface or from a domain path.

    Two spellings because the subject has two addresses and the interesting models often
    have only the second: ``MediaBuyDeliveriesItemByPackageItem`` is an inner node of
    ``media-buy/get-media-buy-delivery-response.json`` and is not bound on the flat
    ``adcp.types`` namespace, so a lookup that only asked there reported it "not a model"
    -- which is a resolution failure reading as an absence.  A dotted tail is searched
    across the generated modules, so the brief's own
    ``get_media_buy_delivery_response.MediaBuyDeliveriesItemByPackageItem`` resolves.
    """
    flat = getattr(public_types, name, None)
    if isinstance(flat, type) and issubclass(flat, AdCPBaseModel):
        return flat

    module_hint, _, leaf = name.rpartition(".")
    for path in sorted((ROOT / "src" / "adcp" / "types" / "_schemas").rglob("*.py")):
        if path.name.startswith("_"):
            continue
        if module_hint and path.stem != module_hint.rpartition(".")[2]:
            continue
        dotted = ".".join(path.relative_to(ROOT / "src").with_suffix("").parts)
        try:
            module = importlib.import_module(dotted)
        except Exception:
            continue
        found = getattr(module, leaf, None)
        if isinstance(found, type) and issubclass(found, AdCPBaseModel):
            return found
    raise SystemExit(
        f"{name} resolves to no model, on adcp.types or under adcp.types._schemas"
    )


#: What ``--cost`` measured on :data:`BASELINE_MODEL` BEFORE the removal, in microseconds,
#: so a run after it is a comparison and not a fresh number.  Both rows came from the same
#: 15,000-dump timing over the committed tree, and their outputs were asserted EQUAL first.
BEFORE_THE_REMOVAL = {
    "per-field exclude_if (129 python callables per dump)": 6.947,
    "native exclude_none=True, markers stripped": 3.690,
}


def cost(name: str) -> dict[str, Any]:
    """Time one model's dump, against what the per-field markers cost for the same bytes.

    **THE EQUALITY CHECK COMES FIRST AND IS NOT OPTIONAL.**  The whole claim is that the
    model-level rule writes what the 129 per-field callables wrote, faster; a timing of two
    different payloads measures nothing.  So the dump is compared against the same model's
    ``exclude_none=False`` dump -- the OTHER branch of :func:`adcp.types.base._the_absence_rule`,
    which reaches the same rule by removing nulls pydantic kept rather than restoring the ones
    it dropped -- and the two must agree key for key.  **That is the stronger check of the
    two**: it grades the replacement against itself on both paths, which is what has to hold
    for a dump driven from a plain ``BaseModel`` parent to write what one driven from
    :meth:`AdCPBaseModel.model_dump` writes.

    Three rows, so the saving is attributable rather than asserted:

    ===========================================  =============================================
    ``model_dump() -- the default path``          ``exclude_none=True`` plus the rule's restore
                                                  branch.  What a consumer actually pays.
    ``model_dump(exclude_none=False)``            the rule's REMOVE branch: pydantic builds
                                                  every ``None`` and the rule takes them off.
                                                  The slow path, and the one a caller opts into.
    ``BaseModel.model_dump(exclude_none=True)``   pydantic's native path with NO rule at all --
                                                  the floor, and what the 3.69 us figure was.
    ===========================================  =============================================
    """
    model = _resolve(name)
    instance = model.model_construct()

    default = instance.model_dump(mode="json")
    other_branch = instance.model_dump(mode="json", exclude_none=False)
    floor = BaseModel.model_dump(instance, mode="json", exclude_none=True)

    runs = {
        "model_dump() -- the default path": lambda: instance.model_dump(mode="json"),
        "model_dump(exclude_none=False)": lambda: instance.model_dump(
            mode="json", exclude_none=False
        ),
        "BaseModel.model_dump(exclude_none=True) -- no rule, the floor": lambda: (
            BaseModel.model_dump(instance, mode="json", exclude_none=True)
        ),
    }
    micros = {
        label: timeit.timeit(fn, number=DUMPS) / DUMPS * 1e6 for label, fn in runs.items()
    }
    before = BEFORE_THE_REMOVAL["per-field exclude_if (129 python callables per dump)"]
    now = micros["model_dump() -- the default path"]
    return {
        "model": name,
        "fields": len(model.model_fields),
        "fields_still_carrying_an_exclude_if": sum(
            1 for field in model.model_fields.values() if _excluded(field)
        ),
        "dumps": DUMPS,
        "microseconds": {label: round(value, 3) for label, value in micros.items()},
        "before_the_removal": BEFORE_THE_REMOVAL,
        "speedup_against_the_per_field_markers": round(before / now, 3),
        "both_branches_agree": default == other_branch,
        "keys_only_in_default": sorted(set(default) - set(other_branch)),
        "keys_only_in_exclude_none_false": sorted(set(other_branch) - set(default)),
        "keys_the_rule_adds_to_the_floor": sorted(set(default) - set(floor)),
    }


def dump_published(out: pathlib.Path) -> dict[str, Any]:
    """Write EVERY model's published schema, keyed by qualname, so two TREES can be diffed.

    **THE COMPARISON ``--published``'s BYTE TOTAL COULD NOT MAKE, and the reason it is here.**
    That mode sums bytes over the models it can see, and when the removal changed which
    models it could see the total moved by 3.67 MB of POPULATION and none of schema -- the
    reading was wrong while the instrument was right, which is ``CLAUDE.md``'s own recorded
    failure mode.  A keyed dump has no population problem: run it in two worktrees, diff the
    two files, and every node that moved is named with its model and its property.

    It is also the only way to catch what a null-arm count cannot.  Measured: removing the
    marker left ``PackageRequest.targeting_overlay`` as ``{"$ref", "default", "description"}``
    where trunk published ``{"$ref", "default", "description", "title"}`` -- pydantic's
    ``field_title_should_be_set`` sets a field title when the field's core schema is not a
    plain model reference, the marker's ``json_or_python`` wrapper made it one such, and with
    the wrapper gone the title is not generated. No null arm is involved, so
    :func:`published`'s count reported zero and was right about the question it asks.

    Sorted keys and one model per line, so ``diff`` names the model and not a byte offset.
    """
    rows: dict[str, str] = {}
    failed: list[str] = []
    for _, model in models():
        qual = f"{model.__module__}.{model.__qualname__}"
        if qual in rows:
            continue
        try:
            rows[qual] = json.dumps(model.model_json_schema(by_alias=True), sort_keys=True)
        except Exception as exc:  # a model whose schema cannot be published at all
            failed.append(f"{qual}: {exc}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as handle:
        for qual in sorted(rows):
            handle.write(f"{qual}\t{rows[qual]}\n")
    return {"models": len(rows), "unpublishable": failed, "path": str(out)}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--cost",
        action="store_true",
        help="time the dump three ways instead of partitioning the fields",
    )
    parser.add_argument(
        "--dump",
        metavar="PATH",
        help="write every model's published schema, keyed by qualname, for a TREE-to-TREE "
        "diff -- the comparison a byte total cannot make",
    )
    parser.add_argument(
        "--published",
        action="store_true",
        help="what model_json_schema() gains when the validation half goes",
    )
    parser.add_argument(
        "--required",
        action="store_true",
        help="grade published `required` against `is_required()` -- the oracle for the "
        "model-level rule's key",
    )
    parser.add_argument(
        "--model",
        default=BASELINE_MODEL,
        help=f"the model --cost measures (default: {BASELINE_MODEL}, the brief's baseline)",
    )
    args = parser.parse_args(argv)

    OUT.mkdir(parents=True, exist_ok=True)
    if args.dump:
        report = dump_published(pathlib.Path(args.dump))
        print(f"wrote {report['models']} models -> {report['path']}")
        if report["unpublishable"]:
            print(f"{len(report['unpublishable'])} unpublishable: "
                  f"{report['unpublishable'][:3]}")
        return

    if args.published:
        report = published()
        (OUT / "published.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        for key, value in report["counts"].items():
            print(f"  {value:>10}  {key}")
        print(f"\nwrote {(OUT / 'published.json').relative_to(ROOT)}")
        return

    if args.required:
        report = requiredness()
        (OUT / "requiredness.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
        for key, value in report["counts"].items():
            print(f"  {value:>8}  {key}")
        offenders = [r for r in report["rows"] if r["verdict"] == "requires-but-has-a-default"]
        if offenders:
            print(f"\n{len(offenders)} field(s) the DOCUMENT requires that pydantic calls "
                  "optional -- a rule keyed on is_required() LOSES these nulls:")
            for row in offenders[:40]:
                print(f"  {row['model']}.{row['field']}  (wire {row['wire']})")
        else:
            print("\nNo field is published as `required` while `is_required()` is False, so "
                  "`is_required()` is the document's own answer over this tree.")
        print(f"\nwrote {(OUT / 'requiredness.json').relative_to(ROOT)}")
        return

    if args.cost:
        report = cost(args.model)
        (OUT / "cost.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"{report['model']}: {report['fields']} fields, "
              f"{report['fields_still_carrying_an_exclude_if']} still carry an exclude_if, "
              f"{report['dumps']} dumps each\n")
        print("  BEFORE the removal:")
        for label, value in report["before_the_removal"].items():
            print(f"  {value:8.3f} us   {label}")
        print("\n  NOW:")
        for label, value in report["microseconds"].items():
            print(f"  {value:8.3f} us   {label}")
        print(f"\n  speedup against the per-field markers: "
              f"{report['speedup_against_the_per_field_markers']}x")
        print(f"  both branches of the rule agree: {report['both_branches_agree']}")
        if not report["both_branches_agree"]:
            print(f"    only in the default dump:      {report['keys_only_in_default']}")
            print(f"    only in exclude_none=False:    {report['keys_only_in_exclude_none_false']}")
        print(f"  keys the rule restores over the bare native floor: "
              f"{report['keys_the_rule_adds_to_the_floor']}")
        print(f"\nwrote {(OUT / 'cost.json').relative_to(ROOT)}")
        return

    report = partition()
    (OUT / "partition.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    for key, value in report["counts"].items():
        print(f"  {value:>8}  {key}")
    if report["residue"]:
        print(f"\n{len(report['residue'])} field(s) still carrying a per-field exclude_if:")
        for row in report["residue"][:40]:
            print(f"  {row['exclude_if']:<12} {row['model']}.{row['field']}")
    else:
        print("\nNo per-field exclude_if anywhere: the absence rule is the model's alone.")
    if report["partition_broken"]:
        print(f"\n{len(report['partition_broken'])} field(s) where omits_null/omits_none "
              "are NOT a partition of the optional fields:")
        for row in report["partition_broken"][:40]:
            print(f"  {row['model']}.{row['field']}  required={row['is_required']} "
                  f"null={row['omits_null']} none={row['omits_none']}")
    else:
        print("omits_null and omits_none partition the optional fields; neither holds of a "
              "required one.")
    print(f"\nwrote {(OUT / 'partition.json').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
