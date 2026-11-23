# Measurements that returned the wrong answer

Every row is a figure that reached a decision-maker and was wrong, with the reading that
would have been right. `CLAUDE.md` carries the rules this file is the evidence for — call an
instrument rather than writing a script, a figure with no artifact is not a measurement, and
**the instrument is usually right and the reading of it is wrong**.

This file is referenced by name as "the genre collector" and did not exist until 2026-11-23.
That is itself the genre: a file everyone believes holds the record, holding nothing.

## THE SHARED `.pth` — FOUR WRONG FIGURES FROM ONE CAUSE, AND A GATE THAT NAMES IT

`.venv` is hardlink-shared across this repository's worktrees and its editable install points
at **one** of them:

```
/srv/ws/adcp-client-python/src
/srv/ws/adcp-client-python/packages/adcp-reporting-storage/src
```

So any process that resolves `adcp` through site-packages reads the MAIN CHECKOUT, whatever
worktree it was started in. Measured instances, in the order they were found:

| the figure | what it was actually measuring |
|---|---|
| a suite count quoted for a lane's branch | trunk's tree |
| `python -I` import probes | nothing of the worktree at all |
| `collapse.py`'s upstream dump — "0 of upstream's 0 class words" | a twelve-day-old `/tmp` venv whose `pydantic` no longer resolved |
| `mypy --strict tests/type_checks/` run in two different trees | trunk, **both times** — byte-identical error lines was the tell |

**THE TELL IS AGREEMENT WHERE THERE SHOULD BE DIFFERENCE.** Two trees that differ by a
whole-bundle rename cannot produce identical output; when they do, neither run read the tree
it was pointed at.

**AND THE GATE ALREADY EXISTS.**
`tests_emit/test_a_child_imports_this_worktree.py::test_a_child_process_imports_this_worktrees_adcp`
fails with *"A CHILD PROCESS IMPORTS ANOTHER LANE'S CHECKOUT, so every figure a child
produces here describes that tree and not this one"*. It passes in the main checkout and
fails in every other lane, so it has been red for every lane that ever quoted a figure. It
was never treated as blocking.

The reading that is right: force the path (`MYPYPATH`, `PYTHONPATH`) at the tree under test
and CHECK it took — compare against a fact that must differ between the trees.

## COUNTING A WORD AND REPORTING A CONSTRUCT

`grep -c TYPE_CHECKING src/adcp/types/__init__.py` answered `2` at three commits and `0` at
trunk, and the conclusion drawn was that a documented architectural property had been dropped
by the commit in between. The two occurrences were the facade re-exporting the **word**
`TYPE_CHECKING`: once as a string inside `__all__`, once as a row of `_OWNED` routing it to
`adcp.types._runtime`.

Measured properly — `if TYPE_CHECKING:` and `if not TYPE_CHECKING:` as STATEMENTS, plus the
absence of any `__init__.pyi` and `__getattr__`'s scope — the property was absent at **all
four** commits and had never been implemented. Nothing was dropped.

The reading that is right: grep for the construct (`^if (not )?TYPE_CHECKING`), or parse the
AST, which is what `tests/test_the_facade_is_annotatable.py` now does.

## A NUMBER WITH NO BASELINE IS NOT DAMAGE

`make test-type-checks` reporting `Found 305 errors in 30 files` was relayed as the cost of a
regression. The same contract at `539b7a3e2` reports **299**, and the dominant class — 107
`valid-type` — is IDENTICAL at both. Six were new.

The reading that is right: take the before figure first, from the same invocation, with the
path forced; a delta is the claim, a total never is.

## A COUNT OVER AN EMPTY POPULATION PASSES EVERY ASSERTION

Three instances in one program:

* `survey/collapse.py` printed "0 of upstream's 0 class words resolve here" and "0 disjoint
  collapse(s)", exit 0, about five live defects. Its upstream dump had come back empty with
  returncode 0, because the failure is per-`getattr` inside a lazy facade and a return code
  cannot carry it.
* `survey/repin_applied_decisions.py` read the key `ours` where the file's key is `target`,
  and reported `0` stale over a population of **52**. `dict.get` does not raise on the wrong
  key; it reports an empty population.
* `survey/emit_suite_delta.py` parsed 251 of 274 `FAILED` lines, because a parametrised node
  id may contain a space and the pattern forbade one — and its self-test, a log diffed
  against ITSELF, reported `0 new / 0 fixed` and looked perfectly healthy.

The reading that is right: **refuse** rather than report zero, and check a parsed count
against the artifact's own stated count. All three instruments now do.

## A SUITE THAT LOSES 3,140 TESTS STILL PRINTS A TIDY SUMMARY

`pytest tests_emit/ -q -n 12` reported `194 failed, 8,520 passed, 257 skipped` — a plausible
line. `--collect-only` on the same tree collects **12,112**. The run executed 8,972 of them:
three workers crashed and `addopts` carries `--max-worker-restart=0`, so each dead worker's
queued tests were dropped with no error line and no count.

The reading that is right: check `failed + passed + skipped + xfailed` against
`--collect-only`, and read `crashed while running` before reading any total.

## THE EMIT-SUITE +27, CLASSIFIED

The figure open for four cycles: `274 failed / 11,571 passed / 12,103 collected` before
option D against `301 / 11,553 / 12,112` after. Diffed both ways with
`survey/emit_suite_delta.py` over the perf lane's crash-free run at `5a70f7082`:

```
still failing              266
no longer failing            8
newly failing               35
clauses whose count moved   38
```

**It is not 27 new failures.** 35 new and 8 fixed — and the 8 are the work landing: six
`test_the_grade_is_green::test_this_pair_meets_the_contract` pairs now meet the emission
contract, and two are `test_every_stamped_pointer_is_a_position_its_document_holds`, the
clause the overlay-twin screen exists to satisfy. A net hid both.

| category | count | what they are |
|---|---|---|
| **(a) stale pin** | 20 | 13 in `test_names_collision.py` (`'DAAST'` where the clause pins `'AssetRequirementsDAAST'`); 2 comparing generated module TEXT; 3 raising `ImportError`/`AttributeError` on a moved word; 1 name dict; 1 pinned census round count, 2 → 4 against a bound of 12 |
| **(c) real regression** | 2 | both name `_schemas/core/format.py::Branch0` — the positional fall of `541a33649`, against a clause quoting *"section 4: no candidate is a position"* |
| **(b) neither tree nor pin** | 1 | the `.pth` child-import gate, new only because the baseline ran in the main checkout |
| unread | 12 | listed in the commit body; each needs its own reading before it gets a category |

**§4 IS STATED TWICE AND THE TWO STATEMENTS DISAGREE**, which is what the regression is.
`codegen/lower/names.py`'s `INDEX_IS_THE_LAST_CANDIDATE` says a branch *"takes its index
among the branches, `<Base>Branch<i>`, as a PRIVATE declaration name pending an upstream
title"* — with `positional_chain` and the whole `A_POSITIONAL_NAME_IS_PRIVATE` ban built to
serve it. `test_no_positional_name_is_public.py` says no DECLARED name carries an index,
privately or otherwise. The positional fall resolved that contradiction in the direction the
tests forbid.

The alternative repair is the one `CLAUDE.md` names first and that was declined on scope:
**patch the untitled node.** `core/format.json#/properties/renders/items/oneOf/0` states no
`title`, which is the whole reason its collision is unresolvable — "the first move at an
untitled node is a patch that states the title, after which the emission is correct and
nothing needs an override."
