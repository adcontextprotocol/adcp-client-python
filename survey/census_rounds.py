"""How many ROUNDS §4's domain-collision repetition takes, printed as it goes.

``adcp-client-python-lfir``.  ``emit._the_domains_exports`` holds its trail in a local and
reports it only in the :class:`BuildFailure` it raises at :data:`emit._CENSUS_ROUNDS`, so a
census that SETTLES answers with no round count at all -- and "it settled in 2" and "it
settled in 9" are different facts about the same green run.

This counts the rounds by counting the calls ``_the_domains_exports`` makes to
``emit.emit``, which is the loop's own body and one call per round, and prints a line per
round so a long run says where it is rather than printing nothing for an hour.

**IT IS A PERTURBATION AND THE STORE IS SWITCHED OFF FOR IT** (``store.perturbed``).
``emit.emit`` is replaced on the module object, which moves no byte of source and therefore
moves no content address -- the one hazard ``codegen/store.py`` names in so many words.
The delegate changes nothing about the answer, so the count is the real loop's.

    PYTHONPATH=.:src ./.venv/bin/python survey/census_rounds.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from codegen import bundle, emit, patch, store

#: ``crossable()`` and not the whole ``BUILD``: this instrument materialises a SECOND
#: bundle (3.2) rather than building the SDK, and a whole-file replacement is computed from
#: one published text, so ``patch._authored_against`` refuses it against any other by
#: digest. Asking for everything raised at import, which made the instrument unimportable
#: and the question unanswerable (``tests/test_every_instrument_imports.py``). The refusal
#: is right; what was wrong is asking it for sets that cannot apply.
BUNDLE = patch.for_build(Path("schemas/cache/3.2"), patch.crossable())


def main() -> int:
    domains = frozenset(emit.domain(d) for d in bundle.portable(BUNDLE))
    print(f"{len(domains)} domain(s), {len(bundle.portable(BUNDLE))} portable documents")
    real = emit.emit
    rounds = 0
    started = time.monotonic()

    def counted(*args: object, **kwargs: object) -> object:
        nonlocal rounds
        rounds += 1
        at = time.monotonic()
        print(f"  round {rounds} starting at {at - started:7.1f} s", flush=True)
        out = real(*args, **kwargs)
        print(
            f"  round {rounds} done     at {time.monotonic() - started:7.1f} s "
            f"({time.monotonic() - at:.1f} s)",
            flush=True,
        )
        return out

    emit.emit = counted  # type: ignore[assignment]
    try:
        with store.perturbed():
            emit._the_domains_exports(BUNDLE, domains)
    except Exception as failure:  # noqa: BLE001 -- the BuildFailure carries the trail
        print(f"\nDID NOT SETTLE after {rounds} round(s):\n{failure}", flush=True)
        return 1
    finally:
        emit.emit = real  # type: ignore[assignment]
    print(
        f"\nSETTLED in {rounds} round(s) in {time.monotonic() - started:.1f} s",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
