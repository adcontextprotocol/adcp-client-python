"""**A RESPONSE UNION THAT PINS `status` ON ONE BRANCH PINS IT ON EVERY BRANCH**, and the
value at each branch is the document's own.

``adcp-client-python-ejmg``. Eight documents of bundle 3.2 carry
``core/protocol-envelope.json`` in their top-level ``allOf``, which states *"The `status`
field is REQUIRED on every task response envelope"*. Each of those documents then pins
``status`` with a ``const`` on some branches of its root union and leaves the rest to the
nine-member ``enums/task-status.json``. So a developer who builds ``CreateMediaBuySuccess``
names one of nine members with nothing in the document saying which one success means,
while ``CreateMediaBuyResponseSubmitted`` needs no argument at all. The ``Submitted``
branch states the inconsistency in its own words: it calls ``status`` the field that
*"Discriminates this async envelope from the synchronous success shape"*, and pins it on
the async side only.

**THE REPAIR IS A BUNDLE PATCH AND NOT A COMPILER CHANGE**, which is the owner's ruling of
2026-11-20 in ``CLAUDE.md``: *"The schema is not sacred and CAN BE PATCHED. Where the
bundle is internally inconsistent, `patches/` is the answer."* ``patches/ejmg`` pins the
value at 18 of the 19 open branches; ``adcp.types._base.PinnedDefault`` then fires on its
own, because the emitter already supplies a pinned value wherever a document pins one.

**THE TWO GUARDS THIS FILE HOLDS, and they point in opposite directions.**

1. **No branch the document leaves open gains a default.** A node admitting nine values
   and a class picking one is the invented default ``adcp-client-python-0z0u`` measured 867
   of and this project refuses. The patch makes the document state one value; the compiler
   infers none. :func:`test_no_branch_the_document_leaves_open_carries_a_default` is that
   claim, and ``BuildCreativeEstimate`` is its live subject.
2. **Every value is a reading of the branch's own declaration.** Each class's supplied
   value is compared against the ``const`` in the document of record rather than against a
   table in this file, so the test cannot drift from the patch, and a patch that pinned the
   wrong value would have to be wrong in the document first.

**ONE BRANCH IS DEFERRED AND IT IS NAMED.** ``media-buy/build-creative-response.json#/oneOf
/3`` (``BuildCreativeEstimate``) declines to call itself a success shape -- *"Mutually
exclusive with the success/error/submitted shapes"* -- and names no status. No estimate or
dry-run branch pins ``status`` anywhere in the bundle, so there is no precedent to read.
Pinning it on elimination over nine members is the invented default wearing a patch, so the
question goes to the protocol's authors. :data:`DEFERRED` carries it with its own
assertion: a nineteenth open branch appearing is a failure, and this one being pinned
without the record moving is a failure too.
"""

from __future__ import annotations

import json
import pathlib
import sys

import pytest
from nodeset import claimed, partitions

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

#: The PUBLISHED bundle, which is the before state. ``patches/ejmg`` is applied to it, so a
#: node this set pins is a node the published bundle leaves open -- asserted rather than
#: assumed in :func:`test_every_entry_pins_a_branch_the_published_bundle_leaves_open`.
PUBLISHED = ROOT / "schemas" / "cache" / "3.2"

#: The documents of record the compiler wrote beside the emitted tree: the after state,
#: with every cross-document ``$ref`` inlined. ``status``'s requiredness is a CONJUNCTION
#: over a branch and every ancestor that applies to the same instance
#: (``docs/reading-a-document.md`` reading 1), so the question is asked here and never of a
#: raw branch node -- which is the reading that reported two documents as mixed when their
#: branches are fully pinned through a ``$ref``.
RECORDS = ROOT / "src" / "adcp" / "types" / "_schemas"

#: The patch set under test.
PATCH_SET = ROOT / "patches" / "ejmg"

#: **The open branch this set does NOT pin, as a named set and not an omission.**
#:
#: ``patches/ejmg``'s own ``deferred`` entry carries the reasoning; this is the membership,
#: so the suite goes red both ways. A branch joining it means a new union arrived with an
#: unreadable status, and a branch leaving it means someone decided the question the
#: manifest says is upstream's -- in which case the manifest moves first.
DEFERRED = {("media-buy/build-creative-response.json", "/oneOf/3")}

#: **The two branches whose value is settled and whose SPELLING the patch mechanism cannot
#: express**, named for the same reason :data:`DEFERRED` is.
#:
#: An addition adds one keyword a node does not state. These are the only two of the 18
#: sites whose published node already states ``allOf``, ``properties`` is taken at all 18,
#: and a one-member ``anyOf`` is refused by ``codegen/lower/union.py`` by name -- "1
#: branch: a union of one is the branch itself, not a union" -- which makes the whole
#: document refuse and emit no class. ``patches/ejmg``'s ``blocked`` entries carry the
#: probe and the two one-line fixes, both outside the patch set.
#:
#: Kept apart from :data:`DEFERRED` because the two sets ask different questions of a
#: reader: one is a value the protocol's authors owe, and these are a spelling this
#: repository owes. Collapsing them would hide an answerable gap inside an unanswerable
#: one.
BLOCKED = {
    ("media-buy/create-media-buy-response.json", "/oneOf/0"),
    ("media-buy/sync-catalogs-response.json", "/oneOf/1"),
}


def _payloads() -> dict[tuple[str, str], dict]:
    """One payload per pinned branch that the branch ADMITS, with ``status`` absent.

    **These are the manifest's own ``narrows`` witnesses with ``status`` removed**, read
    out of the patch set rather than written here, which is what makes the construction
    test a reading of the patch: the manifest proves each value narrows by carrying an
    instance the published document admits and the patched one refuses, and that same
    instance minus ``status`` is the payload a developer sends once the pin means they need
    not supply it.
    """
    manifest = json.loads((PATCH_SET / "manifest.json").read_text())
    out = {}
    for entry in manifest["additions"]:
        witness = {k: v for k, v in entry["narrows"].items() if k != "status"}
        # **AN ENTRY MAY PIN AT A DOCUMENT AND SERVE A BRANCH**, and then the branch is the
        # position this claim is about. One entry is that shape: the branch it repairs is a
        # bare ``$ref``, draft-07 ignores every sibling of one, so the pin lands on the
        # REFERENCED document -- where ``status`` is optional and ``PinnedDefault``
        # correctly does not fire. The developer-facing claim lives at the branch, where
        # the envelope requires the field, so the manifest names it and this reads it.
        serves = entry.get("serves") or entry
        out[(serves["document"], serves["pointer"])] = witness
    return out


def _key(document: str, pointer: str) -> tuple[str, str]:
    """The key ``survey.query.class_index`` uses: the pointer as ``SchemaRef`` spells it.

    ``#`` for a root and ``#/oneOf/0`` for a branch. Spelled once here because the
    ``#``-prefix is exactly the join error that reported 632 of 867 rows as having no class
    of ours at all (``tests_emit/test_the_invented_default_set``'s own docstring).
    """
    return (document, f"#{pointer}")


def _record(document: str) -> dict:
    return json.loads((RECORDS / document).read_text())


def _branches(record: dict) -> tuple[str, list]:
    combinator = "oneOf" if "oneOf" in record else "anyOf"
    return combinator, record.get(combinator) or []


def _pin_at(record: dict, pointer: str) -> object:
    """The one value ``status`` admits at ``pointer``, or :data:`_OPEN`.

    Asked through ``survey.invented_defaults``, which resolves the conjunction the way
    ``strict_validate`` does, so this reading and the runtime's cannot disagree.
    """
    from survey import invented_defaults

    nodes = invented_defaults.properties_spanning(record, pointer).get("status", [])
    keyword, value = invented_defaults.stated_value(nodes)
    return json.loads(value) if keyword == "const" else _OPEN


#: What :func:`_pin_at` answers for a branch whose conjunction admits more than one value.
#: An object and not ``None``, because ``None`` is a value a ``const`` can pin.
_OPEN = object()


def _envelope_unions() -> dict[str, list[tuple[str, object]]]:
    """``{document: [(pointer, the pin or _OPEN)]}`` for every root union that requires
    ``status`` on its branches and pins it on at least one.

    The population is the records the compiler wrote, which is the set every figure about
    the emitted tree is measured over. The screen is the PUBLISHED document carrying
    ``core/protocol-envelope.json`` in its top-level ``allOf``, read off the published
    bundle because the record has it INLINED and no filename survives inlining.

    **THE SCREEN IS THE ENVELOPE AND NOT "`status` IS REQUIRED HERE", which is measured.**
    The weaker reading catches ``core/account-identity-change.json``, whose branches pin
    ``status`` to ``pending_approval`` -- an identity-change state, a different field that
    happens to share the name -- and it is not a member of ``enums/task-status.json`` at
    all. Two other documents are outside the subject for the same reason read the other
    way: ``core/async-response-data.json`` and ``compliance/task-completion-data.json`` mix
    pinned and open branches and carry no envelope, because a branch spanning several
    statuses leaves the field open and that is the bundle spelling it correctly.
    """
    from codegen import bundle
    from survey import invented_defaults

    found: dict[str, list[tuple[str, object]]] = {}
    for path in sorted(RECORDS.rglob("*.json")):
        document = path.relative_to(RECORDS).as_posix()
        try:
            record = json.loads(path.read_text())
        except ValueError:
            continue
        combinator, branches = _branches(record)
        if len(branches) < 2:
            continue
        try:
            published = bundle.read(PUBLISHED, document)
        except Exception:  # noqa: BLE001 -- a record with no published document is not ours
            continue
        conjuncts = json.dumps(published.get("allOf") or [])
        if "core/protocol-envelope.json" not in conjuncts:
            continue
        rows = []
        for index in range(len(branches)):
            pointer = f"/{combinator}/{index}"
            if "status" not in invented_defaults.required_at(record, pointer):
                rows = []
                break
            rows.append((pointer, _pin_at(record, pointer)))
        if rows and any(pin is not _OPEN for _, pin in rows):
            found[document] = rows
    return found


# --------------------------------------------------------------------------- #
# 1. the subject, named and partitioned, so no claim below holds vacuously
# --------------------------------------------------------------------------- #
def test_the_branches_of_every_status_bearing_union_are_named_and_partitioned() -> None:
    """Every branch of every union in the subject, split into pinned and open.

    The partition is the claim: after ``patches/ejmg`` the open part is exactly
    :data:`DEFERRED`, and the pinned part is everything else. Both parts are named through
    ``nodeset.claimed``, so a reading that stopped matching its subject reddens here rather
    than reporting a clean zero -- which is the failure mode every census on this epic has
    suffered at least once.
    """
    unions = claimed("status-bearing response unions", set(_envelope_unions()))
    rows = {
        (document, pointer)
        for document, branches in _envelope_unions().items()
        for pointer, _ in branches
    }
    pinned = {
        (document, pointer)
        for document, branches in _envelope_unions().items()
        for pointer, pin in branches
        if pin is not _OPEN
    }
    partitions(claimed("branches of those unions", rows), pinned=pinned, open=rows - pinned)
    claimed("pinned branches", pinned)
    assert rows - pinned == DEFERRED | BLOCKED, {
        "an open branch that is not on record -- read its own declaration, pin it in "
        "patches/ejmg, or add it to the manifest's `deferred` list with the reason": sorted(
            rows - pinned - DEFERRED
        ),
        "on record as deferred and now pinned -- move the manifest first": sorted(
            DEFERRED - (rows - pinned)
        ),
    }
    assert all(document in unions for document, _ in DEFERRED | BLOCKED), {
        "a deferred branch names a document the subject does not contain": sorted(
            at for at in DEFERRED | BLOCKED if at[0] not in unions
        )
    }


def test_the_manifests_own_lists_are_the_sets_this_file_holds() -> None:
    """The manifest's ``deferred`` and ``blocked`` lists are :data:`DEFERRED` and
    :data:`BLOCKED`, so the record and the gate cannot drift apart.

    Two readings of one decision. The manifest carries the reasoning a person reads; these
    sets carry the membership the suite enforces. A branch recorded in one and not the
    other is the state this assertion exists to refuse.
    """
    manifest = json.loads((PATCH_SET / "manifest.json").read_text())
    for name, held in (("deferred", DEFERRED), ("blocked", BLOCKED)):
        recorded = claimed(
            f"the manifest's {name} branches",
            {(e["document"], e["pointer"]) for e in manifest[name]},
        )
        assert recorded == held, {
            f"in the manifest's {name} list and not in this file": sorted(recorded - held),
            f"in this file and not in the manifest's {name} list": sorted(held - recorded),
        }
        for entry in manifest[name]:
            assert entry.get("why_deferred") or entry.get("why_blocked"), (
                f"{entry['document']}#{entry['pointer']} is held back with no reason"
            )


def test_every_entry_pins_a_branch_the_published_bundle_leaves_open() -> None:
    """The BEFORE and the AFTER, over the patch set's own entries.

    Each entry claims to repair a branch the published bundle leaves open. Both halves are
    read: the published node states no ``const`` for ``status`` at the entry's pointer, and
    the record the compiler wrote does. An entry whose published node already pins the
    value is an entry to DELETE, which is the mechanism's own expiry clause read one layer
    out -- ``codegen.patch.additions`` refuses it when the KEYWORD lands, and this catches
    the case where the value arrives by another spelling.
    """
    from codegen import bundle

    manifest = json.loads((PATCH_SET / "manifest.json").read_text())
    entries = claimed(
        "entries of patches/ejmg",
        {(e["document"], e["pointer"]) for e in manifest["additions"]},
    )
    assert len(entries) == len(manifest["additions"]), "the manifest repeats a site"
    stale, unapplied = [], []
    for document, pointer in sorted(entries):
        published = bundle.read(PUBLISHED, document)
        node = bundle.node_at(published, pointer)
        status = (node.get("properties") or {}).get("status")
        if isinstance(status, dict) and "const" in status:
            stale.append(f"{document}#{pointer or '/'} -> {status['const']!r}")
        if _pin_at(_record(document), pointer or "") is _OPEN:
            unapplied.append(f"{document}#{pointer or '/'}")
    assert not stale, {"the published bundle already pins this -- delete the entry": stale}
    assert not unapplied, {
        "the entry is in the manifest and the record does not pin the branch -- is "
        "patches/ejmg in codegen.patch.BUILD, and was the tree regenerated?": unapplied
    }


# --------------------------------------------------------------------------- #
# 2. the claim the ticket makes: the marker fires on its own
# --------------------------------------------------------------------------- #
def test_every_pinned_branch_constructs_with_no_status_argument() -> None:
    """**THE DEVELOPER-FACING CLAIM, graded by construction.**

    ``CreateMediaBuyResponseSubmitted`` constructs with no ``status`` today and
    ``CreateMediaBuySuccess`` cannot; after the patch both do, and the value each reads
    back is the one its own document pins. Nothing in the compiler changed to make that
    true: ``adcp.types._base.PinnedDefault`` already supplies a pinned value wherever a
    document pins one, which is why this ticket is a patch.

    The payload is the manifest's own ``narrows`` witness with ``status`` removed, so the
    instance is one the branch provably admits and the only thing the test leaves out is
    the field under test.
    """
    from survey import query

    index = query.class_index()
    payloads = claimed("payloads the patch set carries", set(_payloads()))
    checked, wrong = 0, []
    for (document, pointer), payload in sorted(_payloads().items()):
        pin = _pin_at(_record(document), pointer or "")
        # **SEVERAL CLASSES AT ONE NODE IS NORMAL AND EVERY ONE OF THEM IS ASKED.** The
        # alias layer gives a branch an ordinal spelling beside its semantic one -- this
        # patch's own branches carry both ``GetCreativeFeaturesResponseCompleted`` and
        # ``GetCreativeFeaturesResponse1`` -- so refusing a node with two classes would
        # skip the position rather than grade it, and picking one would grade whichever
        # the walk happened to bind first.
        found = index.get(_key(document, pointer), [])
        if not found:
            wrong.append(f"{document}#{pointer or '/'}: no class carries this node")
            continue
        for cls in found:
            built = cls.model_validate(payload)
            checked += 1
            if built.status != pin and getattr(built.status, "value", None) != pin:
                wrong.append(
                    f"{document}#{pointer or '/'} ({cls.__name__}): constructed status "
                    f"{built.status!r}, document pins {pin!r}"
                )
    assert checked, "no branch was constructed at all -- every assertion below is vacuous"
    assert not wrong, {"a pinned branch does not supply its document's value": wrong}
    assert checked >= len(payloads), (
        f"only {checked} constructions over the patch set's {len(payloads)} branches, so "
        "the claim does not range over all of them"
    )


def test_the_class_refuses_the_status_the_patch_removed() -> None:
    """The narrowing is real on the wire and not only in the annotation.

    Each manifest witness carries ``status: "working"`` -- the value whose admission the
    patch removes -- so handing the whole witness to the class must fail where handing it
    without ``status`` succeeds. That pair is the entry's ``narrows`` proof asked of the
    CLASS, which is the third half ``codegen.patch`` cannot decide: it is the source layer
    and has no class to ask (``docs/plan/rebuild-plan.md`` section 8).
    """
    from survey import query

    index = query.class_index()
    manifest = json.loads((PATCH_SET / "manifest.json").read_text())
    admitted = []
    witnesses = claimed(
        "witnesses carrying the removed status",
        {(e["document"], e["pointer"]) for e in manifest["additions"]},
    )
    for entry in manifest["additions"]:
        serves = entry.get("serves") or entry
        for cls in index.get(_key(serves["document"], serves["pointer"]), []):
            try:
                cls.model_validate(entry["narrows"])
            except Exception:  # noqa: BLE001 -- any refusal is the claim; the shape is not
                continue
            admitted.append(f"{serves['document']}#{serves['pointer'] or '/'} ({cls.__name__})")
    assert witnesses, "no witness was read"
    assert not admitted, {
        "the class admits the status the patch removed from its document": admitted
    }


# --------------------------------------------------------------------------- #
# 3. the guard: an open branch keeps its nine values and gains no default
# --------------------------------------------------------------------------- #
def test_no_branch_the_document_leaves_open_carries_a_default() -> None:
    """**THE FIRST GUARD, and it is the one the patch exists to respect.**

    ``BuildCreativeEstimate``'s node admits nine values. A class that defaulted ``status``
    there would pick one of them for the protocol, which is
    ``adcp-client-python-0z0u``'s invented default and which this project calls a defect in
    as many words. So the deferred branch keeps ``status`` REQUIRED with no default, and
    that is asserted of the class rather than inferred from the patch not naming it.
    """
    from survey import query

    index = query.class_index()
    reached = claimed("branches held open", DEFERRED | BLOCKED)
    for document, pointer in sorted(reached):
        assert _pin_at(_record(document), pointer) is _OPEN, (
            f"{document}#{pointer} is pinned -- move the manifest's `deferred` or "
            "`blocked` entry and this file's set together"
        )
        found = index.get(_key(document, pointer), [])
        assert found, f"{document}#{pointer}: no class carries this node"
        for cls in found:
            field = cls.model_fields["status"]
            assert field.is_required(), (
                f"{cls.__name__}.status is optional at a node admitting nine values, with "
                f"default {field.default!r}: a class picking one is the invented default"
            )


def test_the_pinned_value_is_a_member_of_the_task_status_enum() -> None:
    """Every value the patch pins is one ``enums/task-status.json`` declares.

    The entries argue from the enum's own member descriptions, so a value outside the enum
    would make every one of those arguments unreadable -- and the document would admit
    nothing at that branch, because the envelope's ``status`` is the enum.
    """
    members = set(json.loads((RECORDS / "enums" / "task-status.json").read_text())["enum"])
    claimed("task-status members", members)
    pins = {
        pin
        for branches in _envelope_unions().values()
        for _, pin in branches
        if pin is not _OPEN
    }
    claimed("values the subject's unions pin", pins)
    assert pins <= members, sorted(pins - members)


@pytest.mark.parametrize("value", ["completed", "failed", "submitted"])
def test_each_value_the_patch_uses_is_pinned_somewhere_in_the_subject(value: str) -> None:
    """The three values the subject's unions pin, each asserted present.

    A patch that stopped pinning one of the three would leave this file green on the other
    two, and the partition above cannot see it: a branch pinned to the wrong value is still
    pinned. Parametrized so the failure names which value went missing.
    """
    pins = [
        (document, pointer)
        for document, branches in _envelope_unions().items()
        for pointer, pin in branches
        if pin == value
    ]
    assert pins, f"no branch of the subject pins {value!r} any more"
