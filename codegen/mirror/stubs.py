"""THE MIRROR'S ``.pyi`` STUBS, DERIVED -- the half of the mirror that had no producer.

**WHY THIS MODULE EXISTS, MEASURED.**  ``codegen.mirror.beside()`` emits exactly ONE file,
``domains/__init__.py``, and :mod:`codegen.mirror` states why that one is copied verbatim
rather than templated: *"there is no list in it and there is nothing in it to template"*.
That is true of the finder and false of the stubs beside it.  The 110 ``.pyi`` files landed
at ``80b76ae93`` with **no producer anywhere in the repository** -- not under ``codegen/``,
not under ``survey/``, not in the Makefile -- so the sentence the mirror's own header makes
about staleness (*"IT IS STILL EMITTED, which is the half that matters"*) covers the finder
and never covered them.

**WHAT THAT COST, on 2026-11-26.**  The cause-A landing distributed the async-response
arms and removed 17 public words.  Eleven of them were advertised by
``domains/core/async_response_data.pyi``, which nothing regenerated:

* ``tests_emit/test_the_domain_surface.py``'s
  ``test_every_name_a_stub_advertises_is_a_name_the_runtime_binds`` went from ``passed`` to
  ``failed`` -- the one unpredicted regression of
  ``docs/plan/the-two-hundred-and-forty-four-measured.md`` §4(b);
* ``mypy src/adcp/types/domains/core/async_response_data.pyi`` reported 11
  ``attr-defined`` at the stub's line 16.

Two gates caught it and the landing shipped past both, because **neither gate had an
artifact to re-derive.**  A clause that reddens on drift is not a producer; this module is
the producer, and ``--check`` is what a gate calls.

**THE DERIVATION IS THE CLAUSE'S OWN, NOT A SECOND READING OF IT.**  The clause asserts two
directions over each stub -- nothing advertised may be absent from the runtime module (too
wide), nothing the module offers as its own may be absent from the stub (too narrow) -- and
:func:`advertises` computes the same ``present`` and ``surface`` sets from the same
``vars(module)``, so the text this module writes satisfies the clause by construction
rather than by agreement.  The star line carries ``__all__`` where the module defines one
and carries NOTHING to the checker where it does not, which is why the explicit list is
``surface - __all__`` and not ``surface``.

**WHAT IS DERIVED AND WHAT IS STILL THE SHIPPED SET.**  The CONTENT of every stub is
derived here.  The MEMBERSHIP -- which modules get a stub at all -- is read off the files
that exist (:func:`population`), because the rule that chose them was *"the modules the
shipped package imports"* and that population belongs to ``survey/machinery_demand`` and
``survey/import_demand``, which range over upstream's kept machinery rather than over the
emitted tree.  So this module repairs a stale stub and cannot notice a MISSING one; a
mirror module the machinery newly imports still surfaces as ``mypy``'s
``import-not-found``, which is the 111-error shape ``80b76ae93`` was about.  Stated as a
limit rather than left to be rediscovered.

**WHERE THIS WRITER STANDS TO THE RESOLUTION** (``docs/plan/architecture.md`` §10a).
Every stub here describes a DOMAIN mirror -- ``adcp.types.domains.<domain>.<document>``
-- and the domain namespaces are deliberately NOT in
``survey/identifier-resolution.tsv``: the emitted tree is a function of the bundle, and
the resolution may not touch it, which is the boundary that keeps the byte-compare gate
honest.  So this writer renders from the private module and owes the table exactly one
thing, the ORDER: it runs after ``python -m survey resolution --write`` in the
regeneration, and :func:`run` refuses a tree whose committed table carries another
emission's digest -- a stale table means the resolution step was skipped, and writing
anything past it would ship a pipeline whose decisions describe a tree nobody has.
"""

from __future__ import annotations

import argparse
import importlib
import json
import pathlib
from dataclasses import dataclass
from types import ModuleType

#: The repository root, reached from this file and never from the working directory.
REPO = pathlib.Path(__file__).resolve().parents[2]

#: Where the stubs sit, beside the mirror they describe.
STUBS = REPO / "src" / "adcp" / "types" / "domains"

#: Where a run leaves its evidence.  A figure with no artifact is not a measurement.
ARTIFACTS = REPO / "test-results" / "mirror-stubs"

#: The mirror's dotted prefix and the private tree it substitutes to -- the SAME one prefix
#: swap ``adcp/types/domains/__init__.py`` performs, not a second spelling of it.
MIRROR_PREFIX = "adcp.types.domains."
PRIVATE_PREFIX = "adcp.types._schemas."

#: The header every stub carries, verbatim.  It is PROSE and not a list, so it is a
#: constant here; the clause that reads these files skips comment lines precisely because
#: this text contains the phrase "reported as missing" and ``" as "`` matched it.
HEADER = """\
# STUB ONLY -- the runtime object is bound by the finder in
# `adcp/types/domains/__init__.py`, which this file does not touch and cannot.
#
# THE STAR LINE IS UNCONDITIONAL AND THE EXPLICIT LINES ARE WHAT IT MISSES.
# `import *` honours `__all__` where the module defines one and takes every public name
# where it does not -- so the star line always belongs, and gating it on `__all__` being
# non-empty dropped every RE-EXPORTED name from the modules that define none, taking the
# shipped count from 316 back up to 409 (ContextObject, Error, PropertyIdentifierTypes).
# The explicit names are the public names the counterpart DECLARES that `__all__` omits
# -- AccountReference1, AdcpVersionEnvelope, McpWebhookPayload, RequestSigning, Assets --
# all of which exist at runtime and which a star-only stub reported as missing.
#
# `tests_emit/test_the_domain_surface.py` re-derives this in BOTH directions every run:
# a stub that drifts from what `sys.modules` binds goes RED, not silent.
"""


def population() -> list[str]:
    """Every dotted mirror name a ``.pyi`` under the mirror claims to describe.

    The same walk ``tests_emit/test_the_domain_surface.py::_stub_modules`` performs, and
    for its reason: **a package stub is a claim of the same kind as a module stub**, since
    the mirror binds ``adcp.types.domains.core`` to ``adcp.types._schemas.core`` exactly as
    it binds a module.  ``domains/__init__.py`` itself is real Python -- the finder -- and
    is not a stub.
    """
    out: list[str] = []
    for path in sorted(STUBS.rglob("*.pyi")):
        parts = path.relative_to(STUBS).with_suffix("").parts
        if parts[-1] == "__init__":
            parts = parts[:-1]
            if not parts:
                continue
        out.append(MIRROR_PREFIX + ".".join(parts))
    return out


def stub_path(rest: str) -> pathlib.Path:
    """A package's stub is its ``__init__.pyi``; a module's is ``<name>.pyi``."""
    where = STUBS / pathlib.Path(*rest.split("."))
    return where / "__init__.pyi" if where.is_dir() else where.with_suffix(".pyi")


def advertises(private: str) -> tuple[list[str], list[str]]:
    """``(explicit, owed_but_unbound)`` for the private module ``private``.

    **TWO SETS, BECAUSE THE TWO DIRECTIONS ASK DIFFERENT QUESTIONS.**  ``present`` is what
    the runtime binds -- the only thing deciding whether an import RAISES.  ``surface`` is
    what the module offers as its own: its ``__all__`` plus the names it DECLARES, which
    deliberately excludes the top-level imports every generated module carries (``Any``,
    ``BaseModel``) because those belong to nobody's surface.  Module objects are in
    neither: a submodule is reached by importing it, its own stub covers it, and counting
    it made both directions depend on what ran first.

    The explicit list is ``surface - __all__``: the star line already carries ``__all__``
    to the checker, and carries nothing where the module defines none.

    ``owed_but_unbound`` is a name in ``__all__`` that the module does not bind.  It is
    returned rather than written, because writing it would type-check an import that
    raises -- and it is **the module's defect, not the stub's**, so this function reports
    it and refuses to launder it.
    """
    held = importlib.import_module(private)
    declared = set(getattr(held, "__all__", ()) or ())
    present = {
        name
        for name, value in vars(held).items()
        if not name.startswith("_") and not isinstance(value, ModuleType)
    }
    surface = declared | {
        name
        for name, value in vars(held).items()
        if not name.startswith("_")
        and not isinstance(value, ModuleType)
        and getattr(value, "__module__", private) == private
    }
    return sorted(surface - declared), sorted(declared - present)


def text(dotted: str) -> tuple[str, list[str]]:
    """The stub text for one mirror name, and any name its module owes but does not bind."""
    rest = dotted[len(MIRROR_PREFIX) :]
    private = PRIVATE_PREFIX + rest
    explicit, unbound = advertises(private)
    lines = [HEADER, f"from {private} import *\n"]
    if explicit:
        lines.append(f"from {private} import (\n")
        lines += [f"    {name} as {name},\n" for name in explicit]
        lines.append(")\n")
    return "".join(lines), unbound


@dataclass(frozen=True)
class Report:
    """What one run moved, as a value rather than a dict of ``object``.

    ``changed`` is keyed by the stub's repo-relative path, and each entry carries BOTH
    directions -- what the stub no longer advertises and what it newly does. The first run
    of this module found the live stub stale in both at once, and the clause that grades it
    asserts the too-wide direction FIRST, so its report named 11 names and never reached
    the 34 the too-narrow direction owed. A single count would have said "1 file".
    """

    mode: str
    stubs: int
    changed: dict[str, dict[str, list[str]]]
    unbound: dict[str, list[str]]

    @property
    def identical(self) -> int:
        return self.stubs - len(self.changed)

    def as_json(self) -> dict[str, object]:
        return {
            "mode": self.mode,
            "stubs": self.stubs,
            "identical": self.identical,
            "changed": self.changed,
            "owed but not bound": self.unbound,
        }


def _refuse_a_stale_resolution() -> None:
    """Refuse to render when the committed resolution table is not this tree's.

    The module docstring says why: the stubs are the LAST renderer in the regeneration
    order, so a digest mismatch here means ``python -m survey resolution --write`` never
    ran after the emission moved -- the one ordering fault a per-stub derivation cannot
    see, because stub content is a function of the private module alone.  The parse and
    the digest are ``survey.resolution``'s own, so this gate and the CI gate
    (``tests/test_identifier_resolution_is_total.py``) read one artifact one way.
    """
    from survey import resolution

    if not resolution.TABLE.exists():
        raise ValueError(
            f"{resolution.TABLE} does not exist -- the resolution step has not run, and "
            "the stubs are the renderer AFTER it in the order. Run `python -m survey "
            "resolution --write` first (docs/plan/architecture.md §10a)"
        )
    recorded = resolution.parse(resolution.TABLE.read_text()).meta.get("emitted-tree-digest", "")
    current = f"sha256:{resolution.tree_digest()}"
    if recorded != current:
        raise ValueError(
            f"survey/identifier-resolution.tsv was decided against "
            f"{recorded or '(no digest recorded)'} and the committed tree is {current} -- "
            "the emission moved without a re-resolution, so the pipeline is out of order. "
            "Run `python -m survey resolution --write`, then the renderers, then this one"
        )


def run(*, check: bool) -> Report:
    """Write (or, under ``check``, only compare) every stub, and report what moved.

    ``check`` is what a gate calls: it reports the drift and writes nothing, so a stale
    stub is a non-zero exit in the same change that moved an emitted name rather than a
    red clause three runs later.
    """
    _refuse_a_stale_resolution()
    stubs = population()
    changed: dict[str, dict[str, list[str]]] = {}
    unbound: dict[str, list[str]] = {}
    for dotted in sorted(stubs):
        rest = dotted[len(MIRROR_PREFIX) :]
        path = stub_path(rest)
        fresh, owed = text(dotted)
        if owed:
            unbound[dotted] = owed
        was = path.read_text() if path.exists() else ""
        if was != fresh:
            before = {ln for ln in was.splitlines() if " as " in ln}
            after = {ln for ln in fresh.splitlines() if " as " in ln}
            changed[str(path.relative_to(REPO))] = {
                "no longer advertised": sorted(
                    ln.strip().split(" as ")[-1].rstrip(",") for ln in before - after
                ),
                "newly advertised": sorted(
                    ln.strip().split(" as ")[-1].rstrip(",") for ln in after - before
                ),
            }
            if not check:
                path.write_text(fresh)
    report = Report(
        mode="check" if check else "write",
        stubs=len(stubs),
        changed=changed,
        unbound=unbound,
    )
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    (ARTIFACTS / "report.json").write_text(
        json.dumps(report.as_json(), indent=2, sort_keys=True) + "\n"
    )
    (ARTIFACTS / "changed.txt").write_text(
        "".join(
            f"{path}\n"
            + "".join(f"  - {name}\n" for name in moved["no longer advertised"])
            + "".join(f"  + {name}\n" for name in moved["newly advertised"])
            for path, moved in sorted(changed.items())
        )
        or "no stub drifted from what sys.modules binds\n"
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="report drift and write nothing; non-zero exit when a stub is stale",
    )
    args = parser.parse_args(argv)
    report = run(check=args.check)
    print(f"{report.stubs} stubs, {report.identical} identical, {len(report.changed)} drifted")
    for path, moved in sorted(report.changed.items()):
        print(f"  {path}")
        for name in moved["no longer advertised"]:
            print(f"    - {name}")
        for name in moved["newly advertised"]:
            print(f"    + {name}")
    if report.unbound:
        print(f"  __all__ names the module does not bind: {report.unbound}")
    print(f"artifacts: {ARTIFACTS.relative_to(REPO)}")
    return 1 if args.check and report.changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
