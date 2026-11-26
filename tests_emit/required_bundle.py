"""The documents a synthetic bundle must carry for the compiler to read it at all.

**THE OWNER'S RULING OF 2026-11-25, asked whether a three-document probe should satisfy the
whole compiler or whether the compiler's two unconditional refusals should narrow:** *"the
fixtures carry the closure."*  So this module is that closure, and the two refusals stay
exactly as written -- `codegen/bundle.py`'s *"silently emitting no base would make the
hierarchy a function of whether a file was found"* keeps its force.

**WHAT A BUNDLE IS REFUSED FOR, measured by repairing one layer at a time:**

1. ``codegen/bundle.py`` raises ``BuildFailure`` when the directory carries no
   ``manifest.json`` -- the task registry naming which documents are requests and which are
   responses.  :func:`write_registry` writes a one-tool registry over two documents the probe
   already holds, which satisfies the partition the compiler checks (no document in both
   slots) without asserting anything about either.
2. ``codegen/overrides.py`` raises ``OverrideRefused`` when a document one of its
   ``OVERRIDES`` rows names cannot be read.  The row is unconditional, so an override
   declared against an absent document refuses the whole build.
3. That document then ``$ref``s others, and each of those ``$ref``s more.

**THE CLOSURE IS COMPUTED AND NOT LISTED**, which is the only arrangement that does not go
stale: a new ``Override`` row, or a new ``$ref`` in a document one names, is picked up by the
next run rather than by somebody remembering to extend a list.  Measured on bundle 3.2 at the
time of writing: ``core/format.json`` alone reaches **87 documents**.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

#: Where a ``$ref`` names a document of the bundle, pulled out of the absolute URL the
#: published documents use -- ``https://adcontextprotocol.org/schemas/3.2.7/core/ext.json``
#: is ``core/ext.json``.  A fragment-only ``$ref`` (``#/definitions/X``) names the document it
#: sits in and contributes nothing.
_PUBLISHED = re.compile(r"/schemas/[\d.]+/(.+?\.json)")


def _refs(node: object, out: set[str]) -> None:
    """Every ``$ref`` string anywhere under ``node``."""
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str):
            out.add(ref)
        for value in node.values():
            _refs(value, out)
    elif isinstance(node, list):
        for value in node:
            _refs(value, out)


def _document(ref: str) -> str | None:
    """The bundle-relative document a ``$ref`` names, or ``None`` for a fragment."""
    published = _PUBLISHED.search(ref)
    if published is not None:
        return published.group(1)
    head = ref.split("#", 1)[0]
    return head or None


def closure(bundle: Path, *documents: str) -> set[str]:
    """``documents`` and everything they ``$ref``, transitively, within ``bundle``.

    A named document the bundle does not hold is skipped rather than raised on: the point is
    to copy what exists, and a reference the published bundle cannot satisfy is that bundle's
    problem rather than this helper's.
    """
    seen: set[str] = set()
    queue = list(documents)
    while queue:
        document = queue.pop()
        if document in seen or not (bundle / document).is_file():
            continue
        seen.add(document)
        found: set[str] = set()
        _refs(json.loads((bundle / document).read_text()), found)
        for ref in found:
            named = _document(ref)
            if named is not None and named not in seen:
                queue.append(named)
    return seen


def override_documents() -> tuple[str, ...]:
    """Every document ``codegen.overrides`` reads unconditionally.

    Asked of the module rather than listed here, so a new row is carried without an edit.
    """
    from codegen import overrides

    return tuple(sorted({override.document for override in overrides.OVERRIDES}))


def write_registry(at: Path, request: str, response: str) -> None:
    """A one-tool ``manifest.json`` naming ``request`` and ``response``.

    The two must be DIFFERENT documents: the compiler refuses a registry naming one document
    in both slots, because then it would take both message bases and the two sets are not a
    partition.
    """
    if request == response:
        raise ValueError(
            f"the registry's two slots must name different documents, not {request!r} twice"
        )
    (at / "manifest.json").write_text(
        json.dumps({"tools": {"probe": {"request_schema": request, "response_schema": response}}}, indent=2)
    )


def copy_required(at: Path, bundle: Path) -> tuple[str, ...]:
    """Copy every document the compiler reads unconditionally into ``at``.

    Returns what was copied, so a caller can report it. Byte-for-byte copies rather than
    stand-ins, for the reason the envelope is copied: a probe that asserts on inherited text
    must read the bundle's own text and not a second statement of it.
    """
    copied = sorted(closure(bundle, *override_documents()))
    for document in copied:
        target = at / document
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bundle / document, target)
    return tuple(copied)


#: Two documents of the closure, used as the registry's two slots where a probe has no two
#: documents of its own to name. Both are in ``core/format.json``'s closure, so
#: :func:`copy_required` has already written them, and naming them asserts nothing about the
#: probe's own subject -- which is the point: the registry is a fixture obligation, not a
#: thing under test.
_SLOTS = ("core/format.json", "core/format-id.json")


def prepare(at: Path, bundle: Path) -> tuple[str, ...]:
    """Make ``at`` a bundle this compiler will read, and return what was copied.

    One call, because every synthetic probe needs the same two things and a probe with a
    SINGLE document of its own cannot name two in the registry. The slots name two documents
    of the copied closure instead.
    """
    copied = copy_required(at, bundle)
    write_registry(at, *_SLOTS)
    return copied


def prepare_readable(at: Path, bundle: Path, *, request: str, response: str) -> tuple[str, ...]:
    """Make ``at`` READABLE without copying the transitive closure, and return what was copied.

    **USE THIS WHERE THE RUN'S POPULATION DOES NOT INCLUDE THE OVERRIDE DOCUMENTS**, which is
    every probe that names its own two or three documents explicitly. Measured on
    ``tests_emit/cells.py``'s ``compile_probe``, one probe compile:

        minimal (registry + the override documents)   0.10 s, 0 refusals
        full closure (87 documents)                   0.91 s, 0 refusals

    Nine times the cost for the same answer, and ``compile_probe`` is called once per CELL --
    which is why `tests_emit/test_decision_set.py` hit its per-test timeout the first time the
    closure went in here.

    **AND IT IS NOT A NARROWING OF THE RULING.** The owner's instruction was that the fixtures
    carry what the compiler reads unconditionally; that is the registry and the documents
    ``codegen.overrides.OVERRIDES`` names. The transitive ``$ref`` closure is read only when
    something COMPILES one of those documents, so a run whose population excludes them never
    reaches it. :func:`prepare` remains correct where the population is the whole directory --
    `test_emit_product.py`'s probes select with ``bundle.portable`` and need it.

    The registry names the probe's OWN documents here rather than two of the closure's, since
    the closure is not copied: pass two different documents the caller has written.
    """
    copied = []
    for document in override_documents():
        target = at / document
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bundle / document, target)
        copied.append(document)
    write_registry(at, request, response)
    return tuple(copied)
