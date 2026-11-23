# The enum widening: DOES NOT REPRODUCE where it can be graded, and the rest waits on a tool

**Two verdicts over two populations, because collapsing them into one would be a figure
nobody can act on.** The re-measure was owed before any repair, under `CLAUDE.md`
§"A BEAD'S TITLE IS WHAT GETS READ" — and it was owed more than usual here, because the
figures being re-measured had no artifact at all.

| the stale claim | the verdict | over |
|---|---|---|
| **15 enum cases** the lowering widens | **DOES NOT REPRODUCE** | 446 `enum` nodes graded, 0 widened |
| **8 wire wrappers** (`WireAnyUrl`, `WireDatetime`) | **DOES NOT REPRODUCE** | 127 `format` nodes graded, 0 widened |
| the same question beyond the graded slice | **INSTRUMENT-CANNOT-ANSWER** | 34,163 nodes, and the tool that would close most of them already exists |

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
it waits on a tool rather than on a measurement: closing it needs a FULL valid instance of
the class, which `codegen/harness.py` already generates (`one_instance`, `_Draws`) for the
whole-bundle grade. That is the INSTRUMENT-CANNOT-ANSWER row in the table at the top, and
per `CLAUDE.md` it is *"a different defect with a different owner."*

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
