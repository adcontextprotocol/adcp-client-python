"""The gate `make regenerate` runs after rebuilding the naming layer.

    PYTHONPATH=.:src python scripts/regenerate_check.py

**A COUNT IS NOT THE GATE.** `survey/adapter_surface.py`'s `BOUND` total is a sum, so a row
that stops binding while another starts leaves it unchanged. Measured 2026-11-23: a
re-emission held `BOUND` at 8,203 before and after and shipped a public word that raised
`AttributeError`. Measured again 2026-12-13, from the other direction: 31 `AuthorizedAgents<N>`
words left `adcp.types.__all__` while their target classes existed throughout, and nothing
reported it because the words were ABSENT rather than raising.

So this asks the surface two questions a count cannot answer:

1. does every module of the emitted tree import?
2. does any word a live `__all__` advertises raise when it is resolved?

Both are cheap, both are facts about the package as built, and either failing means the
rebuild is incomplete rather than merely different.

Exits non-zero on a failure and names what failed, so `make regenerate` stops before running
three suites over a surface that cannot answer for itself.
"""

from __future__ import annotations

import importlib
import pkgutil


def unimportable() -> list[tuple[str, str]]:
    """Every module of `adcp.types` that fails to import, with the exception's name.

    Walked rather than taken from a list: a module the emission adds joins this check by
    existing, which is the property a hand-maintained list cannot have.
    """
    import adcp.types as types

    out: list[tuple[str, str]] = []
    for found in pkgutil.walk_packages(types.__path__, prefix=f"{types.__name__}."):
        try:
            importlib.import_module(found.name)
        except Exception as refused:  # noqa: BLE001 -- any failure is the finding
            out.append((found.name, type(refused).__name__))
    return out


def raising(namespace: object, advertised: list[str]) -> list[tuple[str, str]]:
    """Every word of `advertised` that raises when resolved on `namespace`."""
    out: list[tuple[str, str]] = []
    for word in advertised:
        try:
            getattr(namespace, word)
        except Exception as refused:  # noqa: BLE001
            out.append((word, type(refused).__name__))
    return out


def main() -> int:
    import adcp
    import adcp.types as types

    failed = False

    broken = unimportable()
    total = sum(1 for _ in pkgutil.walk_packages(types.__path__, prefix="adcp.types."))
    print(f"modules: {len(broken)} of {total} fail to import")
    for name, kind in broken[:10]:
        print(f"   !! {name}: {kind}")
    failed |= bool(broken)

    for label, namespace in (("adcp.types", types), ("adcp", adcp)):
        words = list(getattr(namespace, "__all__", []))
        bad = raising(namespace, words)
        print(f"{label}.__all__: {len(words)} names, {len(bad)} raise")
        for word, kind in bad[:10]:
            print(f"   !! {word}: {kind}")
        failed |= bool(bad)

    if failed:
        print("\nthe rebuild is INCOMPLETE: a surface that cannot answer for itself")
        return 1
    print("\nthe surface answers for every word it advertises")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
