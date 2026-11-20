"""Count remote retrievals during a suite run, attributed to the test that caused them.

**What this answers.** The patch mechanism's direction proof spends 100 % of its wall time
fetching one schema document that is already on disk: 57.6 s, 66 retrievals, 1 distinct
URL. The cause is that 677 of the bundle's 1,054 documents write their references as
absolute ``https`` URLs and ``harness._validating`` builds a validator with no registry,
so ``jsonschema`` resolves them over the network. This plugin measures whether that drain
reaches anywhere else in the suite. It is an instrument and changes nothing.

**Load it on the command line, which is why it is not a conftest.**::

    "$(scripts/worktree_env.sh)/bin/python" -m pytest \\
        -p tests_emit.conftest_network_probe tests_emit/ tests/conformance/

A ``conftest.py`` would apply to every run in its directory and needs a committed change
to shared config to be optional. ``-p`` is per-invocation and costs nothing when absent.

**WHY ``urlopen`` IS NOT ENOUGH ON ITS OWN, measured rather than assumed.**
``jsonschema`` 4.26.0 carries two fetch paths, and this environment has ``requests``
2.34.2 installed, which selects the second::

    jsonschema/validators.py:112   with urlopen(request) as response:     # referencing
    jsonschema/validators.py:1224  result = requests.get(uri).json()      # _RefResolver

``_RefResolver.resolve_remote`` prefers ``requests`` whenever it imports, and a probe on
``urllib.request.urlopen`` alone sees none of it. So this plugin instruments every
mechanism in the environment that can reach a network:

==============================================  =====================================
patched                                          catches
==============================================  =====================================
``urllib.request.urlopen``                       the stdlib entry point
``urllib.request.OpenerDirector.open``           a caller that builds its own opener
``requests.adapters.HTTPAdapter.send``           every ``requests`` call, Session or not
``httpx.HTTPTransport.handle_request``           httpx, real socket only
``httpx.AsyncHTTPTransport.handle_async_request`` the async half of the same
==============================================  =====================================

The httpx transports rather than ``Client.send``, so a test using a mock transport is not
counted as a retrieval. ``urlopen`` delegates to ``OpenerDirector.open``, so a depth guard
records the outermost call and one logical fetch counts once.

**The known blind spot.** A caller reaching a socket directly, through ``http.client`` or
``socket`` without any of the five above, is not counted. Nothing in this repository's
dependency set does that, and the report says so rather than implying the count is total.

**Where the artifacts go.** ``test-results/remote-retrieval.json`` holds one record per
retrieval, and ``test-results/remote-retrieval.txt`` holds the per-file table. The run also
prints the table in the terminal summary, so a reader who has the terminal does not have to
open a file.
"""

from __future__ import annotations

import json
import pathlib
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from typing import Any

WORKTREE = pathlib.Path(__file__).resolve().parents[1]
REPORT_DIR = WORKTREE / "test-results"

#: One record per logical retrieval: which test, which URL, how long, which mechanism.
_records: list[dict[str, Any]] = []

#: The test a retrieval is attributed to. Retrievals outside a test -- during collection,
#: during a session-scoped fixture, at import -- keep the phase label instead of being
#: dropped or blamed on whichever test happens to run next.
_current = "<session: collection or import>"

#: Depth of patched calls in flight. ``urlopen`` calls ``OpenerDirector.open``, so without
#: this one fetch would be recorded twice and every figure would double.
_depth = 0

_originals: dict[str, Any] = {}


def _host_of(url: str) -> str:
    """The host a URL names, or a label saying why there is none."""
    try:
        return urllib.parse.urlsplit(url).netloc or "<no host>"
    except ValueError:
        return "<unparseable>"


def _url_of(target: Any) -> str:
    """The URL a patched call was given, whatever shape its caller used.

    Each mechanism names its target differently: a string, a ``Request``, a ``PreparedRequest``
    or an ``httpx.Request``. Read the spelling each one uses rather than coerce, so a URL
    never arrives in the report as a repr.
    """
    for attribute in ("full_url", "url"):
        value = getattr(target, attribute, None)
        if value is not None:
            return str(value)
    return str(target)


def _measured(mechanism: str, original: Any, url_from: int = 0) -> Any:
    """Wrap a callable so a retrieval through it is timed and recorded.

    ``url_from`` is which positional argument carries the target, because a bound method
    receives ``self`` first and a module-level function does not.
    """

    def wrapper(*args: Any, **kwargs: Any) -> Any:
        global _depth
        if _depth > 0:
            return original(*args, **kwargs)
        url = _url_of(args[url_from]) if len(args) > url_from else "<no target>"
        began = time.perf_counter()
        _depth += 1
        failed: str | None = None
        try:
            return original(*args, **kwargs)
        except BaseException as error:
            failed = f"{type(error).__name__}: {error}"
            raise
        finally:
            _depth -= 1
            _records.append(
                {
                    "test": _current,
                    "url": url,
                    "host": _host_of(url),
                    "mechanism": mechanism,
                    "seconds": time.perf_counter() - began,
                    "failed": failed,
                }
            )

    return wrapper


#: How many records the incremental file already holds, so a flush appends the new ones
#: rather than rewriting the file.
_flushed = 0

#: This process's own append-only record file. Set at configure, because a worker's id is
#: only known then, and two writers must never share a handle.
_live: pathlib.Path | None = None


def _flush() -> None:
    """Append records taken since the last flush, one JSON object a line."""
    global _flushed
    if _live is None or _flushed >= len(_records):
        return
    with _live.open("a") as handle:
        for record in _records[_flushed:]:
            handle.write(json.dumps(record) + "\n")
    _flushed = len(_records)


def pytest_configure(config: Any) -> None:
    """Patch every mechanism that is present. A missing one is absent, not an error."""
    global _live
    workerinput = getattr(config, "workerinput", None)
    who = workerinput["workerid"] if workerinput else "controller"
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    _live = REPORT_DIR / f"remote-retrieval-live-{who}.jsonl"
    _live.write_text("")

    _originals["urlopen"] = urllib.request.urlopen
    urllib.request.urlopen = _measured("urlopen", urllib.request.urlopen)

    _originals["opener"] = urllib.request.OpenerDirector.open
    urllib.request.OpenerDirector.open = _measured(
        "OpenerDirector.open", urllib.request.OpenerDirector.open, url_from=1
    )

    try:
        import requests.adapters

        _originals["requests"] = requests.adapters.HTTPAdapter.send
        requests.adapters.HTTPAdapter.send = _measured(
            "requests.HTTPAdapter.send", requests.adapters.HTTPAdapter.send, url_from=1
        )
    except ImportError:
        pass

    try:
        import httpx

        _originals["httpx"] = httpx.HTTPTransport.handle_request
        httpx.HTTPTransport.handle_request = _measured(
            "httpx.HTTPTransport", httpx.HTTPTransport.handle_request, url_from=1
        )
        _originals["httpx_async"] = httpx.AsyncHTTPTransport.handle_async_request
        httpx.AsyncHTTPTransport.handle_async_request = _measured(
            "httpx.AsyncHTTPTransport",
            httpx.AsyncHTTPTransport.handle_async_request,
            url_from=1,
        )
    except ImportError:
        pass


def pytest_runtest_logstart(nodeid: str, location: Any) -> None:
    """Attribute what follows to this test. A plain hook, not a wrapper, so it cannot swallow."""
    global _current
    _current = nodeid


def pytest_runtest_logfinish(nodeid: str, location: Any) -> None:
    """Stop attributing to a test that has finished, and flush what is held.

    **THE FLUSH IS NOT TIDINESS, IT IS THE ONLY COPY.** This probe first ran over
    ``tests_emit/`` under ``-n 12``, reached 99 %, and then the xdist controller wedged on
    a futex with every worker already gone. Killing it lost 45 minutes of records, because
    the artifact was written once at ``pytest_sessionfinish`` and that hook never ran. A
    measurement that only exists if the run exits cleanly is a measurement you cannot take
    on a suite that sometimes does not.

    So each process appends its own records to its own line-per-record file as it goes,
    named for the worker so parallel writers never share a handle. A killed run leaves
    every record it had taken.
    """
    global _current
    _current = f"<after {nodeid}>"
    _flush()


def _per_file() -> list[dict[str, Any]]:
    """The table: one row per test file, ordered by the wall time it spent fetching."""
    rows: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"retrievals": 0, "seconds": 0.0, "urls": set(), "hosts": set()}
    )
    for record in _records:
        row = rows[record["test"].split("::")[0]]
        row["retrievals"] += 1
        row["seconds"] += record["seconds"]
        row["urls"].add(record["url"])
        row["hosts"].add(record["host"])
    table = [
        {
            "file": name,
            "retrievals": row["retrievals"],
            "distinct_urls": len(row["urls"]),
            "seconds": round(row["seconds"], 3),
            "hosts": sorted(row["hosts"]),
            "urls": sorted(row["urls"]),
        }
        for name, row in rows.items()
    ]
    return sorted(table, key=lambda row: -row["seconds"])


def _render(table: list[dict[str, Any]]) -> str:
    """The table as text, with the totals a reader needs to not compute them."""
    if not table:
        return (
            "REMOTE RETRIEVALS: none. No test in this run reached a network through "
            "urlopen, OpenerDirector, requests or an httpx transport.\n"
        )
    total = sum(row["retrievals"] for row in table)
    seconds = sum(row["seconds"] for row in table)
    hosts = sorted({host for row in table for host in row["hosts"]})
    lines = [
        f"REMOTE RETRIEVALS: {total} in {seconds:.1f} s over {len(table)} test file(s).",
        f"hosts: {', '.join(hosts)}",
        "",
        f"{'retrievals':>10}  {'urls':>5}  {'seconds':>8}  file",
    ]
    for row in table:
        lines.append(
            f"{row['retrievals']:>10}  {row['distinct_urls']:>5}  "
            f"{row['seconds']:>8.2f}  {row['file']}"
        )
    lines.append("")
    for row in table:
        lines.append(f"{row['file']}")
        for url in row["urls"]:
            lines.append(f"    {url}")
    return "\n".join(lines) + "\n"


def pytest_testnodedown(node: Any, error: Any) -> None:
    """Collect an xdist worker's records as it shuts down, on the controller.

    Under ``-n`` the tests run in worker processes, so ``_records`` fills there and the
    controller's list stays empty. This is xdist's documented channel for the hand-back:
    the worker puts its records in ``workeroutput`` and the controller reads them here,
    before its own ``pytest_sessionfinish`` writes the merged artifact. Without this the
    report reads zero retrievals for a parallel run, which is the one wrong answer this
    measurement must not produce.
    """
    _records.extend(getattr(node, "workeroutput", {}).get("netprobe", []))


def pytest_sessionfinish(session: Any, exitstatus: int) -> None:
    """Write the artifacts, or hand this worker's records to the controller."""
    _flush()
    workeroutput = getattr(session.config, "workeroutput", None)
    if workeroutput is not None:
        workeroutput["netprobe"] = _records
        return

    table = _per_file()
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "remote-retrieval.json").write_text(
        json.dumps(
            {
                "worktree": str(WORKTREE),
                "total_retrievals": len(_records),
                "total_seconds": round(sum(r["seconds"] for r in _records), 3),
                "per_file": table,
                "records": _records,
            },
            indent=2,
        )
    )
    (REPORT_DIR / "remote-retrieval.txt").write_text(_render(table))


def pytest_unconfigure(config: Any) -> None:
    """Restore every patch, here rather than in ``pytest_sessionfinish``.

    ``pytest_terminal_summary`` runs from the terminal reporter's own
    ``pytest_sessionfinish``, and hook order between plugins is not something to rely on.
    ``pytest_unconfigure`` runs after all of it, so the table is never rendered against a
    half-restored instrument.
    """
    if "urlopen" in _originals:
        urllib.request.urlopen = _originals["urlopen"]
        urllib.request.OpenerDirector.open = _originals["opener"]
    if "requests" in _originals:
        import requests.adapters

        requests.adapters.HTTPAdapter.send = _originals["requests"]
    if "httpx" in _originals:
        import httpx

        httpx.HTTPTransport.handle_request = _originals["httpx"]
        httpx.AsyncHTTPTransport.handle_async_request = _originals["httpx_async"]


def pytest_terminal_summary(terminalreporter: Any, *args: Any, **kwargs: Any) -> None:
    """Print the table, so a reader with the terminal needs no file."""
    terminalreporter.write_sep("=", "remote reference retrieval")
    terminalreporter.write_line(_render(_per_file()))
    terminalreporter.write_line(f"artifacts: {REPORT_DIR / 'remote-retrieval.txt'}")
