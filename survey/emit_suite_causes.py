"""Group THE EMISSION SUITE's failures by cause, from the per-subject JSON reports.

    PYTHONPATH=.:src python -m survey emit_suite_causes
    PYTHONPATH=.:src python -m survey emit_suite_causes --run test-results/emit/suite

**WHY THIS EXISTS, AND WHY ``causes`` IS NOT IT.** ``survey/causes.py`` answers the same
QUESTION for a different POPULATION: it globs ``<out>/junit/chunk-*.json`` -- a drop-in
run's layout -- and every one of its fourteen rules quotes a subject of UPSTREAM's suite
(``status`` against the protocol envelope, ``Format`` answering for the canonical
declaration, ``operation_id``, ``model_summary``, a missing drop-in dependency). Pointed at
the emission suite it claims 18 of 244 and the 18 are a FALSE POSITIVE of one rule --
``"No module named" in txt``, written for a drop-in venv missing one of upstream's imports
and matching here on ``codegen``/``tests_emit`` import failures that are a different defect
with a different owner. So the honest reading was ``INSTRUMENT-CANNOT-ANSWER`` and this
module is the tool it was waiting on.

**THE POPULATION, STATED.** Every test whose outcome is ``failed`` or ``error`` in the
pytest ``--json-report`` files an emission-suite run writes, ONE PER SUBJECT, to
``test-results/emit/suite/<subject>.json`` -- where a subject is a ``tests_emit/`` file or a
SHARD of one (``...@1/2``). It reads and it does not run: an outcome is a field, read, never
a re-run and never a guess. A subject whose report is missing or unparsable is REPORTED and
not skipped, because its tests are otherwise absent from every number here -- the shape of
defect that let a dead run read as a green one.

**A CAUSE IS A RULE OVER THE REPORT'S OWN TEXT, AND THE RULES ARE ORDERED.** First match
wins, so the table PARTITIONS: every failure lands in exactly one cause and what matches
nothing is the RESIDUE, printed with its signature because an unowned failure is the only
kind that needs a decision. Each rule carries the VERDICT its subject is owed --
``REPRODUCES``, ``RE-PIN``, ``CORRECTLY-RED``, ``REGRESSION``, ``BLOCKED-ON-OWNER`` -- for
the reason ``emit_suite_delta`` states and this table would otherwise lose: a count cannot
separate a clause that states an old spelling from a clause that has started grading what it
claims, and only the third kind blocks.

**AND THE DEEPEST FRAME IS WHOSE REPAIR IT IS.** A frame in ``codegen/`` means the compiler
produced something its own grader refuses; a frame only in ``tests_emit/`` means the CLAUSE
is the thing that moved; a frame in ``src/adcp/`` is the emitted surface. The split is
reported per cause because it is what decides whether the repair is in the emitter, in the
clause, or in neither -- and reading it off the traceback is cheaper than remembering it.

**AND WITH ``--against``, THE DIFF IS REPORTED AS TRANSITIONS AND NEVER AS TOTALS.** Given a
previous run's ``causes.json`` it names, per cause, which failures ARRIVED and which LEFT --
because the case a sum cannot see is the one that costs: a cause whose count is unchanged
while one failure left and another arrived reads as "untouched" in every total. This
repository's record is explicit about the shape -- ``BOUND`` held at 8,203 before and after
while the surface shipped a word that raised ``AttributeError``, and the row was found only by
diffing verdict TRANSITIONS. So ``HELD`` is printed as a count and ``ARRIVED``/``LEFT`` are
printed as node ids, and a cause with both is flagged ``MOVED`` however still its count.
``emit_suite_delta`` diffs the same runs' failure SETS and gives new failures a name; it does
not group by cause and does not claim to, which is why this lives here.

Writes ``test-results/emit-suite-causes/``: ``causes.txt`` (the table), ``causes.json``
(per cause: count, verdict, every nodeid, one verbatim example), ``residue.txt`` (every
unclaimed failure with its signature and the head of its longrepr), with ``--dump``
``failures.txt`` -- every failure of the population verbatim -- and with ``--against``
``transitions.txt`` and ``transitions.json``.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import subprocess
from typing import Any

OUT = pathlib.Path("test-results/emit-suite-causes")

#: Where an emission-suite run writes one JSON report per subject.
RUN = pathlib.Path("test-results/emit/suite")


def _head(run: pathlib.Path) -> str:
    """**THE COMMIT THIS PARTITION IS ABOUT, so the figure is attributable.**

    A cause table is a statement about one TREE, and the tree moves daily -- the 244 this
    module first measured went stale inside a week because a landing redistributed a ``$ref``
    arm.  A partition with no sha beside it cannot be diffed against a later one without a
    reader guessing which trees were compared, which is how a figure becomes unattributable
    even though it was correctly taken.  Reported as ``unknown`` rather than raised on,
    because a sha that cannot be read is not a reason to lose the measurement.

    **AND IT IS THE READING CHECKOUT'S HEAD, WHICH IS THE TREE THAT PRODUCED THE REPORTS ONLY
    WHEN ``--run`` IS INSIDE THIS CHECKOUT.** ``git rev-parse`` answers for the working
    directory and knows nothing about where a report directory came from, so pointed at
    another worktree's ``test-results/`` -- which is the documented way to read a run this
    checkout did not take -- a bare sha would name the WRONG tree with full confidence. That
    is this repository's own recorded failure mode one level down, so the mismatch is stated
    in the value rather than left for a reader to notice.
    """
    try:
        done = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    sha = done.stdout.strip() or "unknown"
    here = pathlib.Path.cwd().resolve()
    if not run.resolve().is_relative_to(here):
        return (
            f"{sha} -- BUT THIS IS THE CHECKOUT THAT READ THE REPORTS, NOT THE TREE THAT "
            f"PRODUCED THEM: --run is {run} and lies outside {here}"
        )
    return sha


#: ``pytest-xdist`` appends the worker's banner to every longrepr, sometimes twice, and left
#: in it becomes a SIGNATURE naming the worker rather than the fault.  Matched WITHOUT ``[``
#: so a greedy path cannot eat the next banner's ``[gw`` -- ``causes`` records both costs.
_WORKER = re.compile(r"\[gw\d+\] \w+ -- Python [\d.]+ [^\s\[]+")


def _longrepr(test: dict) -> str:
    """The whole of what a test said, across every phase, with the worker banner struck."""
    return _WORKER.sub(
        "",
        "".join(
            str((test.get(phase) or {}).get("longrepr") or "")
            for phase in ("setup", "call", "teardown")
        ),
    )


def _said(txt: str) -> str:
    """**WHAT THE TEST SAID: the ``E``-prefixed lines, and NOTHING ELSE.**

    A longrepr is the failure's message AND the test's own SOURCE -- its docstring, its
    comments, the context lines around the assertion.  A rule matched over the whole of it
    reads the clause's PROSE as evidence about the clause's FAILURE, and this is not a
    hypothetical: measured on this population, three rules mis-claimed six failures that way.

    * ``schemas/cache/3.3`` appears in ``test_a_patched_bundle_says_it_is_patched``'s
      DOCSTRING -- *"``schemas/cache/3.3``, so that is where the mechanism is read"* -- and so
      the absent-bundle rule claimed it, plus two ``test_a_record_states_one_id`` clauses and
      one of ``test_names_collision``'s.  None of the four says anything about bundle 3.3.
    * ``row says`` appears in a COMMENT -- ``# allOf row says CONJ -> ...`` -- and so the
      adapter-table rule claimed ``test_every_conjunct_contributes_every_part_of_itself``,
      whose subject is a conjunct's missing base.

    Both read as confident attributions and both were the instrument quoting the test to
    itself.  So predicates are given THIS and never the raw text; a rule that genuinely wants
    the source has the nodeid to key on instead.
    """
    return "\n".join(line for line in txt.splitlines() if re.match(r"^E(\s|$)", line))


def _sites(txt: str) -> dict[str, str]:
    """The deepest frame in each tree that matters, as ``{tree: file:line}``.

    All of them and never one: a failure whose traceback passes through the compiler AND the
    clause is a grader disagreeing with an emitter, and which of the two to repair is a
    reading of the document rather than of the traceback.  ``src/adcp/types/_base.py`` is
    excluded from the surface frame for the reason ``causes`` records -- the model
    ``__init__`` answers for 97 failures and names no caller at all.
    """
    where: dict[str, str] = {}
    for tree, pattern in (
        ("codegen", r"^(codegen/[\w/\.\-]+\.py):(\d+):"),
        ("tests_emit", r"^(tests_emit/[\w/\.\-]+\.py):(\d+):"),
        ("survey", r"^(survey/[\w/\.\-]+\.py):(\d+):"),
        ("src", r"^(src/adcp/[\w/\.\-]+\.py):(\d+):"),
    ):
        hits = [
            (f, line)
            for f, line in re.findall(pattern, txt, re.M)
            if not (tree == "src" and "types/_base.py" in f)
        ]
        if hits:
            where[tree] = f"{hits[-1][0]}:{hits[-1][1]}"
    return where


def _whose(txt: str) -> str:
    """One word for the deepest tree a failure reaches -- the repair's likely owner."""
    where = _sites(txt)
    for tree in ("codegen", "src", "survey", "tests_emit"):
        if tree in where:
            return tree
    return "neither-named"


def _signature(nodeid: str, txt: str) -> str:
    """One line naming what a failure SAID, for a reader deciding a cause.

    The last resort is the final non-empty line and not a slice by offset: slicing cut words
    in half and signed eight failures under half a sentence, which ``causes`` records.
    """
    validated = re.search(r"validation errors? for (\w+)", txt)
    if validated:
        fields = re.findall(r"^E\s+(\w[\w\.\d\[\]]*)\n(?:E\s+)?\s*(\w[^\[\n]{0,36})", txt, re.M)
        at, why = fields[0] if fields else ("?", "")
        return f"{validated.group(1)}.{at}: {why.strip()[:40]}"
    said = re.search(r"^E\s+(\w*(?:Error|Exception)(?:: )?.{0,72}|assert.{0,72})", txt, re.M)
    if said:
        return said.group(1).strip()
    lines = [line.strip() for line in txt.splitlines() if line.strip()]
    return lines[-1] if lines else "(the report carries no longrepr)"


#: The ordered rules.  ``(cause, verdict, why, predicate)`` over one failure's nodeid and the
#: whole of its longrepr; FIRST match wins, so the table partitions.  Ordered by what
#: SUBSUMES what: a missing import defeats every clause in its subject, so it is read before
#: any rule about what a clause asserts, and an absent ARTIFACT is read before any clause
#: that grades the artifact's contents.
RULES: tuple[tuple[str, str, str, Any], ...] = (
    # ---- REGRESSIONS: green at the previous run and red at this one, which is the ONLY
    # ---- verdict that blocks.  Read FIRST, because a clause that has started failing is a
    # ---- statement about a change that just landed and must not be absorbed by a standing
    # ---- cause whose quotation it happens to share.  Both were PASSING in the 244 run's own
    # ---- reports, read as a field and not inferred: that is what makes them regressions
    # ---- rather than reproductions, and the table carried REGRESSION = 0 until this run.
    (
        "stub-surface-lags-the-emitted-tree",
        "REGRESSION",
        "the .pyi mirror under src/adcp/types/domains/ advertises 11 "
        "AdCPAsyncResponseData<X>Response names the runtime module no longer binds, because "
        "the 8a91e7fd4 landing distributed the $ref arm and those 11 are among the 17 public "
        "words it removed (every one has a one-to-many row at docs/migration-from-upstream.md "
        "section 16).  GREEN BEFORE THE LANDING AND RED AFTER, read off the previous run's "
        "report.  THE GATE WAS NOT MISSING -- the stub's own header promises "
        "test_the_domain_surface.py re-derives it both ways every run, and `mypy` reports 11 "
        "attr-defined errors at the stub's line 16 -- so this is a generated artifact that "
        "was not regenerated with the emission it describes, shipped past two gates that both "
        "catch it.  CLAUDE.md's rule, at the fourth artifact to need it.",
        lambda nid, txt: "a stub advertises a name the runtime module does not bind" in txt,
    ),
    (
        "union-refusal-names-the-wrong-position",
        "REGRESSION",
        "AssetVariant's refusal reports a position that is neither the fault nor an ancestor "
        "of it, over 13 branches of core/assets/asset-union.json -- it names ('asset_type',) "
        "where the perturbed scalar is deeper, so a caller is sent to a field that is not "
        "wrong, which the clause states is worse than naming none.  GREEN BEFORE THE LANDING "
        "AND RED AFTER.  The TREE moved and not the clause: the distribution made the asset "
        "union two-level and the structural dispatch reports the outer discriminator instead "
        "of the branch's inner path.  This is adcp-client-python-4qif's subject, the repair "
        "is the two-level shape, and docs/plan/the-two-hundred-and-forty-four.md section 9f "
        "predicted it red -- correctly.",
        lambda nid, txt: nid.endswith("::test_a_union_refusal_names_the_position_it_refuses_at"),
    ),
    # ---- absent artifacts.  A root, read first: a clause cannot grade what is not there,
    # ---- and the failure is about the gap and never about the emission.
    (
        "absent-compat-module",
        "REPRODUCES",
        "src/adcp/types/compat.py is GENERATED by survey/mechanical_aliases.py and exists in "
        "no checkout and in no commit, while the adapter table declares adcp.types.compat as "
        "the module for 988 of 1,067 owed upstream spellings.  The wheel's own probe imports "
        "it at probe.py:127, so reading 8's nine clauses cascade from this one gap.",
        lambda nid, txt: (
            "No module named 'adcp.types.compat'" in txt
            or "No module named 'adcp.types._restored'" in txt
        ),
    ),
    (
        "patched-bundle-cache-is-already-applied",
        "REPRODUCES",
        "patches/8525 is already applied to the patched-bundle cache at "
        "/srv/ws/.adcp-cache/patched-bundle/109f123a..., so the clause asking for a "
        "double-application refusal AND an expiry refusal gets one message where it wants "
        "two.  The refusal names its own repair -- bind the bundle to one derivation "
        "(`for_build`) -- so the subject is the cache's lifetime and not the patch.  **THIS "
        "FAILURE HAS TWO HALVES AND SO TWO CAUSES**: its expiry half reports 'brand.json: the "
        "published bundle holds no such document', which is absent-bundle-3.3.  The rules "
        "partition, so it is counted ONCE and here, where the more precise quotation is -- "
        "ordered above the bundle rule for exactly that reason.",
        lambda nid, txt: "is already applied to" in txt,
    ),
    (
        "absent-bundle-3.3",
        "REPRODUCES",
        "a second-bundle clause ranges over an EMPTY node set and tests_emit/nodeset.py:95 "
        "refuses the vacuous assertion by name.  **THE REASON THIS RULE USED TO STATE IS "
        "FALSE AND IS CORRECTED HERE:** it read 'schemas/cache/3.3 does not exist', and "
        "that directory holds 1,770 documents and IS `fresh.PUBLISHED`.  What the clauses "
        "range over is `fresh.SECOND`, the 3.2 bundle, and the sets are empty because the "
        "3.3 pin landed without re-measuring the censuses taken under the earlier "
        "assignment -- which tests_emit/fresh.py:170-186 names as deferred.  The GROUPING "
        "was right throughout and only the stated cause was wrong, which is CLAUDE.md's "
        "instrument-right-reading-wrong failure embedded in a rule table.",
        lambda nid, txt: (
            "cache/3.3" in txt
            or "bundle 3.3" in txt
            # The same root reaching a clause that expected a DIFFERENT refusal: it wanted
            # "already states 'title'" and got "brand.json: the published bundle holds no such
            # document", because the second bundle holds no documents at all.
            or "the published bundle holds no such document" in txt
        ),
    ),
    (
        "absent-bundle-provenance",
        "REPRODUCES",
        "schemas/cache/3.2.provenance.json does not exist and no top-level *.provenance.json "
        "is tracked in the repository, so the record a bundle is supposed to be grounded by "
        "is absent.  The clause names the file it wants and the remedy is to write it.",
        lambda nid, txt: "provenance record" in txt or ".provenance.json" in txt,
    ),
    # ---- the clause calls machinery that moved.  Read before any rule about what a clause
    # ---- ASSERTS, because a TypeError at the call never reached an assertion.
    (
        "harness-api-drift",
        "RE-PIN",
        "the clause calls a codegen.harness entry point with a signature it no longer has -- "
        "check_accepts(examples=...), harness.Fixtures (the module now spells it 'fixtured') "
        "and harness/test_emit.FORMAT_STRATEGIES.  The subject is unchanged and the repair is "
        "in the call.",
        lambda nid, txt: (
            "check_accepts() got an unexpected keyword argument" in txt
            or "has no attribute 'Fixtures'" in txt
            or "FORMAT_STRATEGIES" in txt
            or "has no attribute '_digest'" in txt
        ),
    ),
    # ---- the owner's, and not this lane's.
    (
        "blocked-on-owner-upstream-sighting",
        "BLOCKED-ON-OWNER",
        "this repository cites 45 adcontextprotocol/adcp references and "
        "codegen.attribution.VERIFIED records a sighting for 10.  The remedy the clause names "
        "(survey/upstream_issues.py) runs `gh issue view` per reference and `gh auth status` "
        "reports the token invalid, so it cannot be measured here at all.",
        lambda nid, txt: (
            "has_a_sighting" in nid or "cites an upstream issue that nobody has looked up" in txt
        ),
    ),
    # ---- prose.  A large, single-mechanism family, kept whole because the repair is one
    # ---- sweep over docstrings and not 31 decisions.
    (
        "prose-names-a-moved-path",
        "RE-PIN",
        "a shipped docstring states an import path or a :role:`...` cross-reference that "
        "resolves at nothing in the tree as it stands.  Three clauses of "
        "test_prose_resolves.py; the subjects moved and the prose did not follow.",
        lambda nid, txt: nid.startswith("tests_emit/test_prose_resolves.py"),
    ),
    # ---- the grade itself.
    (
        "undeclared-approximation",
        "REPRODUCES",
        "the pair's class differs from its document and carries no DECLARATION saying so.  "
        "Every one is undeclared=fail:widened_undeclared on a oneOf, over 10 documents with "
        "core/async-response-data.json the largest at 5.  Per CLAUDE.md the defect is the "
        "missing WIDENED/NARROWED/UNDERDETERMINED declaration, never the decision.",
        lambda nid, txt: "undeclared=fail" in txt or "has_no_undeclared_approximation" in nid,
    ),
    (
        "stale-verdict-artifact",
        "REPRODUCES",
        "verify.json graded e5d638fb0+dirty and 47 commits have landed since, and "
        "verdicts.tsv holds 2,642 rows where verify.json says 2,569.  The staleness clause is "
        "REPRODUCES; the other four read their rows OUT of that stale artifact, so they are "
        "INSTRUMENT-CANNOT-ANSWER until ./verify is re-run -- a stale table cannot say "
        "whether the tree is green, which is the circular-evidence hazard CLAUDE.md records.",
        lambda nid, txt: nid.startswith("tests_emit/test_the_verdicts_are_green.py"),
    ),
    (
        "empty-node-set-refused",
        "CORRECTLY-RED",
        "tests_emit/nodeset.py refuses to pass over an EMPTY set rather than holding "
        "vacuously, and the derivation handed it nothing: patch set 9200's rewrites, the "
        "compile store's SECOND bundle, and the two union-disjointness root sets.  The clause "
        "is working exactly as designed; what is absent is the derivation's output.",
        lambda nid, txt: "empty set of nodes -- every assertion over it holds vacuously" in txt,
    ),
    # ---- the grade's own machinery.
    (
        "witness-draws-no-instance",
        "REPRODUCES",
        "accepts=no_witness: 'the construction answers no value for this node', so the pair "
        "is graded on an instance the harness could not draw.  A no_witness is not a pass and "
        "the clauses say so; the repair is in the construction, not in the class.",
        lambda nid, txt: (
            "no_witness" in txt or "the construction answers no value for this node" in txt
        ),
    ),
    (
        "renumbered-shared-pointer",
        "RE-PIN",
        "the dump-exemption table pins pointers through /definitions/Shared147, Shared758 and "
        "Shared22 and reports 'pointer does not resolve'.  CLAUDE.md records that "
        "datamodel-code-generator numbers anonymous shared definitions by traversal order, so "
        "the SUBJECT is unchanged and the NUMBER moved.  Re-pin the table; do not exempt less.",
        lambda nid, txt: (
            "pointer does not resolve" in txt
            or re.search(r"/definitions/Shared\d+/", txt) is not None
        ),
    ),
    # ---- the public surface.  Read before the speller, because a word that is ABSENT is a
    # ---- mapping question and a word that is SPELLED DIFFERENTLY is a speller question.
    (
        "name-absent-from-the-surface",
        "RE-PIN",
        "a word the clause names resolves at nothing: Format, CreativesItem, FormatFormatCard, "
        "AssetRequirementsJavaScript, LegacyBuildCreativeResponse, SlotsItem, "
        "RegistryEventPropertyCreatedProperty.  Per CLAUDE.md a name that existed before is a "
        "MAPPING question and never a rename question, and 'it does not map' is not one of the "
        "four answers -- each needs its row in the adapter table or its document named as "
        "having dropped the subject.",
        lambda nid, txt: (
            "is not exported" in txt
            or "no longer exported" in txt
            or "resolve nowhere on our surface" in txt
            or "resolves at no module" in txt
            or re.search(r"ImportError: cannot import name", txt) is not None
            or re.search(r"module '(?:adcp|test)[\w\.]*' has no attribute '[A-Z]", txt) is not None
        ),
    ),
    (
        "adapter-table-stale",
        "RE-PIN",
        "the generated join and the live bytes disagree: 241 non-bound rows read as emitter "
        "defects against 1 after a re-join, the table records restored paths the bytes do not, "
        "the derivation produces rows §12 does not carry, and the alias layer reaches names "
        "the surface does not export.  CLAUDE.md's rule: regenerate in the same change that "
        "moves an emitted name, and diff verdict TRANSITIONS rather than totals.",
        lambda nid, txt: (
            "after the re-join" in txt
            or "the table records a restored path the bytes do not" in txt
            or "the derivation produces rows" in txt
            or "aliases reaching a name the surface does not export" in txt
            or "the word is bound again, with no record of what it reaches" in txt
            or "hands back adcp.core's own object" in txt
            # **``: row says ``, WITH THE COLON, and the bug this records is worth keeping.**  A
            # bare ``row says`` matched a CODE COMMENT -- ``# allOf row says CONJ -> ...`` -- in
            # the SOURCE LISTING pytest prints above the assertion, and so claimed
            # test_every_conjunct_contributes_every_part_of_itself, whose subject is a conjunct's
            # missing base.  A longrepr is the test's source AND its message, so a marker must be
            # a quotation of the MESSAGE or it reads the clause's own prose as evidence.
            or ": row says " in txt
        ),
    ),
    (
        "speller-names-the-position-differently",
        "RE-PIN",
        "the speller's assignment differs from the spelling the clause pins -- e.g. "
        "core/postal-area.json's /anyOf/0 falls to CountrySystemValues where §4's clause "
        "expects PostalAreaCountrySystemValues, so the branch fell WITHOUT spending its "
        "ancestor segment.  Whether §4 changed or the speller regressed is the owner's read; "
        "the name_length and spell_depth instruments are what decide it.",
        lambda nid, txt: (
            nid.startswith("tests_emit/test_names_collision.py")
            or "the BRANCH fell" in txt
            or "an untitled inner node is exported under its parent's name" in txt
            or "names two declarations of one domain both want" in txt
            or "carries a digest or an index" in nid
        ),
    ),
    # ---- what the compiler emitted, structurally.
    (
        "node-emits-more-than-one-declaration",
        "REPRODUCES",
        "two classes stand at one schema node where the rule admits one -- "
        "AttestationOriginIssuer twice at core/attestation-issuer.json#/oneOf/2, "
        "adagents.json#/oneOf/1/properties/formats/items/allOf/0 declared by several, and the "
        "cross-document duplicate groups.  One node is one declaration is the rule these "
        "clauses carry, and the tree breaks it.",
        lambda nid, txt: (
            nid.startswith("tests_emit/test_one_node_is_one_declaration.py")
            or "emits_more_than_one_definition" in nid
            or "a duplicate group nobody decided" in txt
            or re.search(r"\['(\w+)', '\1'\]", txt) is not None
            or "claims_a_subject_the_bundle_gave_another_document" in nid
        ),
    ),
    (
        "union-base-or-conjunct-base-absent",
        "REPRODUCES",
        "a union emits its branch classes and no dispatching base at the union's own pointer, "
        "so isinstance(x, Parent) cannot hold -- the four obligations CLAUDE.md states as the "
        "contract, unmet.  Also the base a root name binds, the branch a payload dispatches "
        "to, and a conjunct whose base is missing from the class's bases "
        "(adagents.json#/oneOf/1/properties/formats/items/allOf/0 has no "
        "ProductFormatDeclaration among AdCPBaseModel, BranchDispatchMixin, FormatsItem, "
        "RuleBound).",
        lambda nid, txt: (
            "and no dispatching base at the union's own pointer" in txt
            or "every_conjunct_contributes_every_part_of_itself" in nid
            or "_dispatched_to" in txt
            or "union_root_emits_a_base_plus_one_subclass" in nid
            or "the_base_the_root_name_binds" in nid
            or "names_its_branches_by_index" in nid
            or "nested_union_base_of_postal_area" in nid
        ),
    ),
    (
        "emitted-source-text-pin",
        "RE-PIN",
        "the clause asserts a literal substring against the module text codegen.emit writes "
        "('class NamelessBranch0(Nameless)', 'v: float | str', 'from typing import ClassVar, "
        "Literal') and the emitter now spells it otherwise.  The subject is what the module "
        "MEANS; a substring over generated source is the most re-pinnable assertion there is.",
        lambda nid, txt: "# Generated by codegen.emit from" in txt,
    ),
    # ---- the compiler's own declared rules.
    (
        "codegen-layering-rule-violated",
        "REPRODUCES",
        "codegen's own import and purity rules are red over constraints.py, facade.py and "
        "emit.py -- the walk importing the model layer, a stage before the renderer holding a "
        "string of Python, a module outside the named set reading a declaration.  NOT A "
        "REGRESSION IN THIS WINDOW: emit-suite-delta records newly failing = 0, so all six "
        "were already red in the 264 baseline, and trunk's 123-line change to "
        "codegen/facade.py did not introduce them however suggestive the overlap looks.  "
        "Whether they regressed in some EARLIER window is unmeasured -- no baseline older "
        "than the 264 exists as an artifact.",
        lambda nid, txt: nid.startswith("tests_emit/test_import_rule.py"),
    ),
    (
        "keyword-table-not-regenerated",
        "RE-PIN",
        "docs/plan/rebuild-plan.md's generated grids are not what codegen/keywords.py "
        "generates, and a new site names keywords in a collection outside the table.  The "
        "clause names its own remedy (--write) and §3's rule that the table is the one place a "
        "keyword decision lives.",
        lambda nid, txt: nid.startswith("tests_emit/test_keywords.py"),
    ),
    (
        "type-checker-not-clean",
        "REPRODUCES",
        "mypy over the decision layer exits 1, the suppression census is red, and a consumer "
        "cannot construct or read every public model the wheel exports.  survey/type_errors.py "
        "is the instrument that partitions these by cause and by whose repair each is -- it "
        "was not run here because its population is the type errors, not the 244.",
        lambda nid, txt: nid.startswith("tests_emit/test_type_checker.py"),
    ),
    (
        "pin-and-manifest-disagree",
        "REPRODUCES",
        "media-buy/sync-catalogs-response.json#/oneOf/1 is pinned while the manifest still "
        "carries a deferred/blocked entry for it, an open branch sits on no record, and the "
        "patch set cannot account for its part of the difference.  One subject, four clauses, "
        "and the manifest is the thing that moved.",
        lambda nid, txt: (
            "sync-catalogs-response.json" in txt
            or "an open branch that is not on record" in txt
            or "in the manifest's blocked list" in txt
            or "KeyError: 'narrows'" in txt
        ),
    ),
    (
        "census-not-named-or-ratcheted",
        "CORRECTLY-RED",
        "a check pins a census as an equality beyond the ratchet, or ranges over a derived set "
        "without naming it.  These clauses grade the SUITE's own hygiene and they started "
        "grading what they claim; the repair is in the graded checks.",
        lambda nid, txt: nid.startswith("tests_emit/test_every_check_names_its_set.py"),
    ),
    (
        "clause-pins-a-pointer-the-document-lacks",
        "SUBJECT-GONE-COUNT-STALE",
        "the row claims ('core/creative-representation.json', '#/allOf/0/oneOf/0', "
        "('format_id',)) and that pointer DOES NOT EXIST in bundle 3.2: the document's "
        "allOf[0] carries one key, $ref, and no oneOf at all (read with jq over "
        "schemas/cache/3.2).  So nothing is emitted there because there is nothing there, the "
        "emitter is not at fault, and the repair is to RE-PIN the row -- not to close it, "
        "because the residue it was watching may still exist elsewhere.",
        lambda nid, txt: (
            nid.startswith("tests_emit/test_a_branch_the_document_empties.py")
            or "core/creative-representation.json#/allOf/0" in txt
        ),
    ),
    (
        "pinned-census-moved",
        "SUBJECT-GONE-COUNT-STALE",
        "the clause pins a DERIVED population as an equality -- lists of documents, of "
        "pointers, of symbols -- and the bundle or the emission moved under it.  This is the "
        "very shape test_every_check_names_its_set.py grades: a census pinned as an equality "
        "beyond the ratchet.  Each needs re-pinning with its new population STATED, because a "
        "count that moved and coverage that was lost look identical here and opposite in "
        "consequence.",
        lambda nid, txt: (
            "this row has not been measured over" in txt
            or "declared and not pinned" in txt
            or "declared and never named" in txt
            or "the cost is named" in nid
            or "rows_delta_is_reported_with_its_denominator" in nid
            or re.search(r"AssertionError: \['[\w\-/\.]+\.json'", txt) is not None
            or re.search(r"AssertionError: \[\('[\w\-/\.]+\.json", txt) is not None
            or re.search(r"AssertionError: \[\"[\w\-/\.]+\.json", txt) is not None
        ),
    ),
    (
        "format-shape-table-lags-the-formats-that-select-a-type",
        "REPRODUCES",
        "the format-shape table does not cover every format that selects a Python type: "
        "{'email', 'uuid'} are uncovered, ['uuid'] is asserted where the schema half asserts "
        "it, 'EmailAddress' is a minted symbol carrying a digest or an index, and a format "
        "beside a const raises KeyError: 'format'.  survey/format_shapes.py is the instrument "
        "whose population this is.",
        lambda nid, txt: (
            "'email', 'uuid'" in txt
            or "['uuid']" in txt
            or "'EmailAddress'" in txt
            or "KeyError: 'format'" in txt
        ),
    ),
    (
        "probe-fixture-keyword-drift",
        "RE-PIN",
        "the product and union PROBE fixtures assert which keyword refuses and in what order, "
        "and the lowering now names another: ('contains', '$ref') where the clause expects "
        "contains, 'type' where it expects minimum, int_type where it expects int_parsing, "
        "and KeyError: 'anyOf'.  The fixtures are hand-built documents, so the subject is the "
        "lowering ORDER and the clause states the old one.",
        lambda nid, txt: (
            "AssertionError: ('contains', '$ref')" in txt
            or "AssertionError: ({'type': 'string'}, 'type')" in txt
            or "AssertionError: nope" in txt
            or "KeyError: 'anyOf'" in txt
            or "this step lowers no such keyword" in txt
            or "a_ref_conjunct_becomes_a_base" in nid
        ),
    ),
    (
        "strict-validate-disagrees-with-the-document",
        "REPRODUCES",
        "the class admits or refuses something its document does not, read at the validation "
        "surface: core/budget-range.json's 'min' required at the root loc, a2ui/bound-value "
        "answering extra_forbidden on __adcp_harness__ where the document says oneOf, "
        "core/postal-area.json's consumer subclass losing its own schema, a submitted arm that "
        "DID NOT RAISE, and extra= following 'silent' rather than the base default.  Per "
        "CLAUDE.md these must be asked through strict_validate, which is what these clauses do.",
        lambda nid, txt: (
            "DID NOT RAISE" in txt
            or "'strict_validate'" in txt
            or "extra_forbidden" in txt
            or "'silent'" in txt
            or "AssertionError: core/postal-area.json" in txt
            or "AssertionError: account/get-account-financials-response.json" in txt
            or "a_root_scalar_alias_is_compiled_with_the_same_engine" in nid
        ),
    ),
    (
        "declaration-or-record-absent",
        "REPRODUCES",
        "a fact the tree states carries no RECORD of the decision behind it: a pin publishing "
        "a default its pin refuses and not on record, a patched bundle whose record is not the "
        "grounding, a judgment-table entry that names no defect and no ask, a verdict row the "
        "run did not write, and an UNDERDETERMINED root declaring and emitting.  Per CLAUDE.md "
        "the defect at each is the missing DECLARATION and never the decision.",
        lambda nid, txt: (
            "and is not on record" in txt
            or "the published bundle's own record is the grounding" in txt
            or "names_its_defect_and_its_ask" in nid
            or "the_run_writes_a_verdict_row" in nid
            or "kind='WIDENED'" in txt
        ),
    ),
    (
        "conjunct-rule-population-not-partitioned",
        "REPRODUCES",
        "the three shapes of `not` beside a conjoined type do not partition their population: "
        "('/properties/creatives/items/allOf/0', 'CreativeAsset') is claimed by both "
        "a_class_as_well and the_nodes_own_type, and a presence rule beside a conjoined type "
        "hangs on the wrong carrier.  A partition that overlaps is a rule with two readings.",
        lambda nid, txt: (
            nid.startswith("tests_emit/test_conj_rule_beside_a_type.py")
            or "claimed by both a_class_as_well" in txt
        ),
    ),
    (
        "suite-reads-the-wrong-tree-or-bundle",
        "REPRODUCES",
        "the suite's own hygiene clauses: a module under tests/ reads a bundle other than the "
        "one the tree it grades was emitted from and nothing names it, .adcp-scratch is not "
        "outside the checkout and ignored by name, and asking for a compile does not prune the "
        "store.  These are the worktree-crossing hazards CLAUDE.md and this project's memory "
        "both record, graded by name.",
        lambda nid, txt: (
            nid.startswith("tests_emit/test_scratch_is_on_disk.py")
            or nid.startswith("tests_emit/test_the_bundle_a_module_reads.py")
            or nid.startswith("tests_emit/test_the_compile_store.py")
            or "reads a bundle other than the one the tree it grades" in txt
        ),
    ),
    (
        "the-one-document-property-is-broken",
        "REPRODUCES",
        "a document emitted ALONE does not produce the text it produces emitted WITH the "
        "bundle: /oneOf/2/properties/embedding is UrlEmbedding alone and "
        "PreviewRenderUrlEmbedding in the bundle, and a DOMAIN-decided name raises KeyError "
        "for CreateContentStandardsRequestCalibrationExemplarsFailItemUrl.  A name that "
        "depends on which siblings were compiled is the renumbering hazard CLAUDE.md records, "
        "at the level of the speller rather than the generator.",
        lambda nid, txt: (
            "one_documents_module_is_the_same_text_alone" in nid
            or "the_one_document_property_holds_for_a_name_the_DOMAIN_decided" in nid
        ),
    ),
    (
        "a-reference-copies-where-it-should-import",
        "REPRODUCES",
        "a $ref binds a COPY rather than the class the target declares: "
        "formats/canonical/image.json's motion_level is <enum 'MotionLevel'> where the root "
        "enum is CreativeMotionLevel, core/format's module imports Format and does not declare "
        "it, a cross-document reference carries deprecated/description/json_schema_extra/"
        "min_length as its own FieldInfo, and identical content is not one class.  'An import "
        "and not a copy' is the rule these clauses carry.",
        lambda nid, txt: (
            "a_cross_document_reference_is_an_import_and_not_a_copy" in nid
            or "identical_content_is_one_class" in nid
            or "a_reference_to_a_root_enum_binds_the_class_and_not_a_copy" in nid
            or "still_declares_every_module_it_imports" in nid
        ),
    ),
    (
        "annotation-lands-on-the-wrong-carrier",
        "REPRODUCES",
        "a keyword is rendered against the wrong object: core/app-item.json's screenshots "
        "carries minLength where the bound belongs to the LIST and not its elements, and a "
        "mapping value reaches #/properties/scopes/additionalProperties with no instance "
        "location for its drawn key.  The annotation is present and attached one level off.",
        lambda nid, txt: (
            "an_arrays_bound_is_the_lists_and_not_its_elements" in nid
            or "a_mapping_value_has_an_instance_location_and_the_key_is_drawn" in nid
        ),
    ),
    (
        "refusal-is-raised-rather-than-reported",
        "REPRODUCES",
        "the CLI raises its refusal as a traceback instead of reporting it as a value, and an "
        "approximation minted outside the one place does not read its rung off the cell "
        "('not one of section 2's two kinds' never matched).  'A refusal is a value and no "
        "module raises or catches one' is the compiler's own declared rule.",
        lambda nid, txt: (
            "the_cli_reports_a_refusal_rather_than_raising_it" in nid
            or "an_approximation_is_minted_in_one_place" in nid
        ),
    ),
    (
        "readme-does-not-execute",
        "REPRODUCES",
        "a Python fence of the README exits 1 against the installed package "
        "('from adcp.server import ADCPHandler, serve'), paths it names resolve nowhere, and "
        "it spells placeholder import paths (adcp.types.<domain>).  Reading 8's direction: the "
        "wheel is the artifact, so a README that cannot run against it is a shipped defect.",
        lambda nid, txt: nid.startswith("tests_emit/test_readme_executes.py"),
    ),
)


def read(run: pathlib.Path) -> tuple[collections.Counter, list[tuple[str, str]], list[str]]:
    """``(outcomes, [(nodeid, longrepr)], complaints)`` over every subject's report."""
    outcomes: collections.Counter = collections.Counter()
    failures: list[tuple[str, str]] = []
    complaints: list[str] = []
    reports = sorted(run.glob("*.json"))
    if not reports:
        raise SystemExit(f"no per-subject reports under {run}; was the emission suite run?")
    for report in reports:
        try:
            tests = json.loads(report.read_text()).get("tests", [])
        except (OSError, ValueError) as why:
            complaints.append(f"{report.name} is not a readable report: {why}")
            continue
        for test in tests:
            outcomes[test["outcome"]] += 1
            if test["outcome"] in ("failed", "error"):
                failures.append((test["nodeid"], _longrepr(test)))
    outcomes["subjects read"] = len(reports) - len(complaints)
    return outcomes, failures, complaints


def classify(
    failures: list[tuple[str, str]],
) -> tuple[dict[str, list[tuple[str, str]]], list[tuple[str, str]]]:
    """``({cause: [(nodeid, longrepr)]}, residue)``.  First rule wins, so this partitions."""
    owned: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    residue: list[tuple[str, str]] = []
    for nodeid, txt in failures:
        # :func:`_said` and not ``txt`` -- see its docstring for the six mis-claims that
        # matching over the test's own source text produced.
        said = _said(txt)
        for cause, _verdict, _why, matches in RULES:
            if matches(nodeid, said):
                owned[cause].append((nodeid, txt))
                break
        else:
            residue.append((nodeid, txt))
    return owned, residue


#: The pseudo-cause the RESIDUE is carried under in a transition diff.  It is given a name
#: rather than dropped because a failure that moved OUT of a rule's claim and into the residue
#: is the most informative transition the diff can report -- the rule stopped matching, which
#: is a defect in the rule and invisible in any per-cause count.
_RESIDUE = "(residue -- no rule claims)"


def _by_cause(report: dict[str, Any]) -> dict[str, list[str]]:
    """``{cause: [nodeid]}`` out of a ``causes.json``, residue included under its own name."""
    owned = {c["cause"]: list(c["nodes"]) for c in report.get("causes", [])}
    residue = [r["node"] for r in report.get("residue", [])]
    if residue:
        owned[_RESIDUE] = residue
    return owned


def transitions(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """**THE DIFF, AS TRANSITIONS.** Per cause: what HELD, what ARRIVED, what LEFT.

    Both arguments are whole ``causes.json`` documents, so the two runs' POPULATIONS are
    diffed beside the causes -- a run that read 93 subjects where the other read 107 has lost
    14 subjects' tests from every figure below, and that has to be visible before any cause is
    read.  The verdict is carried from whichever run states it, so a cause that emptied still
    reports what it was owed.

    ``moved`` is the flag the whole function exists for: ``True`` where a cause both gained and
    lost members, INCLUDING where the two cancel and the count is identical.
    """
    was, now = _by_cause(before), _by_cause(after)
    verdicts = {cause: verdict for cause, verdict, _why, _m in RULES}
    verdicts[_RESIDUE] = "NO-RULE"

    # RULES order first, so the table reads in the order the partition is declared; then any
    # cause NEITHER run's rules placed -- today only the residue, but a cause renamed between
    # two runs would land here too, and silently dropping it would hide the rename.
    ordered = [c for c, _v, _w, _m in RULES if c in was or c in now]
    ordered += sorted((set(was) | set(now)) - set(ordered))
    rows = []
    for cause in ordered:
        mine, theirs = set(was.get(cause, ())), set(now.get(cause, ()))
        arrived, left = sorted(theirs - mine), sorted(mine - theirs)
        rows.append(
            {
                "cause": cause,
                "verdict": verdicts.get(cause, "?"),
                "before": len(mine),
                "after": len(theirs),
                "held": len(mine & theirs),
                "arrived": arrived,
                "left": left,
                "moved": bool(arrived and left),
            }
        )
    everything_was = {n for ns in was.values() for n in ns}
    everything_now = {n for ns in now.values() for n in ns}
    return {
        "before run": before.get("run"),
        "before head": before.get("head", "not recorded -- this run predates --against"),
        "after run": after.get("run"),
        "after head": after.get("head"),
        "population": {
            "before": before.get("outcomes", {}),
            "after": after.get("outcomes", {}),
        },
        "failures": {"before": len(everything_was), "after": len(everything_now)},
        "nodes arrived in the population": sorted(everything_now - everything_was),
        "nodes left the population": sorted(everything_was - everything_now),
        "causes": rows,
    }


def _transition_table(diff: dict[str, Any]) -> str:
    """The transition diff, printed so a reader can see a MOVE under a still count."""
    lines = [
        "== TRANSITIONS, not totals",
        f"   before: {diff['before run']}  @ {diff['before head']}",
        f"   after:  {diff['after run']}  @ {diff['after head']}",
        "",
    ]
    for half in ("before", "after"):
        got = diff["population"][half]
        lines.append(
            f"   {half:7s} {got.get('subjects read', '?')} subjects read, "
            f"{got.get('passed', 0)} passed, {got.get('failed', 0)} failed, "
            f"{got.get('error', 0)} error, {got.get('skipped', 0)} skipped"
        )
    lines.append(
        f"\n   failures {diff['failures']['before']} -> {diff['failures']['after']}"
        f"   ({len(diff['nodes arrived in the population'])} arrived, "
        f"{len(diff['nodes left the population'])} left)"
    )

    moved = [r for r in diff["causes"] if r["moved"]]
    still = [r for r in moved if r["before"] == r["after"]]
    lines.append(
        f"\n== {len(moved)} cause(s) MOVED (gained and lost members); "
        f"{len(still)} of them at an UNCHANGED COUNT -- the case a sum cannot see"
    )

    lines.append("\n== per cause: before -> after, held, and who moved")
    for row in diff["causes"]:
        flag = "  MOVED" if row["moved"] else ""
        if row["moved"] and row["before"] == row["after"]:
            flag = "  MOVED-AT-A-STILL-COUNT"
        lines.append(
            f"\n   {row['before']:4d} -> {row['after']:4d}  held {row['held']:4d}  "
            f"{row['verdict']:25s} {row['cause']}{flag}"
        )
        for node in row["left"]:
            lines.append(f"          LEFT    {node}")
        for node in row["arrived"]:
            lines.append(f"          ARRIVED {node}")
    return "\n".join(lines)


#: An identifier a rule's reason offers as EVIDENCE: a CamelCase class word, or a dotted
#: bundle path. A bare number is excluded -- a count in a reason is prose about a past
#: measurement and is checked by reading the run, not by matching text.
_EVIDENCE = re.compile(r"\b(?:[A-Z][a-z0-9]+){2,}\b|\b[a-z0-9-]+/[a-z0-9-]+\.json\b")


def stale_evidence(owned: dict[str, list[tuple[str, str]]]) -> list[str]:
    """Rules whose reason NAMES evidence that no failure it matched this run carries.

    **A VERDICT IS RE-MEASURED EVERY RUN AND THE SENTENCE BESIDE IT IS NOT.**  A rule holds
    a predicate, which the run grades, and a reason, which is a literal nobody grades. The
    grouping therefore stays right while its stated cause goes stale, and the stale sentence
    is what gets quoted -- a reason read as a measurement is how a wrong figure reaches a
    reader who did everything else correctly.

    Measured 2026-12-13, twice in one table:

    * ``absent-bundle-3.3`` read "schemas/cache/3.3 does not exist".  That directory holds
      1,770 documents and IS ``fresh.PUBLISHED``.
    * ``name-absent-from-the-surface`` names seven words as resolving at nothing, and
      ``Format`` and ``LegacyBuildCreativeResponse`` resolve.

    Both groupings were correct throughout; both sentences were quoted downstream as fact.
    13 of the 37 rules state a literal word list or count, so the exposure is the table's
    and not these two rules'.

    The check is deliberately narrow: an identifier a reason offers as evidence has to appear
    in the text of at least one failure that rule matched IN THIS RUN. That is a fact about
    the run and needs no second oracle. A rule matching nothing is not reported -- its reason
    describes a population this run does not have, which the count already says.
    """
    stale = []
    for cause, _verdict, why, _ in RULES:
        hits = owned.get(cause) or []
        if not hits:
            continue
        seen = "\n".join(f"{nid}\n{txt}" for nid, txt in hits)
        absent = sorted({w for w in _EVIDENCE.findall(why) if w not in seen})
        if absent:
            stale.append(
                f"{cause}: the reason names {', '.join(absent[:6])}"
                + (f" and {len(absent) - 6} more" if len(absent) > 6 else "")
                + f", which no failure of its own {len(hits)} carries -- the grouping may be"
                " right and the stated cause has gone stale"
            )
    return stale


def in_flight(run: pathlib.Path) -> str | None:
    """Why ``run`` cannot be read yet, or ``None``.

    **THE DIRECTORY IS NOT KEYED BY RUN.**  ``make emit-suite`` clears every ``.status``,
    ``.json``, ``.xml`` and ``.log``, then rewrites them as each subject finishes, so a
    reader who opens it mid-run sees the subjects that happen to have completed and nothing
    distinguishes that from a smaller suite.

    Measured 2026-12-13: a reading taken mid-run saw 115 of 120 subjects and reported 141
    failures as the total, against 192 once the run finished -- a figure wrong by a quarter,
    produced by an instrument working correctly over an incomplete input.

    ``_running`` is written at the start of the run and removed before the report, so its
    presence is the answer. Refusing beats warning: the whole value of this instrument is
    that its total can be quoted.
    """
    marker = run / "_running"
    if not marker.is_file():
        return None
    return (
        f"{run} is being written by a run that started {marker.read_text().strip()}: this "
        "directory is not keyed by run, so a reading taken here reports the subjects that "
        "happen to have finished. Wait for the run to end, or pass --run a copied directory "
        "-- scripts/suite.sh emission keeps one per run as <stamp>-emission.subjects."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", default=str(RUN), help="a run's per-subject report directory")
    parser.add_argument("--residue", type=int, default=40, help="residue signatures to print")
    parser.add_argument("--dump", action="store_true", help="write every failure verbatim")
    parser.add_argument(
        "--against",
        metavar="CAUSES_JSON",
        help="a previous run's causes.json; report the diff as TRANSITIONS, not totals",
    )
    ns = parser.parse_args(argv)
    refusal = in_flight(pathlib.Path(ns.run))
    if refusal is not None:
        print(refusal)
        return 2

    run = pathlib.Path(ns.run)
    outcomes, failures, complaints = read(run)
    owned, residue = classify(failures)
    OUT.mkdir(parents=True, exist_ok=True)

    lines: list[str] = [f"== {run}"]
    for name in ("passed", "failed", "error", "skipped", "xfailed", "xpassed", "subjects read"):
        if name in outcomes:
            lines.append(f"   {outcomes[name]:6d}  {name}")
    lines.append(
        f"   {sum(outcomes[k] for k in ('passed', 'failed', 'error', 'skipped')):6d}  collected"
    )
    for complaint in complaints:
        lines.append(f"   !! {complaint}")

    worn = stale_evidence(owned)
    if worn:
        lines.append(
            "\n== STALE EVIDENCE: a rule's reason names something its own failures do not"
        )
        lines.extend(f"   !! {line}" for line in worn)
    lines.append("\n== owned, by cause (first rule wins, so this partitions)")
    for cause, verdict, why, _ in RULES:
        hits = owned.get(cause, [])
        if hits:
            lines.append(f"   {len(hits):5d}  {verdict:17s} {cause}")
            lines.append(f"          {why}")
            whose: collections.Counter = collections.Counter(_whose(t) for _, t in hits)
            lines.append(
                "          whose: " + ", ".join(f"{w} {n}" for w, n in whose.most_common())
            )
    claimed = sum(len(v) for v in owned.values())
    lines.append(f"   {claimed:5d}  == owned, over {len([c for c in owned if owned[c]])} causes")
    lines.append(f"   {len(residue):5d}  == RESIDUE, no rule claims")

    lines.append(f"\n== RESIDUE: {len(residue)} failures no rule claims")
    whose_all: collections.Counter = collections.Counter(_whose(t) for _, t in residue)
    for where, n in whose_all.most_common():
        lines.append(f"   {n:5d}  deepest frame in {where}")
    lines.append("")
    signatures: collections.Counter = collections.Counter(_signature(n, t) for n, t in residue)
    for signature, n in signatures.most_common(ns.residue):
        lines.append(f"   {n:4d}  {signature[:110]}")
    lines.append("")
    files: collections.Counter = collections.Counter(n.split("::")[0] for n, _ in residue)
    for name, n in files.most_common(60):
        lines.append(f"   {n:4d}  {name}")

    table = "\n".join(lines)
    print(table)
    (OUT / "causes.txt").write_text(table + "\n")

    (OUT / "residue.txt").write_text(
        "\n\n".join(
            f"{'=' * 100}\n{nodeid}\n  signature: {_signature(nodeid, txt)}\n"
            f"  whose: {_whose(txt)}  frames: {_sites(txt)}\n{'-' * 100}\n{txt.strip()}"
            for nodeid, txt in residue
        )
        + "\n"
    )
    if ns.dump:
        (OUT / "failures.txt").write_text(
            "\n\n".join(
                f"{'=' * 100}\n{nodeid}\n  signature: {_signature(nodeid, txt)}\n"
                f"  whose: {_whose(txt)}\n{'-' * 100}\n{txt.strip()}"
                for nodeid, txt in failures
            )
            + "\n"
        )

    report = {
        "run": str(run),
        "head": _head(run),
        "population": "every failed/error test of an emission-suite run's per-subject JSON reports",
        "outcomes": dict(outcomes),
        "unparsable reports": complaints,
        "failures": sum(len(v) for v in owned.values()) + len(residue),
        "causes": [
            {
                "cause": cause,
                "verdict": verdict,
                "why": why,
                "count": len(owned.get(cause, [])),
                "whose": dict(collections.Counter(_whose(t) for _, t in owned.get(cause, []))),
                "nodes": [n for n, _ in owned.get(cause, [])],
                "example": (owned.get(cause) or [("", "")])[0][0],
                "example text": (owned.get(cause) or [("", "")])[0][1].strip(),
            }
            for cause, verdict, why, _ in RULES
            if owned.get(cause)
        ],
        "residue": [
            {"node": n, "signature": _signature(n, t), "whose": _whose(t)} for n, t in residue
        ],
    }
    (OUT / "causes.json").write_text(json.dumps(report, indent=2, sort_keys=False) + "\n")
    written = "causes.txt, causes.json, residue.txt"

    if ns.against:
        # The PREVIOUS run's own artifact and never a remembered figure: a transition is a
        # statement about two node SETS, and a count cannot be diffed into one.
        before = json.loads(pathlib.Path(ns.against).read_text())
        diff = transitions(before, report)
        table = _transition_table(diff)
        print("\n" + table)
        (OUT / "transitions.txt").write_text(table + "\n")
        (OUT / "transitions.json").write_text(json.dumps(diff, indent=2, sort_keys=False) + "\n")
        written += ", transitions.txt, transitions.json"

    print(f"\nwritten: {OUT}/{written}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
