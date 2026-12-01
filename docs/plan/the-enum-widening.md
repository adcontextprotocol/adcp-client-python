# The enum widening: DOES NOT REPRODUCE, over 1,984 gradable nodes and three populations

> **RE-TITLED 2026-11-24.** This read "…where it can be graded, and the rest waits on a
> tool", which §"Closing `control-refused`" now refutes twice: the waiting bucket is 1,328
> rows closed and 3,968 named, and **the tool this document named does not exist.** A note
> that refutes a heading has to move the heading.

**Three verdicts over three populations, because collapsing them into one would be a figure
nobody can act on.** The re-measure was owed before any repair, under `CLAUDE.md`
§"A BEAD'S TITLE IS WHAT GETS READ" — and it was owed more than usual here, because the
figures being re-measured had no artifact at all.

| the stale claim | the verdict | over |
|---|---|---|
| **15 enum cases** the lowering widens | **DOES NOT REPRODUCE** | 1,025 `enum` nodes graded, 0 widened |
| **8 wire wrappers** (`WireAnyUrl`, `WireDatetime`) | **DOES NOT REPRODUCE** | 610 `format` nodes graded, 0 widened |
| the `control-refused` bucket, 5,296 | **1,328 CLOSED**, 3,968 named | the three remainders below, each a different reason |
| the branch population, 8,033 | **INSTRUMENT-CANNOT-ANSWER**, still | 4,597 of them have an instance a later change could use |
| the 751 narrowings — the opposite direction | **0 defects**, all 751 the instrument's | 747 the conjunction, 4 a format the draft cannot decide |

The figures in §"The measurement" below are the FIRST pass (656 gradable) and are kept as
written, because the transitions table is read against them.

## The figures had no artifact, which is the first finding

`15` and `8` are nowhere in this tree. Not in a bead, not in a `FINDINGS-*.md`, not in
`docs/plan/`, not in a commit message. `bd search` over `widening`, `enum`, `StrEnum` and
`WireAnyUrl` returns six rows, six rows, six rows and one, and **none of them is this
subject.** They were produced in conversation and left nothing behind, which is exactly what
`CLAUDE.md` §"NEVER INSPECT THIS CODEBASE WITH AN AD-HOC SCRIPT" means by *"A FIGURE WITH NO
ARTIFACT IS NOT A MEASUREMENT."* So this document and
`test-results/enum-widening/widening.json` are the first record of the subject either way.

## The question is three-way, not two-way

A census of "the class is wider than its node" answers nothing, because `CLAUDE.md`
§"WHAT THE SDK IS FOR" makes that the intended design: *"validation is `strict_validate`'s
job, not the class's ... the accepted set over DOCUMENTS is what must not move; the Python
surface is free to be pleasant."* So the instrument hands the class a value **the node
refuses** and asks both authorities:

| verdict | `model_validate` | `strict_validate` | reading |
|---|---|---|---|
| `closed-by-strict` | accepts | **refuses** | the ergonomic shape. Accepted set unmoved. **Not a defect** |
| `accepted-set-moved` | accepts | accepts | **the only defect kind**, and it is the lowering's |
| `refused-by-both` | refuses | refuses | the class is as narrow as its node; no widening exists |

## The measurement

`survey/enum_widening.py`, artifact `test-results/enum-widening/widening.json`. Population:
34,891 nodes stating an `enum`, a `const`, or a `format` the draft can actually decide.

```
refused-by-both                      656      <- the whole gradable slice
  enum  446   const  83   format 127
closed-by-strict                       0
accepted-set-moved                     0      <- the defect kind
```

**So where the question can be put, the class is exactly as narrow as its node — at all 656,
across 335 distinct classes. There is no widening of either kind, so there is nothing in
`codegen/lower/` to repair, and `./check` is untouched at trunk's 1059 / 0 / 1059 and 822
facts in 242 documents.**

Every refusal is ATTRIBUTABLE, which is what makes the 656 mean anything — see below.

## What the instrument cannot answer, and why each is honest rather than hidden

| verdict | n | why |
|---|---|---|
| `no-payload-derivable` | 19,773 | the pointer suffix between class and node holds a segment with no single instance shape (`patternProperties`, `additionalProperties`, `definitions`) |
| `branch-not-gradable-in-isolation` | 8,033 | the node is a combinator branch or a rule trigger |
| `control-refused-cannot-answer` | 5,296 | the class refuses even the value its node ADMITS, so its answer about the refused value carries no information |
| `no-class-above` / `owes-none` | 756 / 186 | no class answers for the node, and `query.owes_a_class` says whether one was owed |
| `two-classes-at-one-node` | 119 | two classes carry the pointer; picking one would be a guess |
| `no-control-derivable` | 72 | no candidate value the node admits could be derived |

**`control-refused-cannot-answer` is where a widening would most plausibly still hide**, and
it waits on a tool rather than on a measurement. **That extension is now done — see §"Closing
`control-refused`" below, which also corrects what this section originally said the tool
was.**

## Two errors this instrument made before it was right, recorded because both were silent

**1. A refusal that was not attributable — and it read as a clean 5,958.** The first run
handed a class `{"status": "!!NOT-A-MEMBER!!"}` when the class required four other
properties. Pydantic refused it — for the MISSING FOUR. That was recorded as the class
refusing the witness: 5,958 rows of `refused-by-both` that said nothing about the value, with
`closed-by-strict` standing at **0** as a consequence and looking like a finding.

The fix is the CONTROL: every node is asked twice, once with a value its own keywords admit.
A class that refuses its own admitted value is refusing the payload's SHAPE, and that node
becomes unanswerable rather than a narrow class. All 656 surviving rows accept their control,
which is the whole reason they can be read.

**2. Grading a branch as though it were unconditional — and it manufactured two defects.**
Treating `oneOf`/`anyOf`/`if`/`then` segments as contributing no nesting made far more
payloads derivable, and produced 2 `accepted-set-moved` rows and 16 `closed-by-strict` rows.
**All 18 are false.** The sharpest case:

```
core/targeting-verified-age-basis-constraint.json#/if
  {"properties": {"age_restriction": {"properties":
     {"verification_required": {"const": true}}, ...
```

That `const: true` is a **trigger** deciding whether `then` applies — not a constraint on any
instance. The document refuses **no** value at that position, so "the accepted set moved" was
not merely unproven but backwards. Under `anyOf` it over-claimed the other way: a class that
accepts what `anyOf/0` admits is correct, not wide.

This is precisely the trap `CLAUDE.md` §"READ THE DOCUMENT…" names — *"REQUIREDNESS IS A
CONJUNCTION — never read a `oneOf` arm in isolation"* — and the same holds for what a node
ADMITS. Such nodes are now reported as `branch-not-gradable-in-isolation`: counted, never
graded, never dropped.

**Both errors produced confident, plausible, wrong numbers that no gate would have caught**,
which is the argument for the instrument carrying its own controls rather than for reading
its output more carefully.

## Closing `control-refused`: 1,328 of 5,296 CLOSED, 3,968 relabelled with a reason each

**And the tool this document named does not exist.** The previous section said closing the
bucket needed *"a FULL valid instance of the class, which `codegen/harness.py` already
generates (`one_instance`, `_Draws`)"*. `_Draws` is real; **`one_instance` is not** —
`hasattr(harness, "one_instance")` is `False`. It was deleted and survives only in three
docstring references (`harness.py:3692`, `:7951`, `:7956`), which is where that claim was
read from. A name quoted off a stale docstring is the same failure mode as a figure quoted
with no artifact.

And `_Draws` is the wrong instrument here regardless, on its own header's numbers: drawing
with `hypothesis_jsonschema` cost **1,606 s of wall clock over 52 pairs**, with single draws
cut off at 600 s and 900 s on multi-megabyte conjunctions. A census over 5,296 nodes cannot
pay that — and does not need to, because a substitution test needs ONE accepted instance,
not a distribution over them.

**So the instance comes from two routes, neither of them a generator:**

| route | what it is | used |
|---|---|---|
| `stated-examples` | `harness.stated_instances` — the document's own `examples`, screened by its own validator. The bundle's own keyword for "here is a valid instance" | 40 |
| `required-closure` | the node's `required` closure filled recursively, each leaf from its own keywords. Deterministic and bounded (depth 6) | 1,288 |

`codegen/harness.py` is **unmodified**: `stated_instances` was already a public module-level
function, so nothing the whole-bundle grade draws has changed.

### The transitions, which are the point and not the totals

```
verdict                                         before    after
branch-not-gradable-in-isolation                  8033     8033     <- third population, untouched
control-refused-cannot-answer                     5296        0     <- split, not renamed
  control-refused-no-instance-derivable              0     1872
  control-refused-substitution-impossible            0     1345
  control-refused-instance-also-refused              0      751
refused-by-both                                    656     1984     <- +1328 GRADABLE
no-payload-derivable                             19773    19773
no-class-above / owes-none / two-classes / no-control   unchanged
closed-by-strict                                     0        0
accepted-set-moved                                   0        0
```

**1,328 closed + 3,968 still unanswerable = 5,296 exactly**, so every row of the old bucket
is accounted for and none was lost in the relabelling. The three remainders, each a
different reason and not a renaming of the old one:

* **`no-instance-derivable`, 1,872** — neither route produced an instance the anchor node
  admits. The required closure cannot satisfy the node's other keywords.
* **`substitution-impossible`, 1,345** — an instance exists, but the pointer suffix cannot
  be walked into it (the path runs through a container the instance does not have).
* **`instance-also-refused`, 751** — an instance the DOCUMENT admits that the CLASS refuses.
  **This is a finding in its own right and not a limit of this census**: the class is
  narrower than its document at the anchor, which is the `admits` / `model_refused_admitted`
  subject and a different row's.

### The headline did not move, over three times the coverage

```
refused-by-both     1984    enum 1025   const 349   format 610    (was 656)
closed-by-strict       0
accepted-set-moved     0    <- the only defect kind
```

All 1,984 accept their control; all 1,984 have the witness refused by `model_validate` AND
`strict_validate`. **So with the gradable population tripled, there is still no widening of
either kind — the DOES NOT REPRODUCE verdict on the 15 and the 8 is stronger, not weaker.**
`codegen/lower/` is untouched and `./check` is trunk's: 1059 / 0 / 1059, 822 facts in 242
documents.

### The third population, reported as one and not folded in

The 8,033 `branch-not-gradable-in-isolation` rows are **unchanged and ungraded**. An instance
does plausibly make some answerable, since the instance decides which branch applies — but
that is a different question from supplying required siblings, and folding the two would
report one population's progress as another's. So the instance is derived and RECORDED on
those rows without any verdict being read from it:

**4,597 of the 8,033 have an instance a later change could use.** That is the size of the
next step, measured rather than guessed, and it stays a separate row.

### A third silent error, found the same way as the first two

Merging the root's `definitions` into a node for validation was written as
`{"definitions": root, **node}` — so a node carrying its OWN `definitions` replaced the whole
mapping with its one entry. `reporting/dataset-share-destination.json`'s inner node holds
`ReportingCloud` while its `$ref`s still name `#/definitions/Shared2` from the root, and
every other reference became `PointerToNowhere`. It raised rather than returning a wrong
number, which is the only reason it was cheap. The merge is now per key, with the node's own
entries winning and the root's surviving alongside them.

## The 751 narrowings: ALL of them the instrument's, and ZERO defects

**The opposite direction from everything above.** The widening census asks whether the class
accepts what the node refuses — 0 over 1,984 gradable nodes. This asks whether the class
REFUSES what the node admits, and 751 rows said it does.

**The verdict table is byte-identical to `a950e4c2c`'s.** No row changed bucket; the partition
is purely additive. Saying so is the point — a pass that relabels and reports movement is the
thing the transitions rule exists to catch.

| cause | n | one named instance |
|---|---|---|
| `the-conjunction-not-the-anchor` — **the instrument's row** | **747** | `account/get-account-financials-request.json#/properties/period/properties/start` → `GetAccountFinancialsRequest`: *"`period`: `'end'` is a required property"* |
| `instrument:a-format-the-draft-cannot-decide` — **also the instrument's** | **4** | `trusted-match/context-match-request.json#/properties/$schema` → `ContextMatchRequest`, refused on `property_rid: uuid` |
| a decision already taken (`None`-is-absence, the URL cap, `extra`) | **0** | — |
| the ergonomic shape `strict_validate` carries | **0** | — |
| **the class genuinely refuses what its document admits** | **0** | — |

**So nothing here is a defect, and nothing here is a decision-already-taken either.** The
brief expected `None`-is-absence and the URL cap to account for a large share, as they did for
1,239 rows in the run `CLAUDE.md` records. They account for none of these, because the
conjunction screen fires first and absorbs 747 of 751 before any decision row is reached.

### The fourth control is the conjunction, and it is what makes the number collapse

`valid_instance` confirms an instance against the ANCHOR NODE ALONE. `docs/reading-a-document.md`'s
rule is that requiredness is a CONJUNCTION — the node's own AND every ancestor's that applies to
the same instance — so an instance satisfying the anchor and not an ancestor is one the class is
**right** to refuse. Asked through `adcp.types._base._refuse_at`, which resolves the conjunction
through `applied_schema` and gives the same answer `strict_validate` gives:

```
the 747, by the conjunction's own error keyword:   required 1164 (dominant), dependencies 10,
                                                   enum 7, not 8
                                                   over 209 classes and 143 documents
```

The named instance is the mechanism exactly: `period` is OPTIONAL at the root, so the required
closure omitted it; `substituted` then created `period: {}` to place the control, and `period`'s
OWN `required` wants both `start` and `end`. The class refuses correctly and the row is mine.

### A fourth silent error, and it is the same shape as the first three

The first partition read **`candidate-defect`: 588** — 588 rows of "the class refuses a value its
document admits". **Every one was false, and the tell was in the artifact**: only 14 of the 588
carried any error at all, so 574 were classified by a cause table that had matched nothing.

`attributed` was asking `model_validate` about the **bare instance**, while the row had been made
by refusing the instance **with the control substituted** at the node under test. Two different
payloads: the class accepts the first and refuses the second, so nothing raised, the error list
came back empty, and the fall-through bucket collected them. Grading the payload the row was
actually made by moves 588 → 4.

**The pattern across all four errors is one pattern:** a control that is not quite the thing
under test. A refusal attributed to the witness that belonged to missing siblings; a branch
graded as unconditional; a `definitions` merge that shadowed; and a cause read off a payload the
row was not made by. Each produced a confident number no gate would have caught, and each was
caught by asking what the artifact's own supporting evidence said — *an error list of 14 cannot
support 588 rows.*

### What a fifth cause would look like, and why the residual bucket is kept

`candidate-defect` now holds **0** and is deliberately still in the table. It is the bucket a
real defect would land in, and a census whose residual bucket is removed once it empties cannot
report the next one. The two instrument causes are equally kept: if a later change closes the
conjunction gap by building instances against the conjunction rather than the anchor, the 747 is
the number that must move, and it can only be seen to move if it is named now.

## The 8,033 branch rows: 272 CLOSED, 7,761 relabelled, and `accepted-set-moved` is still 0

**What changed is that an instance DECIDES WHICH BRANCH APPLIES** — exactly the information
the isolated read was missing, and the reason treating a combinator segment as unconditional
manufactured 18 false rows. With an instance in hand the question is well posed: does this
instance REACH the node, and if it does, is a value the node refuses accepted?

### Transitions against `ae563c510`

```
verdict                                        ae563c510     now    delta
branch-not-gradable-in-isolation                    8033       0    -8033
  branch-no-instance-derivable                         0    3436    +3436
  instance-satisfies-another-branch                    0    2150    +2150
  branch-substitution-impossible                       0    1155    +1155
  trigger-position-not-a-constraint                    0     457     +457
  branch-control-refused                               0     432     +432
  rule-region-does-not-apply-to-this-instance          0     104     +104
  branch-path-not-walkable                             0      27      +27
refused-by-both                                     1984    2256     +272   <- CLOSED
accepted-set-moved                                     0       0       +0
closed-by-strict                                       0       0       +0
every other verdict                                           unchanged
TOTAL                                              34891   34891
```

**272 closed + 7,761 relabelled = 8,033 exactly**, and the 272 are the whole of the
`refused-by-both` increase, so nothing moved anywhere unaccounted for.

### The 272 that closed

```
graded via the branch route  272   all refused-by-both
  enum 112   format 116   const 44     over 113 distinct classes
instance route: required-closure 267, stated-examples 5
controls accepted 272 / 272      model refuses 272 / 272      strict refuses 272 / 272
```

**So with 2,256 nodes now gradable — up from 656 two passes ago — `accepted-set-moved` is
still 0 and `closed-by-strict` is still 0.** No row landed in the defect bucket, so no §2
index row was needed to answer for one; there is nothing for `codegen/lower/` and `./check` is
trunk's at 1059 / 0 / 1059 and 822 facts in 242 documents.

### The fifth error of the family, and the control that caught 2,150 rows

The brief predicted the shape and it was the largest single outcome: **the instance may
satisfy branch A while the anchor being substituted at belongs to branch B**, in which case
the class's refusal is about branch SELECTION and not about the value. `branch_applies` walks
the schema and the instance TOGETHER from the anchor, and at each selecting combinator puts
the branch the suffix names to the document's own validator against the value at that depth.

```
account/get-account-financials-request.json
  #/properties/account/oneOf/1/properties/brand/properties/data_subject_contestation/url
  GetAccountFinancialsRequest -- the instance satisfies oneOf [0], not 1
```

**2,150 rows.** Every one of them would have been graded against a payload the class refuses
for a reason the census is not about. Had the control been skipped, those are 2,150 rows of
`refused-by-both` that mean nothing — or worse, any of them that happened to be accepted
would have read as a widening.

`allOf` is excluded from the check by construction: it is a conjunction, every conjunct
applies, and there is no selection to get wrong.

### A trigger is a named verdict, not a filter

**457 rows.** An `if` subschema constrains nothing — it selects — so a node inside one is
never graded however good the instance is:

```
aao/agent-publishers.json#/definitions/PublisherEntry/allOf/0/if/properties/discovery_method
account/list-account-changes-response.json#/properties/source_coverage/items/allOf/0/if/properties/kind
```

Reported as `trigger-position-not-a-constraint` rather than screened out, so the count stays
visible. **104 more** are `rule-region-does-not-apply-to-this-instance`: the path enters a
`then` whose `if` does not match this instance (or an `else` whose `if` does), so the region
constrains nothing in it — a different reason from the trigger, and named separately.

### What stays unanswerable, and why each

| verdict | n | why |
|---|---|---|
| `branch-no-instance-derivable` | 3,436 | neither route produced an instance the anchor admits |
| `instance-satisfies-another-branch` | 2,150 | the instance does not reach this node |
| `branch-substitution-impossible` | 1,155 | the suffix cannot be walked into the instance |
| `trigger-position-not-a-constraint` | 457 | an `if` selects; it constrains nothing |
| `branch-control-refused` | 432 | the class refuses the instance carrying an ADMITTED value |
| `rule-region-does-not-apply-to-this-instance` | 104 | the `if` beside this `then`/`else` does not fire |
| `branch-path-not-walkable` | 27 | a segment with no instance counterpart (`not`, `patternProperties`) |

`branch-no-instance-derivable` at 3,436 is the largest and is the same subject as the
`control-refused-no-instance-derivable` 1,872 above it: the required-closure builder cannot
satisfy every anchor. Closing it needs a generator, and `codegen/harness.py`'s `_Draws` costs
1,606 s over 52 pairs on its own header's numbers — so it stays named, not attempted.
**`codegen/harness.py` is unmodified in this pass**, so nothing the whole-bundle grade draws
has changed.

### And a census key that outlived its subject

`"THIRD POPULATION -- branch rows with an instance a later change could use"` read **0** the
moment the grading landed, because no row carries the old verdict any more. A key that
survives its own subject reports a vacuous zero — the shape of error this module has now paid
for five times — so it was replaced by a breakdown that distinguishes `GRADED:` rows from
relabelled ones in the artifact itself.
