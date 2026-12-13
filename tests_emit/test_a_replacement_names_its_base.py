"""**A REPLACEMENT RECORDS THE PUBLISHED DOCUMENT IT WAS AUTHORED AGAINST, AND THE BUILD
REFUSES THE COPY WHEN THE PUBLISHED DOCUMENT IS NOT THAT ONE.**

A ``replacements`` entry is not a surgical edit: it is a WHOLE FILE that
:func:`codegen.patch.apply` copies over the published document.  Each of this repository's
was made by taking the published text of ONE bundle, editing the part the entry's ``defect``
names, and saving the result.  So the file is only right for the text it was computed from,
and the day the build points at another release of the same document the copy puts the old
text back -- **including every statement upstream changed that the entry never asked about**.

**MEASURED ON THE 3.2 -> 3.3 BUMP, which is why this file exists.**
``survey/patch_acceptance.py`` over both bundles, counting the witnesses each replacement
MOVES:

====================================================== ============ ===============
document                                               on 3.2       on 3.3
====================================================== ============ ===============
``media-buy/get-reporting-status-response.json``        0 of 13,109  1,635 of 15,999
``core/assets/asset-union.json``                        0 of 44,722  321 of 38,497
``core/reporting-reliability-statistics.json``          0 of 354     1 of 356
====================================================== ============ ===============

Every one of those is upstream's own 3.3 edit being reverted: two failure arms opened and
their eight re-listed envelope fields deleted, a whole ``video_brief`` asset branch dropped,
five closed objects re-closed, a ``maxItems`` and two ``maxLength`` deleted, and an
``attestation_uri`` pattern put back to a nine-assertion anti-SSRF form upstream had relaxed.

**AND :func:`codegen.patch.replacements`' EXPIRY CLAUSE COULD NOT SEE ANY OF IT.**  That
clause fires on BYTE EQUALITY between the carried file and the published one, so all it can
read is "differs"; it cannot ask WHY, and a file that differs for the wrong reason is
indistinguishable from one that differs for the right one.
:data:`codegen.patch.AUTHORED_AGAINST` is the missing half and this module is its gate.

**THE BASE IS THE BUNDLE THE SETS BEFORE IT PRODUCE, NOT THE PUBLISHED ONE**, which is the
measurement that made this gate pay for itself within the hour.  ``for_build`` applies
:data:`codegen.patch.BUILD` in order, each set to the output of the last, so a replacement is
copied over the document as the PRECEDING sets left it.  ``patches/8525`` rewrites
``core/reporting-reliability-statistics.json#/properties/evidence/properties/attestation_uri``
from ``{type, format, pattern}`` to a ``$ref`` on its extracted ``core/https-url.json`` -- so
a file based on the published text reverts that extraction too, which the 3.2-authored file
did and which no instrument reported: ``patch_acceptance`` compares the table WITH and
WITHOUT one set, and a node both of those agree on cannot be drawn apart.  The digest is
what sees it, and :func:`base_of` is where this module states it.
"""

from __future__ import annotations

import json
import pathlib

import fresh
import pytest

from codegen import bundle, patch

#: The bundle the BUILD is pinned to, from the one declaration of it.
PUBLISHED = fresh.PUBLISHED

#: **THE ONE ENTRY THAT DECLARES NOTHING YET, AND THIS LIST MAY ONLY SHRINK.**
#:
#: ``patches/9354``'s ``core/app-item.json`` differs between 3.2 and 3.3 in the publication
#: base and in nothing else -- 6 diff lines, 3 of them ``$ref`` prefixes and 0 substantive --
#: so :func:`codegen.patch.rebased` already re-spells it and the file is the authored text of
#: BOTH published documents.  Its repair is therefore two digests in a list rather than a
#: re-authoring, and it is outstanding because that manifest belongs to another change.
#:
#: A new entry does NOT belong here.  Add ``authored_against`` when you add the entry: the
#: digest is one command (:func:`codegen.patch.published_digest`) and the whole cost of
#: omitting it is the table above.
UNDECLARED = ("patches/9354",)


def base_of(patch_set: str) -> pathlib.Path:
    """The bundle ``patch_set``'s replacements are actually copied over.

    ``BUILD[:index]`` applied to :data:`PUBLISHED` -- the configuration ``for_build`` hands
    this set, and therefore the only text a digest of its base can be taken against.
    """
    return patch.for_build(PUBLISHED, patch.BUILD[: patch.BUILD.index(patch_set)])


def _replacement_entries(patch_set: str) -> list[dict[str, object]]:
    manifest = json.loads((pathlib.Path(patch_set) / patch.MANIFEST).read_text())
    return list(manifest.get("replacements", ()))


SETS_WITH_REPLACEMENTS = tuple(
    name for name in patch.BUILD if _replacement_entries(name)
)


def test_the_build_has_replacements_to_grade() -> None:
    """The population is non-empty, so every clause below ranges over something.

    First and not a formality: every other clause here is a loop over
    :data:`SETS_WITH_REPLACEMENTS`, and a loop over nothing passes.
    """
    assert SETS_WITH_REPLACEMENTS, "no BUILD set carries a `replacements` entry"
    assert set(UNDECLARED) <= set(SETS_WITH_REPLACEMENTS), (
        f"{sorted(set(UNDECLARED) - set(SETS_WITH_REPLACEMENTS))} is named outstanding and "
        "carries no replacement entry -- delete the row rather than carrying a dead name"
    )


@pytest.mark.parametrize("patch_set", SETS_WITH_REPLACEMENTS)
def test_every_replacement_entry_names_the_base_it_was_authored_against(patch_set: str) -> None:
    """Each entry carries ``authored_against``, or its set is the one named outstanding.

    The obligation :data:`codegen.patch.AUTHORED_AGAINST` describes, asserted as a list that
    may only shrink.  It is here rather than in
    :func:`codegen.patch.replacements` for one reason: an entry declaring nothing is the
    state every entry of this repository was in before today, and making the LOADER raise on
    it would break the build in the same commit that gives the three declared entries their
    digests.  Nothing about the mechanism prefers a test; when ``UNDECLARED`` is empty, move
    the clause into ``_authored_against`` and delete this one.
    """
    missing = [
        str(entry["document"])
        for entry in _replacement_entries(patch_set)
        if not entry.get(patch.AUTHORED_AGAINST)
    ]
    if patch_set in UNDECLARED:
        assert missing, (
            f"{patch_set} is named in UNDECLARED and every entry of it now declares a base "
            "-- delete it from that list, which may only shrink"
        )
        return
    assert not missing, (
        f"{patch_set} replaces {missing} and declares no {patch.AUTHORED_AGAINST}. A "
        "replacement is a WHOLE FILE copied over the published document, so it is right "
        "only for the text it was computed from; record that text's digest "
        f"(codegen.patch.published_digest) or the next bundle bump reverts upstream's work "
        "in silence. This module's docstring carries what that cost, measured."
    )


@pytest.mark.parametrize("patch_set", SETS_WITH_REPLACEMENTS)
def test_the_declared_base_is_the_text_the_build_copies_it_over(patch_set: str) -> None:
    """``replacements`` resolves at the bundle the BUILD actually hands this set.

    The positive half of the gate: the digest the entry declares IS the digest of the
    document as the preceding sets leave it, so the carried file is the published text plus
    the entry's edit and nothing of upstream's is lost by omission.  A green reading here is
    what makes :data:`fresh.BUNDLE` a bundle whose replacements were computed from it.
    """
    base = base_of(patch_set)
    got = patch.replacements(pathlib.Path(patch_set), base)
    want = [str(e["document"]) for e in _replacement_entries(patch_set)]
    assert [r.document for r in got] == want
    for one in got:
        if not one.authored_against:
            continue
        assert patch.published_digest(base, one.document) in one.authored_against, (
            f"{patch_set}/{one.document}: declared {one.authored_against}, base publishes "
            f"{patch.published_digest(base, one.document)}"
        )


@pytest.mark.parametrize("patch_set", [s for s in SETS_WITH_REPLACEMENTS if s not in UNDECLARED])
def test_the_other_bundle_is_refused_by_name_and_not_applied_in_silence(patch_set: str) -> None:
    """Handed :data:`fresh.SECOND`, each declared entry RAISES and says what to do.

    **THE CLAUSE THAT IS THE WHOLE POINT.**  Before the declaration existed, applying a
    3.2-authored replacement to 3.3 was a successful copy that reverted upstream's work; with
    it, applying a 3.3-authored replacement to 3.2 is a refusal naming the document, both
    digests and the repair.  The direction is incidental -- what is gated is that a
    replacement cannot be copied over a text it was not computed from, whichever text that
    is.

    The refusal's CONTENT is asserted and not only its type, because a message that does not
    name the two digests sends a reader to diff two bundles by hand, and because "re-author
    from the published text" is the one instruction here that is easy to get backwards: a
    file edited TOWARDS the published one keeps whatever the author did not notice, which is
    how 1,957 witnesses moved.

    **WHICH REFUSAL IS OWED DEPENDS ON WHETHER THE OTHER BUNDLE HOLDS THE DOCUMENT, and
    asserting one refusal for both cases is what reddened this clause on the 3.3 pin.**  Two
    sets replace documents 3.3 INTRODUCES -- ``patches/extensible-enums-oneof``'s five
    ``enums/`` documents, and ``patches/standard-string-types``'
    ``core/reporting-subscription.json``, ``core/identifier.json`` and
    ``trust/v1/trust.json``, each carrying ``x-added-in: 3.3.0``.  Over the other bundle those
    are not stale replacements; they are documents that bundle has never had, and
    ``patch.replacements`` says so in a refusal of its own: *"the published bundle holds no
    such document, so this is an ADDED document and not a replacement"*.  Both refusals are
    correct and neither substitutes for the other, so the clause asks for the one the case
    makes available and NAMES which case it is.  What is gated either way is that the entry
    cannot be copied over a text it was not computed from, silently.
    """
    other = fresh.SECOND
    documents = [str(e["document"]) for e in _replacement_entries(patch_set)]
    held = set(bundle.portable(other))
    with pytest.raises(ValueError) as refused:
        patch.replacements(pathlib.Path(patch_set), other)
    said = str(refused.value)
    assert any(d in said for d in documents), f"the refusal names no document: {said}"
    if all(d in held for d in documents):
        assert "RE-AUTHOR" in said, f"the refusal gives no instruction: {said}"
        assert said.count("sha256:") >= 2, (
            f"the refusal states fewer than two digests, so a reader cannot tell which text "
            f"the file was computed from: {said}"
        )
    else:
        absent = sorted(d for d in documents if d not in held)
        assert "holds no such document" in said, (
            f"{other} holds none of {absent}, so the refusal owed is the added-document one "
            f"and not the digest one: {said}"
        )


@pytest.mark.parametrize("patch_set", [s for s in SETS_WITH_REPLACEMENTS if s not in UNDECLARED])
def test_the_measured_block_is_about_the_bundle_the_digest_pins(patch_set: str) -> None:
    """Each declared entry's ``measured`` names the bundle its figure was taken on.

    **A ``measured`` BLOCK DESCRIBING THE PREVIOUS BUNDLE IS THE SAME DEFECT ONE LEVEL UP.**
    The digest pins which text the file was computed from; the figure is a statement about
    that text and the carried one, so a figure taken on another bundle is evidence for a pair
    that no run reads.  Asserted as the bundle's own name appearing in the entry's
    ``measured`` string, which is the weakest check that cannot pass on a stale block.
    """
    for entry in _replacement_entries(patch_set):
        if not entry.get(patch.AUTHORED_AGAINST):
            continue
        measured = str(entry.get("measured") or "")
        assert measured, (
            f"{patch_set}/{entry['document']} declares a base and no `measured` figure -- "
            "re-authoring is two lines of this manifest and this is the second one"
        )
        assert PUBLISHED.name in measured, (
            f"{patch_set}/{entry['document']}'s `measured` does not name {PUBLISHED.name}, "
            f"so it may be a figure from another bundle: {measured[:200]}"
        )
        assert "patch_acceptance" in measured, (
            f"{patch_set}/{entry['document']}'s `measured` names no instrument; the gate for "
            "this kind is survey/patch_acceptance.py and the artifact is "
            f"test-results/patch-acceptance/: {measured[:200]}"
        )
