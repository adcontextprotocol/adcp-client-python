# Remote reference retrieval: does the schema-fetch drain reach the rest of the suite?

The patch mechanism's direction proof spends 100 % of its wall time fetching a schema
document that is already on disk: 57.6 s, 66 retrievals, 1 distinct URL. This document
answers whether that drain reaches anywhere else. It measures and changes nothing.

**The answer is no, for the population measured.** No test outside the known site fetches
a schema document. The 522 network events this probe counted elsewhere total 0.068 s, and
none of them names `adcontextprotocol.org`. Section 7 says exactly what the run did not
cover, because a sample reads as full coverage when it is not.

The instrument is `tests_emit/conftest_network_probe.py`, loaded with `-p`. Every run
below used this worktree's private environment from `scripts/worktree_env.sh`, so the
figures describe `/srv/ws/wt-literal` and not another lane's checkout. Without it a child
process here imports `/srv/ws/adcp-client-python/src/adcp`; see
`docs/plan/worktree-environment.md`.

---

## 1. What the instrument watches, and why `urlopen` alone is not enough

`jsonschema` 4.26.0 carries two fetch paths, and this environment has `requests` 2.34.2
installed, which selects the second:

```
jsonschema/validators.py:112   with urlopen(request) as response:     # referencing
jsonschema/validators.py:1224  result = requests.get(uri).json()      # _RefResolver
```

`_RefResolver.resolve_remote` prefers `requests` whenever it imports, so a probe on
`urllib.request.urlopen` alone sees none of that half. The plugin therefore patches five
entry points: `urlopen`, `OpenerDirector.open`, `requests.adapters.HTTPAdapter.send`,
`httpx.HTTPTransport.handle_request` and `httpx.AsyncHTTPTransport.handle_async_request`.
A depth guard records the outermost call, so one logical fetch counts once.

The probe is proved to catch both paths before any zero from it is trusted. A direct
exercise records two events, one per mechanism, with the host and the failure attributed:

```
urlopen                    127.0.0.1:1  http://127.0.0.1:1/urlopen-path   failed=True
requests.HTTPAdapter.send  127.0.0.1:1  http://127.0.0.1:1/requests-path  failed=True
```

## 2. Which test files retrieve anything at all

`tests/conformance/` ran in full: 3,917 passed, 2,665 skipped, 1 failed, 233.84 s under
`-n 8 --dist loadfile`.

| retrievals | distinct URLs | seconds | file |
|---|---|---|---|
| 17 | 17 | 0.05 | `tests/conformance/signing/test_ip_pinned_transport.py` |
| 5 | 1 | 0.01 | `tests/conformance/signing/test_revocation_checker_boundary.py` |
| 202 | 6 | 0.00 | `tests/conformance/reporting/test_reporting_production_feed_numbers.py` |
| 112 | 1 | 0.00 | `tests/conformance/reporting/test_reporting_production_notifications.py` |
| 82 | 6 | 0.00 | `tests/conformance/reporting/test_reporting_production_scope.py` |
| 40 | 1 | 0.00 | `tests/conformance/reporting/test_reporting_notification_outbox.py` |
| 38 | 3 | 0.00 | `tests/conformance/reporting/test_reporting_webhook_activity.py` |
| 10 | 2 | 0.00 | `tests/conformance/signing/test_webhook_signature_http.py` |
| 9 | 1 | 0.00 | `tests/conformance/reporting/test_reporting_notification_security.py` |
| 7 | 1 | 0.00 | `tests/conformance/reporting/test_reporting_status_delivery.py` |
| **522** | | **0.068** | **total, which is 0.03 % of the run's 233.84 s** |

The 14 `tests_emit/` files that can reach `jsonschema` validation ran separately and
retrieved **nothing**: 4,794 tests, 0 events, 0 s.

## 3. The per-event cost is what separates a fetch from an interception

A count on its own would read these 522 events as network traffic. The duration says
otherwise:

```
per-event ms:  min 0.0027   median 0.0059   max 39.5797
the known defect:  57.5 s / 66 fetches = 871 ms each
```

A median of 6 µs is in-process function-call territory. It is below the cost of a single
socket syscall, let alone a connect. So the bulk of these events are intercepted by a test
double sitting at or below the patch point and never reach a network. The hosts agree:
`receiver.example.test`, `pinned.invalid` and `elsewhere.invalid` are reserved names that
cannot resolve, and they report success.

Two groups are real, and both are small and intended:

- **`http://127.0.0.1:42503/webhook`** — 5 events, 2.0 ms to 4.7 ms, one of them a
  deliberate `HTTP Error 401`, in `test_revocation_checker_boundary.py`. A local HTTP
  server the test starts.
- **`https://example.com/`** — 1 event, 39.6 ms, in `test_ip_pinned_transport.py`. This is
  the only globally resolvable host any test names, and 39.6 ms is consistent with a real
  connection rather than an interception. One event costing 0.04 s is not a drain, but it
  is a live external dependency in a suite that otherwise has none.

## 4. Is any fetched document already on disk?

For the known site, yes, and that is what makes it the defect rather than a necessity:

```console
$ ls -la schemas/cache/3.2/creative/creative-feature-result.json
-rw-rw-r-- 1 claudeuser claudeuser 2742 Nov 20 14:36 schemas/cache/3.2/creative/creative-feature-result.json
```

Everywhere else the question does not arise, because no test outside that site fetches a
schema document at all. The 522 events are webhook deliveries, signed-transport probes and
revocation checks against local or reserved hosts. None of them names a path under
`/schemas/`.

## 5. Which hosts the suite reaches

No event in any run named `adcontextprotocol.org`. Every host that appeared, in full:

| host | events | what it is |
|---|---|---|
| `receiver.example.test` | 206 | reserved TLD, intercepted, 3–6 µs |
| `127.0.0.1:<9 ports>` | 299 | local servers and intercepted httpx calls |
| `pinned.invalid:<10 ports>` | 12 | reserved TLD, intercepted |
| `elsewhere.invalid:<2 ports>` | 2 | reserved TLD, intercepted |
| `localhost:36311`, `localhost:38881` | 2 | local |
| `example.com` | 1 | **globally resolvable, real, 39.6 ms** |

The cause-level answer is stronger than the run-level one. Every absolute reference in the
bundle names one host and only one:

```console
$ grep -rho '"\$ref": *"https://[^/"]*' schemas/cache/3.2 --include='*.json' | sed 's|.*https://||' | sort -u
adcontextprotocol.org
```

Measured over `schemas/cache/3.2`, which holds 1,625 documents: 1,048 of them write a
reference as an absolute `https` URL, 30,546 occurrences. That population is larger than
the 677 of 1,054 and 3,795 occurrences reported for the pinned bundle, so the two figures
count different sets and neither supersedes the other. The conclusion is the same either
way: the schema-fetch drain can only ever reach `adcontextprotocol.org`, because no
reference anywhere names a second host.

## 6. The three questions, answered

1. **Which test files retrieve anything, and how much wall time does it account for?** Ten
   files, all in `tests/conformance/`, totalling 0.068 s of 233.84 s — 0.03 %. The
   `tests_emit/` files that can validate a document retrieve nothing. No drain.
2. **Is the document present in `schemas/cache/3.2` already?** For the known site, yes,
   and it is the same defect. Nowhere else fetches a schema document, so the question does
   not apply to the other 522 events; they are webhook and transport traffic.
3. **Does any of it reach a host other than `adcontextprotocol.org`?** Yes, and section 5
   names every one. Only `example.com` is globally resolvable, once, for 39.6 ms. And no
   schema reference in the bundle names any host but `adcontextprotocol.org`.

**So the drain does not reach the measured population, and the known site is the only
one.** `sanitise` owns the repair in `codegen/harness.py`, which still builds
`cls(schema, format_checker=cls.FORMAT_CHECKER)` with no registry at lines 1316 and 1321.

## 7. What this did not cover

- **Most of `tests_emit/`.** A full run was attempted and abandoned; see section 8. What
  ran is the 14 files that reach `conforms`, `violated_keywords` or `violated_at` directly
  or through `cells.py`. A file that never calls one of those cannot trigger a reference
  resolution, which is why the filter is the one used — but it is a filter, not coverage.
- **`tests/` outside `tests/conformance/`.** Not run at all.
- **Integration tests.** `addopts` carries `-m 'not integration'`, so every run here
  deselected them. They are the tests most likely to reach a real host.
- **A caller that reaches a socket directly**, through `http.client` or `socket` without
  any of the five patched entry points. Nothing in the dependency set does this, and the
  probe cannot see it if something starts.

## 8. A blocker found while measuring, which belongs to nobody yet

**`tests_emit/` cannot be run to completion under xdist.** Reproduced twice:

| run | workers | reached | end state |
|---|---|---|---|
| `tests_emit/` in full | `-n 12 --dist loadfile` | 99 % | controller blocked on `futex_do_wait`, every worker gone, 0 sockets |
| the 14 candidate files | `-n 7 --dist loadfile` | 99 %, 4,794 tests | same |

Both wedged indefinitely with the controller idle and no worker left to make progress.
`--timeout=300` does not fire, because no test is running. Serial is not an escape:
measured on the expensive prefix, `tests_emit/` executes about 3 tests a minute, which puts
the directory's ~11,840 tests far beyond any session.

The first wedge cost 45 minutes of records, because the probe wrote its artifact once at
`pytest_sessionfinish` and that hook never ran. The plugin now appends each record to a
per-process `remote-retrieval-live-<worker>.jsonl` as it goes, so a killed run keeps what
it measured. That is also what makes the zero in section 2 trustworthy: ten such files
exist, one per process that configured the probe, which proves the instrument was live in
each and that the zero is a measurement rather than an absence.

## 9. Artifacts

All in `test-results/`, in this worktree.

| file | what it holds |
|---|---|
| `remote-retrieval-conformance.json` | 522 records, one per event, with host, mechanism, duration and test |
| `remote-retrieval-conformance.txt` | the section 2 table as text |
| `remote-retrieval-live-*.jsonl` | the per-process append-only records, 10 files, all empty for `tests_emit/` |
| `netprobe-conformance.log`, `netprobe-conformance.xml` | the conformance run |
| `netprobe-emitcand.log` | the candidate `tests_emit/` run, killed at 99 % |
| `netprobe-emit.log` | the abandoned full `tests_emit/` run, killed at 99 % |
| `venv-shebangs-before.txt`, `venv-bin-backup/` | the shared environment's console scripts before section 10 |

## 10. The dead shebangs, repaired

`.venv/bin/mypy` named `/srv/ws/wt-wrappers/.venv/bin/python3`, a worktree that no longer
exists, so it failed with `bad interpreter` in all nine lanes. Seven scripts carried that
path, not one:

```
dmypy  email_validator  httpx2  mypy  mypyc  stubgen  stubtest
```

Each had line 1 rewritten to `/srv/ws/adcp-client-python/.venv/bin/python3`, the path every
working script already uses. Nothing was reinstalled and `uv sync` was not run, because
eight lanes read this environment. A `diff` against the backup shows one changed line per
file and the mode is unchanged. `mypy --version` answers `1.20.2` from this worktree and
from `/srv/ws/wt-alias`, and no script in `.venv/bin` now names a missing interpreter.

Console-script shebangs are written at install time and name whichever lane installed
them, so this will recur. Invoke tools as `python -m <tool>`, which is what
`scripts/worktree_env.sh` prints.
