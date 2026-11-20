"""**THE DIRECTION PROOF RESOLVES FROM THE BUNDLE ON DISK AND RETRIEVES NOTHING.**

``codegen.patch._direction`` decides whether an asserting override NARROWS by screening
candidate instances against the published document and the patched one. It built a
validator per screened pair with NO registry, and the bundle writes its own references as
absolute URLs -- 3,795 occurrences over 677 of its 1,054 documents -- so ``jsonschema``
fell back to retrieving each one.

**MEASURED over one entry of ``patches/ejmg``**, the proof of
``creative/get-creative-features-terminal-success.json``:

=========================================  ==========
the proof                                     57.6 s
remote retrievals during it                       66
time inside those retrievals                  57.5 s
distinct URLs among the 66                         1
the same entry with a registry                0.37 s
remote retrievals then                             0
=========================================  ==========

One URL, 66 times, naming a 2,742-byte document that sits in the bundle the whole time at
the version the bundle's own ``index.json`` states. Sixteen entries go from about 1,675 s
to about 6 s and the verdict does not move.

**A REGISTRY AND NOT AN INLINE, which is a measurement and not a preference.** Resolving
each document through ``harness.resolve`` inside the search costs **392 s per call**: that
function inlines EAGERLY and whole, so the work happens once per entry and every reference
resolves whether the proof touches it or not -- worse than the network it replaced.
``referencing`` resolution is lazy and the registry is shared, so ``harness.registry_for``
builds it once per published bundle and memoizes it on the directory.

**THE CORRECTNESS HALF MATTERS MORE THAN THE 156x, which is why this file counts work
rather than time.** Two failures a stopwatch cannot see:

1. **The proof graded against a live website.** What upstream publishes today decided what
   this repository admits, with no commit here and no version bump.
2. **With the network away the proof stops ANSWERING rather than failing.**
   ``harness.conforms`` returns ``None`` for a schema it cannot build a validator for, and
   ``_direction`` reads a ``None`` as neither admitted nor refused, so a direction goes
   unproved while every refusal stays silent.

``docs/plan/rebuild-plan.md`` §2 settles the direction this is repaired in rather than
leaving it open: the document of record is the bundle's, and ``bundle.record`` inlines
rather than fetches.

**A WORK COUNT AND NEVER A DURATION.** A timing assertion on a shared box measures the
other lanes: red when the machine is busy, green when a regression is merely slower than
the threshold. So the claim is ZERO retrievals, which is a property of the code.

**FIVE ENTRY POINTS, BECAUSE ``urlopen`` ALONE SEES HALF.** ``jsonschema`` 4.26.0 carries
two fetch paths and this environment has ``requests`` installed, so
``_RefResolver.resolve_remote`` prefers ``requests.get`` and a probe on
``urllib.request.urlopen`` records none of it. The five are
``tests_emit/conftest_network_probe.py``'s measured list, reused rather than re-derived --
that plugin is a SESSION reporter with no per-test counter to assert against, so this file
carries a context manager with the same five patches and the same depth guard, which also
lets the guard run outside pytest.
"""

from __future__ import annotations

import contextlib
import json
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

from codegen import bundle, harness, patch

#: The published bundle every figure here is measured against.
BUNDLE = Path(__file__).resolve().parent.parent / "schemas" / "cache" / "3.2"

#: A document whose own references are absolute and cross-document, so resolving it is not
#: vacuous and declining to resolve it reaches the network. The entry the measurement above
#: was taken on: its ``results`` items ``$ref`` ``creative/creative-feature-result.json``
#: by absolute URL, which is the one URL all 66 retrievals asked for.
A_REFERRING_DOCUMENT = "creative/get-creative-features-terminal-success.json"

#: What ``patch._judged`` requires of every entry, said once.
JUDGED = {
    "defect": "a fixture's own defect, stated so the entry is a judgment and not a preference",
    "ask": "a fixture in tests_emit/, which is why this names no upstream issue",
}

#: An asserting entry over :data:`A_REFERRING_DOCUMENT`, pinning ``status`` to the value
#: that document's own title and description read as (``patches/ejmg`` carries the
#: reasoning), with the witness the shipped set uses at every branch: ``status: "working"``,
#: which a terminal success shape does not mean.
AN_ENTRY: dict[str, Any] = {
    "document": A_REFERRING_DOCUMENT,
    "pointer": "",
    "keyword": "allOf",
    "value": [{"properties": {"status": {"type": "string", "const": "completed"}}}],
    "narrows": {"status": "working", "results": []},
    **JUDGED,
}


class _Retrievals:
    """Every remote retrieval through the five entry points, counted once each."""

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.depth = 0

    def _wrap(self, original: Any, url_from: int) -> Any:
        def wrapper(*args: Any, **kw: Any) -> Any:
            # ``urlopen`` delegates to ``OpenerDirector.open``, so without a depth guard
            # one logical fetch counts twice and a reader cannot tell two from one.
            if self.depth:
                return original(*args, **kw)
            target = args[url_from] if len(args) > url_from else "<no target>"
            self.asked.append(getattr(target, "full_url", str(target)))
            self.depth += 1
            try:
                return original(*args, **kw)
            finally:
                self.depth -= 1

        return wrapper


@contextlib.contextmanager
def _counting() -> Any:
    """Count retrievals through all five entry points for the duration of the block.

    The patched callables still DELEGATE, so a test that legitimately reaches the network
    behaves normally and is merely counted. Nothing here blocks a fetch, because a guard
    that broke the call could pass by breaking it.
    """
    counted = _Retrievals()
    sites: list[tuple[Any, str, int]] = [(urllib.request, "urlopen", 0)]
    sites.append((urllib.request.OpenerDirector, "open", 1))
    for module, attribute, position in (
        ("requests.adapters", "HTTPAdapter.send", 1),
        ("httpx", "HTTPTransport.handle_request", 1),
        ("httpx", "AsyncHTTPTransport.handle_async_request", 1),
    ):
        try:
            holder: Any = __import__(module, fromlist=["x"])
            owner, name = attribute.split(".")
            sites.append((getattr(holder, owner), name, position))
        except Exception:  # noqa: BLE001 -- a transport this environment lacks is not a site
            continue
    held = [(owner, name, getattr(owner, name)) for owner, name, _ in sites]
    for (owner, name, _), (_, _, position) in zip(held, sites, strict=True):
        setattr(owner, name, counted._wrap(getattr(owner, name), position))
    try:
        yield counted
    finally:
        for owner, name, original in held:
            setattr(owner, name, original)


def _a_set(entry: dict) -> Path:
    """A patch set carrying exactly one addition."""
    at = Path(tempfile.mkdtemp()) / "set"
    at.mkdir(parents=True)
    (at / patch.MANIFEST).write_text(json.dumps({"additions": [entry]}, indent=2))
    return at


def test_the_document_this_ranges_over_still_states_an_absolute_reference() -> None:
    """The fixture is not vacuous: with no absolute ``$ref`` there is nothing to retrieve.

    The failure mode this file is most likely to suffer is its own -- a bundle that stopped
    writing absolute references would make every assertion below hold for no reason -- so
    the precondition is asserted rather than assumed.
    """
    raw = json.dumps(bundle.read(BUNDLE, A_REFERRING_DOCUMENT))
    assert "https://adcontextprotocol.org/schemas/" in raw, (
        f"{A_REFERRING_DOCUMENT} holds no absolute reference, so resolving it is vacuous "
        "and this file grades nothing"
    )


def test_the_counter_sees_a_retrieval_it_is_given() -> None:
    """The instrument itself, perturbed, because a counter that counts nothing reads green.

    A deliberate fetch of a URL that resolves to nothing must still REGISTER: what is
    graded is the patching, not the outcome, so the call is allowed to fail.
    """
    with _counting() as counted:
        with contextlib.suppress(Exception):
            urllib.request.urlopen("http://127.0.0.1:9/never", timeout=0.1)  # noqa: S310
    assert counted.asked, "the counter saw no retrieval it was handed, so it counts nothing"
    assert len(counted.asked) == 1, (
        f"one logical fetch counted {len(counted.asked)} times, so the depth guard is off: "
        f"{counted.asked}"
    )


def test_the_direction_proof_performs_no_remote_retrieval() -> None:
    """**THE GUARD: the proof reaches its verdict and retrieves nothing.**

    The entry must be ADMITTED -- the same verdict the networked proof reached -- and the
    counter must be empty. Both halves matter: a repair that stopped the retrievals by
    stopping the proof would satisfy only the second.
    """
    with _counting() as counted:
        grown = patch.additions(_a_set(AN_ENTRY), BUNDLE)
    assert len(grown) == 1, grown
    assert grown[0].asserts is True, grown[0]
    assert counted.asked == [], {
        "the direction proof retrieved a reference the bundle holds on disk": sorted(
            set(counted.asked)
        ),
        "retrievals": len(counted.asked),
    }


def test_removing_the_registry_restores_the_retrievals() -> None:
    """**THE MUTATION CHECK: revert the repair and the counter sees the network again.**

    ``_direction`` builds the registry only when it is handed the bundle, so the reverted
    behaviour is reachable without editing the module: call it with ``bundle_dir=None`` and
    it screens with no registry, which is what trunk did.

    The assertion is that retrievals HAPPEN, and only that. An earlier draft also required
    the proof to RAISE, which was wrong -- it still proves -- and a guard passing for the
    wrong reason is worse than no guard.
    """
    root = bundle.read(BUNDLE, A_REFERRING_DOCUMENT)
    with _counting() as counted:
        with contextlib.suppress(Exception):
            patch._direction(
                f"{A_REFERRING_DOCUMENT}#/",
                root,
                "",
                AN_ENTRY["keyword"],
                AN_ENTRY["value"],
                AN_ENTRY["narrows"],
                JUDGED["ask"],
            )
    assert counted.asked, (
        "with no bundle to build a registry from, the proof must reach for the network -- "
        "it did not, so this check can no longer tell the repair from its absence"
    )


def test_the_registry_is_built_once_per_bundle() -> None:
    """The hoist, read directly: one registry per published bundle and not one per entry.

    ``harness.registry_for`` is memoized on the directory and the URI prefix, so sixteen
    entries of a patch set pay for it once. Asserted by IDENTITY rather than by timing,
    for the reason the module docstring gives.
    """
    first = harness.registry_for(BUNDLE, patch.base_uri(BUNDLE))
    assert harness.registry_for(BUNDLE, patch.base_uri(BUNDLE)) is first, (
        "two calls built two registries, so every entry of a patch set pays again"
    )


def test_the_registry_holds_the_reference_the_retrievals_asked_for() -> None:
    """The mechanism's own claim: the URL all 66 retrievals wanted resolves locally.

    Asserted of the registry's answer rather than of the call, because "we passed a
    registry" and "the reference resolves without a fetch" are different claims and only
    the second is what the guard above depends on.
    """
    wanted = f"{patch.base_uri(BUNDLE).rstrip('/')}/creative/creative-feature-result.json"
    registry = harness.registry_for(BUNDLE, patch.base_uri(BUNDLE))
    with _counting() as counted:
        resolved = registry.get_or_retrieve(wanted).value.contents
    assert isinstance(resolved, dict) and resolved, wanted
    assert counted.asked == [], {
        "resolving a reference the bundle holds reached the network": counted.asked
    }
