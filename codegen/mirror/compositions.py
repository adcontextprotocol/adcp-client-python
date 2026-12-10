"""THE PUBLIC DOMAIN COMPOSITIONS, DERIVED -- ``src/adcp/types/<domain>.py``.

    PYTHONPATH=.:src ./.venv/bin/python -m codegen.mirror.compositions [--check]

**WHY THIS MODULE EXISTS, AND IT IS :mod:`codegen.mirror.stubs`' REASON VERBATIM.**  That
module was written because 110 ``.pyi`` files "landed at ``80b76ae93`` with **no producer
anywhere in the repository** -- not under ``codegen/``, not under ``survey/``, not in the
Makefile".  The 24 public compositions are the second instance of exactly that: one file per
domain plus §3a's shared namespace, each a two-line re-export of
``adcp.types._surface.<domain>``, every one of them hand-created, and the only statement of
what they should contain living inside the GATE that grades them
(``tests_emit/test_the_public_domain_path.py``).

**WHAT THAT COST, measured 2026-12-10.**  The ``trust`` domain gained documents
(``trust/v1/trust.json``), the compiler aggregated it, ``_surface/trust.py`` was written --
and ``src/adcp/types/trust.py`` was not, because no step of any pipeline writes it.  So
``import adcp.types.trust`` raised ``ModuleNotFoundError`` while the domain surface sat
complete one module below, and FOUR clauses of two gates went red for one missing file:

* ``test_the_public_domain_path.py`` -- ``test_the_public_module_is_exactly_the_derived_composition[trust]``
  and ``test_one_object_across_the_seam[trust]``;
* ``test_the_domain_surface.py`` -- ``test_every_name_the_surface_exports_resolves_at_exactly_one_domain_name``
  and ``test_the_domain_name_gives_the_same_object_as_the_private_path``, both of which
  import ``adcp.types.<domain>`` for every domain and report the one that will not.

**A clause that reddens on drift is not a producer**, which is the sentence
:mod:`codegen.mirror.stubs` already makes; this module is the producer, and ``--check`` is
what a gate calls.

**THE DERIVATION IS THE GATE'S OWN, MOVED AND NOT COPIED.**  ``tests_emit`` imports
:func:`composition` from here, so there is ONE statement of the text and a new domain cannot
be graded against one spelling and written from another.  §7's rule -- "a line of Python is
text, and §7 puts every one of those behind ``render.py``" -- is why the text is not built in
``emit.py``: this is a writer beside the mirror's, not a lowering.
"""

from __future__ import annotations

import argparse
import ast
import pathlib
import sys

#: The package the compositions sit in, and the aggregator each one re-exports.
PACKAGE = pathlib.Path("src/adcp/types")

#: The SDK's own namespace, read for the one domain that composes upstream machinery.
CORE = pathlib.Path("src/adcp/core.py")

#: **The one domain whose WORD upstream also used for hand-written machinery.**  Its
#: composition re-exports those names from ``adcp.core`` beside the aggregator's, which is
#: why :func:`composition` takes ``restored`` at all.
COMPOSES_MACHINERY = "core"

#: Where ``--check`` writes what it found, beside every other instrument's artifacts.
ARTIFACTS = pathlib.Path("test-results") / "mirror-compositions"

#: The derived docstring of a DOMAIN's public composition, with ``{domain}`` left for the
#: name.  A module constant so the composition and the shared namespace's sit at one indent
#: and neither is a nested literal the other has to be read against.

DOMAIN_COMPOSITION = (
    '"""The public path of the ``{domain}`` domain: §1\'s one import path for its classes.',
    '',
    "The names are the compiler's, re-exported in one line from the aggregator it owns",
    'outright and compares byte for byte, ``adcp.types._surface.{domain}``.  This file is the',
    'COMPOSITION: it declares nothing, lists nothing, and the object reached at a name here',
    'is the class the private per-document module built.  Why the aggregator is a second',
    "file rather than this one is in ``adcp.types``' own docstring and in the ruling",
    "``codegen/emit.py``'s ``SURFACE`` carries.",
)


def machinery(core: pathlib.Path = CORE) -> list[str]:
    """The names ``adcp/core.py`` makes public, from its own source.

    A module-scope ``class``, ``def`` or assignment whose name is public, plus an ``X as X``
    import -- which is upstream's own re-export of ``DEFAULT_MAX_RESPONSE_BYTES`` and is the
    one form PEP 484 reads as public.  A plain ``import`` is machinery the module needed and
    not a name it offers, and a ``TypeVar`` is dropped because it is a parameter: counting it
    would put a name in the composition that no consumer writes.
    """
    found: set[str] = set()
    for node in ast.parse(core.read_text()).body:
        if isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            if not node.name.startswith("_"):
                found.add(node.name)
        elif isinstance(node, ast.Assign):
            value = node.value
            if isinstance(value, ast.Call) and getattr(value.func, "id", "") == "TypeVar":
                continue
            found.update(
                t.id for t in node.targets if isinstance(t, ast.Name) and not t.id.startswith("_")
            )
        elif isinstance(node, ast.ImportFrom):
            found.update(
                a.name for a in node.names if a.asname == a.name and not a.name.startswith("_")
            )
    return sorted(found)


def composition(domain: str, restored: list[str], shared: str | None = None) -> str:
    """The text of ``src/adcp/types/<domain>.py``.

    ``restored`` is the machinery the domain composes, in the ``X as X`` form.  Empty for
    every domain but :data:`COMPOSES_MACHINERY`, and the text is one function so that the
    composition cannot come to differ between the domain that needs the extra statements and
    the rest.  ``shared`` names §3a's shared namespace where the caller knows it, so that one
    namespace's first sentence can say what it is rather than calling it a domain.
    """
    if shared is not None and domain == shared:
        lines = list(SHARED_COMPOSITION)
    else:
        lines = [line.format(domain=domain) for line in DOMAIN_COMPOSITION]
    if restored:
        lines += list(MACHINERY_NOTE)
    lines += ['"""', ""]
    body = [
        f"from ._surface.{domain} import *  # noqa: F403",
        f"from ._surface.{domain} import __all__ as __all__",
    ]
    if restored:
        body = [*(f"from ..core import {name} as {name}" for name in restored), "", *body]
    return "\n".join([*lines, *body, ""])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="report what is missing or stale and write nothing (what a gate calls)",
    )
    parser.add_argument(
        "--domain",
        action="append",
        default=None,
        help="a domain to write; repeatable. Default: every `_surface/<domain>.py` there is",
    )
    args = parser.parse_args(argv)

    surface = PACKAGE / "_surface"
    known = sorted(
        p.stem
        for p in surface.glob("*.py")
        if not p.stem.startswith("_") and (args.domain is None or p.stem in args.domain)
    )
    # **§3a's SHARED NAMESPACE IS READ OFF THE CATALOGUE AND NEVER SPELLED HERE**, so this
    # writer and the gate cannot come to disagree about which of the 25 is not a domain.
    from codegen import catalogue

    restored = machinery()
    missing, stale, written = [], [], []
    for domain in known:
        want = composition(
            domain,
            restored if domain == COMPOSES_MACHINERY else [],
            shared=catalogue.SHARED,
        )
        path = PACKAGE / f"{domain}.py"
        if not path.is_file():
            missing.append(domain)
        elif path.read_text() != want:
            stale.append(domain)
        else:
            continue
        if not args.check:
            path.write_text(want)
            written.append(domain)

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    report = "\n".join(
        [
            f"domains with an aggregator  {len(known)}",
            f"  composition MISSING       {len(missing)}  {', '.join(missing) or '-'}",
            f"  composition STALE         {len(stale)}  {', '.join(stale) or '-'}",
            f"  written                   {len(written)}  {', '.join(written) or '-'}",
        ]
    )
    (ARTIFACTS / "report.txt").write_text(report + "\n")
    print(report)
    print(f"\nartifacts: {ARTIFACTS}")
    return 1 if args.check and (missing or stale) else 0


#: The derived docstring of §3a's SHARED namespace, which is NOT a domain and whose text must
#: not say it is (the owner's ruling of 2026-11-26): every other composition is the public
#: path of ONE domain's documents, and this is the path of the namespace §3a homes an entry in
#: when no single domain contains it.  Kept beside :data:`DOMAIN_COMPOSITION` for its reason.

SHARED_COMPOSITION = (
    '"""The public path of the SHARED namespace: §1\'s one import path for a cross-domain type.',
    '',
    '**NOT a domain, and that is the only way this file differs from its 23 siblings.**',
    'Each of those is the public path of one domain; this is the public path of the',
    'namespace §3a homes an entry in when no single domain contains it -- "an entry lives',
    'in the NARROWEST namespace that contains every position referencing it ... from more',
    'than one domain -> the shared namespace".  A value set or a structure the bundle',
    "states in two domains' documents is ONE type, and publishing it from either domain",
    'would be wrong about the other.',
    '',
    "**THE OWNER'S RULING OF 2026-11-26, OPTION A** (``docs/plan/rebuild-plan.md`` §2):",
    'the promotion applies, and an entry stated at a document ROOT moves like any other.',
    'A word this module publishes was published from a domain module such as',
    '``adcp.types.core`` before the ruling; the compatibility layer answers the old flat',
    'spelling, and the object is unmoved -- the DECLARATION is still in the private module',
    "of the document that is the entry's home.",
    '',
    "The names are the compiler's, re-exported in one line from the aggregator it owns",
    'outright and compares byte for byte, ``adcp.types._surface.common``.  This file is the',
    'COMPOSITION: it declares nothing, lists nothing, and the object reached at a name here',
    'is the class the private per-document module built.  Why the aggregator is a second',
    "file rather than this one is in ``adcp.types``' own docstring and in the ruling",
    "``codegen/emit.py``'s ``SURFACE`` carries.",
)

#: The extra paragraphs :data:`COMPOSES_MACHINERY`'s composition carries, because upstream
#: used that word for hand-written machinery no bundle document states.

MACHINERY_NOTE = (
    '',
    '**AND THIS IS THE ONE DOMAIN WHOSE WORD UPSTREAM ALSO USED FOR HAND-WRITTEN',
    "MACHINERY.**  Upstream's module at this path was 444 lines of the SDK's own types --",
    '``TaskResult``, ``AgentConfig``, ``DebugInfo``, ``Member`` -- and no bundle document',
    "states any of them.  They are restored at ``adcp.core``, the SDK's own",
    'namespace, and re-exported below in the ``X as X`` form a type checker reads as a',
    "re-export, so that ``from adcp.types.core import TaskResult`` resolves to upstream's",
    'class and not to something invented for the word.',
    '',
    "**They are deliberately NOT in ``__all__``, and the reason is another gate's",
    "reading rather than taste.**  ``__all__`` here is the aggregator's, which is the",
    'COMPILER\'s export set: ``tests_emit/test_the_domain_surface.py`` reads it as "every',
    'name resolves at exactly one private path and IS the object that path holds", and a',
    'name with no document behind it answers neither half.  A name is importable here',
    'and advertised only where the compiler put it.',
    '',
    '**``TaskStatus`` and ``Protocol`` are the same WORD as ours and a different concept,',
    "and nothing is aliased between them.**  Upstream's ``TaskStatus`` has five members",
    'including ``needs_input``; ours, from ``enums/task-status.json``, has nine including',
    '``input-required``, and neither set contains the other.  Ours stays at',
    "``adcp.types.enums`` and upstream's resolves here.  Upstream's ``Protocol`` is",
    '``{a2a, mcp}``, a transport selector, against a protocol-domain enumeration of ours',
    'with no shared value.  See ``docs/migration-from-upstream.md`` §5, which is written',
    'from this exact case.',
)


if __name__ == "__main__":
    sys.exit(main())
