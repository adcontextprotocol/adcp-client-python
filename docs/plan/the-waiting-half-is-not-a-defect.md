# The waiting half: four verdicts, and none of them is a defect

The five files that wait rather than compute. One — the tracker clause — is being deleted on
the owner's ruling that beads hygiene belongs to the skills. **For the remaining four the
verdict is the same: the subprocess IS the thing under test, so the wait is the
measurement.**

Figures from `test-results/suite-timing/census-n12/per-file.tsv`. The earlier run
(`full-n12`) gave 620.7 / 489.0 / 200.8 / 150.1 s of wait for the same four — the WALLS move
with contention between runs and the RATIOS do not, which is why the verdicts rest on the
ratio and on each file's own argument rather than on a wall figure.

| file | busy | cpu | wait | ratio | tests | verdict |
|---|---|---|---|---|---|---|
| `test_the_wheel_is_the_artifact.py` | 476.0 s | 4.8 s | 471.3 s | 100.0× | 9 | **the subprocess is the test** |
| `test_type_checker.py` | 355.1 s | 7.1 s | 348.0 s | 49.9× | 8 | **the subprocess is the test** (weakest of the four) |
| `test_readme_executes.py` | 186.3 s | 1.3 s | 184.9 s | 140.1× | 6 | **the subprocess is the test** |
| `test_the_bundle_a_module_reads.py` | 111.1 s | 0.0 s | 111.1 s | 3,703× | 3 | **the subprocess is the test, and in-process is impossible** |

1,115.3 s of wait across the four, and every second of it is a child process that exists
because a *fresh, foreign or separate* process is the property being graded.

## 1. `test_the_wheel_is_the_artifact.py` — OURS, and doubly load-bearing

The work is ours (building our own wheel with `uv`/`pip`), so by the taxonomy it is not an
external dependency. But the subprocess is load-bearing and **the file already argues why an
in-process or copy-based substitute cannot stand in**:

> **WHY A COPYTREE IS NOT THIS READING, which is the gap this file closes.** …That is the
> right instrument for reading 7 … and it cannot see a packaging decision AT ALL: a
> copytree copies whatever is in the tree, so `[tool.setuptools.packages.find]` and
> `[tool.setuptools.package-data]` are unread by every check this suite had. Those two
> declarations are the whole of what decides which files ship.

And the environment must be *scrubbed*, not merely separate:

> This suite runs with `PYTHONPATH=.:src` … and the shared `.venv` carries an editable
> `.pth` … Either one makes `import adcp` resolve to a SOURCE TREE inside a subprocess that
> inherits the environment, and then every import below passes for free while saying
> nothing about the wheel.

So the child is load-bearing twice over: it must be a different process AND a different
environment. Reading 8 is *"installs into an environment that has never seen this
repository"*. **Nothing to repair.**

## 2. `test_type_checker.py` — OURS to call in-process, and the one with a real argument on both sides

`[sys.executable, "-m", "mypy", "--no-incremental"]`. `mypy.api.run()` exists, so in-process
is technically available and would be worth ~348 s. **I am not proposing it**, and the
reason is in the file:

> **`mypy` is an instrument and not a dependency**, which is why this skips rather than
> fails where it is absent … Where it IS installed this is a hard gate -- the configuration
> it reads is `[tool.mypy]` in `pyproject.toml`, which names the files and the two missing
> type surfaces it is allowed not to know, **so the run here and a run by hand grade the
> same thing**.

That last clause is the load-bearing property, and it is about EQUIVALENCE WITH THE
CONTRIBUTOR'S SURFACE rather than about process isolation: an in-process `mypy.api.run()`
takes a constructed argument list, which is a SECOND DERIVATION of a configuration the CLI
reads for itself — the precise shape of defect this tree keeps finding, and `--no-incremental`
would need its cache isolated by hand on top.

**This is the weakest of the four and I say so rather than round it up.** It is the one a
future lane could revisit if someone can preserve "the run here and a run by hand grade the
same thing" another way. On today's evidence there is nothing to repair.

## 3. `test_readme_executes.py` — OURS, and running it is the test

> A README is executable documentation: every example it prints is RUN, never reviewed.

The fences are commands a reader types, and the file exists because four README claims were
false at once. A fence executed in the grading interpreter — with the repo on `sys.path` and
the suite's `PYTHONPATH` — is not the thing a reader would run, which is the same hole the
wheel file names. **Nothing to repair.**

## 4. `test_the_bundle_a_module_reads.py` — OURS, and in-process is not merely unwise

It imports every test module in a child and reports which bundle each holds. Two reasons,
and the second is absolute:

> The child's return code is the first reading: a module that cannot be imported at all is
> reported as that rather than as an absence, which is the failure shape
> `adcp-client-python-lzzj.9` found (two modules ERRORED at setup) arriving one step earlier.

And **importing ~107 test modules into the grading interpreter would destroy the grading
premise.** `tests_emit/fresh.py`: *"a process has exactly one `adcp.types.constraints`"*, and
*"a test module that imported `adcp.types._schemas` first would have bound the committed
tree irrevocably"*. So the child is not an optimisation to undo — it is the only place this
reading can happen at all. At 3,703× it is the highest ratio in the suite and the clearest
verdict. **Nothing to repair.**

## THE FINDING

**The waiting half is not a defect.** It decomposes into exactly two things and neither is
one:

* **load-bearing subprocesses** — 1,115.3 s across these four, every one grading a property
  that only exists outside the grading interpreter: a wheel in a virgin environment, a
  contributor's CLI, a README command, a fresh import;
* **contention** — every other file in the top fifteen sits at **1.3–2.2×**, which is the
  box descheduling a worker and not the suite waiting on anything. The run that produced
  these figures measured its own contention factor at ~2.0×.

The one genuine dependency question in the five — a test shelling out to the `bd` CLI and a
database — was the tracker clause, and the owner has already ruled it out of the tree.

So `busy_total` 11,680 s against `cpu_total` 5,810 s was never half a suite of waste. It is
~19 % load-bearing child processes and the rest a loaded box, and the correct reading of
"half of all busy time is not CPU" is that **the ratio was measuring the box, not a defect.**
