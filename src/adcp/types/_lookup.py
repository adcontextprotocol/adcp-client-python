"""THE FLAT SURFACE'S CONSULT CHAIN, as a module of the package rather than text in a string.

:func:`adcp.types.__getattr__` is three lines and delegates here.  Everything that decides
WHICH OBJECT a flat word names lives in this file: the routing table's fast path
(:func:`resolve`), the ordered walk over the layers behind it (:func:`searched`), and the
screen every one of their answers passes (:func:`decided`).

**WHY IT IS A FILE.**  This code was 229 lines inside ``codegen/facade.py``'s ``TEMPLATE``
-- a triple-quoted string the generator copies into ``adcp/types/__init__.py`` after four
substitutions.  The output was type-checked; **the source a developer edits was not**, and
neither mypy nor ruff nor an import could reach it.  What that cost is measured and is this
module's reason for existing: ``src/adcp/types/_restored.py`` was deleted at ``ea2a58cf1``,
the generator's own ``LAYERS`` dropped the row and said so in a comment, and the TEMPLATE
went on consulting it for sixteen days.  Nothing raised, because :func:`layer`'s shim arm
means **an absent layer is one fewer consult and never an error** -- so the only way to see
a dead row was to read the string, and a reader of the string had no checker, no linter and
no test standing behind them.  Deleting the row is now an ordinary edit to an ordinary
file, and ``tests/test_the_lookup_chain_consults_live_modules.py`` is what says the rest of
them are real.

**THE ORDER IS :data:`CONSULTED` AND NOTHING ELSE READS A LAYER.**  The walk is a loop over
that tuple, so the order a reader sees is the order the chain uses, and a layer added or
dropped is one row.  Each layer carries its own reason beside it below.
``docs/guide/6-the-package.mdx`` §6.1.3 is the long form: what each layer is the authority
for, why the emitted surface is not asked first, and why the screen is said at every layer
instead of being settled by the order.

**THE FOUR GENERATED LITERALS STAY IN THE FACADE'S OWN TEXT AND ARE READ FROM HERE**
(:class:`_Generated`).  ``__all__``, the owner table, the ``if TYPE_CHECKING:`` re-export
block and the renamed-counterpart rows are what ``codegen/facade.py`` writes, and they
belong in the module they describe: a static analyser reads ``adcp.types.__all__``
expecting a literal and does not run anything, which is the whole reason that list is
written out.  This module is the half that is hand-written, and the two meet at one
``Protocol``.
"""

from __future__ import annotations

import importlib
from types import ModuleType
from typing import NamedTuple, Protocol, cast

#: The package whose flat surface this chain resolves.  Spelled out rather than taken from
#: ``__name__``: this module is a leaf of that package, so ``__name__`` names the leaf, and
#: every path below is the PACKAGE's.
PACKAGE = "adcp.types"

#: The one module behind this namespace whose classes no bundle document states.
#: ``adcp.types.registry`` is generated from an OPENAPI spec by ``make regenerate-registry``,
#: which is why it is VENDORED rather than compiled and why the owner's ruling of 2026-11-18
#: keeps it out of the competition for a short word.  Compared against the module a class was
#: DEFINED in and never against the layer that handed the class over: ``registry`` itself
#: imports ``RegistryBaseModel`` from ``adcp.types.base``, so a word that reaches this
#: namespace THROUGH ``registry`` is not thereby the vendored module's subject.
VENDORED = f"{PACKAGE}.registry"

#: Returned by ``getattr`` where an attribute is absent, so a layer that binds ``None`` is
#: distinguished from a layer that binds nothing.
MISS = object()


class Layer(NamedTuple):
    """One layer of the chain: the module to consult, and what its absence may stand in for.

    ``absent`` is the set of module names whose ``ModuleNotFoundError`` :func:`layer` may
    answer with a shim, and it is NOT simply ``(module,)`` for all of them.  The distinction
    is load-bearing and was bought with a measured outage: ``ModuleNotFoundError`` is raised
    both when the layer itself is missing and when something the layer IMPORTS is missing, so
    a bare ``except`` answers a broken inner import with an empty surface and no error
    anywhere.  Measured (``adcp-client-python-3wbx``): a wrong relative prefix inside
    ``_flat`` silently took all 738 upstream-word bindings and the 3,699-name surface with
    it, and it was found by reading this clause rather than by any failure.

    ``shim`` is what the stand-in binds, as pairs rather than a dict so a layer's row is a
    constant: a reader of the layer asks it for ``__all__``, and an absent layer has to
    answer that with an empty one rather than with an ``AttributeError`` about the shim.
    """

    #: the dotted path ``importlib.import_module`` is handed
    module: str
    #: the module names whose absence this layer's shim may stand in for
    absent: tuple[str, ...]
    #: what the shim binds, where the layer is absent
    shim: tuple[tuple[str, object], ...]


#: **THE ADAPTER TABLE**, keyed on the DOCUMENT and the word that document gives.
#: ``survey/adapter_surface.py``'s output for the flat names upstream's own kept machinery
#: writes at module scope and their generator never reached -- union-branch disambiguations,
#: the inner nodes of a document, a union they flattened.  Asked FIRST of the layers, so no
#: word it decides can be overridden below.
#:
#: Its absence is tolerated because it is GENERATED from a run that has upstream's wheel to
#: measure against: a tree that has emitted its classes and not yet generated the adapter
#: must still import.  Measured without this: the generating run's own census cannot resolve
#: a single flat name -- every pair reports ``ModuleNotFoundError`` instead of
#: ``AttributeError``, the demand reads EMPTY, and the instrument writes an empty adapter
#: over a full one.
ADAPTER = Layer(
    module=f"{PACKAGE}._adapter",
    absent=(f"{PACKAGE}._adapter",),
    shim=(("__all__", []),),
)

#: **EVERY WORD THIS COMPILER ITSELF EMITTED** -- ``codegen/emit.py``'s cross-domain
#: consolidation of the 23 per-domain aggregators, emitted from the same ``Emitted.surface``
#: record they are and compared byte for byte like them.
#:
#: **CONSULTED AFTER THE ADAPTER, AND IT IS THE ONE LAYER THAT CAN BE REACHED WITHOUT A
#: TABLE -- WHICH IS WHY IT IS ALSO THE ONE THAT MUST NOT BE REACHED FIRST.**  Every other
#: layer answers from a row somebody derived, so each can be asked which row decided a word;
#: this one answers from the walk itself and therefore holds a word for every word the walk
#: emitted.  Reached first it would answer for words the layers around it are the authority
#: for, and a decision a table recorded would be overridden by a namespace that never knew
#: the decision existed.
#:
#: A word two domains publish is NOT here, and that is the module declining rather than this
#: chain choosing: ``_flat.__adcp_ambiguous__`` names the word and its domains, and
#: :func:`searched`'s closing error -- which says the generated surface is a DOMAIN module
#: -- is the true answer for a word whose document the caller has not named.
FLAT = Layer(
    module=f"{PACKAGE}._surface._flat",
    # TWO names, and the second is the parent package: ``_flat`` is reached through
    # ``_surface``, so a tree that has not run the compiler is missing the package and not
    # only the module, and a shim that tolerated one name would raise on the other.
    absent=(f"{PACKAGE}._surface._flat", f"{PACKAGE}._surface"),
    shim=(("__all__", []), ("__adcp_ambiguous__", {})),
)

#: **UPSTREAM'S PUBLISHED WORD FOR A CLASS OUR WALK NAMES DIFFERENTLY.**
#: ``survey/emit_legacy_names.py``'s output: upstream's 9.6.1 wheel published a word, our
#: compiler names the same subject from its document and arrives at another, and the module
#: binds theirs to ours.  Every row is resolved by the pointer both sides carry, else the
#: field-and-required signature, else the probe in ``survey/name-decisions-9.6.1.json`` --
#: never by spelling.
#:
#: It declares no class and changes no accepted set, which is what lets it be reached late
#: and still be correct: an alias is a second spelling of one object.
LEGACY_NAMES = Layer(
    module=f"{PACKAGE}.legacy_names",
    absent=(f"{PACKAGE}.legacy_names",),
    shim=(("__all__", []),),
)

#: **UPSTREAM'S OWN MODULE PATH, BECAUSE A WORD BOUND THERE AND NOT HERE IS ONE SURFACE
#: ANSWERING TWO WAYS.**  ``adcp.types.aliases`` exists at upstream's path so their kept
#: machinery's module-scope ``from adcp.types.aliases import <Name>`` resolves.  It was not
#: in this chain, so 23 of its words resolved at ``adcp`` and at ``adcp.types.aliases`` and
#: RAISED at ``adcp.types`` -- and the one place that bit was a FUNCTION-scope
#: ``from adcp.types import SyncCreativeResult`` in ``adcp/server/_creative_batch.py``,
#: which no import error and no collection error can show you because it waits for a caller.
#:
#: **ASKED LAST OF THE LAYERS, AND THAT IS WHAT MAKES IT SAFE RATHER THAN TIDY.**  Measured
#: over its 127 words against the layers above: 103 already resolve to the SAME object, 23
#: resolve nowhere and are what this row adds, and exactly ONE -- ``AuthorizedAgent`` --
#: resolves above to a different subject.  Reached last, that word keeps the class it already
#: had: a public word changing meaning while staying importable is the outcome
#: ``docs/plan/rebuild-plan.md`` §4 calls the worst available, and a layer that can only ADD
#: a spelling cannot cause one.
#:
#: It is NOT in :data:`NOT_ROUTED`: asking for the attribute ``aliases`` reaches this consult,
#: finds no ``aliases`` attribute ON the aliases module, and falls through to the submodule
#: import at the end of :func:`searched`, which is where that name has always been answered.
ALIASES = Layer(
    module=f"{PACKAGE}.aliases",
    absent=(f"{PACKAGE}.aliases",),
    shim=(("__all__", []),),
)

#: **THE ORDER, AND THE ONLY STATEMENT OF IT.**  :func:`searched` is a loop over this tuple,
#: so there is no second place the order could be written and no way for the two to disagree.
#: Asked in this order so a layer reached later can only ADD a spelling and never change one:
#: ``TaskStatus`` is the word that proves it -- upstream's has five members and ours, from
#: ``enums/task-status.json``, has nine, and :data:`FLAT` is reached before
#: :data:`LEGACY_NAMES`, so the flat word stays the DOCUMENT's enumeration and upstream's
#: stays at ``adcp.types.core.TaskStatus``.
#:
#: **``_restored`` WAS A FIFTH ROW AND ITS ABSENCE IS THE POINT.**
#: ``src/adcp/types/_restored.py`` was deleted at ``ea2a58cf1`` and the TEMPLATE this module
#: replaces consulted it TWICE: once for ``restored.STATED``, ahead of the routing table, and
#: once as a layer.  Measured live before the delete: ``_restored_module()`` answered with a
#: synthesised stand-in whose ``__file__`` is ``None`` and whose ``STATED`` is ``{}``, so
#: ``if name in restored.STATED`` could never fire and the layer consult could never match.
#: 39 lines for a module that does not exist, costing one import and two misses on every
#: lookup that reached them.  The word the layer existed to serve,
#: ``MEDIA_BUY_LEGACY_STATUS_VALUES``, is served by :data:`LEGACY_NAMES` -- measured, a
#: ``frozenset`` of six, before and after.
CONSULTED: tuple[Layer, ...] = (ADAPTER, FLAT, LEGACY_NAMES, ALIASES)

#: Where the SDK's own hand-written words are re-exported (``adcp/types/core.py``'s
#: ``X as X`` block) and where they are DEFINED.  :func:`sdk_words` is the set, derived from
#: the two by identity; neither import is guarded, because both are hand-written files of
#: this distribution and a tree missing one is broken rather than ungenerated.
SDK_SURFACE = f"{PACKAGE}.core"
SDK_SOURCE = "adcp.core"

#: The compiler's own ``_surface`` package, walked by :func:`domain_paths` for the DOMAIN
#: names.  Derived and never listed: a domain added upstream is a directory the compiler
#: writes, and the public path for it is that domain's own module of this package.
SURFACE = f"{PACKAGE}._surface"

#: The submodules :func:`resolve` must NOT answer, so the import system goes on to import
#: them.  Both are compatibility layers of the package and each is reached by
#: ``importlib.import_module`` above rather than by an attribute, and answering here would
#: re-enter ``adcp.types.__getattr__`` through the fromlist ``hasattr`` and recurse until the
#: stack ends.
#:
#: ``_restored`` was a third entry and went with the module: a name that cannot be imported
#: has no submodule import for this screen to make way for, and the final branch of
#: :func:`searched` already declines every word starting with an underscore.
NOT_ROUTED = ("_adapter", "legacy_names")


class _Generated(Protocol):
    """The literals ``codegen/facade.py`` writes into ``adcp/types/__init__.py``'s text.

    **READ OFF THE PACKAGE AND NOT PASSED IN, BECAUSE :func:`searched` IS ASKED FOR A WORD
    AND NOTHING ELSE.**  ``codegen.facade.owners`` calls it to derive the owner table FROM
    the chain -- a table built through the table it replaces would confirm its own rows, and
    a wrong one would survive every regeneration -- and
    ``tests/test_one_name_one_module.py`` calls it to grade every row against the chain's own
    answer.  Both hand it one name, so the counterpart table :func:`decided` needs cannot
    arrive as an argument.

    **A ``Protocol`` RATHER THAN A BARE ``ModuleType``, SO THE CONTRACT IS CHECKED.**  The
    generator writes four statements and this is the declaration of what they must be; a
    ``getattr`` would have made both sides ``Any`` and left the agreement untestable, which
    is the arrangement this whole module exists to stop.
    """

    #: word -> the module that OWNS the object it names, inverted from ``_OWNED``
    _WHERE: dict[str, str]
    #: word -> the attribute its owning module binds it under, where that is not the word
    _SPELLED: dict[str, str]
    #: word -> the MODULE of ours the word itself names, for the 902 upstream published
    _NAMES_A_MODULE: dict[str, str]
    #: vendored word -> (module, leaf, the evidence), for a counterpart spelled otherwise
    _RENAMED_COUNTERPARTS: dict[str, tuple[str, str, str]]


#: The facade, memoised.  Resolving one word reads three of the four literals, and
#: ``import_module`` on an imported package is a ``sys.modules`` lookup -- so this saves
#: nothing dramatic and keeps the hot path a plain attribute access, which is what the
#: TEMPLATE's module globals were.
_generated: _Generated | None = None


def generated() -> _Generated:
    """``adcp.types``, as the four literals this chain routes through.

    Imported here and never at this module's own scope: ``adcp.types`` imports THIS module
    on its first attribute miss, so a module-scope import would be a cycle, and the facade's
    literals are bound by then in every case that reaches the chain.
    """
    global _generated
    if _generated is None:
        _generated = cast("_Generated", importlib.import_module(PACKAGE))
    return _generated


def consulted() -> tuple[str, ...]:
    """Every module this chain imports BY NAME, which is the population a gate ranges over.

    **BUILT FROM THE CONSTANTS THE CHAIN'S OWN CODE READS, never from a second list.**  A
    gate that restated the list would be exactly the hazard that let ``_restored`` survive:
    the generator's own layer list dropped that row, the TEMPLATE did not, and the two
    statements of one list disagreed with only the unchecked one being consulted.  Here a
    layer removed from :data:`CONSULTED` leaves this answer in the same edit -- and the
    generator reads THIS, through ``codegen.facade.layers()``, so there is no second list
    left to disagree with.

    The ``absent`` names are included as well as the module itself, because they are the set
    whose absence :func:`layer` is allowed to SWALLOW -- which is the class of module a count
    or an import test cannot otherwise see.
    """
    found: list[str] = []
    for which in CONSULTED:
        found.append(which.module)
        found.extend(which.absent)
    found.extend((SURFACE, SDK_SURFACE, SDK_SOURCE))
    return tuple(dict.fromkeys(found))


def layer(which: Layer) -> ModuleType:
    """``which``'s module, or an empty stand-in where that module is ABSENT.

    **AN ABSENT LAYER IS ONE FEWER CONSULT AND NEVER A RAISE.**  Four of the layers are
    GENERATED -- by the compiler, by ``survey/adapter_surface.py``, by
    ``survey/emit_legacy_names.py`` -- so a tree that has emitted its classes and not yet run
    one of those generators must still import, and the degradation that is correct is "no
    extra flat name".  Measured when it was not so: the first consult was unconditional, it
    raised ``ModuleNotFoundError``, and ``__all__`` advertised 4,270 words of which not one
    resolved.

    **AND ONLY THE NAMES THE LAYER STANDS FOR ARE TOLERATED**, which is :class:`Layer`'s own
    clause: a missing name INSIDE the layer must still raise, or a stale layer answers as an
    empty one.
    """
    try:
        return importlib.import_module(which.module)
    except ModuleNotFoundError as missing:
        if missing.name not in which.absent:
            raise
        shim = ModuleType(which.module)
        for attr, value in which.shim:
            setattr(shim, attr, value)
        return shim


def resolve(name: str) -> object:
    """A word of the flat surface, routed to the one module that owns it.

    **THE TABLE FIRST AND THE CHAIN BEHIND IT** (the owner's ruling of 2026-11-19,
    ``adcp-client-python-690v``).  ``_OWNED`` says which module owns ``name``, so this
    imports that module and takes that attribute -- one module and not 1,327.
    :func:`searched` is the authority: the table is generated FROM it, a word with no row
    goes to it, and a row that cannot be honoured on this tree goes to it too.

    Three things cannot be reached through a row and are not meant to be.  A
    :data:`NOT_ROUTED` submodule is refused here; a dunder is refused by
    ``adcp.types.__getattr__`` before this module is even imported; and a word whose owning
    module is genuinely undecidable is refused by the GENERATOR, which reports it rather than
    guessing and leaves it to resolve through the chain exactly as it did before.
    """
    if name in NOT_ROUTED:
        # Not routed, so that the import system goes on to import the SUBMODULE.
        raise AttributeError(f"module {PACKAGE!r} has no attribute {name!r}")
    tables = generated()
    owner = tables._WHERE.get(name)
    if owner is not None:
        try:
            # **SCREENED LIKE EVERY OTHER LAYER, AND THIS ROUTE WAS THE ONE EXCEPTION.**
            # :func:`decided`'s screen is "said at EVERY layer rather than at one", and this
            # fast path -- the generated routing table, which is the route a vendored word
            # actually takes -- returned unscreened.  Measured:
            # ``decided('Role', registry.Role)`` answered ``AdCPProtocol`` while
            # ``adcp.types.Role`` answered the vendored enum, because the lookup never
            # reached the screen.  Five rows of the counterpart table were inert for exactly
            # this reason.
            held = importlib.import_module(owner)
            return decided(name, getattr(held, tables._SPELLED.get(name, name)))
        except (ImportError, AttributeError):
            # **A ROW THAT CANNOT BE HONOURED FALLS THROUGH AND DOES NOT RAISE.**  The table
            # is written against the tree beside it, so a tree whose compiler has not been
            # re-run -- or a module edited by hand -- can carry a row whose module or
            # attribute is gone.  The chain decides whether the word resolves at all, so the
            # degradation that is correct is "the slow route", never "a word that used to
            # resolve now raises".  Staleness is graded as staleness by
            # ``tests/test_one_name_one_module.py``, which is where a reader can act on it.
            pass
    owner = tables._NAMES_A_MODULE.get(name)
    if owner is not None:
        try:
            return importlib.import_module(owner)
        except ImportError:
            pass
    return searched(name)


def searched(name: str) -> object:
    """The flat word resolved through the LAYERS, in :data:`CONSULTED`'s order.

    **THIS IS THE AUTHORITY AND THAT IS WHAT MAKES THE TABLE SAFE** (the owner's ruling of
    2026-11-19).  ``codegen.facade.owners`` calls THIS function and never ``getattr`` on the
    package, because a table built through the table it is replacing would confirm its own
    rows.  Its absence is a refusal there and not a fallback to ``getattr``, which is
    measured: the IMPORT SYSTEM binds a submodule as an attribute of its package, so
    ``getattr`` answers for a word the package has already imported and ``__getattr__`` is
    never reached -- on the bootstrap run of 2026-11-19, **13 words took the import system's
    answer instead of the chain's**.

    ``AttributeError`` for anything no layer decides, because that is what
    ``from adcp.types import X`` must raise for a name with no subject: an error a reader can
    act on rather than a class that silently is not theirs.

    The :data:`NOT_ROUTED` and dunder screens are not repeated here -- :func:`resolve` and
    ``adcp.types.__getattr__`` run them before this function, and the generator's candidate
    set excludes the same words.
    """
    for which in CONSULTED:
        try:
            found = getattr(layer(which), name)
        except AttributeError:
            continue
        return decided(name, found)

    # **THE SDK'S OWN HAND-WRITTEN WORDS, WHICH NO GENERATOR CAN REACH AND WHICH THE ONE
    # THAT DID REACHED BY ACCIDENT** (the owner's ruling of 2026-11-18).  ``adcp.core`` is
    # the SDK's own types, re-exported at the ``core`` domain path in the ``X as X`` form and
    # deliberately out of that module's ``__all__`` -- which is the COMPILER's export set and
    # no place for a name with no document.  So no layer above was asking this namespace's
    # own question.
    #
    # ASKED AFTER THE LAYERS, for the reason :data:`ALIASES` is: it can only ADD a spelling.
    # Membership and not ``.get() is not None``, because one of these words is DATA
    # (``DEFAULT_MAX_RESPONSE_BYTES``, an ``int``) and a lookup that reads a value to decide
    # whether a word is bound answers wrongly for whichever datum is falsy next.
    sdk = sdk_words()
    if name in sdk:
        return decided(name, sdk[name])

    # **AND A SUBMODULE OF OURS IS THE IMPORT SYSTEM'S OWN THIRD STEP, which a lazy facade is
    # the one kind of package that has to perform for itself.**  ``from M import N`` imports
    # ``M``, takes ``N`` as an attribute, and FAILING THAT imports the submodule ``M.N``.  On
    # an ordinary package the third step is reached because the first two raise; here
    # ``__getattr__`` answers in their place, so an unqualified ``adcp.types.aliases`` raised
    # although ``import adcp.types.aliases`` resolves -- the module was on disk and nothing
    # but the facade stood between them.
    #
    # :data:`NOT_ROUTED` is excluded and keeps its own reason: those words decline so the
    # import system goes on to import them, and answering here would re-enter
    # ``adcp.types.__getattr__`` through the fromlist ``hasattr`` and recurse until the stack
    # ends.
    if not name.startswith("_") and name not in NOT_ROUTED:
        try:
            return importlib.import_module(f"{PACKAGE}.{name}")
        except ImportError:
            pass

    raise AttributeError(
        f"module {PACKAGE!r} has no attribute {name!r}; the generated surface is "
        f"adcp.types.<domain> and the upstream spellings are this namespace's -- see "
        f"docs/migration-from-upstream.md for a name with no document behind it"
    )


def decided(name: str, value: object) -> object:
    """``value``, unless it is the VENDORED module's class for a word a DOMAIN path owns.

    **ONE WORD, ONE SUBJECT, AND THE SCHEMA'S OWNS IT** -- the owner's ruling of 2026-11-18.
    Where ``adcp.types.registry`` and a document's class (or the SDK's own ``adcp.core``,
    re-exported at the ``core`` domain path) answer to one word, the flat spelling is the
    schema subject's and the word still resolves at ``adcp.types.registry``'s own path.

    **SAID AT EVERY LAYER AND NOT AT ONE, WHICH IS WHY IT IS NOT AN ORDERING.**  A contested
    word is offered by MORE THAN ONE layer, so moving a single consult ahead of another
    settles the words that layer happened to offer and leaves the rest -- and a layer below
    re-opens whichever it settled.  Screening what a layer ANSWERS covers every layer that
    exists and every one that is added.

    It costs nothing for a word nothing vendored answers: the first line is a ``__module__``
    comparison, and :func:`domain_subjects` is reached only for a word this chain is about to
    answer with the vendored module's own class.
    """
    if getattr(value, "__module__", None) != VENDORED:
        return value
    owned = domain_subjects((name,)).get(name)
    if owned is not None:
        return owned
    # **AND THE COUNTERPART UNDER ANOTHER SPELLING**, which the same-word reading above
    # cannot reach: vendored words whose subject the core schema emits under a DIFFERENT
    # name.  ``codegen.facade.RENAMED_COUNTERPARTS`` carries the row and its evidence.
    renamed = renamed_counterpart(name)
    return value if renamed is None else renamed


def renamed_counterpart(name: str) -> object | None:
    """The core-schema class a vendored word's subject is emitted as, under ANOTHER spelling.

    :func:`decided`'s own screen asks whether a domain path owns THE SAME WORD.  It cannot
    see a counterpart spelled differently -- ``AdagentsAuthorizationType`` against
    ``core.registry_event``'s ``AuthorizationType`` -- so a declared table carries those,
    with the evidence for each row beside it in ``codegen/facade.py``.

    ``None`` where the import or the attribute does not resolve, which is the degradation
    that is correct here for :func:`layer`'s reason: a tree that has not run the compiler
    must still import, and the answer "no counterpart" leaves the flat word exactly as it
    was.  ``tests/test_the_renamed_counterparts_resolve.py`` is what makes that silence a
    RED rather than a shrug.
    """
    row = generated()._RENAMED_COUNTERPARTS.get(name)
    if row is None:
        return None
    where, leaf, _why = row
    try:
        found: object = getattr(importlib.import_module(where), leaf)
    except (ImportError, AttributeError):
        return None
    return found


def domain_paths() -> tuple[str, ...]:
    """The DOMAIN names, read off the compiler's own ``_surface`` package.

    Derived and never listed: a domain added upstream is a directory the compiler writes.
    The private children of that package -- ``_flat`` above all -- are excluded by their
    leading underscore.

    **ITS ABSENCE IS NOT AN ERROR ON THIS PACKAGE**, for :func:`layer`'s reason: a tree that
    has not run the compiler must still import, and the degradation that is correct is "no
    word has a domain owner", which leaves every flat answer exactly as it was.
    """
    import pkgutil

    try:
        surface = importlib.import_module(SURFACE)
    except ModuleNotFoundError:
        return ()
    return tuple(
        sorted(
            found.name
            for found in pkgutil.iter_modules(surface.__path__)
            if not found.name.startswith("_")
        )
    )


def domain_subjects(names: tuple[str, ...]) -> dict[str, object]:
    """The subject a DOMAIN path gives each of ``names``, by word, where one does.

    ``docs/plan/rebuild-plan.md`` §1's one import path for a document's class is its domain
    module, so that is where "does another subject already carry this word" is asked.  Two
    readings, because a domain module publishes in two ways:

    * the compiler's cross-domain consolidation of what the 23 domains ADVERTISE -- the fast
      and total answer for an emitted word, and the one that already declines a word two
      domains publish (``__adcp_ambiguous__``);
    * a domain module's own namespace, for a word it re-exports WITHOUT advertising.  The one
      measured case is the ``core`` domain: the SDK's hand-written types are restored at
      ``adcp.core`` and re-exported at ``adcp.types.core`` in the ``X as X`` form, and
      deliberately not in its ``__all__``.  Seven of the ten contested words are that case,
      so a reading of the flat layer alone would have answered three.

    **AND IT NEVER RE-DECIDES AN AMBIGUITY.**  A word two domain paths bind to DIFFERENT
    objects is dropped rather than resolved by scan order -- the flat layer declines such a
    word on purpose and "the first domain this loop reached" is not a subject.  The vendored
    answer then stands, which is the only outcome that adds no new binding.
    """
    owned: dict[str, object] = {}
    flat = layer(FLAT)
    advertised: set[str] = set(getattr(flat, "__all__", ()))
    for name in names:
        if name not in advertised:
            continue
        value = getattr(flat, name, None)
        if value is not None and getattr(value, "__module__", None) != VENDORED:
            owned[name] = value
    wanted = tuple(name for name in names if name not in owned)
    if not wanted:
        return owned
    contested: set[str] = set()
    for domain in domain_paths():
        try:
            held = importlib.import_module(f"{PACKAGE}.{domain}")
        except ImportError:
            continue
        for name in wanted:
            value = getattr(held, name, None)
            if value is None or getattr(value, "__module__", None) == VENDORED:
                continue
            if owned.setdefault(name, value) is not value:
                contested.add(name)
    for name in contested:
        del owned[name]
    return owned


def sdk_words() -> dict[str, object]:
    """The SDK's OWN hand-written words this namespace serves, by word.

    **DERIVED FROM ``adcp/types/core.py``'s ``X as X`` BLOCK AND NEVER LISTED.**  A word is
    one of these where ``adcp.types.core`` re-exports the very object ``adcp.core`` binds --
    identity and not spelling, which is what makes the set exactly the re-export block and
    what makes a word that moves out of ``adcp.core`` leave this surface with nothing edited
    here.  Measured on this tree: **21** words, of ``adcp.core``'s 36 public names.  The 15
    it leaves are not SDK surface and the predicate says so without naming them -- ``Enum``,
    ``BaseModel``, ``Field`` and the rest are imports the module needs, ``T`` is its
    ``TypeVar``, and ``validate_max_response_bytes`` is ``adcp._response_limit``'s and is not
    re-exported at the domain path.

    **IDENTITY ALSO DECIDES THE ONE CONTESTED WORD WITHOUT A CLAUSE FOR IT.**
    ``adcp/types/core.py`` ends with ``from ._surface.core import *``, so a word the compiler
    emits into the ``core`` domain SHADOWS the re-export above it, the identity against
    ``adcp.core`` fails, and the word is not offered here.  None does today; the reading is
    why no list of exclusions is needed when one does.
    """
    core = importlib.import_module(SDK_SURFACE)
    sdk = importlib.import_module(SDK_SOURCE)
    held = vars(sdk)
    return {
        name: value
        for name, value in vars(core).items()
        if not name.startswith("_") and name in held and held[name] is value
    }
