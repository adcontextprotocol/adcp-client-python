.PHONY: help check-uv bootstrap format lint lint-all typecheck typecheck-all test test-type-checks check-type-ignore-contract regenerate-schemas pre-push ci-local clean install-dev check-schema-drift gate emit-suite tree-imports

# **THIS WORKTREE'S OWN INTERPRETER IF IT HAS ONE, AND THAT IS A CORRECTNESS FIX.**
#
# Nine worktrees share one `.venv` by symlink and its editable `.pth` names ONE of them, so
# `.venv/bin/python` in any other lane makes a CHILD PROCESS import the sibling checkout's
# `adcp`.  `pyproject.toml`'s `pythonpath` fixes the in-process half only; a child spawned
# with `-I` ignores `PYTHONPATH` entirely and resolves through that `.pth` alone.
#
# Measured cost of the old line, which was `-f .venv/bin/pytest`:
# `tests_emit/test_a_child_imports_this_worktree.py::test_a_child_process_imports_this_worktrees_adcp`
# has been RED in every lane but the main checkout for the whole programme -- it was among
# the failures in both halves of this lane's last matched pair and went unnoticed -- and
# `docs/plan/measurements-that-returned-the-wrong-answer.md` records FOUR wrong figures from
# it (pytest, a plain interpreter, `survey/collapse.py`'s upstream dump, and mypy).  Under
# this worktree's own environment the emit suite's failure count moves **301 -> 298**.
#
# `scripts/worktree_env.sh --path` prints the environment IF it exists and creates nothing,
# so this costs ~58 ms per `make` invocation and cannot have a side effect -- a `$(shell)`
# that created an environment would run a uv sync during `make help`.  Where there is no
# private environment the old shared-`.venv` behaviour is kept EXACTLY, so a lane that has
# not run the script keeps both the shared interpreter and the red guard clause that says
# so.  Conjuring one here would hide the defect the clause exists to report.
#
# `python -m pytest` and not `bin/pytest`: the private environment carries no console
# script, and a module invocation needs no shebang -- the same reason `MYPY` below is
# already spelled as a module.  `MYPY := $(PYTHON) -m mypy` therefore inherits this fix,
# which matters because mypy is one of the three spawn shapes the guard names.
#
# `PIP` is deliberately NOT moved: the private environment borrows the shared
# site-packages read-only, so installing into it is not a thing a caller should be able to
# do by accident.
WORKTREE_ENV := $(shell scripts/worktree_env.sh --path 2>/dev/null)
PYTHON := $(if $(WORKTREE_ENV),$(WORKTREE_ENV)/bin/python,$(shell if [ -f .venv/bin/python ]; then echo .venv/bin/python; else echo python3; fi))
PIP := $(shell if [ -f .venv/bin/pip ]; then echo .venv/bin/pip; else echo pip3; fi)
PYTEST := $(if $(WORKTREE_ENV),$(WORKTREE_ENV)/bin/python -m pytest,$(shell if [ -f .venv/bin/pytest ]; then echo .venv/bin/pytest; else echo pytest; fi))
BLACK := $(shell if [ -f .venv/bin/black ]; then echo .venv/bin/black; else echo black; fi)
RUFF := $(shell if [ -f .venv/bin/ruff ]; then echo .venv/bin/ruff; else echo ruff; fi)
# INVOKED AS A MODULE, BECAUSE A CONSOLE SCRIPT CARRIES A SHEBANG AND A SHEBANG GOES STALE.
# The previous `-f .venv/bin/mypy` test passed on a file that could not execute: this
# project's `.venv` is hardlink-shared across its worktrees, and `.venv/bin/mypy` carried
# `#!/srv/ws/wt-10l6/.venv/bin/python3` -- a worktree that has been deleted. `make` then
# reported `.venv/bin/mypy: No such file or directory` about the INTERPRETER while the
# script itself sat right there, so the existence test could never catch it. `dmypy` is
# broken the same way. `python -m` resolves the module through the interpreter already
# chosen above and has no second path to go stale.
MYPY := $(PYTHON) -m mypy
UV := uv

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

STORAGE := packages/adcp-reporting-storage
STORAGE_SRC := $(STORAGE)/src/adcp_reporting_storage

install-dev: ## Legacy pip-only install; bootstrap is preferred for contributors
	$(PIP) install -e ".[dev]" -e "./$(STORAGE)[pg,gcs,s3,azure]"

check-uv:
	@command -v $(UV) >/dev/null || { \
		echo "uv is required for bootstrap and pre-commit hooks. Install it from https://docs.astral.sh/uv/"; \
		exit 1; \
	}

bootstrap: check-uv ## Recommended contributor setup: uv-managed deps and git hooks
	$(UV) run --extra dev --group dev pre-commit install
	$(UV) run --extra dev --group dev pre-commit install --hook-type commit-msg

format: ## Format code with black (excludes generated files)
	$(BLACK) src/ tests/ scripts/ $(STORAGE)/src/
	@echo "✓ Code formatted successfully (_generated.py excluded via pyproject.toml)"

lint: ## Run linter (ruff) on source code (both distributions)
	$(RUFF) check src/ $(STORAGE)/src/
	@echo "✓ Linting passed"

lint-all: ## Run linter (ruff) on source and tests
	$(RUFF) check src/ $(STORAGE)/src/ tests/
	@echo "✓ Source and test linting passed"

typecheck: ## Run type checker (mypy) on source code (both distributions)
	$(MYPY) src/adcp/ $(STORAGE_SRC)/
	@echo "✓ Type checking passed"

typecheck-all: typecheck test-type-checks test-type-checks-pyright check-type-ignore-contract ## Run all type-check contracts
	@echo "✓ All type-check contracts passed"

# THE TWO SUITES WRITE TO SEPARATE ARTIFACT PATHS, because `addopts` names ONE and the
# last run therefore wins. Measured 2026-11-17: the emission gate ran after the SDK suite
# and `test-results/report.json` held 2,609 pairs where a reader expected 17,000 tests --
# so the SDK figure had to be read off a terminal log, which is the thing artifacts exist
# to stop. A fixed path is a footgun whenever two suites exist.
gate: ## THE emission gate: a schema-valid payload is accepted, an invalid one refused, the dump valid
	$(PYTEST) tests_emit/test_the_grade_is_green.py::test_this_pair_meets_the_contract \
		$(EMIT_DIST) \
		--junitxml=test-results/gate/junit.xml \
		--json-report-file=test-results/gate/report.json

# THE EMISSION SUITE: 94 files of emission invariants, and until this target nothing ran
# them. `make test` is `tests/` only, `gate` above names ONE node id of ONE file, and
# `ci-local` named neither -- so every merge in this project was approved against gates that
# did not cover what was being changed. It cost twice in two days: `domains.mirrored()` was
# deleted by the next whole re-emission with
# `test_emit.py::test_the_committed_tree_is_what_a_fresh_run_emits` sitting right there
# covering it, and `8e64bafe5` took `test_union_dispatch.py` from 15 passed to 2 failed, 13
# passed with `make test` and `make gate` both green.
#
# ONE PROCESS PER FILE, AND THAT IS THE WHOLE OF WHY IT TERMINATES. Measured 2026-11-19:
# as ONE pytest process the suite reached 26% of its 11,970 items in 50 m 40 s and printed
# nothing for a 20 m 33 s stretch at exactly the 25% mark, because two of its tests are
# unbounded and a PER-TEST backstop cannot be trusted to cut them --
# `pytest-timeout`'s default `signal` method arms a one-shot ITIMER_REAL that
# `hypothesis`'s GC callback can swallow and that `codegen.harness.within` clears in its
# own `finally`. Sharded, every file is bounded twice by something OUTSIDE the interpreter
# being bounded: `--timeout-method=thread` (a timer thread, which neither failure mode
# reaches) and `timeout(1)` around the process. A hang is then one file's, named in one
# `.status` file, with the other 93 still reported.
#
# THE SUBJECT IS A WILDCARD, so a file added later is run without anyone remembering --
# which is the half `test_union_dispatch.py` did not have. NOTHING IS EXEMPT: the one node
# this suite does not run is `tests_emit/conftest.py`'s `UNBOUNDED`, which is a bound and not
# an allowlist, and it is reported as `XFAIL [NOTRUN]` with its measurement rather than
# deselected.
#
# THIS TARGET IS RED TODAY AND IS NOT IN `ci-local`. 493 nodes over 53 files fail at
# `6263d7b2e`, and an enumerated list of 493 is a second backlog rather than a ratchet, so
# they are TRIAGED BY CAUSE in `FINDINGS-runner.md` -- with the short list `ci-local` should
# carry, and what has to be fixed or scoped first, named there.
#
# `test_the_grade_is_green.py` is split between the two targets on purpose: `gate` owns
# `test_this_pair_meets_the_contract` (2,570 pairs, 7 failed / 2,563 passed) and must not
# move, so this target takes the OTHER half -- `test_this_pair_has_no_undeclared_approximation`,
# 2,570 pairs that no target ran before this one.
# **THE RUN IS KEYED ON ITS INPUTS: the bundle and the tree** (the owner, 2026-12-13).
# `codegen.store.emission_key` digests the bundle's own name -- already a content digest for
# a patched one -- and every file of the emitted tree. So a run over the same pair writes the
# same directory and a run over a different pair cannot be read as it.
#
# This replaces one shared `test-results/emit/suite`, which was cleared and rewritten as each
# subject finished. Two readings went wrong on it in one day: a mid-run read saw 115 of 120
# subjects and reported 141 failures against 192, and a figure quoted after a regeneration
# could still describe the tree before it. `suite` is kept as a symbolic link to the newest
# key, so a caller that spells the old path keeps working and `_red.txt` stays where the
# report says it is.
#
# `:=` and not `=`, so the key is computed ONCE per make invocation rather than per use.
EMIT_KEY := $(shell PYTHONPATH=.:src:tests_emit $(PYTHON) -c "import fresh, pathlib; from codegen import store; print(store.emission_key(fresh.BUNDLE, pathlib.Path('src/adcp/types/_schemas')))" 2>/dev/null || echo unkeyed)
EMIT_OUT := test-results/emit/$(EMIT_KEY)
# THE TWO LONG POLES FIRST, because `xargs` starts the subjects in the order it is given
# them and the last one started decides the wall clock. Measured: `test_emit.py` is 19 min
# and the approximation half 17 min, against 2,344 s of CPU for the other 92 files together.
# It is a scheduling order and not an exemption -- every subject still runs.
# **THE APPROXIMATION CLAUSE IS TWO SHARDS, because one subject held the whole wall.**
# Measured as a simultaneous pair (`test-results/pair/RESULT.md`): the subject alone was
# 1,712 s of a 1,712 s run, and two shards are 848 s and 874 s -- the pole falls **-838 s,
# -49 %** for **+10 s** of duplicated session fixture, with outcomes identical
# (9,468 / 8,912 / 298 / 257 / 1 either way).  `@k/n` is read by the recipe below and
# handed to `survey/_emit_shard_plugin.py`; the union of the shards is the unsharded set,
# proved by collection before any timing and re-proved on this default.
#
# TWO, and not more, because `test_emit.py` at 1,436 s is the pole the moment this one is
# halved: a third shard would buy nothing the next subject does not already cost.
EMIT_FIRST := tests_emit/test_emit.py \
	tests_emit/test_the_grade_is_green.py::test_this_pair_has_no_undeclared_approximation@1/2 \
	tests_emit/test_the_grade_is_green.py::test_this_pair_has_no_undeclared_approximation@2/2
EMIT_SUBJECTS := $(EMIT_FIRST) \
	$(filter-out tests_emit/test_emit.py tests_emit/test_the_grade_is_green.py,$(wildcard tests_emit/test_*.py))
# BOTH BOUNDS ARE SET BY ONE TEST, measured rather than chosen.
# `test_emit.py::test_the_output_is_a_function_of_its_inputs_and_of_nothing_else` is
# **1,012.3 s and green** -- it emits the whole 1,059-document bundle twice in child
# processes and compares -- and `test_emit.py` whole is 1,200.8 s. The next slowest test
# anywhere in the 93 files is 17.7 s and the next slowest file is 211 s. So the per-test
# bound has to clear 1,012 s with room for a 6-way contended run, and a hang in a small file
# therefore costs up to half an hour before it is cut. A lane that wants the tight bound back
# has it one flag away: `make emit-suite EMIT_TEST_TIMEOUT=60 EMIT_SUBJECTS=<file>`.
# A cut is a red with the file named, never a skip.
EMIT_TEST_TIMEOUT ?= 1800
EMIT_FILE_TIMEOUT ?= 2700
# **EIGHT, AND SIX WAS A REASON RATHER THAN A MEASUREMENT -- so this contradicts the reason
# explicitly.**  The old comment read: *"Six, because the box this was measured on has 24
# cores and the suite's own children take more: `test_emit.py` and three others spawn a
# whole `python -m codegen` emission each."*  That is an argument about CORES and about
# child processes, and both halves of it still stand.  What it was not is a timing of 6
# against anything else.
#
# **WHY IT MOVES: AT SIX THIS HARNESS IS WORK-LIMITED, NOT POLE-LIMITED**, which is the
# opposite of `--dist loadfile` and is invisible without the per-subject timings.  LPT over
# the harness's own 108 `.status` files (`docs/plan/splitting-the-approximation-subject.md`):
#
#     107 subjects, 8,522 s of subject-seconds, longest subject 1,286 s
#     EMIT_JOBS = 6  ->  work floor 8,522 / 6 = 1,420 s ; pole 1,286 s   <- pole BELOW floor
#     EMIT_JOBS = 8  ->  work floor          = 1,065 s ; pole 1,286 s   <- pole BINDS
#
# So at six there was never anything to split -- the floor was above the pole -- and raising
# the knob is what makes the pole the constraint.  Predicted 1,286 s against a measured
# 1,579 s.
#
# **MEASURED AFTER THE CHANGE: 1,381 s against 1,579 s -- -198 s, 12.5 %.**  Same 9,471 node
# ids, same 301 failed / 8,912 passed / 257 skipped / 1 xfailed.  The prediction was ~95 s
# optimistic and the reason is worth keeping: **subject times are not invariant to the job
# count.**  The approximation subject was 1,286 s at six jobs and **1,382 s at eight**, and
# the 108 subjects summed 8,627 s against 8,946 s -- more concurrency makes every subject
# slower, which an LPT replay over fixed weights cannot see.  The run is now exactly
# pole-limited: wall 1,381 s against a pole of 1,382 s.
#
# **AND THE MEMORY BOUND IS NOT CLOSE, which is what made eight safe rather than merely
# fast.**  Measured by sampling summed RSS across the live children every 5 s
# (`python -m survey suite_memory --watch --pattern "bin/pytest tests_emit"`): **peak
# 11.49 GiB over 19 processes, with 53.8 GiB still available**, and the lowest
# `MemAvailable` seen all run was 43.1 GiB.  The 22.6 GiB estimated from 8 x the largest
# child never happened, because the heavy subjects do not overlap -- the largest single
# child was 2.70 GiB, essentially unchanged from six jobs.  So memory is not what bounds
# this knob on this box; the next bound to check is CPU, at 551 % against 484 % before.
#
# **AND THE BOUND ON THIS KNOB IS MEMORY, NOT CORES.**  The largest emit-suite child is
# 2.83 GiB, so six is ~17 GiB of concurrent demand and eight is ~22.6 GiB.  This box has
# reached GLOBAL OOM -- `journalctl -k` on 2026-11-23 recorded two python workers killed at
# 3.83 and 3.60 GiB after six qemu guests at 8-62 GB had already gone -- so the figure that
# decides this knob is summed concurrent RSS against `MemAvailable`, measured by
# `python -m survey suite_memory --watch`, and NOT the core count.  Twelve would be ~34 GiB,
# which is xdist `loadgroup`'s own measured footprint and spends the reason for keeping this
# harness at all.
#
# `?=` so a box with fewer cores or less memory lowers it without editing this file.
EMIT_JOBS ?= 8

# THE REPORT, which is what makes a sharded run readable as one result. It fails on a
# subject that left no report (a kill, which is what a hang looks like once it is bounded),
# on a nonzero exit, and on any failure -- and it names every failing node, grouped by file,
# because the next thing anyone does with this run is triage it.
define EMIT_REPORT
import json, pathlib, sys

out = pathlib.Path(sys.argv[1])
subjects = sys.argv[2:]
killed, counts, red, seen, slow, silent = [], {}, [], set(), [], []
for status in sorted(out.glob("*.status")):
    rc, secs, subject = status.read_text().split(None, 2)
    subject = subject.strip()
    seen.add(subject)
    slow.append((int(secs), subject))
    report, log = status.with_suffix(".json"), status.with_suffix(".log")
    if not report.exists():
        killed.append(
            f"{subject}: exit {rc} and NO REPORT -- killed before teardown, which is what a"
            f" hang looks like once it is bounded; the stack is in {log}"
        )
        continue
    data = json.loads(report.read_text())
    for key, value in data["summary"].items():
        counts[key] = counts.get(key, 0) + value
    for test in data["tests"]:
        if test["outcome"] not in ("passed", "skipped", "xfailed"):
            red.append(test["nodeid"])
    # **A SUBJECT THAT DID NOT COLLECT IS INVISIBLE IN EVERY OTHER COUNT.**  A module-level
    # import or parametrize failure leaves `summary` at `{"total": 0, "collected": 0}` and
    # `tests` empty, so it adds nothing to `collected`, nothing to `failed` and nothing to
    # `error` -- the run reports N of N subjects while grading N minus this one.  The
    # evidence is in `collectors`, which nothing read, and in the exit code, which this
    # report took and discarded even though the paragraph introducing it claims otherwise.
    # Measured 2026-12-13: SIX modules of 120 were silent this way.
    why = [c for c in (data.get("collectors") or []) if c.get("outcome") == "failed"]
    if int(rc) != 0 and not data["tests"] and (why or not data["summary"].get("collected")):
        first = str(why[0].get("longrepr") if why else "").strip().splitlines()
        silent.append(
            f"{subject}: exit {rc}, collected 0 -- it grades NOTHING and is counted"
            f" nowhere else. {first[0] if first else 'no collector report'}"
        )
for subject in subjects:
    if subject not in seen:
        killed.append(f"{subject}: no shard ran it, so this run ranges over an unknown subset")
print("emission suite over " + str(len(seen)) + " of " + str(len(subjects)) + " subjects: " + ", ".join(
    str(counts[key]) + " " + key for key in sorted(counts) if counts[key]
))
print("slowest subjects: " + ", ".join(s + " " + str(n) + "s" for n, s in sorted(slow, reverse=True)[:3]))
byfile = {}
for node in red:
    byfile[node.split("::")[0]] = byfile.get(node.split("::")[0], 0) + 1
(out / "_red.txt").write_text("\n".join(sorted(red)) + "\n")
print(str(len(red)) + " failing nodes over " + str(len(byfile)) + " files, every one of them named in " + str(out / "_red.txt"))
for name in sorted(byfile, key=lambda f: -byfile[f]):
    print("  " + str(byfile[name]).rjust(4) + "  " + name)
for line in killed:
    print("  KILLED " + line)
for line in silent:
    print("  DID NOT COLLECT " + line)
if silent:
    print(
        str(len(silent)) + " subject(s) collected nothing, so this run grades "
        + str(len(seen) - len(silent)) + " of " + str(len(subjects)) + " subjects"
    )
sys.exit(1 if (red or killed or silent) else 0)
endef
export EMIT_REPORT

emit-suite: ## THE emission suite: one bounded pytest process per file, with every failure named and attributed
	@mkdir -p $(EMIT_OUT)
	@# EVERY ARTIFACT OF THE PREVIOUS RUN GOES, not just the statuses: a shard that is
	@# killed leaves no report, and a STALE report under that name would be read as this
	@# run's and called green -- the one failure the reconciliation may not have.
	@rm -f $(EMIT_OUT)/*.status $(EMIT_OUT)/*.json $(EMIT_OUT)/*.xml $(EMIT_OUT)/*.log
	@# **AND IT SAYS WHEN IT IS INCOMPLETE, which the key alone cannot.**  The key names the
	@# INPUTS, so two runs over one bundle and one tree share it -- and a reader who opens the
	@# directory while such a run is in flight sees the subjects that happen to have finished.
	@# Measured 2026-12-13, before the key existed: a mid-run reading took 115 of 120 subjects
	@# and reported 141 failures against 192.  `_running` exists for the length of the run and
	@# `survey/emit_suite_causes.py` refuses a directory carrying it, so the key answers WHICH
	@# inputs and the marker answers WHETHER the run finished.
	@date -u +%Y-%m-%dT%H:%M:%SZ > $(EMIT_OUT)/_running
	@# `suite` points at the newest key, so `emit_suite_causes`' default path and the
	@# report's own `_red.txt` reference keep resolving without every reader learning the key.
	@# `ln -sfn` into an existing DIRECTORY creates the link INSIDE it, so a directory left by
	@# a pre-key run has to go first. Removed only when it is not already the link.
	@[ -L test-results/emit/suite ] || rm -rf test-results/emit/suite
	@ln -sfn "$(EMIT_KEY)" test-results/emit/suite
	@echo "emission run keyed $(EMIT_KEY) -- bundle and tree; artifacts in $(EMIT_OUT)"
	@# **A SUBJECT MAY CARRY `@k/n` AND IS THEN ONE SHARD OF ITSELF.**  `xargs` shards per
	@# SUBJECT and cannot divide one, so a subject bigger than the rest of the run holds the
	@# wall once the harness has idle capacity.  The suffix is stripped before pytest sees
	@# the node id and handed to `survey/_emit_shard_plugin.py`, which DESELECTS all but
	@# every n-th collected item.  It changes the ASSIGNMENT of cases to processes and not
	@# what a case grades: the union of the n shards is the unsharded set with each item in
	@# exactly one shard, proved by collection before any timing was taken.
	@#
	@# The plugin is loaded for EVERY subject and is inert without `ADCP_EMIT_SHARD`, so a
	@# sharded and an unsharded run differ in their SUBJECT LIST and in nothing else -- which
	@# is what makes a before/after pair comparable.
	@#
	@# `name` carries the shard, or two shards of one subject would overwrite each other's
	@# `.status`, `.json` and `.log` and the run would report half of itself.  The `.status`
	@# records the subject AS WRITTEN, including the suffix, because `EMIT_REPORT`'s "no shard
	@# ran it" check matches these strings against `EMIT_SUBJECTS`.
	@printf '%s\n' $(EMIT_SUBJECTS) | xargs -P $(EMIT_JOBS) -I{} sh -c 'subject="{}"; \
		node="$$subject"; shard=""; \
		case "$$subject" in *@*) node="$${subject%@*}"; shard="$${subject##*@}";; esac; \
		name=$$(printf %s "$$subject" | sed -e "s|^tests_emit/||" -e "s|\.py$$||" -e "s|::|--|g" -e "s|@|--shard|" -e "s|/|-of-|"); \
		started=$$(date +%s); \
		ADCP_EMIT_SHARD="$$shard" \
		timeout -k 10 $(EMIT_FILE_TIMEOUT) $(PYTEST) "$$node" -q -p no:cacheprovider \
			-p survey._emit_shard_plugin \
			--timeout=$(EMIT_TEST_TIMEOUT) --timeout-method=thread \
			--junitxml=$(EMIT_OUT)/$$name.xml --json-report-file=$(EMIT_OUT)/$$name.json \
			> $(EMIT_OUT)/$$name.log 2>&1; \
		rc=$$?; \
		printf "%s %s %s\n" "$$rc" "$$(( $$(date +%s) - started ))" "$$subject" > $(EMIT_OUT)/$$name.status'
	@# `rc=$$?` IS TAKEN OFF THE COMMAND AND NOT OFF A PIPELINE, which is the one way this
	@# harness can lie: a `pytest ... | tail` records `tail`'s status, every file reports
	@# rc=0, and a suite with 493 failures reads as green. Measured on another lane's slice
	@# script on 2026-11-19. Nothing here pipes, and EMIT_REPORT grades the JSON report as
	@# well as the exit code, so a wrong rc cannot carry a run on its own.
	@rm -f $(EMIT_OUT)/_running
	@$(PYTHON) -c "$$EMIT_REPORT" $(EMIT_OUT) $(EMIT_SUBJECTS)

# **THE SUITE RUNS ACROSS CORES, AND `loadfile` IS THE MEASURED CHOICE.**  `tests/` was
# 91 % of ONE core on a 24-core box, so every saving taken inside that core had a 20-30 %
# ceiling.  Measured at `daa62b3e9` (`docs/plan/suite-parallelism.md`): serial 17:47.17,
# `-n 12 --dist loadfile` **3:17.86**, `--dist loadscope` 3:30.23 — a 5.4x fall in wall,
# inside the owner's ten-minute budget.  Equality is asserted PER SCENARIO and not by the
# summary line: 18,817 JUnit rows compared row by row against serial, **0 outcomes
# differing** in either mode, nothing dropped, reordered or re-verdicted.  `loadfile` wins
# by 12 s and 173 CPU-seconds because `loadscope` splits a file at class boundaries and
# pays import and fixture setup again for it.
#
# The price is stated rather than hidden: CPU rises 68 %, 977 -> 1,641 CPU-seconds, because
# each worker imports the whole `adcp` graph and builds its own session fixtures.  Nothing
# in `tests/` refuses to parallelise — the four files that start an HTTP server all bind
# `("127.0.0.1", 0)` so the kernel assigns a free port, and `_ensure_pydantic_schemas` is
# idempotent.
#
# **`PYTEST_WORKERS` IS THE OFF SWITCH AND IT EXISTS FOR SHARED BOXES.**  Several worktrees
# grading at once multiply workers by lanes, and 12 was measured one heavy run at a time.
# `PYTEST_WORKERS=0` runs serially; any other value is passed to `-n` unchanged.
PYTEST_WORKERS ?= 12
PYTEST_DIST := $(if $(filter 0,$(PYTEST_WORKERS)),,-n $(PYTEST_WORKERS) --dist loadfile)

# **THE SCHEDULER IS PER SUITE, AND UNIFYING THESE TWO VALUES REINTRODUCES 156 ERRORS.**
#
# `PYTEST_DIST` above is `tests/` and keeps `loadfile`.  `EMIT_DIST` below is `tests_emit/`
# and takes `loadgroup`.  They differ because the two suites were MEASURED separately and
# gave opposite answers -- a matched pair each, same commit, back to back, both halves
# instrumented, node-id sets diffed over the full set.
#
# `tests_emit/` (`test-results/ranking/matched-pair-2.md`):
#
#     loadfile 2,124 s   loadgroup 1,324 s    62 %, 800 s saved
#     12,112 collected and 12,112 RUN on both halves, node-id sets IDENTICAL,
#     0 outcomes changed, peak RSS 4.35 -> 4.09 GiB, 0 worker deaths
#
# `tests/` (`test-results/ranking/sdk-pair.md`) -- the OPPOSITE:
#
#     loadfile 634 s     loadgroup 628 s      99.0 %, six seconds on ten minutes
#     0 errors           156 ERRORS           +11 % CPU, +468 s
#
# **WHY THEY DIFFER, and it is a fact about `tests/` rather than about the scheduler.**
# `--dist loadgroup` keeps the tests of one `xdist_group` on one worker and distributes
# everything else per TEST, exactly as `--dist load` does.  `tests/` carries **zero**
# `xdist_group` marks, so under `loadgroup` every test spreads and the file-level
# co-location that 156 tests silently depend on is withdrawn -- all 156 are pytest-asyncio
# fixture-setup errors over 12 files under `tests/conformance/reporting/`, which use module-
# and loop-scoped async fixtures.  `loadfile` was doing a grouping job that no mark
# declares, which is `adcp-client-python`'s own row on that suite.
#
# `tests_emit/` is the mirror image: it carries THREE marks -- `the_wheel`, `witness` and
# `graded_reports` -- written for a scheduler the suite did not use and therefore inert.
# **They become LOAD-BEARING the moment `EMIT_DIST` is used**, and a future reader removing
# one would silently repartition the suite rather than see a failure.
#
# So a reader who "tidies" these into one variable gets a green wall clock on `tests/` and
# 156 errors.  The figures above are why there are two.
EMIT_WORKERS ?= 12
EMIT_DIST := $(if $(filter 0,$(EMIT_WORKERS)),,-n $(EMIT_WORKERS) --dist loadgroup)

test: ## Run SDK test suite with coverage
	$(PYTEST) tests/ -v $(PYTEST_DIST) --cov=src/adcp --cov-report=term-missing \
		--junitxml=test-results/sdk/junit.xml \
		--json-report-file=test-results/sdk/report.json
	@echo "✓ All tests passed"

test-fast: ## Run SDK tests without coverage (faster)
	$(PYTEST) tests/ -v $(PYTEST_DIST) \
		--junitxml=test-results/sdk/junit.xml \
		--json-report-file=test-results/sdk/report.json
	@echo "✓ All tests passed"

test-type-checks: ## Run adopter-pattern type-check suite (mypy --strict, zero type: ignore allowed)
	$(MYPY) --strict tests/type_checks/
	@echo "✓ Adopter type-checks passed"

test-type-checks-pyright: ## Run the adopter-pattern type-check suite under pyright (see scripts/run_pyright_type_checks.py)
	$(PYTHON) scripts/run_pyright_type_checks.py

check-type-ignore-contract: ## Fail if adopter type-check fixtures use type: ignore suppressions
	$(PYTHON) scripts/check_type_ignore_contract.py
	@echo "✓ Adopter type-check fixtures contain no type: ignore suppressions"

test-generation: ## Run only code generation tests
	$(PYTEST) tests/test_code_generation.py -v
	@echo "✓ Code generation tests passed"

regenerate-registry: ## Regenerate registry types from OpenAPI spec
	@echo "Generating registry types from OpenAPI spec..."
	$(PYTHON) scripts/generate_registry_types.py
	@echo "✓ Registry types regenerated"

validate-generated: ## Validate generated code (syntax, imports, and equality with a regeneration)
	@echo "Validating generated code..."
	@$(PYTHON) -m py_compile src/adcp/types/_generated.py
	@$(PYTHON) scripts/generate_versioned_stubs.py --check
	@$(PYTHON) scripts/generate_types.py --check
	@$(PYTHON) scripts/generate_versioned_bases.py --check
	@echo "✓ Generated code validation passed"

pre-push: format lint typecheck-all test validate-generated ## Run all checks before pushing (format, lint, typecheck, test, validate)
	@echo ""
	@echo "================================"
	@echo "✓ All pre-push checks passed!"
	@echo "================================"
	@echo ""
	@echo "Safe to push to remote."

# THE TREE-IMPORT OBLIGATION IS IN `ci-local` AND `emit-suite`'s RED IS NOT.
# `tests_emit/test_the_tree_imports.py` asserts that every module a fresh run emits
# imports and that every class of it resolves, PER MODULE. It was written, correct, and on
# no path any lane runs: `gate` is one node id of `test_the_grade_is_green.py`, the three
# targets above are `tests/` only, and the one target collecting `tests_emit/test_*.py` is
# `emit-suite`, which line 97 declares red and out of `ci-local`.
#
# WHAT THAT COST, measured 2026-11-20 (`adcp-client-python-lfir`): a restatement collapse
# left `core/signal_coverage_forecast.py` naming `ForecastRateRange` with no import for it,
# 18 modules then failed to import, and `./check` read `emitted 1059 / refused 0` the whole
# time -- which is what `./check`'s own docstring says those numbers cannot see. `make gate`
# did catch it, at 2,444 passed / 12 failed, but only after 15 minutes and only as 12
# contract pairs rather than as the one module that broke.
#
# ONE FILE AND NOT THE SUITE. It is green at trunk, so adding it cannot make this target
# worse, and `emit-suite`'s 493 failures over 53 files are a separate decision that is not
# taken here.
tree-imports: ## Every module a fresh run emits imports, asserted per module
	$(PYTEST) tests_emit/test_the_tree_imports.py \
		--junitxml=test-results/tree-imports/junit.xml \
		--json-report-file=test-results/tree-imports/report.json

ci-local: lint typecheck-all test validate-generated tree-imports ## Run core CI checks locally (without formatting)
	@echo ""
	@echo "================================"
	@echo "✓ All CI checks passed!"
	@echo "================================"

clean: ## Clean generated files and caches
	rm -rf build/
	rm -rf dist/
	rm -rf dist-storage/ $(STORAGE)/build/ $(STORAGE)/src/*.egg-info
	rm -rf *.egg-info
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf .ruff_cache/
	rm -rf .coverage
	rm -rf htmlcov/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	@echo "✓ Cleaned all generated files and caches"

build: ## Build distribution packages (adcp into dist/, adcp-reporting-storage into dist-storage/)
	$(PYTHON) scripts/bundle_schemas.py
	python -m build
	python -m build --outdir dist-storage/ $(STORAGE)
	@echo "✓ Distribution packages built"

# Development workflow commands

quick-check: lint test-fast ## Quick check (lint + fast tests) for rapid iteration
	@echo "✓ Quick check passed"

full-check: pre-push ## Alias for pre-push (full check before committing)

# Schema workflow

check-schema-drift: ## Check if schemas are out of sync with upstream
	@echo "Checking for schema drift..."
	@$(PYTHON) scripts/sync_schemas.py --no-skills
	@$(PYTHON) scripts/fix_schema_refs.py
	@$(PYTHON) scripts/generate_types.py --check
	@if git diff --exit-code schemas/cache/; then \
		echo "✓ Schemas are up-to-date"; \
	else \
		echo "✗ Schemas are out of date!"; \
		echo "Run: make regenerate-schemas"; \
		git diff schemas/cache/; \
		exit 1; \
	fi

# Help users understand what to run
.DEFAULT_GOAL := help

# THE ONE COMMAND. Run all three suites, keep every run, then print the table.
#
# This is the duty after finishing anything, and it is one target because it used to be
# three invocations with three spellings -- `./verify`, `make emit-suite`, `python -m pytest
# tests/` -- so a report could name two suites of three and look complete. Each suite exits
# non-zero when it has failures, which is the normal case, so `-` keeps the next one running
# and the table at the end is the result.
regenerate: ## THE WHOLE REBUILD: emit the tree, rebuild the naming layer IN ORDER, then the three suites
	@# **THE ORDER IS THE POINT, and it is not the order the runbook listed.**
	@# `survey/adapter_surface.py --write` screens every row by asking whether the target's
	@# module BINDS the word, so every generated module it reads has to be current when it
	@# runs -- and `src/adcp/types/<domain>.py` is generated by `codegen.mirror.compositions`,
	@# which no phase of `docs/adapter-surface-pipeline.md` used to run.  Measured 2026-12-13
	@# with the compositions AFTER the join instead: the screen refused 85 rows against a
	@# stale `adagents.py` and **31 `AuthorizedAgents<N>` words left `adcp.types.__all__`**
	@# while their target classes existed throughout.  No count showed it -- the words were
	@# absent rather than raising, and `BOUND` cannot see a row the writer declined.
	@#
	@# ONE EMISSION WRITER, enforced.  Two on one tree race: a second run started while the
	@# first was mid-write left 145 files partially written and the tree had to be restored
	@# from HEAD.  `pgrep` is matched on the python process and not the shell, because
	@# `pgrep -f` also matches the command asking the question.
	@if [ "$$(pgrep -af 'python -m codegen' | grep -cE '^[0-9]+ python' || true)" != "0" ]; then 	    echo "regenerate: an emission is already running; one writer at a time" >&2; exit 1; 	 fi
	@echo "=== 1/4 the tree, over tree_population()'s documents"
	@PYTHONPATH=.:src:tests_emit $(PYTHON) -c "import sys, fresh; sys.path.insert(0, 'tests_emit'); from test_emit import tree_population; import pathlib; pathlib.Path('test-results/.regenerate-population').write_text('\n'.join(tree_population())); print(fresh.BUNDLE)" > test-results/.regenerate-bundle
	@$(PYTHON) -m codegen --bundle "$$(cat test-results/.regenerate-bundle)" 	    --tree src/adcp/types/_schemas --package src/adcp/types 	    $$(tr '\n' ' ' < test-results/.regenerate-population)
	@echo "=== 2/4 the domain compositions, BEFORE the join"
	@PYTHONPATH=.:src $(PYTHON) -m codegen.mirror.compositions
	@echo "=== 3/4 the naming layer: the joins, the resolution, then the renderers"
	@# **THE JOIN NEEDS FOUR DUMPS AND ONLY ONE IS OWED PER RUN.**
	@# `docs/adapter-surface-pipeline.md`'s own table: `up-961.sig.json` and
	@# `up-1021.sig.json` are functions of two commits in this repository's history and
	@# `our-was.json` of the 3.2 emission -- "re-take it: never".  Only `--dump-ours` moves,
	@# because the tree moved. The three inherited dumps live under `test-results/`, which
	@# is gitignored, so a fresh checkout has to take them from history first; this refuses
	@# rather than joining over a dump it cannot find.
	@for d in up.sig.json k-up-1021.sig.json int-our-was.json; do 	    [ -f "test-results/join/$$d" ] || { 	      echo "regenerate: test-results/join/$$d is missing -- take phase 1's dumps first," >&2; 	      echo "            see docs/adapter-surface-pipeline.md 'Run the phases'" >&2; exit 1; }; 	 done
	@PYTHONPATH=.:src $(PYTHON) survey/adapter_surface.py --dump-ours test-results/join/regen-our.json
	@PYTHONPATH=.:src $(PYTHON) survey/adapter_surface.py 	    --ours test-results/join/regen-our.json --upstream test-results/join/k-up-1021.sig.json 	    --table survey/adapter-surface-10.2.1.tsv
	@# `--patch-sets-was` names the sets in force when `our-was.json` was dumped. Without it
	@# the prior join applies the whole BUILD to the 3.2 bundle, and a whole-file replacement
	@# authored against a 3.3 document cannot apply to a 3.2 one -- `patch._authored_against`
	@# refuses it by digest, which is the refusal working and not an obstacle.
	@PYTHONPATH=.:src $(PYTHON) survey/adapter_surface.py 	    --ours test-results/join/regen-our.json --upstream test-results/join/up.sig.json 	    --ours-was test-results/join/int-our-was.json 	    --patch-sets-was patches/8525 patches/8735 patches/ejmg patches/renders-untitled-branch 	    --table survey/adapter-surface-9.6.1.tsv 	    --union-table survey/adapter-surface-10.2.1.tsv
	@# **THE RESOLUTION RUNS AFTER THE JOINS AND BEFORE EVERY RENDERER** (architecture
	@# §10a; docs/plan/alias-layer.md).  The 9.6.1 join above produced its TABLE only;
	@# the resolution reads both join tables plus the live surface and rewrites
	@# survey/identifier-resolution.tsv, and every writer below renders rows from it --
	@# the adapter writer, emit_legacy_names, the facade, the stubs each REFUSE an
	@# identifier with no row, a row this tree does not bind, and a table whose recorded
	@# emitted-tree digest is not the committed tree's.
	@#
	@# NOT SELF-CONSISTENT IN ONE PASS AFTER A SURFACE-MOVING TREE CHANGE: the table's
	@# value column is derived from the LIVE surface, so the first run after such a
	@# change refuses in a renderer with the identifiers named; re-run this step and the
	@# renderers once the producers' lists have settled.  The refusal is the signal --
	@# a missing row is a build failure, never a silent rebinding.
	@PYTHONPATH=.:src $(PYTHON) -m survey resolution --write
	@# The render pass: the same join inputs (deterministic, the table rewrite is a
	@# byte-for-byte no-op), now with --write so the modules are rendered FROM the rows
	@# the resolution just decided.
	@PYTHONPATH=.:src $(PYTHON) survey/adapter_surface.py 	    --ours test-results/join/regen-our.json --upstream test-results/join/up.sig.json 	    --ours-was test-results/join/int-our-was.json 	    --patch-sets-was patches/8525 patches/8735 patches/ejmg patches/renders-untitled-branch 	    --table survey/adapter-surface-9.6.1.tsv 	    --union-table survey/adapter-surface-10.2.1.tsv 	    --write src/adcp/types
	@PYTHONPATH=.:src $(PYTHON) -m survey emit_legacy_names
	@PYTHONPATH=.:src $(PYTHON) scripts/regenerate_facade.py
	@PYTHONPATH=.:src $(PYTHON) -m codegen.mirror.stubs
	@# THE GATE IS NOT A COUNT.  A `BOUND` total cannot see a word that left, so ask the
	@# surface: does every module import, and does any live `__all__` name a word that raises?
	@PYTHONPATH=.:src $(PYTHON) scripts/regenerate_check.py
	@echo "=== 4/4 the three suites"
	@$(MAKE) --no-print-directory suites-run

suites-run: ## THE ONE COMMAND: run harness + emission + SDK, keep the runs, print the table
	@stamp="$$(date -u +%y%m%d-%H%M)-$$(git rev-parse --short=9 HEAD)"; \
	 [ -n "$$(git status --porcelain)" ] && stamp="$$stamp-dirty"; \
	 export SUITE_STAMP="$$stamp"; \
	 scripts/suite.sh harness || true; \
	 scripts/suite.sh emission || true; \
	 scripts/suite.sh sdk || true; \
	 python scripts/suites.py

# print the three suites as a table, from the kept runs
suites: ## The three suite figures: harness, emission, SDK -- from test-results/runs/
	@python scripts/suites.py

suites-history: ## Every kept suite run, oldest first, with the delta
	@python scripts/suites.py --history
