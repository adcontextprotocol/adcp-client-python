"""Every public types package imports first, in a fresh interpreter (#1784).

``from adcp.types.domains.formats.canonical._base import Item`` used to
raise ``ImportError`` when it was the first adcp import in a process: the domain
roots imported every schema module eagerly, so ``formats/canonical/_base.py``'s
``from ...core import <module>`` ran ``core/__init__``, which pulled in every
response union, one of which reached back into ``formats/canonical`` while
``_base`` was half built. Whether a script failed depended on which unrelated
import came first.

Nothing is imported until a MODULE is, now. ``adcp.types.domains`` is a mirror
of the module paths under ``adcp.types._schemas`` and its own docstring states
the whole of what it owes -- *"what is owed is a second NAME for a module, not a
second module"* -- so a domain root is the private package object itself, bound
in ``sys.modules`` under the second name, declaring whatever that package
declares and nothing more. These tests import each public types package first in
a fresh interpreter, which is the only way to grade an import-order defect, and
pin the behaviours the mirror has to keep.

**WHAT THE ROOTS BIND, measured.** 22 of the 24 mirrored roots are PACKAGES
whose ``__init__`` declares nothing -- a class is reached at the module that
declares it (``adcp.types.domains.core.account_ref.AccountReference``) or on the
flat surface (``adcp.types.AccountReference``), never off the package root. The
other two, ``adagents`` and ``brand``, are single-document MODULES at the top of
the tree and declare their own ``__all__``. So the name half below is derived
from the root rather than listed, and it grades 51 names across those two.
"""

from __future__ import annotations

import importlib
import subprocess
import sys

import pytest

import adcp.types.domains as domains

_FRESH = [sys.executable, "-I", "-c"]

#: The tree the mirror names a second time. One prefix substitution is the whole
#: of the mapping, so every assertion below states both spellings of one module.
_DECLARED_ROOT = "adcp.types._schemas"


def _fresh_import(statement: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*_FRESH, statement + "\nprint('imported')"],
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )


#: #1784's reported entry points, each paired with the CLASS it reaches, or
#: ``None`` where the statement imports a package and reaches no class.
#:
#: **THE PAIR IS ONE DECLARATION BECAUSE THE TWO HALVES CAN DRIFT APART, AND THE
#: DRIFT IS SILENT IN THE WRONG DIRECTION.**  This clause's subject is import
#: ORDER: it runs a statement as the FIRST adcp import of a fresh interpreter and
#: grades that the process exits 0.  A statement that stopped naming a real class
#: would be repaired most cheaply by dropping the class -- and then the clause
#: still passes while no longer grading a class reached through a half-built
#: module, which is the whole of what #1784 was.  Red is recoverable; vacuously
#: green is not, so the class is declared beside the statement and
#: :func:`test_every_entry_point_still_names_a_class` asserts it is still there.
_ENTRY_POINTS: list[tuple[str, tuple[str, str] | None]] = [
    (
        "from adcp.types.domains.formats.canonical._base import Item",
        ("adcp.types.domains.formats.canonical._base", "Item"),
    ),
    ("import adcp.types.domains.formats.canonical", None),
    (
        "import adcp.types; from adcp.types.domains.formats.canonical._base import Item",
        ("adcp.types.domains.formats.canonical._base", "Item"),
    ),
    (
        "from adcp.types.domains.core import error; error.Error",
        ("adcp.types.domains.core.error", "Error"),
    ),
    (
        "from adcp.types.domains.creative.list_creative_formats_response import "
        "ListCreativeFormatsResponseCreativeAgent",
        (
            "adcp.types.domains.creative.list_creative_formats_response",
            "ListCreativeFormatsResponseCreativeAgent",
        ),
    ),
]


@pytest.mark.parametrize("statement", [statement for statement, _ in _ENTRY_POINTS])
def test_the_reported_entry_points_import_first(statement: str) -> None:
    """#1784's own entry points, at the names the documents give them.

    ``formats/canonical/_base.json`` states ``slots`` and the compiler names its
    item ``Item`` for the ``slots/items`` node, declared in the module the
    document compiles to.  It was spelled ``SlotsItem`` before the leaf-scoped
    naming; ``tests/test_lazy_types.py``'s ``PRE_LEAF_SCOPED`` row is where that
    mapping is recorded and gated on the STAMP -- the class here is the one
    carrying ``formats/canonical/_base.json#/properties/slots/items``, and the
    old spelling is reachable neither at this module nor on the flat surface.

    The originally reported import was spelled ``from adcp.types.domains.formats
    import Slot`` -- a class read off a PACKAGE root, which is the previous
    generator's eager-root surface and not something a mirror of module paths
    ever answered.  ``Slot`` IS a live flat spelling of the same object today
    (``adcp.types.Slot``); what it never was is an attribute of the package.
    """
    result = _fresh_import(statement)
    assert result.returncode == 0, result.stderr[-2000:]
    assert result.stdout.strip() == "imported"


@pytest.mark.parametrize("statement,reaches", _ENTRY_POINTS)
def test_every_entry_point_still_names_a_class(
    statement: str, reaches: tuple[str, str] | None
) -> None:
    """The class each entry point names exists, and the statement still spells it.

    **THIS IS THE ANTI-VACUITY HALF, and it grades the test above rather than the
    tree.**  The clause above asserts a subprocess exits 0, so it cannot tell a
    statement that reaches a class from one that has been reduced to a bare
    module import after a rename -- both exit 0, and only one of them grades
    #1784.  Two things are therefore asserted here, in the parent process where a
    failure is a readable ``AttributeError`` and not 2 kB of child stderr:

    1. the declared ``(module, leaf)`` resolves to a class, so a word that moves
       again reddens HERE, naming the entry point and the leaf it lost;
    2. the statement's own text still contains that leaf, so the pair cannot be
       half-updated -- a statement edited to a different word while the
       declaration keeps the old one would otherwise leave this clause grading
       something the subprocess never imports.
    """
    if reaches is None:
        assert statement.startswith("import "), (
            f"{statement!r} declares no class, so it must be the package-import form; a "
            "`from X import Y` entry point with no declared class is ungraded by this clause"
        )
        return
    where, leaf = reaches
    assert leaf in statement, (
        f"_ENTRY_POINTS declares {where}.{leaf} and the statement does not spell {leaf!r}: "
        f"{statement!r}. The two halves have drifted, so this clause and the subprocess are "
        "grading different names."
    )
    module = importlib.import_module(where)
    held = getattr(module, leaf, None)
    assert isinstance(held, type), (
        f"_ENTRY_POINTS names {where}.{leaf} and it is {held!r}. The entry point above would "
        "go RED as an ImportError, and the cheap repair -- dropping the class from the "
        "statement -- would make it pass without grading a class at all. Re-point the pair at "
        "the class the node carries now: `tests/test_lazy_types.py`'s PRE_LEAF_SCOPED records "
        "the mapping for the words that have already moved."
    )


@pytest.mark.parametrize("domain", domains.mirrored())
def test_each_domain_root_imports_first_and_is_the_module_it_mirrors(domain: str) -> None:
    """The root imports first, and resolves to the module it is a second name for.

    Identity is the mirror's load-bearing claim: a loader that executed the
    package a second time under the mirror name would mint a second class for
    every node of every document below it, with an ``isinstance`` false against
    the class the runtime validates into. It is asserted here in the fresh
    interpreter, where a mis-ordered import would be what broke it.
    """
    statement = (
        "import sys\n"
        f"import adcp.types.domains.{domain} as root\n"
        f"import {_DECLARED_ROOT}.{domain} as declared\n"
        "assert root is declared, (root, declared)\n"
        f"assert sys.modules['adcp.types.domains.{domain}'] is declared\n"
        "for name in getattr(root, '__all__', ()):\n"
        "    getattr(root, name)\n"
        "assert not hasattr(root, 'NoSuchName')"
    )
    result = _fresh_import(statement)
    assert result.returncode == 0, result.stderr[-2000:]


def test_a_domain_root_imports_no_schema_module_and_one_module_pulls_in_no_sibling() -> None:
    """#1784 stated as what is in ``sys.modules``, which is what the defect was.

    Importing the root brings in nothing below it; importing ONE module brings
    in that module and its own ``$ref`` closure, and not the rest of the domain.
    ``core/format.json`` is the sibling the eager root used to drag in.
    """
    statement = (
        "import sys\n"
        "import adcp.types.domains.core as core\n"
        f"before = {{m for m in sys.modules if m.startswith('{_DECLARED_ROOT}.core.')}}\n"
        "assert before == set(), sorted(before)[:5]\n"
        "import adcp.types.domains.core.account_ref\n"
        f"after = {{m for m in sys.modules if m.startswith('{_DECLARED_ROOT}.core.')}}\n"
        f"assert '{_DECLARED_ROOT}.core.account_ref' in after\n"
        f"assert '{_DECLARED_ROOT}.core.format' not in after, "
        "'importing one module imported the domain'"
    )
    result = _fresh_import(statement)
    assert result.returncode == 0, result.stderr[-2000:]


def test_a_name_reached_through_the_mirror_is_the_declaring_modules_object() -> None:
    """Both spellings reach one module, and that module's class is one class.

    Stated as identity rather than as a ``sys.modules`` entry: the mirror name
    is registered when the import system is ASKED for it, and a process that
    already holds ``adcp.types._schemas.core`` reaches ``account_ref`` as an
    attribute of the package the mirror root IS, with no import at all.
    """
    from adcp.types.domains.core import account_ref as mirrored

    from adcp.types._schemas.core import account_ref as declared

    assert mirrored is declared
    assert mirrored.AccountReference is declared.AccountReference
