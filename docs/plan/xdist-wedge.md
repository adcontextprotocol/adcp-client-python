# The xdist wedge in tests_emit/, and what it actually is

`tests_emit/` never finishes under xdist. It stops at 99 % and stays there. This document
says what the stacks show, which is not what the symptom suggested, and what it would take
to fix. It diagnoses; it changes no production code.

**Two of my own earlier claims were wrong, and the measurement is how I know.** I reported
"every worker gone" and "`--timeout=300` never fires". Both are false. Every worker is
alive, and the timeout fires repeatedly — that is the mechanism, not its absence. A stack
beat the theory.

Every run below used this worktree's private environment from `scripts/worktree_env.sh`,
so the figures describe `/srv/ws/wt-literal`.

---

## 1. The wedge is a timeout-kill and restart loop

One test in `tests_emit/test_emit.py` runs longer than `--timeout=300`. pytest-timeout
kills its worker. xdist restarts the worker, `--dist loadfile` hands it the same file, and
it reaches the same test. That is a closed loop with no exit.

The loop is directly observable. `node down` accumulates while the progress display stays
frozen:

```
node-down count                  1
after 4.5 more minutes           2
progress                    [ 99%]   unchanged throughout
```

`[gw0] node down: Not properly terminated` is pytest-timeout calling `os._exit()` inside
the worker. `--max-worker-restart` has no default limit, so xdist replaces the worker every
time, forever.

So the run does not deadlock. It makes progress and throws it away.

## 2. The stacks, which is what settled it

Taken with `py-spy dump` on a live wedged run. py-spy needs `sudo` here, because
`/proc/sys/kernel/yama/ptrace_scope` is `1`.

**The controller** waits on its event queue with no timeout, which is ordinary and not the
fault:

```
wait (threading.py:359)
get (queue.py:180)
loop_once (xdist/dsession.py:154)
pytest_runtestloop (xdist/dsession.py:138)
```

**Six of seven workers** are idle in `execnet`'s serve loop. They have no work left, because
`--dist loadfile` cannot split one file across workers and the other files are done:

```
wait (threading.py:655)
integrate_as_primary_thread (execnet/gateway_base.py:385)
serve (execnet/gateway_base.py:1273)
```

**The seventh worker** is the whole story:

```
select (selectors.py:415)
_communicate (subprocess.py:2115)
communicate (subprocess.py:1209)
run (subprocess.py:550)
test_the_output_is_a_function_of_its_inputs_and_of_nothing_else (test_emit.py:7294)
```

Its child is a full compile of the whole bundle, and it is running, not blocked:

```
pid 3977227  STAT R  elapsed 236s  cpu 3m56s  rss 1.35 GB
  python -m codegen --bundle schemas/cache/3.2 --tree /srv/ws/.adcp-scratch/... <1,054 documents>
```

`STAT R` and 3m56s of CPU is the point. Nothing is waiting on anything. The work is real.

## 3. Why that test cannot fit in 300 seconds

`test_emit.py:7294` proves the emitter's output is a function of its inputs. It does that by
compiling the entire published bundle **twice**, sequentially, in child processes at two
hash seeds:

```python
for seed in ("0", "12345"):
    into = Path(tempfile.mkdtemp())
    env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": SUBPROCESS_PATH}
    done = subprocess.run([*cmd, str(into), *population()], ...)
```

One compile passed 3m56s of CPU while still running. Two of them, sequentially, cannot
fit in 300 s on this box, with or without xdist. The test carries no timeout marker of its
own, so it inherits the suite's 300 s.

The two seeds are independent: different output directories, different environments, no
shared state. Nothing in the property requires them to run one after the other.

## 4. The four candidate causes, each settled by measurement

| candidate | verdict |
|---|---|
| a worker dying without reporting | **No.** All seven workers alive, `Sl`, with RSS 0.4–2.0 GB. My earlier "every worker gone" was a `pgrep` artifact: xdist workers run `python -u -c "import sys;exec(eval(sys.stdin.readline()))"` and never match the controller's command line. |
| a session fixture deadlocking across workers | **No.** Six workers sit in `execnet`'s serve loop with no work, not in a fixture. |
| a lock or path every worker writes | **No.** `fresh.py` takes `flock(LOCK_EX)` on `/srv/ws/.adcp-cache/fresh-tree/<key>.lock`, which is shared across all nine worktrees — but the lock is per-key and no process was blocked on it. The compile store is a real cross-lane coupling and is not this bug. |
| `pytest_sessionstart` not fork-safe | **No.** It completes in every worker; the run reaches 99 %. |

The controller holds all 14 pipe ends itself and no other process holds any of them, so
there is no orphaned grandchild keeping a pipe open either.

## 5. The second finding: 3 tests a minute was `test_emit.py`, not the directory

The 65-hour figure implied by "3 tests a minute over ~11,840 tests" is wrong. That rate was
sampled during a prefix dominated by `test_emit.py` and a cold compile key.

Measured with `test_emit.py` excluded and everything else held the same — the other 13
files that reach `jsonschema` validation, `-n 7 --dist loadfile`:

```
1,441 passed, 48 failed, 1,489 tests in 57.87 s
```

That is about 1,540 tests a minute, not 3. The slowest twelve:

| seconds | test |
|---|---|
| 33.63 | `test_emit_product.py::test_the_rows_delta_is_reported_with_its_denominator` |
| 12.64 | `test_refuses_check.py::test_every_counting_root_refuses_the_count_its_document_refuses[core/bidding-policy-capability.json]` |
| 12.28 | `test_witness_construction.py::test_the_construction_ranges_over_every_portable_document` (setup) |
| 7.83 | `test_dump_exemptions.py::test_every_violating_uri_pattern_that_reaches_a_pair_is_exempt` |
| 7.10 | `test_immaterial_presence.py::test_each_form_refuses_a_payload_its_document_refuses_and_admits_one_it_admits` |
| 5.40 | `test_decision_set.py::test_every_upstream_reference_this_repository_cites_has_a_sighting` |
| 5.04 | `test_approximation.py::test_no_declaration_the_tree_carries_is_one_its_pair_cannot_put_to_a_draw` |
| ≤2.34 | the remaining five |

**So the cost is concentrated in one file, and that file is the wedge.** This is the
cheaper lever the brief asked about: `test_emit.py` is both the only thing that cannot
finish and the only thing that is slow.

The 48 failures are in files this work did not touch and are not the wedge. They were not
investigated here.

## 6. What it would take, and none of it is mine to place

Three changes, in increasing order of how much they ask of someone else. The first two are
in files held by other lanes, so the exact text is in the reply that accompanied this
document rather than applied here.

**1. Turn the hang into a verdict.** `--max-worker-restart=0` in `pyproject.toml`'s
`addopts`. A worker that dies then fails the run instead of being replaced to die again.
This weakens nothing: the same test fails either way, and the difference is whether anyone
ever sees it. Verified: the section 5 run used this flag and exited cleanly.

**2. Halve the test's wall time by running its two seeds concurrently.** The two compiles
are independent. Running them in parallel instead of in a `for` loop halves the test's wall
time and changes no assertion — the same two trees and the same two reports get compared.
It lands in `tests_emit/test_emit.py`, which is not in this write scope.

**That still does not fit 300 s**, so say it plainly: one full-bundle compile already
exceeds 3m56s of CPU, and this property needs two. Either the compile gets faster or this
test needs a longer budget than the suite default. Raising the suite's timeout is forbidden
and would be wrong — it would hide every other slow test. A per-test
`@pytest.mark.timeout` is the narrow form of the same thing and is a decision for the
owner, not a repair.

**3. The real cost is the compile.** ~4 minutes of CPU to compile 1,054 documents, paid
twice by this one test, is the thing worth removing. That lives in `codegen/`, which
`alias` and `sanitise` hold.

## 7. What this does not claim

- **`tests_emit/` has still never been run to completion.** Section 5 excluded
  `test_emit.py`, which is the file that cannot finish. The directory's full figure is
  unknown and stays unknown until change 1 or 2 lands.
- **Only the 14 files that reach `jsonschema` validation were timed.** The other ~105 files
  in `tests_emit/` are unmeasured. The rate in section 5 is over 1,489 tests, not 11,840.
- **`tests/` is not covered.** `coldpath` owns whether that directory parallelises.
- **The diagnosis does not land in `tests_emit/conftest.py`.** Nothing was edited there.

## 8. Artifacts

All in `test-results/`, in this worktree.

| file | what it holds |
|---|---|
| `wedge-stacks.txt` | the controller's process state and threads while wedged |
| `wedge-worker-stacks.txt` | all seven workers' stacks, including the one in `communicate()` |
| `wedge-child-stack.txt` | the compile child, `STAT R`, with its full command line |
| `wedge-repro.log` | the wedged run, with the accumulating `node down` lines |
| `rate-nofull.log`, `rate-nofull.json` | the section 5 run with `test_emit.py` excluded |
| `wedge-ctl1.log` | the control: two fast files under `-n 2` finish in 1.01 s |
