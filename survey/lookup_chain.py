"""WHICH MODULES DOES THE FACADE'S LOOKUP CHAIN CONSULT, AND WHAT DOES EACH ONE ANSWER?

    PYTHONPATH=.:src python -m survey lookup_chain
    PYTHONPATH=.:src python -m survey lookup_chain --words 400

Writes ``test-results/lookup-chain/``.

**A CONSULT OF A MODULE THAT DOES NOT EXIST DOES NOT RAISE, WHICH IS WHY NOTHING FOUND
ONE FOR SIXTEEN DAYS.**  Every layer of ``adcp.types``' chain is reached through a guarded
``importlib.import_module`` whose ``ModuleNotFoundError`` arm returns an EMPTY SHIM, so a
deleted layer degrades to "one fewer consult" rather than to an error -- which is the
degradation the facade wants and also the one thing that hides a dead row.
``adcp.types._restored`` was deleted at ``ea2a58cf1`` and went on being consulted:
``_restored_module()`` answered with a synthesised stand-in whose ``__file__`` is ``None``
and whose ``STATED`` is ``{}``, so ``if name in restored.STATED`` could never fire.  No
test reddened, because absence does not raise.

**SO IMPORTABILITY IS NOT THE WHOLE QUESTION AND THIS INSTRUMENT ASKS THREE.**  A layer can
import and still answer nothing, and a layer can be absent and still be load-bearing on a
tree that has run its generator -- so the verdict is per layer and carries all three
readings:

* **CONSULTED** -- the modules the chain imports by name, read TWO ways and reported
  against each other.  ``adcp.types._lookup.consulted()`` is the chain's own answer, built
  from the constants its code reads; the AST walk is the independent one, resolving every
  ``importlib.import_module`` argument this file can evaluate -- a string literal, an
  f-string over the package's own name, or a module-level constant that is either.  A
  module the AST finds and the declaration does not name is a **FINDING** and is printed as
  one: it is a consult nothing derives, which is the shape ``_restored`` had.  An argument
  neither reading can evaluate -- ``import_module(owner)``, ``f"{PACKAGE}.{domain}"`` -- is
  reported as ``dynamic`` and named, rather than being silently absent from the population.

  **NEITHER READING ALONE IS ENOUGH, AND THE REFACTOR IS WHY.**  Before the chain moved out
  of the generator's template every consult was a literal and the AST saw all eight.  After,
  the layer walk is ``import_module(which.module)`` over a declared tuple -- better code and
  an AST walk that resolves nothing, which read as "0 named" on the first run of this
  instrument against the new tree.  A population that can go empty without saying so is
  what this file exists to stop, so it now asks the declaration first and uses the AST to
  check that the declaration is complete.
* **IMPORTS** -- the module imported live in this interpreter: ``IMPORTS``, ``ABSENT``
  (``ModuleNotFoundError`` for that module's own name, which is what the shim arm catches)
  or ``RAISES`` with the error.  ``ABSENT`` is the dead-consult verdict.
* **BINDS, and BINDS ALONE** -- over the words the flat surface advertises, how many this
  layer binds, and how many NO OTHER consulted layer binds.  The second column is the one
  that says whether a consult is load-bearing: a layer that binds a word nothing else binds
  is the only route to it, and a layer whose sole-binder count is zero can be deleted
  without any word losing its last route.  ``_restored`` binds nothing at all.

  **BINDING NOTHING IS NOT THE SAME AS BEING DEAD, and one row of this table proves it.**
  ``adcp.types._surface`` binds 0 of the advertised words and is load-bearing: the chain
  imports it to WALK it, for the domain names ``_domain_subjects`` asks each public domain
  module about.  So the two columns grade a WORD-serving consult, and a consult the chain
  reads something else from is graded by the verdict above and by its own caller.

  **IT IS DELIBERATELY NOT "WHICH LAYER THE CHAIN ANSWERED WITH", AND THAT IS A CORRECTION
  THIS FILE OWES ITS READER.**  That question needs the chain's consult ORDER -- the chain
  returns the FIRST layer that binds a word -- and an AST walk recovers the consults but not
  the order it reaches them in.  Attributing by "the first layer in the order the walk found
  them" produced a table in which ``adcp.types.core`` answered 1,541 words and
  ``_surface._flat`` 1,290: ``adcp/types/core.py`` ends with ``from ._surface.core import
  *``, so it binds every ``core`` word that ``_flat`` binds, and the walk simply reached it
  first.  A derived column read as a measured one is CLAUDE.md's second failure mode, so the
  column is not derived: every layer that binds a word is listed per word in the artifact,
  and a reader who needs precedence reads the chain.

**AND THE PUBLIC SURFACE IS THE OTHER HALF, BECAUSE A COUNT CANNOT SEE A WORD THAT RAISES**
(CLAUDE.md: *"THE GATE IS 'DOES ANY LIVE ``__all__`` NAME A WORD THAT RAISES'"*, recorded
there as one measurement that was never taken).  A re-emission held ``BOUND`` at 8,203
before and after and shipped a public word that raised ``AttributeError``, because the count
is a sum and one row left while another arrived.  So both live ``__all__``s are offered to
``getattr`` word by word and the raisers are named, not totalled.
"""

from __future__ import annotations

import argparse
import ast
import importlib
import json
import pathlib
import sys
from types import ModuleType

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "test-results" / "lookup-chain"

#: The package the chain belongs to.  Its ``__name__`` is what an ``f"{__name__}.x"``
#: argument resolves to, which is how three of the consults are spelled.
PACKAGE = "adcp.types"

#: The files the chain can live in, in the order a reader should prefer them.  Two rather
#: than one because the chain MOVED: it was 229 lines inside ``codegen/facade.py``'s
#: ``TEMPLATE`` and is now a module of its own, and an instrument that only knew the new
#: home could not measure the tree the move is graded against.
CHAIN = (
    pathlib.Path("src/adcp/types/_lookup.py"),
    pathlib.Path("src/adcp/types/__init__.py"),
)

#: Returned by ``getattr`` where an attribute is absent, so a layer binding ``None`` is
#: distinguished from a layer binding nothing.
MISS = object()

#: **THE FACADE ITSELF IS NOT A CONSULT, and excluding it is a correction this file had to
#: make.**  The chain imports ``adcp.types`` to read the four literals the generator writes
#: into it, so the AST finds it and the declaration rightly does not name it -- which read
#: as a FINDING on the first run against the new tree, and then as a BINDS row of 4,616
#: that took every other layer's sole-binder count to 0 by covering the whole surface.
#: Both are one mistake: the package a layer is reached FROM is not a layer.
NOT_A_LAYER = frozenset({PACKAGE, "adcp"})


def declared() -> tuple[str, ...]:
    """``adcp.types._lookup.consulted()``: the chain's OWN answer, or ``()`` before it exists.

    The chain builds this from the constants its code reads -- the layer tuple it walks, the
    two modules the SDK consult imports, the package it walks for the domain names -- so a
    layer dropped from the walk leaves this answer in the same edit.  ``()`` for a tree whose
    chain is still 229 lines inside a generator's string, where there is no declaration to
    read and the AST below is the whole population.
    """
    try:
        lookup = importlib.import_module(f"{PACKAGE}._lookup")
    except ModuleNotFoundError:
        return ()
    found = getattr(lookup, "consulted", None)
    return tuple(found()) if callable(found) else ()


def consulted(path: pathlib.Path) -> tuple[list[str], list[str]]:
    """The modules ``path``'s code imports BY NAME, and the arguments that are dynamic.

    Read from the AST, which is the reading that cannot agree with a declaration by
    construction: the module this instrument exists for survived because two statements of
    one list disagreed and only the unchecked one was consulted, so the check that matters is
    code against declaration and not declaration against itself.

    Three argument shapes resolve: a string literal; an f-string every placeholder of which
    is the package's own name; and a module-level constant whose value is either of those
    (:func:`_constants`), which is how ``import_module(SDK_SOURCE)`` is read.  An
    ``f"{PACKAGE}.{domain}"`` or a bare ``import_module(owner)`` does not: it is returned in
    the second list so a reader sees the population has a dynamic half rather than inferring
    the half is empty.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    env = _constants(tree, {"__name__": _dotted(path)})
    found: list[str] = []
    dynamic: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not _is_import_module(node.func):
            continue
        if not node.args:
            continue
        named = _static(node.args[0], env)
        if named is None:
            dynamic.append(ast.unparse(node.args[0]))
        elif named not in found:
            found.append(named)
    return found, dynamic


def _dotted(path: pathlib.Path) -> str:
    """``path``'s own ``__name__``, so an f-string over it resolves to what Python would.

    A package's ``__init__.py`` is the PACKAGE; anything else is the leaf.  Read off the
    path under ``src/`` rather than imported, because this function has to answer for a file
    whose module may not be importable on the tree being measured.
    """
    parts = path.with_suffix("").parts
    parts = parts[parts.index("adcp") :] if "adcp" in parts else parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _constants(tree: ast.Module, env: dict[str, str]) -> dict[str, str]:
    """``env``, plus every module-level ``NAME = <a string this file can evaluate>``.

    One pass in source order, so a constant may be written in terms of an earlier one --
    which is exactly how the chain spells them (``SURFACE = f"{PACKAGE}._surface"``).
    """
    env = dict(env)
    for node in tree.body:
        target = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        elif isinstance(node, ast.AnnAssign):
            target = node.target
        if not isinstance(target, ast.Name) or node.value is None:
            continue
        value = _static(node.value, env)
        if value is not None:
            env[target.id] = value
    return env


def _is_import_module(func: ast.expr) -> bool:
    """``importlib.import_module`` or the bare ``import_module`` a from-import binds."""
    if isinstance(func, ast.Attribute):
        return func.attr == "import_module"
    return isinstance(func, ast.Name) and func.id == "import_module"


def _static(node: ast.expr, env: dict[str, str]) -> str | None:
    """The module an argument names, where it names one without running anything.

    ``None`` for an argument whose value this file cannot know: an attribute of a loop
    variable, or an f-string with a placeholder ``env`` does not carry.  ``env`` is seeded
    with the file's own ``__name__`` by :func:`consulted`, which is the PACKAGE's name at the
    facade and the LEAF's at a module of it -- resolving that one spelling the same way in
    both files would read ``f"{__name__}._x"`` as a module of the package when the file
    saying it is a module of the package.
    """
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return env.get(node.id)
    if not isinstance(node, ast.JoinedStr):
        return None
    out: list[str] = []
    for part in node.values:
        if isinstance(part, ast.Constant) and isinstance(part.value, str):
            out.append(part.value)
        elif isinstance(part, ast.FormattedValue) and isinstance(part.value, ast.Name):
            if part.value.id not in env:
                return None
            out.append(env[part.value.id])
        else:
            return None
    return "".join(out)


def imports(module: str) -> tuple[str, ModuleType | None, str]:
    """``module`` imported live: the verdict, the module, and the reason where there is one.

    ``ABSENT`` is kept apart from ``RAISES`` on the name the import system could not find,
    which is the same reading the chain's own shim arms make: a ``ModuleNotFoundError`` is
    raised BOTH when the layer is missing and when something the layer imports is missing,
    and only the first is the absence a shim may stand in for.
    """
    try:
        return ("IMPORTS", importlib.import_module(module), "")
    except ModuleNotFoundError as absent:
        if absent.name == module:
            return ("ABSENT", None, f"no module named {module}")
        return ("RAISES", None, f"ModuleNotFoundError: {absent}")
    except Exception as raised:  # noqa: BLE001 -- the verdict is the error, whatever it is
        return ("RAISES", None, f"{type(raised).__name__}: {raised}")


def binders(
    layers: list[tuple[str, ModuleType]], words: list[str]
) -> tuple[dict[str, list[str]], list[str]]:
    """Which consulted layers bind each of ``words``, and which words no layer binds.

    One reading per word and no precedence anywhere: the value is the LIST of layers that
    bind it, so "binds" and "binds alone" both fall out and neither needs the consult order
    this file cannot recover.  A word no layer binds is reported too -- it is served by the
    generated routing table instead, which the facade reads BEFORE the chain and which
    ``_PUBLISHER_ROUTED`` names as disagreeing with the chain by design.
    """
    offered: dict[str, list[str]] = {}
    unbound: list[str] = []
    for word in words:
        where = [module for module, held in layers if getattr(held, word, MISS) is not MISS]
        if where:
            offered[word] = where
        else:
            unbound.append(word)
    return offered, unbound


def refused(words: list[str]) -> list[str]:
    """Every word of ``words`` the CHAIN refuses, asked of the chain and not re-implemented.

    ``adcp.types._searched`` is the one function that walks the layers in order.  ``getattr``
    on the package would not do: it reads the generated routing table first, so it answers
    for a word the chain cannot reach and this reading would come back empty.  A word here is
    not thereby broken -- the table is its route -- which is why the public-surface reading
    above is taken separately and through ``getattr``.
    """
    facade = importlib.import_module(PACKAGE)
    searched = getattr(facade, "_searched", None)
    if searched is None:
        raise SystemExit(
            f"{PACKAGE} carries no _searched, so the chain cannot be asked anything; this "
            "instrument measures the chain and not the table"
        )
    out: list[str] = []
    for word in words:
        try:
            searched(word)
        except AttributeError:
            out.append(word)
    return out


def surface(module: str) -> tuple[int, list[str]]:
    """``module.__all__``'s length, and every word of it that RAISES on ``getattr``.

    Named and not totalled, for CLAUDE.md's measured reason: a sum cannot see a word that
    left the surface while another arrived, and the one defect this grades is a live
    ``__all__`` advertising a word that is not there.
    """
    held = importlib.import_module(module)
    advertised = list(getattr(held, "__all__", ()))
    broken: list[str] = []
    for word in advertised:
        try:
            getattr(held, word)
        except Exception:  # noqa: BLE001 -- any raise is the defect, not only AttributeError
            broken.append(word)
    return len(advertised), broken


def _main() -> int:
    ap = argparse.ArgumentParser(prog="lookup_chain", description=__doc__)
    ap.add_argument(
        "--words",
        type=int,
        default=0,
        help="attribute only the first N advertised words (0 = every one of them)",
    )
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    ns = ap.parse_args()

    print("=== CONSULTED, the chain's own declaration and the AST against it")
    found: dict[str, list[str]] = {}
    dynamic: dict[str, list[str]] = {}
    for relative in CHAIN:
        path = REPO / relative
        if not path.is_file():
            print(f"  {relative}  (not in this tree)")
            continue
        found[str(relative)], dynamic[str(relative)] = consulted(path)
        print(
            f"  {relative}  {len(found[str(relative)])} resolved by the AST, "
            f"{len(dynamic[str(relative)])} dynamic"
        )

    declaration = declared()
    print(f"  _lookup.consulted()  {len(declaration)} declared")
    named: list[str] = [module for module in declaration if module not in NOT_A_LAYER]
    undeclared: list[str] = []
    for where in found.values():
        for module in where:
            if module in named or module in NOT_A_LAYER:
                continue
            named.append(module)
            if declaration:
                undeclared.append(module)
    for module in undeclared:
        print(
            f"\n  A FINDING: the chain imports {module} and consulted() does not name it. "
            "A consult nothing derives is the shape _restored had."
        )

    print("\n=== IMPORTS, live")
    layers: list[tuple[str, ModuleType]] = []
    verdicts: dict[str, dict[str, str]] = {}
    for module in named:
        verdict, held, why = imports(module)
        verdicts[module] = {"verdict": verdict, "why": why}
        print(f"  {verdict:8} {module}{('  -- ' + why) if why else ''}")
        if held is not None:
            layers.append((module, held))

    print("\n=== THE PUBLIC SURFACE")
    published: dict[str, dict[str, object]] = {}
    for module in ("adcp", PACKAGE):
        count, broken = surface(module)
        published[module] = {"advertises": count, "raises": broken}
        print(f"  {module + '.__all__':24} {count:6,d} names, {len(broken)} raise")
        for word in broken[:10]:
            print(f"      RAISES {word}")

    advertised = list(getattr(importlib.import_module(PACKAGE), "__all__", ()))
    if ns.words:
        advertised = advertised[: ns.words]
    print(f"\n=== BINDS, and BINDS ALONE, over {len(advertised):,d} advertised words")
    offered, unbound = binders(layers, advertised)
    counted = {
        module: (
            sum(1 for where in offered.values() if module in where),
            sum(1 for where in offered.values() if where == [module]),
        )
        for module, _ in layers
    }
    print(f"  {'binds':>6} {'alone':>6}  module")
    for module, (binds, alone) in sorted(counted.items(), key=lambda row: -row[1][0]):
        note = "  <- BINDS NOTHING: no word of the surface needs this consult" if not binds else ""
        print(f"  {binds:6,d} {alone:6,d}  {module}{note}")
    chain_refuses = refused(advertised)
    print(f"\n  {len(unbound):6,d} advertised words no consulted layer binds at all")
    print(f"  {len(chain_refuses):6,d} advertised words the CHAIN refuses (the table serves them)")
    for module, verdict in verdicts.items():
        if verdict["verdict"] == "ABSENT":
            print(f"\n  A CONSULT OF A MODULE THAT IS NOT THERE: {module} -- {verdict['why']}")

    ns.out.mkdir(parents=True, exist_ok=True)
    report = ns.out / "chain.json"
    report.write_text(
        json.dumps(
            {
                "consulted": found,
                "dynamic": dynamic,
                "verdicts": verdicts,
                "declared": list(declaration),
                "imported_but_not_declared": undeclared,
                "published": published,
                "words_attributed": len(advertised),
                "binds": {module: count[0] for module, count in counted.items()},
                "binds_alone": {module: count[1] for module, count in counted.items()},
                "bound_by_no_consulted_layer": unbound,
                "refused_by_the_chain": chain_refuses,
                "layers_per_word": offered,
            },
            indent=1,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    print(f"\nwritten: {report.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
