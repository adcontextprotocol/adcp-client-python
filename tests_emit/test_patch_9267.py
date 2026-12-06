"""``patches/9267``: the success-path properties move onto the arm that can carry them.

``media-buy/get-reporting-status-response.json`` declares 24 properties on its ROOT and
then states ``additionalProperties: false`` on both arms of its FAILED branch, which
excludes 21 of them -- every one of them success-path.  The owner's reading of that shape:
*"Base contains success and branches restrict those? That is quite sick schema design. Why
declare a field on the base that should not be in the branch?"*  So the repair is the
DOCUMENT's and not the lowering's, and this file is its gate.

**THE SHAPE IS UNIQUE IN THE BUNDLE.** A census over all 1,054 portable documents finds
exactly one document where a closed branch excludes root-declared properties, so a
condition in the compiler would be a general rule written for one outlier.

**THE RE-LISTING IS WHAT GIVES IT AWAY.** Each closed arm states 12 properties and EIGHT of
them -- ``adcp_version``, ``adcp_major_version``, ``context_id``, ``context``, ``message``,
``timestamp``, ``replayed``, ``adcp_error`` -- are envelope fields it mentions only because
draft-07 reads ``additionalProperties`` against the ``properties`` beside it and not against
a property contributed through ``allOf``.  Four are the arm's own subject.  The re-listing is
a workaround for the closure and the closure has to exclude 21 names only because the
success fields sit one level up.

**WHAT THE PATCH DELIBERATELY DOES NOT DO**, and each is asserted below rather than merely
stated in the manifest:

* the closed arms KEEP ``additionalProperties: false``
  (:func:`test_the_closed_arms_keep_their_closure_and_their_twelve`).  Dropping it would let
  a failure response carry ``coverage`` or ``health``, which WIDENS the accepted set;
* the closed arms KEEP all twelve properties, the eight re-listed envelope fields included.
  Dropping them while the closure stands makes the arm refuse ``status``, which
  ``core/protocol-envelope.json`` REQUIRES, so the failure branch would admit no instance
  at all -- asserted by name, because "the re-listing is redundant" is the obvious wrong
  move here and it is fatal rather than merely wrong.

**AND THE EVIDENCE IS ACCEPTANCE, NOT RECORD IDENTITY.**
:func:`codegen.patch.differing` is ``patches/8525``'s proof and cannot be this patch's: a
transposition differs in the record at BOTH pointers by construction, ``properties`` is not
an annotation, and a green result there would mean the patch changed nothing.
``survey/patch_acceptance.py`` is the proof instead and
:func:`test_the_patch_preserves_the_accepted_set` is its gate.

**THE RESIDUE IS NAMED AND IT IS A FINDING, not a detail**
(:data:`STILL_DECLARED_AND_REFUSED`).  The patch takes the closed arms' declared-but-refused
keys from 25 to 4, and the 4 it cannot reach come from ``core/protocol-envelope.json`` --
a base every response in the bundle composes, so no rearrangement of THIS document's own
declarations reaches them.  Three of the four are still admitted by the class and refused by
the document, and **the harness reports ``undeclared=pass`` at all three pairs**, so the
grade is green over a widening it cannot witness.  That is a gap in the witness builder --
``additionalProperties``'s witness is one alien key rather than each inherited-but-excluded
name -- and it is recorded here because a count of 2,670 of 2,670 would otherwise read as
the defect class being closed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "survey"))

import patch_acceptance as proof  # noqa: E402

from codegen import bundle, patch  # noqa: E402

PATCH_SET = Path("patches/9267")
PUBLISHED = Path("schemas/cache/3.2")
DOCUMENT = "media-buy/get-reporting-status-response.json"

#: The 21 properties the patch moves, in the published document's own order.  Written down
#: because the patch is a CLAIM about which properties are success-path, and a derivation
#: ("every root property the closed arms exclude") would make the claim unfalsifiable -- it
#: would follow the document whatever the document said.
MOVED = (
    "ledger_snapshot_id",
    "ledger_as_of",
    "changes_checkpoint",
    "account_id",
    "scope",
    "health",
    "coverage",
    "data_through",
    "next_expected_at",
    "obligation_counts",
    "issues",
    "periods",
    "revisions",
    "adjustments",
    "consumer_statuses",
    "adjustment_receipts",
    "pagination",
    "revision",
    "materializations",
    "receipts",
    "ext",
)

#: The three the root KEEPS, and the reason it must: each is declared by the failure arms
#: too, so it is the document's property and not one arm's.
KEPT_AT_THE_ROOT = ("view", "errors", "context")

#: **THE RESIDUE, AND IT MAY ONLY SHRINK.**  Keys the closed arms' classes still declare and
#: their own node still refuses, contributed by ``core/protocol-envelope.json`` through the
#: document's ``allOf`` -- out of reach of any edit to this document's own declarations.
#: ``governance_context`` is in the set because the CLASS declares it; it happens to be
#: refused on a type and so is not one of the three live admissions.
STILL_DECLARED_AND_REFUSED = (
    "governance_context",
    "payload",
    "push_notification_config",
    "task_id",
)


@pytest.fixture(scope="module")
def texts() -> tuple[dict, dict]:
    """The published document and the patch set's replacement for it."""
    return (
        json.loads((PUBLISHED / DOCUMENT).read_text()),
        json.loads((PATCH_SET / patch.DOCUMENTS / DOCUMENT).read_text()),
    )


def _leaves(node: object, at: str = "") -> dict[str, object]:
    """Every scalar of ``node``, keyed by the JSON pointer that reaches it.

    The whole document flattened, so the diff below is a SET OF POINTERS and not a line
    count: a line count cannot tell a transposition from a rewrite that happens to be the
    same length.
    """
    out: dict[str, object] = {}
    if isinstance(node, dict):
        for key, value in node.items():
            out.update(_leaves(value, f"{at}/{key}"))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            out.update(_leaves(value, f"{at}/{i}"))
    else:
        out[at] = node
    return out


def test_the_patch_is_a_transposition_and_nothing_else(texts: tuple[dict, dict]) -> None:
    """Every leaf that moves does so from ``/properties/X`` to ``/oneOf/0/properties/X``.

    The strongest statement available about a whole-document replacement, and the one a
    reviewer of a 254-line diff cannot make by eye: no leaf changes value in place, none is
    added, none is dropped, and every relocation is the one rename.
    """
    published, patched = texts
    before, after = _leaves(published), _leaves(patched)
    assert not {p for p in set(before) & set(after) if before[p] != after[p]}, (
        "a leaf present in both texts changed VALUE, so this is not a transposition"
    )
    gone, arrived = set(before) - set(after), set(after) - set(before)
    assert len(gone) == len(arrived), f"{len(gone)} leaves left and {len(arrived)} arrived"
    unexplained = {
        p
        for p in gone
        if before[p] != after.get(p.replace("/properties/", "/oneOf/0/properties/", 1))
    }
    assert not unexplained, f"leaves the move does not explain: {sorted(unexplained)[:8]}"


def test_the_root_keeps_only_what_both_branches_declare(texts: tuple[dict, dict]) -> None:
    """The root's remaining properties are exactly the three the failure arms also declare.

    This is the patch's rule, stated as a test: a property BOTH arms state is the document's
    and stays at the root, and a property only the success arm can carry moves onto it.
    """
    published, patched = texts
    closed = set(published["oneOf"][1]["oneOf"][0]["properties"])
    assert tuple(patched["properties"]) == KEPT_AT_THE_ROOT
    assert set(KEPT_AT_THE_ROOT) <= closed, "a kept property no failure arm declares"
    assert tuple(p for p in published["properties"] if p not in closed) == MOVED
    arm = patched["oneOf"][0]["properties"]
    assert tuple(arm) == ("status", *MOVED), "the arm's own property must stay first"


def test_the_closed_arms_keep_their_closure_and_their_twelve(texts: tuple[dict, dict]) -> None:
    """Neither failure arm loses ``additionalProperties: false`` or any of its twelve keys.

    Both are the obvious follow-on edit and both are refused: dropping the closure WIDENS
    the accepted set, and dropping the eight re-listed envelope fields while the closure
    stands makes the arm refuse ``status``, which ``core/protocol-envelope.json`` requires --
    so the failure branch would admit nothing.  The requiredness is read from the envelope
    rather than asserted, so the day upstream requires something else the clause still means
    what it says.
    """
    published, patched = texts
    envelope = json.loads((PUBLISHED / "core/protocol-envelope.json").read_text())
    required = set(envelope.get("required", ()))
    assert required, "the envelope requires nothing, so this clause proves nothing"
    for i, (was, now) in enumerate(
        zip(published["oneOf"][1]["oneOf"], patched["oneOf"][1]["oneOf"], strict=True)
    ):
        at = f"#/oneOf/1/oneOf/{i}"
        assert now.get("additionalProperties") is False, f"{at} lost its closure"
        assert set(now["properties"]) == set(was["properties"]), f"{at}'s key set moved"
        assert required <= set(now["properties"]), (
            f"{at} no longer declares {sorted(required - set(now['properties']))}, which the "
            "protocol envelope REQUIRES -- the arm would admit no instance at all"
        )


def _documents_each_set_touches() -> dict[str, set[str]]:
    """Every BUILD set, against the documents its own manifest entries name.

    Read off ``patches/*/manifest.json`` and not off a list here: the set of kinds grows --
    ``extractions``, ``additions``, ``widenings``, ``notes``, ``replacements``, ``deferred``,
    ``blocked`` -- and a clause keyed on the kinds it knew about would go quietly blind to
    the next one.  Every entry that names a ``document`` counts, whatever its kind, because
    the hazard below is "did anything land on this document".
    """
    touched: dict[str, set[str]] = {}
    for name in patch.BUILD:
        manifest = json.loads((Path(name) / "manifest.json").read_text())
        touched[name] = {
            entry["document"]
            for value in manifest.values()
            if isinstance(value, list)
            for entry in value
            if isinstance(entry, dict) and "document" in entry
        }
    return touched


def test_the_patch_set_loads_and_its_entry_is_not_stale() -> None:
    """The replacement entry resolves, and its expiry clause has not fired.

    :func:`codegen.patch.replacements` raises when the published document is ALREADY what
    the patch set carries, which is the day the ask lands upstream and the entry is to be
    deleted.  Calling it here is what makes that a red test rather than a silent copy.
    """
    got = patch.replacements(PATCH_SET, PUBLISHED)
    assert [r.document for r in got] == [DOCUMENT]
    assert got[0].ask and got[0].defect
    assert DOCUMENT in set(bundle.portable(PUBLISHED)), (
        "a document the published bundle does not hold is an ADDED one, whose proof is the "
        "record check and which belongs in `extractions`"
    )


def test_nothing_applied_after_this_set_touches_the_document_it_replaces() -> None:
    """**THE ORDERING CONSTRAINT, STATED AS THE CONSTRAINT AND NOT AS A POSITION.**

    This clause asserted ``PATCH_SET.name in patch.BUILD[-1]`` -- "the set must be applied
    LAST" -- and that is a PROXY.  The hazard is about one document: a replacement states the
    document's whole text, so an entry of another set landing on a pointer of that document
    BEFORE it is copied over without a word, and an entry landing AFTER it is the one that
    survives.  Neither has anything to do with how many sets follow.

    **AND THE PROXY COULD NOT HOLD, which is why it went red for free.**  Four sets of the
    BUILD now carry replacements -- ``9267``, ``9302``, ``9354`` and
    ``reliability-evidence-example`` -- and only one of them can be last; ``9267`` stopped
    being last the moment ``9302`` was appended, on a bundle where nothing had moved.
    Measured over ``patches/*/manifest.json``: the four replaced documents are pairwise
    disjoint and no set of the BUILD names a document another set replaces, so the order
    satisfies the real constraint at all four and moving ``9267`` to the end would change no
    byte of the patched bundle.

    So what is gated is the sentence ``codegen.patch.BUILD``'s own comment makes: nothing
    applied after this set may touch ``media-buy/get-reporting-status-response.json``.  A set
    appended later that DOES edit it reddens here, named, which the positional reading could
    not do -- it would have reddened on the append itself and said nothing about the
    document.
    """
    touched = _documents_each_set_touches()
    order = list(patch.BUILD)
    assert str(PATCH_SET) in order, f"{PATCH_SET} is not in the BUILD at all"
    after = order[order.index(str(PATCH_SET)) + 1 :]
    landing = {
        name: sorted(touched[name] & {DOCUMENT}) for name in after if DOCUMENT in touched[name]
    }
    assert not landing, (
        f"{PATCH_SET} states {DOCUMENT} WHOLE, and these sets are applied after it and edit "
        f"the same document, so their entries survive and the replacement's proof was taken "
        f"against a text no run reads: {landing}. Move {PATCH_SET} after them, or fold the "
        "entry into the replacement's own text."
    )
    #: The other direction, as the reason the position above is free rather than lucky: no
    #: set BEFORE it touches the document either, so the replacement's text is the published
    #: text transposed -- which is the configuration `survey/patch_acceptance.py` proved.
    before = order[: order.index(str(PATCH_SET))]
    assert not [name for name in before if DOCUMENT in touched[name]], (
        f"a set applied before {PATCH_SET} edits {DOCUMENT}, so the replacement discards its "
        "entry in silence and the acceptance proof was taken against the wrong text"
    )


def test_the_patch_preserves_the_accepted_set() -> None:
    """**THE GATE.** Every witness the harness draws gets the same verdict from both texts.

    ``survey/patch_acceptance.py``'s reading, asserted here: the draw is taken at every node
    that constrains the WHOLE instance -- draft-07 applies ``allOf``, ``oneOf`` and
    ``if``/``then``/``else`` to the same instance, so a value drawn at an arm is a candidate
    payload for the root -- pooled from BOTH texts, and put to both roots.

    **The non-empty assertion comes FIRST and it is not a formality.**  The first version of
    that instrument drew through ``harness.stated_instances``, which reads the node's own
    ``examples`` keyword; this document states ``examples`` nowhere, so it drew 0 instances
    and reported 0 verdict changes -- the patch's whole evidence resting on an empty set.
    """
    found = proof.measure(str(PATCH_SET), PUBLISHED)
    got = found["documents"][DOCUMENT]
    assert got["put"] > 1000, (
        f"only {got['put']} instances reached both texts; 0 changed of 0 put is not "
        "evidence -- see this clause's docstring for the draw that measured nothing"
    )
    assert got["drawn"]["published"] and got["drawn"]["patched"], (
        "a witness derivable only from the patched text is where a widening would hide, so "
        "both sides must contribute"
    )
    assert got["changed"] == 0, "\n".join(
        f"{c['drawn_at']} ({c['drawn_as']}): published {c['published']}, patched "
        f"{c['patched']} -- {c['instance'][:200]}"
        for c in got["changes"][:10]
    )


def test_the_four_union_obligations_hold_at_this_node() -> None:
    """``CLAUDE.md``'s union contract, proved with a PAYLOAD and not by inspection.

    Hand a payload to the PARENT and get the right BRANCH back; ``isinstance`` against the
    branch; ``isinstance`` against the parent, at BOTH ancestors; and the branch
    constructible alone.  The patch moves 21 fields off the root, so the first and the third
    are exactly what could have broken.
    """
    from adcp.types._schemas.media_buy.get_reporting_status_response import (
        FailedLookup,
        GetReportingStatusResponse,
        OperationalFailure,
        SummaryView,
        UnavailableLookup,
    )

    failed = {
        "status": "failed",
        "view": "summary",
        "failure_kind": "lookup_unavailable",
        "errors": [{"code": "NOT_FOUND", "message": "Reporting status resource is unavailable."}],
    }
    got = GetReportingStatusResponse.model_validate(failed)
    assert isinstance(got, UnavailableLookup)  # 1 and 2
    assert isinstance(got, FailedLookup)  # 3, the immediate parent
    assert isinstance(got, GetReportingStatusResponse)  # 3, the root
    assert isinstance(
        GetReportingStatusResponse.model_validate(
            {**failed, "failure_kind": "operational", "view": "revision"}
        ),
        OperationalFailure,
    )
    alone = UnavailableLookup(
        view="summary",
        errors=[{"code": "NOT_FOUND", "message": "Reporting status resource is unavailable."}],
    )
    assert alone.status == "failed"  # 4, with the branch's pins supplied
    assert alone.failure_kind == "lookup_unavailable"
    # The 21 land on the SUCCESS arm and are still typed there, which is the patch's point.
    assert {"data_through", "health", "coverage", "periods"} <= set(SummaryView.model_fields)
    assert not {"data_through", "health", "coverage", "periods"} & set(FailedLookup.model_fields)


def test_the_residue_is_exactly_the_envelope_keys_and_may_only_shrink() -> None:
    """The keys the patch CANNOT reach, asserted as exactly themselves.

    A finding and not a detail: the harness reads ``undeclared=pass`` at all three pairs
    while three of these are admitted by the class and refused by the document, so a green
    2,670 of 2,670 does not mean the defect class is closed.  Equality and not containment,
    so a fourth key cannot join quietly and closing any of them reddens this clause until
    its row is deleted.
    """
    from adcp.types._schemas.media_buy.get_reporting_status_response import (
        FailedLookup,
        OperationalFailure,
        UnavailableLookup,
    )

    arm = set(json.loads((PATCH_SET / patch.DOCUMENTS / DOCUMENT).read_text())
              ["oneOf"][1]["oneOf"][0]["properties"])
    for cls in (FailedLookup, UnavailableLookup, OperationalFailure):
        carried = {f.alias or n for n, f in cls.model_fields.items()}
        assert tuple(sorted(carried - arm)) == STILL_DECLARED_AND_REFUSED, (
            f"{cls.__name__} declares {sorted(carried - arm)} outside its node's twelve; "
            f"the named residue is {list(STILL_DECLARED_AND_REFUSED)}"
        )
