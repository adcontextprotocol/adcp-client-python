# The worktree environment: why a child process imports another lane's tree

Nine worktrees share one Python environment by symlink. Its editable `.pth` names one of
them. A pytest run in any other worktree therefore grades two trees: its own in the
grading process, and `/srv/ws/adcp-client-python` in every child process it spawns.

This document states the defect, what it costs, why the existing fix cannot reach it, and
what to run instead. `scripts/worktree_env.sh` is the repair and
`tests_emit/test_a_child_imports_this_worktree.py` is the guard.

Every figure below was taken in `/srv/ws/wt-literal` on 2026-11-20 and is reproducible
with the commands shown.

---

## 1. The measurement

The environment is one file, reached nine ways:

```console
$ stat -c '%i %n' .venv/bin/pytest /srv/ws/adcp-client-python/.venv/bin/pytest
30959706 .venv/bin/pytest
30959706 /srv/ws/adcp-client-python/.venv/bin/pytest
```

Its editable install names a single tree:

```console
$ cat .venv/lib/python3.12/site-packages/__editable__.adcp-9.6.1.pth
/srv/ws/adcp-client-python/src
```

So the tree a process imports depends on whether that process is the one pytest started.
Probe both halves with the suite's own `pythonpath` in effect:

```console
$ PYTHONPATH=".:src" .venv/bin/python -c "
import subprocess, sys, adcp
print('in-process', adcp.__file__)
print('child -I  ', subprocess.run([sys.executable,'-I','-c',
    'import adcp;print(adcp.__file__)'], capture_output=True, text=True).stdout.strip())"
in-process /srv/ws/wt-literal/src/adcp/__init__.py
child -I   /srv/ws/adcp-client-python/src/adcp/__init__.py
```

The split holds in every worktree but `/srv/ws/adcp-client-python`, where the two halves
agree by accident. `test-results/worktree-environment-probe.txt` records it for three
other lanes.

The shared environment carries a second symptom of the same cause. A console script's
shebang is written when it is installed, and it names the interpreter of whichever lane
installed it:

```console
$ head -1 .venv/bin/mypy .venv/bin/pytest
==> .venv/bin/mypy <==
#!/srv/ws/wt-wrappers/.venv/bin/python3

==> .venv/bin/pytest <==
#!/srv/ws/adcp-client-python/.venv/bin/python3

$ ls -d /srv/ws/wt-wrappers
ls: cannot access '/srv/ws/wt-wrappers': No such file or directory
```

`.venv/bin/mypy` names a worktree that no longer exists, so it fails with `bad
interpreter` in all nine lanes. Invoke tools as `python -m <tool>` rather than through
`bin/<tool>`, which is what the private environment's report tells you to do.

## 2. Why `pyproject.toml` fixes one half and not the other

`[tool.pytest.ini_options]`'s `pythonpath = [".", "src"]` inserts the rootdir's own paths
at the front of `sys.path`, ahead of the `.pth`. pytest applies it in
`pytest_load_initial_conftests`, before conftest import and before collection, so the
grading process reads the worktree it started in. That decision has its own comment in
`pyproject.toml` and its own guard in `tests_emit/test_one_tree_is_graded.py`.

A child process does not inherit `sys.path`. It rebuilds one from the interpreter, the
environment variables it was given, and the `site-packages` of its prefix. `python -I`
ignores `PYTHONPATH` and the user site directory by design, which leaves the shared
`.pth` as the only thing that decides. No value in `pyproject.toml` reaches that child.

This is why the two guards are separate obligations. `test_one_tree_is_graded.py` reads
`adcp.__file__` and `codegen.__file__` in the grading process and requires one checkout.
`test_a_child_imports_this_worktree.py` spawns `python -I -c` and requires the tree it
reports to be under this worktree. The first passes today in every lane. The second fails
today in every lane but one, which is the point.

## 3. What it costs

The perf program's ranked costs put 663.6 s — 60.7 % of wall across 1,942 spawns — inside
child processes. Each of those figures describes whatever `/srv/ws/adcp-client-python` held
at that hour, not the lane that took the measurement.

The consequence is worse than a mislabelled number. The perf skill's primary instrument is
a pair of worktrees measured at the same moment. Two worktrees sharing this environment
cannot differ in their child half at all, because both children import the same third
tree. So an A/B comparison over the suite's largest population reads zero by construction,
and reads zero whether the change under test helps, hurts, or does nothing.

## 4. Why `make bootstrap` in a worktree is the unsafe repair

`make bootstrap` runs `uv run`, which syncs the project environment. The project
environment is the shared one. Running it inside a worktree repoints the editable `.pth`
to that worktree, for all nine lanes, while they are running.

That converts a defect that mislabels one lane's child processes into one that mislabels
eight other lanes' child processes, silently, mid-flight. It is the same failure in the
other direction. Do not run it to fix this.

The safe shape is a private environment at a path of its own, outside every repository,
used by one lane, writing no file another lane reads.

## 5. The repair

Run the script in the worktree you want to grade:

```console
$ scripts/worktree_env.sh
worktree  /srv/ws/wt-literal
borrows   /srv/ws/adcp-client-python/.venv/lib/python3.12/site-packages  (read-only, third-party packages)
adcp      /srv/ws/wt-literal/src/adcp/__init__.py
codegen   /srv/ws/wt-literal/codegen/__init__.py
status    created
/home/claudeuser/.local/share/adcp-worktree-envs/wt-literal-f0c9da78f3bf
```

It prints the path on stdout and the report on stderr, so `$(scripts/worktree_env.sh)`
captures the path alone. Grade through that interpreter:

```console
$ "$(scripts/worktree_env.sh)/bin/python" -m pytest tests_emit/test_a_child_imports_this_worktree.py
```

To put it in your shell for the session:

```console
$ eval "$(scripts/worktree_env.sh --export)"
```

That sets `UV_PROJECT_ENVIRONMENT`, so any later `uv` command in the lane targets the
private environment instead of the shared one.

The script is idempotent. It rewrites one `.pth` on every run and creates the environment
only when the interpreter is missing, so running it twice changes nothing. It verifies
itself before printing: a child that does not import this worktree's `adcp` and `codegen`
is an error, not a warning.

## 6. What the private environment holds, and what it borrows

The environment is about 60 KB, not 1.4 GB. It carries one file:

```
<env>/lib/python3.12/site-packages/_adcp_this_worktree.pth
    /srv/ws/wt-literal/src
    /srv/ws/wt-literal
    /srv/ws/wt-literal/packages/adcp-reporting-storage/src
    /srv/ws/adcp-client-python/.venv/lib/python3.12/site-packages
    import sys; exec('…coverage.process_startup…')
```

Four decisions are in those lines.

**This worktree's trees come first.** `site` appends each path line in order, so `adcp`,
`codegen`, `tests` and `tests_emit` all resolve from this checkout. That gives a child the
same two halves the grading process has, which is what makes a child's measurement
attributable to a tree.

**The shared `site-packages` is a plain path entry and is never handed to
`site.addsitedir`.** `.pth` files execute only in directories `site` scans. A directory
merely on `sys.path` has its `.pth` files read by nothing. So the shared
`__editable__.adcp-9.6.1.pth` naming another lane is inert here. That is what makes
borrowing the dependencies safe rather than a longer route to the same sibling.

**The shared environment's executable `.pth` lines are carried over.** `a1_coverage.pth`
is how a child process starts measuring coverage. Dropping it would be a new silent
failure of the kind this document exists to end, so the script copies every `import` line
except `_virtualenv`, after the path lines, so the modules they import resolve.

**The environment is built with the shared interpreter.** Compiled extensions are
version-tagged, and a minor-version mismatch fails at import, late and confusingly.

The borrow is the one thing the private environment does not own. A `uv sync` against the
shared environment still changes this lane's third-party packages. That is deliberate: the
source tree is what the defect is about, and the dependencies are pinned exactly. If you
need a lane whose dependencies are also private, install them into the printed path with
`uv pip install --python <env>/bin/python`, which does not need pip inside the
environment.

## 7. Where it refuses

The script writes only under `$XDG_DATA_HOME/adcp-worktree-envs`, or under
`ADCP_WORKTREE_ENVS` if you set it. Before it writes anything it refuses a target that
is:

- inside any worktree `git worktree list` reports;
- inside the git common directory;
- inside the shared environment or its `site-packages`;
- one of `/`, `/home`, `/srv`, `/usr`, `/tmp`, `/var`.

A relative `UV_PROJECT_ENVIRONMENT` resolves against the working directory, which in a
lane is the worktree, so the first rule catches it.

An environment inside a repository is reachable from every other worktree through the
shared `.pth`, which is the failure being repaired. An environment inside the git common
directory travels with the repository. Both are refused rather than documented.

## 8. The guard, and what it does not cover

`tests_emit/test_a_child_imports_this_worktree.py` reads `sys.executable`, so it answers
for the interpreter actually running the suite. It has both directions.
`test_a_child_process_imports_this_worktrees_adcp` is the green one.
`test_the_reading_reddens_when_the_environment_names_a_sibling` builds a checkout that is
not this worktree, builds an environment whose `site-packages` carries an editable `.pth`
naming it, spawns the same probe with the same flags, and requires the same function to
raise.

The mutation uses the real mechanism — a `.pth` in a `site-packages` — rather than a model
of it, and it constructs both halves in `tmp_path`. So the guard does not depend on this
box's layout or on another worktree existing.

Two things stay open.

**Adoption is per lane and nothing enforces it.** The guard fails in a lane that has not
run the script. That is the intended reading, and it means a lane can keep grading a
mixture for as long as it ignores a red test.

**`.venv` in the worktree still points at the shared environment.** The script does not
touch it, because eight lanes read it. A bare `pytest` therefore still runs the shared
interpreter and still fails the guard. Use the printed path.
