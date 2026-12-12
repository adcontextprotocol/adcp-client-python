"""``adcp/types/__init__.py``: the lazy compatibility facade, with its ``__all__`` WRITTEN.

**THE RULING THIS MODULE IS (the owner, 2026-11-19): "generate, don't derive".**
``adcp.types.__all__`` was a branch of that package's ``__getattr__`` that unioned six
layers' advertisements on every read -- 4,358 names, measured at **4.88 s on the first
access and 0.065 s on every one after**.  Neither number is the reason it moved.  **No
static analyser can evaluate a ``__getattr__`` branch**: an IDE, a linter, mypy, a doc
generator and ``from adcp.types import *`` resolution all read ``__all__`` expecting a
LITERAL, and none of them runs the module.  So the 108 words added on 2026-11-18 to stop
that surface being folklore were bound, were advertised to anything that executed the
branch, and were still invisible to every reader -- the computation was widened and
nothing became discoverable.  A declaration belongs in the module's text, and this is the
generator that puts it there.

**THE SET DOES NOT MOVE, which is the one thing this module may not do.**  :func:`words`
is the SAME union the branch computed, over the same six layers and through the same
``getattr`` screen, asked once per build instead of once per access.  A name added or lost
here is a public-surface change and is not this generator's to take.

**WHY IT IS A GENERATOR OF ITS OWN AND NOT ``codegen/emit.py``'s, which is the structural
half.**  ``emit`` writes ``f(bundle, emitter, compiler)`` and nothing else -- that is what
``tests_emit/test_emit.py::test_the_committed_tree_is_what_a_fresh_run_emits`` ranges over,
byte for byte, and what ``emit.domain_modules``' own clause about this file already said in
its weaker form.  This file's ``__all__`` is not such a function.  Six layers bind a flat
word at ``adcp.types`` and only ONE of them is the compiler's:

====================================  ======  ==========================================
layer                                  words  whose output
====================================  ======  ==========================================
``_surface._flat.__all__``             3,942  ``codegen/emit.py``'s cross-domain union
``compat.__all__``                       988  ``survey/alias_surface.py``
``_adapter.__all__``                     446  ``survey/adapter_surface.py``
``_advertised_layers()``                 148  ``aliases.py`` plus ``adcp/core.py``'s own
                                              words, each screened by ``getattr`` here
``compat.__adcp_flat_only__``             79  ``survey/alias_surface.py``
====================================  ======  ==========================================

-- 4,358 unioned, measured on this tree.  Five of the six are not functions of the bundle
at all, so the facade's text is a function of the committed package BESIDE the emitted
tree.  Writing it out of ``emit`` would put a committed artifact on the emission's input
side, which §9 forbids and which the emit gate would then be comparing against itself.
**So the honest arrangement is the one here: the run writes the facade AFTER it writes the
tree, from a reading of the package it just wrote beside, and the emission's byte compare
is left ranging over exactly what it says it does.**

**AND THAT IS WHY THIS FILE IS NOT IN THAT BYTE COMPARE, stated rather than left to be
found.**  ``test_the_committed_tree_is_what_a_fresh_run_emits`` asserts ``sorted(out.beside)``
against a DERIVED set -- the domains, ``constraints.py``, ``envelopes.py`` and the mirror --
so a file this module writes is not in it and could not be added without that test's own
derivation changing.  The check that stands over the facade instead is **re-emission**:
:func:`published` is the derivation, the literal is its answer, and
``sorted(set(adcp.types.__all__)) == codegen.facade.published(package)`` is the one line
that says they agree.  (It was ``words()``, which imported the live package to union six
layers' advertisements; that function is gone and this sentence named it for longer than it
existed.)  The layer-shaped halves of it are already graded --
``tests_emit/test_the_surface_exports_something.py`` asserts every advertised word RESOLVES,
and four files under ``tests/`` assert named words are advertised -- so a short literal and
an over-long one both redden somewhere today.  (``test_the_restored_flat_surface.py`` used to
grade the restored layer and is deleted with it: its module, its stated authority column and
its subject are all gone.)
A single whole-set compare is owed and belongs under ``tests/``.

**THE SCOPE GATE IS ``--package``, for ``emit.write``'s reason exactly.**  The facade is ONE
file over the WHOLE run: ``_surface/_flat.py`` is rewritten by ``write`` from whatever
documents a run named, so a one-document run leaves a SHORT ``_flat`` behind and
:func:`words` would read it.  That is the same hazard ``emit.write`` gates D5's alias module
and the prune on, so it is gated the same way and by the same flag -- a whole-population run
passes ``--package`` and nothing else may.

**AND THE SAME RULING ONE LEVEL UP: THE TABLE THAT SAYS WHERE A WORD LIVES** (the owner,
2026-11-19, ``adcp-client-python-690v``).  ``__all__`` was the advertisement and it is
written; the LOOKUP was still derived, and that is what an adopter pays for.  Measured at
``8b1d8ceee``:

    python -c "pass"                                0.02 s    11.5 MB
    python -c "import adcp"                         0.02 s    13.1 MB   the facade works
    python -c "import adcp; adcp.Product"           4.43 s     145 MB   the first word

The chain's first consult is ``adcp.types.compat``, which is a FLAT NAMESPACE OVER
EVERYTHING -- 1,700 ``from adcp.types.<domain> import X as Y`` statements, so it imports all
23 aggregators and through them the 1,051 modules of ``_schemas``.  **Resolving ONE name
required every module to exist first**, and the lazy facade therefore did not remove that
cost; it deferred it and then paid it in full at the first attribute.

:func:`owners` is the answer in the same shape as :func:`words`: the generator asks the
chain, once per build, WHICH MODULE OWNS each word, and the facade is written with that
table as a literal.  A word is then one ``import_module`` and one ``getattr`` -- ``Product``
imports the 547 modules its own annotations reach and not the 1,437 the namespace has.  The
chain stays, as the fallback and as the authority the table is derived FROM, so a word the
table does not carry resolves exactly as it did.

**THE TEMPLATE IS THE FILE, with FOUR lines replaced -- and it is a SHIM now, not the
lookup.**  :data:`TEMPLATE` is ``adcp/types/__init__.py`` verbatim except for
:data:`SENTINEL`, :data:`WHERE_SENTINEL`, :data:`STUB_SENTINEL` and
:data:`COUNTERPARTS_SENTINEL`, which the four rendered literals take the place of.  What is
left around them is the lazy facade itself: one screen, one delegation, ``__dir__``, and
the one-line binding of ``_searched`` that two readers ask the package for.

**THE CONSULT CHAIN USED TO BE IN HERE AND IS ``src/adcp/types/_lookup.py``** -- 229 lines
of Python inside a triple-quoted string, which nothing could check.  mypy saw the OUTPUT and
so did ruff; **neither could reach the source a developer edits**, and the measured cost is
one dead consult that survived every regeneration for sixteen days: ``_restored`` left
:data:`LAYERS` below and stayed in the template, where no checker, no linter and no import
went.  So the rule the split states is that the template may hold only what a reader can
verify by reading it -- a literal, a screen, a delegation -- and anything with a decision in
it belongs in a module.  :data:`TEMPLATE` went from 1,064 lines to 251 on that move.

The one thing a reader still has to be able to trust is that the committed file is this
template's output, which a re-emission answers.
"""

from __future__ import annotations

import ast
import importlib
import pathlib
import pkgutil
import sys
from collections.abc import Iterable
from pathlib import Path
from types import ModuleType
from typing import NamedTuple

#: The package the facade IS.  Its own ``__init__`` is the file this module writes, so the
#: name is the package's and never the file's -- ``adcp.types.__init__`` imports a SECOND
#: module object for one file, which is the defect ``codegen/__main__.py``'s docstring
#: records at the ``runpy`` boundary and which clause 4 of ``test_emit.py``'s
#: ``test_a_document_whose_path_is_also_a_directorys_is_that_packages_root`` holds over the
#: emitted tree.
PACKAGE = "adcp.types"

#: Where the text is written, relative to the ``--package`` directory the run was handed --
#: which is ``emit.write``'s own keying for everything beside the tree, so no caller of this
#: module can be given a path that escapes the directory it passed.
MODULE = "__init__.py"

#: The one line of :data:`TEMPLATE` the rendered list replaces.  Spelled in CAPITALS so it
#: cannot collide with the ``__all__`` the template's own prose discusses a dozen times, and
#: asserted to appear exactly once by :func:`module` -- a template that stopped carrying it
#: would otherwise emit a facade with no ``__all__`` at all, which is the whole of what this
#: generator exists to put there.
SENTINEL = "__ALL__"

#: The other line :func:`module` replaces, with the three statements :func:`literal_owners`
#: renders.  Spelled in CAPITALS and asserted to appear exactly once for :data:`SENTINEL`'s
#: reason: a template that stopped carrying it would emit a facade whose ``__getattr__``
#: names a table that is not there, and the package would not import at all.
WHERE_SENTINEL = "__WHERE__"

#: The one line of :data:`TEMPLATE` the ``if TYPE_CHECKING:`` re-export block replaces
#: (:func:`literal_stub_imports`).  A third sentinel rather than a second pass over the
#: table, for :data:`SENTINEL`'s own reason: the template is the file, and what is generated
#: is the three lists a reader would otherwise have to trust someone kept in step.
STUB_SENTINEL = "__STUB_IMPORTS__"

#: The fourth line :func:`module` replaces, with :data:`RENAMED_COUNTERPARTS` rendered
#: (:func:`literal_counterparts`).  A sentinel rather than a literal written into the
#: template, for the reason the other three exist: the table is DATA a gate must range over
#: (``tests/test_the_renamed_counterparts_resolve.py``), and a table that lived only inside
#: this module's template string could be read by no test and would rot into an allowlist --
#: which CLAUDE.md names as the thing this area is missing, a GATE and not a table.
COUNTERPARTS_SENTINEL = "__RENAMED_COUNTERPARTS__"

#: **THE RENAMED-COUNTERPART TABLE: a vendored word whose core-schema subject is emitted
#: under a DIFFERENT spelling.**
#:
#: :func:`_decided` demotes a vendored class only where a domain path owns THE SAME WORD,
#: which is how ``FINDINGS-sixwords.md``'s ten were settled.  It cannot see a counterpart
#: that is spelled differently -- ``adcp.types.AdagentsAuthorizationType`` against
#: ``core.registry_event.AuthorizationType`` -- so the screen finds nothing and the vendored
#: class keeps the flat word.  Measured over ``adcp.types.registry``'s 155 classes
#: (``python -m survey registry_projection``): 14 public words resolve to a vendored class
#: whose subject the core schema also states.
#:
#: **EVERY ROW CARRIES ITS EVIDENCE AND THE EVIDENCE NAMES A DOCUMENT.**  A row justified by
#: "the join said so" is the circular verdict CLAUDE.md records as a deferred failure -- it
#: survives until the next regeneration and then fails as something else.  So ``why`` states
#: what a later reader can re-derive from the bundle and the member sets, not what a
#: generated artifact once said.
#:
#: **ONLY THE ROWS THAT NARROW NOTHING ARE HERE.**  Each of these five is an ENUM whose
#: member set is IDENTICAL to its target's, so a consumer parsing through the flat word
#: meets the same accepted set before and after.  ``AuthorizedAgent`` and ``FeedPage`` are
#: deliberately ABSENT: their evidence is a field set that is a proper SUBSET of a core
#: class's rather than equal to one, and retargeting them makes a public word REFUSE payloads
#: it accepts today -- measured through ``strict_validate``, ``'authorization_type' is a
#: required property`` and ``'freshness' is a required property``.  Those two are the owner's
#: decision and not this table's.
#:
#: ``Role`` and ``VerifiedRole`` BOTH name ``AdCPProtocol``, and that is one word each to one
#: subject rather than a collision: the bundle states the seven AdCP protocol roles once, and
#: the vendored spec spells the same enumeration twice.
RENAMED_COUNTERPARTS: dict[str, tuple[str, str, str]] = {
    "AdagentsAuthorizationType": (
        "adcp.types._schemas.core.registry_event",
        "AuthorizationType",
        "member sets IDENTICAL, 6 of 6: inline_properties, property_ids, property_tags, "
        "publisher_properties, signal_ids, signal_tags -- the authorization kinds "
        "core/registry-event.json enumerates and adagents.json states at "
        "#/oneOf/1/properties/authorized_agents/items",
    ),
    "AdagentsDiscoveryMethod": (
        "adcp.types._schemas.aao.agent_publishers",
        "DiscoveryMethod",
        "member sets IDENTICAL, 4 of 4: adagents_authoritative, ads_txt_managerdomain, "
        "authoritative_location, direct -- how a publisher relationship was discovered, "
        "enumerated by aao/agent-publishers.json",
    ),
    "PolicyEnforcement": (
        "adcp.types._schemas.enums.policy_enforcement",
        "PolicyEnforcementLevel",
        "member sets IDENTICAL, 3 of 3: may, must, should -- the enforcement levels "
        "enums/policy-enforcement.json enumerates",
    ),
    "Role": (
        "adcp.types._schemas.enums.adcp_protocol",
        "AdCPProtocol",
        "member sets IDENTICAL, 7 of 7: brand, creative, governance, measurement, media-buy, "
        "signals, sponsored-intelligence -- the AdCP protocols enums/adcp-protocol.json "
        "enumerates. NOT the three same-word core classes: content_standards.artifact.Role, "
        "core.provenance.Role and si_sponsored_context.Role are all DISJOINT from it, so this "
        "row is found by member set and never by the word",
    ),
    "AgentProtocol": (
        "adcp.types._schemas.protocol.get_adcp_capabilities_response",
        "ProtocolTransportType",
        "member sets IDENTICAL, 2 of 2: a2a, mcp -- the AdCP transports "
        "protocol/get-adcp-capabilities-response.json enumerates. THE THINNEST ROW IN THIS "
        "TABLE at two members, so it is weighed on the UNIQUENESS of the match rather than on "
        "cardinality: over every emitted core enum, exactly one states this set. Not the SDK's "
        "own `Protocol`, which this facade keeps flat by the owner's ruling of 2026-11-18",
    ),
    "MemberAgentTypeInput": (
        "adcp.types._schemas.enums.brand_agent_type",
        "BrandAgentType",
        "member sets IDENTICAL, 8 of 8: brand, buying, creative, governance, measurement, "
        "rights, sales, signals -- the agent types enums/brand-agent-type.json enumerates",
    ),
    "VerifiedRole": (
        "adcp.types._schemas.enums.adcp_protocol",
        "AdCPProtocol",
        "member sets IDENTICAL, 7 of 7, the same seven as Role above -- enums/adcp-protocol.json "
        "states the subject once and the vendored spec spells it twice",
    ),
    # **THE TWO MODEL ROWS, AND THEIR EVIDENCE IS NOT A MEMBER SET.**  The seven rows above
    # are enums whose members are equal on both sides, so the retarget moves no accepted
    # value.  These two are models where the sides DISAGREE, and the reason to move them is
    # that the vendored side is WRONG about the document.  The owner, 2026-11-24: *"it is
    # logical that the YAML OpenAPI description actually operates exactly the same objects
    # that AdCP itself, therefore the classes should support equivalent payloads therefore
    # have to be equivalent."*  They are not equivalent, and in both cases the YAML is the
    # side that departs -- so the word moves to the class the JSON Schema states and the
    # change in behaviour is the schema being enforced rather than a narrowing chosen here.
    "AuthorizedAgent": (
        "adcp.types._schemas.adagents",
        "AuthorizedAgentBaseFields",
        "MODEL, and the YAML makes a REQUIRED property optional: both classes accept "
        "{url, authorized_for}, and only the vendored one also accepts {url} alone, which "
        "adagents.json refuses because it states authorized_for as required. The core class "
        "also carries signing_keys, encryption_keys and last_updated, which the vendored "
        "2-property projection drops, and it is the parent of six branches "
        "(InlineProperties, PropertyIds, PropertyTags, PublisherProperties, SignalIds, "
        "SignalTags) where the YAML flattens all six into one 18-property object admitting "
        "combinations no branch admits. So the retarget is strictly more faithful: wider on "
        "properties, stricter on requiredness, and dispatching where the YAML flattens",
    ),
    "FeedPage": (
        "adcp.types._schemas.core.registry_feed_response",
        "RegistryFeedResponse",
        "MODEL, and the YAML OMITS a required property: core/registry-feed-response.json "
        "states required ['events', 'cursor', 'has_more', 'freshness'] and the vendored class "
        "has no freshness field at all, so it accepts a payload the document refuses -- "
        "measured, it accepts {cursor, events, has_more} with freshness absent. freshness "
        "itself requires generated_at, latest_event_created_at, lag_seconds and "
        "retention_days. The vendored class is WIDER THAN ITS DOCUMENT, which is the defect, "
        "and the retarget is what makes the word answer with the document's own shape",
    ),
}

#: The attribute each layer ADVERTISES the words it binds by.  Read off the layer's own
#: declaration rather than off its namespace: ``vars()`` of a layer also carries
#: ``annotations`` (its ``__future__`` import) and whatever it imported, so a namespace
#: reading would freeze import accidents into a generated table and make them look decided.
#: Those words resolve today and go on resolving through the chain -- the table is a router
#: and not an advertisement, so leaving a word out of it costs the first access and changes
#: no answer.
ADVERTISEMENT = "__all__"


def layers() -> tuple[str, ...]:
    """The modules the facade's chain consults, ASKED OF THE CHAIN and never listed here.

    **THIS WAS A LIST AND THE LIST IS HOW THE DEAD CONSULT SURVIVED.**  The chain's layers
    were written out twice -- once here and once inside :data:`TEMPLATE` -- and when
    ``src/adcp/types/_restored.py`` was deleted at ``ea2a58cf1`` only this copy lost the
    row.  The template's copy was a string no checker reads, so the two disagreed for
    sixteen days with nothing able to say so.  ``adcp.types._lookup.CONSULTED`` is now the
    one statement of the order and this function reads it, so the generator's candidate set
    and the chain's own walk cannot drift apart again.

    Imported on the CALL: ``codegen`` must not pull the package in at its own import, which
    is why every other reading of the live tree in this module is inside a function too.
    """
    from adcp.types import _lookup

    return tuple(layer.module for layer in _lookup.CONSULTED)


def flat_layers() -> frozenset[str]:
    """The layers a word must NOT be routed to where anything else binds the same object.

    Each one imports every domain aggregator, so a table entry naming one of them is the
    4.4 s this generator exists to remove.  They are still RANKED rather than refused -- a
    type alias declared nowhere else is genuinely theirs, and a slow answer is better than
    no answer -- and :func:`owners` reports every word that lands here.
    """
    return frozenset(layers())

#: Returned by ``getattr`` where an attribute is absent, so a binding whose value is
#: ``None`` is distinguished from no binding at all.
MISS = object()


class Table(NamedTuple):
    """Where each word of the flat surface is owned, and what could not be decided.

    ``owned`` and ``names_a_module`` are keyed on the MODULE and carry the words, which is
    ``adcp/__init__.py``'s own ``_LAZY_MODULES`` shape: one module per line with its words
    under it, so a reader sees the ownership rather than 6,000 unrelated pairs, and no line
    is long enough for black to reflow or ruff to refuse.  The facade inverts both at import
    exactly as that module does -- "cheap, strings only".
    """

    #: module -> the words it owns, for a word that names an object the module binds
    owned: dict[str, tuple[str, ...]]
    #: word -> the attribute its owning module binds it under, where that is not the word
    spelled: dict[str, str]
    #: word -> the MODULE of ours the word itself names, for the 885 upstream published
    names_a_module: dict[str, str]
    #: word -> why no module could be named for it, which is a FINDING and not a drop
    refused: dict[str, str]
    #: **THE WORDS THE CHAIN CANNOT REACH AND A PUBLISHER ANSWERS FOR**, which is a ROUTE and
    #: not a consult.  ``_restored.py`` used to derive the flat spelling of ``registry``,
    #: ``_wire``, ``error_narrowing``, ``base`` and five more at runtime; with it deleted
    #: ``_searched`` has no consult for them, and :func:`owners` routes them from the
    #: publisher's own ``__all__`` instead -- the owner's directive of 2026-11-22, recorded
    #: at that branch.  So for these words a row is the ONLY mechanism, and
    #: ``tests/test_one_name_one_module.py``'s "one ``import_module`` plus one ``getattr`` IS
    #: what the nine consults would return" is false for them BY DESIGN.  Naming them is
    #: what lets that clause keep its meaning for the other 5,237 and still grade these.
    publisher_routed: frozenset[str]


#: **THE PUBLISHERS THE FACADE'S ``__all__`` DOES NOT CONCATENATE, EACH WITH ITS REASON.**
#: Everything else under the package root that states a literal ``__all__`` is a producer
#: and is concatenated (:func:`published`), so this is the whole of the judgement and it is
#: four lines rather than a list of includes -- a new publisher joins the surface by
#: existing, which is what the arity defect cost.
#:
#: ``legacy_names.py`` is the one that matters: it publishes **3,482** words and is CONSULTED
#: and not ADVERTISED, by the facade's own chain order.  They are upstream's own spellings,
#: 885 of them snake_case MODULE paths, and the six-layer union never carried one -- so
#: concatenating it would widen the flat namespace by 3,482 words nobody asked for.
EXCLUDED: dict[str, str] = {
    "__init__.py": "the facade itself; this list is what gets written into it",
    "legacy_names.py": (
        "3,482 upstream spellings, CONSULTED LAST and never advertised -- the six-layer "
        "union it replaces carried none of them"
    ),
}

#: Where the compiler's own cross-domain list is.  It is not at the package root, and the 23
#: per-domain aggregators beside it are NOT producers in their own right: ``_flat`` is
#: exactly their union (``emit._flat_words``), so concatenating both would be one list twice.
FLAT_LIST = "_surface/_flat.py"


def producers(package: Path) -> list[tuple[str, int]]:
    """Every module under ``package`` that PUBLISHES a literal ``__all__``, enumerated.

    **ENUMERATED FROM DISK AND NEVER FROM A LIST, which is the whole repair** (the owner's
    directive of 2026-11-22: *"Enumerate the producers from what is on disk rather than from
    my list"*).  ``__all__`` was two hard-coded paths for one day, and two was the wrong
    ARITY rather than the wrong principle: 146 of the 192 words the six-layer union carried
    and the pair did not were ``BOUND`` or ``BOUND-WITHOUT-A-KEY`` with a real target of
    ours -- ``adcp.types.registry.AdagentsJson``,
    ``adcp.types.error_narrowing.narrow_union_errors`` -- held by a module that was simply
    not one of the two.  And ``_handwritten.py``'s five, one of which is
    ``unwrap_enum_value``, took **7,599 of 7,731** suite errors on their own.

    The package ROOT only, plus :data:`FLAT_LIST`.  ``_schemas`` is the per-document tree
    (P8, private, no ``__all__`` at a package), ``domains`` is the prefix-substituting mirror
    of it, and the 23 ``_surface`` aggregators are ``_flat``'s own input.
    """
    found: list[tuple[str, int]] = []
    for path in sorted(package.glob("*.py")) + [package / FLAT_LIST]:
        relative = path.relative_to(package).as_posix()
        if relative in EXCLUDED or not path.is_file():
            continue
        words = _literal_all(path, relative, required=False)
        if words is not None:
            found.append((relative, len(words)))
    return found


def silent_publishers(package: Path) -> dict[str, int]:
    """Root modules that BIND public names and state no ``__all__``: the next ``compat.py``.

    **THE ENUMERATION RULE DOES NOT WIDEN; THIS IS THE GATE THAT MAKES IT SAFE** (the owner,
    2026-11-22: *"say whether the enumeration rule itself needs widening rather than a
    module added -- a rule that misses a producer will miss the next one too"*).

    A literal ``__all__`` is a DECLARATION of what a module publishes, and that is the right
    thing to key on: deriving the list from whatever a module happens to bind would advertise
    every helper, every imported symbol and every private-by-convention name the moment
    someone added one -- ``constraints.py`` alone binds 238 and ``_base.py`` 57, and none of
    those was ever on the flat surface.  So the rule stays, and what was missing is that
    seven publishers had no declaration: ``_restored.py`` derived their words at RUNTIME and
    went with the delete, which is what took ``coerce_legacy_asset``,
    ``GeoPlaceSystemKey`` and ``AdcpRequest`` off the surface.

    This function is why the next one is caught instead of found. It names a module that
    publishes and does not declare; the repair is to add the declaration to THAT module, not
    to add a path here. It is reported by every run that writes the facade.
    """
    declared = {relative for relative, _ in producers(package)}
    silent: dict[str, int] = {}
    for path in sorted(package.glob("*.py")):
        relative = path.relative_to(package).as_posix()
        if relative in declared or relative in EXCLUDED:
            continue
        tree = ast.parse(path.read_text())
        words = set()
        for node in tree.body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                words.add(node.name)
            elif isinstance(node, ast.Assign):
                words |= {t.id for t in node.targets if isinstance(t, ast.Name)}
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                words.add(node.target.id)
        public = {w for w in words if not w.startswith("_")}
        if public:
            silent[relative] = len(public)
    return silent


def published(package: Path) -> list[str]:
    """Every producer's own list, concatenated.  Nothing imported, nothing derived.

    **THIS REPLACES ``words()``, AND THE DIFFERENCE IS WHAT IS ASKED** (the owner,
    2026-11-22: *"With two published lists it computes nothing and gets deleted"*, amended
    the same day to *"however many exist"*).  ``words()`` imported ``adcp.types``,
    ``compat``, ``_adapter``, ``_restored`` and ``_surface/_flat``, then called
    ``_advertised_layers`` -- which ``getattr``s the LIVE package -- to compute a name set
    the producers already knew.  Three costs came with that and all three are gone here:

    * **it read the previous build.**  ``_flat.py`` had to be on disk as THIS run's output
      before the import, so the ordering in ``codegen/__main__.py`` was load-bearing and a
      caller who got it wrong silently wrote the last run's words.
    * **it could not run at all with the package broken.**  Measured 2026-11-22: four
      names ``legacy_names.py`` imports at module scope were refused by a fresh adapter
      table, so ``_advertised_layers`` raised ``ImportError`` and the facade -- the file
      that would have published the repaired surface -- could not be written.  A generator
      that needs its own output importable cannot repair it.
    * **it asked a live namespace what the producers had just decided**, which is the
      circular reading ``survey/adapter_surface.dump_ours`` is already forbidden.

    So each list is read as a LITERAL, by ``ast``, out of the file its producer wrote: no
    import, no ``getattr``, no interpreter that must hold a working package.
    """
    found: list[str] = []
    for relative, _ in producers(package):
        found.extend(_literal_all(package / relative, relative) or ())
    return sorted(set(found))


def _literal_all(path: Path, producer: str, *, required: bool = True) -> list[str] | None:
    """One file's ``__all__``, read as a literal and never evaluated as a module.

    ``required=False`` answers ``None`` for a module that states none, which is how
    :func:`producers` tells a publisher from an ordinary module of the package.
    """
    for node in ast.parse(path.read_text()).body:
        target = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        elif isinstance(node, ast.AnnAssign):
            target = node.target
        if isinstance(target, ast.Name) and target.id == "__all__":
            value = ast.literal_eval(node.value)
            if not isinstance(value, (list, tuple)) or not all(isinstance(w, str) for w in value):
                raise TypeError(f"{path}: __all__ is not a literal list of strings")
            return list(value)
    if not required:
        return None
    raise ValueError(f"{path} states no literal __all__, and {producer} is what writes it")


def owners() -> Table:
    """Every word the facade resolves, with the ONE module that owns what it names.

    **THE CHAIN IS ASKED AND NEVER RE-IMPLEMENTED, which is :func:`words`' arrangement and
    matters more here.**  ``adcp.types._searched`` is the nine-consult lookup
    :func:`adcp.types.__getattr__` falls back to, and it is what this function resolves
    every word through -- not ``getattr`` on the package, which would consult the COMMITTED
    table first.  A table that confirmed itself is the one failure this generator must not
    have: a wrong row would survive every regeneration and nothing downstream would say so.

    **AND ITS ABSENCE IS A REFUSAL AND NOT A FALLBACK TO ``getattr``, WHICH IS MEASURED.**
    A facade that predates the table has no ``_searched``, and ``getattr`` on such a file
    looks like the chain and is not: the IMPORT SYSTEM binds a submodule as an attribute of
    its package, so ``getattr`` answers for a word the package has already imported and
    ``__getattr__`` is never reached.  :func:`_realised` imports the whole tree one line
    above, which is precisely what makes every public submodule's word answer that way.
    Measured on the bootstrap run of 2026-11-19: **13 words took the import system's answer
    instead of the chain's** -- ``account`` became ``adcp.types.account`` where the chain
    says ``adcp.types._schemas.core.account``, because ``legacy_names`` binds that word to
    the document module -- and the 13 rows would have been a cold-process behaviour change
    with nothing to say so.  So the generator refuses to write a table it cannot derive from
    the chain, and the repair is to emit the facade from a template that carries
    :func:`adcp.types._searched`.

    **THE OWNING MODULE IS WHERE THE OBJECT WAS DEFINED, read off the object itself.**  For
    4,946 of the 6,007 words that is ``value.__module__`` and ``value.__name__`` -- the
    emitted class in its own document module, ``core/product.json`` ->
    ``adcp.types._schemas.core.product.Product`` -- and the round-trip is CHECKED rather
    than trusted: the module is imported and the attribute compared by identity, so a class
    whose ``__module__`` lies is not written as a row.

    Three kinds of word cannot answer that way, and each is read differently:

    * **a word that names a MODULE of ours.**  ``legacy_names`` binds 885 of upstream's
      snake_case module spellings -- ``adcp.types.accept_proposal_request`` IS the module
      ``adcp.types._schemas.media_buy.accept_proposal_request`` -- so the row is the dotted
      path and the lookup is the import, with no attribute at all.  Twenty-four of them
      name a module whose leaf is spelled otherwise (``get_principal_request`` resolves to
      ``...protocol.get_adcp_capabilities_response``), which is why the path is written out
      and not composed from the word.
    * **a type ALIAS, which has no module of its own.**  ``Annotated[...]`` reports
      ``typing`` and ``X | Y`` reports ``types``, and neither module binds the object.  What
      declares it is the module whose body holds the assignment, and that is found by a
      REVERSE INDEX over every module of the package: the object's ``id`` against the
      ``(module, attribute)`` pairs that bind it.
    * **DATA**, where the reverse index would be unsound.  ``False``, ``0``, ``()`` and a
      short string are shared objects, so an ``id`` match says nothing about declaration --
      it would route ``TYPE_CHECKING`` to whichever emitted module happens to bind some
      other flag to ``False``, and a later edit to THAT module would silently change this
      word.  So a non-type value is matched only where the attribute is spelled the SAME as
      the word, which is a declaration and not a coincidence.

    **A WORD WITH NO ANSWER IS REFUSED AND REPORTED, never guessed.**  ``refused`` is the
    finding the task asks for; the word stays out of the table and the chain answers it as
    before, so a refusal costs the first access and loses nothing.
    """
    facade = importlib.import_module(PACKAGE)
    resolve = getattr(facade, "_searched", None)
    if resolve is None:
        raise ValueError(
            f"{PACKAGE} carries no _searched, so the lookup chain cannot be asked where a "
            "word lives and `getattr` would answer for 13 of them with the import system's "
            "own binding instead; emit the facade from a template that carries it"
        )
    realised = _realised()
    index, by_name, size, exports = _reverse(realised)

    # word -> the PUBLISHER module that advertises it, for a word the chain cannot reach.
    # Built from the same enumeration ``published`` concatenates, so the router and the
    # advertisement range over one set.
    by_publisher: dict[str, ModuleType] = {}
    for relative, _ in producers(pathlib.Path(facade.__file__).parent):
        module = f"{PACKAGE}." + relative.removesuffix(".py").replace("/", ".")
        try:
            held = importlib.import_module(module)
            words = getattr(held, "__all__", ()) or ()
        except ImportError:
            continue
        for word in words:
            by_publisher.setdefault(word, held)
    owned: dict[str, list[str]] = {}
    publisher_routed: set[str] = set()
    spelled: dict[str, str] = {}
    names_a_module: dict[str, str] = {}
    refused: dict[str, str] = {}
    for name in _candidates(facade):
        try:
            value = resolve(name)
        except AttributeError:
            # **UNLESS A PUBLISHER ADVERTISES IT, in which case the row IS the repair** (the
            # owner's directive of 2026-11-22).  ``_restored.py`` used to derive the flat
            # spelling of ``registry``, ``projections``, ``variants``, ``error_narrowing``,
            # ``_wire`` and ``media_buy_status_helpers`` at runtime; with it deleted the
            # chain has no consult for them, so ``_searched`` misses and 30 advertised words
            # -- ``AccountResponse``, ``AdcpRequest``, ``FailedResponse`` -- resolved
            # nowhere. The module's own ``__all__`` names the word and the module binds it,
            # so this is a reading of two declarations and not a guess, and ``__getattr__``
            # reads this table BEFORE the chain.
            publisher = by_publisher.get(name)
            if publisher is not None:
                publisher_routed.add(name)
            if publisher is None:
                # Not a word of this surface at all: a layer advertises it and no consult
                # answers.  ``tests/test_public_api_accountability.py`` is where an
                # advertised word that does not resolve is graded.
                continue
            value = getattr(publisher, name, MISS)
            if value is MISS:
                refused[name] = f"{publisher.__name__} advertises it and does not bind it"
                continue
        except ImportError as raised:
            # **A CONSULT THAT RAISES IS ONE WORD'S REFUSAL AND NOT THE RUN'S** (the
            # owner's directive of 2026-11-22; measured the same day).  ``_searched``
            # imports each layer as it reaches it, so a layer left stale by another
            # producer takes every word whose chain reaches it -- and it took the whole
            # generator with it, twice: ``legacy_names`` naming four ``<Root>2`` words the
            # fresh adapter table refuses, then ``compat`` naming ``adcp.types.brand``'s
            # ``ClaimEntry``, which a fresh emission does not bind.  Both times the file
            # that would have PUBLISHED the repaired surface was the one that could not be
            # written, which is the worst available order of events.  So the word is
            # refused by name with the raise as its reason, the other 4,269 are routed,
            # and ``main`` prints every one of them.
            refused[name] = f"{type(raised).__name__}: {raised}"
            continue
        if isinstance(value, ModuleType):
            names_a_module[name] = value.__name__
            continue
        where = _defined(value)
        if where is None:
            offers = index.get(id(value)) or by_name.get((name, id(value)))
            if not offers:
                kind = type(value).__name__
                refused[name] = (
                    f"a {kind} that no module of {PACKAGE} binds under a name of its own; "
                    f"its __module__ is {getattr(value, '__module__', None)!r}"
                )
                continue
            # **THE MODULE THAT EXPORTS THE WORD BEATS THE SMALLER ONE.**  Size cannot
            # separate a definer from a consumer -- the two candidates for `CurrencyCode`
            # both bind 18 names -- so without this the choice is alphabetical and the
            # facade records a provenance that a schema edit moves. `__all__` is also the
            # rule `no_implicit_reexport` applies, so this is what makes the written import
            # one a type checker accepts.
            rank, module, attr = min(
                offers,
                key=lambda o: (
                    o[0],
                    o[2] != name,
                    o[2] not in exports.get(o[1], frozenset()),
                    size[o[1]],
                    o,
                ),
            )
            where = (module, attr)
        module, attr = where
        owned.setdefault(module, []).append(name)
        if attr != name:
            spelled[name] = attr
    return Table(
        owned={module: tuple(sorted(found)) for module, found in sorted(owned.items())},
        spelled=dict(sorted(spelled.items())),
        names_a_module=dict(sorted(names_a_module.items())),
        refused=dict(sorted(refused.items())),
        publisher_routed=frozenset(publisher_routed),
    )


def _candidates(facade: ModuleType) -> list[str]:
    """Every word any layer of the chain DECLARES, which is what the table may carry.

    The union of :func:`layers`' own advertisements, every publisher's, the SDK's words and
    the package's public submodules -- the things ``adcp.types._lookup.searched`` consults,
    asked in the terms each one states.

    ``NOT_ROUTED`` and the dunders are excluded because the facade's own screen runs BEFORE
    the table: those names must stay an ``AttributeError`` so the import system goes on to
    import the submodule, and a row for one of them would be unreachable weight.

    **THE RESTORED ARM WAS HERE AND IS DELETED WITH THE LAYER.**  It imported
    ``adcp.types._restored``, read ``MODULES`` off it and asked each named module for its
    declarations.  That module was deleted at ``ea2a58cf1``, so the import raised, the arm
    answered ``()`` and the loop ran zero times -- nine lines that could not contribute a
    candidate.  Nothing said so, because the guard it was wrapped in is the same guard that
    makes a missing layer cost its own rows and not the run.
    """
    offered: list[str] = []
    for module in layers():
        try:
            held = importlib.import_module(module)
        except ImportError:
            continue
        # **AND THE ``getattr`` IS GUARDED AS WELL AS THE IMPORT**, because a layer can be
        # lazy: a layer whose ``__all__`` is itself derived by importing other modules can
        # import cleanly and have its ADVERTISEMENT raise.  Measured 2026-11-22 on a stale
        # ``from adcp.types.brand import ClaimEntry`` a fresh emission did not bind.
        try:
            offered.extend(getattr(held, ADVERTISEMENT, ()) or ())
        except ImportError:
            continue
    # **AND EVERY PUBLISHER IS A CANDIDATE, not only the layers the chain names** (the owner's
    # directive of 2026-11-22).  :func:`producers` is the same enumeration ``__all__`` is
    # concatenated from, so the ROUTER ranges over exactly what the facade ADVERTISES.
    # Measured before this: 4,472 words advertised and 30 unresolvable -- ``AccountResponse``,
    # ``AdcpRequest``, ``FailedResponse`` and 27 more -- because ``_restored.py`` used to
    # derive the flat spelling of ``registry``, ``projections``, ``variants``,
    # ``error_narrowing`` and ``_wire`` at runtime, and with it deleted nothing consulted
    # them.  A row here is what makes the word resolve.
    for relative, _ in producers(pathlib.Path(facade.__file__).parent):
        module = f"{PACKAGE}." + relative.removesuffix(".py").replace("/", ".")
        try:
            held = importlib.import_module(module)
        except ImportError:
            continue
        try:
            offered.extend(getattr(held, "__all__", ()) or ())
        except ImportError:
            continue
    # **ASKED OF THE CHAIN'S OWN MODULE AND NOT OF THE FACADE'S NAMESPACE.**  Both of these
    # used to be read off the live package (``facade._sdk_words``, ``facade._NOT_ROUTED``),
    # which worked only because the chain WAS the facade's body.  It is
    # ``adcp.types._lookup`` now, so the generator asks the module that declares them --
    # which is also what makes them checkable, where a ``getattr`` on a ``ModuleType`` is
    # ``Any`` to every reader.
    from adcp.types import _lookup

    offered.extend(_lookup.sdk_words())
    offered.extend(
        found.name
        for found in pkgutil.iter_modules(facade.__path__)
        if not found.name.startswith("_")
    )
    refused = set(_lookup.NOT_ROUTED)
    return sorted({name for name in offered if name not in refused and not name.startswith("__")})


def _defined(value: object) -> tuple[str, str] | None:
    """The module ``value`` says it was defined in and the name it is bound to there.

    ``None`` where the object does not say, or says something the module does not confirm:
    the attribute is compared by IDENTITY, so a re-export, a renamed alias and a lying
    ``__module__`` all fall through to the reverse index rather than becoming a row that
    resolves to another object.
    """
    module = getattr(value, "__module__", None)
    attr = getattr(value, "__name__", None)
    if not isinstance(module, str) or not isinstance(attr, str):
        return None
    held = sys.modules.get(module)
    if held is None:
        try:
            held = importlib.import_module(module)
        except ImportError:
            return None
    return (module, attr) if getattr(held, attr, MISS) is value else None


def _realised() -> dict[str, ModuleType]:
    """Every module of the package, imported, so the reverse index is over all of them.

    **WALKED AND NOT TAKEN OFF ``sys.modules``, which is what makes the table
    deterministic.**  A reading of ``sys.modules`` would carry whatever the resolution order
    happened to import, so two runs over the same tree could write different rows for a
    word two modules bind.  The walk imports the package's own tree and nothing else:
    ``adcp.core`` is added because the SDK's 21 hand-written words are served from it, and
    no other module of ``adcp`` is a consult of the chain.
    """
    package = importlib.import_module(PACKAGE)
    for found in pkgutil.walk_packages(package.__path__, prefix=f"{PACKAGE}."):
        try:
            importlib.import_module(found.name)
        except ImportError:
            # A module of the tree that does not import is a defect of the EMISSION and is
            # graded there (``tests_emit/``).  Here it is a module the index cannot read,
            # and the words it would have owned are refused by name below -- which is a
            # finding a reader can act on, where a raise would lose every other row.
            continue
    return {
        name: held
        for name, held in sorted(sys.modules.items())
        # ``isinstance`` and not ``is not None``: a sentinel entry under a module's name is
        # not a module and has no namespace to index, and the check that says so is the one
        # the type checker can read.
        if isinstance(held, ModuleType) and (name == "adcp.core" or name.startswith(f"{PACKAGE}."))
    }


def _reverse(
    realised: dict[str, ModuleType],
) -> tuple[
    dict[int, list[tuple[int, str, str]]],
    dict[tuple[str, int], list[tuple[int, str, str]]],
    dict[str, int],
    dict[str, frozenset[str]],
]:
    """The two indexes a word with no ``__module__`` is looked up in, each module's size, and
    what each module EXPORTS.

    ``index`` is keyed on the object's ``id`` alone and is restricted to TYPE-LIKE values --
    a class, or something ``typing``/``types`` built, which is what a type alias is.  A
    shared immutable (``False``, ``0``, ``()``) is kept out of it on purpose:
    :func:`owners` says why, and ``by_name`` -- keyed on the attribute AND the object -- is
    where such a value is answered, because an attribute spelled like the word is a
    declaration while an ``id`` match is not.

    ``size`` is how many names each module binds, which is the tie-break between two modules
    that both declare one alias: the smaller namespace is the cheaper import, and it is a
    measurement rather than a preference about paths.

    ``exports`` is each module's ``__all__``, and it is the tie-break that has to come FIRST,
    because size cannot tell a definer from a consumer. ``CurrencyCode`` is defined at
    ``_schemas/core/currency_code.py``; ``_schemas/core/account_candidate.py`` imports it to
    type one field; both are rank 1, and both bind exactly 18 names -- so the choice fell to
    alphabetical order and the consumer won. The emitted modules already carry the answer,
    and it is the same rule mypy applies: ``currency_code.__all__`` is ``['CurrencyCode']``
    and ``account_candidate.__all__`` is ``['AccountCandidate']``. Measured 2026-12-12, the
    facade wrote 168 imports mypy refuses under ``no_implicit_reexport``, every one of them a
    name taken from a module that only consumes it.
    """
    index: dict[int, list[tuple[int, str, str]]] = {}
    by_name: dict[tuple[str, int], list[tuple[int, str, str]]] = {}
    size: dict[str, int] = {}
    exports: dict[str, frozenset[str]] = {}
    shared = (bool, int, float, str, bytes, tuple, frozenset, type(None))
    # Asked once rather than per module: :func:`flat_layers` reads the chain, which is an
    # import, and the answer is the same for all 1,437 of them.
    flat = flat_layers()
    for module, held in realised.items():
        bound = vars(held)
        size[module] = len(bound)
        declared = bound.get("__all__")
        exports[module] = frozenset(
            word for word in declared if isinstance(word, str)
        ) if isinstance(declared, (list, tuple)) else frozenset()
        where = _rank(module, held, flat)
        for attr, value in sorted(bound.items()):
            by_name.setdefault((attr, id(value)), []).append((where, module, attr))
            typelike = isinstance(value, type) or type(value).__module__ in (
                "typing",
                "types",
                "typing_extensions",
            )
            if typelike and not isinstance(value, shared):
                index.setdefault(id(value), []).append((where, module, attr))
    return index, by_name, size, exports


def _rank(module: str, held: ModuleType, flat: frozenset[str]) -> int:
    """How good an owner ``module`` is for a word, lowest first.

    The order is §1's own architecture read as a cost: a DOCUMENT module is one document's
    classes and imports what their annotations name (rank 1); a hand-written leaf is itself
    (rank 2); a PACKAGE or a domain aggregator is every document under it (rank 3); and a
    flat layer is the whole surface, which is the cost this table exists to remove (rank 4).

    ``flat`` is :func:`flat_layers`' answer, handed in because it is now derived from the
    live chain rather than being a module constant -- so it is one import per run and not
    one per module ranked.
    """
    if module in flat:
        return 4
    package = hasattr(held, "__path__")
    if module.startswith(f"{PACKAGE}._schemas.") and not package:
        return 1
    if package or module.startswith(f"{PACKAGE}._surface"):
        return 3
    return 2


def literal(names: Iterable[str]) -> str:
    """``names`` as the ``__all__`` statement, one string per line.

    One per line with a trailing comma, which is black's own "magic trailing comma": the
    list stays exploded, so a word added or removed is ONE line of a diff rather than a
    reflowed paragraph nobody can read.  ``make format`` runs black over ``src/`` and this
    file is not excluded, so a shape black would rewrite is a shape the next formatting run
    would take out of agreement with this generator.

    **EVERY WORD IS CHECKED TO BE AN IDENTIFIER rather than escaped**, which is the one
    place CLAUDE.md's escaping order does not apply because nothing here may need escaping:
    a word on this surface is a name ``getattr`` resolved, so a value carrying a quote, a
    backslash or a newline is a layer having gone wrong upstream and not a string to quote
    correctly.  Refusing it names the layer while the answer is still recoverable; emitting
    it writes a facade that does not parse, and the package then does not import at all.
    """
    out = sorted(names)
    unnameable = [name for name in out if not name.isidentifier()]
    if unnameable:
        raise ValueError(
            f"{len(unnameable)} of the {len(out)} words a layer advertises are not Python "
            f"identifiers and cannot be a name this surface exports: {unnameable[:5]}"
        )
    if not out:
        # A tree whose layers are all absent advertises nothing, and the ANNOTATION is what
        # keeps that importable under mypy: a bare ``[]`` is ``list[Unknown]``.
        return "__all__: list[str] = []"
    return "\n".join(["__all__ = [", *(f'    "{name}",' for name in out), "]"])


#: Black's line length for this repository (``[tool.black]``) and ruff's ``E501``.  The
#: facade is NOT excluded from either -- generated or not, it is a hand-readable module at a
#: public path -- so every line this generator writes has to be one black would leave alone
#: and ruff would accept.  A line that cannot be short says so with a ``noqa``, which is
#: what ``legacy_names.py`` does at 1,368 of its own lines and for the same reason: black
#: cannot split ``"word": "value",`` any further, so the only remaining reading is that the
#: length is accepted.
WIDTH = 100


def _row(indent: str, text: str) -> str:
    """``text`` at ``indent``, with the ``noqa`` a line black cannot shorten needs."""
    line = f"{indent}{text}"
    return line if len(line) <= WIDTH else f"{line}  # noqa: E501"


def literal_owners(table: Table) -> str:
    """:class:`Table` as the three statements the facade's lookup reads.

    One module per line with its words under it, each tuple EXPLODED by its own trailing
    comma -- black's magic trailing comma, so the shape it is written in is the shape black
    leaves, and a word added or removed is one line of a diff.  The same reading
    :func:`literal` has for ``__all__``, at one more level of nesting.

    **EVERY WORD IS CHECKED TO BE AN IDENTIFIER AND EVERY MODULE A DOTTED PATH**, for
    :func:`literal`'s reason: these are names ``getattr`` and ``import_module`` resolved, so
    a value carrying a quote or a newline is a layer having gone wrong upstream, and
    refusing it names the layer while the answer is still recoverable.
    """
    for module, found in table.owned.items():
        _nameable(module, *found)
    _nameable(*table.spelled)
    _nameable(*table.spelled.values())
    _nameable(*table.names_a_module)
    for module in table.names_a_module.values():
        _nameable(module)

    out = ["_OWNED: dict[str, tuple[str, ...]] = {"]
    for module, found in table.owned.items():
        # **A ONE-WORD MODULE IS WRITTEN ON ONE LINE, BECAUSE BLACK WOULD PUT IT THERE.**
        # The trailing comma of a single-element tuple is Python's own syntax and not
        # black's magic trailing comma, so black COLLAPSES ``("Word",)`` where it fits and
        # explodes it where it does not.  Writing the other shape would make ``make format``
        # rewrite 318 of these rows the moment anyone ran it, and the committed facade would
        # then not be this generator's output -- which is the one thing a re-emission check
        # has to be able to say.
        one_line = f'"{module}": ("{found[0]}",),' if len(found) == 1 else ""
        if one_line and len(one_line) + 4 <= WIDTH:
            out.append(f"    {one_line}")
            continue
        out.append(_row("    ", f'"{module}": ('))
        out.extend(_row("        ", f'"{name}",') for name in found)
        out.append("    ),")
    out.append("}")
    out.append("")
    out.append("#: A word whose owning module binds it under ANOTHER name, by word.  Upstream's")
    out.append("#: spelling and ours are two words for one object -- `A2UiBoundValue` is")
    # The module segment was ``a2ui.a2ui_bound_value`` and the document is
    # ``a2ui/bound-value.json``, so the path this comment invited a reader to type never
    # existed.  ``tests_emit/test_prose_resolves.py`` graded it and could not SEE it: that
    # clause reports the FIRST
    # unresolvable path per file, and ``adcp.types.compat`` -- deleted at ``ea2a58cf1`` and
    # still named by the facade's docstring -- stood ahead of it in the same file.  So one
    # stale path was masking another, which is why the repair of the first is what surfaced
    # the second rather than any new measurement.
    out.append("#: `adcp.types._schemas.a2ui.bound_value.A2UIBoundValue` -- and this is the")
    out.append("#: half of that pair the owning module answers to.  Absent means the two agree.")
    out.append("_SPELLED: dict[str, str] = {")
    out.extend(_row("    ", f'"{name}": "{attr}",') for name, attr in table.spelled.items())
    out.append("}")
    out.append("")
    out.append("#: **THE WORDS A PUBLISHER ROUTES BECAUSE NO CONSULT OF THE CHAIN REACHES THEM.**")
    out.append("#: `_restored.py` derived the flat spelling of `registry`, `_wire`, `base`,")
    out.append(
        "#: `error_narrowing`, `media_buy_status_helpers` and five more at runtime; with that"
    )
    out.append("#: layer deleted the chain has no consult for their words, so the row above is the")
    out.append("#: only route and `__getattr__` reads it BEFORE the chain. They are named here")
    out.append("#: because that makes `_searched` disagree with the row by DESIGN, and a check")
    out.append("#: grading the two against each other has to know which rows it may not ask about.")
    out.append("_PUBLISHER_ROUTED: frozenset[str] = frozenset({")
    out.extend(_row("    ", f'"{name}",') for name in sorted(table.publisher_routed))
    out.append("})")
    out.append("")
    out.append("#: A word that names a MODULE of ours rather than something inside one, by word.")
    out.append("#: `adcp.types.accept_proposal_request` IS a module; upstream published the")
    out.append("#: spelling and `legacy_names` binds it, so the lookup is the import and there is")
    out.append("#: no attribute to take.  Written out and never composed from the word: 24 of")
    out.append("#: these name a module whose own leaf segment is spelled otherwise.")
    out.append("_NAMES_A_MODULE: dict[str, str] = {")
    out.extend(
        _row("    ", f'"{name}": "{module}",') for name, module in table.names_a_module.items()
    )
    out.append("}")
    return "\n".join(out)


def _nameable(*words: str) -> None:
    """Refuse a word or a module path that is not a Python name, naming the ones that are not."""
    unnameable = [
        word for word in words if not all(part.isidentifier() for part in word.split("."))
    ]
    if unnameable:
        raise ValueError(
            f"{len(unnameable)} of {len(words)} rows of the owner table are not Python "
            f"names and cannot be a word this surface routes: {unnameable[:5]}"
        )


def literal_stub_imports(table: Table) -> str:
    """The ``if TYPE_CHECKING:`` body: one REAL import per published word.

    **THE DOCUMENTED CONTRACT THAT WAS NEVER IMPLEMENTED IN THE GENERATED FACADE.**
    ``CLAUDE.md``: *"The runtime ``__getattr__``/``__dir__`` live under ``if not
    TYPE_CHECKING:`` so type checkers see the surface only via the explicit
    ``TYPE_CHECKING`` re-export block -- a typo'd import is flagged, not silently typed as
    ``object``."*  Measured 2026-11-23: the facade at ``539b7a3e2`` carries **zero**
    ``if TYPE_CHECKING:`` or ``if not TYPE_CHECKING:`` statements, has no ``__init__.pyi``
    beside it, and defines ``__getattr__`` unguarded at module scope -- exactly as trunk
    does.  Its two occurrences of the word are the facade re-exporting ``TYPE_CHECKING``
    ITSELF: once as a string in ``__all__`` and once as a row of ``_OWNED`` routing it to
    ``adcp.types._runtime``.  So ``2e80a5290`` did not delete a guard; it stopped
    re-exporting a word, and the property has been absent for longer than the ten cycles it
    was looked for in.

    **WHAT IT COSTS A CONSUMER, which is why it is worth writing rather than deleting from
    the contract.**  With the surface reachable only through ``__getattr__``, every public
    name is a VARIABLE to mypy: ``def f(x: adcp.types.ReportingReceipt)`` is
    ``Variable "adcp.types.ReportingReceipt" is not valid as a type`` even though the object
    is a class at runtime.  Measured over ``tests/type_checks/``: 107 ``valid-type`` errors
    and 49 ``attr-defined`` consequences of them, IDENTICAL at ``539b7a3e2`` and at trunk --
    present in both because the block is absent in both.  That is the DX half of the
    leaf-scoped rename undone: short names a consumer cannot annotate with.

    An ``as`` alias on every line and never a bare import, because ``--strict`` turns
    ``no_implicit_reexport`` on: a name imported without ``as`` is private to this module and
    a consumer importing it is an error, which would trade one defect for another.

    The source name is :attr:`Table.spelled`'s where the owning module binds the word under
    another spelling, and the module itself where the word NAMES a module
    (:attr:`Table.names_a_module`) -- the same two readings ``__getattr__`` makes at runtime,
    so the checker and the runtime resolve a word to one object by construction.

    **AND IT IS THE ONE RENDERED LITERAL THAT IS A SUITE BODY RATHER THAN A STATEMENT, WHICH
    IS WHY IT HAS AN EMPTY FORM AND THE OTHER THREE DO NOT.**  :data:`SENTINEL`,
    :data:`WHERE_SENTINEL` and :data:`COUNTERPARTS_SENTINEL` each stand where a module-level
    ASSIGNMENT goes, and an empty one of those is still a statement -- ``{``/``}`` on two
    lines, ``frozenset({``/``})``, and :func:`literal`'s own ``__all__: list[str] = []``
    arm.  This one stands under ``if TYPE_CHECKING:`` in :data:`TEMPLATE`, so an empty
    answer leaves a compound statement with NO body and the file does not parse at all.

    **MEASURED, twice in one session (2026-12-02).**  ``codegen/__main__.py`` wrote a facade
    from an empty routing -- ``4921 words as a literal __all__``, ``0 words routed to 0
    owning modules`` -- and the file it wrote was::

        File "src/adcp/types/__init__.py", line 5161
            _RENAMED_COUNTERPARTS = {
            ^^^^^^^^^^^^^^^^^^^^^
        IndentationError: expected an indented block after 'if' statement on line 5152

    After that the package cannot be imported AT ALL, so every downstream step fails as
    something else: a stale-alias ``ImportError``, then a missing ``_searched``, then an
    unparseable module.  It cost three diagnostic cycles before anyone read line 5152.
    :func:`module` refuses an empty ROUTING outright and parses whatever it renders, which
    is the gate; this ``pass`` is the renderer's own half of it, because a table can route
    words through :attr:`Table.publisher_routed` alone and reach here with nothing to import
    -- a shape the routing gate passes and only this arm makes parseable.
    """
    lines: list[str] = []
    for owner, found in table.owned.items():
        for word in found:
            source = table.spelled.get(word, word)
            lines.append(f"    from {owner} import {source} as {word}")
    for word, named in table.names_a_module.items():
        parent, _, leaf = named.rpartition(".")
        lines.append(f"    from {parent} import {leaf} as {word}")
    if not lines:
        # A body and not a comment: a comment is not a statement, so a ``#:`` line here
        # would leave the ``if`` exactly as empty as the blank line did.
        return "    pass  # no word of this surface is routed to a module of ours"
    # Sorted so the block is a function of the table and not of dict order, which is what
    # lets a re-emission check say the committed facade IS this generator's output.
    return "\n".join(sorted(set(lines)))


def literal_counterparts() -> str:
    """:data:`RENAMED_COUNTERPARTS` as the statement the facade carries.

    Rendered rather than written into the template so this module's dict is the ONE source
    the generated file and ``tests/test_the_renamed_counterparts_resolve.py`` both read.
    Sorted for :func:`literal_stub_imports`' reason: the block is a function of the table and
    not of dict order, so a re-emission check can say the committed facade IS this output.
    """
    lines = ["_RENAMED_COUNTERPARTS = {"]
    for word in sorted(RENAMED_COUNTERPARTS):
        where, leaf, why = RENAMED_COUNTERPARTS[word]
        lines.append(f"    {word!r}: ({where!r}, {leaf!r},")
        lines.append(f"        {why!r}),")
    lines.append("}")
    return "\n".join(lines)


def module(names: Iterable[str], table: Table) -> str:
    """The text of ``adcp/types/__init__.py``: :data:`TEMPLATE` with all four written in.

    **AND IT IS REFUSED RATHER THAN RETURNED WHERE IT WOULD NOT PARSE, WHICH IS TWO GATES
    AND NOT ONE.**  :func:`_refuse_an_empty_routing` is asked BEFORE anything is rendered,
    because the cause of the one measured failure is upstream of this module entirely and
    the message can name it; :func:`_refuse_an_unparseable_facade` is asked of the rendered
    TEXT, because a construct nobody thought of is exactly what the first gate cannot see.
    Both are here and not in a caller so that ``codegen/__main__.py`` and
    ``scripts/regenerate_facade.py`` -- the two writers, each of which does
    ``path.write_text(module(...))`` -- are gated by the same reading, and so that neither
    can write a file this function has not already parsed.

    **A ``ValueError`` and not a ``codegen.refusal.BuildFailure``**, which is a deliberate
    choice and not an oversight.  ``BuildFailure``'s own docstring enumerates the raise
    sites §2 names ("the two instances §2 names are the two the compiler has"), so a third
    would make that sentence false in a module this one may not edit; and the three
    refusals already in this file -- :func:`owners`' missing ``_searched``, :func:`literal`'s
    non-identifier word, the sentinel check below -- are all ``ValueError`` for the same
    class of fault.  Nothing catches either type around either writer, so "the run stops on
    it" holds the same way.
    """
    for sentinel, what in (
        (SENTINEL, "list"),
        (WHERE_SENTINEL, "table"),
        (STUB_SENTINEL, "type-checking re-export block"),
        (COUNTERPARTS_SENTINEL, "renamed-counterpart table"),
    ):
        if TEMPLATE.count(sentinel) != 1:
            raise ValueError(
                f"the facade template names {sentinel} {TEMPLATE.count(sentinel)} times and "
                f"the {what} is written at exactly one place; a template carrying none would "
                "emit a surface the lookup below cannot read, which is what this generator is "
                "for"
            )
    advertised = sorted(names)
    _refuse_an_empty_routing(advertised, table)
    text = (
        TEMPLATE.replace(SENTINEL, literal(advertised))
        .replace(WHERE_SENTINEL, literal_owners(table))
        .replace(STUB_SENTINEL, literal_stub_imports(table))
        .replace(COUNTERPARTS_SENTINEL, literal_counterparts())
    )
    _refuse_an_unparseable_facade(text)
    return text


#: The documented order the facade is the LAST step of, quoted in both refusals below
#: because the message is the only place an operator reads it at the moment it matters.
#: ``docs/adapter-surface-pipeline.md`` is the runbook and
#: ``scripts/regenerate_facade.py``'s docstring is the one-line form of it.
PIPELINE = (
    "emit the tree, then `survey/adapter_surface.py --write`, then "
    "`python -m survey emit_legacy_names`, then `scripts/regenerate_facade.py` "
    "(docs/adapter-surface-pipeline.md)"
)


def _refuse_an_empty_routing(advertised: list[str], table: Table) -> None:
    """Refuse a table that routes NO word, and name the stale alias layer as the cause.

    **THE FAILURE THIS GATE EXISTS FOR IS AN ORDERING ONE AND THE MESSAGE SAYS SO.**
    :func:`owners` skips every candidate whose consult raises ``ImportError`` -- by design,
    because "a consult that raises is one word's refusal and not the run's" -- so an alias
    layer left stale against a freshly emitted tree (``_adapter.py``, ``legacy_names.py``)
    refuses not one word but ALL of them, and the table comes back empty with no raise
    anywhere.  Measured 2026-12-02: ``4921`` words advertised, ``0`` routed, and a written
    file that does not parse (:func:`literal_stub_imports` carries the traceback).

    **AND THE ORDER HAS A REAL CIRCULARITY, WHICH IS WHY THE MESSAGE NAMES THE STEPS AGAIN
    AFTER THE EMISSION.**  A ``python -m codegen --package`` run performs the facade step
    ITSELF, at the end of its own run, from a reading of the committed package -- so it
    reads the alias layer that was built against the PREVIOUS tree, and the three steps that
    rebuild that layer have not run yet.  There is no ordering of a single ``--package`` run
    that resolves it; the three steps have to be run again after it.

    The predicate is CATEGORICAL -- routes nothing at all -- and never a proportion.  A
    threshold on how few rows are too few is the sum CLAUDE.md records as unable to see one
    bad word, and ``owners`` refusing some words while routing others is its documented
    behaviour rather than a fault.
    """
    routed = sum(len(found) for found in table.owned.values())
    if routed or table.names_a_module or table.publisher_routed:
        return
    raise ValueError(
        f"the facade's routing table routes NOTHING -- 0 of the {len(advertised)} words "
        "`__all__` advertises reach an owning module, name a module of ours, or are routed "
        "by a publisher -- so `_OWNED` would be written empty and the `if TYPE_CHECKING:` "
        "block under it would have no body, which is an IndentationError and a package that "
        f"does not import at all ({len(table.refused)} words were refused by name). "
        "`codegen.facade.owners` skips every candidate whose consult raises ImportError, so "
        "the likely cause is a STALE ALIAS LAYER -- `_adapter.py` or `legacy_names.py` "
        "naming a symbol a freshly emitted tree does not bind -- which refuses every "
        f"candidate at once rather than one. Rebuild in order: {PIPELINE}. Note that a "
        "`python -m codegen --package` run performs this facade step itself, BEFORE the "
        "alias layer it reads has been rebuilt, so the last three steps have to be run "
        "again after a fresh emission"
    )


def _refuse_an_unparseable_facade(text: str) -> None:
    """Refuse rendered text Python cannot parse, which is the gate on the ARTIFACT.

    **THE SECOND GATE IS THE ONE THAT CATCHES A CONSTRUCT NOBODY THOUGHT OF.**  The first
    gate knows one cause; this one knows the only property that actually matters, and it
    knows it about the bytes that would be written.  It is the facade's own version of what
    CLAUDE.md says about reading an artifact rather than a summary of it: the three
    diagnostic cycles the empty routing cost were spent on the CONSEQUENCES of an
    unparseable file -- a stale-alias ``ImportError``, then a missing ``_searched`` -- and
    every one of them would have been one line here instead.

    ``ast.parse`` and not ``compile``: a ``SyntaxError`` (``IndentationError`` is one) is
    what an unwritable facade raises, and nothing further is learned by generating bytecode
    for 5,000 imports.
    """
    try:
        ast.parse(text)
    except SyntaxError as raised:
        offending = (text.splitlines()[raised.lineno - 1] if raised.lineno else "").strip()
        raise ValueError(
            f"the rendered facade does not parse: {type(raised).__name__} at line "
            f"{raised.lineno}, {raised.msg} -- the line is {offending!r}. Nothing is "
            "written, because a facade that does not parse makes `adcp.types` unimportable "
            "and every downstream step then fails as a DIFFERENT defect (measured: a "
            "stale-alias ImportError, then a missing `_searched`, then the unparseable "
            "module -- three diagnostic cycles for one bad line). A rendered literal that "
            "can come back EMPTY where the template puts it under a compound statement is "
            "the shape to look for; `literal` and `literal_stub_imports` each carry an "
            f"empty arm for that reason. If the table itself is empty, rebuild in order: {PIPELINE}"
        ) from raised


#: ``adcp/types/__init__.py``, verbatim but for :data:`SENTINEL`.  The facade's prose and its
#: lookup chain are that file's SUBJECT and are not derived from anything, so the template is
#: the file; what is generated is the one list.  This module's own docstring carries the
#: reading.
TEMPLATE = '''"""The generated types.

**One import path per class, and it is a DOMAIN module.**  ``docs/plan/rebuild-plan.md``
§1: a document compiles to a module at its own path under a private tree --
``core/pagination-request.json`` -> ``adcp.types._schemas.core.pagination_request`` -- and
is re-exported from a module named for its DOMAIN, which is the first segment of the
document's own path.  That module is the path a consumer uses::

    from adcp.types.core import PaginationRequest, AssetRequirements
    from adcp.types.core import AssetRequirementsJavaScript
    from adcp.types.enums import MatchType

    req = PaginationRequest.strict_validate(payload)   # the schema decides
    req = PaginationRequest(max_results=50)            # pydantic constructs
    isinstance(held, AssetRequirementsJavaScript)      # a union hands a branch back

**THE SCHEMA-DERIVED SURFACE HAS NO FLAT ROOT AND NO SECOND SPELLING.**  This module
declares no type of its own: a ``from adcp.types import PaginationRequest`` reaching a
class §1 placed at a domain would be the second path §1 forbids, and the domain in the
import is what tells a reader of application code which document a class came from
without looking it up.

**The example above is a NAMED triple and not a template, which is the sentence obeying
its own clause**: a path a consumer can type is a claim about the artifact, so only a path
that RESOLVES can be checked, and a placeholder segment is the one spelling no import can
grade (``tests_emit/test_prose_resolves.py``).

**The re-export is the class, not a copy of it.**  A domain module binds
``from ._schemas... import X as X``, so the object a consumer imports IS the one the
private module built and the one ``strict_validate`` validates into -- ``isinstance``
against a branch imported from here is true, and there is no second ``__adcp_schema__``
to keep in agreement.

**WHAT IS EXPORTED, which §1 fixes and the compiler derives**: every document ROOT, every
union BRANCH and every type ALIAS.  Not every class the tree declares -- an inner shape
stated once by one document is reached through the field whose annotation names it, and a
surface exporting all of them would make ``core.Status`` mean one of fourteen things.  Not
the per-module ``strict_validate`` helper either; a caller reaches one through its class.

**The reading a consumer can re-derive, so none of the above has to be trusted**:
``pkgutil.iter_modules`` over ``adcp.types`` returns the private children ``_base``,
``_runtime`` and ``_schemas``, the two public modules named below, and one module per
domain -- and each domain module's own ``__all__`` is its names as a literal list.  Over
bundle 3.2 that is 23 domains carrying 1,951 names, each resolving at exactly one of them.

**The domain modules are GENERATED from the same walk as the classes**
(``codegen/emit.py``'s ``domain_modules``), so a document added upstream appears in its
domain with nothing edited.  **AND SO IS THIS FILE** (``codegen/facade.py``): it still
names no type, and the four literals it carries -- ``__all__``, the owner table, the
``if TYPE_CHECKING:`` re-export block and the renamed-counterpart rows -- are written by a
generator and never by hand.

**WHAT IT DOES CARRY IS THE FLAT COMPATIBILITY SURFACE, and it is LAZY by necessity and
not by taste.**  An eager star import here would import every domain module -- and through
them ``adcp.types._schemas`` -- while this package's own body runs, which is before
``tests/conftest.py`` can put a fresh tree in front of ``__path__``.  Measured: the suite
then reports "the generated half of adcp.types is already bound outside the fresh tree"
and grades the committed artifact instead (``tests/fresh.py``).  So nothing under this
package is imported until a name is asked for.

**AND A FLAT WORD IS A NAME AND NEVER A SECOND TYPE.**  Every layer hands back the object
it itself re-exported, so the flat spelling and the domain module's own are ONE object --
``adcp.types.BrandRef is adcp.types.core.BrandReference`` -- and ``isinstance`` holds
across both.  Nothing is declared here, so reading 6's count of declarations does not
move.  ``BrandRef`` is the case worth naming: it is a word upstream spells differently
from ours, so the pair shows the flat surface carrying upstream's word onto our class
rather than restating one name twice.

**THE LOOKUP ITSELF IS ``adcp.types._lookup``, WHICH IS A MODULE AND NOT TEXT IN A
STRING.**  :func:`__getattr__` below screens the dunders and delegates to it.  The owner
table's fast path, the ordered walk over the layers behind it, and the screen every one of
their answers passes are that module's -- where mypy, ruff and a test can reach them,
which is what a consult of a module deleted sixteen days earlier evaded when they were
229 lines inside a generator's string.  That module's own docstring carries the
arrangement; ``docs/guide/6-the-package.mdx`` §6.1.3 carries the consult order, what each
layer is the authority for, and why the emitted surface is not asked first.

**AND ONE WORD NAMES ONE SUBJECT, WHICH IS THE CLAUSE §1 LEAVES UNSAID** (the owner's
ruling of 2026-11-18).  ``docs/plan/rebuild-plan.md`` §1 forbids one CLASS reached at two
paths and says nothing about one WORD standing for two subjects -- so the rule this
namespace needs is its converse: **where two subjects answer to one word, the SCHEMA
subject owns the short flat name and the OpenAPI-derived one is reachable only at its own
module path.**  ``adcp.types.registry`` is that module and the only one behind this
namespace whose classes no bundle document states: it is generated from an OpenAPI spec by
``make regenerate-registry``, so it is VENDORED rather than compiled, and it does not
compete for a word a document's class or the SDK's own ``adcp.core`` already carries.
``adcp.types._lookup.decided`` is the screen, and it is said at EVERY layer rather than at
one: a fix that depends on the order the layers are consulted in is undone by the next
layer that is added.  A vendored word still resolves at ``adcp.types.registry``'s own
path, which is what makes the screen a loss of a SPELLING and never of a type.

**AND THE SDK'S OWN HAND-WRITTEN WORDS ARE ON THIS SURFACE AND ADVERTISED, WHICH IS THE
OTHER HALF OF THAT RULING** (the owner, 2026-11-18, on ``Protocol``): *"it just doesn't
belong to types as that is not a type.  It kinda is, but... not from the emitted
surface... or should we just blend it in?  It kinda belongs there, it is being used, and
the fact that the schema doesn't say it doesn't mean that we shouldn't use the enum in the
SDK."*  **Blend it in.**  The line this turns on is not "does a document state it" but
WHOSE OUTPUT it is: ``adcp.types`` may hold a hand-written type the SDK needs, and what it
may not hold is **another generator's output** -- which is the whole of why
``adcp.types.registry``'s words lose a contested spelling above and these do not.
``adcp.types._lookup.sdk_words`` is the set, DERIVED from ``adcp/types/core.py``'s
``X as X`` block and never listed, so a word that moves out of ``adcp.core`` leaves this
surface with nothing edited.  ``Protocol`` is the one to read: it is the TRANSPORT selector
``adcp/server/translate.py`` imports, and it is neither ``enums/adcp-protocol.json``'s
domain enumeration nor ``typing.Protocol``.

Two modules are public and are not domains, because what they hold has no document to
bind -- so neither has a domain a surface could give it, and neither waits on one.

``adcp.types.constraints`` names a constrained type once (D5): a type derived from a
CONSTRAINT belongs to no document.

``adcp.types.envelopes`` carries a base for a repeated envelope the bundle spells
more than one way (``codegen/lower/envelope.py``).  A base there is a type to
PROGRAM AGAINST and not an authority on acceptance: it carries no
``__adcp_schema__``, nothing grades it, and the concrete class for a document -- the
one ``strict_validate`` runs -- is what decides whether a payload is valid.  The
documents of such a family do not agree about that, which is why no single schema
reference could stand for all of them.
"""

#: **EVERY WORD THIS NAMESPACE BINDS, AS A LITERAL** (the owner's ruling of 2026-11-19,
#: "generate, don't derive"; ``codegen/facade.py`` is the generator and
#: ``docs/guide/6-the-package.mdx`` §6.2.2 is the reasoning).  Written out rather than
#: computed on access because **no static analyser can evaluate a ``__getattr__`` branch**:
#: an IDE, a linter, mypy, a doc generator and ``from adcp.types import *`` resolution all
#: read ``__all__`` expecting a LITERAL, and none of them runs the module.  What is
#: concatenated is every PUBLISHER's own literal ``__all__`` -- the root modules that
#: declare one, enumerated from disk and read with ``ast`` -- so the generator imports
#: nothing and can still write a repaired surface on a tree whose package does not import.
#
# **THE ONE TOP-LEVEL IMPORT THIS FACADE MAKES, and it is a constant rather than a module.**
# Everything else is imported lazily inside the lookup, which is what makes
# ``import adcp.types`` cheap; ``TYPE_CHECKING`` is ``False`` at runtime and costs the
# ``typing`` import that ``adcp`` has already paid for by the time this module is reached.
from typing import TYPE_CHECKING

__ALL__


#: **WHERE EACH WORD LIVES, AS A LITERAL -- so resolving one name imports ONE module**
#: (the owner's ruling of 2026-11-19; ``codegen/facade.py`` for the generator).  Keyed on
#: the MODULE and carrying its words, which is ``adcp/__init__.py``'s own ``_LAZY_MODULES``
#: shape: a reader sees the ownership rather than 6,000 unrelated pairs, and the inversion
#: below is the same one that module does.
#:
#: The rows are the CHAIN's own answers, read once per build by ``codegen.facade.owners``
#: through :func:`_searched`.  So the table decides nothing: it is a faster route to the
#: object that function already returns, and a word it does not carry takes the slow route
#: and gets the same answer.  Measured on this tree: ``adcp.Product`` went from 4.93 s and
#: 148 MB to 0.57 s and 46 MB, with ``import adcp`` and ``import adcp.types`` unmoved.
__WHERE__

#: The table inverted, which is how a word is looked up.  Built at import for
#: ``adcp/__init__.py``'s reason -- "cheap, strings only" -- and measured: the literals and
#: this inversion cost ``import adcp.types`` about 1.7 MiB and no time that can be told from
#: noise, against the 4.4 s and 130 MiB they take off the first access.
_WHERE: dict[str, str] = {word: module for module, words in _OWNED.items() for word in words}

# **THE TYPE CHECKER SEES THE SURFACE HERE AND NOWHERE ELSE** (`CLAUDE.md`'s import
# architecture: "the runtime `__getattr__`/`__dir__` live under `if not TYPE_CHECKING:` so
# type checkers see the surface only via the explicit `TYPE_CHECKING` re-export block -- a
# typo'd import is flagged, not silently typed as `object`").  One real import per published
# word, written by `codegen.facade.literal_stub_imports` from the same `_OWNED`/`_SPELLED`
# tables the lookup routes through, so the checker and the runtime resolve a word to one
# object by construction rather than by two lists staying in step.
#
# Without it every name of this surface is a VARIABLE to mypy and
# `def f(x: adcp.types.ReportingReceipt)` is "Variable ... is not valid as a type" -- 107
# such errors over `tests/type_checks/`, with 49 `attr-defined` consequences.
if TYPE_CHECKING:
__STUB_IMPORTS__

#: **A VENDORED WORD WHOSE CORE-SCHEMA SUBJECT IS EMITTED UNDER A DIFFERENT SPELLING**, with
#: the evidence for every row beside it in ``codegen.facade.RENAMED_COUNTERPARTS``.  Written
#: into this file rather than kept in the generator alone because the table is DATA a gate
#: has to range over (``tests/test_the_renamed_counterparts_resolve.py``), and a table that
#: lived only inside a generator's template string could be read by no test and would rot
#: into an allowlist.  ``adcp.types._lookup.renamed_counterpart`` is the only reader.
__RENAMED_COUNTERPARTS__


def _searched(name: str) -> object:
    """The CONSULT CHAIN, which is ``adcp.types._lookup.searched``.

    Bound here under this name because it is the authority two readers ask the PACKAGE for:
    ``codegen.facade.owners`` derives the table above from it -- a table built through the
    table it replaces would confirm its own rows, and a wrong one would survive every
    regeneration -- and ``tests/test_one_name_one_module.py`` grades every row against its
    answer.  One line keeps that spelling true while the chain itself lives in a module a
    checker and a linter can read.

    Imported on the CALL and not at module scope, for :func:`__getattr__`'s reason:
    ``import adcp.types`` has to stay cheap.  The fromlist is on the LEAF module and not on
    this package, so the ``hasattr`` on the parent that would re-enter :func:`__getattr__`
    and recurse is never performed.
    """
    from adcp.types._lookup import searched

    return searched(name)


# **AND THE RUNTIME LOOKUP IS HIDDEN FROM THE CHECKER, which is the second half of the
# block above.**  A module-level `__getattr__` is a catch-all mypy will answer ANY name
# with, so a typo'd import types as `object` and passes; under this guard the re-export
# block is the only surface a checker sees and an unknown name is an error.  `_searched`
# stays at module scope deliberately -- it is this module's own code and checking it is
# wanted.
if not TYPE_CHECKING:

    def __getattr__(name: str) -> object:
        """A word of the flat surface, resolved by ``adcp.types._lookup``.

        **THE DUNDER SCREEN IS HERE AND NOTHING ELSE IS**, and that split is the only thing
        this function decides.  A dunder probe -- ``__path__`` during a partial import,
        ``__wrapped__``, ``__bases__`` -- must stay an ``AttributeError`` and must not
        import anything to answer one, so it is refused ABOVE the delegation.  Everything
        else is ``adcp.types._lookup``'s: the owner table's fast path, the ordered walk over
        the layers behind it, and the screen every one of their answers passes.

        **``__all__`` IS NO LONGER THE EXCEPTION TO THIS LINE**, which is the ruling of
        2026-11-19 arriving here: it is a literal above, so the attribute is BOUND and this
        function is never asked for it.  What stood here was a branch that rebuilt the union
        of the layers' advertisements per access -- 4.88 s cold, 0.065 s warm -- and what
        the ruling turns on is that no static analyser can evaluate a branch at all.
        """
        if name.startswith("__"):
            raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
        from adcp.types._lookup import resolve

        return resolve(name)

    def __dir__() -> list[str]:
        """This package's own names plus every word :data:`__all__` advertises.

        **READ OFF ``__all__`` AND NOT RE-DERIVED, WHICH IS THE OTHER HALF OF THE 2026-11-19
        RULING.**  This function used to union the same layers the ``__all__`` branch of
        :func:`__getattr__` did, from the same modules, in the same shape -- so with one of
        the two written out and the other still computing, the only thing keeping them equal
        would have been that the two expressions happened to stay the same.  A namespace
        that advertises one set to ``dir()`` and another to ``__all__`` is the defect one
        level up from the one that ruling fixes, and it would be silent.  One statement, two
        readers.

        ``set(globals())`` is the half ``__all__`` does not carry and must not: these are
        this module's OWN names -- the lazy facade's helper and its dunders -- and they are
        what ``dir()`` owes a reader of this module while ``__all__`` is the compatibility
        surface's export set.  Tab completion wants both; ``from adcp.types import *`` wants
        only the second.
        """
        return sorted(set(globals()) | set(__all__))
'''
