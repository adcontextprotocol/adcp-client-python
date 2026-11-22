"""The envelope's stamped ``status`` follows the branch the payload satisfies.

**The defect this guards, and it is a WIRE defect rather than a test.**
``adcp.server.mcp_tools._normalize_response_envelope`` stamped ``status: "completed"``
onto any response that carried no ``status`` of its own, without ever reading what the
payload held. An errors-only response therefore went out as ``completed`` — which tells a
buyer the task succeeded. ``patches/ejmg`` had already narrowed the unions' error branches
to ``const: "failed"``; the envelope default was never brought along, and that gap is the
whole of it.

**WHY THIS IS A RULE AND NOT A LINE AT ONE CALL SITE.** The question
``docs/plan/two-unexamined-failures.md`` left open was whether the defect generalises.
Measured here, so the answer is a test rather than a claim: it reaches **eight** response
documents, not the one the failing test named.

**HOW THE DOCUMENT IS ASKED.** Through :func:`adcp.types._base._refuse_at`, which resolves
the conjunction and gives the same answer ``strict_validate`` gives. A ``oneOf`` branch read
in isolation does not carry its envelope's half — ``core/protocol-envelope.json`` requires
``status`` one ``allOf`` up — and ``docs/reading-a-document.md`` makes that rule 1 because
skipping it has cost twice. Nothing here reads a branch's ``const`` out of the JSON and
calls that the document's answer.

**WHAT THE CENSUS COVERS, AND WHAT IT CANNOT SAY.** Over the canonical bundle, 52 response
documents state a branch requiring ``errors``. A minimal errors-only probe is admitted at
some status by 30 of them, and those 30 are what this file grades. The other 22 admit no
status at all under that probe, because the branch requires keys the probe does not supply
— so the document has not answered for them and this file does not pretend it has. That is
``INSTRUMENT-CANNOT-ANSWER``, not a clean result:
:func:`test_the_census_reports_what_it_could_not_decide` asserts the blind set is reported
rather than silently dropped.
"""

from __future__ import annotations

import json
import pathlib
import re

import pytest

from adcp.server.mcp_tools import _normalize_response_envelope, _terminal_status_for
from adcp.types._base import SchemaRef, _refuse_at
from adcp.validation._response_envelope import uses_task_status_envelope

#: The applied bundle, which is what the SDK validates against. The ``mcp/`` subtree holds
#: per-profile mirrors of the same documents and is excluded: it would multiply every
#: finding by the number of profiles that carry it and change no verdict.
APPLIED = pathlib.Path(__file__).resolve().parents[1] / "schemas" / "cache" / "3.2"

#: One errors-only payload, which is the shape the normaliser mis-stamped.
ERRORS_ONLY: list[dict[str, str]] = [{"code": "x", "message": "m"}]

#: Every member of the envelope's status enumeration, so the probe reads which values a
#: branch admits rather than testing a guess against one.
STATUSES = (
    "completed",
    "failed",
    "submitted",
    "working",
    "input-required",
    "rejected",
    "canceled",
    "auth-required",
    "unknown",
)


def _errors_branches() -> list[tuple[str, str, str]]:
    """``(tool, document, pointer)`` for every canonical branch that requires ``errors``.

    The tool name is derived from the document stem, which is the bundle's own convention
    (``creative/sync-creatives-response.json`` ↔ ``sync_creatives``). Derived and not
    listed, so a document added upstream joins the census without an edit here.
    """
    found = []
    for document in sorted(APPLIED.rglob("*-response.json")):
        relative = str(document.relative_to(APPLIED))
        if relative.startswith("mcp/"):
            continue
        node = json.loads(document.read_text())
        combinator = "oneOf" if node.get("oneOf") else ("anyOf" if node.get("anyOf") else None)
        if combinator is None:
            continue
        for index, branch in enumerate(node[combinator]):
            if "errors" in (branch.get("required") or []):
                tool = re.sub(r"-response$", "", document.stem).replace("-", "_")
                found.append((tool, relative, f"#/{combinator}/{index}"))
    return found


def _admitted(document: str, pointer: str, payload: dict[str, object]) -> list[str]:
    """Which statuses the document admits for ``payload`` at ``pointer``."""
    admits = []
    for status in STATUSES:
        try:
            _refuse_at(SchemaRef(document, pointer), {**payload, "status": status}, "census")
        except Exception:  # noqa: BLE001 - any refusal is a refusal; the value is the verdict
            continue
        admits.append(status)
    return admits


def census() -> tuple[list[tuple[str, str, str, list[str]]], list[tuple[str, str, str]]]:
    """The decided rows and the blind ones, as one reading both tests share."""
    decided, blind = [], []
    for tool, document, pointer in _errors_branches():
        admits = _admitted(document, pointer, {"errors": ERRORS_ONLY})
        if admits:
            decided.append((tool, document, pointer, admits))
        else:
            blind.append((tool, document, pointer))
    return decided, blind


def test_the_stamped_status_is_one_the_branch_admits() -> None:
    """At every decided branch, what the normaliser stamps is a value the document admits.

    This is the property, and it is stated over the measured population rather than over
    the eight documents that happen to fail today. A ninth document pinning ``failed``
    joins it by existing.

    **It goes through ``_normalize_response_envelope`` and not through
    ``_terminal_status_for``.** Asking the rule function directly passes whatever the rule
    returns, so restoring the unconditional stamp at the call site left this green — the
    mutation check caught that, and the fix is to grade the path a buyer's bytes travel.
    """
    decided, _ = census()
    assert decided, "the census found no decided branch, so this test graded nothing"

    wrong = []
    for tool, document, pointer, admits in decided:
        if not uses_task_status_envelope(tool):
            continue
        served: dict[str, object] = {"errors": ERRORS_ONLY}
        _normalize_response_envelope(tool, served, {}, adcp_version=None)
        stamped = served.get("status")
        if stamped not in admits:
            wrong.append(f"  {tool}: stamps {stamped!r}, {document}{pointer} admits {admits}")
    assert not wrong, (
        "THE SERVER STAMPS A STATUS THE DOCUMENT REFUSES on an errors-only response, "
        "which tells a buyer the task succeeded:\n" + "\n".join(wrong)
    )


def test_the_branches_that_refuse_completed_outright_are_pinned() -> None:
    """The population, pinned, so a change to it is reported rather than absorbed.

    ``docs/plan/two-unexamined-failures.md`` named six from ``patches/ejmg``'s own entries;
    measured through ``_refuse_at`` it was eight, ``control_media_buy`` and
    ``media_buy_commitment`` refusing ``completed`` too. **It is 24 now, and the move is the
    bundle's own** (``adcp-client-python-lfir``, 2026-11-22): ``patches/ejmg`` carries 37
    merged additions that state ``allOf: [{properties: {status: {const: failed}}}]`` at a
    branch whose own title names a failure, and until the tree was re-emitted the emission
    did not carry them -- so 16 branches the DOCUMENT pins were read here as admitting
    ``completed``. The patch's own reason is that ``core/protocol-envelope.json`` requires
    ``status`` and leaves nine members open, "which means a developer building this branch
    names one of nine with nothing in the document saying which".

    The count is asserted because it is the figure that decided this repair's size, and a
    silent move in it means the bundle changed under the rule. What did NOT move is the
    census's own reach: ``decided`` is 30 and ``blind`` is 22 on both sides, so no branch
    stopped being graded to make this number change, and every one of the 24 admits exactly
    ``['failed']``.
    """
    decided, _ = census()
    refusing = sorted(
        f"{document}{pointer}"
        for tool, document, pointer, admits in decided
        if uses_task_status_envelope(tool) and "completed" not in admits
    )
    assert refusing == [
        "account/get-account-financials-response.json#/oneOf/1",
        "account/sync-accounts-response.json#/oneOf/1",
        "account/sync-governance-response.json#/oneOf/1",
        "brand/acquire-rights-response.json#/oneOf/3",
        "brand/creative-approval-response.json#/oneOf/3",
        "brand/get-brand-identity-response.json#/oneOf/1",
        "brand/get-rights-response.json#/oneOf/1",
        "brand/search-brands-response.json#/oneOf/1",
        "brand/update-rights-response.json#/oneOf/1",
        "brand/verify-brand-claim-response.json#/oneOf/1",
        "brand/verify-brand-claims-response.json#/oneOf/1",
        "creative/get-creative-features-response.json#/oneOf/1",
        "creative/sync-creatives-response.json#/oneOf/1",
        "media-buy/build-creative-response.json#/oneOf/4",
        "media-buy/control-media-buy-response.json#/oneOf/1",
        "media-buy/create-media-buy-response.json#/oneOf/1",
        "media-buy/log-event-response.json#/oneOf/1",
        "media-buy/media-buy-commitment-response.json#/oneOf/1",
        "media-buy/provide-performance-feedback-response.json#/oneOf/1",
        "media-buy/sync-audiences-response.json#/oneOf/1",
        "media-buy/sync-catalogs-response.json#/oneOf/1",
        "media-buy/sync-event-sources-response.json#/oneOf/1",
        "media-buy/update-media-buy-response.json#/oneOf/1",
        "signals/activate-signal-response.json#/oneOf/1",
    ], refusing

    # Each admits ``failed`` and nothing else, which is why one rule serves all 24.
    for tool, document, pointer, admits in decided:
        if uses_task_status_envelope(tool) and "completed" not in admits:
            assert admits == ["failed"], f"{document}{pointer} admits {admits}"


def test_a_success_branch_refuses_errors_so_the_rule_may_read_that_key() -> None:
    """``errors`` is a safe key to key the rule on, and this is why.

    A rule keyed on ``errors`` would be wrong if a success branch admitted them: a partial
    sync reporting per-item failures would be stamped ``failed`` while succeeding. So the
    success branch of each of the eight is probed with its own required keys PLUS
    ``errors``, and must refuse. The submitted branch does admit ``errors`` — it is
    excluded here because the caller only stamps when ``task_id`` is absent, and every
    submitted payload carries one.
    """
    decided, _ = census()
    refusing = {
        document
        for tool, document, pointer, admits in decided
        if uses_task_status_envelope(tool) and "completed" not in admits
    }
    assert len(refusing) == 24, sorted(refusing)

    checked = 0
    for relative in sorted(refusing):
        node = json.loads((APPLIED / relative).read_text())
        combinator = "oneOf" if node.get("oneOf") else "anyOf"
        for index, branch in enumerate(node[combinator]):
            required = branch.get("required") or []
            if "errors" in required or "task_id" in required:
                continue
            minimal: dict[str, object] = {}
            for name in required:
                if name == "status":
                    continue
                declared = (branch.get("properties") or {}).get(name, {})
                kind = declared.get("type")
                minimal[name] = [] if kind == "array" else {} if kind == "object" else "x"
            pointer = f"#/{combinator}/{index}"
            if not _admitted(relative, pointer, minimal):
                continue  # the probe cannot build this branch; it decides nothing here
            assert not _admitted(relative, pointer, {**minimal, "errors": ERRORS_ONLY}), (
                f"{relative}{pointer} is a success branch that ADMITS errors, so keying "
                "the stamp on 'errors' would mis-stamp a partial success as failed"
            )
            checked += 1
    assert checked, "no success branch was reachable, so this test proved nothing"


def test_the_census_reports_what_it_could_not_decide() -> None:
    """The blind set is named, because a silent sample reads as full coverage.

    22 of the 52 branches admit no status under a minimal errors-only probe: they require
    keys it does not supply. The document has not answered for them. This asserts they are
    reported as undecided rather than counted as clean — the ``INSTRUMENT-CANNOT-ANSWER``
    verdict ``CLAUDE.md`` asks for by name.
    """
    decided, blind = census()
    assert len(decided) + len(blind) == 52, (len(decided), len(blind))
    assert len(decided) == 30, len(decided)
    assert len(blind) == 22, [f"{d}{p}" for _, d, p in blind]


def test_restoring_the_unconditional_stamp_reddens_the_rule() -> None:
    """The mutation check: put ``completed`` back and the property above must fail.

    This is the value-level half: it counts the branches the old stamp was refused at, so
    the population that made the repair necessary cannot quietly empty. It was eight and is
    24 for the reason
    :func:`test_the_branches_that_refuse_completed_outright_are_pinned` records -- the
    re-emission carries ``patches/ejmg``'s 37 merged ``status`` pins, so 16 branches the
    DOCUMENT pins are now read as pinning them. The
    path-level half is that
    :func:`test_the_stamped_status_is_one_the_branch_admits` and
    :func:`test_the_server_path_stamps_failed_on_an_errors_only_response` both go through
    ``_normalize_response_envelope``; restoring ``result["status"] = "completed"`` at the
    call site reddens both, which is the measurement that moved the first of them off
    ``_terminal_status_for``.
    """
    decided, _ = census()
    unconditional = "completed"  # what _normalize_response_envelope stamped before

    refused_by = [
        f"{document}{pointer}"
        for tool, document, pointer, admits in decided
        if uses_task_status_envelope(tool) and unconditional not in admits
    ]
    assert refused_by, (
        "restoring the unconditional stamp refused nothing, so either the bundle no "
        "longer pins 'failed' anywhere or the census stopped reading it"
    )
    assert len(refused_by) == 24, refused_by

    # And the repair's own answer is admitted at every one of those same branches.
    for tool, document, pointer, admits in decided:
        if uses_task_status_envelope(tool) and unconditional not in admits:
            assert _terminal_status_for({"errors": ERRORS_ONLY}) in admits


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({"errors": ERRORS_ONLY}, "failed"),
        ({"creatives": []}, "completed"),
        ({}, "completed"),
        ({"errors": []}, "completed"),
    ],
)
def test_the_rule_reads_the_payload(payload: dict[str, object], expected: str) -> None:
    """The rule's own table, including the empty-``errors`` case.

    An empty ``errors`` array is not an errors-only response — nothing failed — so it takes
    ``completed``. That is the document's reading too: the error branch requires ``errors``
    with at least one member at the eight, and a response with none satisfies a success
    branch instead.
    """
    assert _terminal_status_for(payload) == expected


def test_the_server_path_stamps_failed_on_an_errors_only_response() -> None:
    """End to end through the normaliser the server actually calls, not through the rule.

    ``_terminal_status_for`` being right is not the claim; the claim is that the payload a
    buyer receives carries it. So this calls ``_normalize_response_envelope`` with the
    arguments the transport passes and reads the dict back.
    """
    served: dict[str, object] = {"errors": ERRORS_ONLY}
    _normalize_response_envelope("sync_creatives", served, {}, adcp_version=None)
    assert served["status"] == "failed", served

    succeeded: dict[str, object] = {"creatives": []}
    _normalize_response_envelope("sync_creatives", succeeded, {}, adcp_version=None)
    assert succeeded["status"] == "completed", succeeded
