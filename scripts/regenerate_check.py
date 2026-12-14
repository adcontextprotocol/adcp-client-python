"""The gate `make regenerate` runs after rebuilding the naming layer.

    PYTHONPATH=.:src python scripts/regenerate_check.py

**A COUNT IS NOT THE GATE.** `survey/adapter_surface.py`'s `BOUND` total is a sum, so a row
that stops binding while another starts leaves it unchanged. Measured 2026-11-23: a
re-emission held `BOUND` at 8,203 before and after and shipped a public word that raised
`AttributeError`. Measured again 2026-12-13, from the other direction: 31 `AuthorizedAgents<N>`
words left `adcp.types.__all__` while their target classes existed throughout, and nothing
reported it because the words were ABSENT rather than raising.

So this asks the surface three questions a count cannot answer:

1. does every module of the emitted tree import?
2. does any word a live `__all__` advertises raise when it is resolved?
3. does the regenerated `__all__` still advertise every word the committed one did?

All three are cheap, all three are facts about the package as built, and any of them
failing means the rebuild is incomplete rather than merely different.

**THE THIRD WAS ADDED BECAUSE THE FIRST TWO SHARE A BLIND SPOT**, measured 2026-12-14. A
regeneration moved 38 verdicts of the 10.2.1 join out of `BOUND`, 16 of them words the
facade advertises, and this script answered "4,990 names, 0 raise" -- correctly, because
every word it asked about was one `__all__` still held. Nothing here looked at the words
that had STOPPED being advertised, which is the shape of the `AuthorizedAgents<N>` loss
above. That run turned out to have dropped none, and the check that establishes it has to
exist whether or not any given run is clean.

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


def departed(module_path: str) -> tuple[list[str], int, int]:
    """Words the committed facade advertises that the regenerated one does not.

    **THE THIRD QUESTION, AND THE ONE THE OTHER TWO CANNOT ASK.** Both checks below
    range over the words `__all__` advertises NOW, so neither can see a word that left
    it: the name is simply absent, nothing resolves it, and nothing raises. That is how
    31 ``AuthorizedAgents<N>`` words left the surface with their target classes intact
    and no count moved -- the measurement in this file's header.

    Asked of git rather than of a recorded number, so it needs no artifact to go stale:
    the comparison is the regenerated file against the one the last commit holds. A
    word in both is fine, a word only in the new one is a gain, and a word only in the
    committed one is the finding.

    Returns ``([], 0, 0)`` when the committed file cannot be read -- a fresh checkout
    or a detached state is not a failure, and saying so beats guessing.
    """
    import re
    import subprocess

    def advertised(text: str) -> set[str]:
        found = re.search(r"^__all__\s*=\s*\[(.*?)^\]", text, re.S | re.M)
        return set(re.findall(r'"([^"]+)"', found.group(1))) if found else set()

    try:
        committed = subprocess.run(
            ["git", "show", f"HEAD:{module_path}"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return [], 0, 0
    with open(module_path) as fh:
        regenerated = advertised(fh.read())
    was = advertised(committed)
    return sorted(was - regenerated), len(was), len(regenerated)


def main() -> int:
    import adcp
    import adcp.types as types

    failed = False

    gone, before, after = departed("src/adcp/types/__init__.py")
    if before:
        print(f"adcp.types.__all__: {before} committed, {after} regenerated, {len(gone)} left")
        for word in gone[:10]:
            print(f"   !! {word}: advertised by the last commit and not by this run")
        failed |= bool(gone)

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
