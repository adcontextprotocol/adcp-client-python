"""Every public path of ours names a document, or carries a reason.

This check reads the opposite direction from `tests/fixtures/public_api_snapshot.json`, and
that is the whole point of it. The snapshot records what upstream 9.6.1 published, so it
detects a recorded NAME that stops resolving. A PATH that this compiler publishes and
upstream never had sits outside the snapshot's population, and
`tests/test_public_api_accountability.py` inherits the same blind spot, because it declares
the snapshot's names.

So the snapshot cannot catch this class of defect by construction, and nothing else did.
`adcp.types.domains.common` is the measured case: it imports, it exports no name, no class
points into it, and none of the 1,020 documents the compiler emits from sits under `common/`.
A path we publish that no document names is the same class of thing as a word we publish that
no subject backs, and the second has a gate while the first had none.

The population and the mapping are the compiler's own production functions, not a census
written here. The owner's ruling of 2026-11-20 (`adcp-client-python-6id4`) is why: five
figures in one session were wrong, each from a hand-rolled script. `documents_by_path` records
which readings this check tried and what each one got wrong, because both wrong readings
looked right and reported findings.
"""

from __future__ import annotations

import pathlib
import pkgutil

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]

from codegen import bundle, emit, patch  # noqa: E402 -- the production population and layout

#: Where the compiler writes. `adcp.types.domains` is a prefix-substituting mirror of this
#: tree, so every package here is a path an adopter can import.
EMITTED = ROOT / "src" / "adcp" / "types" / "_schemas"

#: The pinned bundle, read through the patch set exactly as a build reads it
#: (`codegen.patch.for_build`), so this check and the emission range over one input.
#:
#: **3.3, WHICH IS WHAT THE EMISSION READS.**  This named 3.2 while the sentence preceding
#: it claimed one input with the emission, and the pin moved to 3.3 at `f224fd258`. Reading
#: the other bundle is not merely a different population: four of the patch sets carry a
#: whole-file replacement authored against a 3.3 document, and `patch._authored_against`
#: refuses one applied to 3.2 by digest -- correctly, because a replacement is a file
#: computed from ONE published text. So this clause raised that refusal rather than grading
#: anything, and the refusal reads as a stale patch when the patch is right and the bundle
#: named here was wrong.
BUNDLE = ROOT / "schemas" / "cache" / "3.3"

#: The paths that name no document and the reason each one is allowed to.
#:
#: A path belongs here only while its reason holds, and
#: `test_a_declared_path_that_names_a_document_loses_its_declaration` deletes the entry for
#: you by reddening when the reason stops being true. That symmetry is what separates a
#: declaration from an allowlist: an allowlist passes forever, and this table fails the day a
#: document arrives under one of its paths.
DECLARED: dict[str, str] = {
    "adcp.types.domains.common": (
        "Section 3a's CATALOGUE namespace, not a document directory. codegen/emit.py writes a "
        "catalogue module for every namespace the catalogue names, 'whether or not THIS run "
        "lowered a document that references one', and puts it on the export record with an "
        "EMPTY export set. codegen/emit.py's domain_modules reads that empty set and gives "
        "the namespace no public domain path: 'A module that exports NOTHING contributes no "
        "domain ... a <namespace>.py re-exporting it would be a public module with an empty "
        "__all__.' tests_emit/test_emit.py records the arithmetic -- 23 domains with a public "
        "module and a 24th, common, without one. The bundle holds no common/ directory and no "
        "common/*.json, the directory holds a zero-byte __init__.py and _vocabularies.py, and "
        "the domains mirror is what makes the package importable. Severity stops at "
        "discoverability: `from adcp.types.domains.common import X` fails for every X, so the "
        "path can only raise and can never hand a caller the wrong object. "
        "Bead adcp-client-python-t92y carries the measurement and the two answers for the "
        "mirror."
    ),
}


def published_paths() -> list[str]:
    """Every package of the emitted tree, as the path the `domains` mirror publishes.

    Walked rather than listed, so a package the compiler starts writing joins this check
    without anyone editing it. That is the same reason every name set in `codegen/` is
    derived, and it is what makes the check hold for the next namespace rather than for
    today's.
    """
    found = ["adcp.types.domains"]
    for module in pkgutil.walk_packages([str(EMITTED)], prefix="adcp.types.domains."):
        if module.ispkg:
            found.append(module.name)
    return sorted(found)


def documents_by_path() -> dict[str, set[str]]:
    """Each published path mapped to the documents the compiler emits into it.

    The population is `bundle.portable`, which `codegen/__main__.py` names as the tree's own:
    "The committed tree is the same command over `bundle.portable(BUNDLE)`". The mapping is
    `emit.module_path`, the production function that decides where each document lands. Both
    are the compiler's own, so neither is a census written here.

    **`query.documents` is NOT this population, and the difference is 39 documents.** That
    function is `catalogue.stating` -- the documents that state a catalogue entry -- and its
    docstring calls it "the 1,020 documents the compiler emits FROM", which overstates it:
    `bundle.portable` answers 1,059, every one of the 39 it adds is under
    `core/async-response-refs/`, and the emitted tree carries a module for each. Using
    `query.documents` here reported those packages as naming no document. The two populations
    nest -- nothing is in `catalogue.stating` and outside `bundle.portable` -- so the narrower
    one is right for a catalogue question and wrong for this one.

    **`__adcp_schema__` is the wrong reading for this question, and getting it wrong cost
    five false findings on the first run of this check.** That attribute is a `ClassVar` on
    every MODEL class, so `query.class_index` is determinate for a model and blind to
    everything else. Section 1 says why: "Only a model class carries that attribute, so an
    enumeration or a constrained-scalar alias is read through section 3a instead." A module
    holding only enumerations therefore has no indexed class, and the first run reported
    `adcp.types.domains.enums` and four `async_response_refs` packages as naming no document
    while `enums/match-type.json` and `core/async-response-data.json` compile straight into
    them. The document's own path answers for every kind of symbol; the class index answers
    for one kind.

    A package counts the documents of its subpackages too, because an adopter importing
    `adcp.types.domains.core` reaches everything beneath it.
    """
    out: dict[str, set[str]] = {}
    for document in bundle.portable(patch.for_build(BUNDLE)):
        parts = ["adcp", "types", "domains", *emit.module_path(document).split("/")]
        for depth in range(3, len(parts) + 1):
            out.setdefault(".".join(parts[:depth]), set()).add(document)
    return out


def test_every_published_path_names_a_document_or_carries_a_reason() -> None:
    """A path with no document behind it is undeclared, or it is a finding.

    The failure names each path and what the check wants, because the repair is a decision
    about that path and not a line to copy.
    """
    documents = documents_by_path()
    undeclared = [p for p in published_paths() if not documents.get(p) and p not in DECLARED]

    assert not undeclared, (
        f"{len(undeclared)} published path(s) name no document and carry no reason:\n  "
        + "\n  ".join(undeclared)
        + "\n\nAn adopter can import each of these and no document of the pinned bundle "
        "feeds it. Either a document reaches the path, or record WHY in this module's "
        "DECLARED table with the evidence. Do NOT add a bare entry: the reason is what the "
        "next reader checks, and a path listed without one reads as a decision nobody took."
    )


@pytest.mark.parametrize("path", sorted(DECLARED))
def test_a_declared_path_that_names_a_document_loses_its_declaration(path: str) -> None:
    """A declaration kept past its reason reads as a live decision, so delete it.

    This is `test_public_api_accountability.py`'s own symmetry said about a path instead of a
    name: the declaration is the record of a gap, and the gap closing is what retires the
    record. Without this half, the table above becomes an allowlist that passes forever.
    """
    found = documents_by_path().get(path)
    assert not found, (
        f"{path} is declared as naming no document, and {len(found or ())} document(s) now "
        f"reach it -- {sorted(found or ())[:4]}. Delete the entry from DECLARED."
    )


def test_the_declared_table_states_a_reason_for_every_path() -> None:
    """A path with an empty reason is an allowlist entry wearing a declaration's name."""
    thin = sorted(p for p, why in DECLARED.items() if len(why.split()) < 12)
    assert not thin, f"these declared paths carry no usable reason: {thin}"
