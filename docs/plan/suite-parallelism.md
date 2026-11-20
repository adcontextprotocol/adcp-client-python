# `tests/` under xdist: 17:47 becomes 3:18, and the bound is one file

The exit check measured `tests/` at 91 % of one core on a box with 24. Every row of the
ranked cost table was about removing repeated work *inside* that one core, which is why its
ceiling was 20–30 %. This document answers the other question: can the suite use the other
cores?

**It can. Both distribution modes complete, with per-scenario outcomes identical to serial,
and wall falls 5.4x.** The ceiling is then set by one file, not by anything that refuses to
parallelise.

Every figure was taken on 2026-11-20 at trunk `daa62b3e9`, one heavy run at a time, under
this worktree's **private environment from `scripts/worktree_env.sh`**. That matters here
more than anywhere else: xdist workers are child processes, and a child under the shared
environment imports `/srv/ws/adcp-client-python/src` through an editable `.pth` naming
another lane. Twelve workers grading another lane's tree would have produced a figure for
the wrong source. The environment's child half was probed first and resolves this
worktree's `src`.

Artifacts: `/srv/ws/adcp-client-python-testperf/runs/20261120-xdist/`.

## 1. The three runs

| | serial | `-n 12 --dist loadfile` | `-n 12 --dist loadscope` |
|---|---|---|---|
| **wall** | **17:47.17** | **3:17.86** | 3:30.23 |
| user CPU | 927.58 s | 1,547.65 s | 1,706.72 s |
| system CPU | 49.77 s | 93.17 s | 106.71 s |
| **total CPU** | **977.35 s** | **1,640.82 s** | **1,813.43 s** |
| CPU utilisation | **91 %** | 829 % | 862 % |
| failed / passed / skipped / xfailed | 92 / 15,901 / 2,823 / 1 | **identical** | **identical** |

**Equality is asserted per scenario and not by the summary line.** Comparing the three
JUnit reports row by row:

| pair | rows | only in one | **outcomes differing** |
|---|---|---|---|
| serial vs loadfile | 18,817 / 18,817 | 0 / 0 | **0** |
| serial vs loadscope | 18,817 / 18,817 | 0 / 0 | **0** |

So neither mode drops, reorders or re-verdicts a single test. **`loadfile` is the better of
the two** — 12 s faster and 173 CPU-seconds cheaper, because `loadscope` splits a file
across workers at class boundaries and pays more import and fixture setup for it.

## 2. What it buys, and what it costs

Wall falls from 17:47 to **3:18, a 5.4x speedup**, which is inside the owner's 10-minute
rule with room for the suite to grow.

**CPU rises by 68 %**, from 977 to 1,641 CPU-seconds, and that is the honest price. Twelve
workers each import the full `adcp` graph and build their own session fixtures, so the
import is paid twelve times instead of once. The box has 24 cores, so spending 664 extra
CPU-seconds to remove 869 seconds of wall is a good trade at six lanes — but it is a trade,
and it is why more workers do not keep helping.

## 3. Nothing in `tests/` refuses to parallelise

This was the expected deliverable and the measurement does not support it. The usual
hazards were looked for and none of them binds:

| hazard | state in `tests/` |
|---|---|
| shared Postgres | none. `test_pg_idempotency_backend.py` mocks psycopg3 and patches the availability gate; no server is contacted |
| a fixed port | none bound. `port=3001` and `localhost:8080` appear only as ASGI construction arguments and contract URIs, never as listening sockets |
| a real listening socket | four files start a `ThreadingHTTPServer`, and **every one binds `("127.0.0.1", 0)`** — the kernel assigns a free port, so two workers cannot collide |
| a file written at a fixed path | none. No test writes `test-results/` or an absolute workspace path |
| a session fixture that is not fork-safe | one, `_ensure_pydantic_schemas` in `tests/conftest.py`, and it is idempotent: it calls `_ensure_pydantic_schemas_applied()` and holds no handle, so each worker running it again is correct |

That `("127.0.0.1", 0)` convention is what makes this possible, and it was already the
suite's habit before anyone measured parallelism.

## 4. What bounds the ceiling: the longest single file

`--dist loadfile` cannot split a file, so the wall floor is the slowest file. From the
serial run's own per-test durations, over 633 files and 1,022 s of summed test time:

| test time | file |
|---|---|
| **130.8 s** | `tests/conformance/test_schema_model_parity.py` |
| 62.3 s | `tests/conformance/reporting/test_reporting_buyer_frozen_read.py` |
| 56.3 s | `tests/conformance/reporting/test_reporting_notification_packaging.py` |
| 47.3 s | `tests/test_lazy_types.py` |
| 46.3 s | `tests/test_notification_outbox_artifacts.py` |

**The parity file alone is a 131-second floor at any worker count**, while an ideal 12-way
split of everything else is 74 s. The measured 198 s sits above that floor because a worker
finishing early cannot help the one holding the parity file.

So the next lever after parallelism is the same file the corrected cost table already ranks
first, and for the same reason: it is 158.33 CPU-seconds measured, of which row B1's
validator construction is a paired 46.38 s. **Parallelism and B1 compose** — cutting the
parity file brings the floor down, and nothing else does.

`--dist loadscope` splits that file at class boundaries and still took longer overall, so it
is not the way around the floor.

## 5. One blocker that is not parallelism, and is not this lane's

**`tests/` does not collect at trunk.** Six modules fail to import and pytest interrupts
collection before any test runs:

```
ERROR tests/test_capabilities.py
ERROR tests/test_discriminated_unions.py
ERROR tests/test_legacy_only_creative_surfaces.py
ERROR tests/test_no_explicit_null.py
ERROR tests/test_protocol_envelope_inheritance.py
ERROR tests/test_type_aliases.py
```

All six have one cause, `src/adcp/types/aliases.py:126`:

```
ImportError: cannot import name 'GetCreativeFeaturesResponseSuccess' from 'adcp.types.creative'
```

It reproduces under the shared environment too, so it is trunk's own state and not an
artifact of the private environment. `src/adcp/types/aliases.py` is sanitise's file.

**Every run above therefore ignores those six files, identically on all three runs**, which
is why the comparison is valid and why the pass count is 15,901 rather than the full
suite's. Nothing was skipped to make a figure look better: the files cannot be imported by
anyone right now, and the 5.4x applies to the 18,817 scenarios that do run.

## 6. What this does not claim

* The 92 failures are **pre-existing at trunk** and identical in all three runs. This is
  not a green-suite measurement, and the parallelism claim does not depend on it being one.
* No worker count other than 12 was measured. 12 was chosen against 24 cores with six lanes
  active; the CPU tax in §2 is the reason to measure before raising it.
* No wall-clock assertion was added to any test, no timeout was raised, and no rerun, retry
  or skip was introduced. The only scope change is §5's six uncollectable files.
* `tests_emit/` is not covered here. It is literal's directory, and the wedge diagnosed
  there — controller blocked on `futex_do_wait` with every worker gone — **did not
  reproduce in `tests/`**: both modes ran to completion twice with no hang, so this is not a
  second instance of that defect.
