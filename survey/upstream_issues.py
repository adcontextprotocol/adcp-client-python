"""Look up every upstream reference this repository cites, and print the registry.

``codegen/attribution.py``'s ``VERIFIED`` is a record of what somebody SAW when they
looked at ``adcontextprotocol/adcp``'s tracker.  A record like that has one failure mode --
nobody can tell it from an assertion -- so this is the half that makes the looking
reproducible: it re-derives the citations from the tree, asks the tracker about each one,
and prints the registry literal to paste back.

    gh auth status                       # the network half needs a token
    PYTHONPATH=.:src python survey/upstream_issues.py

READ-ONLY.  It runs ``gh issue view <n> --repo adcontextprotocol/adcp --json ...`` and
nothing else: it opens nothing, closes nothing and comments on nothing.  A reference that
does not resolve is recorded ``ABSENT`` rather than skipped, which is the state
``tests/test_decision_set.py``'s ``absent()`` gate reads -- a look that found nothing is a
measurement and a missing entry is not.

**THE CITATION CENSUS IS THE TEST'S, not a second one.**  The population comes from
``tests/test_decision_set.py`` -- its ``_cited`` and its ``CARRIED`` exclusion -- so this
script and the gate cannot come apart about which references exist.  That is the whole
reason it imports from ``tests/`` rather than re-deriving: a second census is a second
answer, and the one this prints has to be the one the gate will read back.

**A PULL REQUEST ANSWERS AS AN ISSUE.**  ``gh issue view`` resolves a PR number too (they
share a numbering space), which is deliberate: ``adcontextprotocol/adcp#8753`` is a PR
opened for the ``#8735`` title ask, and a citation naming it is a citation of something
that exists.  ``state`` is then the PR's -- ``OPEN``, ``CLOSED`` or ``MERGED`` -- and
``MERGED`` is recorded as ``CLOSED``, because what the registry needs to know is whether
the ask is still live.
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

#: ``tests_emit/`` on the path: ``test_decision_set`` lives there and is imported by a bare
#: name, which only resolves when this file is run as ``__main__``.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tests_emit"))

from test_decision_set import CITATION, _cited  # noqa: E402

REPO = "adcontextprotocol/adcp"

#: Where a resolved reference is held, so a re-run costs no request.
#:
#: **THE CACHE IS NOT A CONVENIENCE HERE, IT IS WHAT MAKES THE FALLBACK USABLE.**  The
#: unauthenticated API allows 60 requests an hour and this repository cites 45 references,
#: so one pass fits and two do not.  A run that re-fetched would exhaust the budget and
#: then record the remainder as something they are not -- see :func:`look`.
CACHE = pathlib.Path("test-results/upstream-issues")

#: The public REST endpoint, used when ``gh`` cannot answer.  ``adcontextprotocol/adcp`` is
#: PUBLIC -- measured, ``GET /repos/adcontextprotocol/adcp`` answers 200 with no
#: credential -- so the sighting this instrument exists to make reproducible does not
#: depend on one.  ``/issues/<n>`` resolves a PULL REQUEST too, which is the same property
#: the module docstring records for ``gh issue view``.
API = "https://api.github.com/repos/{repo}/issues/{number}"


def look(number: str) -> tuple[str, str]:
    """``(state, title)`` for one reference, as the tracker answers today.

    ``gh`` first, because a working token gets 5,000 requests an hour against the public
    API's 60; the public endpoint answers when it cannot.  Cached per reference under
    :data:`CACHE`, so re-running this costs nothing and a reader can see which revision a
    sighting was taken at.

    **"ABSENT" MEANS THE TRACKER ANSWERED AND HAS NO SUCH NUMBER.  IT NEVER MEANS WE COULD
    NOT ASK.**  That distinction is the whole correctness of this function and it was
    available to get wrong twice.  ``gh`` exits non-zero for a 404 *and* for an invalid
    token, and the public API answers 404 for an absent issue *and* 403 when the hourly
    budget is spent -- so reading either as ABSENT would write "nobody has looked and the
    answer is nothing" into a registry whose entire purpose is to record that somebody
    looked.  ``tests_emit/test_decision_set.py``'s ``absent()`` gate reads these rows, so a
    conflated one is a false green.  A refusal we cannot interpret raises instead, and the
    run stops with the reference named.
    """
    held = CACHE / f"{number}.json"
    if held.is_file():
        answer = json.loads(held.read_text())
        return (answer["state"], answer["title"])

    done = subprocess.run(
        [
            "gh",
            "issue",
            "view",
            number,
            "--repo",
            REPO,
            "--json",
            "number,state,title",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if done.returncode == 0:
        answer = json.loads(done.stdout)
        state = "CLOSED" if answer["state"] == "MERGED" else answer["state"]
    else:
        state, answer = _public(number)

    CACHE.mkdir(parents=True, exist_ok=True)
    held.write_text(json.dumps({"state": state, "title": answer["title"]}, indent=1))
    return (state, answer["title"])


def _public(number: str) -> tuple[str, dict]:
    """The public endpoint's answer for one reference, with ``gh`` unavailable.

    The state words are ``gh``'s and not the API's, so a row written through either path
    reads the same: the REST API spells them lowercase and marks a merged pull request with
    ``merged_at`` rather than a ``MERGED`` state, and the module docstring already rules
    that MERGED is recorded as CLOSED because what the registry needs is whether the ask is
    still live.
    """
    request = urllib.request.Request(  # noqa: S310 -- a constant https URL
        API.format(repo=REPO, number=number),
        headers={"Accept": "application/vnd.github+json", "User-Agent": "adcp-survey"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as answered:  # noqa: S310
            answer = json.loads(answered.read())
    except urllib.error.HTTPError as refused:
        if refused.code == 404:
            return ("ABSENT", {"title": ""})
        raise SystemExit(
            f"the tracker refused {REPO}#{number} with {refused.code} "
            f"{refused.reason!r}, which is NOT an absent issue -- 403 is the "
            f"unauthenticated hourly budget (60/h) and recording it as ABSENT would "
            f"write a sighting nobody took. Authenticate `gh` for 5,000/h, or wait."
        ) from refused
    merged = bool(answer.get("pull_request") and answer.get("merged_at"))
    return ("CLOSED" if merged else str(answer["state"]).upper(), answer)


def _wrapped_title(title: str, *, width: int = 78) -> str:
    """The ``title=`` line, split across adjacent literals where one line runs long.

    The committed registry is read by eye as often as by a test, so a title is kept whole
    rather than truncated: a reader has to be able to tell whether an issue is about what
    the citation claims without following the link, which is the paragraph on
    :class:`codegen.attribution.Sighting`'s own ``title``.
    """
    # The first line carries eight spaces, `title=` and a quote, so its budget is 15 less
    # than a continuation line's. Checked against the registry's longest title, not assumed.
    if len(title) <= width:
        return f"        title={title!r},"
    words, lines, held = title.split(" "), [], ""
    for word in words:
        if held and len(held) + 1 + len(word) > width:
            lines.append(held)
            held = word
        else:
            held = f"{held} {word}".strip()
    lines.append(held)
    first, rest = lines[0], lines[1:]
    out = [f"        title={first + ' ' !r}"]
    for i, line in enumerate(rest):
        tail = line if i == len(rest) - 1 else line + " "
        out.append(f"        {tail!r}")
    return "\n".join(out) + ","


def main() -> int:
    """Print the registry literal, and a line per reference on stderr as it goes."""
    today = dt.datetime.now(tz=dt.UTC).date().isoformat()
    cited = _cited()
    rows = []
    for reference, files in sorted(cited.items()):
        (number,) = CITATION.findall(reference)
        state, title = look(number)
        print(f"{reference:34} {state:7} {title[:70]}", file=sys.stderr)
        print(f"{'':34} cited by {', '.join(files)}", file=sys.stderr)
        rows.append((reference, state, title))
    print("VERIFIED: Mapping[str, Sighting] = {")
    for reference, state, title in rows:
        print(f"    {reference!r}: Sighting(")
        print(f"        reference={reference!r},")
        print(f"        state={state!r},")
        # **WRAPPED, because this output is COMMITTED.**  An issue title is the tracker's
        # own sentence and several run past 100 characters, so writing one per line added 29
        # `E501` findings to `codegen/attribution.py` the first time this block was spliced
        # in. Adjacent string literals concatenate, so the wrap changes no value and the
        # registry stays a plain literal a reader can diff.
        print(_wrapped_title(title))
        print(f"        seen={today!r},")
        print("    ),")
    print("}")
    absent = [one for one in rows if one[1] == "ABSENT"]
    if absent:
        print(
            f"\n{len(absent)} reference(s) DO NOT EXIST and are cited anyway: {[one[0] for one in absent]}",
            file=sys.stderr,
        )
    return 1 if absent else 0


if __name__ == "__main__":
    sys.exit(main())
