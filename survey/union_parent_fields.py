"""WHICH UNION PARENTS OMIT A FIELD THAT EVERY ONE OF THEIR BRANCHES STATES?

    PYTHONPATH=.:src python -m survey union_parent_fields

**THE OWNER, 2026-11-20, stating the contract rather than approving a fix:** *"We are
expected to have a union with a parent and children where each child represents one
branch... Therefore the structure where the union defines the parent and the branches are
subclasses of the parent fits this developer experience nicely."*

Four obligations follow, and CLAUDE.md carries them. A FIFTH thing a developer does is not
among them and is what this measures: having handed a payload to the parent and received a
branch, the developer holds a value typed as the PARENT and reads a field off it. Where every
branch states that field, the read succeeds at runtime and no test is red -- and a type
checker refuses it, because the parent declares nothing.

**THE POPULATION THIS EXISTS FOR, MEASURED 2026-12-12 at ac354606c.** `survey type_errors`
reported 87 `hand-written:attr-defined` errors over the shipped package, and 78 of them read
a branch field off a union parent. Grouped by the type whose attribute mypy refused, the top
five are all union parents:

    28  GetReportingStatusResponse   15 shared fields,  2 branches
    19  Result                        0 shared fields,  4 branches
    11  ReportingControlTotal         0 shared fields,  2 branches
    10  ProductFormatDeclaration     15 shared fields, 16 branches
     7  AgentReportingDestination     0 shared fields,  3 branches

`src/adcp/server/principal.py:535` reads `response.result.kind`, and all four branches of
`protocol/get-principal-response.json#/properties/result` carry `kind` while the parent
carries nothing -- so the DISCRIMINATOR the dispatch is keyed on cannot be read off the
parent type. That row is the sharpest case, because §2 calls a branch's default for its own
discriminator *"the point, not a defect"*, and a key every branch pins is the one field a
parent-typed value most obviously owes an answer for.

**WHY AN INSTRUMENT AND NOT A COUNT IN A TICKET.** The ticket that prescribed this census
(`adcp-client-python-eipx`) could name five classes from one mypy run, and five classes is a
patch while a rule is a compiler change. Those look identical in a count of errors and
opposite in consequence. `docs/plan/measurements-that-returned-the-wrong-answer.md` is the
record of guessing which one a population is.

**ONE DERIVATION OF WHO THE PARENTS ARE.** :func:`parents` groups the classes
`survey.discriminated_without_base.declared` already collects, so the set of classes this
ranges over is that instrument's and not a second walk of `adcp.types._schemas`. What is
added here is the subclass relation and the field arithmetic, neither of which that
instrument answers.

`declared` exists because `stamped`, that instrument's published reading, answers with
NAMES: the first run of this one filtered those strings for `isinstance(obj, type)` and
reported **0 union parents**, which reads as a catastrophe and was a wrong column.

**WHAT IT ANSWERED, 2026-12-12 at 97dea6ae9, and it settles the ticket: a RULE, not five
classes.** Over the 205 emitted union parents --

    151  omit a field EVERY branch states          364 fields owed in total
    108  of those omit the DISCRIMINATOR they dispatch on
    110  carry no fields of their own at all
     54  already carry every shared field

-- and of the 151, **140 are actionable** because every branch the document states is an
emitted subclass, so the intersection is over the whole choice. The other **11 NARROW the
parent**: a branch is emitted as something other than a subclass, a scalar branch lowered to
a module-level alias among them, so the intersection covers only part of the union and a
field promoted from it is not one every branch promises. That split is the reason
``branches_in_document`` is a column: without it the 11 are invisible and the figure reads
as 151 safe promotions.

Writes ``test-results/union-parent-fields/{rows.tsv,rows.json,report.txt}``.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(REPO))

#: Where this writes, beside every other instrument's artifacts.
OUT = pathlib.Path("test-results") / "union-parent-fields"


#: What the compiler installs on a class it emitted as a union PARENT. A base that merely has
#: subclasses is not one, and the difference is the whole population: read by subclass
#: relation alone this reports 443 parents, of which `TaskWorking` (8 "branches") and
#: `SignalDefinitionEnrichment` (1) carry no branch metadata at all -- the first is an
#: envelope that per-tool responses DERIVE, and a single subclass is not a choice. The fields
#: such a row reports as owed are the envelope's own, which is a different subject.
MARKS = ("_BRANCH_REASONS", "_BRANCH_DISCRIMINATOR", "_BRANCH_PRESENCE")


def parents():
    """Every emitted union parent, as ``class -> [branch class, ...]``.

    Two conditions, and each one excludes a population the other admits:

    * the class carries one of :data:`MARKS`, so it is a base the COMPILER emitted for a
      combinator rather than any class that happens to have a subclass;
    * and a branch is stamped UNDER the parent's own pointer -- parent at ``#``, child at
      ``#/oneOf/0`` -- so a class deriving the parent for an unrelated reason is not counted
      as one of its choices.

    ``__subclasses__`` answers differently depending on what has been imported, which is why
    probing one module by hand reports zero branches for a class this reports eight for.
    :func:`survey.discriminated_without_base.declared` has imported the whole tree by the
    time this is asked.
    """
    from survey.discriminated_without_base import declared

    classes = []
    for at_node in declared().values():
        for obj in at_node:
            if obj not in classes:
                classes.append(obj)
    found = {}
    for parent in classes:
        if not any(hasattr(parent, mark) for mark in MARKS):
            continue
        at = getattr(parent, "__adcp_schema__", None)
        branches = [
            child
            for child in parent.__subclasses__()
            if hasattr(child, "model_fields")
            and getattr(child, "__adcp_schema__", None) is not None
            and child.__adcp_schema__.document == at.document
            and child.__adcp_schema__.pointer.startswith(at.pointer)
            and child.__adcp_schema__.pointer != at.pointer
        ]
        if branches:
            found[parent] = branches
    return found


def rows():
    """One row per union parent: the fields every branch states, and which the parent omits.

    ``shared`` is the intersection over the branches, so a field one branch alone states is
    not counted -- a parent cannot promise what only one child keeps. ``missing`` is what a
    developer holding the parent reads and a type checker refuses.
    """
    from survey.discriminated_without_base import nodes_of

    nodes = nodes_of()
    out = []
    for parent, branches in parents().items():
        shared = set(branches[0].model_fields)
        for branch in branches[1:]:
            shared &= set(branch.model_fields)
        missing = sorted(shared - set(parent.model_fields))
        key = getattr(parent, "_BRANCH_DISCRIMINATOR", None)
        reference = getattr(parent, "__adcp_schema__", None)
        node = nodes.get((reference.document, reference.pointer)) or {}
        stated = len(node.get("oneOf") or node.get("anyOf") or ())
        out.append(
            {
                "parent": parent.__name__,
                "module": parent.__module__,
                "document": getattr(reference, "document", ""),
                "pointer": getattr(reference, "pointer", ""),
                "branches": len(branches),
                "branches_in_document": stated,
                "every_branch_is_a_subclass": bool(stated) and len(branches) == stated,
                "parent_fields": len(parent.model_fields),
                "shared_by_every_branch": len(shared),
                "missing_from_parent": missing,
                "discriminator": key or "",
                "discriminator_missing": bool(key) and key in missing,
            }
        )
    return sorted(out, key=lambda r: (-len(r["missing_from_parent"]), r["parent"]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", type=int, default=20, help="how many rows to print")
    args = parser.parse_args(argv)

    found = rows()
    owing = [r for r in found if r["missing_from_parent"]]
    keyless = [r for r in found if r["discriminator_missing"]]
    safe = [r for r in found if r["missing_from_parent"] and r["every_branch_is_a_subclass"]]
    partial = [r for r in found if r["missing_from_parent"] and not r["every_branch_is_a_subclass"]]
    fieldless = [r for r in found if r["parent_fields"] == 0]

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "rows.tsv").open("w") as fh:
        fh.write(
            "parent\tdocument\tpointer\tbranches\tbranches_in_document"
            "\tevery_branch_is_a_subclass\tparent_fields\tshared_by_every_branch"
            "\tdiscriminator\tdiscriminator_missing\tmissing_from_parent\n"
        )
        for r in found:
            fh.write(
                f"{r['parent']}\t{r['document']}\t{r['pointer']}\t{r['branches']}"
                f"\t{r['branches_in_document']}\t{r['every_branch_is_a_subclass']}"
                f"\t{r['parent_fields']}\t{r['shared_by_every_branch']}\t{r['discriminator']}"
                f"\t{r['discriminator_missing']}\t{','.join(r['missing_from_parent'])}\n"
            )
    (OUT / "rows.json").write_text(json.dumps(found, indent=1))

    lines = [
        f"emitted union parents                              {len(found)}",
        f"  omit a field EVERY branch states                 {len(owing)}",
        f"    and the omitted field is the DISCRIMINATOR     {len(keyless)}",
        f"  carry no fields at all                           {len(fieldless)}",
        f"  parent already carries every shared field        {len(found) - len(owing)}",
        "",
        f"of the {len(owing)} owing, is the intersection over EVERY branch the document states?",
        f"  yes -- every branch is an emitted subclass       {len(safe)}  <- actionable",
        f"  no  -- a branch is emitted as something else     {len(partial)}  <- promoting "
        f"narrows the parent",
        "",
        f"fields owed, summed over the {len(owing)} parents           "
        f"{sum(len(r['missing_from_parent']) for r in owing)}",
        "",
        f"the {min(args.top, len(owing))} parents owing most, with the fields they omit:",
    ]
    for r in owing[: args.top]:
        key = " [DISCRIMINATOR]" if r["discriminator_missing"] else ""
        lines.append(
            f"  {len(r['missing_from_parent']):3}  {r['parent']}  "
            f"({r['branches']} branches){key}"
        )
        lines.append(f"       {r['document']}{r['pointer']}")
        lines.append(f"       {', '.join(r['missing_from_parent'][:10])}")
    lines += [
        "",
        "by document, over the parents owing a field:",
        *(
            f"  {n:4}  {d}"
            for d, n in collections.Counter(r["document"] for r in owing).most_common(10)
        ),
    ]
    report = "\n".join(lines)
    (OUT / "report.txt").write_text(report + "\n")
    print(report)
    print(f"\nartifacts: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
