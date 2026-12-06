"""Guards for the lazy type surface.

``adcp`` and ``adcp.types`` are lazy (PEP 562 ``__getattr__``):

- ``import adcp`` does not build the generated Pydantic schema graph or import
  the client / server / a2a stack.
- ``import adcp.types`` does not build the schema graph either; the graph is
  realized on first access to a type symbol.
- ``from adcp import ADCPError`` (a non-schema symbol) stays light; importing
  a schema symbol (``Product``) triggers the build.
- The curated partial modules (``adcp.types.media_buy`` etc.) are lazy facades
  over ``adcp.types`` that never touch the internal generated layer.

These tests run import-cost assertions in fresh subprocesses so a prior import
elsewhere in the suite can't mask a regression.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

SRC_TYPES = Path(__file__).parent.parent / "src" / "adcp" / "types"
# Upstream's own module paths, served from our surface by `survey/adapter_surface.py`.
# The set is derived from what upstream's kept machinery imports at module scope, and
# upstream carries no `adcp.types.seller` -- the word named no module to serve.  `buyer`
# went the same way (u1vy's confinement, 2026-12-01): it was upstream's hand-written
# curated partial surface, every name a cross-domain second spelling, so the writer
# retired it rather than keep a module at a domain-shaped path -- its words are served at
# the reserved compat roots, `adcp.types` and `adcp.types.aliases`, which
# `test_partial_module_names_all_resolve_via_adcp_types` grades directly.
PARTIAL_MODULES = ("media_buy", "creative", "signals", "protocol")


def _run(code: str) -> str:
    """Run ``code`` in a fresh interpreter; return stdout (asserts exit 0)."""
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"subprocess failed:\n{result.stderr}"
    return result.stdout.strip()


# --------------------------------------------------------------------------- #
# Laziness (fresh-interpreter import cost)
# --------------------------------------------------------------------------- #


def test_import_adcp_does_not_build_schema_graph() -> None:
    """``import adcp`` must not import the generated schema graph or a2a stack."""
    out = _run(
        "import sys, adcp;"
        "heavy = [m for m in ('adcp.types._eager','adcp.types._generated',"
        "'adcp.client','adcp.testing','adcp.server','adcp.decisioning') if m in sys.modules];"
        "a2a = [m for m in sys.modules if m.startswith('a2a')];"
        "print(repr(heavy)); print(len(a2a))"
    )
    heavy, a2a_count = out.splitlines()
    assert heavy == "[]", f"import adcp eagerly loaded heavy modules: {heavy}"
    assert a2a_count == "0", "import adcp eagerly loaded the a2a stack"


def test_import_adcp_does_not_load_importlib_metadata() -> None:
    """``import adcp`` must defer ``importlib.metadata`` (the version lookup).

    ``importlib.metadata`` pulls in a sizable stdlib subtree (~15ms); the
    version is resolved lazily on first ``adcp.__version__`` access instead.
    """
    out = _run("import sys, adcp; print('importlib.metadata' in sys.modules)")
    assert out == "False", "import adcp eagerly imported importlib.metadata"


def test_version_resolves_lazily() -> None:
    """``adcp.__version__`` resolves on demand and only then loads the metadata API."""
    out = _run(
        "import sys, adcp;"
        "before = 'importlib.metadata' in sys.modules;"
        "v = adcp.__version__;"
        "print(before); print(isinstance(v, str) and len(v) > 0);"
        "print('importlib.metadata' in sys.modules)"
    )
    before, is_str, after = out.splitlines()
    assert before == "False", "metadata loaded before __version__ was accessed"
    assert is_str == "True", "__version__ should be a non-empty string"
    assert after == "True", "accessing __version__ should resolve via importlib.metadata"


def test_version_not_clobbered_by_version_submodule() -> None:
    """``adcp.__version__`` stays a string even after importing ``adcp._version``.

    Guards against the version cache being named ``_version`` (which collides
    with the ``adcp._version`` submodule and would make ``__version__`` resolve
    to the module object).
    """
    out = _run(
        "import adcp, adcp._version;"  # importing the submodule sets adcp._version
        "v = adcp.__version__;"
        "print(type(v).__name__); print(v)"
    )
    type_name, value = out.splitlines()
    assert type_name == "str", f"adcp.__version__ resolved to {type_name}, not str"
    assert value and value != "MISSING"


# Modules that cross-import other ``adcp`` modules and are realistically
# imported on their own (before ``adcp`` or each other). The eager ``import
# adcp`` used to mask import-order cycles by loading everything in a fixed
# order; under the lazy facade each must import standalone. Guards the
# webhooks <-> webhook_sender cycle (and any sibling) from regressing.
_STANDALONE_FIRST_IMPORT = [
    "adcp.webhook_sender",
    "adcp.webhooks",
    "adcp.webhook_supervisor",
    "adcp.webhook_supervisor_pg",
    "adcp.webhook_receiver",
    "adcp.simple",
    "adcp.feed_mirror",
    "adcp.client",
    "adcp.registry",
    "adcp.adagents",
    "adcp.server",
]


@pytest.mark.parametrize("module", _STANDALONE_FIRST_IMPORT)
def test_submodule_imports_standalone(module: str) -> None:
    """Each cross-importing submodule must import first in a fresh interpreter.

    A circular import only manifests when the module is imported *before* the
    module it cycles with, so each runs in its own subprocess.
    """
    result = subprocess.run(
        [sys.executable, "-c", f"import {module}"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"`import {module}` failed standalone:\n{result.stderr}"


def test_import_adcp_types_does_not_build_schema_graph() -> None:
    """``import adcp.types`` must not realize the eager graph."""
    out = _run(
        "import sys, adcp.types;"
        "print('adcp.types._eager' in sys.modules);"
        "print('adcp.types._generated' in sys.modules)"
    )
    eager, generated = out.splitlines()
    assert eager == "False" and generated == "False", out


def test_non_schema_symbol_stays_light() -> None:
    """``from adcp import ADCPError`` must not build the schema graph."""
    out = _run(
        "import sys; from adcp import ADCPError;"
        "print('adcp.types._generated' in sys.modules);"
        "print('adcp.client' in sys.modules)"
    )
    assert out.splitlines() == ["False", "False"], out


def test_schema_symbol_triggers_build() -> None:
    """Accessing a schema symbol realizes the graph — 'asking for schema symbols'.

    **The module a first access walks through is the EMITTED one.**
    ``adcp.types._generated`` was the flat internal namespace the previous
    layering routed every symbol through (``CLAUDE.md``'s import-architecture
    diagram, ``domains/`` → ``_generated`` → ``aliases`` → ``_eager``). The
    rebuild emits the tree at ``adcp.types._schemas/<domain>/<schema>.py``,
    where every class is DEFINED, and the facade resolves a name to its own
    module -- so what proves the graph was realized is the schema module that
    defines ``Product``, not a consolidation layer it no longer passes through.

    Both halves are asserted in one subprocess so the "before" is a fact of
    this interpreter rather than of the suite's import order.
    """
    out = _run(
        "import sys, adcp.types;"
        "module = 'adcp.types._schemas.core.product';"
        "print(module in sys.modules);"
        "from adcp import Product;"
        "print(module in sys.modules)"
    )
    assert out.splitlines() == ["False", "True"], out


# --------------------------------------------------------------------------- #
# Surface equivalence (every advertised name resolves)
# --------------------------------------------------------------------------- #


def test_unknown_attribute_fails_fast_without_building_graph() -> None:
    """A missing/typo'd name raises AttributeError without realizing the graph."""
    out = _run(
        "import sys, adcp.types;"
        "import pytest;"
        "exc=None;\n"
        "try:\n"
        "    adcp.types.NoSuchTypeXYZ\n"
        "except AttributeError as e:\n"
        "    exc=e\n"
        "print(exc is not None);"
        "print('adcp.types._eager' in sys.modules)"
    )
    raised, eager_loaded = out.splitlines()
    assert raised == "True", "expected AttributeError for unknown name"
    assert eager_loaded == "False", "unknown name should not build the eager graph"


def test_star_import_from_adcp_types_resolves_all() -> None:
    """``from adcp.types import *`` resolves every advertised name (no dead entries)."""
    import adcp.types

    ns: dict[str, object] = {}
    exec("from adcp.types import *", ns)  # noqa: S102
    missing = [n for n in adcp.types.__all__ if n not in ns]
    assert not missing, f"star-import did not resolve: {missing}"


#: **WORDS TWO DOCUMENTS DECLARE, where the flat namespace binds one and the domain path
#: reaches the other.  BY NAME, so a NEW divergence reddens.**
#:
#: The owner's ruling of 2026-11-25, asked whether a colliding word may differ between the
#: two: *"Correct as emitted."*  `CLAUDE.md`'s import architecture is why -- a domain path
#: exists precisely for this: *"reach for it when the flat ``adcp.types`` namespace cannot
#: bind the name you need, because several schemas declare it."*  The flat namespace can bind
#: one word once, and making it bind both would be two classes under one word, which is the
#: duplication the rebuild removed.
#:
#: Each row names the two documents, so the pair is re-derivable without this file:
#: **WORDS REACHABLE ONLY AT A DOMAIN PATH, which is the same ruling one step further.**
#:
#: The flat namespace binds NOTHING for these words -- not a different object, no object --
#: and five of the six are collisions the flat surface cannot resolve: `Completed` is
#: declared by THREE document modules (`account.list_account_changes_response`,
#: `creative.get_creative_features_response`, `media_buy.refine_proposals_response`), and
#: `Url`, `Custom` and `ControlMediaBuy` by two each.  A word several documents declare
#: cannot be bound once, so the domain path is the only honest answer and the partial
#: module's `__all__` is right to advertise it.
#:
#: **EACH ROW RECORDS WHETHER THE OBJECT HAS ANY FLAT SPELLING AT ALL**, because that is the
#: question a consumer actually asks, and the answers differ:
DOMAIN_ONLY: dict[tuple[str, str], str] = {
    ("media_buy", "AccountSetup"): (
        "media-buy/acceptance-policy-requirement.json#/oneOf/7, declared by ONE module, so "
        "this is not a collision -- the flat surface reaches the same object as "
        "`AcceptancePolicyRequirement8`, the lengthened spelling an untitled inner node "
        "gets, and never as the short word"
    ),
    ("media_buy", "Completed"): (
        "media-buy/refine-proposals-response.json; `Completed` is declared by THREE document "
        "modules and the object has NO flat spelling at all"
    ),
    ("creative", "Completed"): (
        "creative/get-creative-features-response.json; the same three-way collision, and "
        "this object too has no flat spelling"
    ),
    ("creative", "Url"): (
        "creative/preview-render.json; `Url` is declared by two modules and this object is "
        "reachable flat as `PreviewRender1` and `UrlPreviewRender`"
    ),
    ("media_buy", "Custom"): (
        "media-buy/acceptance-policy-requirement.json; `Custom` is declared by two modules "
        "and this object is reachable flat as `AcceptancePolicyRequirement17`"
    ),
    ("protocol", "ControlMediaBuy"): (
        "protocol/get-adcp-capabilities-response.json; declared by two modules and reachable "
        "flat as `Tasks5`"
    ),
    ("media_buy", "Unchanged"): (
        "media-buy/list-products-response.json#/oneOf/1; `Unchanged` is declared by THREE "
        "document modules -- also `compliance/task-completion-data.json#/anyOf/0` and "
        "`core/async-response-data.json#/anyOf/0` -- and NONE of the three has a flat "
        "spelling, so the word reaches no object at `adcp.types` and the domain path is the "
        "only answer. It joined this set when `patches/9302` distributed the get-products "
        "arms: the response's own `Unchanged` branch arrived and made the word three-way"
    ),
}

COLLIDING: dict[tuple[str, str], str] = {
    ("media_buy", "Metric"): (
        "media-buy/outcome-target.json#/properties/goal/oneOf/0 against "
        "protocol/get-adcp-capabilities-response.json"
        "#/properties/measurement/properties/metrics/items"
    ),
    ("media_buy", "Results"): (
        "media-buy/decline-proposals-response.json#/anyOf/0 against "
        "media-buy/get-media-buy-delivery-response.json#"
    ),
    ("creative", "FormatKind"): (
        "creative/sync-creatives-request.json#/properties/creatives/items/allOf/0 against "
        "core/canonical-format-option.json -- the flat side is an alias and carries no stamp"
    ),
    ("media_buy", "BuyProductsResponse"): (
        "an Annotated alias on the domain side, which reports no schema stamp, against "
        "media-buy/media-buy-commitment-response.json# flat"
    ),
    ("media_buy", "GetProductsSubmittedResponse"): (
        "media-buy/get-products-response.json#/oneOf/4 -- the response union's SUBMITTED "
        "branch, which is what the domain path names -- against "
        "media-buy/get-products-async-response-submitted.json#, the separate document whose "
        "own class is `GetProductsSubmitted` and which the flat word aliases. Two documents, "
        "two subjects, and the flat namespace can bind the word once: the branch is reached "
        "at the domain path and the async-submitted document at `adcp.types`"
    ),
}


#: **PRE-LEAF-SCOPED WORDS, EACH MAPPED TO THE NODE'S CLASS TODAY -- BY NAME, so the mapping
#: outlives the test edits that applied it.**
#:
#: `docs/plan/the-pre-leaf-scoped-imports.md` names these as CLAUDE.md's **MAP IT**: the
#: subject IS emitted, a WORD moved, and restoring the old spelling is not one of the four
#: answers.  What was missing is the thing CLAUDE.md says is always missing -- *"nothing fails
#: when a `target` stops resolving"* -- so each row is graded below against the LIVE objects.
#:
#: Keyed by the old spelling.  The value is ``(module, leaf, pointer, flat spellings)``:
#:
#: * ``module``/``leaf`` -- where the node's class is TODAY.  The leaf-scoped naming drops the
#:   property prefix, so all three are ``Item``-family words at a module path;
#: * ``pointer`` -- the node the OLD word was derived from, which is what makes the row
#:   checkable by hand and is the reading the plan document asks for per name;
#: * ``flat`` -- every ``adcp.types`` word that reaches the same object, possibly none.  A
#:   consumer who had the old spelling needs one of these or the module path.
PRE_LEAF_SCOPED: dict[str, tuple[str, str, str, tuple[str, ...]]] = {
    "SlotsItem": (
        "adcp.types.domains.formats.canonical._base",
        "Item",
        "formats/canonical/_base.json#/properties/slots/items",
        ("CanonicalFormatBaseSlotsItem", "Slot"),
    ),
    "AssetsItemIndividual": (
        "adcp.types.domains.core.format",
        "Individual",
        "core/format.json#/properties/assets/items/oneOf/0",
        ("Individual",),
    ),
    "PackagesItem": (
        "adcp.types.domains.media_buy.create_media_buy_request",
        "Item",
        "media-buy/create-media-buy-request.json#/anyOf/0/properties/packages/items",
        ("ExplicitPackagesWithFixedAllocationPackagesItem",),
    ),
}


@pytest.mark.parametrize("old", sorted(PRE_LEAF_SCOPED))
def test_a_pre_leaf_scoped_word_maps_to_the_class_at_its_own_node(old: str) -> None:
    """The row's target resolves, sits at the pointer the row names, and the old word is gone.

    Three clauses, because three different things rot:

    1. **the target resolves and is a class** -- a row whose module or leaf has moved again
       would otherwise be discovered by the next caller, as an ``ImportError``, which is
       exactly how these three arrived;
    2. **it is at the pointer the row claims** -- the part that stops a counterpart being
       picked by spelling similarity.  `docs/plan/the-pre-leaf-scoped-imports.md` filed
       ``PackagesItem`` as one-to-many onto ``ExplicitPackagesWithFixedAllocation`` and
       ``ExplicitPackagesWithSellerOptimizedAllocation``; those are the REQUEST's branches at
       ``#/anyOf/0`` and ``#/anyOf/1``, and the packages item is one class at one node.  A
       stamp is the only thing that tells the two apart;
    3. **the old spelling is NOT reachable** -- neither at the module nor flat.  CLAUDE.md:
       *"a public word that changes meaning while staying importable is the worst available
       outcome."*  If the word comes back, this row is a decision nobody took.

    The flat spellings are asserted to reach the SAME object where the row names any, and the
    tuple may be empty: a node several documents declare has no flat answer, and
    :data:`DOMAIN_ONLY` above is where that case is recorded.
    """
    import importlib

    import adcp.types

    where, leaf, pointer, flat = PRE_LEAF_SCOPED[old]
    module = importlib.import_module(where)
    target = getattr(module, leaf, None)
    assert isinstance(target, type), (
        f"PRE_LEAF_SCOPED[{old!r}] names {where}.{leaf}, which is {target!r}. The mapping has "
        "stopped resolving, so the next caller of the old word gets an ImportError again."
    )
    stamp = target.__adcp_schema__
    assert f"{stamp.document}{stamp.pointer}" == pointer, (
        f"PRE_LEAF_SCOPED[{old!r}] claims {pointer} and {where}.{leaf} is stamped "
        f"{stamp.document}{stamp.pointer}. The counterpart is at a DIFFERENT node, which is a "
        "name-similarity match and not a mapping."
    )
    assert not hasattr(module, old), (
        f"{where} binds {old!r} again. The leaf-scoped word is {leaf}; a tree that answers to "
        "both has two spellings for one node and no statement of which is meant."
    )
    assert not hasattr(adcp.types, old), f"adcp.types binds the pre-leaf-scoped word {old!r}"
    for word in flat:
        assert getattr(adcp.types, word, None) is target, (
            f"PRE_LEAF_SCOPED[{old!r}] names adcp.types.{word} as a flat spelling of "
            f"{where}.{leaf} and it reaches something else, so a consumer following the row "
            "lands on another class."
        )


def test_partial_module_names_all_resolve_via_adcp_types() -> None:
    """Each partial module's ``__all__`` resolves flat, and a colliding word may DIFFER.

    **THREE OUTCOMES AND NOT TWO, which is the owner's ruling of 2026-11-25.**  This asserted
    that every word of a partial module's ``__all__`` ``is`` the flat word, and that cannot
    hold where two documents declare the word: the flat namespace binds one of them and the
    domain path is how a consumer reaches the other.  So:

    * the word RAISES flat -- the only real defect, and the clause says which;
    * same object -- the ordinary case;
    * a different object, for a pair named in :data:`COLLIDING` with both documents recorded.

    The set may only SHRINK: a pair that has become one object is reported so the row comes
    out, which is what stops it drifting into an allowlist.
    """
    import importlib

    import adcp.types

    raises: list[tuple[str, str]] = []
    diverged: list[tuple[str, str]] = []
    for mod_name in PARTIAL_MODULES:
        module = importlib.import_module(f"adcp.types.{mod_name}")
        assert module.__all__, f"{mod_name} has empty __all__"
        for name in module.__all__:
            try:
                flat = getattr(adcp.types, name)
            except AttributeError:
                raises.append((mod_name, name))
                continue
            if getattr(module, name) is not flat:
                diverged.append((mod_name, name))

    unbound = [pair for pair in raises if pair not in DOMAIN_ONLY]
    assert not unbound, (
        "a partial module advertises a word `adcp.types` does not bind and that is not "
        "recorded in DOMAIN_ONLY. Either several documents declare it -- then add the row "
        "naming them and whether the object has any flat spelling -- or the flat surface is "
        f"missing a binding it could make: {sorted(unbound)}"
    )
    bound_now = [pair for pair in DOMAIN_ONLY if pair not in raises]
    assert not bound_now, (
        "DOMAIN_ONLY records a word the flat namespace now binds, so the row has stopped "
        f"describing the tree and must be deleted -- the set may only shrink: {sorted(bound_now)}"
    )
    unexpected = [pair for pair in diverged if pair not in COLLIDING]
    assert not unexpected, (
        "a word resolves to a DIFFERENT object at its domain path and flat, and is not "
        "recorded in COLLIDING. Either two documents declare it -- then add the row naming "
        f"both -- or one of the two bindings is wrong: {sorted(unexpected)}"
    )
    closed = [pair for pair in COLLIDING if pair not in diverged]
    assert not closed, (
        "COLLIDING records a pair that now resolves to ONE object, so the row has stopped "
        f"describing the tree and must be deleted -- the set may only shrink: {sorted(closed)}"
    )


@pytest.mark.parametrize("mod_name", PARTIAL_MODULES)
def test_partial_modules_never_import_generated_layer(mod_name: str) -> None:
    """Partial modules must not import the internal generated layer (item 4)."""
    tree = ast.parse((SRC_TYPES / f"{mod_name}.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith(
                ("adcp.types._generated", "adcp.types.domains")
            ), f"{mod_name}.py imports the internal generated layer: {node.module}"


@pytest.mark.parametrize("mod_name", PARTIAL_MODULES)
def test_partial_modules_avoid_numbered_codegen_names(mod_name: str) -> None:
    """Curated partials must not expose codegen-numbered names (e.g. ``*Response1``).

    These trailing-digit names are datamodel-code-generator artifacts that churn
    on schema regen; where a name like ``CreateMediaBuyResponse1`` is exposed, the
    curated surface should use its semantic alias (``CreateMediaBuySuccessResponse``)
    instead. They remain available on the full ``adcp.types`` surface.
    """
    import importlib
    import re

    module = importlib.import_module(f"adcp.types.{mod_name}")
    numbered = [n for n in module.__all__ if re.search(r"[A-Za-z]\d+$", n)]
    assert not numbered, (
        f"adcp.types.{mod_name} exposes codegen-numbered names {numbered}; "
        "use the semantic alias instead (these churn on schema regen)."
    )


# --------------------------------------------------------------------------- #
# Behavior preserved by the lazy facade
# --------------------------------------------------------------------------- #


def test_dir_includes_all() -> None:
    """``dir()`` covers ``__all__`` for tooling/autocomplete."""
    import adcp
    import adcp.types

    assert set(adcp.__all__) <= set(dir(adcp))
    assert set(adcp.types.__all__) <= set(dir(adcp.types))


def test_star_import_from_adcp_resolves_all() -> None:
    """``from adcp import *`` resolves every advertised name."""
    import adcp

    ns: dict[str, object] = {}
    exec("from adcp import *", ns)  # noqa: S102
    missing = [n for n in adcp.__all__ if n not in ns]
    assert not missing, f"star-import did not resolve: {missing}"


def test_a_word_with_no_document_behind_it_is_refused_with_the_reason() -> None:
    """``GeoPostalArea`` is not bound, and the refusal says where to look instead.

    There is no deprecating-alias layer in this emission: a word the walk did
    not derive from a document gets no class and no DeprecationWarning, it gets
    an ``AttributeError`` naming the domain surface. ``core/postal-area.json``'s
    fused-system branch is still there, under the name its own position derives
    (``adcp.types.core.PostalAreaWithFusedSystem``); what is gone is the word.

    What stood here asserted ``adcp.types.GeoPostalArea`` resolved to
    ``PostalArea2`` behind a warn-once-then-cache shim -- the previous
    generator's alias layer, which binds nothing now.
    """
    import adcp.types

    with pytest.raises(AttributeError) as raised:
        adcp.types.GeoPostalArea

    assert "adcp.types.<domain>" in str(raised.value)
    assert "docs/migration-from-upstream.md" in str(raised.value)
    assert "GeoPostalArea" not in vars(adcp.types)


def test_removed_v4_names_take_precedence_over_lazy() -> None:
    """Removed-in-4.0 names raise ImportError even though __getattr__ is lazy."""
    import adcp

    removed = (
        "BrandManifest",
        "FormatCategory",
        "DeliverTo",
        "PromotedProducts",
        "PromotedOfferings",
        "Pricing",
        "PackageStatus",
    )
    for name in removed:
        with pytest.raises(ImportError) as exc:
            getattr(adcp, name)
        assert "MIGRATION_v3_to_v4.md" in str(exc.value)
