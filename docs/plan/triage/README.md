# The 3.3 integration, triaged: where every failure comes from

**Measured at `79ace01ff` on `claude/integrate-33`**, over AdCP **3.3.0** as upstream `adcp`
**10.2.1** ships it (`e4af7b081`, 1,770 files, `sha256:a6b5a15b…`). Four independent passes,
each with its own worktree, its own instruments and its own artifacts; the per-suite detail is
in the four documents beside this one. **Every figure here was produced by a command that is
named at its own row.** Where two passes disagreed, both numbers are given and the
disagreement is the finding.

## Why this document exists

The owner, 2026-12-09:

> *"This is actually terrible. The witness construction gaps twenty-one. What are those? We
> never had this in the harness ever. So what's the problem? And three hundred and fifty
> failed SDK tests and fourteen errors, it's like terrible. Really terrible."*

The harness **was** fully green and is not. That is a regression, it is ours, and nobody had
explained it. Everything below exists because a summary line ("2,897 pass / 21 not pass") was
reported as though it were an outcome.

## The four suites, honestly

| suite | figure | command |
|---|---|---|
| emission | **1,158 of 1,158 emitted, 0 refused** | `python -m codegen --bundle <patched 3.3> --package src/adcp/types $(cat population)` |
| harness | **2,918 pairs, 2,897 pass, 21 not** | `./verify --quiet` |
| SDK | **352 failed / 14 collect-errors / 1 error / 20,729 passed** | `make test-fast` |
| emission suite | **51 of 117 subjects green, 7,009 tests, 240 red nodes** | `make emit-suite EMIT_JOBS=6` |
| surface | `adcp.__all__` **769 names, 0 raise**; `adcp.types.__all__` **4,979 names, 5 raise** | `getattr` over both `__all__`s |

The pre-merge reference, run in a worktree at `a177b7bcc` (our side, bundle 3.2):
**16,523 passed / 2 failed / 0 errors.**

## The one number that stops the wrong reading

**230 of the 367 SDK red entries sit in a test file byte-identical to upstream 10.2.1's own,
and 201 of the 367 node ids did not exist at `a177b7bcc` at all.** The v10 merge brought
upstream's *source*, not only the bundle; upstream's modules import upstream's spellings.

By origin:

| origin | reds | |
|---|---|---|
| the 3.3 bundle moved a subject | **144** | largest single cause is one document — below |
| upstream 10.2.1's own source | **128** | |
| **ours** | **61** | and only one cause of them is an emitter change |
| never green | 2 | verified by running the node ids at `a177b7bcc` |
| environment | 1 | the disk was at 99%; 16 GB of stale bundle caches reclaimed |
| unclassified | 31 | 20 were green pre-merge; each needs one document reading |

**The largest single SDK cause is structural and is not a defect.** 3.3 folds
`core/protocol-envelope.json` into **58 more documents** than 3.2 did, so `status` is required
across the bundle where 3.2 required nothing — **100 reds**. Proved by replaying one witness at
both commits: `AdCPAsyncResponseData.model_validate({"products": [], "status": "completed"})`
is admitted at `a177b7bcc` and refused at `7aaeb36a2`.

## The harness regression: 17 the bundle's, 4 ours

Three runs, not a diff: `416859197` → **2,697/2,697, 0 fail**; the v10 merge `5c78857d8` →
**still 2,697/2,697, every column identical**; `3cd73427c` → **21 fail**. So the harness went
non-green at the commit that emitted 3.3, and the merge itself moved nothing.

| | pairs | whose |
|---|---|---|
| the grader cannot build a witness — three regex patterns, all added by 3.3, each on a *required* property | 16 | bundle |
| the grader builds a witness the document refuses — arm selection ignores a sibling conjunct's `const` | 1 | ours |
| **the class refuses what the document admits** — the pinned-discriminator defect | 4 | **ours** |

The three patterns are `$(?![\s\S])` (`core/identifier.json`), `^(?!\.{1,2}$)`
(`reporting-subscription`) and `(?=.{1,253}$)` (`trust/v1/trust.json`). `verify/witness.py`
declines them **by name, by design**; 12 of the 16 pairs were green on 3.2 only because the
documents did not yet state them.

**A claim in the commit body for `7aaeb36a2` is false and is corrected here:** "the 21 are
witness-construction gaps". Four are a model that cannot be BUILT.

## The most serious defect on the branch

**Four public response types parse nothing at all.**

```
adcp.types.ControlMediaBuyResponse      adcp.types.AcceptProposalResponse
adcp.types.MediaBuyCommitmentResponse   adcp.types.BuyProductsResponse

model_validate(anything) -> PydanticUserError:
    Model 'ControlSubmitted' needs field 'status' to be of type Literal
```

It raises *before any payload is examined* — the dispatch cannot be built. 628 classes state
`_BRANCH_DISCRIMINATOR`; **21 branch classes lost their pin and 2 break their parent outright.**

The site, located by the adversarial pass:

```
codegen/lower/composition.py:1429   seeds `inherited` with the union base
codegen/lower/composition.py:1757   lets each $ref conjunct OVERWRITE that entry
                                    -> last-writer-wins, against Python's first-base-wins
codegen/lower/inherited.py:929      consequently writes no field for the key
```

`_note_mro` at `composition.py:1361` **already takes the correct reading for requiredness** —
*"requiredness as the MRO RESOLVES it, which is not the union of the bases'"* — and the
declaration beside it never got the same treatment. That asymmetry is the whole defect.

**Two earlier readings were wrong and are recorded so they are not repeated.** It is not the
base-list antichain (`TaskSubmitted ∉ ControlMediaBuyResponse.__mro__`, the MRO is
byte-identical to its parent's, and `3cd73427c` never touched `lower/inherited.py`), and it is
not a 3.3 content change (the document still states `status: {const: submitted}` locally and
still requires it). CLAUDE.md's contract is what the repair owes: *"For every class which
represents the branch of a discriminated union, we set the field that discriminates it to the
value for this branch."*

## A public word changed meaning while staying importable

```
src/adcp/types/aliases.py:167   from adcp.types.core import DeploymentPlatform as AgentDeployment

at a177b7bcc:  adcp.AgentDeployment WAS DeploymentAgent
now:           AgentDeployment is PlatformDeployment
```

`core/deployment.json` is unchanged between the bundles and so are both emitted classes
(`#/oneOf/0` → `DeploymentPlatform`, `#/oneOf/1` → `DeploymentAgent`). **Only the alias row
moved.** Nothing raises; consumers keep working and get the other class — CLAUDE.md's *"worst
available outcome"*.

**And the two compatibility tables disagree about it, both by the same key:**

```
adapter-surface-9.6.1.tsv    AgentDeployment -> DeploymentPlatform   how=document+ordinal
adapter-surface-10.2.1.tsv   AgentDeployment -> DeploymentAgent      how=document+ordinal
```

Upstream writes `AgentDeployment = Deployment2` in *both* releases, so one row is wrong and an
ordinal cannot say which. The same key produces a measured **swap** elsewhere:
`PrincipalReadFailedResult` and `PrincipalUnconfiguredResult` exchange `Result`/`Result4`/
`Result5` between 9.6.1 and 10.2.1, so an ordinal read off one release and applied to the other
binds each of the two to the other's subject. **Uniqueness of a word is not identity of a
subject** — the same principle as the owner's ruling that `Account` (the account a buy is for)
is not the request/response *about* accounts.

The gate for exactly this, `tests/test_two_words_two_subjects.py`, is itself red on an
unrelated cause and could not fire.

## The emission suite is mostly real, which was not the expectation

| disposition | nodes |
|---|---|
| **the code is wrong** | **181** |
| rewrite the test generically | 52 |
| take the bundle from `fresh.py`'s one declaration | 5 |
| retire the test outright | 1 |
| never green | 1 |

The hypothesis going in — that most of these were tests pinning a bundle's population — is
**refuted**: repointing four pins in a scratch copy moved **1 of 240** green, and two modules
kept the *same four node ids* each, so their reds are defects and not staleness.

Kind 4 is 181 nodes but far fewer defects; five causes are 83 of them, three verified at
source: `experimental_identity.py:47` importing `Account` (**22**, including all 9 wheel reds),
`src/adcp/types/trust.py` never written while `_schemas/trust/` exists (**17**), and the
witness builder unable to consume the two lookaheads (**22**). The first two are the same
shape: *a generated artefact was not regenerated with the emission it describes.*

Only **one** test is recommended for retirement —
`test_a_properties_entry_named_id_survives_the_record`, whose docstring claims 3.3 states
`extensions/extension-meta.json`'s `properties.$id` when raw 3.2, raw 3.3 and the patched 3.3
all `required` `$id` and declare no such entry.

## Eleven of fourteen changes are clean

The adversarial pass reproduced each change at its commit and at its parent. Clean: the
base-list antichain (MRO byte-identical, `redundant_bases` 0/0 over 1,194 modules), the URL
carrier as a decision (1,047 of 2,918 pairs record the narrowing and all pass), `required` with
no `properties` (14 nodes, 0 lost a `dict[K,V]`), `patch.rebased` (67 scalars over 4 documents,
0 outside a `$ref`), the catalogue `Position.KEY` row (5 renames, 0 consumers), `MatchesPattern`
(both patterns published and both enforce), the pin move, and §5(b)'s compose-not-declare row.

Genuine regressions: the pinned-discriminator defect above, and the second compatibility key
leaving **98 of 231 `BOUND` words reachable at no path either upstream names** because
`legacy_names.py` was never regenerated from the union.

## Commit-message claims this triage refutes

Several are the integrator's own. They are listed because a claim in a commit body is not
evidence, and these were being quoted as though they were.

1. `7aaeb36a2`: "the 21 are **witness-construction gaps**" — 4 are a model that cannot be built.
2. `3cd73427c`: the antichain runs in "**the one funnel every class's base list passes
   through**" — `lower/envelope.py:216 adopt()` appends a base *after* that funnel, 26 classes,
   no antichain.
3. `3cd73427c`: "**all 6 raising words are one cause** … `TrustJson`" — that cause closed; 5
   still raise under `Account`.
4. `3826ba34b`: "THE THREE NAMES … `RoleString`/`ScopeString`/`GrantSourceString`" — none
   exists; `a9c852b1b` titled the nodes instead.
5. `codegen/patch.py:379`: "**there is nothing to invalidate by hand**" — `7aaeb36a2`, two
   commits later, records that the directory was removed by hand because the stale bundle
   *was* returned. The key is still the bundle's NAME.
6. `_generated_maps.py`: "they are emitted together and **cannot drift**" — 88 dead targets.
7. `harness.py:2944`: "**IT IS NOT AN EXEMPTION**" — `declared` is pooled over the whole
   subtree with the location stripped. **The two passes disagree on the size**: one reads the
   gate correct on 984 of 1,047 URL-narrowing pairs and blind on 75; the other reads 939 of
   1,047 carrying no declaration *at their own node*. §8 sentence 2 ("a fact is declared ONCE,
   at the node the document STATES it") favours the stricter reading. **Unsettled.**
8. An earlier triage: `TaskResult` "lost **three** members" — the real field diff is **one**,
   `dispatched`. `deadline` and the other were a docstring's parameter list caught by a
   field-shaped regex.

## What is fixed already

`79ace01ff` closes 28 of the 61 reds we own: `TaskResult.dispatched`, lost because upstream
declares it at `src/adcp/types/core.py` — a path that is *generated* here, so the merge kept
our hand-written class and the field went with the file (20 reds); and `operation_id`, read off
`model_extra` for a field 3.3 *declares*, so it answered `None` for every registration
including those that carry an id (5 reds measured green, 25 → 20 in that file, nothing broken).

## Open, in the order it is worth doing

1. **the pinned-discriminator defect** — 4 unusable public types, 21 branch classes, ~10 SDK
   reds and 4 harness pairs. One rule, in the file that already holds the correct reading for
   requiredness.
2. **`AgentDeployment` and the ordinal key** — a public word's subject moved, and the key that
   moved it has a measured swap elsewhere. Constrain the key, do not patch the row.
3. **the 98 unreachable second-key words** — regenerate `legacy_names.py` from the union, and
   give `survey/name_table.py` a producer: it reads two hardcoded `/tmp` paths that nothing in
   the repository writes, both dated four weeks before this run.
4. **`src/adcp/types/trust.py`** — 17 emission-suite reds and one unreadable module, because
   `trust/v1/` is the first document directory 3.3 adds below two levels and no public
   aggregator was written for it.
5. **the 58 kind-2/3 emission-suite tests** — the owner's rule of 2026-12-09: *"Test is testing
   behavior, not a specific bundle … they should either stay with the known bundle OR be
   rewritten to be generic, or be retired if that's impractical."*
6. **the 31 unclassified SDK reds** — one document reading each, not a group measurement.
7. **the undeclared-narrowing gate** — settle item 7 above first; the number decides the shape.

## The four passes

| document | subject |
|---|---|
| [`harness.md`](harness.md) | the 21 pairs, the five-way split, the three runs that date the regression |
| [`sdk.md`](sdk.md) | all 367 red entries, cause by cause, each *proved* to own its reds by a probe or a re-run |
| [`emit-suite.md`](emit-suite.md) | all 240 nodes dispositioned, the `fresh.SECOND` audit, the repoint measurement |
| [`provenance.md`](provenance.md) | the fourteen changes, each reproduced at its commit and its parent, and the claims refuted |
