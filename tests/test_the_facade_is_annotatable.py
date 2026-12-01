"""The flat surface is a TYPE to a checker and not a variable (``CLAUDE.md``'s contract).

**THE PROPERTY WAS DOCUMENTED AND NEVER IMPLEMENTED, and nothing graded it.** ``CLAUDE.md``'s
import architecture states it as a contract: *"The runtime ``__getattr__``/``__dir__`` live
under ``if not TYPE_CHECKING:`` so type checkers see the surface only via the explicit
``TYPE_CHECKING`` re-export block -- a typo'd import is flagged, not silently typed as
``object``."* Measured 2026-11-23 across four commits: ``src/adcp/types/__init__.py`` carried
**zero** ``if TYPE_CHECKING:`` or ``if not TYPE_CHECKING:`` statements at ``2671bf1e4``,
``539b7a3e2``, ``2e80a5290`` and trunk, had no ``__init__.pyi`` beside it, and defined
``__getattr__`` unguarded at module scope. The two occurrences of the word that a grep found
at the older commits were the facade re-exporting ``TYPE_CHECKING`` ITSELF -- once as a
string in ``__all__``, once as a row of ``_OWNED`` routing it to ``adcp.types._runtime`` --
so the commit that "dropped the block" dropped a re-exported WORD and there was never a
block to drop.

**WHAT IT COST, and it is the DX half of the leaf-scoped rename undone.** Every public name
is a variable to mypy, so ``def f(x: adcp.types.ReportingReceipt)`` is ``Variable
"adcp.types.ReportingReceipt" is not valid as a type`` even though the object is a class at
runtime. Over ``tests/type_checks/``: **107** ``valid-type`` errors with **49**
``attr-defined`` consequences, identical at ``539b7a3e2`` and at trunk -- present in both
because the block is absent in both. A consumer gets short names it cannot annotate with.

**WHY THIS CLAUSE AND NOT THE TYPE SUITE.** ``make test-type-checks`` would have caught it
and could not be reached: ``make ci-local`` -> ``typecheck-all`` -> ``typecheck`` runs
``mypy src/adcp`` FIRST, that target reports 4,139 errors in 696 files, and make stops at
the first failing prerequisite -- so the contract three targets later never ran. A gate that
only fires behind another red gate is not a gate. This one reads the facade's own AST in
under a second and depends on nothing being green.
"""

from __future__ import annotations

import ast
import pathlib

import pytest

FACADE = pathlib.Path(__file__).resolve().parents[1] / "src" / "adcp" / "types" / "__init__.py"

#: The two names whose runtime definition must be invisible to a checker. ``CLAUDE.md`` names
#: exactly these, and the reason differs per name: ``__getattr__`` is the catch-all mypy will
#: answer ANY attribute with -- so a typo types as ``object`` and passes -- and ``__dir__``
#: is what a reader's tooling enumerates.
GUARDED = ("__getattr__", "__dir__")


@pytest.fixture(scope="module")
def tree() -> ast.Module:
    """The facade parsed, because every question here is about its TEXT.

    Not imported: the property under test is what a STATIC reader sees, and importing the
    module runs the half that is supposed to be hidden from one.
    """
    return ast.parse(FACADE.read_text())


def _guard(node: ast.stmt, negated: bool) -> bool:
    """Is ``node`` an ``if TYPE_CHECKING:`` (or ``if not TYPE_CHECKING:``) statement?"""
    if not isinstance(node, ast.If):
        return False
    test = node.test
    if negated:
        if not isinstance(test, ast.UnaryOp) or not isinstance(test.op, ast.Not):
            return False
        test = test.operand
    elif isinstance(test, ast.UnaryOp):
        return False
    return isinstance(test, ast.Name) and test.id == "TYPE_CHECKING"


def test_the_facade_carries_a_type_checking_re_export_block(tree: ast.Module) -> None:
    """``if TYPE_CHECKING:`` exists and its body is imports.

    The block is what makes a published word a CLASS to a checker rather than the ``object``
    a module-level ``__getattr__`` returns. Asserted on the shape and not on a count, so the
    clause survives the surface growing.
    """
    blocks = [node for node in tree.body if _guard(node, negated=False)]
    assert blocks, (
        "src/adcp/types/__init__.py carries no `if TYPE_CHECKING:` block, so every name of "
        "the flat surface is a VARIABLE to a type checker and no consumer can annotate "
        "with one. CLAUDE.md states the block as a contract; the generator that writes it "
        "is codegen/facade.py (literal_stub_imports), and the repair belongs there and "
        "never in the generated file."
    )
    imports = [
        statement
        for block in blocks
        for statement in block.body
        if isinstance(statement, ast.ImportFrom | ast.Import)
    ]
    assert len(imports) > 1000, (
        f"the block holds {len(imports)} import(s), which cannot cover a surface of "
        "thousands of words -- a block that names a few is the same defect as no block for "
        "every word it omits"
    )


def test_every_advertised_word_is_in_the_block(tree: ast.Module) -> None:
    """``__all__`` and the block advertise the SAME words.

    A word in ``__all__`` that the block omits is a name a consumer is told to import and
    cannot annotate with; a word in the block that ``__all__`` omits is one a checker
    resolves and ``from adcp.types import *`` does not deliver. Either way the two
    statements disagree about one surface, which is the shape
    ``tests_emit/test_the_surface_exports_something.py`` grades one layer down.
    """
    advertised: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "__all__" for target in node.targets
        ):
            advertised = {
                element.value
                for element in getattr(node.value, "elts", [])
                if isinstance(element, ast.Constant) and isinstance(element.value, str)
            }
    assert advertised, "the facade states no literal __all__, which this clause needs first"

    bound: set[str] = set()
    for block in (node for node in tree.body if _guard(node, negated=False)):
        for statement in block.body:
            if isinstance(statement, ast.ImportFrom | ast.Import):
                bound.update(alias.asname or alias.name for alias in statement.names)

    missing = sorted(advertised - bound)
    assert not missing, (
        f"{len(missing)} word(s) of __all__ are absent from the TYPE_CHECKING block, so a "
        f"consumer can import them and cannot annotate with them: {missing[:10]}"
    )


@pytest.mark.parametrize("name", GUARDED)
def test_the_runtime_lookup_is_hidden_from_the_checker(tree: ast.Module, name: str) -> None:
    """``__getattr__`` and ``__dir__`` are defined under ``if not TYPE_CHECKING:``.

    **THE HALF THAT MAKES A TYPO AN ERROR.** A module-level ``__getattr__`` is a catch-all a
    checker answers any name with, so with it visible the block above stops being the only
    surface and ``adcp.types.Prodcut`` types as ``object`` instead of failing. Parametrised
    so a failure names which of the two is exposed.
    """
    at_module_scope = [
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name
    ]
    assert not at_module_scope, (
        f"{name} is defined at module scope in src/adcp/types/__init__.py, so a type checker "
        "treats it as a catch-all for every attribute and a typo'd import is silently typed "
        "`object` rather than flagged. CLAUDE.md requires it under `if not TYPE_CHECKING:`; "
        "the generator is codegen/facade.py."
    )
    guarded = [
        node.name
        for block in (node for node in tree.body if _guard(node, negated=True))
        for node in block.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name
    ]
    assert guarded, (
        f"{name} is defined nowhere under `if not TYPE_CHECKING:` -- the runtime lookup has "
        "to exist, so this is a move and not a deletion"
    )
