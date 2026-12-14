# Python SDK Development Learnings

## BEFORE CALLING ANYTHING A DEFECT, READ THE DECISION INDEX

[`docs/plan/rebuild-plan.md` §2 → **THE DECISIONS, INDEXED**](docs/plan/rebuild-plan.md) — one
table, one line per decision, with where it is stated and what a consumer sees. **Read it first
whenever a check reports something that looks wrong.** A decision nobody can find is a decision
that gets rediscovered as a bug, and then argued about.

**THE COST OF SKIPPING IT, measured on 2026-11-13.** The first full `./verify` reported 1,907 of
2,608 pairs not passing, and **1,239 of those were decisions already taken** — 1,021 the
`None`-is-absence rule and 218 `AdCPUrl`'s accepted 2,083-character cap. All 1,239 were reported
to the owner as defects. The cap was asserted TWICE to be something he had never agreed to, while
`rebuild-plan.md` said **"`AdCPUrl` IS `HttpUrl`, AND ITS 2,083-CHARACTER CAP IS ACCEPTED"** in
bold capitals, in a file quoted from earlier in the same conversation.

So the order is: **the index, then the document, then the code.** If the index does not settle it,
the decision may genuinely be unmade — and then it is a question for the owner, not a defect to
file. And if a check reports a decision as a failure, the defect is the missing DECLARATION
(`WIDENED`, `NARROWED`, `UNDERDETERMINED`), never the decision.

## A UNION IS A PARENT AND ITS BRANCHES ARE SUBCLASSES — AT EVERY UNION, NOT MOST

**The owner, 2026-11-20, stating the contract rather than approving a fix:**

> *"We are expected to have a union with a parent and children where each child represents
> one branch. We want to be able to throw a payload at the pydantic model instantiation and
> get the class for the right branch, which would pass `isinstance` both for the branch and
> the parent union, and then be able to construct the corresponding branch. Therefore the
> structure where the union defines the parent and the branches are subclasses of the parent
> fits this developer experience nicely. And we actually follow this for all the unions. Why
> not this one?"*

So the shape is fixed and it is four obligations, not one:

1. hand a payload to the PARENT and get the right BRANCH back;
2. `isinstance(x, Branch)` holds;
3. `isinstance(x, Parent)` holds;
4. the branch is constructible on its own.

**"WHY NOT THIS ONE" IS THE WHOLE OF `adcp-client-python-lfir`.** Measured: of the bundle's
81 nodes stating a `discriminator` beside a combinator, **56 get base + children +
`_BRANCH_DISCRIMINATOR` and 25 get the children with no base.** That is one statement
rendered two ways in one bundle, and at the 25 obligations 1 and 3 are impossible —
`isinstance(x, Refine)` cannot hold because `Refine` names nothing. The 25 are not a
naming question that happens to be expensive; they are the contract above, unmet.

## A DEFAULT ON A BRANCH'S DISCRIMINATOR IS THE POINT, NOT A DEFECT

**The owner, same day, on what defaults are FOR:**

> *"For every class which represents the branch of a discriminated union, we set the field
> that discriminates it to the value for this branch. If `success` is true for the
> response-success branch, then the response-success class would have a default value of
> `status` equals `success`. This creates a nice developer experience: when you instantiate
> the model of the success response you know that `status` would be `success`. This is the
> idea for images, for assets, for formats, for pretty much everything where by
> instantiating the branch you should automatically have these values."*

So a default equal to the value the document PINS is intended, and
`adcp-client-python-0z0u`'s "invented default" reading does not reach it. **The line is not
`const` versus `default` — it is HOW MANY VALUES THE NODE ADMITS:**

| the node admits | a default is | why |
|---|---|---|
| exactly one (`const`, or a single-member `enum`) | **CORRECT, and wanted** | the value cannot differ, so nothing is decided for the caller and obligation 4 above gets easier |
| several | **A DEFECT** | the class picks one of the caller's options; a developer who sets nothing puts a value on the wire they never chose |
| none that include it | **A DEFECT** | the default is refused by the node's own keywords |

Measured over the 867 pairs `0z0u` collected: **477 are the one-value kind and are the
owner's intent**, 237 pick one of several (`collapsed-disjunction`), 145 state a value no
keyword states (`invented-value`), and 8 contradict the node outright. **So `0z0u`'s real
population is 390 and its 867 was never the defect count** — and where a branch's
discriminator carries NO default, that is a gap to fill rather than leave.

## WHAT THE SDK IS FOR, AND WHY SCHEMA-FAITHFULNESS IS NOT THE GOAL

**The owner, 2026-11-20.** *"The goal of the SDK is to make a developer's job of parsing
and representing the JSON structures in the payload easy. The schema provides the
validation rules. The SDK is generated after the schema to support the parsing and
emission of the final JSON payload. So there is no need or value in being schema faithful
if it creates inconsistent or strange SDK behaviour."*

Three things follow, and they resolve a class of question that has been reaching him one
instance at a time:

1. **Validation is `strict_validate`'s job, not the class's.** The class exists so a
   developer can construct, read and dump a payload. Where being faithful to a keyword
   would make the class awkward — a field that cannot be omitted, a default that is not a
   default, a type that is two types — **the class takes the ergonomic shape and
   `strict_validate` carries the rule.** The accepted set over DOCUMENTS is what must not
   move; the Python surface is free to be pleasant.

   **BUT THIS IS NOT A LICENCE TO DECLARE INSTEAD OF COMPOSE, AND IT HAS BEEN READ AS ONE.**
   The owner, 2026-12-08: *"I am telling the sequence: collect types, define each, compose
   more complex types out of the simpler ones. Done. What is so fucking hard about it?"* —
   and, on `RootModel` and on a bare `dict` reaching the surface, *"We collect all the types
   variety, define them and reuse. It is actually part of the documentation and approach."*
   That sequence is architecture **§3a**: collect L0, then L1, then L2, then L3, each layer's
   identity computed over the entries beneath it. **An `Approximation` is for a fact NO
   CARRIER CAN STATE** — `Reason.THE_CARRIER_CANNOT_STATE_THE_KEYWORD`, a `pattern` pydantic
   refuses to attach to a URL type. **It is not for a type nobody composed**, and where the
   bundle holds the pieces, composing is the answer and declaring is the defect. A
   declaration standing in for a composition reads as *recorded, therefore handled*, which is
   exactly why such declarations survive.

   **MEASURED, so the size of the misreading is on the record.** `survey/approximation_reasons`
   over the 3.3 emission: 1,208 approximations, and **458 of the 496 WIDENED (92 %) are `if`**,
   over 147 documents — a conditional pinning a key, which is a discriminated union this
   compiler declines to build. `survey/dict_positions`: **1,700 of 22,762 fields carry a
   `dict`**, 1,517 of them `dict[str, Any]`, all of them one disagreement inside the
   `additionalProperties` cell (a mapping is a class with zero declared fields, and
   `extra="allow"` gives both the model and the extensibility). The ~706 NARROWED on
   `format`/`maxLength`/`minLength` are the opposite case and are the owner's own intent —
   the URL-carrier ruling. **`RootModel` is refused outright**: it cannot be extended and
   cannot carry `extra="allow"`.

   Before accepting, defending or adding any approximation: ask whether the bundle's own
   collected types compose the answer. If they do, the declaration is the defect.
2. **A test that grades wire behaviour must go through `strict_validate`.** It is the new
   surface. A test asserting a validation rule against a bare constructor or a bare
   `model_dump` is asking the wrong object, and where two such tests disagree the answer
   is usually that neither is the question — ask `strict_validate`.
3. **The schema is not sacred and CAN BE PATCHED.** Where the bundle is internally
   inconsistent, `patches/` is the answer and making the documents consistent is
   preferred over carrying the inconsistency into the types. A divergence between two
   halves of the bundle is a bundle defect, not a compiler obligation.

**AND A FIELD NO DOCUMENT STATES IS NOT THE SDK'S TO CARRY.** The owner, same day, on
`reporting_webhook.operation_id`: *"Schema doesn't have this, therefore SDK cannot be using
it."* Where the pinned bundle dropped a property, the kept machinery that requires it is
what changes — not the types, and not a declaration excusing the gap.

**THE RULE STANDS AND ITS WORKED EXAMPLE HAS EXPIRED: BUNDLE 3.3 STATES `operation_id`
AGAIN.** Measured on `schemas/cache/3.3`'s `core/reporting-webhook.json`: `operation_id` is
present with `x-added-in: 3.3.0` and `pattern: ^[A-Za-z0-9_.:-]{1,255}$`, `authentication`
has left `required`, `signing_profile` has arrived, and the root gained
`not: {required: [authentication, signing_profile]}`. So the field IS the SDK's to carry on
3.3, the machinery removed under the old reading has to come back, and the ~25 tests reading
`operation_id` off `model_extra` are reading the wrong place. **The rule did not change — its
premise did**, which is the hazard worth taking from this: a ruling quoted with a worked
example outlives the example, and the next reader applies the conclusion to a document that
no longer matches. Check the pinned bundle before invoking this paragraph.

## **NEVER RUN A SUITE BY HAND — `make` IS THE ONLY WAY TO RUN QUALITY IN THIS PROJECT**

**`pytest` IS NOT HOW YOU MEASURE THIS REPOSITORY. NOT ONCE, NOT "JUST THIS FILE", NOT TO CHECK
SOMETHING QUICKLY.** The targets exist, they keep their runs, and they print the answer:

| ask | command |
|---|---|
| the three suite figures, from the kept runs | `make suites` |
| every kept run, oldest first, **with the delta** | `make suites-history` |
| run harness + emission + SDK, keep the runs, print the table | `make suites-run` |
| the whole rebuild: emit, the naming layer in order, then the three suites | `make regenerate` |
| the local gate: lint, every type-check contract, tests, generated-code validation | `make ci-local` |

**`make suites-run` IS LABELLED "THE ONE COMMAND" IN THE MAKEFILE ITSELF.** It stamps the run with the
commit and a `-dirty` marker, writes a record per suite into `test-results/runs/`, and prints the table.
`make suites` then answers from those records without running anything, and `make suites-history` shows
the progression across every run that was ever kept.

**A BARE `pytest` PRODUCES A NUMBER AND DESTROYS THE RECORD.** It writes no run record, so `make suites`
cannot see it, `make suites-history` cannot place it, and the next reader cannot tell which commit or
which bundle it measured. Then the figure has to be re-derived by grepping a log tail, which is how a
session spends hours assembling by hand the table a target already prints — measured over one session:
four full hand-run passes, each 24 minutes, each reported from `tail` and `grep -c`, producing exactly
the three numbers `make suites` prints from disk in a second.

**IT IS ALSO HOW A FIGURE GOES STALE WITHOUT ANYONE NOTICING.** A hand-run SDK pass taken before three
commits landed was quoted as current for the rest of the session, because nothing in a text file records
what it was a function of. The run record does: the stamp carries the commit and the dirty flag, which is
the whole reason the target writes one.

**SO THE ORDER IS: `make suites-run` TO MEASURE, `make suites` TO READ, `make suites-history` TO COMPARE.**
If you find yourself typing `python -m pytest`, you have left the tooling and the result does not count.
A single node id while debugging one failure is the one exception, and it is not a measurement — it is a
probe, and it never goes in a report.

## NEVER INSPECT THIS CODEBASE WITH AN AD-HOC SCRIPT — CALL AN INSTRUMENT

**`python -m survey` IS THE INDEX AND ITS FIRST LINE IS THE RULE:** *"40 instruments. Call
one rather than writing a script."* Each takes a common entry point, each writes its
artifacts under `test-results/`, and each states the population it ranges over. Read the
artifact; do not re-derive the answer in a heredoc.

**THE OWNER, 2026-11-22, after the seventh wrong figure in one session:** *"DO NOT SCAN
WITH AD-HOC TOOLS. This is a repeating pattern. You build ad-hoc script. It is wrong. And
you catch it later. Instead: has to be a tool with the common entry point, common way to
report artifacts, and you then read the artifacts."*

**THE COST, MEASURED. Every row is an ad-hoc script that returned a confident wrong number,
and an instrument that already existed and would have been right:**

| the ad-hoc answer | the truth | the instrument that knew |
|---|---|---|
| 14,662 nested unions | **503** | `catalogue.stating` is the population; `rglob` counts `bundled/` twice |
| `format: YYYYMMDD` is a schema defect | **example data** — a naive walk descended into `examples` | `format_shapes`, and `bundle.nodes_at` never descends there |
| 27 public names lost | a per-module sum **double-counting** `_flat` against its domain | `class_signatures` — *"every published BINDING, not every class"* |
| `_OWNED` duplicates the alias table | **14 %** overlap; they are different subjects | `collapse` — words upstream keeps apart that one object answers |
| 3,775 names unresolved | over **11,710** collected against **939** published | `blocking_names` — *"upstream's published surface against ours"* |
| one-to-many is 0, then 320 | **16** over the unresolved, **366** over `BOUND` — two populations | `collapse`, which states its own population |
| nine residual modules, 14,722 lines | **three were never residue**; 99.3 % of the lines were the mis-scan | `class_signatures`, and `python -m survey` lists a SECOND alias generator |
| `AdCPBaseModel` declared twice | one lineage — `_base` DERIVES from `base` | reading the MRO, which `arch_audit` does from the AST |

**AND THE SECOND GENERATOR IS THE WARNING THE OTHERS ONLY ILLUSTRATE.** A scan keyed on
`adapter_surface.py`'s header string concluded `legacy_names.py` was hand-written residue.
It is generated — by `survey/emit_legacy_names.py`, over a **12,468-row** table, which
`python -m survey` lists by name. A grep for one producer's signature cannot find the
producers it does not know about; an index of instruments can.

<!-- GENERATED by survey/instrument_map.py -- do not edit between the markers -->

**79 INSTRUMENTS, AND THE QUESTION EACH ONE ANSWERS.** Generated by `python -m survey instrument_map` and gated by
`tests/test_instrument_map_is_current.py`, so this list cannot go stale without a test going red.

**RUN ONE THROUGH THIS WORKTREE'S OWN ENVIRONMENT**, or it may measure a sibling checkout's `adcp`:

    eval "$(scripts/worktree_env.sh --export)"
    python -m survey <name>

`PYTHONPATH=.:src` fixes the in-process half only — a child started with `python -I` drops it and resolves
`adcp` through the shared `.venv`'s editable `.pth`, which names ONE of the nine worktrees. That is four of the
wrong figures in `docs/plan/measurements-that-returned-the-wrong-answer.md`. Read the artifact each one writes
rather than re-deriving its answer.

### WHAT DOES THE SCHEMA SAY AT THIS NODE, AND WHAT DID WE EMIT FOR IT?

| instrument | answers | needs | writes |
|---|---|---|---|
| `titled_properties` | WHICH PROPERTY POSITIONS STATE A ``title``, and what §4 would rename if it read them | `--bundle` | `test-results/titled-properties` |
| `union_parent_fields` | WHICH UNION PARENTS OMIT A FIELD THAT EVERY ONE OF THEIR BRANCHES STATES? | — | `test-results/union-parent-fields` |
| `dict_positions` | WHERE DOES A BARE ``dict`` REACH THE EMITTED SURFACE, AND WHAT DOCUMENT NODE PUT IT THERE? | — | `test-results/dict-positions` |
| `query` | Query the DOCUMENT, resolve to the emitted CLASS, and report the facts asked of each | `--bundle` | `test-results/q-0z0u.json (per its own usage text)` |
| `probe_emission` | WHAT DID THE COMPILER EMIT FOR THIS PROBE DOCUMENT, and which witness does the class refuse? | — | `test-results/probe-emission` |
| `approximation_reasons` | WHY does each approximation say it happened, and how many DISTINCT answers are there? | `--bundle` `--tree` | `test-results/approximation-reasons` |
| `absence_rule` | IS §2'S DUMP ROW A PER-FIELD FACT OR A PER-MODEL ONE, and what does the per-field one cost? | — | `test-results/absence-rule` |
| `union` | Every ``oneOf`` and every ``anyOf`` of the bundle, against the class we emit at it | `--bundle` `--tsv` | `stdout; no test-results path in the module` |
| `composites` | Every position that COMPOSES a ``$ref``, grouped by what its own text adds | `--bundle` | `stdout; no test-results path in the module` |
| `format_shapes` | Every ``format`` the bundle states, grouped by the SHAPE of the node that states it | `--bundle` | `stdout; no test-results path in the module` |
| `closed_field_lists` | Every CLOSED field-selection list the bundle states, against the properties it selects from | `--bundle` | `test-results/closed-field-lists` |
| `enum_widening` | Where a CLOSED value set or a wrapped ``format`` is wider on the class than in the document | — | `test-results/enum-widening` |
| `absence_rule` | IS §2'S DUMP ROW A PER-FIELD FACT OR A PER-MODEL ONE, and what does the per-field one cost? | — | `test-results/absence-rule` |
| `decided_key` | WHAT A DECIDED KEY DECIDES: the digest BYTES, and the GROUPS -- so an edit can be diffed | `--bundle` | `test-results/decided-key` |
| `discriminated_without_base` | Which nodes state a dispatch and which of them our tree declares a class for | — | `test-results/union-parent-fields (per its own usage text)` |
| `judgment` | Print THE JUDGMENT PASS over §3a's pending sets, and write the verdict table | — | `stdout; no test-results path in the module` |
| `duplicates` | Print THE DUPLICATE CENSUS over the emitted tree, and the decision for each group | — | `stdout; no test-results path in the module` |
| `census_rounds` | How many ROUNDS §4's domain-collision repetition takes, printed as it goes | — | `stdout; no test-results path in the module` |
| `faithful_bundle` | What the compiler does with a FAITHFUL 3.2 bundle, beside what it does with ours | — | `stdout; no test-results path in the module` |
| `invented_defaults` | **EVERY FIELD WHERE UPSTREAM'S GENERATED CLASS CARRIES A DEFAULT THE DOCUMENT DOES NOT | — | `stdout; no test-results path in the module` |
| `structural_signature` | Map upstream's classes onto ours by STRUCTURE, and record what structure cannot decide | `--bundle` | `stdout; no test-results path in the module` |

### WHICH OF UPSTREAM'S NAMES DO WE ANSWER FOR?

| instrument | answers | needs | writes |
|---|---|---|---|
| `adapter_surface` | The compatibility ADAPTER: upstream's own module paths, served from our surface | `--bundle` | `test-results/second-key` |
| `alias_surface` | Derive the alias surface: every upstream TYPE spelling, and the object of ours it names | `--bundle` | `stdout; no test-results path in the module` |
| `alias_destinations` | The upstream spellings that RESOLVE, and the emitted class each one reaches | — | `test-results/alias-destinations` |
| `published_name_gap` | Which of upstream's PUBLISHED names the mapping table answers for, and which it does not | — | `test-results/published-gap` |
| `blocking_names` | Upstream's published surface against ours: which of them anything actually imports | — | `test-results/missing.json (per its own usage text)` |
| `name` | Upstream's published surface against ours: every name declared in each tree | — | `test-results/extra.json (per its own usage text)` |
| `name_table` | THE N:1 NAME TABLE: every name upstream publishes for a document, against OUR class for it | — | `test-results/name-table` |
| `published_structures` | Upstream's published WORDS, indexed by the structure they were published at -- §4's seam | — | `stdout; no test-results path in the module` |
| `upstream_aliases` | **UPSTREAM'S OWN SOURCE IS THE ORACLE FOR A NAME IT BINDS RATHER THAN DECLARES.** | — | `stdout; no test-results path in the module` |
| `upstream_provenance` | Does any public name of upstream's wheel carry a schema reference? | — | `stdout; no test-results path in the module` |
| `upstream_machinery` | WHICH of upstream's `types/` files are hand-written MACHINERY, and which are LIVE | `--tree` `--wheel` | `stdout; no test-results path in the module` |
| `mechanical_aliases` | The MECHANICAL aliases: one of theirs, one of ours, schemas EQUAL -- and their entries | — | `src/adcp/types/compat.py` |
| `kind_differs` | The KIND-DIFFERS set: upstream exposes a non-class, we expose a model -- and WHOSE IS IT | — | `stdout; no test-results path in the module` |
| `collapse` | Words upstream keeps APART that our surface answers with ONE object, and which are defects | `--wheel` | `test-results/collapse` |
| `emit_legacy_names` | Write ``src/adcp/types/legacy_names.py`` from the N:1 table. One alias per name of theirs | — | `src/adcp/types/legacy_names.py` |
| `node_keyed_aliases` | THE NODE-KEYED ALIASES, and the clause that decides how many are owed | — | `upstream-flat-surface-9.6.1.txt` |
| `union_aliases` | Which published words bind a BARE UNION where a parent class exists at the same node | — | `test-results/union-aliases` |

### WHAT COLLIDES WITH WHAT, AND WHICH WORD MOVES?

| instrument | answers | needs | writes |
|---|---|---|---|
| `redundant_bases` | WHICH EMITTED CLASS NAMES A BASE THAT ANOTHER OF ITS OWN BASES ALREADY INHERITS? | `--tree` | `test-results/redundant-bases` |
| `catalogue_homes` | WHICH NAMESPACE DOES EACH CATALOGUE ENTRY LIVE IN, at every layer that has entries? | `--bundle` | `test-results/catalogue-homes` |
| `resolution` | THE RESOLUTION: one (module, attribute) per public (namespace, identifier), and the verdict | — | `test-results/resolution` |
| `name_conflicts` | The owner's three steps, as a measurement: emitted names, owed aliases, and the conflicts | — | `test-results/name-conflicts` |
| `conflict_scope` | WHICH NAMESPACE ACTUALLY HAS TO CHOOSE: bucket (ii)'s 122 shares against the live surface | — | `test-results/conflict-scope` |
| `name_length` | Why an emitted public name is LONG: an untitled inner node, or a long title | — | `test-results/name-length` |
| `spell_depth` | How much lengthening the speller ACTUALLY spends, and on what | — | `test-results/name-length (per its own usage text)` |
| `why_depth` | WHY each lengthened position lengthened, and whether the segments bought anything | — | `test-results/name-length (per its own usage text)` |
| `sibling_words` | For each sibling ``test_two_words_two_subjects`` calls unreachable: does UPSTREAM name it? | — | `test-results/sibling-words` |
| `keyword` | Count the enum values that collide with a reserved word or an enum PROTOCOL of an SDK target | `--bundle` | `stdout; no test-results path in the module` |

### WHAT DID THE SUITE SPEND, AND WHAT IS RED?

| instrument | answers | needs | writes |
|---|---|---|---|
| `wire_level_refusals` | WHICH FAILING TESTS PUT AN INVALID PAYLOAD THROUGH A TYPED MODEL, THEN GRADE A RESPONSE? | — | `test-results/wire-level-refusals` |
| `sdk_triage` | Attribute EVERY red of our own ``tests/`` suite to ONE named cause and ONE of four kinds | — | `test-results/sdk-triage` |
| `sdk_345_residue` | Name the cause of every red ``survey.sdk_triage`` leaves UNCLASSIFIED, and dump its text | — | `test-results/sdk-345/residue` |
| `sdk_suite_causes` | Group OUR OWN ``tests/`` suite's failures by CAUSE, and say which were red before | — | `test-results/sdk/report.json` |
| `suite_timing` | PER-FILE wall clock of a pytest run, the idle workers behind it, and the tail that bounds it | — | `test-results/suite-timing` |
| `suite_memory` | WHAT HOLDS A WORKER'S MEMORY AT ITS PEAK, attributed by the ALLOCATOR and not by ``ps`` | — | `test-results/suite-memory` |
| `suite_frames` | WHERE A RUNNING SUITE'S WORKERS ARE, sampled with ``py-spy`` and counted by FRAME | — | `test-results/suite-frames` |
| `emit_calls` | HOW MANY TIMES ONE SUITE RUN COMPILES THE BUNDLE, which layer answered, and who asked | — | `test-results/emit-calls` |
| `emit_suite_delta` | Two emit-suite runs, diffed BOTH WAYS, with every new failure given a name | — | `test-results/emit-suite-delta` |
| `causes` | Group a drop-in run's failures by CAUSE, reading pytest's own JSON report and nothing else | — | `stdout; no test-results path in the module` |
| `emit_suite_causes` | Group THE EMISSION SUITE's failures by cause, from the per-subject JSON reports | — | `test-results/emit/suite` |
| `reconcile` | Every test accounted for, upstream's suite to our pass count, as a table that ADDS UP | — | `survey/reconciliation.json` |
| `suite_attribution` | **EVERY FAILING TEST OF UPSTREAM'S SUITE, ATTRIBUTED TO A NAMED CAUSE** -- so the pass | — | `stdout; no test-results path in the module` |
| `upstream_suite` | Upstream's own test suite, run against OUR surface and against THEIRS -- two runs | — | `test-results/up (per its own usage text)` |
| `upstream_test_character` | WHAT DOES UPSTREAM'S TEST TEST? — behaviour, or their own implementation | — | `stdout; no test-results path in the module` |

### WHAT DOES A CONSUMER IMPORT, AND WHAT WOULD BREAK IF A NAME MOVED?

| instrument | answers | needs | writes |
|---|---|---|---|
| `consumer_imports` | Re-derive the consumer-import census, independently of any earlier run | — | `stdout; no test-results path in the module` |
| `import_demand` | Every ``(module, name)`` any upstream file asks of an ``adcp.types*`` path, resolved live | — | `test-results/import-demand.json (per its own usage text)` |
| `machinery_demand` | What upstream's KEPT MACHINERY imports from their generated tree, and what we resolve | — | `test-results/upstream-4ed0bce87 (per its own usage text)` |
| `migration_notes` | Partition every name consumer code imports, and grade the migration guide against it | — | `stdout; no test-results path in the module` |
| `class_signatures` | Every PUBLISHED BINDING of a tree, not every class: name -> what it is and what it points at | — | `stdout; no test-results path in the module` |
| `flat_surface_delta` | What the FLAT surface `adcp.types` gained and lost between two trees, word by word | — | `test-results/flat-surface-delta` |
| `lookup_chain` | WHICH MODULES DOES THE FACADE'S LOOKUP CHAIN CONSULT, AND WHAT DOES EACH ONE ANSWER? | — | `test-results/lookup-chain` |

### WHAT IS THE STATE OF A DECISION, AND WHAT DOES A REGENERATION COST?

| instrument | answers | needs | writes |
|---|---|---|---|
| `apply_cluster_decisions` | Apply the 88 cluster decisions to the adapter table, by BUCKET and never in bulk | — | `test-results/cluster-decisions` |
| `repin_applied_decisions` | Re-pin ``survey/cluster-decisions-applied.json`` onto the names the tree emits NOW | — | `test-results/repin` |
| `regenerate` | The drop-in tree, REBUILT from this repository and upstream's wheel -- §8a's regeneration | `--bundle` `--wheel` | `stdout; no test-results path in the module` |
| `upstream_issues` | Look up every upstream reference this repository cites, and print the registry | — | `test-results/upstream-issues` |
| `patch_acceptance` | DOES A PATCH THAT MOVES A STATEMENT PRESERVE THE DOCUMENT'S ACCEPTED SET? | — | `test-results/patch-acceptance` |
| `arch_audit` | Derive the facts the architecture audit grades, from the AST and never from prose | — | `stdout; no test-results path in the module` |
| `instrument_map` | Write THE INSTRUMENT MAP into CLAUDE.md, grouped by the QUESTION each one answers | — | `CLAUDE.md` |
| `type_errors` | Every error ``mypy src/adcp/`` reports, partitioned by CAUSE and by whose repair it is | — | `test-results/type-errors` |
| `registry_projection` | IS `adcp.types.registry` A PROJECTION OF THE CORE SCHEMA, OR ITS OWN SUBJECTS? | — | `test-results/registry-projection` |
| `openapi_decided_key` | THE OPENAPI SIDE LOWERED TO THE DECIDED KEY, so the join is an EQUALITY and not an overlap | — | `test-results/openapi-decided-key` |

<!-- END GENERATED -->

**SO THE ORDER IS: `python -m survey` to find the instrument, run it, read its artifact
under `test-results/`.** Where no instrument answers the question, the deliverable is a NEW
INSTRUMENT with an entry point and an artifact path — not a heredoc. `survey/published_name_gap.py`
is the worked example: it exists because no instrument answered "which of upstream's
published names does the table answer for", it writes `test-results/published-gap/`, and it
extracts the upstream archive there rather than into a scratch directory so a reader can
see which revision a run measured and diff two runs.

**A FIGURE WITH NO ARTIFACT IS NOT A MEASUREMENT.** Nine of the rows above reached the
owner as fact. Each was produced in a shell heredoc that left nothing behind, so nobody
could check it until a later run contradicted it — which is the whole reason `/tmp` is
forbidden for artifacts and `test-results/` is not a style preference.

**AND THE INSTRUMENT IS USUALLY RIGHT WHILE THE READING OF IT IS WRONG, which is a DIFFERENT
failure from the ad-hoc script and costs just as much.** The tool existed, it ran, and then a
column of its output was summarised into a claim it could not support. Measured over one week:

| the reading | what the artifact actually held |
|---|---|
| "the speller never lengthens for a real collision — the column is 0" | that column is `name_length`'s own RESIDUE: it attributes a name to the untitled-node shape first and reaches the collision column only if nothing else explains it, so it could never be anything but 0. The speller lengthens 218 times, 148 of them on a sibling collision |
| "0 classes sit at a composed address" | the walker found 8; the SERIALISER dropped the `unreachable` marker, so the field the question needed was not in the artifact |
| "2 of the 8 are at an unaddressable pattern key" | RFC 6901 escapes `/` as `~1` inside a token; the walker split on `/` correctly and never UNESCAPED, so it could not spell a key the document holds. The population is 6 |
| "3,145 emitted names, 437 over 30 characters" | 3,145 BINDINGS over 2,401 classes — 726 classes answer to several names, so over-30 was inflated 38% and over-40 40% |

**THE LOWEST-LEVEL CASE, and the one worth memorising because it reads as a catastrophe:**
`emit.emit(...).emitted` is keyed by **DOCUMENT** and its values are the **JSON sidecars**,
not module source. So `re.findall(r"^class ", out.emitted["adagents.json"])` answers **0** for
every document in the bundle and reads as "the emission is empty". It cost three wrong
readings in a row in one session. **To count emitted classes, write the output with
`emit.write` into a temporary tree and read `_schemas/<module>.py`** — which is exactly what
`tests_emit/test_emit.py::test_the_committed_tree_is_what_a_fresh_run_emits` already does.

So the rule has a second half: **call an instrument, and then read the artifact rather than a
summary of it — including your own summary one step earlier.** A derived column, a dropped
field, an unescaped key and a binding counted as a class are all the same mistake, and each
of them reached the owner as a figure before a later run contradicted it.

## A NAME THAT EXISTED BEFORE IS A MAPPING QUESTION, NEVER A RENAME QUESTION

**The owner, 2026-11-20, after being asked a third time to rule on a public rename:**

> *"The purpose of the SDK is one and only: help a developer work with the JSON payloads,
> validate them and emit them. That's it. How we arrange it, what schema is inside, how
> many duplicates — it is not a developer's problem. Therefore if we do not need twenty-one
> classes to represent the same thing and our emission right now is correct, then we just
> map the old twenty-one classes to whatever is equivalent today. And if there is nothing
> equivalent today, then why? Was it because it was wrong? Is it because we didn't emit? It
> is impossible that we have old names that do not map anywhere."*

So a name that used to exist and does not now is **never** a question about whether to keep
the old spelling. It is a question about what the old spelling MEANT and what holds that
meaning today. The answer has exactly four shapes, and three of them are repairs:

| the old name's subject | the answer | what changes |
|---|---|---|
| we emit it under another name | **MAP IT** | the compatibility layer gains a row; no type moves |
| we emit it, split across several names | **MAP IT ONE TO MANY** | the row names every target and says which is which |
| we fail to emit it | **A DEFECT IN THE EMITTER** | fix the emission; the name is evidence of a gap |
| no document states the subject any more | **CLOSED, WITH THE DOCUMENT NAMED** | the row records which document dropped it and when |

**"It does not map" is not one of the four.** It is the sentence that means nobody has
looked yet.

**THE TABLE ALREADY EXISTS, IT IS MANY-TO-ONE, AND IT IS HOW THE ALIAS LAYER IS
GENERATED.** `survey/adapter-surface-9.6.1.tsv` — 829 rows, 684 `BOUND` at the 2026-11-14
join, keyed `name` (upstream's) → `target` (ours), with `pairs` carrying the other upstream
names that reach the same class. Two of its own rows:

```
GetCreativeFeaturesResponse1        ->  ...GetCreativeFeaturesResponseSuccess   BOUND
GetCreativeFeaturesSuccessResponse  ->  ...GetCreativeFeaturesResponseSuccess   BOUND
```

Upstream spells one subject twice, this tree emits it once, both bind. **So the process is
already deterministic**: list upstream's classes, list ours, join into the table, write the
modules from the table. Three phases, because the two trees cannot share an interpreter,
documented at `survey/adapter_surface.py:160-175` and as a runbook in
[Regenerate the compatibility surface](docs/adapter-surface-pipeline.md). Upstream 9.6.1 is
in this repository's history at `4ed0bce87`, so phase 1 needs no wheel.

**READ THAT BEFORE TOUCHING A PUBLIC NAME, because not reading it cost a false escalation.**
On 2026-11-20 the `ejmg` patch moved `GetCreativeFeaturesResponseSuccess` to
`...Completed`; the table still named the old class from six days earlier; 21 compatibility
names stopped binding and six test modules stopped collecting. That reached the owner as a
decision about whether to keep a public spelling. **It was table staleness and nothing
else.** Re-running the join answers it. Two further errors came out of the same gap — a
brief to rebuild a table that already existed, and a one-line invocation quoted from
`aliases.py`'s header in place of the three phases, which bound fewer names and shrank the
surface.

**WHAT IS GENUINELY MISSING IS A GATE, NOT A TABLE.** Nothing fails when a `target` stops
resolving, when a class we emit has no row, or when the table is older than the emission it
describes — which is why six days of drift surfaced as a question instead of a red test.
`verdicts/name-mapping.md` is not that gate and not this table; it answers which of
upstream's names block upstream's own tests, 113 of 1,105, last measured 2026-11-12.
Regenerate in the same change that moves an emitted name, and gate the result on the
`BOUND` count: fewer than before is a surface regression however clean the diff looks.

**AND THE `BOUND` COUNT IS NOT THAT GATE EITHER. THE GATE IS "DOES ANY LIVE `__all__` NAME A
WORD THAT RAISES".** Measured 2026-11-23: a re-emission held `BOUND` at **8,203 before and
8,203 after** and shipped a public surface with a word that raised `AttributeError`. A count
cannot see it, because the count is a sum and one row left `BOUND` while another arrived. Ask
the surface instead — it is one measurement and it was never taken:

```
adcp.__all__          745 names, 0 raise
adcp.types.__all__  4,588 names, 0 raise
```

**A VERDICT WHOSE EVIDENCE IS THE GENERATED ARTIFACT SURVIVES UNTIL THE NEXT REGENERATION,
AND THEN FAILS AS SOMETHING ELSE.** That is what the 8,203 hid, and it is one row of 10,765 —
found by diffing the table's verdict **TRANSITIONS** and not its totals:

```
adcp.types.VerifyBrandClaimsResponse   BOUND-WITHOUT-A-KEY -> NO-DOCUMENT-NO-SUBJECT
```

`BOUND-WITHOUT-A-KEY` means "no key of the join reaches this word and the tree binds it
today, so the binding is kept". The thing binding it was `_adapter.py:59` — **the artifact
the join generates.** So the justification was the previous run's output, and a regeneration
is precisely the moment such a justification evaporates: the word reverts to the verdict a
key would have given it, the writer refuses it, and the hand-written `src/adcp/__init__.py`
goes on advertising it. `survey/adapter_surface.Join.asserted`'s own docstring already says
this ("for a word the ALIAS LAYER bound it answered with the artifact this join is
generating"); what was missing is that it is a LIVE hazard and not a historical one.

So: **a circular verdict is a deferred failure, and the repair is evidence that outlives the
layer** — an `ASSERTED` row naming the DOCUMENT. `brand/verify-brand-claims-response.json` is
titled "Verify Brand Claims Response (Bulk)", which is why §4 spells the `Bulk` and upstream
spells the same root without it; that sentence is true whether or not any layer exists.

**AND DIFF TRANSITIONS, NOT TOTALS, WHENEVER A GENERATED TABLE IS REGENERATED.** Over the
same run: `BOUND` unchanged, `BOUND-WITHOUT-A-KEY` 458 → 457, `NO-DOCUMENT-NO-SUBJECT`
701 → 702. Three totals moved by one and the pair is invisible in any of them; the
transition names the row.

**A MISSING TITLE IS PATCHED, NOT ARGUED ABOUT.** Measured: `GetCreativeFeaturesResponseSuccess`
became `...Completed` because `creative/get-creative-features-response.json#/oneOf/0`
states no `title`, so §4's `pascal_case(title)` had nothing to rank and the pinned `const`
won by default. Twenty-one compatibility names unbound and six test modules stopped
collecting, and the whole of it was a one-keyword hole in a document. §2 above already says
the bundle is patchable and that making the documents consistent is preferred — so **the
first move at an untitled node is a patch that states the title**, after which the emission
is correct and nothing needs an override. Reach for the naming override table only where
the document genuinely cannot carry the word.

## A BEAD'S TITLE IS WHAT GETS READ, SO A NOTE THAT REFUTES IT MUST RE-TITLE IT

**Every pick-up from the backlog owes a RE-MEASURE before anything else.** Not because
rows are sloppy — because a row's own notes can refute its own headline and the headline
is what gets handed out.

**NOTHING IN THIS REPOSITORY ENFORCES THIS, AND THAT IS THE OWNER'S RULING OF 2026-11-23:**
*"I think this doesn't belong to tests at all. Beads hygiene belongs to the skills and that's
it."* A clause in the emission suite used to grade it and is deleted;
`tests_emit/` no longer shells out to `bd` at all. **The rule is enforced at the PICK-UP, by
[`~/.claude/skills/ticket-start/SKILL.md`](file:///home/claudeuser/.claude/skills/ticket-start/SKILL.md),**
which carries the four verdicts and the re-title instruction and runs before any row is
worked. It lives here because it is a project instruction and because the measurements below
are the record — not because a gate reads it.

**MEASURED on 2026-11-20** over the open P0s. Four of about twenty already carried their
own refutation in their notes, and nobody had acted on it:

| row | its title claims | its own notes already said |
|---|---|---|
| `09ti` | 4 pairs at a pointer the harness cannot walk | cause (A) closed **twice**, at `00092b521` and `870aa806d` |
| `5c8t` | 172 failures name `status` | 172 → 30, and the `handler.py` repair, recorded |
| `zpss` | 630 divergences over 76 tools | revised to 6 over 2 |
| `82m.42` | — | *"(this row's description is retracted in its notes)"*, in the title |

And the cost was paid in the same session that measured it: `09ti` was handed to a lane
under its stale title, and the lane's first commit was the re-measure that closed half of
it. `5c8t` was handed out at 172 and closed without a fix, because all three sites it named
were already repaired or gone — `canonical_formats/projection.py` had **zero** occurrences
of `status` at any line.

So the rule is a rule and not a sweep: **a note that refutes a row's headline figure must
re-title or close the row in the same action that records the note.** A note that
supersedes a title does not move the title, and nobody reads to the end of a row before
starting work.

**AND FOUR VERDICTS, because three are not enough.** When a re-measure disagrees with a
row, say which of these it is — they have different consequences and different owners:

* **REPRODUCES** — the row's figure is trunk's figure.
* **DOES NOT REPRODUCE** — the claim is false at trunk. Close it with the measurement.
* **SUBJECT-GONE-COUNT-STALE** — a residue survives under a smaller count. **Re-pin, do
  not close.** 630 → 5 is 625 real repairs or 625 lost coverage, and those look identical
  in a count and opposite in consequence, so say which.
* **INSTRUMENT-CANNOT-ANSWER** — the row may be true or false and its own instrument
  cannot say. This is a **different defect with a different owner**: the row waits on a
  tool, not on a measurement. `fwvm`'s `blocking_names.py` reads 0/0 bare and 0/0 with
  upstream on the path, because then *both* sides are upstream — a script with no
  two-sided split cannot produce a two-sided figure however it is invoked.

## READ THE DOCUMENT THE WAY [docs/reading-a-document.md](docs/reading-a-document.md) SAYS

Eleven rules for answering "what does the schema actually say here", each with the command
that asks it and the measurement that cost something when it was skipped. Read it before
concluding anything about a node. The one that costs most often, and has cost twice:

**REQUIREDNESS IS A CONJUNCTION — never read a `oneOf` arm in isolation.** A property's
requiredness is its own node's AND every ancestor's that applies to the same instance.
`status` looks optional on a task response and is required by `core/protocol-envelope.json`
one `allOf` up; `success` looks optional on `creative/preview-creative-response.json`'s
batch arms and is required by their parent. Ask through `adcp.types._base._refuse_at`, which
resolves the conjunction and gives the same answer `strict_validate` gives, rather than
reading one node by hand.

## Type Safety & Code Generation

**Auto-generate from specs when possible**
- Download schemas from canonical source (e.g., adcontextprotocol.org/schemas)
- Generate Pydantic models automatically - keeps types in sync with spec
- Validate generated code in CI (syntax check + import test)

**Codegen variant numbering is unstable**
`datamodel-code-generator` numbers anonymous variant classes (e.g. `Assets162`,
`Idempotency3`, `Type11`) by traversal order. Adding or reordering even one
sibling schema shifts the entire numbering window — a clean re-run can produce
a 600+ file diff with zero semantic change. Treat any `git diff` on
`src/adcp/types/domains/` that consists of only `ClassNameN → ClassNameM`
renames as churn, not a schema delta, and discard it. `aliases.py` re-exports these
numbered classes under semantic names; accepting the renumber breaks the
alias layer for nothing.

**Import Architecture for Generated Types**
The type system has a strict layering to prevent brittleness:

```
domains/**/*.py (auto-generated from schemas; where every class is DEFINED,
                 and a public address: adcp.types.domains.<domain>.<schema>)
    ↓
_generated.py (internal consolidation)
    ↓
aliases.py + capabilities.py + _ergonomic.py + _forward_compat.py
    ↓
_eager.py (binds the full public surface; runs import-time patching)
    ↓
__init__.py (thin lazy facade; user-facing exports via PEP 562 __getattr__)
```

`adcp.types/__init__.py` is a lazy facade (PEP 562): `import adcp.types` is
cheap, and the generated Pydantic graph is built on first access to a type
symbol, by importing `_eager.py` (the former eager `__init__` body). The
runtime `__getattr__`/`__dir__` live under `if not TYPE_CHECKING:` so type
checkers see the surface only via the explicit `TYPE_CHECKING` re-export block
— a typo'd import is flagged, not silently typed as `object`.

`domains/` is where the generator writes, and that is the whole point: there
is no private tree behind the public one and no re-export tree in front of it,
so nothing is copied and nothing can drift. A domain path is a supported
import — reach for it when the flat `adcp.types` namespace cannot bind the
name you need, because several schemas declare it. The generated class NAMES
are still generator-derived, so a numbered name can renumber on a schema bump;
`aliases.py` is what gives those a stable spelling.

Only these modules may import from `_generated.py` — the one remaining
internal namespace, where a bare name resolves to a single winner (enforced by
`tests/test_import_layering.py`):
- `_generated.py`: Consolidates `domains/` exports into a flat namespace
- `_eager.py`: Eager realization of the public surface — binds every exported name and runs the import-time patchers (`_ergonomic`, `_forward_compat`)
- `aliases.py`: Creates semantic aliases for numbered discriminated union types
- `capabilities.py`: Re-exports `get_adcp_capabilities_response` sub-models with disambiguated names
- `__init__.py`: Public API surface (thin lazy facade)

All other source code should import from `adcp.types` (the public API), or from
a domain path when the name it needs is not bound there.

**Type Checking Best Practices**
- Use `TYPE_CHECKING` for optional dependencies to avoid runtime import errors
- Use `cast()` for JSON deserialization to satisfy mypy's `no-any-return` checks
- Add specific `type: ignore` comments (e.g., `# type: ignore[no-any-return]`) rather than blanket ignores
- Test type checking in CI across multiple Python versions (3.10+)

## Formats are addressed two ways, and the conversion is ONE-WAY

**`format_id` is the LEGACY (v1) way of addressing a format. `format_kind` is the NEW
(v2 canonical) way.** Both are stated by bundle 3.2 and both are live during the
migration window, so a class that carries only one of them is narrower than its
document. This has been explained more than once and mis-read more than once; the
measurements below are the record so it is not re-derived.

**The two addressing forms, with their documents:**

| | addresses a format by | document | state |
|---|---|---|---|
| v1, legacy | `format_id` — a structured `{agent_url, id}`, **not a string** | `core/format-id.json` ("Format Reference (Structured Object)", required `agent_url`, `id`) | `deprecated: true`, `x-removed-in: 4.0.0` at most sites |
| v2, canonical | `format_kind` + `params` | `core/product-format-declaration.json` (required `['format_kind', 'params']`, a 16-arm `oneOf`: "Image Format Declaration", "HTML5 Format Declaration", …) | live; what new products author |

`core/format.json` is the v1 named-format definition and is **`deprecated: true`** as a
whole. Its own description: *"DEPRECATED in 3.2. Legacy named-format definition retained
for older 3.x peers and list_creative_formats compatibility projections. New products and
creative agents author ProductFormatDeclaration canonical contracts instead."* It is
`$ref`-ed by 3 documents; `core/product-format-declaration.json` by 24.

**A CONSUMER DOES NOT PICK THE BRANCH AT A REFERENCE POSITION — PYDANTIC DOES.** Where a
document states the choice, the emission is a base plus one child per branch and the payload
selects: hand it to the base and the branch it satisfies is constructed. Measured, the bundle
states that choice at exactly **three** positions, and all three are emitted:

| node | union parent | children |
|---|---|---|
| `core/creative-asset.json#` | `CreativeAsset` | `V1CreativeNamedFormatReference` / `V2CreativeCanonicalFormatKind` |
| `core/creative-manifest.json#` | `CreativeManifest` | `NamedFormatManifest` / `CanonicalFormatManifest` |
| `creative/list-creatives-response.json#/properties/creatives/items` | `CreativesItem` | `ListedCreativeNamedFormatReference` / `ListedCreativeCanonicalFormatKind` |

Each is Case C — no discriminator keyword, the branch decided by `format_id` XOR `format_kind`
presence — and `isinstance` holds against the parent.

`core/product.json` states the same choice at the FIELD level with an `anyOf` over
`required: ['format_ids']` and `required: ['format_options']`, which we lower to
`RequiredGroups(groups=(('format_ids',), ('format_options',)), combinator='anyOf')` — and its
own text says *"Products MUST carry `format_ids`, `format_options`, or **both** during the 3.x
migration window."* Both is legal there.

**AND THERE IS NO UNION OVER THE TWO DEFINITIONS. `Format` NAMES THE CANONICAL ONE.** This
reverses an earlier reading in this file, which said `Format` was the union over both
addressing forms. That was right about REFERENCE positions, where the three unions above are,
and wrong about the two DEFINITION documents, which are not branches of one subject:

* measured, **no document states a `oneOf`/`anyOf` over `core/format.json` and
  `core/product-format-declaration.json`** — the union has no node to be emitted from;
* no field accepts "either definition", so a value built from such a union could be handed to
  nothing — every position takes a reference, a declaration, or an id;
* the only code that handles both is `canonical_formats/v1_to_v2.py`, which converts one into
  the other and so needs the distinction a parent would erase.

So the names follow the documents' own words:

| name | subject | the document's own statement |
|---|---|---|
| `adcp.types.core.Format` | the canonical declaration, `format_kind` + `params` | *"New products and creative agents author ProductFormatDeclaration canonical contracts instead"* |
| `adcp.types.core.LegacyFormat` | the v1 named-format definition | *"**DEPRECATED in 3.2.** **Legacy named-format definition** retained for older 3.x peers"* |

`LegacyFormat` is DERIVED and not an override: the document's `title` is "Format" and its
`description` calls it a "Legacy named-format definition", and both are the document's words.
`Format` on the canonical declaration is an ALIAS and not a class name, because that document
is titled "Product Format Declaration" and §4 forbids minting a public name no document
states — the alias layer is what serves a word that is not the document's, and upstream's own
public `Format` already means this subject.

**THE RENAME MUST BREAK, NOT REDIRECT.** The v1 definition is reachable only as `LegacyFormat`
after this, so code that meant v1 raises instead of silently retargeting to v2. A public word
that changes meaning while staying importable is the worst available outcome.

**AND `format_id` IS NOT ON A REMOVAL SCHEDULE, which is why `LegacyFormat` stays fully
supported.** Measured over the bundle: `format_ids` carries `x-removed-in: 4.0.0` at 13 sites;
`format_id` names a removal version at NONE — 9 sites say `deprecated: true` with no target
and **3 are not marked deprecated at all**. "Legacy" is the document's word for it, not a
shutdown date.

**THE CONVERSION IS ONE-WAY, AND THE REGISTRY SAYS SO NORMATIVELY.**
`registries/v1-canonical-mapping.json` ("v1 → v2 Canonical Format Mapping Registry"):

> **Direction of truth (normative).** This registry is authoritative for **v1 → v2
> projection only**. v2 → v1 projection MUST rely on `v1_format_ref` on the v2
> `ProductFormatDeclaration` — sellers assert the v1 mapping.

So:

* **id → kind is derivable.** The AAO-published registry maps v1 patterns to v2
  canonical declarations. The SDK does this at `src/adcp/canonical_formats/v1_to_v2.py`.
* **kind → id is NOT derivable** from the kind alone. It is only possible where the
  declaration itself carries `v1_format_ref` — an array of one or more `format_id`
  `{agent_url, id}` values, which the SELLER asserts. `src/adcp/canonical_formats/v2_to_v1.py`
  is that path, and without `v1_format_ref` there is no answer to invent.

**So never "normalise" a kind back to an id.** The mapping does not exist unless the
document carries it, and manufacturing one is inventing a format identity.

**And `deprecated` is metadata, not absence.** A document stating `format_ids` with
`deprecated: true` STATES the field; suppressing it from a class (`format_ids = None` at
class level) makes the class narrower than its document, which reading 1 forbids. Seven
documents state one of these fields as deprecated-but-present:
`core/product.json`, `core/package.json`, `core/placement.json`,
`core/product-filters.json`, `core/creative-filters.json`,
`core/creative-manifest.json`, `core/creative-asset.json`.

## Import-time model patches must defer their rebuild (#1694)

`_ergonomic`, `_forward_compat`, `canonical_creative` and `aliases` edit generated
models' `model_fields` at import. Never follow such an edit with
`model_rebuild(force=True)`: pydantic does not share nested `defer_build`
schemas between parents, so each forced rebuild of a request/response root
walks its whole subtree into pydantic-core — two dozen of them cost ~400 MiB
and 10 s at import on 9.3.0. Call `adcp.types.base.defer_model_rebuild(model)`
instead; the patched fields take effect on the model's first use.

A generated `class X(RootModel[A | B])` builds at the `RootModel[...]`
expression, before any config `X` declares. Generated composing roots
therefore parametrize `adcp.types.base.AdCPRootModel` (deferred); the
post-generate fixer does the rewrite. Every deferred SDK model also carries
`_DeferredValSer` placeholders (installed by `__pydantic_init_subclass__`) that
build on *instance* attribute access, which is how pydantic-core reaches a
serializer when it dumps by inference (`Any` field, `serialize_as_any`); a
subclass that overrides `__pydantic_init_subclass__` must call `super()`.
`tests/test_import_memory.py` imports
each entry module in a subprocess and fails when peak RSS exceeds its budget.

## ctx_metadata: write-only credentials prohibited

`RequestContext.metadata` is for non-secret request hints, not credentials. The
standard auth context factory adds framework fields and adopter-supplied principal
metadata. Buyer wire `context` is echoed separately; the framework does not project
it into `ToolContext.metadata`. An adopter's custom context factory or response code
can still expose secrets if it copies credentials into metadata or response context.

The dispatcher performs **best-effort key screening** at `_build_request_context`
as defense in depth against adopter mistakes. Passing this screen does not establish
that metadata is safe to expose or that it contains no credentials.
If you see a `ValueError` like `ctx_metadata may not contain credential-shaped
keys`, migrate the value to `AuthInfo.credential` or a typed credential class.

**Wrong** — credential stored in metadata; this key is rejected at dispatch:

```python
ctx = RequestContext(metadata={"upstream.api_token": secret})  # Rejected at dispatch
```

**Right** — credential stored in the typed `AuthInfo.credential` field:

```python
auth = AuthInfo(
    kind="api_key",
    key_id="kid_1",
    principal="agent.example.com",
    credential=ApiKeyCredential(kind="api_key", key_id="kid_1"),
)
ctx = RequestContext(auth_info=auth, metadata={"correlation_id": "req_xyz"})
```

The credential-shaped key suffix list is in
`adcp.decisioning.dispatch._CREDENTIAL_SHAPED_KEY_SUFFIXES` and matches
case-insensitively through nested dictionaries and lists: `credential`, `credentials`, `token`,
`secret`, `api_key`, `apikey`, `password`, `bearer`. Keys that don't match
(`correlation_id`, `feature_flag.beta_pricing`, `trace_id`, `tokenizer`) pass through.
This finite suffix list misses other credential names, including plural or embedded
forms such as `api_tokens` and `access_token_value`, and names such as `private_key`
and `authorization`. Other containers, including tuple values, are not traversed.
An unrecognized key or container is not permission to store a secret in metadata.

For credentials the framework propagates to upstream calls (governance agents,
signal providers, audience activations), use the typed credential classes from
`adcp.decisioning`: `ApiKeyCredential`, `OAuthCredential`, `HttpSigCredential`.
The framework dispatch threads these explicitly without going through the
context-echo path.

## Testing Strategy

**Mock at the Right Level**
- For HTTP clients: Mock `_get_client()` method, not the httpx class directly
- For async operations: Use `AsyncMock` for async functions, `MagicMock` for sync methods
- Remember: httpx's `response.json()` is SYNCHRONOUS, not async

**Test API Changes Properly**
- When API changes from kwargs to typed objects, update tests to match
- Remove tests for non-existent methods rather than keep failing tests
- Test the API as it exists, not as we wish it existed

## CI/CD & Release Automation

**GitHub Actions Secrets**
- Secret names matter! Check actual secret name in repository settings
- Guarded PyPI publishing uses environment-bound Trusted Publishing and attestations, not a static API token
- Legacy PyPI/App credentials are retired only through the separately authorized historical-run audit in `docs/releasing.md`
- Test locally with `python -m build` before relying on CI

**Release Please Workflow**
- A push to `main` opens or updates the normal Release Please PR using the GitHub App token.
- An input-free manual run on `main` bootstraps the workflow after it is re-enabled.
- Merge the reviewed release PR after CI; Release Please creates its tag and GitHub release.
- `release-publish.yml` waits for exact-commit CI, builds and checks distributions, then awaits `release-publish` environment approval before PyPI Trusted Publishing.
- Follow [docs/releasing.md](docs/releasing.md) for setup, approval, and verification.

**Entry Points for CLI Tools**
```toml
[project.scripts]
toolname = "package.__main__:main"
```
This enables `uvx toolname` and `pip install toolname` to work correctly.

## Python-Specific Patterns

**Optional Dependencies with TYPE_CHECKING**
```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from optional_lib import SomeType

try:
    from optional_lib import SomeType as _SomeType
    AVAILABLE = True
except ImportError:
    AVAILABLE = False
```

**Atomic File Operations**
For config files with sensitive data:
```python
temp_file = CONFIG_FILE.with_suffix(".tmp")
with open(temp_file, "w") as f:
    json.dump(config, f, indent=2)
temp_file.replace(CONFIG_FILE)  # Atomic rename
```

**Connection Pooling**
```python
# Reuse HTTP client across requests
self._client: httpx.AsyncClient | None = None

async def _get_client(self) -> httpx.AsyncClient:
    if self._client is None:
        limits = httpx.Limits(
            max_keepalive_connections=10,
            max_connections=20,
        )
        self._client = httpx.AsyncClient(limits=limits)
    return self._client
```

## Common Pitfalls to Avoid

**String Escaping in Code Generation**
Always escape in this order:
1. Backslashes first: `\\` → `\\\\`
2. Then quotes: `"` → `\"`
3. Then control chars (newlines, tabs)

Wrong order creates invalid escape sequences!

**Python Version Requirements**
- Union syntax `str | None` requires Python 3.10+
- Always include `from __future__ import annotations` at top of files
- Use `target-version = "py310"` in ruff/black config
- Test in CI across all supported Python versions

**Test Fixtures vs. Mocks**
- Don't over-mock - it hides serialization bugs
- Test actual API calls when possible
- Use real Pydantic validation in tests
- Mock external services, not internal logic

## Pre-Commit Checks

Run these checks locally before every commit:

```bash
make lint
make typecheck-all
make test
```

All must pass. `make ci-local` runs the core local gate: lint, all type-check
contracts, tests, and generated-code validation. Specialized CI jobs such as
storyboard runners, Postgres conformance, and conventional-commit validation
still run separately in GitHub Actions. CI runs the core matrix across Python
3.10–3.13; locally running on your current version catches most issues.

## Parallel Agent Isolation (git worktrees)

When multiple agents work in the same checkout simultaneously, they clobber each other's
branches — there is no error, the work is silently lost. Use `git worktree` to give each
agent an isolated checkout.

**A WORKTREE DOES NOT ISOLATE `git stash`. THE STASH STACK IS ONE PER REPOSITORY.**
Every worktree pushes onto and pops off the same stack, so `git stash pop` in one lane
hands that lane whatever another lane pushed last. Measured on 2026-11-20 with five lanes
running: one lane's `pop` returned four files belonging to another lane
(`test_rc6_adoption.py`, `test_trusted_match_validation.py`,
`test_reporting_reconciliation.py`, `test_reporting_status_capabilities.py`), it reported
"a process pushed a stash over mine", and it had to commit with explicit paths to avoid
capturing work that was not its own. Nothing was lost that time — the four were
byte-identical to what had already merged — and that was luck, not isolation.

So in a shared-repository worktree: **do not use `git stash`.** To put changes aside, copy
the file (`cp x.py /tmp/keep-x.py`) or commit on a scratch branch; both are lane-local. If
you must stash, `git stash push -- <explicit paths>` and `git stash apply stash@{N}` naming
the entry you pushed, never bare `pop` — but prefer not to, because the stack is still
shared and another lane's bare `pop` can still take yours.

> **Note:** Conductor worktrees handle this automatically via `.conductor.json`
> (runs `setup_conductor_env.py` + `pre-commit install` on create). Use the
> manual steps below only for raw `git worktree` outside of Conductor.
> See `CONDUCTOR.md` for Conductor-specific setup and troubleshooting.

**Create a worktree:**

```bash
git worktree add /tmp/claude-issue-<N>-<slug> -b claude/issue-<N>-<slug> main
```

**Setup checklist (run inside the new worktree):**

```bash
cd /tmp/claude-issue-<N>-<slug>
cp "$(git rev-parse --git-common-dir)/../.env" .env   # .env is not inherited
make bootstrap                     # requires uv; installs deps and hooks here
```

**Teardown (after branch is merged):**

```bash
git worktree remove /tmp/claude-issue-<N>-<slug>
# or: git worktree prune   # removes all stale worktrees at once
```

**Branch naming:** always follow `claude/issue-<N>-<short-slug>` — branch-protection
rules enforce this pattern and PRs from non-conforming names may be rejected.

## Parallel Agent Coordination

When spawning parallel sub-agents, each agent must receive an explicit write-scope
declaration in its prompt. Agents do not detect or refuse out-of-scope writes at
runtime; this contract is the only enforcement mechanism.

**Prompt template for a parallel sub-agent:**

```
Task: <what this agent should do>

Read scope (consult freely):
- <file or glob pattern>
- <file or glob pattern>

Write scope (the ONLY files this agent may create or modify — exact paths, no globs):
- <exact file path>
- <exact file path>

Do not edit files outside your write scope even if you believe the change
would be an improvement. If you discover during execution that you need to write
a file outside your scope, stop and record it in your reply instead.
```

**Pre-spawn checklist:**

1. List every file any agent in the group is expected to write. If an agent may
   discover additional files during execution, note that in your scope planning —
   do not silently expand the write scope at runtime.
2. Partition that set so each file appears in exactly one agent's write scope.
   For files both agents need to write, assign one owner; have the other emit the
   required change as a note in its reply.
3. Pass each agent its partition explicitly (see template above).
4. After all agents complete, check for collisions:
   `git log --name-only --oneline -<N>` (N = number of agent commits), then look
   for the same file appearing in more than one entry.

## Issue Triage Bot

A Claude Code routine ("issue triage", wired in
`.github/workflows/claude-issue-triage.yml`) fires automatically on every
new issue and on every non-`/triage` comment. It reads the issue body,
decides whether to clarify, defer, or open a draft PR, and posts back via
comment. PRs it opens land on `claude/issue-<N>-<slug>` branches, are
labeled `claude-triaged`, and the issue carries `claude-triaging` while
the routine is actively running.

**Coordination rules:**

- **Do not open a new PR for an unlabeled issue without checking the
  triage state first.** If the issue carries `claude-triaging` the bot is
  actively working — your work will collide. If it carries
  `claude-triaged` the bot has already produced (or deferred to) a PR;
  find that PR before starting fresh work.

- **Apply `no-triage` at issue creation when you (human or designated
  agent) plan to do the work.** The label short-circuits the workflow
  `if:` gate so the routine never fires. Labels added after the fact do
  not retroactively cancel an in-flight run.

- **Manual `/triage` overrides the `no-triage` label.** The
  slash-command-dispatch path is gated only by member-association — use
  it when you explicitly want the bot to engage on a `no-triage` issue.

- **Stale `claude-triaged` draft PRs lose parallel races.** When a
  human-authored PR for the same issue lands on main first, the bot's
  draft becomes superseded. Prefer closing-as-superseded over rebasing —
  always check recent main commits before investing time in a rebase of
  a triage-managed draft.

## Additional Important Reminders

**NEVER**:
- Assume a "typo" without checking the actual secret name in GitHub settings

**ALWAYS**:
- Verify secret names match repository settings before "fixing" them
