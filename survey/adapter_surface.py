"""The compatibility ADAPTER: upstream's own module paths, served from our surface.

`survey/alias_surface.py` answers "which object of ours does an upstream NAME denote" over
upstream's whole public surface and writes ONE module, `adcp.types.compat`.  This script
answers a narrower and harder question: **which of upstream's own MODULES does their kept
machinery import at module scope, and what does each name it asks for denote here.**

THE DEMAND IS MEASURED, NEVER LISTED (:func:`census`).  Every `.py` under `src/adcp/`
outside `src/adcp/types/` is parsed and every module-scope `from adcp.types... import X`
recorded -- "module scope" meaning anything not inside a function or class body, because a
top-level `if TYPE_CHECKING:` or `try:` executes as the module body runs and a missing name
there takes the whole file.  The pair is then RESOLVED live, so the demand this script
ranges over is exactly the set that does not already work.

THE KEY IS A DOCUMENT AND A WORD THE DOCUMENT GIVES.  Upstream's class carries its
declaring module in `__module__`, and that module's path IS a bundle document's path
(`adcp.types.domains.core.product` <- `core/product.json`) -- the same arithmetic
`survey/dropin/_dropin.py` does in one line, with the projection segment dropped.  It
carries its own word in `__qualname__`, and both trees derive that word from the document.
So upstream's own name says WHICH DOCUMENT and WHICH NODE, and neither half is a guess.

AND WHICH DECLARATION OF THEIRS A PAIR DENOTES IS PRIOR TO EVERY KEY, SO IT IS DECIDED BY
IDENTITY AND NEVER BY A SPELLING (:meth:`Join.denoted`, `adcp-client-python-sj14`).  The
dump indexes a declaration by its `names` and its `modules`, which it records as two
INDEPENDENT lists, so the index built over them is a CROSS PRODUCT and for 94 pairs of 9.6.1
it offers more than one candidate: `core/format.json`'s `Format` is `LegacyFormat` in the
flat namespace and `Format` in its own module, and the product therefore claims that
declaration at `('adcp.types', 'Format')`, where upstream's runtime answers with
`canonical_creative`'s canonical class instead.  The pairing is not recoverable from the
dump -- both candidates are models and both carry the word -- and the tie-break that stood
in for it, prefer their generated tree then alphabetical, decided 33 of the 94 wrong.  So
the subject is read off UPSTREAM'S OWN STATEMENT, confirmed against the dump's own
candidates for that pair, and reported in its own column (`pair_ambiguous`); the keys below
are unchanged and are asked about the declaration that reading names.

THIRTEEN KEYS, each reported as itself because "what the key was read off" is the first thing
a disagreement about a row turns out to be about.  `survey/alias_surface.py`'s two are the
first three; the rest are the owner's extension (`adcp-client-python-1hck`, amended), and
each is tried in this order so a stronger key is never overridden by a weaker one:

    document+word           one document, the same word on both sides.  No judgment at all.
    document+word-recased   the same word with an acronym re-cased (`A2Ui`/`A2UI`).
    document+identity       the document proposes EVERY declaration it makes and identity
                            gates.  1hck proposed the document's ROOT; the ruling extends it
                            to the document, because `PrincipalConfiguration` is an INNER
                            node of `protocol/sync-principal-request.json` and a root key
                            cannot see it.
    document+ordinal        their generator's collision suffix.  `<Root>N` is the Nth arm of
                            the document's root union IN THE DOCUMENT'S OWN ORDER, and ours
                            emits the arms in that same order (`_branch_models`).  **GATED
                            TWICE**: their `<Root>` family must be exactly our root plus its
                            branches (`len(family) == len(branches) + 1`, the bare word
                            present), and every property BOTH sides pin a `const` on must
                            agree -- so a mis-ordered family is detected and the WHOLE family
                            refused rather than one row silently wrong.  This is the largest
                            key, 113 names, and it is what `aliases.py` is made of.
    word+identity           their word anywhere in our tree, identity gating.  This is how a
                            `$ref` is followed: their generator INLINES a referenced document
                            into the referring module, ours keeps the referenced document's
                            class, so the node is in a different document and only the word
                            plus the identity can find it.
    document+root-prefix    one document, one word, and the document ROOT's own word as a
                            prefix on one side only -- theirs says `VerifyBrandClaimPayload`
                            where ours says `Payload`, ours says
                            `GetAdCPCapabilitiesResponseAccount` where theirs says `Account`.
                            The hit must be UNIQUE in the document.
    union+value-set         they flattened an `anyOf` our tree keeps split.  For an
                            enumeration the gate is EQUALITY OF THE VALUE SET against the
                            union of ours -- `GetProductsField` is exactly
                            `FieldsItem | ProductResponseFieldsItem` and nothing less, which
                            is why the pool is the whole tree (those are two documents) and
                            why the cover must be exact in both directions.  **A UNION ALIAS
                            IS STILL A NAME**: it declares no class and reading 6's count does
                            not move.
    restored-module+word    their declaring module names no document and is OUR tree's file
                            at UPSTREAM'S OWN BYTES (`upstream_machinery.restored_paths`), so
                            the subject is upstream's own declaration and not a candidate to
                            be found.  Keyed on the MODULE their own statement names, which
                            is why the `canonical_creative` restore -- which makes `Creative`
                            and `CreativeManifest` declared twice -- does not tie it the way
                            it ties `word-unique`.  Only where no document is known, so
                            `core/format.json`'s `Format` still beats their hand-written one.
    foreign                 their declaration is not in `adcp` at all.  `_str_enum.StrEnum`
                            dumps as `enum.StrEnum`, which their own module says it is, and
                            our generated enums subclass that very object -- so the re-export
                            is object-identical by construction and mints nothing.
    word-unique             their word, declared EXACTLY ONCE in our whole tree, where NO
                            document is known and their name IS their word.  The weakest key
                            and the most restricted: run without those two restrictions it
                            bound their `get-creative-delivery-response.json` `Creative` to
                            the capabilities document's, and their `Result` to
                            `ProvenanceVerificationItemResult`.  5 names, each listed in the
                            table with its identity corroboration, because this is the one
                            key an owner may want to read row by row.
    document+pointer-identity   THE POINTERS THE DOCUMENT STATES.  The pool is
                            :meth:`Join.pointer_pool` -- every declaration of ours the
                            document states, inline at a pointer of its own or through a
                            `$ref` THAT DOCUMENT states -- and the gate is schema equality,
                            unique in the pool.  This is the key the `$ref` hop needed and
                            `word+identity` could only reach when the two trees happened to
                            agree on the word: `ExperimentalFeature` is
                            `core/experimental-feature-id.json` at
                            `#/properties/experimental_features/items`, and our word for it
                            is `ExperimentalFeatureID`.
    document+pointer-structure  the same pool, selected by the DOCUMENT'S OWN STRUCTURE
                            (:func:`shape`) where the two emissions disagree about a leaf
                            nobody read off the document: their `Accreditation` and our
                            `AccreditationsItem` are one items node and differ only in what
                            each generator added to `evidence_url`.  Property names, nesting
                            and enumerated values only; unique in the pool; silent where the
                            structure names nothing (:func:`names_nothing`).

    document+pointer-constraint THE DOCUMENT'S CONSTRAINED-SCALAR POSITIONS, where our tree
                            declares NOTHING and the two keys above therefore have no
                            candidate to gate.  The pool is §3a's L1 catalogue --
                            ``codegen.catalogue.collect_scalars``, the compiler's own record
                            of the symbol it lowered at each pointer -- and the selector is
                            the document's own node against their canonical root schema,
                            annotations dropped.  `AcceptancePolicyProfileId` is
                            `core/acceptance-policy-profile-ids.json` at `/items`, which our
                            walk lowers to `constraints.StrMinLen1`.  Unique in the DOCUMENT,
                            which is the gate that does the work: a constraint set carries no
                            name, so the type cannot discriminate and only the position can.

**AND NO POINTER KEY READS A LETTER OF EITHER SIDE'S SPELLING, which is what keeps them
from binding two unrelated subjects.**  `Accreditation`/`AccreditationsItem` and
`Metric`/`MetricsItem` look like suffix artefacts and are not matched as any; the pool is
bounded by ONE document -- their own declaring module's -- and by the references that
document states, and a tie refuses the row (`pointer_refused`) instead of picking.  A key
that matched on spelling would bind two subjects the first time two documents shared a word.

AND A MODULE NO DOCUMENT STATES IS REFUSED WHOLE.  `adcp.types.registry` is generated from
`schemas/registry-openapi.yaml` and `adcp.types.core` is hand-written machinery; not one of
their names reaches a document ours compiles and not one has an identity of ours agreeing, so
a word firing on one of them (`ValidationResult`, which our `property` domain also happens to
declare) would be exactly the "identity equal under a word the bundle does not give" that
reading 10 refuses.  Decided per MODULE, because a wholly undocumented module's agreements are
coincidences of vocabulary.

AND IDENTITY IS A GATE ON A CANDIDATE, NEVER THE PROPOSAL.  Run as the sole key, identity
bound upstream's `Brand` to our `GetAdCPCapabilitiesResponse` (`alias_surface`'s own
measurement), because a one-field model's structure is shared by every other one-field
model.  So no key below starts from a signature; each starts from a document or a word and
reports identity as CORROBORATION -- `agrees`, `differs`, or `none`.

**A DIFFERING IDENTITY IS NOT A DIFFERENT SUBJECT WHERE THE DOCUMENT AND THE WORD BOTH
AGREE.**  Measured: our `core/product.json` root and theirs have different canonical schemas
(186 KB against 215 KB) while both compile the same document and both call it `Product`.
That disagreement is a fact about two EMISSIONS of one document -- a question for
`codegen/verify` -- and not evidence that `LegacyProduct` denotes something else.  Upstream's
own `legacy.py` says what it denotes: `from adcp.types.domains.core.product import Product as
LegacyProduct`.  The row is bound and the disagreement is counted and named.

**A NAME WITH NO SCHEMA SUBJECT GETS A REPORT AND NEVER A CLASS** (reading 10,
`adcp-client-python-cpiu`).  Upstream's `adcp.types.registry` is generated from
`schemas/registry-openapi.yaml` and upstream's `adcp.types.core` is a hand-written machinery
module; no document of the pinned bundle states either, so every name of theirs is refused
with that reason and the module raises it at the attribute.

THREE PHASES, because the two trees cannot be imported into one interpreter:

    # phase 1, on an interpreter carrying UPSTREAM -- `survey/structural_signature.py`'s own
    $UP/bin/python survey/structural_signature.py --dump $T/up.sig.json --side upstream \
        --relax null-arm,const-default,inline-refs

    # phase 2, on OURS.  The whole DECLARED tree and not only the public surface: an inner
    # shape reading 6 does not export is still a declaration an adapter may name.
    PYTHONPATH=.:src ./.venv/bin/python survey/adapter_surface.py --dump-ours $T/our.json

    # phase 3, the join, the report and the modules
    PYTHONPATH=.:src ./.venv/bin/python survey/adapter_surface.py \
        --ours $T/our.json --upstream $T/up.sig.json \
        --table survey/adapter-surface-9.6.1.tsv --write src/adcp/types
"""

from __future__ import annotations

import argparse
import ast
import collections
import functools
import importlib
import importlib.util
import json
import pkgutil
import re
import subprocess
import sys
import typing
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import structural_signature as ss  # noqa: E402
import upstream_aliases as ua  # noqa: E402
import upstream_machinery as um  # noqa: E402

OUR_GEN = "adcp.types._schemas"
THEIR_GEN = "adcp.types.domains"
#: **WHERE A TYPE DERIVED FROM A CONSTRAINT LIVES, and it is not under a document.**
#: ``adcp.types.constraints``' own first paragraph: "A type derived from a CONSTRAINT belongs
#: to no document, so there is no such module for it and it lives here instead, public".
#: Named here because key 12's target is a symbol of that module and of no other.
OUR_CONSTRAINTS = "adcp.types.constraints"
#: **THE CROSS-DOMAIN FLAT SURFACE, which is a public home the per-domain scan cannot see.**
#: :func:`dump_ours` reads public paths off ``pkgutil.iter_modules(adcp.types)``, which returns
#: the 23 domain aggregators and skips every ``_``-prefixed child -- so ``codegen/emit.py``'s
#: own consolidation contributed no ``public`` pair, although every word in its ``__all__`` is
#: reachable at ``adcp.types.<word>`` through the facade's ``__getattr__``.
#:
#: Measured, on the run that needed it: the positional-name ruling (``581b5924f``) withheld
#: ``GetContentStandardsResponseBranch0`` from ``adcp.types.content_standards``, and that was
#: the only public home recorded for ``content_standards/get-content-standards-response.json``'s
#: first branch -- so this writer went on importing a word its own surface no longer carries
#: and the import raised, taking 14 of ``tests_emit`` with it on one cause.  The DECLARATION
#: was never withheld: it is published flat, under the word ``GetContentStandardsResponse1``.
OUR_FLAT = "adcp.types._surface._flat"
#: ``codegen.bundle.PROJECTIONS`` by ``survey/dropin/_dropin.py``'s own reading: a projection
#: re-cuts a document's nodes for one transport and is not a document to emit, so their
#: generator's path for one names a document we DO compile, at its canonical path.
PROJECTIONS = ("bundled", "mcp")

#: The relaxations both dumps must have been taken at.  Named here so a dump taken strict is
#: refused rather than joined -- ``structural_signature.main``'s own rule.
RELAX = ("const-default", "inline-refs", "null-arm")

#: :meth:`Join.repin`'s three refusals, as words a reader can group the table by.  They are
#: ``survey/repin_applied_decisions.py``'s own three, which is the point: the sibling table
#: refuses on exactly these and a second instrument inventing a fourth would mean the two
#: disagreed about what a node-keyed re-pin is.  Each is a DIFFERENT question for a different
#: owner, which is why they are not one verdict.
REPIN_NO_NODE = "the-prior-emission-states-no-node"
REPIN_GONE = "the-position-is-no-longer-declared"
REPIN_MANY = "the-position-now-declares-several"


# --------------------------------------------------------------------------- phase 1: ours


def dump_ours(out_path: Path) -> None:
    """Every class our tree DECLARES, with its signature, its public paths and its branches.

    **THE WHOLE DECLARED TREE AND NOT THE PUBLIC SURFACE**, which is the one way this dump
    differs from `structural_signature.dump`'s.  Reading 6 exports a document's ROOT, its
    union BRANCHES and its type ALIASES and no inner shape -- correctly, since a surface
    exporting all of them would make `core.Status` mean one of fourteen things -- but an
    inner shape is still a declaration, and upstream's `capabilities.py` imports 55 of them
    straight out of their generated tree under their own words.  A dump restricted to the
    public surface cannot see those rows at all, so it reports them absent when they are
    merely unexported, which is `V1-FOLD-UNEXPORTED` and a different verdict.

    `public` records which public `(module, name)` pairs reach each declaration, so the
    writer can prefer a public path and the report can say when only a private one exists.
    """
    import pkgutil

    ss.RELAX.update(dict.fromkeys(RELAX, True))
    #: **``_schemas`` AND NEVER THE FACADE** (the owner's reading, measured: with
    #: ``legacy_names``, ``_adapter`` and ``compat`` reduced to docstrings,
    #: ``import adcp.types._schemas`` is OK and a generated module still resolves, so
    #: ``_schemas`` has NO dependency on the alias layer).  ``adcp.types`` is the FACADE
    #: whose whole job is to resolve a name THROUGH that layer, so importing it during
    #: generation asks the layer we are about to write what it currently says -- which is
    #: the circular reasoning, and is what made this module report 1,802 of 1,817 words
    #: redundant.  Reflection is the right tool; the facade is the wrong object.
    root = importlib.import_module("adcp.types._schemas")
    gen = importlib.import_module(OUR_GEN)
    modules = [m.name for m in pkgutil.walk_packages(gen.__path__, OUR_GEN + ".")]
    public = [
        m.name
        for m in pkgutil.iter_modules(root.__path__, "adcp.types.")
        if not m.name.rpartition(".")[2].startswith("_")
    ]

    declarations: dict[str, dict] = {}
    unreadable: dict[str, str] = {}
    #: **WHICH DECLARATION AN OBJECT ON A PUBLIC MODULE IS, BY IDENTITY.**  A class answers
    #: that with `__module__` and `__qualname__`; a type ALIAS has neither, so the public
    #: path of `core/experimental-feature-id.json`'s root was invisible and the adapter
    #: imported it from `adcp.types._schemas` -- a PRIVATE path, in a generated module whose
    #: whole purpose is to be the supported spelling.  A re-export binds the same object, so
    #: `id()` is the reading, and it is exact where equality would not be: two `Annotated`
    #: aliases over one type compare equal and are different declarations.
    by_id: dict[int, str] = {}

    def add(mod_name: str, word: str, obj: object) -> None:
        key = f"{mod_name}.{word}"
        if key in declarations:
            return
        by_id.setdefault(id(obj), key)
        method, schema, note = ss.signature(obj)
        branch = obj.__dict__.get("_branch_models") or () if isinstance(obj, type) else ()
        # **THE DOCUMENT AND THE POINTER THE CLASS ITSELF CARRIES**, which is this project's
        # own statement of what a declaration IS (`adcp.types._base.SchemaRef`) and the one
        # fact about a declaration that is neither a word nor a signature.  Off `__dict__`
        # and not `getattr`, because a subclass inherits its base's ref and would report a
        # pointer no document states for it.  A declaration that is not a class carries
        # none: a root type ALIAS binds its ref at MODULE scope and a nested one binds none
        # at all (`codegen/render.py`), so attributing the module's ref to every alias in
        # `__all__` would hand several declarations one pointer.
        ref = obj.__dict__.get("__adcp_schema__") if isinstance(obj, type) else None
        declarations[key] = {
            "word": word,
            "module": mod_name,
            "method": method,
            "note": note,
            "ref": list(ref) if isinstance(ref, tuple) else None,
            "sig": ss._digest(schema) if schema is not None else "",  # noqa: SLF001
            "schema": ss._canon(schema) if schema is not None else "",  # noqa: SLF001
            "branches": [f"{b.__module__}.{b.__qualname__}" for b in branch],
            "public": [],
        }

    def record(mod_name: str, mod: object) -> None:
        # **AN ADAPTER OF OURS DECLARES NOTHING, SO NOTHING IS RECORDED FROM IT.**  The
        # class arm below is already safe -- a re-exported class still names its own
        # `__module__` -- but a type ALIAS has no module of its own, so the `__all__` arm
        # recorded `adcp.types.capabilities.ExperimentalFeature` as a DECLARATION the moment
        # this writer bound that name, and the next run's word and signature indexes then
        # carried its own last output as a candidate.  Measured: one declaration on the run
        # after the write, and the count is stable across two runs with this clause.
        if getattr(mod, MARKER, None) is not None:
            return
        for attr, obj in list(vars(mod).items()):
            if isinstance(obj, type) and getattr(obj, "__module__", None) == mod_name:
                add(mod_name, obj.__qualname__, obj)
        # **A TYPE ALIAS IS A DECLARATION AND IS NOT A CLASS.**  §1 exports "every document
        # ROOT, every union BRANCH and every type ALIAS", and `core/property-id.json`
        # compiles to `PropertyID = Annotated[...]` -- no class object at all.  A dump that
        # read only classes reported `core.property_id` as a document we do not compile,
        # which is false and is the sort of absence this whole exercise exists to stop
        # inventing.  `__all__` is the module's own statement of what it declares.
        for word in getattr(mod, "__all__", None) or ():
            obj = getattr(mod, word, None)
            if obj is not None and not isinstance(obj, type):
                add(mod_name, word, obj)
        # **A MODULE'S OWN `__adcp_schema__` IS ITS ROOT'S, AND WHOSE IT IS IS GATED ON
        # UNIQUENESS.**  A root with a class says so itself; an ENUM root and a scalar ALIAS
        # root have nowhere to put a `ClassVar`, so `codegen/render.py` binds the ref at
        # MODULE scope beside `strict_validate` -- `enums/specialism.py` is
        # `__adcp_schema__ = SchemaRef('enums/specialism.json', '#')` and
        # `class AdCPSpecialism(StrEnum)`.  Attributed only where no declaration of the
        # module already claims the root pointer and exactly ONE carries no ref at all:
        # measured, `core/postal_area_support.py` holds the root `PostalAreaSupport` (which
        # claims `#` itself) beside the inner `PostalAreaSupportValueItem`, and an
        # ungated reading handed the inner enum the document's root pointer.
        mine = [k for k in declarations if declarations[k]["module"] == mod_name]
        at_root = getattr(mod, "__adcp_schema__", None)
        refless = [k for k in mine if declarations[k]["ref"] is None]
        if (
            isinstance(at_root, tuple)
            and len(refless) == 1
            and not any((declarations[k]["ref"] or [None, None])[1] == "#" for k in mine)
        ):
            declarations[refless[0]]["ref"] = list(at_root)

    for mod_name in modules:
        try:
            record(mod_name, importlib.import_module(mod_name))
        except BaseException as exc:  # noqa: BLE001 -- the payload is the report
            unreadable[mod_name] = f"{type(exc).__name__}: {exc}"
    for mod_name in public + ["adcp.types._base", "adcp.types._runtime"]:
        try:
            mod = importlib.import_module(mod_name)
        except BaseException as exc:  # noqa: BLE001
            unreadable[mod_name] = f"{type(exc).__name__}: {exc}"
            continue
        record(mod_name, mod)
        # **AN ADAPTER OF OURS IS NOT A PUBLIC HOME FOR A DECLARATION.**  A module carrying
        # :data:`MARKER` restates upstream's words and declares nothing, so recording it as
        # a `public` path makes this writer's own last output an input to its next run: the
        # statement for `CpmAuctionPricingOption` named `adcp.types.compat` -- the OTHER
        # alias layer -- rather than the emitted `adcp.types.pricing_options`, which is one
        # adapter importing another and is a second answer to one question.  Measured: 31
        # rows of the table were reaching an alias layer that way, and all 31 now name the
        # module the compiler wrote -- the same rule `demand` reads one layer down, and what
        # makes a second run of the writer reproduce the first.
        if getattr(mod, MARKER, None) is None:
            for attr, obj in list(vars(mod).items()):
                if attr.startswith("_"):
                    continue
                key = (
                    f"{getattr(obj, '__module__', '')}.{getattr(obj, '__qualname__', '')}"
                    if isinstance(obj, type)
                    else by_id.get(id(obj), "")
                )
                if key in declarations:
                    declarations[key]["public"].append([mod_name, attr])

    # **AND THE FLAT WORD IS A PUBLIC PATH TOO, recorded at the spelling a consumer writes**
    # (:data:`OUR_FLAT`).  The module itself is private and its words are not: the facade
    # resolves every one of them at `adcp.types.<word>`, so the pair recorded is
    # `("adcp.types", word)` and never the `_surface` path.  Ranked LAST by `Join.public`, so
    # a declaration a domain publishes keeps its domain spelling and this reaches only the
    # declarations no domain carries.
    try:
        flat = importlib.import_module(OUR_FLAT)
    except BaseException as exc:  # noqa: BLE001 -- the payload is the report
        unreadable[OUR_FLAT] = f"{type(exc).__name__}: {exc}"
    else:
        for attr in getattr(flat, "__all__", ()):
            obj = getattr(flat, attr, None)
            key = (
                f"{getattr(obj, '__module__', '')}.{getattr(obj, '__qualname__', '')}"
                if isinstance(obj, type)
                else by_id.get(id(obj), "")
            )
            if key in declarations:
                declarations[key]["public"].append(["adcp.types", attr])

    out_path.write_text(
        json.dumps(
            {
                "side": "ours",
                "relaxations": {k: True for k in RELAX},
                "modules": len(modules) + len(public),
                "unreadable": unreadable,
                "declarations": declarations,
            },
            indent=1,
        )
    )
    kinds = collections.Counter(r["method"] for r in declarations.values())
    print(
        f"ours: {len(declarations)} DECLARATIONS over {len(modules)} private and "
        f"{len(public)} public modules; by method {dict(kinds)}; "
        f"{sum(1 for r in declarations.values() if r['public'])} reachable publicly; "
        f"{sum(1 for r in declarations.values() if r['branches'])} union roots; "
        f"{len(unreadable)} unreadable -> {out_path}"
    )


# --------------------------------------------------------------------------- the census


def module_scope_imports(tree: ast.Module) -> list[ast.ImportFrom]:
    """Every `ImportFrom` that RUNS when the module is imported.

    Not inside a function or class body -- everything else is module scope, including a
    top-level `if TYPE_CHECKING:`, `try:`/`except ImportError:` or `with`.  Measured: reading
    only `tree.body` finds 760 of the 1,423 pairs and misses `adcp/__init__.py` entirely,
    whose 260 are inside a guarded block and whose absence is the largest cascade in the
    tree.
    """
    out: list[ast.ImportFrom] = []

    def walk(body: list[ast.stmt]) -> None:
        for node in body:
            if isinstance(node, ast.ImportFrom):
                out.append(node)
            elif isinstance(node, (ast.If, ast.Try, ast.With, ast.For, ast.While)):
                for attr in ("body", "orelse", "finalbody"):
                    walk(getattr(node, attr, None) or [])
                for handler in getattr(node, "handlers", None) or []:
                    walk(handler.body)

    walk(tree.body)
    return out


def upstream_files(prefix: str, rev: str | None = None) -> frozenset[Path]:
    """The paths under `prefix` that are UPSTREAM'S FILES -- their path, at their commit.

    `survey/upstream_machinery.restored_paths` answers a DIFFERENT question over the
    `types/` modules and answers it by blob identity, because a path in there may hold OUR
    emitted module under a name upstream also used; that clause is untouched and still
    governs `src/adcp/types/` in :func:`corpus`.

    **THE VERDICT HERE IS THE PATH AND NOT THE BYTES, and the measurement is why**
    (`adcp-client-python-2f52`'s first commit).  Blob identity was the reading, and this
    project repairs upstream's own tests -- 53 files of `tests/` now differ from upstream's
    at the pin, every one of them by a commit of ours.  Each one dropped out of the corpus,
    so the demand it makes on this adapter went invisible, so the next run TRUNCATED the
    name it needs: `adcp.types.legacy.LegacyPreviewCreativeBatchResponse` is asked for at
    module scope by `tests/test_preview_html.py` and by nothing else in the corpus, the
    writer dropped it, and two of upstream's test modules then failed to COLLECT -- which is
    the exact failure this clause's own docstring says the `tests/` widening exists to
    prevent ("a pair the census cannot see is a collection error the gate reports and the
    table does not mention").

    An edit of OURS to upstream's test does not make the IMPORT ours: the file is still
    upstream's test asking upstream's question of this surface, and a repair to its fixtures
    neither adds nor removes a `from adcp.types import X`.  So the population is the paths
    upstream has at the pin, and a file upstream does not have -- a test of ours, under
    `tests_emit/` or added here -- is still outside it.
    """
    rev = rev or um.rows()[0]
    listing = um.git("ls-tree", "-r", rev, "--", prefix)
    root = HERE.parent
    out = set()
    for line in listing.splitlines():
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) == 3 and parts[1] == "blob":
            here = root / path
            if here.is_file():
                out.add(here.resolve())
    return frozenset(out)


def corpus(src: Path, suite: Path | None = None) -> list[Path]:
    """**UPSTREAM'S OWN CODE, SELECTED BY PROVENANCE AND NEVER BY PATH**
    (`adcp-client-python-6qlc`).

    The question this instrument answers is what upstream's KEPT code asks of our surface,
    and the corpus was drawn by path: `src/adcp/` with `src/adcp/types/` cut out.  Two
    measurements say that boundary is in the wrong place, and both are widenings:

    * **`src/adcp/types/` holds upstream's restored files.**  6qlc's reading.  The reasoning
      for cutting the subtree is sound for OUR emitted surface -- the type layer importing
      itself says nothing about a consumer's demand -- and false the moment one of upstream's
      own modules is restored into it, because that file is a CONSUMER of the adapter
      surface and the instrument was structurally unable to see what it asks for.  So the
      test is provenance: a file under `types/` is in the corpus iff its bytes are
      upstream's (`survey/upstream_machinery.restored_paths`), which self-adjusts as the
      restore lane lands modules and keeps every emitted module of ours out.
    * **`tests/` is upstream's whole suite, and it was not read at all.**  Measured on this
      tree: 246 of `tests/**/*.py` import `adcp.types*` at module scope and 192
      `(module, name)` pairs are asked ONLY from there -- so the largest single block of
      demand on this adapter was invisible to the instrument that exists to measure it.  And
      that suite is the GRADE: a pair the census cannot see is a collection error the gate
      reports and the table does not mention.

    Neither clause reads a module name or a directory name, which is the whole point: the
    corpus is "upstream's own code, as upstream's own objects name it".  The two clauses ask
    provenance in the two different ways their two questions need, and
    :func:`upstream_files`' own docstring is the measurement that separated them: under
    `types/` a path may hold OUR emitted module, so the test is the BYTES; under `tests/`
    every path is upstream's test file, and this project's own repairs to 53 of them were
    silently deleting the demand those files make.
    """
    pkg = src / "adcp"
    inside_types = pkg / "types"
    restored = um.restored_paths()
    out: list[Path] = []
    for path in sorted(pkg.rglob("*.py")):
        if inside_types not in path.parents or path.resolve() in restored:
            out.append(path)
    if suite is not None and suite.is_dir():
        theirs = upstream_files(f"{suite.name}/")
        out += [p for p in sorted(suite.rglob("*.py")) if p.resolve() in theirs]
    return out


def _as_upstream_wrote_it(path: Path) -> str:
    """The file's text as UPSTREAM wrote it at the pin, or ours where they have no such file.

    **THE DEMAND IS UPSTREAM'S AND THE CORPUS WAS READING OURS** (`adcp-client-python-tlpl`).
    This instrument answers "what does upstream's KEPT code ask of our surface", and the
    substituted tree runs upstream's `src/adcp/**` -- their `client.py`, their
    `decisioning/handler.py`, their `server/responses.py`.  The corpus walked OUR working
    tree, so every repair this project has made to one of those files deleted the demand that
    file makes, and the writer never saw it.

    MEASURED: 37 `(module, name)` pairs upstream's own `src/adcp/**` asks of `adcp.types` at
    module scope do not resolve on our surface, and the corpus could see none of them.  One
    of them is `UpdateMediaBuySuccessResponse`, imported at module scope by their
    `decisioning/handler.py` line 230 -- our copy was patched to name the emitted arm by
    `adcp-client-python-2f52`, so the pair left the census, so the alias layer bound nothing,
    so in the substituted tree `adcp.decisioning` did not import and **132 of upstream's test
    files failed at collection**.  Exactly the failure `upstream_files` was corrected for one
    directory along.

    The rev is the machinery classification's own, as everywhere else here, and a path
    upstream does not carry falls back to ours -- `adcp/core.py` is ours alone and is read as
    ours.  Nothing is written: this is a read of their blob.
    """
    rel = path.resolve().relative_to(HERE.parent).as_posix()
    blob = _upstream_blob(rel)
    return blob if blob is not None else path.read_text()


@functools.lru_cache(maxsize=1)
def _upstream_tree() -> dict[str, str]:
    """Every path upstream carries at the pin, to its blob name.  One ``git ls-tree``."""
    found: dict[str, str] = {}
    for line in um.git("ls-tree", "-r", um.rows()[0], "--", "src/").splitlines():
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) == 3 and parts[1] == "blob":
            found[path] = parts[2]
    return found


def _upstream_blob(rel: str) -> str | None:
    """Upstream's own text for ``rel``, or ``None`` where their revision has no such file."""
    sha = _upstream_tree().get(rel)
    if sha is None:
        return None
    return subprocess.run(
        ["git", "-C", str(HERE.parent), "cat-file", "blob", sha],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8", errors="replace")


def census(src: Path, suite: Path | None = None) -> dict:
    """Every module-scope `(module, name)` import from `adcp.types*`, with its resolution.

    The corpus is :func:`corpus` -- upstream's own code, selected by provenance.  A pair is
    keyed by the file that asks for it so the report can say WHICH of upstream's files a
    missing name takes, and resolved live so the demand is exactly the set that does not
    already work.
    """
    pairs: list[tuple[str, str, str]] = []
    for path in corpus(src, suite):
        #: A relative import is resolved against the asking file's OWN package, so the
        #: anchor is the import root the file sits under -- `src/` for the package and the
        #: repository root for the suite, whose `tests.foo` is a top-level module.  One
        #: derivation per file rather than one for the whole corpus, because the corpus now
        #: spans two roots.
        anchor = src if src in path.parents else HERE.parent
        try:
            tree = ast.parse(_as_upstream_wrote_it(path))
        except SyntaxError:
            continue
        here = path.relative_to(anchor).with_suffix("").parts
        for node in module_scope_imports(tree):
            mod = node.module or ""
            if node.level:
                base = list(here[: len(here) - node.level])
                mod = ".".join([*base, mod]) if mod else ".".join(base)
            if mod != "adcp.types" and not mod.startswith("adcp.types."):
                continue
            for alias in node.names:
                if alias.name != "*":
                    pairs.append((str(path.relative_to(anchor)), mod, alias.name))

    buckets: dict[str, list] = {
        "resolving": [],
        "missing_module": [],
        "missing_name": [],
        "other": [],
    }
    cache: dict[str, object] = {}
    for file, mod, name in pairs:
        if mod not in cache:
            try:
                cache[mod] = importlib.import_module(mod)
            except BaseException as exc:  # noqa: BLE001
                cache[mod] = exc
        held = cache[mod]
        if isinstance(held, BaseException):
            if isinstance(held, ModuleNotFoundError) and held.name == mod:
                buckets["missing_module"].append([file, mod, name])
            else:
                buckets["other"].append([file, mod, name, f"{type(held).__name__}: {held}"])
            continue
        try:
            getattr(held, name)
        except AttributeError:
            buckets["missing_name"].append([file, mod, name])
        except BaseException as exc:  # noqa: BLE001
            buckets["other"].append([file, mod, name, f"{type(exc).__name__}: {exc}"])
        else:
            buckets["resolving"].append([file, mod, name])
    return {"total": len(pairs), **buckets}


#: The marker a module of ours sets to say it restates upstream's words rather than declaring
#: a subject (`survey/alias_surface.MODULE_MARKER`).  Every adapter this script writes carries
#: it, and :func:`demand` reads it -- which is what makes the script IDEMPOTENT.
MARKER = "__adcp_restates_upstream__"

#: The two alias layers of ours, whose decisions are an OUTPUT of this project and never an
#: input to the demand.  `compat` is `survey/alias_surface.py`'s and is upstream of this
#: script; `_adapter` is this script's own.
ALIAS_LAYERS = ("adcp.types.compat", "adcp.types._adapter")


def demand(c: dict) -> dict[tuple[str, str], list[str]]:
    """Every (module, name) pair this ADAPTER owes, measured and idempotent.

    **A PAIR SERVED BY AN ADAPTER OF OURS IS STILL A DEMAND ON THE ADAPTER.**  Run naively
    the second time, the census finds the modules this script wrote and reports the demand
    EMPTY -- and the writer then truncates every one of them, which is exactly what happened
    once and is why this function exists.  So a module carrying :data:`MARKER` is read as "an
    adapter of ours answers here", its pairs re-enter the demand, and the run is a function
    of the measurement rather than of the tree's current contents.

    `adcp.types.compat` is EXCLUDED: `survey/alias_surface.py` decides those names, and a
    second instrument re-deciding them would be two answers to one question.  A flat name
    that resolves through `_adapter` is re-demanded by the same rule read one layer up.
    """
    #: **AND THE `other` BUCKET IS DEMAND TOO.**  A pair whose module raises something that
    #: is not `ModuleNotFoundError(mod)` was dropped from the demand entirely, and the three
    #: readings of why it raised are all demand: `adcp.types.versioned_bases.v31` fails
    #: because its PARENT package is absent, so the error names `versioned_bases` and not
    #: the module asked for; `adcp.types.domains.bundled.protocol...` fails because the
    #: mirror's prefix substitution finds no `_schemas.bundled`.  Measured: 8 pairs upstream's
    #: own suite asks for had no row of the table at all, for no reason except which
    #: exception the import raised.  The pair is what the file asks for, however the import
    #: failed.
    out: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    for row in c["missing_module"] + c["missing_name"] + c["other"]:
        file, mod, name = row[0], row[1], row[2]
        out[(mod, name)].append(file)
    adapters = set()
    for _, mod, _ in c["resolving"]:
        if mod in adapters or mod in ALIAS_LAYERS:
            continue
        try:
            held = importlib.import_module(mod)
        except BaseException:  # noqa: BLE001
            continue
        if getattr(held, MARKER, None) is not None:
            adapters.add(mod)
    flat = None
    try:
        flat = importlib.import_module("adcp.types._adapter")
    except BaseException:  # noqa: BLE001
        pass
    for file, mod, name in c["resolving"]:
        if mod in adapters or (mod == "adcp.types" and flat is not None and name in flat.__all__):
            out[(mod, name)].append(file)
    for pair in published():
        out[pair].append(PUBLISHED)
    return out


#: The stand-in for a file name in :func:`demand`, for a pair that is on the population
#: because WE PUBLISH IT rather than because one of upstream's files asks for it.  A row's
#: `pairs` column is a count of askers and this is not one, so it is spelled rather than
#: counted as a file.
PUBLISHED = "<adcp.types.__all__>"


def published() -> set[tuple[str, str]]:
    """Every `(module, name)` pair THIS SURFACE PUBLISHES TODAY, read off the live tree.

    **THE POPULATION IS THE PUBLISHED SET, AND DEMAND IS AN INPUT TO IT RATHER THAN ITS
    DEFINITION** (the owner's ruling of 2026-11-20).  :func:`census` measures what upstream's
    kept machinery IMPORTS, and that is the right question for "what does their code need".
    It is the wrong question for "what do we publish", and keying the population on it alone
    makes this instrument a **silent regression generator**: a published word whose last
    importer is edited away leaves the demand, leaves the population, leaves the table, and
    is then written out of the module that served it -- as a SIDE EFFECT of an edit to an
    unrelated file.

    **MEASURED, AND THAT IS WHAT SETTLED IT.**  Between the census the committed table was
    taken from and 2026-11-20, 107 pairs left the demand and 0 arrived, and a regeneration on
    the demand alone took ``adcp.types.__all__`` from **4,358 to 4,344**.  Of the fifteen
    words that vanished, **every one resolved on the tree it was being deleted from** --
    ``VerifyBrandClaimsPayload`` to ``brand.verify_brand_claims_response.Payload``,
    ``PrimaryCountry`` to our ``core.CountryCode``, ``MediaBuyPackage`` to
    ``get_media_buys_response.PackagesItem``, the ``VastAsset``/``DaastAsset`` four to their
    url and inline branches.  Nine of them were in ``adcp.types.__all__`` as well.
    Unpublishing a live, advertised, resolving word is not a measurement result.

    **AND THIS DOES NOT MAKE THE SNAPSHOT AN INPUT, which is the distinction the ruling turns
    on.**  What is read here is ``adcp.types.__all__`` and each owned module's own ``__all__``
    -- the LIVE set, itself derived from the tree by ``codegen/facade.py`` and the writer
    below.  ``tests/fixtures/public_api_snapshot.json`` is NOT read and stays a CHECK: the
    live set says what we publish NOW and the snapshot says what we published BEFORE, and
    only the second would be a derivation cached as an input.  Refreshing the snapshot to
    match the tree destroys the one thing that can detect a vanish; reading the tree's own
    advertisement cannot, because it is the tree.

    A module is ours to re-demand iff it carries :data:`MARKER` or is the flat ``_adapter``,
    which is :func:`demand`'s own ownership reading one clause up -- so nothing hand-written
    and nothing another instrument decides (``compat``, by :data:`ALIAS_LAYERS`) enters here.
    """
    out: set[tuple[str, str]] = set()
    # Walked and never listed, for the reason every name list in this file is derived: a
    # module this writer starts owning joins the population with nothing edited here, and one
    # it stops owning leaves.  `_adapter` is named because it is the FLAT layer -- it carries
    # no marker, and the pairs it publishes are `adcp.types`'s rather than its own.
    try:
        root = importlib.import_module("adcp.types")
    except BaseException:  # noqa: BLE001 -- no tree, nothing published
        return out
    found = ["adcp.types._adapter"]
    for mod in pkgutil.walk_packages(root.__path__, prefix="adcp.types."):
        if not mod.name.startswith(f"{OUR_GEN}.") and mod.name not in ALIAS_LAYERS:
            found.append(mod.name)
    for mod in found:
        try:
            held = importlib.import_module(mod)
        except BaseException:  # noqa: BLE001 -- an absent or broken module publishes nothing
            continue
        if mod != "adcp.types._adapter" and getattr(held, MARKER, None) is None:
            continue
        at = "adcp.types" if mod == "adcp.types._adapter" else mod
        out.update((at, word) for word in getattr(held, "__all__", ()))
    return out


def print_census(c: dict) -> None:
    blocked = c["missing_module"] + c["missing_name"]
    print(f"total module-scope pairs from adcp.types*   {c['total']}")
    print(f"  resolving                                 {len(c['resolving'])}")
    print(f"  blocked: the MODULE does not exist        {len(c['missing_module'])}")
    print(f"  blocked: the NAME is absent from it       {len(c['missing_name'])}")
    print(f"  other failure (adcp.types.domains.**)     {len(c['other'])}")
    print(f"  files with any blocked pair               {len({r[0] for r in blocked})}")
    for mod, n in collections.Counter(r[1] for r in blocked).most_common(16):
        print(f"      {n:5}  {mod}")


# --------------------------------------------------------------------------- phase 3: join


def their_document(module: str) -> str | None:
    """The bundle document upstream's declaring module names, dotted, or `None`."""
    if not module.startswith(THEIR_GEN + "."):
        return None
    rest = module[len(THEIR_GEN) + 1 :]
    head, _, tail = rest.partition(".")
    if head in PROJECTIONS and tail:
        rest = tail
    return rest


def items_pointer_names(pointer: str, word: str) -> bool:
    """Does `pointer` end at the ELEMENT of a property `word` is that property's name for?

    **THE DOCUMENT'S OWN PATH IS WHAT IS READ, and never either tree's naming convention.**
    `pointer` comes from :meth:`Join.pointer_pool`, which maps our declaration to the
    pointer in the document that reaches it; the comparison is against the last PROPERTY
    SEGMENT of that pointer, which is a word the DOCUMENT states.  So this asks "is
    upstream's word this document's name for the thing at this position", and the two
    readings tried are the property as spelled and its singular, because a document says
    `creatives` where upstream's generator says `Creative`.

    Case is folded and `_` dropped on both sides for one reason only: a document states a
    property in `snake_case` and every class name on both sides is `CamelCase`, so the two
    spellings of ONE word of the document would otherwise never compare equal.  No other
    transform is applied -- in particular no suffix stripping, which is the text rule this
    instrument refuses (`Accreditation`/`AccreditationsItem` are matched by
    :func:`shape`, not by their letters).

    The singular reading is the only plural rule, and it is the trailing `s`: that is what
    `#/properties/creatives/items` -> `Creative` is, and a document whose property is
    irregular simply does not match, which leaves the row exactly as it was.
    """
    if not pointer.endswith("/items"):
        return False
    segments = pointer[: -len("/items")].rstrip("/").split("/")
    if len(segments) < 2 or segments[-2] != "properties":
        return False
    stated = segments[-1].replace("_", "").lower()
    asked = word.replace("_", "").lower()
    return asked in (stated, stated[:-1] if stated.endswith("s") else stated)


def consts(schema: str) -> dict[str, object]:
    """Every root property this schema pins a `const` on -- the discriminator and its kin.

    The ordinal key's second gate.  A union's arms are told apart by what they pin, so two
    arms claimed to be the same arm must agree wherever both pin something; where neither
    pins anything the gate is silent and says so.
    """
    try:
        root = (json.loads(schema) or {}).get("root") or {}
    except ValueError:
        return {}
    props = root.get("properties")
    if not isinstance(props, dict):
        return {}
    return {k: v["const"] for k, v in props.items() if isinstance(v, dict) and "const" in v}


#: The keywords a STRUCTURE is read off, split by how draft-07 spells what they hold.  Three
#: tuples and not a walk of every key, because the whole point is that everything NOT named
#: here is dropped: `minLength`, `maxLength`, `format`, `default`, `description`, `title`,
#: `examples` and `uniqueItems` are what the two generators add on their own authority, and
#: they are exactly where two emissions of ONE document disagree.
SHAPE_LEAF = ("type", "enum", "const")
SHAPE_BY_NAME = ("properties", "patternProperties", "definitions")
SHAPE_IN_LIST = ("oneOf", "anyOf", "allOf", "prefixItems")
SHAPE_ONE = ("items", "additionalProperties", "contains", "additionalItems")


#: What a synthesised instance puts at a leaf the document does not pin, by JSON type.  Each
#: is the blandest value of its type: the key asks "does this branch ADMIT what theirs
#: admits", so a leaf must satisfy the type and carry no other opinion.
_LEAF = {"string": "x", "integer": 1, "number": 1.0, "boolean": True, "array": [], "object": {}}

#: A `format` the bundle states where a bare string would be refused for its SHAPE rather
#: than its type.  Only the formats our own emission narrows on, so the instance is admitted
#: by the document's own keywords and not by a guess about what a validator is lenient about.
_FORMATTED = {
    "date-time": "2026-01-01T00:00:00Z",
    "date": "2026-01-01",
    "uri": "https://example.com/x",
    "uri-reference": "https://example.com/x",
    "email": "x@example.com",
    "uuid": "00000000-0000-0000-0000-000000000000",
    "hostname": "example.com",
}


def instance(node: object, depth: int = 0) -> object:
    """A minimal instance the SCHEMA ITSELF admits, synthesised from its own keywords.

    **THE THIRD KEY IS BEHAVIOURAL AND THIS IS THE HALF THAT MAKES IT ASKABLE** (the owner,
    2026-11-22).  Field sets tie and pinned consts tie -- both measured -- so the only
    distinguisher left is "which of our candidate branches ADMITS an instance upstream's
    branch admits".  Upstream's branch cannot be imported here; what the dump holds is its
    canonical SCHEMA, so the instance is built from that and then put to each candidate of
    ours through :func:`adcp.types._base._refuse_at`.

    **ONLY WHAT THE NODE STATES, which is what keeps the instance from deciding anything.**
    Every `required` property and nothing else; a `const` verbatim; the first `enum` member;
    a `format` from :data:`_FORMATTED` where the node states one; otherwise :data:`_LEAF` by
    `type`.  An instance carrying an OPTIONAL property would be refused by a sibling branch
    that forbids it, and the key would then be reading a choice this function made rather
    than the document's.

    `allOf` is merged because requiredness is a CONJUNCTION -- `docs/reading-a-document.md`
    reading 1, and CLAUDE.md records that reading a `oneOf` branch in isolation has cost this
    project twice: `media-buy/create-media-buy-response.json#/oneOf/1` states its
    `status: failed` const inside an inner `allOf`, so a reader that skipped it built an
    instance every branch admitted.  `oneOf`/`anyOf` take the FIRST arm, which is a choice,
    and so a node that needs one is reported rather than silently resolved (:meth:`Join.
    behavioural` counts them).
    """
    if not isinstance(node, dict) or depth > 6:
        return {}
    # **THE DUMP WRAPS EVERY SCHEMA IN ``root``, and missing that made this function answer
    # ``{}`` for every declaration there is.**  Measured 2026-11-22: ``BuildCreativeResponse2``
    # read as "states no required property, so the instance is empty and every branch admits
    # it", because the top level holds the one key ``root`` and the ``required: ['errors']``
    # is one level in.  ``Join.enum_values`` and :func:`root_shape` already unwrap it; this is
    # the same reading in the one place that had not learned it.
    if set(node) == {"root"} and isinstance(node["root"], dict):
        node = node["root"]
    if "const" in node:
        return node["const"]
    if node.get("enum"):
        return node["enum"][0]
    merged: dict = {"properties": {}, "required": []}
    for part in [node, *(node.get("allOf") or [])]:
        if not isinstance(part, dict):
            continue
        merged["properties"].update(part.get("properties") or {})
        merged["required"].extend(part.get("required") or [])
        for word in ("type", "format", "items"):
            if word in part and word not in merged:
                merged[word] = part[word]
    for word in ("oneOf", "anyOf"):
        arms = node.get(word) or []
        if arms and isinstance(arms[0], dict):
            inner = instance(arms[0], depth + 1)
            if isinstance(inner, dict):
                for key, value in inner.items():
                    merged["properties"].setdefault(key, {"const": value})
                    merged["required"].append(key)
    kind = merged.get("type")
    if isinstance(kind, list):
        kind = next((k for k in kind if k != "null"), "object")
    if kind == "array":
        # **ONE ITEM AND NOT AN EMPTY LIST, because ``minLength`` is a keyword like any
        # other.**  Our emitted ``errors`` carries ``min_length=1`` from the document, so an
        # empty array is refused by the branch that REQUIRES errors as surely as by the one
        # that forbids them -- and the key would then separate nothing.
        items = merged.get("items")
        return [instance(items, depth + 1)] if isinstance(items, dict) else []
    if kind in _LEAF and kind != "object":
        fmt = merged.get("format")
        return _FORMATTED.get(fmt, _LEAF[kind]) if isinstance(fmt, str) else _LEAF[kind]
    built: dict = {}
    for word in dict.fromkeys(merged["required"]):
        built[word] = instance(merged["properties"].get(word) or {}, depth + 1)
    return built


def shape(node: object) -> tuple:
    """**THE DOCUMENT'S OWN STRUCTURE AT A NODE**: its names, its nesting, its values.

    The identity key asks whether two emissions produced the same schema; this asks the
    weaker and more durable question -- whether they describe the same NODE OF THE DOCUMENT
    -- and it is the only reading that survives two generators disagreeing about a leaf.
    Measured: upstream's `Accreditation` says `evidence_url` is `{"format": "uri",
    "minLength": 1}` and ours says `{"format": "uri", "maxLength": 2048}`; the document
    itself says `{"type": "string", "format": "uri"}` and neither emitter is quoting it.
    The property NAMES, the nesting and the enumerated VALUES are the document's own
    vocabulary and no generator invents them, so they are what is kept.

    Recursive and position-keyed: a branch is identified by its index in the list, a
    property by its name, so two nodes with the same names in a different arrangement do not
    agree.  Sorted where the document holds a BAG (`properties`) and in order where it holds
    a LIST (`oneOf`), which is the same split `codegen.bundle.subschemas` reads off the
    descent table.
    """
    if isinstance(node, bool):
        return ("bool", node)
    if not isinstance(node, dict):
        return ("scalar",)
    out: list[tuple] = []
    for keyword in SHAPE_LEAF:
        if keyword in node:
            held = node[keyword]
            out.append(
                (keyword, tuple(sorted(map(repr, held))) if isinstance(held, list) else repr(held))
            )
    for keyword in SHAPE_BY_NAME:
        held = node.get(keyword)
        if isinstance(held, dict):
            out.append((keyword, tuple(sorted((k, shape(v)) for k, v in held.items()))))
    for keyword in SHAPE_IN_LIST:
        held = node.get(keyword)
        if isinstance(held, list):
            out.append((keyword, tuple(shape(v) for v in held)))
    for keyword in SHAPE_ONE:
        if keyword in node:
            out.append((keyword, shape(node[keyword])))
    if isinstance(node.get("required"), list):
        out.append(("required", tuple(sorted(node["required"]))))
    return tuple(out)


def root_shape(canon: str) -> tuple:
    """:func:`shape` of a dump's canonical schema, which carries the node under `root`."""
    try:
        return shape((json.loads(canon) or {}).get("root"))
    except ValueError:
        return ()


def admits(node: dict) -> tuple[tuple[str, object], ...]:
    """A scalar node as the keywords that decide what it ADMITS, sorted.

    §3a's identity rule read over one node: ``codegen.catalogue.ANNOTATIONS`` -- `title`,
    `description`, `examples`, `default`, `$comment`, `deprecated` -- are dropped "because
    an annotation does not change what a node admits", and so is every ``x-`` extension,
    which `core/acceptance-policy-profile-ids.json`'s ``x-entity`` is one of.  What is left
    is the type word, the ``format`` and the bounds, which is exactly the key §3a's L1 layer
    is collected on -- so a node of the DOCUMENT and a canonical root schema of UPSTREAM'S
    reduce to the same tuple when the two describe one acceptance.

    Flat on purpose: this is a SCALAR's reading, and a node with any nested keyword
    (``properties``, ``items``, ``oneOf``) reduces to a tuple no constrained-scalar position
    can equal, so key 12 is silent there rather than wrong.
    """
    from codegen import catalogue as _catalogue

    return tuple(
        sorted(
            (k, json.dumps(v, sort_keys=True))
            for k, v in node.items()
            if k not in _catalogue.ANNOTATIONS and not k.startswith(("x-", "$"))
        )
    )


def names_nothing(sh: tuple) -> bool:
    """A structure with no NAMES and no VALUES cannot tell two subjects apart.

    The one guard the structure key needs, and it is measured rather than cautionary: every
    scalar alias of a document dumps as `{"type": "string"}` once the leaf keywords are
    dropped, so `core/experimental-feature-id.json`, `core/domain-name.json`,
    `core/country-code.json` and four more share one structure.  The key is silent there and
    identity -- which separates all seven -- is what binds them.
    """
    return not ({k for k, _ in sh} & {"properties", "patternProperties", "definitions", "enum"})


#: **How much of the union two field sets must share for a branch to be the match**, where
#: they are not equal.  A sibling pair of one union differs by a field or two and overlaps
#: heavily; two unrelated subjects overlap on the envelope fields alone -- ``status``,
#: ``context``, ``ext`` -- which is well under half of either set.  So the floor separates
#: "the same subject stated slightly differently" from "a different subject that happens to
#: be an envelope too", and a candidate below it is REFUSED with its score rather than
#: bound on the strength of three shared envelope keys.
_FIELD_SET_FLOOR = 0.5


#: :meth:`Join._ordinal_family`'s answer: each numbered arm's, and the sentence to give an
#: arm the dict does not carry.  A gate of that method is about the FAMILY and not about one
#: arm, so its refusal is the same sentence at every arm -- including an arm only the caller
#: knows about, which is why the default travels with the dict rather than being re-derived.
OrdinalFamily = tuple[dict[int, tuple[str | None, str]], str]


def _every_arm(family: set[str], stem: str, why: str) -> OrdinalFamily:
    """``why`` as the answer for every numbered arm of ``family``, and for any other."""
    out: dict[int, tuple[str | None, str]] = {}
    for word in family:
        tail = word[len(stem) :]
        if tail.isdigit():
            out[int(tail)] = (None, why)
    return out, why


def _fields(schema: str) -> frozenset[str] | None:
    """The property names a normalised schema states, or ``None`` where it states none.

    Read off ``properties`` at the root and through the combinators a branch of a union is
    reached by, because a branch's field set is what its own node states PLUS what the
    conjunction above it states -- the reading ``docs/reading-a-document.md`` requires of
    requiredness, applied to the keys.  ``None`` and not an empty set, so a caller can tell
    "states no fields" from "states an empty object" and refuse rather than match on a
    vacuous equality.
    """
    try:
        node = json.loads(schema)
    except (ValueError, TypeError):
        return None
    out: set[str] = set()

    def walk(n: object) -> None:
        if isinstance(n, dict):
            props = n.get("properties")
            if isinstance(props, dict):
                out.update(k for k in props if isinstance(k, str))
            for key in ("allOf", "anyOf", "oneOf"):
                held = n.get(key)
                if isinstance(held, list):
                    for one in held:
                        walk(one)
            for key in ("then", "else", "root"):
                if key in n:
                    walk(n[key])
        elif isinstance(n, list):
            for one in n:
                walk(one)

    walk(node)
    return frozenset(out) or None


#: **THE DECLARED MAPPINGS: a word whose target no key of this instrument reaches.**
#:
#: ``CLAUDE.md``'s four answers allow exactly one shape for a name that used to resolve and
#: no longer does -- MAP IT, naming the class of ours that holds the subject -- and "no key
#: reaches it" is not one of them.  Every entry here is MAP IT, the target is a class the
#: EMITTER wrote into ``_schemas`` from a document, and :meth:`Join.asserted` refuses an
#: entry the ours dump does not declare.
#:
#: **MEASURED, 2026-11-22: all 18 of these were BOUND before the alias layer was deleted and
#: unbound after**, while the published-name count fell 2,875 -> 2,857 and the ROW count
#: rose by 82.  A consumer imports a published name, so the name count is the gate and the
#: two disagreeing IS the finding.  They are not the circular rows ``BOUND-WITHOUT-A-KEY``
#: carried: each names a real emitted class, and the alias layer is only where the WORD is
#: spelled -- upstream spells it one way, this tree emits it another, and joining the two is
#: the whole purpose of the surface.
#:
#: **THREE OF THEM POINT AT A UNION BASE AND THAT IS ``adcp-client-python-lfir``'S LAST
#: STEP.**  ``Refine``, ``PublisherProperties`` and the alias spelling of
#: ``AuthorizedAgent`` were bound to a bare ``A | B``, so ``isinstance(x, Refine)`` could not
#: hold -- the contract's own sentence.  The re-emission minted the parent at each node
#: (``RefineItem`` with ``_BRANCH_DISCRIMINATOR = "scope"``, ``PublisherPropertySelector``
#: with ``"selection_type"``, ``AuthorizedAgentsItem`` with ``"authorization_type"``), so the
#: word points at the base and obligations 1 and 3 hold for the first time.
#: ``survey/union_aliases.py`` is the instrument that finds the rest; measured over trunk it
#: reports 57 words bound to a bare union and **9 addresses over these 3 subjects** where a
#: parent now exists.  ``at`` restricts an entry to the addresses whose binding is the union:
#: ``adcp.types.registry.AuthorizedAgent`` is a different, document-less subject and keeps it.
ASSERTED: dict[str, dict[str, object]] = {
    #: **THE FIVE WORDS `adcp.types.experimental_identity` PUBLISHED**, which upstream 10.2.1
    #: declares and which this tree stopped shadowing when that hand-written module was
    #: deleted (the owner, 2026-12-10: *"We cannot have any manually created class that
    #: describes a type from the JSON schema"*).  Sixteen of its twenty-one words bind through
    #: the ordinary keys; these five do not, and for two different reasons -- both of which
    #: this table is the stated answer to:
    #:
    #: * `AccountCapabilities`, `AgentOnboarding` and `GrantAbsentDetails` read
    #:   `NO-DOCUMENT-NO-SUBJECT`, because UPSTREAM composes them locally too -- each is a
    #:   hand-written subclass with no schema of its own on their side, so no structural key
    #:   has a node to join on.  The subject is nonetheless emitted here, from the document
    #:   each `why` names;
    #: * `TrustAgent` and `TrustGrant` were BOUND and unreachable: their home module was
    #:   `adcp.types.experimental_identity`, and with it gone the confinement rule served that
    #:   module's words at the compat roots under upstream's OTHER spelling for the same
    #:   class (`Agent`, `Grant`).  Naming the class directly is what outlives the layer.
    #:
    #: `GrantAbsentDetails` is worth reading as the collapsed-disjunction case §2's defaults
    #: table names: upstream pins `reason="grant_absent"`, ONE of the two values
    #: `error-details/agent-permission-denied.json`'s own enum admits, so their word is a
    #: pre-selected branch of a document we emit once and whole.
    #: **A NUMBERED BRANCH NAME WHOSE TABLE TARGET NAMED ITSELF.**  Upstream publishes
    #: `ListProductsResponse1` for `media-buy/list-products-response.json#/oneOf/0`; the join
    #: bound it to `adcp.types.domains.media_buy.list_products_response.ListProductsResponse1`
    #: -- a word THIS tree does not declare, so the row read `BOUND` and the import raised.
    #: Measured, that module declares `ListProductsResponseListed` at `#/oneOf/0` and
    #: `ListProductsResponseUnchanged` at `#/oneOf/1`; the first branch is the subject, which
    #: is also what `tests/test_response_status_gating.py` instantiates it with (`LISTED`).
    #: Its sibling `DeclineProposalsResponse1` needs no entry: that module declares the word
    #: itself, beside `DeclineProposalsResponseCompleted`, at the same `#/anyOf/0` node.
    "ListProductsResponse1": {
        "ours": "adcp.types._schemas.media_buy.list_products_response.ListProductsResponseListed",
        "why": "media-buy/list-products-response.json#/oneOf/0, the LISTED branch",
    },
    "AccountCapabilities": {
        "ours": "adcp.types._schemas.protocol.get_adcp_capabilities_response."
        "AccountManagementCapabilities",
        "why": "protocol/get-adcp-capabilities-response.json#/properties/account -- the "
        "account-management CAPABILITY block (supported_billing, required_for_products, "
        "agent_onboarding), not an account record. Titled by patches/capabilities-account-title "
        "from the block's own description, which is why the class is no longer spelled after "
        "the response root",
    },
    "AgentOnboarding": {
        "ours": "adcp.types._schemas.core.agent_onboarding.AgentOnboardingPosture",
        "why": "core/agent-onboarding.json#, whose own title is 'Agent Onboarding Posture'",
    },
    "GrantAbsentDetails": {
        "ours": "adcp.types._schemas.error_details.agent_permission_denied."
        "AgentPermissionDeniedDetails",
        "why": "error-details/agent-permission-denied.json#, titled 'Agent Permission Denied "
        "Details', required ['scope', 'reason'] with reason enum ['sandbox_only', "
        "'grant_absent']. Upstream's class pins one of the two values; this tree emits the "
        "document once with both",
    },
    "TrustAgent": {
        "ours": "adcp.types._schemas.trust.v1.trust.Agent",
        "why": "trust/v1/trust.json#/definitions/agent",
    },
    "TrustGrant": {
        "ours": "adcp.types._schemas.trust.v1.trust.Grant",
        "why": "trust/v1/trust.json#/definitions/grant",
    },
    "FormatId": {
        "ours": "adcp.types._schemas.core.format_id.FormatReferenceStructuredObject",
        "why": "core/format-id.json#, titled 'Format Reference (Structured Object)' with "
        "required agent_url and id. CLAUDE.md: format_id is the LIVE v1 addressing form and "
        "names a removal version at NO site -- 9 say deprecated with no target and 3 are not "
        "marked deprecated at all -- so losing the word is not a cleanup",
    },
    "BrandRef": {
        "ours": "adcp.types._schemas.core.brand_ref.BrandReference",
        "why": "core/brand-ref.json#; this tree spells the document's title in full",
    },
    "MacroResolutionCapability": {
        "ours": "adcp.types._schemas.core.macro_resolution_capability."
        "MacroProcessingCapability",
        "why": "core/macro-resolution-capability.json#",
    },
    "PlatformExtensionRef": {
        "ours": "adcp.types._schemas.core.platform_extension_ref.PlatformExtensionReference",
        "why": "core/platform-extension-ref.json#",
    },
    "ProviderIdentityMatchResponse": {
        "ours": "adcp.types._schemas.trusted_match.provider_identity_match_response."
        "IdentityMatchResponseProviderRouter",
        "why": "trusted-match/provider-identity-match-response.json#",
    },
    "StaleResponse": {
        "ours": "adcp.types._schemas.error_details.stale_response.StaleResponseDetails",
        "why": "error-details/stale-response.json#",
    },
    "C2paWatermarkAction": {
        "ours": "adcp.types._schemas.enums.c2pa_watermark_action.C2PAWatermarkAction",
        "why": "the same enumeration, spelled C2PA rather than C2pa -- a case difference no "
        "structural key crosses",
    },
    "MacroDialect": {
        "ours": "adcp.types._schemas.enums.macro_dialect.MacroDialectFamily",
        "why": "enums/macro-dialect.json's enumeration, named for the family it ranges over",
    },
    "MacroResolver": {
        "ours": "adcp.types._schemas.enums.macro_resolver.MacroProcessingActor",
        "why": "enums/macro-resolver.json's enumeration, named for the actor it ranges over",
    },
    "BrandIdentity": {
        "ours": "adcp.types._schemas.brand.Brand",
        "why": "brand.json#/definitions/brand is the subject; upstream publishes it from "
        "its own brand_discovery domain, which this tree compiles under brand",
    },
    # **THE THREE DISJOINT COLLAPSES, where one object of ours answered for two subjects of
    # theirs** (``survey/collapse.py``, re-measured 2026-11-23: 5 rows reported, 3 real).
    # Each row below re-points the word whose FIELD SET our previous target does not have;
    # the other word of each pair was already bound correctly and is untouched. The match is
    # the field set and the node, not the spelling.
    #
    # The other TWO of the five are NOT defects and get no row: upstream's
    # ``SyncAccountsCreditLimit`` and ``Setup`` carry ``adcp_version`` and
    # ``adcp_major_version`` on top of ``{amount, currency}`` and ``{expires_at, message,
    # url}``, and ``account/sync-accounts-response.json`` states that pair only at its ROOT,
    # through ``core/version-envelope.json`` -- the credit-limit node itself states exactly
    # the two properties ``core/account.json#/properties/credit_limit`` does. One subject at
    # two positions, which is the N:1 design, and upstream flattening the envelope onto a
    # nested class is not a statement about the subject.
    "Creative": {
        "ours": "adcp.types._schemas.creative.list_creatives_response.CreativesItem",
        "why": "creative/list-creatives-response.json#/properties/creatives/items -- the "
        "creative OBJECT, 28 fields against upstream's 27 at "
        "adcp.types.canonical_creative.Creative, jaccard 0.96. The one field ours has that "
        "theirs does not is `format_id`, which core/creative-asset.json STATES with "
        "deprecated: true, and CLAUDE.md's rule is that deprecated is metadata and not "
        "absence. The word was bound to "
        "protocol.get_adcp_capabilities_response.Creative -- the CAPABILITIES creative, 17 "
        "fields, 6% shared with the subject upstream's flat word means -- by a word-unique "
        "key. `CapabilitiesCreative` keeps that target and is correct",
        # Restricted: adcp.types.capabilities.Creative legitimately means the capabilities
        # creative, and this row is about the FLAT word only.
        "at": ("adcp.types",),
    },
    "Request": {
        "ours": "adcp.types._schemas.creative.preview_creative_request.Item",
        "why": "creative/preview-creative-request.json#/properties/requests/items -- the "
        "per-request ELEMENT, and the field set is IDENTICAL to upstream's 9 at "
        "adcp.types.domains.creative.preview_creative_request.Request (jaccard 1.00). It "
        "was bound to that document's ROOT (PreviewCreativeRequest, 18 fields) by a "
        "document+root-prefix key, which is the right document and the wrong node: the root "
        "is the request envelope and this word is one entry of its `requests` array. "
        "`LegacyPreviewCreativeRequest` keeps the root and is correct",
        "at": ("adcp.types",),
    },
    "Features": {
        "ours": "adcp.types._schemas.protocol.get_adcp_capabilities_response."
        "GetAdCPCapabilitiesResponseMediaBuyFeatures",
        "why": "protocol/get-adcp-capabilities-response.json"
        "#/properties/media_buy/properties/features -- the MEDIA BUY feature set, field set "
        "IDENTICAL to upstream's 10 at their Features1 (jaccard 1.00). It was bound to "
        "#/properties/signals/properties/features (SignalsFeatures, ONE field, 0% shared) "
        "by a document+identity key -- the same document, the wrong one of its two "
        "`features` positions. `SignalsFeatures` keeps the signals node and is correct, so "
        "the two words now answer the two subjects they name",
        "at": ("adcp.types.capabilities",),
    },
    # **THE ONE ROW OF 10,765 WHOSE VERDICT MOVED ACROSS THE RE-EMISSION, and it moved
    # because its old justification was the CIRCULAR one this table replaces.**  It was
    # ``BOUND-WITHOUT-A-KEY``: no key of the join reached the word, and the verdict was kept
    # on the ground that "the tree binds it today" -- where the thing binding it was
    # ``_adapter.py:59``, the artifact this join generates.  :meth:`Join.asserted`'s own
    # docstring says what that is worth ("for a word the ALIAS LAYER bound it answered with
    # the artifact this join is generating"), and a regeneration is exactly when such a
    # justification evaporates.  It left ``src/adcp/__init__.py``'s hand-written ``__all__``
    # advertising a word that raises ``AttributeError`` -- measured, the ONLY one of the 647
    # unaccounted names that any live ``__all__`` advertises, and the reason trunk was
    # reverted on 2026-11-23.
    #
    # The document is the non-circular evidence and it says the subject plainly.
    "VerifyBrandClaimsResponse": {
        "ours": "adcp.types._schemas.brand.verify_brand_claims_response."
        "VerifyBrandClaimsResponseBulk",
        "why": "brand/verify-brand-claims-response.json#, titled 'Verify Brand Claims "
        "Response (Bulk)' -- so §4's pascal_case(title) spells the Bulk and upstream "
        "spells the same document root without it. Its own description calls it the "
        "'Bulk response for `verify_brand_claims`', and this is the only response document "
        "the bundle states for that task, so the two words name one subject. HEAD's "
        "_adapter.py:59 bound exactly this pair; what is new here is the EVIDENCE, which "
        "survives the layer being deleted",
    },
    "AssetInstance": {
        "ours": "adcp.types._schemas.core.assets.asset_union.AssetVariant",
        "why": "core/assets/asset-union.json#'s root, the dispatching base over every "
        "asset variant; upstream's word has no document of its own behind it",
    },
    "InlineVastAsset": {
        "ours": "adcp.types._schemas.core.assets.vast_asset.VASTAssetInline",
        "why": "core/assets/vast-asset.json's inline delivery branch, pinned by "
        "delivery_type; upstream numbers the branch and this tree names it",
    },
    "UrlVastAsset": {
        "ours": "adcp.types._schemas.core.assets.vast_asset.VASTAssetUrl",
        "why": "core/assets/vast-asset.json's url delivery branch, pinned by delivery_type",
    },
    "InlineDaastAsset": {
        "ours": "adcp.types._schemas.core.assets.daast_asset.DAASTAssetInline",
        "why": "core/assets/daast-asset.json's inline delivery branch",
    },
    "UrlDaastAsset": {
        "ours": "adcp.types._schemas.core.assets.daast_asset.DAASTAssetUrl",
        "why": "core/assets/daast-asset.json's url delivery branch",
    },
    "AcceptedLoss": {
        "ours": "adcp.types._schemas.media_buy.request_proposals_response.LossesItem",
        "why": "the loss entry a proposal response carries; upstream publishes the word "
        "from its legacy continuation module and the subject is this element",
    },
    "LegacyProductFormatDeclaration": {
        "ours": "adcp.types._schemas.core.product_format_declaration."
        "ProductFormatDeclaration",
        "why": "core/product-format-declaration.json's root, the canonical format_kind + "
        "params contract upstream carried under this word",
    },
    "SyncCatalogsErrorResponse": {
        "ours": "adcp.types._schemas.media_buy.sync_catalogs_response.SyncCatalogsError",
        "why": "media-buy/sync-catalogs-response.json#/oneOf/1, the error branch whose "
        "status patches/ejmg pins to failed",
    },
    "VerifyBrandClaimsSignedResponse": {
        "ours": "adcp.types._schemas.brand.verify_brand_claims_response.SignedResponse",
        "why": "brand/verify-brand-claims-response.json#/definitions/signed_response",
    },
    "AuthorizedAgentsByPropertyId": {
        "ours": "adcp.types._schemas.adagents.PropertyIds",
        "why": "adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/0",
    },
    "AuthorizedAgentsByPropertyTag": {
        "ours": "adcp.types._schemas.adagents.PropertyTags",
        "why": "adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/1",
    },
    "AuthorizedAgentsByInlineProperties": {
        "ours": "adcp.types._schemas.adagents.InlineProperties",
        "why": "adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/2",
    },
    "AuthorizedAgentsByPublisherProperties": {
        "ours": "adcp.types._schemas.adagents.PublisherProperties",
        "why": "adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/3",
    },
    "AuthorizedAgentsBySignalId": {
        "ours": "adcp.types._schemas.adagents.SignalIds",
        "why": "adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/4",
    },
    "AuthorizedAgentsBySignalTag": {
        "ours": "adcp.types._schemas.adagents.SignalTags",
        "why": "adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/5",
    },
    "Refine": {
        "ours": "adcp.types._schemas.media_buy.get_products_request.RefineItem",
        "why": "the BASE at media-buy/get-products-request.json#/properties/refine/items, "
        "_BRANCH_DISCRIMINATOR = 'scope'. It was a bare ObjScopeAsk | ... union, so "
        "isinstance(x, Refine) could not hold; the parent is what the contract asks for",
    },
    "PublisherProperties": {
        "ours": "adcp.types._schemas.core.publisher_property_selector."
        "PublisherPropertySelector",
        "why": "the BASE at core/publisher-property-selector.json#, "
        "_BRANCH_DISCRIMINATOR = 'selection_type', replacing a bare three-branch union",
    },
    "AuthorizedAgent": {
        "ours": "adcp.types._schemas.adagents.AuthorizedAgentsItem",
        "why": "the BASE at adagents.json#/oneOf/1/properties/authorized_agents/items, "
        "_BRANCH_DISCRIMINATOR = 'authorization_type', replacing a bare six-branch union",
        "at": ("adcp.types.aliases",),
    },
    # **THE TWO WORDS THE OPTION D RE-EMISSION TOOK THE KEY OUT FROM UNDER** (the owner's DX
    # ruling of 2026-11-23, ``names._suffixed``).  Both were BOUND on a key that joins on a
    # WORD -- ``document+word`` and ``word-unique`` -- and a leaf-scoped rename moves the
    # word while the subject stays exactly where it was, so the key stops reaching a class
    # the tree still emits.  That is the staleness ``docs/adapter-surface-pipeline.md``
    # describes, reaching the half of the join a re-run cannot repair by itself: the table is
    # regenerated and the KEY is what no longer spans the gap.  Each target below is DERIVED
    # from the two OURS dumps and not chosen -- the node for one, the structural signature
    # inside the one module for the other, which is ``survey/repin_applied_decisions.py``'s
    # two readings applied by hand because ``ASSERTED`` is source and not a generated file.
    "UsageItem": {
        "ours": "adcp.types._schemas.account.report_usage_request.Item",
        "why": "account/report-usage-request.json#/properties/usage/items -- the SAME node "
        "the class upstream's word reached carried before the re-emission, which is the "
        "whole evidence: option D spelled the element `Item` where it spelled it "
        "`UsageItem`, and 2 rows (adcp.types.domains.account and "
        "adcp.types.domains.account.report_usage_request) joined on that word",
    },
    "Metric": {
        "ours": "adcp.types._schemas.core.canonical_optimization_goal.MetricMetric",
        "why": "core/canonical-optimization-goal.json's metric enumeration, which carries "
        "no node of its own (`method: enum`, `ref: None`) -- so the join is on its "
        "STRUCTURAL SIGNATURE c6f27477715bf63b inside its own module, and that signature "
        "names exactly one class bundle-wide. Option D renamed the enum `Metric` to "
        "`MetricMetric`, which took `Metric` out of `word-unique`'s reach as well: the "
        "bundle now emits three classes spelled `Metric` where it emitted one",
        # RESTRICTED, because 7 rows carry this word and 6 of them are BOUND to three other
        # subjects -- protocol's capability metric, compliance's test-controller metric and
        # two document classes option D also shortened onto the word. An unrestricted entry
        # would re-point six true bindings at a fourth subject.
        "at": ("adcp.types.registry",),
    },
}


#: **WHERE THE SUBJECT OR THE RULE LIVES, for a word upstream declared in a tree this
#: repository WITHDREW.**  A refusal's reason carries a citation and
#: ``tests/test_public_words_resolve.py::test_every_declared_refusal_cites_a_location_that``
#: ``_exists`` follows it, because "a declaration must be FOLLOWABLE, or it is not a
#: decision -- it is a stale reading".  Three of upstream's modules are gone from here --
#: ``_eager``, ``canonical_creative`` and ``validation`` -- so a reason phrased "declares it
#: at <one of those>" terminates nowhere and the gate is right to redden on it.
#:
#: Each entry names the LIVE location, measured rather than quoted: the rule these three
#: words asked for is ``adcp.types._base._refuse_at``, which ``CLAUDE.md`` names as the
#: thing that "gives the same answer ``strict_validate`` gives".  ``920a974f3`` proposed
#: ``adcp.types._base.strict_validate`` and that path does not exist -- ``_base`` binds
#: ``_refuse_at``, ``_strict_validation`` and ``refuse`` -- so this follows the measurement
#: and not the earlier note.
WITHDRAWN_RULE: dict[str, str] = {
    "is_canonical_format_kind": "adcp.types._base._refuse_at",
    "require_canonical_format_kind": "adcp.types._base._refuse_at",
    "validate_union": "adcp.types._base._refuse_at",
}


def _importable(module: str) -> bool:
    """Does ``module`` import HERE?  The one question the citation gate asks."""
    import importlib

    try:
        importlib.import_module(module)
    except Exception:  # noqa: BLE001 - any failure means the citation is unfollowable
        return False
    return True


def _cites(module: str, name: str, verdict: str) -> str:
    """The refusal reason for ``module.name``, phrased by whether it can be FOLLOWED.

    **"declares it at" IS A PROMISE AND IS ONLY MADE WHERE IT HOLDS.**  The gate parses that
    exact phrase out of the reason and imports what follows it, so using it for a module this
    tree does not have writes a citation that states nothing checkable -- which is how a
    stale refusal came to outrank a live decision about ``Format``.  Where upstream's
    declaring module is gone, the sentence says so, attributes it to UPSTREAM'S tree, and
    names the live location when :data:`WITHDRAWN_RULE` has one.
    """
    if _importable(module):
        return f"upstream declares it at {module}.{name}, which is {verdict}"
    live = WITHDRAWN_RULE.get(name)
    where = f"; the rule it asked for lives at {live}" if live else ""
    return (
        f"upstream's own tree carried it at {module}.{name}, a module this repository "
        f"withdrew, so upstream's statement cannot be followed here and the verdict a key "
        f"reached is {verdict}{where}"
    )


#: **THE 88 CLUSTER DECISIONS, APPLIED FROM THE JOURNAL AND NOT TRANSCRIBED.**
#: ``survey/apply_cluster_decisions.py`` parses
#: ``survey/cluster-decisions-wf_3758eba6-cb1.jsonl`` -- ten agents' 88 decisions, committed
#: verbatim because it was the only surviving copy -- and writes word -> target here, by
#: BUCKET: a row with a target binds its names, a row with an EMPTY target names a target
#: PER NAME and is reported for splitting rather than given a plurality, an
#: ``EMITTER_DEFECT`` is re-checked against today's tree, and a ``CLOSED_NO_SUBJECT`` gets
#: no row at all.
#:
#: Read from a FILE rather than inlined for the reason :data:`ASSERTED` is inlined: these are
#: derived, 336 of them, and re-running the instrument is how they change. ``ASSERTED`` stays
#: for the rulings a derivation cannot reach. Both go through :meth:`Join.asserted`, so both
#: are verified against the ours dump by the same clause.
_APPLIED_PATH = Path("survey/cluster-decisions-applied.json")


@functools.cache
def _applied() -> dict[str, dict[str, object]]:
    """The applied cluster decisions, or empty where the instrument has not been run."""
    if not _APPLIED_PATH.exists():
        return {}
    return {
        word: {"ours": row["target"], "why": row.get("why", "")}
        for word, row in json.loads(_APPLIED_PATH.read_text()).items()
    }


#: **THE SENTENCE ``survey/apply_cluster_decisions.py`` WRITES FOR A RE-CHECKED
#: ``EMITTER_DEFECT``**, which is the one marker a STEM row carries: the cluster whose
#: base the re-emission closed -- `lfir`'s three, measured, and any stem a future
#: re-emission closes after them.  Read as a PREFIX on the row's own ``why`` and never
#: re-listed here, which is that file's own discipline for its ``_NODE`` and ``_SPLITS``:
#: a marker copied out goes stale on its own, while the pattern re-reads the decision each
#: run, so a stem closed tomorrow joins :func:`stems_owed_flat` with nothing edited.
_STEM_CLOSED = "EMITTER_DEFECT closed by the re-emission"


def target_resolves(target: str) -> bool:
    """Does ``target`` name something this tree binds, OUTSIDE the ``_schemas`` dump?

    **THE DUMP IS ``_schemas`` AND THE SURFACE IS WIDER**, which this guard learned by
    refusing four true decisions: ``adcp.types.constraints.BrandDiscoveryColorValue`` and
    three siblings are constrained-scalar aliases in ``constraints.py``, which
    ``--dump-ours`` does not walk because it declares no document-bound class. Refusing them
    said "the decision is stale" about a target that resolves.

    It is an IMPORT and never a guess -- the name binds or it does not -- and it is the
    SECOND reading, so a target the dump declares never reaches it. One function so that
    ``survey/apply_cluster_decisions.py`` and :meth:`Join.asserted` cannot come apart about
    what counts as resolvable.
    """
    module, _, word = target.rpartition(".")
    if not module:
        return False
    try:
        held = importlib.import_module(module)
    except Exception:  # noqa: BLE001 - an unimportable module cannot be a target
        return False
    return hasattr(held, word)


class Join:
    def __init__(
        self,
        ours: dict,
        theirs: dict,
        bundle_dir: Path | None = None,
        aliases: ua.Oracle | None = None,
        prior: Join | None = None,
        is_prior: bool = False,
    ) -> None:
        assert theirs.get("version") not in (None, "", "unknown"), (
            "the upstream dump records no version, and every row below is a claim about one"
        )
        assert sorted(k for k, v in (theirs.get("relaxations") or {}).items() if v) == sorted(
            RELAX
        ), theirs.get("relaxations")
        assert sorted(k for k, v in (ours.get("relaxations") or {}).items() if v) == sorted(
            RELAX
        ), ours.get("relaxations")
        self.ours, self.theirs = ours, theirs
        self.version = theirs["version"]
        #: **UPSTREAM'S OWN SOURCE, FOR THE NAMES THEIR RUNTIME CANNOT ANSWER FOR**
        #: (`survey/upstream_aliases.py`).  Optional, because the keys below are complete
        #: without it and a run that has no git object to read still produces every row it
        #: produced before; where it IS supplied, a name upstream BINDS rather than declares
        #: stops being `NO-DOCUMENT-NO-SUBJECT` and becomes the document and the word their
        #: own statement names.
        self.aliases = aliases
        #: **THE SAME LADDER, ASKED OF OUR EMISSION OF THE BUNDLE UPSTREAM COMPILED**
        #: (:meth:`repin`).  Upstream 9.6.1 is pinned to bundle 3.2 and this tree now emits
        #: 3.3, so every key below that selects a candidate by CONTENT -- identity,
        #: structure, the ordinal family, the pinned consts -- is comparing two emissions of
        #: two DIFFERENT documents, and a content change invalidates it by construction.
        #: Attached, the join asks that ladder against the prior emission and transports its
        #: answer through the NODE; unattached, every key behaves exactly as before.
        self.prior = prior
        #: Set on the prior join itself: it must not consult :data:`ASSERTED` (whose targets
        #: name the CURRENT emission) and must not fall back on the LIVE tree (which is the
        #: current emission too).  Both would answer about 3.3 from inside the 3.2 reading.
        self.is_prior = is_prior
        #: :meth:`ordinal`'s answer for a WHOLE family, memoised on ``(document, stem)``.
        #: The key is decided family-wide (:meth:`_ordinal_family`) because its own gate
        #: asserts a bijection, so no arm's answer can be read without the others'.
        self._ordinal_families: dict[tuple[str, str], dict[int, tuple[str | None, str]]] = {}
        self._values: dict[str, frozenset[str]] = {}
        self._roots: dict[str, str] = {}
        #: **The DEDUP TWIN of a document our tree declares nothing at** (the three-way split,
        #: ``adcp-client-python-5wr6``): dotted doc -> the dotted doc our tree DOES declare
        #: the equal node at, or ``None``.  Keyed on the BUNDLE (two documents whose ROOTS
        #: are equal), never on the tree, so the evidence outlives the layer this join writes.
        self._twin: dict[str, str | None] = {}
        #: The root node of each document read while answering :func:`declared_twin`, so the
        #: comparison over the whole bundle costs one read per document however many rows ask.
        self._root_node: dict[str, object] = {}
        self._shapes: dict[str, tuple] = {}
        self._pools: dict[str, dict[str, str]] = {}
        #: :meth:`restored_declarations`' answer, taken once; see that method for why it is
        #: not read in this constructor.
        self._restored: frozenset[tuple[str, str]] | None = None
        #: :meth:`scalar_pool`'s collection, taken once over the whole bundle.
        self._scalars: dict[str, dict[str, tuple[tuple[tuple[str, object], ...], str]]] | None = (
            None
        )
        self.bundle_dir = bundle_dir
        #: The bundle's own documents, dotted as a module path is, so a document named in
        #: these rows is turned back into the PATH the bundle holds it at without a second
        #: spelling rule -- `sponsored_intelligence.si_capabilities` is a document only
        #: because `sponsored-intelligence/si-capabilities.json` is a file.
        self.documents: dict[str, str] = {}
        if bundle_dir is not None:
            from codegen import bundle as _bundle

            for path in _bundle.portable(bundle_dir):
                self.documents[path[: -len(".json")].replace("-", "_").replace("/", ".")] = path

        #: **THE JOIN REFUSES A BUNDLE THAT IS NOT THE ONE THE EMISSION READ, and that
        #: refusal is derived rather than pinned.**  The pointer pools, the ordinal families
        #: and the scalar catalogue are read off ``bundle_dir`` and compared against
        #: ``__adcp_schema__``, which the emitter wrote from the bundle IT read -- so the two
        #: have to be the same document set or every pointer key is walking documents the
        #: emission never saw.  Nothing records which bundle an emission came from, so the
        #: test is the dump's own references: **a document some declaration of ours names must
        #: be a document this bundle holds.**  Measured over the 3.3 emission: against
        #: ``schemas/cache/3.3`` 0 of its 1,125 referenced documents are missing, against
        #: ``schemas/cache/3.2`` **106 are** -- which is the state this instrument ran in
        #: while the 3.2 -> 3.3 bump was being read as 244 broken names.
        #:
        #: One-sided on purpose.  A bundle AHEAD of the emission is a legitimate state and
        #: already has a verdict (``DOCUMENT-WE-DO-NOT-COMPILE``); a bundle BEHIND it is the
        #: silent one, because every key still answers and answers about the wrong document.
        if bundle_dir is not None:
            named = {r["ref"][0] for r in ours["declarations"].values() if r.get("ref")}
            absent = sorted(named - set(self.documents.values()))
            if absent:
                raise SystemExit(
                    f"{len(absent)} documents this emission declares a class at are not in "
                    f"{bundle_dir} -- e.g. {', '.join(absent[:3])}. The bundle is BEHIND the "
                    "emission, so every pointer key below would walk a document the emitter "
                    "never read. Name the bundle the emission was compiled from."
                )

        self.their_modules = {m for r in theirs["declarations"].values() for m in r["modules"]}
        self.at: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
        self.their_word: dict[str, set[str]] = collections.defaultdict(set)
        self.by_their_sig: dict[str, list[str]] = collections.defaultdict(list)
        for key, row in theirs["declarations"].items():
            for mod in row["modules"]:
                for name in row["names"]:
                    self.at[(mod, name)].append(key)
            if row["sig"]:
                self.by_their_sig[row["sig"]].append(key)
            mod = self.declaring(key)
            if mod and key.startswith(mod + "."):
                self.their_word[mod].add(key[len(mod) + 1 :])
        for keys in self.by_their_sig.values():
            keys.sort(key=lambda k: (not k.startswith(THEIR_GEN + "."), k))

        D = ours["declarations"]
        self.by_doc: dict[str, list[str]] = collections.defaultdict(list)
        self.by_word: dict[str, list[str]] = collections.defaultdict(list)
        self.by_sig: dict[str, list[str]] = collections.defaultdict(list)
        self.in_module: dict[str, dict[str, str]] = collections.defaultdict(dict)
        #: **``(document, pointer)`` -> every declaration of ours at that node**, which is the
        #: one fact about a declaration that is neither a word nor a signature
        #: (``adcp.types._base.SchemaRef``, recorded by :func:`dump_ours` off
        #: ``__adcp_schema__``).  This is the index :meth:`repin` joins on, and it is the same
        #: index ``survey/repin_applied_decisions._by_ref`` builds for the sibling table --
        #: one subject, one key, two instruments that cannot come apart about it.
        self.at_ref: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
        for key, row in D.items():
            self.in_module[row["module"]][row["word"]] = key
            self.by_word[row["word"].lower()].append(key)
            if row["sig"]:
                self.by_sig[row["sig"]].append(key)
            if row["module"].startswith(OUR_GEN + "."):
                self.by_doc[row["module"][len(OUR_GEN) + 1 :]].append(key)
            ref = row.get("ref")
            if ref:
                self.at_ref[(ref[0], ref[1])].append(key)

    def root_of(self, doc: str) -> str:
        """The word OUR tree gives that document's ROOT, derived from the document's path.

        §1 derives a module's path from the document's and the root's name from the same
        words, so the root is the camel-cased last segment -- matched case-insensitively
        against the module's own declarations so an acronym's casing
        (`get_adcp_capabilities_response` -> `GetAdCPCapabilitiesResponse`) comes from the
        tree rather than from a table of acronyms here.
        """
        if doc in self._roots:
            return self._roots[doc]
        plain = "".join(p.title() for p in doc.rpartition(".")[2].split("_"))
        words = self.in_module.get(OUR_GEN + "." + doc, {})
        self._roots[doc] = next((w for w in words if w.lower() == plain.lower()), "")
        return self._roots[doc]

    def declared_twin(self, doc: str) -> str | None:
        """The document OUR tree declares ``doc``'s node at, or ``None``.

        **THE DEDUP, READ FROM THE BUNDLE AND NEVER FROM THE TREE** (the three-way split,
        ``adcp-client-python-5wr6``).  The bundle holds some documents twice -- every
        ``core/async-response-refs/...`` payload is a byte-identical twin of a
        ``media-buy/...`` one, measured 33 documents -- and §4's dedup declares the equal
        node ONCE, at the first document in document order, with the twin's module
        re-exporting it.  So ``self.by_doc`` holds nothing at the twin, and a row whose
        upstream declaration sits at the twin answered ``DOCUMENT-WE-DO-NOT-COMPILE`` --
        "a document states the subject and this tree does not compile it" -- for a subject
        this tree compiles and publishes under the same word one document over.

        The derivation is the BUNDLE's own equality and nothing else: two documents whose
        ROOTS are equal are one subject stated twice.  Reading the emitted module to find
        the re-export would be the circular verdict the ``BOUND-WITHOUT-A-KEY`` rule
        exists to prevent -- the artifact this join generates justifying the join.

        ``None`` where no other document's root is equal, or where SEVERAL are (a
        three-way equality this join refuses to guess inside), so the caller's verdict is
        the honest one rather than a silent pick.  ``doc`` itself is only asked about
        where the bundle holds it and our tree declares nothing at it, so the documents
        that DO declare are never re-derived here.
        """
        if doc in self._twin:
            return self._twin[doc]
        found: list[str] = []
        if self.bundle_dir is not None and doc in self.documents:
            from codegen import bundle as _bundle

            ours = self._root_node.setdefault(
                doc, _bundle.read(self.bundle_dir, self.documents[doc])
            )
            for other, path in self.documents.items():
                if other == doc or not self.by_doc.get(other):
                    continue
                theirs = self._root_node.setdefault(
                    other, _bundle.read(self.bundle_dir, path)
                )
                if ours == theirs:
                    found.append(other)
        self._twin[doc] = found[0] if len(found) == 1 else None
        return self._twin[doc]

    def declaring(self, key: str) -> str:
        mod = key
        while mod and mod not in self.their_modules:
            mod = mod.rsplit(".", 1)[0] if "." in mod else ""
        return mod

    def restored_declarations(self) -> frozenset[tuple[str, str]]:
        """``(module, word)`` for every declaration of ours sitting at UPSTREAM'S OWN BYTES.

        The intersection of two readings neither of which this function makes: the PATHS
        where upstream's own hand-written file is on disk byte for byte
        (:func:`survey.upstream_machinery.restored_paths`, blob identity against the commit
        the classification pins) and the declarations :func:`dump_ours` walked out of our
        live tree.  A module is in iff its file is upstream's; a word is in iff that module
        declares it.  Nothing is listed, so a module the restore lane lands tomorrow joins
        this set on the next run and a module whose bytes drift leaves it in the same breath.

        Keyed on the module and not on the word, which is the whole of why it is not
        :meth:`by_word`'s uniqueness with the gate relaxed -- see key 8.

        Cached on the instance beside the other indexes rather than computed in
        ``__init__``: the reading takes a ``git ls-tree`` and a row of the classification
        table, and a ``Join`` built to resolve one row owes neither.
        """
        if self._restored is not None:
            return self._restored
        prefix = "adcp.types."
        here = HERE.parent / "src" / "adcp" / "types"
        restored = {
            prefix + p.relative_to(here).with_suffix("").as_posix().replace("/", ".")
            for p in um.restored_paths()
        }
        self._restored = frozenset(
            (row["module"], row["word"])
            for row in self.ours["declarations"].values()
            if row["module"] in restored
        )
        return self._restored

    def is_restored(self, key: str) -> bool:
        """Is that declaration of ours upstream's own, in a file carrying upstream's bytes?

        The same reading as :meth:`restored_declarations`, asked of one candidate -- which is
        what the word keys need, because their question is "may this candidate be PROPOSED by
        a word" and not "which module did their statement name".
        """
        row = self.ours["declarations"].get(key)
        return row is not None and (row["module"], row["word"]) in self.restored_declarations()

    def shape_of(self, key: str) -> tuple:
        if key not in self._shapes:
            self._shapes[key] = root_shape(self.ours["declarations"][key]["schema"])
        return self._shapes[key]

    def root_declaration(self, doc: str) -> str | None:
        """The declaration of ours that document's ROOT compiles to, by its POINTER.

        `__adcp_schema__` is the class's own answer and `#` is the root pointer, so a class
        says this about itself.  A root type ALIAS carries no class attribute to say it with
        (`codegen/render.py` binds its ref at module scope), and for those the root is the
        word :func:`root_of` derives from the document's own path -- the derivation already
        in this file, not a second one.
        """
        path = self.documents.get(doc)
        for word, key in self.in_module.get(OUR_GEN + "." + doc, {}).items():
            ref = self.ours["declarations"][key].get("ref")
            if ref and list(ref) == [path, "#"]:
                return key
            if ref is None and word == self.root_of(doc):
                return key
        return None

    def pointer_pool(self, doc: str) -> dict[str, str]:
        """**EVERY DECLARATION OF OURS THE DOCUMENT STATES, AND THE POINTER THAT STATES IT.**

        Upstream's generator and ours read ONE document and disagree about where a node's
        class goes, in exactly one way: at a `$ref` theirs INLINES the referenced document
        into the referring module and ours keeps the referenced document's own class.  So
        the subjects a document states are of two kinds, and both are pointers IN THAT
        DOCUMENT:

        * a node the document declares inline -- ours is the declaration in the document's
          own module, carrying that pointer in its `__adcp_schema__`;
        * a node the document states a `$ref` at -- ours is the ROOT declaration of the
          document referenced, and the pointer is where the reference stands.

        `codegen.bundle.references` is the reference census, which is the project's one walk
        over the descent table, and `document_for` resolves a reference's URI to the
        document the bundle holds -- so the pool is read off the DOCUMENT and not off either
        tree's module graph.  A reference at a RULE position is kept here deliberately: the
        pool is a candidate set gated below, not a claim that a type was lowered.

        Returns our declaration key -> the pointer in `doc` that reaches it.  Empty when no
        bundle was given, which makes the keys that read it silent rather than wrong.
        """
        if doc in self._pools:
            return self._pools[doc]
        pool: dict[str, str] = {}
        path = self.documents.get(doc)
        if self.bundle_dir is None or path is None:
            self._pools[doc] = pool
            return pool
        from codegen import bundle as _bundle

        for key in self.by_doc.get(doc, []):
            ref = self.ours["declarations"][key].get("ref")
            pool[key] = ref[1] if ref and ref[0] == path else ""
        document = _bundle.read(self.bundle_dir, path)
        for pointer, uri, _position in _bundle.references(document):
            target = _bundle.document_for(uri, list(self.documents.values()))
            if not target:
                continue
            dotted = target[: -len(".json")].replace("-", "_").replace("/", ".")
            root = self.root_declaration(dotted)
            if root is not None and root not in pool:
                pool[root] = pointer or "#"
        self._pools[doc] = pool
        return pool

    def inner_without_a_node(self, doc: str) -> list[str]:
        """The declarations of ``doc``'s module that record NO node, which is an emitter gap.

        ``dump_ours`` reads a declaration's node off ``__adcp_schema__``, and the emitter
        writes that ``ClassVar`` on a document's ROOT and on the classes it declares with one
        -- not on an inner ``StrEnum``.  Measured over the 3.3 emission: **2,924 of 3,818
        declarations carry a node and 894 do not**, and ``media-buy/product-fields.json`` is
        the shape that costs the most -- ``ProductResponseFields`` claims ``#`` and the
        ``items`` enum beside it, ``Item``, carries nothing.  So a node-keyed re-pin has no
        position for it, although the subject is perfectly well determined: it is the one
        inner node of THIS document our walk declares and did not write a pointer for.

        **THE GATE IS THAT THERE IS EXACTLY ONE, ON BOTH SIDES** (:meth:`repin`).  A module
        is a document, one per document by §1, so "the inner declaration of this document
        whose position the emitter did not record" names one subject wherever the count is
        one -- and where it is not one, two subjects share the description and the row is
        refused rather than guessed at.  Nothing here reads a letter of either spelling.

        **AND THE REAL REPAIR IS IN THE EMITTER, not here**: a ``__adcp_schema__`` on the
        inner class would make this method answer the empty list and the node key reach every
        row directly.  That is ``codegen/render.py``'s and not this instrument's.
        """
        return sorted(
            key
            for key in self.by_doc.get(doc, [])
            if not self.ours["declarations"][key].get("ref")
        )

    def a_discriminator_with_no_class(self, doc: str, pool: dict[str, str], hit: str) -> str:
        """Why the consts key must refuse `hit`: its node states a DISCRIMINATOR and we emit
        no class at it.

        **THE CONDITION IS THE DOCUMENT'S AND NEEDS NOTHING FROM OUR TREE** (the owner's
        re-ruling of 2026-11-20, in the form the fifth attempt identified).  The guard that
        was asked for first -- "the candidate is a branch of a union the word denotes" --
        cannot be evaluated at the nodes it has to cover: `AuthorizedAgents1`'s subject in
        our tree is listed as a branch of NOTHING and no declaration of ours carries the
        pointer `/oneOf/1/properties/authorized_agents/items`, because **the base class at
        that node has not been emitted** (`adcp-client-python-lfir`, 25 such nodes).  So
        there is no union of ours to compare against, and every candidate-side reading of
        "is a branch" answers no.

        What IS evaluable is the document: the node states
        `discriminator propertyName=authorization_type` beside a six-branch `oneOf`, and our
        walk emits no class there.  Where that holds, the only candidates the pool can offer
        are the BRANCHES, the subject is the base we have not emitted, and a consts match
        picks a branch for whatever word asked -- which is the retarget this refuses.

        **DERIVED FROM THE BUNDLE AND NEVER FROM A LIST OF TODAY'S POINTERS**, which is the
        reason the ruling gives and the same one `document+consts` itself turns on: a list
        passes forever on a node nobody wrote down.  `survey/discriminated_without_base.py`
        enumerates exactly this set and is the lane that owns it -- but it is a SCRIPT, not a
        reader: it walks at module scope and prints, so importing it would run a survey.  The
        eight lines below are its `walk` asked of one pointer instead of the whole bundle,
        and the node set is the bundle's either way.

        Returns the reason, or `""` where the guard does not hold.
        """
        if self.bundle_dir is None:
            return ""
        path = self.documents.get(doc)
        pointer = pool.get(hit)
        if path is None or not pointer:
            return ""
        from codegen import bundle as _bundle

        document = _bundle.read(self.bundle_dir, path)
        # The pool spells a pointer with its `#` root, which is not a step.
        at = [k for k in pointer.lstrip("#").split("/") if k]
        emitted = {p for p in pool.values() if p}
        # Every ancestor of the candidate's own pointer, longest first: the discriminator
        # sits at the COMBINATOR's node and the candidate at one of its branches.
        for depth in range(len(at) - 1, 0, -1):
            here, node = "/" + "/".join(at[:depth]), document
            for step in at[:depth]:
                # A JSON pointer steps into a LIST as readily as into an object -- the
                # branches of a `oneOf` are indexed -- and walking only dicts was the sixth
                # attempt's bug: `/oneOf/1/...` stopped at `1` and every ancestor was skipped.
                if isinstance(node, dict):
                    node = node.get(step)
                elif isinstance(node, list) and step.isdigit() and int(step) < len(node):
                    node = node[int(step)]
                else:
                    node = None
                if node is None:
                    break
            if not isinstance(node, dict):
                continue
            branches = node.get("oneOf") or node.get("anyOf")
            if not (isinstance(node.get("discriminator"), dict) and branches):
                continue
            if here in emitted:
                return ""
            key = node["discriminator"].get("propertyName")
            return (
                f"{doc}{here} states discriminator propertyName={key!r} beside a "
                f"{len(branches)}-branch combinator and our "
                f"walk emits no class at it, so the only candidates there are its branches "
                f"and the subject is the base (adcp-client-python-lfir); a consts match on a "
                f"branch is a retarget of the word that denotes the node"
            )
        return ""

    def scalar_pool(self, doc: str) -> dict[str, tuple[tuple[tuple[str, object], ...], str]]:
        """**EVERY CONSTRAINED-SCALAR POSITION THE DOCUMENT STATES, AND WHAT WE LOWERED IT TO.**

        ``pointer -> (what the position admits, the symbol ``adcp.types.constraints``
        declares for it)``, for the one document.  The source is §3a's L1 catalogue read
        exactly as ``codegen/emit.py`` reads it -- ``catalogue.collect_scalars(bundle,
        constraints.SPELLING's keywords, constraints.symbol)`` -- so the symbol at a pointer
        is the compiler's own answer and not a derivation of this script's.

        One collection for the whole bundle, cached, because the layer is a reading of the
        BUNDLE and not of a document (that module's own sentence) and 568 documents state
        one.  Empty when no bundle was given, which makes key 12 silent rather than wrong.
        """
        if self._scalars is None:
            self._scalars = collections.defaultdict(dict)
            if self.bundle_dir is not None:
                from codegen import catalogue as _catalogue
                from codegen import constraints as _constraints

                layer = _catalogue.collect_scalars(
                    self.bundle_dir,
                    frozenset(kw for kw, _ in _constraints.SPELLING),
                    _constraints.symbol,
                )
                for entry in layer.entries.values():
                    for at in entry.positions:
                        node = {"type": at.kind, **dict(at.constraints)}
                        if at.format is not None:
                            node["format"] = at.format
                        dotted = at.document[: -len(".json")].replace("-", "_").replace("/", ".")
                        self._scalars[dotted][at.pointer] = (admits(node), entry.name)
        return self._scalars.get(doc, {})

    def public(self, key: str) -> list[str] | None:
        """The public path to prefer for a declaration, or ``None`` where only a private one is.

        **A DOMAIN SPELLING BEATS THE FLAT ONE, which is the ordering and not the length.**
        ``adcp.types`` is the shortest module name on the surface, so the plain
        ``(len, name, word)`` sort made the flat word win for every declaration a domain also
        publishes -- which is the one answer this project has never given: the supported path
        for a declaration the bundle states is its DOMAIN's, and ``adcp.types.<word>`` is
        reading 10's compatibility spelling.  So the flat pair (:data:`OUR_FLAT`, recorded at
        ``adcp.types``) sorts last and reaches only the declarations no domain carries --
        ``content_standards/get-content-standards-response.json``'s first branch is the
        measured one, withheld from its domain by the positional-name ruling and still
        published flat.
        """
        held = self.ours["declarations"].get(key)
        if held is None:
            # **A TARGET OUTSIDE THE ``_schemas`` DUMP IS ITS OWN PUBLIC PATH.**
            # `target_resolves` admits `adcp.types.constraints.BrandDiscoveryColorValue` and
            # three sibling constrained scalars, which `--dump-ours` does not walk because
            # they are not document-bound classes. There is no domain pair to rank for such
            # a name: the module that binds it IS the supported path, so the statement
            # written is `from adcp.types.constraints import <Name>`.
            module, _, word = key.rpartition(".")
            return (module, word) if module else None
        paths = held["public"]
        if not paths:
            return None
        return sorted(paths, key=lambda p: (p[0] == "adcp.types", len(p[0]), p[0], p[1]))[0]

    def _their_fields(self, doc: str, word: str) -> frozenset[str] | None:
        """The field set upstream's ``word`` states in ``doc``, or ``None``.

        Keyed the way the consts gate keys: the word appears in a declaration's ``names``
        and that declaration's module names this document.  One row answers; a word reached
        from two documents is a different subject and is not this family's.
        """
        for key, row in self.theirs["declarations"].items():
            if word in row["names"] and their_document(self.declaring(key)) == doc:
                return _fields(row["schema"])
        return None

    # -- the ordinal key, family by family and never row by row
    def ordinal(self, doc: str, stem: str, n: int) -> tuple[str | None, str]:
        """``<stem><n>``'s branch of ours, read out of the WHOLE family's assignment.

        **THE THIRD GATE IS THAT THE FAMILY IS AN INJECTION, AND NOT HAVING IT PUBLISHED A
        WORD OVER THE WRONG SUBJECT.** The two gates below already assert a BIJECTION --
        ``len(family) == len(branches) + 1`` is "one root plus its arms", one of theirs per
        one of ours -- and then every arm was scored INDEPENDENTLY, so nothing stopped two of
        their arms taking one branch of ours while a branch of ours took none. Measured over
        the 2026-12-08 primary join: **7 of 86 families bound non-injectively, 113 rows**,
        and the worst of them is the whole reason this method changed:

            upstream 9.6.1 `Deployment2` is `type: Literal['agent']` + `agent_url` -- their
            own `aliases.py:1201` reads `AgentDeployment = Deployment2` -- and it bound to
            our `DeploymentPlatform`, which `Deployment1` had already taken.

        `adcp.AgentDeployment` was `DeploymentAgent` at `a177b7bcc` and became
        `PlatformDeployment`'s subject with nothing raising, which `CLAUDE.md` names the worst
        available outcome: *"a public word that changes meaning while staying importable"*.

        **AND THE CAUSE IS THE BUNDLE BUMP, WHICH IS WHAT MAKES REFUSING THE REPAIR RATHER
        THAN RE-SCORING.** `core/deployment.json#/oneOf/1` gained nine properties between
        AdCP 3.2.7 and 3.3.0, so upstream's 7-field `Deployment2` no longer EQUALS our
        16-field `DeploymentAgent`; the scorer fell through to "best overlap", and
        `DeploymentPlatform` -- still 7 fields, sharing 6 of them -- scored 0.75 against
        `DeploymentAgent`'s 0.44. That is exactly the comparison :meth:`repin`'s docstring
        says is "invalidated by construction" across a bump. :meth:`repin` never ran, because
        it is a LAST EXIT reached only by a row that did not bind, and this row bound -- to
        the wrong class. So the key must refuse where it cannot produce the injection it has
        already asserted, and the refusal is what hands the row to the node re-pin, which
        transports it correctly: `DeploymentAgent` at `core/deployment.json#/oneOf/1`.

        A family already injective is untouched, which is the whole of the risk control: this
        gate can only turn a binding into a refusal, never into a different binding.
        """
        key = (doc, stem)
        if key not in self._ordinal_families:
            self._ordinal_families[key] = self._ordinal_family(doc, stem)
        answers, default = self._ordinal_families[key]
        return answers.get(n, (None, default))

    def _ordinal_family(self, doc: str, stem: str) -> OrdinalFamily:
        """Every arm of ``doc``'s ``stem`` family, assigned INJECTIVELY or refused.

        Three steps, and the first is the whole of what the key used to be:

        1. score every arm over every branch (:meth:`_ordinal_arm`), exactly as before;
        2. **settle** -- an uncontested branch is the arm's, and where several arms chose one
           branch the arm whose FIELD SETS WERE EQUAL keeps it, because an equality outranks
           an overlap and there is nothing to choose when only one arm has one;
        3. **force** -- with every other arm settled, one arm and one branch left is not a
           choice at all: the gate above asserted a bijection, so the pairing is derived.
           Anything still unsettled is REFUSED, naming the arms it collided with.
        """
        family = set()
        for mod in self.their_word:
            if their_document(mod) == doc:
                family |= {
                    w for w in self.their_word[mod] if re.fullmatch(re.escape(stem) + r"\d*", w)
                }
        root_key = self.in_module.get(OUR_GEN + "." + doc, {}).get(stem)
        branches = self.ours["declarations"][root_key]["branches"] if root_key else []
        if not branches:
            return _every_arm(family, stem, f"no union root of ours spells {stem!r} in {doc}")
        if stem not in family or len(family) != len(branches) + 1:
            return _every_arm(
                family,
                stem,
                f"their {stem!r} family is {len(family)} and our branches are "
                f"{len(branches)}: not one root plus its arms",
            )
        refused = self._ordinal_consts_gate(doc, stem, branches)
        if refused is not None:
            return _every_arm(family, stem, refused)
        arms = list(range(1, len(branches) + 1))
        proposed = {n: self._ordinal_arm(doc, stem, n, list(branches)) for n in arms}
        settled: dict[int, tuple[str, str]] = {}
        #: An arm that chose NOTHING did not collide with anything, so this is the refusal it
        #: keeps unless a later step settles it.  Conflating the two would report a collision
        #: that never happened, and the reason is the only thing a reader of the table has.
        own: dict[int, str] = {n: why for n, (t, why, _eq) in proposed.items() if not t}
        chose: dict[str, list[int]] = collections.defaultdict(list)
        for n, (target, _why, _equal) in proposed.items():
            if target:
                chose[target].append(n)
        for target, claimants in sorted(chose.items()):
            if len(claimants) == 1:
                settled[claimants[0]] = (target, proposed[claimants[0]][1])
                continue
            #: **THE PINS BREAK A COLLISION BEFORE THE FIELD SETS DO, because a pinned value
            #: says WHICH instance and a field set only says which words.**  Measured on
            #: ``media-buy/create-media-buy-response.json``: their ``CreateMediaBuyResponse2``
            #: and ``...3`` state the SAME field set and our ``CreateMediaBuyError`` equals it
            #: exactly, so both arms claim it and ``EQUAL`` cannot choose -- but arm 3 pins
            #: ``status: submitted`` against that branch's ``status: failed``, which the
            #: document refuses outright.  Vetoing it leaves arm 2 alone on the branch and
            #: FORCES arm 3 onto ``CreateMediaBuyResponseAsync``, which is ``#/oneOf/2`` and
            #: its own position.  This is :meth:`_ordinal_consts_gate`'s comparison applied
            #: where it can DECIDE rather than only where it can veto the whole family.
            viable = [n for n in claimants if not self._pins_contradict(doc, stem, n, target)]
            if len(viable) == 1:
                settled[viable[0]] = (
                    target,
                    f"{proposed[viable[0]][1]}; of the {len(claimants)} arms of {stem} that "
                    "chose this branch it is the only one whose pinned values this branch "
                    "does not contradict",
                )
                continue
            equal = [n for n in (viable or claimants) if proposed[n][2]]
            if len(equal) == 1:
                settled[equal[0]] = (
                    target,
                    f"{proposed[equal[0]][1]}; of the {len(claimants)} arms of {stem} that "
                    "chose this branch it is the one whose field sets are EQUAL",
                )
        #: **RE-ASK THE UNSETTLED ARMS OVER THE UNCLAIMED BRANCHES, and accept only an
        #: INJECTION.**  Not a new rule: the same scorer, over a smaller candidate set, which
        #: is what lets the tiers that were never reached do their work.  Measured on
        #: ``media-buy/request-proposals-response.json``: all four arms chose
        #: ``RequestProposalsResponseSubmitted``, arm 4 kept it on its pins, and with that
        #: branch gone the remaining three field sets are EQUAL at the three ``*Completed``
        #: branches -- so ``_ordinal_arm``'s pinned-consts tier fires and ``outcome``
        #: (``proposed`` / ``products_available`` / ``rejected``) names one each.
        def unclaimed() -> tuple[list[int], list[str]]:
            taken = {t for t, _ in settled.values()}
            return (
                [n for n in arms if n not in settled],
                [b for b in branches if b not in taken],
            )

        for _round in range(len(branches)):
            left, free = unclaimed()
            if not left or not free:
                break
            again = {n: self._ordinal_arm(doc, stem, n, free) for n in left}
            picked = [t for t, _why, _eq in again.values() if t]
            if not picked or len(picked) != len(set(picked)):
                break
            for n, (target, why, _eq) in again.items():
                if target:
                    settled[n] = (
                        target,
                        f"{why}; asked over the {len(free)} of our {len(branches)} branches "
                        f"no other arm of {stem} had already settled on",
                    )
        left, free = unclaimed()
        if len(left) == 1 and len(free) == 1:
            settled[left[0]] = (
                free[0],
                f"the family is one root plus its arms and our other {len(branches) - 1} "
                f"branches are settled, so {stem}{left[0]} is FORCED onto the one remaining "
                "branch",
            )
            left, free = [], []
        out: dict[int, tuple[str | None, str]] = dict(settled)
        for n in left:
            mine = proposed[n][0]
            if not mine:
                out[n] = (None, own[n])
                continue
            rivals = ", ".join(f"{stem}{m}" for m in sorted(set(chose[mine]) - {n}))
            out[n] = (
                None,
                f"{stem}{n} chose {mine.rpartition('.')[2]} ({proposed[n][1]}) and so did "
                f"{rivals}, with nothing to separate them: the family is one root plus its "
                "arms, so two words of theirs cannot denote one branch of ours. "
                f"{len(free)} of our {len(branches)} branches are unclaimed",
            )
        return out, f"{stem}'s family has {len(branches)} arms and this is not one of them"

    def _their_consts(self, doc: str, word: str) -> dict[str, object]:
        """The values upstream's ``word`` PINS in ``doc``, keyed the way the consts gate keys."""
        for key, row in self.theirs["declarations"].items():
            if word in row["names"] and their_document(self.declaring(key)) == doc:
                return consts(row["schema"])
        return {}

    def _pins_contradict(self, doc: str, stem: str, n: int, branch: str) -> bool:
        """Does ``branch`` pin a value ``stem``\\ ``n`` pins DIFFERENTLY, on a shared key?

        A shared key pinned to two values is the one comparison that is decisive without
        being a ranking: the branch's own node admits exactly the value it pins, so an arm
        pinning another is an instance that branch REFUSES.  No shared key is not evidence
        either way and answers ``False``.
        """
        mine = consts(self.ours["declarations"][branch]["schema"])
        theirs = self._their_consts(doc, f"{stem}{n}")
        return any(mine[k] != theirs[k] for k in mine.keys() & theirs.keys())

    def _ordinal_consts_gate(self, doc: str, stem: str, branches: list[str]) -> str | None:
        """The second gate, over the WHOLE family: every property both sides pin must agree."""
        for i, branch in enumerate(branches, start=1):
            mine = consts(self.ours["declarations"][branch]["schema"])
            theirs = self._their_consts(doc, f"{stem}{i}")
            shared = set(mine) & set(theirs)
            bad = {k for k in shared if mine[k] != theirs[k]}
            if bad:
                return (
                    f"arm {i} of {stem} disagrees on {sorted(bad)}: ours "
                    f"{ {k: mine[k] for k in bad} } theirs { {k: theirs[k] for k in bad} }"
                )
        return None

    def _ordinal_arm(
        self, doc: str, stem: str, n: int, branches: list[str]
    ) -> tuple[str | None, str, bool]:
        """One arm's choice over ``branches``, and whether the FIELD SETS WERE EQUAL.

        The third element is what :meth:`_ordinal_family` settles a collision with, and it
        is the only thing added here: an equality is a fact about two sets and an overlap is
        a ranking, so where both reach one branch the equality is the one that decided.
        """
        # **THE BRANCH IS CHOSEN BY FIELD SET AND NEVER BY ORDINAL**, which is the whole
        # of this repair.  What stood here was ``return branches[n - 1]``: upstream's
        # ``<stem><n>`` took OUR branch at position ``n``, so the match was positional and
        # upstream's numbering had to agree with our emission order for the answer to be
        # right.  It does not.  Measured on ``media-buy/build-creative-response.json``:
        # upstream's ``BuildCreativeResponse2`` leads with ``errors`` and is the ERROR
        # branch, while our branch 2 is ``BuildCreativeMultiSuccess`` -- so the ordinal
        # bound the error word to the multi-success class.  The names suggest the opposite
        # of the truth, which is why the rule is to read the BODY and not the number.
        #
        # The consts gate above is kept and is not what decides: it VETOES a family whose
        # pinned values disagree, and a sibling pair whose pins do not conflict passes it
        # untouched.  A veto cannot choose, so the choice is made here.
        theirs_fields = self._their_fields(doc, f"{stem}{n}")
        if theirs_fields is None:
            return None, f"{stem}{n} states no field set to match our branches against", False
        scored = []
        for branch in branches:
            mine = _fields(self.ours["declarations"][branch]["schema"])
            if mine is None:
                continue
            shared = len(mine & theirs_fields)
            union = len(mine | theirs_fields) or 1
            scored.append((mine == theirs_fields, shared / union, shared, branch))
        if not scored:
            return None, f"no branch of our {stem} root states a field set to match", False
        scored.sort(reverse=True)
        # **A TIE IS A TIE AT WHATEVER SCORE IT HAPPENS AT, AND READING IT AS ONLY AN
        # EQUALITY LEFT A COIN-FLIP IN THE KEY.**  What stood here was
        # ``[one for one in scored if one[0]]`` -- the branches whose field sets EQUAL theirs
        # -- so the pinned-consts and behaviour tiers below were reachable only from a tie at
        # 1.00, and a tie at any other score fell through to ``scored[0]``, which
        # ``sort(reverse=True)`` resolves by the branch's dotted PATH: alphabetically,
        # descending, on no evidence at all.
        #
        # Measured on ``media-buy/request-proposals-response.json``: our
        # ``ProposedCompleted``, ``ProductsAvailableCompleted`` and ``RejectedCompleted``
        # state the SAME 25 fields, so all three score 0.64 against every arm of theirs and
        # all three arms took ``RejectedCompleted`` -- the alphabetical last. What separates
        # them is `outcome`, which each of them PINS (`proposed` / `products_available` /
        # `rejected`) and which the tier below reads. So the tie is computed off the SCORE and
        # an equality is simply the tie at 1.00.
        tied = [one for one in scored if (one[0], one[1]) == (scored[0][0], scored[0][1])]
        if len(tied) > 1:
            # **THE SECOND KEY IS WHAT THE BRANCH PINS, and the family that needs it is the
            # terminal one.**  Measured: every row the field set alone leaves ambiguous is an
            # error or submitted branch -- `*Response2`, `*ErrorResponse`, `Legacy*Response`,
            # 14 of them -- because a terminal branch states `errors`, `context`, `ext`,
            # `status`, `message` and `task_id` whatever terminal it is.  The field set cannot
            # tell `failed` from `submitted` because both state the same WORDS; what differs
            # is the VALUE pinned on `status`, which :func:`consts` already reads and which the
            # gate above uses only to veto.  A veto cannot choose, so it chooses here.
            at = (
                f"field sets equal at {len(tied)} branches"
                if scored[0][0]
                else f"a field-set overlap of {scored[0][1]:.2f} is the best at {len(tied)} "
                "branches and separates none of them"
            )
            theirs_consts = self._their_consts(doc, f"{stem}{n}")
            if theirs_consts:
                agreeing = [
                    one
                    for one in tied
                    if (mine := consts(self.ours["declarations"][one[3]]["schema"]))
                    and not any(
                        mine[k] != theirs_consts[k] for k in mine.keys() & theirs_consts.keys()
                    )
                    and (mine.keys() & theirs_consts.keys())
                ]
                if len(agreeing) == 1:
                    return (
                        agreeing[0][3],
                        f"{at}; pinned {sorted(theirs_consts)} identifies one",
                        bool(scored[0][0]),
                    )
            # **AND BEHAVIOUR IS THE THIRD KEY, reached exactly where the other two tie**
            # (the owner, 2026-11-22).  The field sets are equal at several branches and the
            # pinned consts do not separate them either, so what is left is which branch
            # ADMITS what theirs admits -- asked of the DOCUMENT through ``_refuse_at``, not
            # of the class.
            chosen, why = self.behavioural(doc, f"{stem}{n}", [one[3] for one in tied])
            if chosen is not None:
                return chosen, why, bool(scored[0][0])
            return (
                None,
                f"{stem}{n}: {at}, what it pins does not identify one of them, and {why}",
                False,
            )
        best = scored[0]
        if not best[0] and best[1] < _FIELD_SET_FLOOR:
            # **THE FLOOR IS A FIELD-SET JUDGEMENT AND BEHAVIOUR OVERRULES IT**, because the
            # two generators disagree about WHICH properties a branch states far more often
            # than about which instances it accepts: upstream inlines a `$ref` and we keep
            # the referenced class, so the words differ and the accepted set does not.  Asked
            # over every branch of the root and not only the closest, since a low overlap is
            # exactly the case where the closest is the wrong one.
            chosen, why = self.behavioural(doc, f"{stem}{n}", list(branches))
            if chosen is not None:
                return chosen, why, False
            return (
                None,
                f"{stem}{n}'s closest branch shares {best[2]} of {len(theirs_fields)} "
                f"fields ({best[1]:.2f} of the union), below the {_FIELD_SET_FLOOR} floor, "
                f"and {why}",
                False,
            )
        how = "field sets equal" if best[0] else f"best field-set overlap {best[1]:.2f}"
        return best[3], f"{how}; consts agree", bool(best[0])

    def admits(self, branch_key: str, payload: object) -> bool | None:
        """Does OUR ``branch_key`` admit ``payload``?  Asked through ``_refuse_at``.

        **AND ASKED OF THE DOCUMENT AND NOT OF THE CLASS**, which is the whole reason this
        is the key that can separate what the others cannot.  ``_refuse_at`` resolves the
        requiredness CONJUNCTION -- the branch node AND every ancestor that applies to the
        same instance -- and gives the same answer ``strict_validate`` gives, where a bare
        constructor gives a different and wrong one (CLAUDE.md, "a test that grades wire
        behaviour must go through ``strict_validate``").

        ``None`` where the question cannot be put: a branch of ours carrying no
        ``__adcp_schema__`` has no node to ask about, and that is distinguished from a
        refusal so a family is never separated by an absence.
        """
        try:
            held = importlib.import_module(branch_key.rpartition(".")[0])
            cls = getattr(held, branch_key.rpartition(".")[2])
            ref = cls.__adcp_schema__
        except (ImportError, AttributeError):
            return None
        try:
            from adcp.types._base import _refuse_at
        except ImportError:  # pragma: no cover - the tree always carries it
            return None
        try:
            _refuse_at(ref, payload, branch_key.rpartition(".")[2], module=cls.__module__)
        except Exception:
            return False
        return True

    def behavioural(self, doc: str, word: str, candidates: list[str]) -> tuple[str | None, str]:
        """The THIRD KEY: of ``candidates``, the one that admits what ``word`` admits.

        **THE OWNER'S OWN STATEMENT OF IT** (2026-11-22): *"of our candidate branches, which
        one ADMITS an instance upstream's branch admits. Ask through
        ``adcp.types._base._refuse_at``."*  Field sets tie at 14 terminal families and the
        pinned consts tie with them, so neither can choose; behaviour is what is left.

        **EXACTLY ONE BINDS, TWO IS AN AMBIGUITY AND NONE IS AN EMISSION DEFECT**, which is
        the brief's own three outcomes and is why this returns a reason in every case:

        * one admits -- BOUND, and the note says the instance separated them;
        * two or more admit -- the row stays REFUSED, naming them.  A key that picked here
          would be choosing, and the whole ladder's rule is that a tie refuses;
        * none admits -- REFUSED with ``no branch of ours admits it``, which is bucket 3 and
          the only judgement in the three.
        """
        theirs = None
        for key, row in self.theirs["declarations"].items():
            if word in row["names"] and their_document(self.declaring(key)) == doc:
                theirs = row["schema"]
                break
        if theirs is None:
            return None, f"{word} states no schema to build an instance from"
        try:
            payload = instance(json.loads(theirs))
        except (ValueError, TypeError):
            return None, f"{word}'s schema does not parse into an instance"
        if not isinstance(payload, dict) or not payload:
            return None, (
                f"{word}'s node states no required property, so the instance is empty and "
                "every branch admits it"
            )
        # **THE INSTANCE IS THEIRS PLUS THE CANDIDATE'S OWN PINS, and that is not a thumb on
        # the scale.**  Requiredness is a CONJUNCTION (`docs/reading-a-document.md` reading
        # 1): `status` is optional on `media-buy/build-creative-response.json#/oneOf/1` and
        # REQUIRED by `core/protocol-envelope.json` one `allOf` up, so an instance built from
        # upstream's node alone omits it and `_refuse_at` -- correctly -- refuses it at every
        # branch.  Measured: all four `<Root>2` families read "no branch of ours admits it".
        #
        # Upstream's node leaves `status` a nine-value enum, so nothing of theirs says which;
        # each of OUR candidates pins exactly one (`consts`), and a pinned value is the only
        # value that node admits -- so filling it decides nothing a caller could have decided
        # differently.  What still separates the candidates is the rest: the error branch
        # admits `{errors: [...]}` and the submitted branch forbids `errors` and requires
        # `task_id`, whatever `status` reads.
        verdicts = {}
        for one in candidates:
            pins = consts(self.ours["declarations"][one]["schema"])
            verdicts[one] = self.admits(one, {**payload, **pins})
        admitting = sorted(k for k, v in verdicts.items() if v is True)
        unaskable = sorted(k for k, v in verdicts.items() if v is None)
        if len(admitting) == 1:
            return admitting[0], (
                f"behaviour: of {len(candidates)} branches whose field sets and pinned "
                f"consts both tie, one admits the instance {word} admits, asked through "
                f"_refuse_at on {sorted(payload)} plus each branch's own pins"
            )
        if len(admitting) > 1:
            return None, (
                f"behaviour cannot separate them: {len(admitting)} of our branches admit "
                f"the instance {word} admits -- "
                + ", ".join(a.rpartition(".")[2] for a in admitting)
            )
        if unaskable:
            return None, (
                f"behaviour cannot be asked: {len(unaskable)} of our branches carry no "
                "__adcp_schema__, so there is no node to put the instance to"
            )
        return None, (
            f"no branch of ours admits the instance {word} admits, so our emission states "
            f"no class for this subject (required {sorted(payload)})"
        )

    def enum_values(self, key: str) -> frozenset[str] | None:
        row = self.ours["declarations"][key]
        if row["method"] != "enum":
            return None
        if key not in self._values:
            try:
                vals = json.loads(row["schema"])["root"].get("enum") or []
                self._values[key] = frozenset(json.dumps(v) for v in vals)
            except (ValueError, KeyError, TypeError):
                self._values[key] = frozenset()
        return self._values[key] or None

    #: **A UNION OF BRANCHES IS A NAME FOR A UNION AND NEVER FOR AN ENUMERATION**, and the
    #: distinction is the KIND of the thing upstream published rather than the values it
    #: admits (`adcp-client-python-69mi`).  Measured, and it cost 105 of upstream's files
    #: and ~1,797 test functions: the writer bound `GetProductsField` to
    #: `FieldsItem | ProductResponseFieldsItem`, whose 53 admissible values are EXACTLY
    #: upstream's 53 -- derived both ways, with our two arms overlapping on
    #: `media_buy_support` and `overlay_support` -- and upstream's own
    #: `decisioning/_get_products_helpers.py:66` writes
    #: `frozenset(f.value for f in GetProductsField)`, which raises
    #: `TypeError: 'types.UnionType' object is not iterable` at MODULE SCOPE in a module
    #: `adcp/decisioning/__init__.py` imports.  So the whole `decisioning` package died at
    #: import over a name whose value set was right.
    #:
    #: **AND THE REPAIR IS NOT A DIFFERENT BRANCH.**  It was proposed that their
    #: `GetProductsField` is our 17-member `FieldsItem`, read off their comment's "38 + 17
    #: members"; their own next clause refutes it -- "the public ``GetProductsField`` alias
    #: resolves to a third, 53-member enum that the request never holds" -- and so does
    #: their runtime, where the name is `domains.media_buy.get_products_request.Field1`
    #: with 53 members.  Binding it to the 17 would take
    #: `_GET_PRODUCTS_FIELD_VALUES` from 53 values to 17 and move 36 of `Product`'s fields
    #: into that helper's `_PASSTHROUGH`, so a buyer asking for two fields would be sent
    #: thirty-eight more: a wire-behaviour change dressed as a name.
    #:
    #: **AND NO DECLARATION OF OURS IS THAT ENUMERATION, which is a fact about the
    #: DOCUMENT.**  `media-buy/get-products-request.json`'s `fields.items` is an `anyOf` of
    #: two enumerations, so the bundle states two and our tree lowers two; upstream's
    #: generator flattened the `anyOf` into one and deduplicated the two shared values.  A
    #: 53-member enumeration of ours would be a type with no node behind it, which reading
    #: 10 refuses outright.  So the row is REFUSED with the value-set agreement recorded as
    #: the finding, and what would serve the name is a lowering of that `anyOf` -- owed by
    #: whoever owns emission and not by an alias layer.
    def union(self, their_schema: str) -> list[str] | None:
        """The enumerations of ours whose value sets UNION to theirs EXACTLY, or nothing.

        **THE POOL IS THE WHOLE TREE AND NOT ONE DOCUMENT**, because the two sides of a
        flattened `anyOf` need not live in one: `GetProductsField` is their generator's fold
        of `media_buy/get-products-request.json`'s own `FieldsItem` with the field list the
        product response states, and those are two documents.  It is still bounded: only an
        enumeration whose values are a SUBSET of theirs can be a member of a union equal to
        theirs, which takes the candidates from 751 to a handful, and the cover must be
        EXACT in both directions -- a union that merely contains their values is a different
        admissible set and is refused.
        """
        import itertools

        try:
            want = frozenset(
                json.dumps(v) for v in (json.loads(their_schema)["root"].get("enum") or [])
            )
        except (ValueError, KeyError, TypeError):
            return None
        if len(want) < 2:
            return None
        pool = {}
        for key in self.ours["declarations"]:
            vals = self.enum_values(key)
            if vals and vals < want:
                pool[key] = vals
        for size in (2, 3):
            for combo in itertools.combinations(sorted(pool), size):
                if frozenset().union(*(pool[k] for k in combo)) == want:
                    return list(combo)
        return None

    # -- the fourteenth key: upstream's own statement, where their runtime carried no answer
    def stated(self, mod: str, name: str) -> dict | None:
        """**WHAT UPSTREAM'S OWN SOURCE SAYS THIS NAME IS, resolved to a subject of ours.**

        The thirteen keys above all start from upstream's RUNTIME dump, where a class says its
        own declaring module and word.  A name upstream BINDS rather than DECLARES says
        neither: `adcp.types.legacy.LegacyCreateMediaBuyResponse` is a union `TypeAlias`, so
        the dump recorded it with no module at all and the table's verdict was
        `NO-DOCUMENT-NO-SUBJECT` -- while their `legacy.py:85` states the document in one
        line.  So this key's proposal is READ off upstream's statement
        (`survey/upstream_aliases.Oracle.trace`) and its chain is reported beside the row as
        the evidence, which is what makes it a reading and not a guess.

        **AND IT RESOLVES NOTHING ITSELF.**  Every arm below ends in one of the thirteen keys
        above, re-entered at the name UPSTREAM'S OWN STATEMENT names -- so a binding this
        key reports was still decided by a document and a node, and the hazard the pointer
        keys exist to refuse (a word matched across the tree) is refused here too.  Three
        arms, because upstream's statement terminates in three different kinds of thing:

        * a **declaration** of theirs.  `self.resolve` is re-entered at their declaring
          module and their word -- the strong case, 86 rows, and `how` carries both halves
          (`upstream-source -> document+word`) so the report says which key actually bound it.
        * a **document ROOT union**: their generator's own `<Root> = <Root>1 | ... | <Root>N`
          inside a document's module.  Bound to OUR root declaration of that document, gated
          three ways -- the stem must be the word :meth:`root_of` derives for that document,
          every arm must bind through :meth:`ordinal` (which is itself gated on the family
          being one root plus its arms with every shared `const` agreeing), and the arm count
          must equal our branch count.  A union whose stem is NOT the document's root is an
          inner node and is refused here with that reason: `Refine1 | Refine2 | Refine3` is
          `media_buy/get-products-request.json`'s `refine` property and not its root.
        * a **plain union** they composed by hand, every arm of which resolves to exactly one
          subject of ours.  `PublisherPropertiesAll | PublisherPropertiesById |
          PublisherPropertiesByTag` is three declarations joined, and the alias is their
          three names under one -- which is what `union+value-set` already does for an
          enumeration, with the same rule that a partial cover refuses the whole row.

        **AND A DISCRIMINATED UNION IS REFUSED, WITH THE DISCRIMINATOR AS THE REASON.**
        Their `aliases.py:361` is `_Annotated[ImageAsset | ... | DaastTrackerAsset,
        Discriminator("asset_type")]`, and the bare union under that metadata admits a
        different set of documents from the discriminated one -- so porting the arms and
        dropping the `Discriminator` would publish their name over a type they did not
        write.  Reported (`stated_refused`) and left unbound, which is reading 10's rule
        said about an expression instead of about a name.
        """
        if self.aliases is None:
            return None
        terminal, chain = self.aliases.trace(mod, name)
        if not chain:
            return None
        evidence = {
            #: `` ;; `` and not `` | ``: a statement's own text is often a UNION, so a
            #: pipe separator made the chain unsplittable -- measured, the gate reading it
            #: back split `BuildCreativeResponse1 | BuildCreativeResponse2` into two links.
            "stated_by": " ;; ".join(str(s) for s in chain),
            "stated_terminal": f"{terminal.kind} {terminal.module}.{terminal.name}",
        }

        def refuse(why: str) -> dict:
            return {**evidence, "stated_refused": why}

        if terminal.kind in ("declared-class", "declared-function"):
            if (terminal.module, terminal.name) == (mod, name):
                return None  # upstream declares the asked name itself: nothing is aliased
            inner = self.resolve(terminal.module, terminal.name)
            if inner.get("verdict") != "BOUND":
                return refuse(_cites(terminal.module, terminal.name, str(inner.get("verdict"))))
            # **NO PIN GATE HERE.  AN ALIAS IS A NAME AND A NAME CANNOT WIDEN A TYPE.**
            # A gate stood here refusing a name where upstream pinned a property our subject
            # did not, on the reading that "a name over a type that accepts what the document
            # refuses is worse than an unbound name".  Our subject is faithful to its document
            # by construction -- that is what the compiler is for -- so binding a second
            # spelling to it cannot make it accept anything more, and the gate protected
            # against nothing.  What it did do is withhold 132 of upstream's own test files
            # over `status: Literal['completed'] = 'completed'`, which the document pins
            # nowhere and which is one of the 867 invented defaults
            # (`verdicts/invented-defaults.md`).
            #
            # AND THE DIAGNOSIS DOES NOT NEED THIS GATE, because validation already gives it:
            # bind the name, run the test, and a test passing a field the document refuses
            # fails AT VALIDATION with the keyword and the value in the message.  That is the
            # finding, it belongs to the test, and it is one of the rows
            # `survey/dropin/deselect.py` already declines with a reason.  A refusal here
            # pre-empts that diagnosis and hides it behind a missing name.
            return {
                **inner,
                "module": mod,
                "name": name,
                "how": f"upstream-source -> {inner['how']}",
                **evidence,
            }

        if terminal.kind != "expression":
            return refuse(f"upstream's own tree says {terminal.kind}")
        if terminal.discriminator:
            return refuse(
                f"upstream's expression pins discriminator {terminal.discriminator!r}: the "
                "bare union under it admits a different set"
            )
        if terminal.annotated:
            return refuse("upstream's expression carries Annotated metadata to port")
        if not terminal.arms or any(arm.startswith("?") for arm in terminal.arms):
            return refuse(
                f"upstream's expression names no arms to resolve: {terminal.expression[:80]}"
            )

        document, stem = terminal.document, terminal.family_stem
        if stem and document:
            if stem != self.root_of(document):
                return refuse(
                    f"{stem!r} is not the word our tree gives {document}'s root "
                    f"({self.root_of(document)!r}): an inner union, not the document's own"
                )
            arms = [self.ordinal(document, stem, i) for i in range(1, len(terminal.arms) + 1)]
            bad = [why for target, why in arms if not target]
            if bad:
                return refuse(f"their root family does not join ours arm for arm: {bad[0]}")
            root = self.root_declaration(document)
            if root is None:
                return refuse(f"no root declaration of ours carries {document}'s root pointer")
            row = {"module": mod, "name": name, "document": document, "word": stem}
            return {
                **self._bound(
                    row,
                    "upstream-source+document-root",
                    [root],
                    f"their {stem} is the union of all {len(terminal.arms)} arms of "
                    f"{document}, which is our root",
                ),
                **evidence,
            }

        targets: list[str] = []
        for arm in terminal.arms:
            at, _ = self.aliases.trace(terminal.module, arm)
            if at.kind != "declared-class":
                return refuse(f"arm {arm!r} of their union is {at.kind} and not a declaration")
            inner = self.resolve(at.module, at.name)
            if inner.get("verdict") != "BOUND" or len(inner["target"]) != 1:
                return refuse(f"arm {arm!r} of their union is {inner.get('verdict')}")
            targets.append(inner["target"][0])
        row = {"module": mod, "name": name}
        return {
            **self._bound(
                row,
                "upstream-source+union",
                targets,
                f"their {len(targets)} arms, each resolved to one subject of ours",
            ),
            **evidence,
        }

    # -- WHICH DECLARATION THE PAIR DENOTES, where the dump offers more than one
    def denoted(self, mod: str, name: str, keys: list[str]) -> tuple[str, str]:
        """**WHICH of several declarations of theirs the name AT THAT MODULE denotes.**

        Every key below starts from a declaration of theirs -- its document, its word, its
        signature -- and :meth:`_by_dump` has to pick that declaration out of
        :attr:`at`.  **AND `at` IS A CROSS PRODUCT, so for some pairs it is not a reading at
        all.**  `structural_signature.dump` records a declaration's `names` and its
        `modules` as two INDEPENDENT lists -- `core/format.json`'s `Format` carries
        `names: ['LegacyFormat', 'Format']` and `modules: ['adcp.types',
        'adcp.types.domains.core.format', 'adcp.types.legacy']`, because it is `LegacyFormat`
        in the flat namespace and `Format` in its own module -- so the index built over the
        product claims that declaration at `('adcp.types', 'Format')`, where upstream's
        runtime answers with a different class entirely.  The pairing is not in the dump and
        cannot be recovered from it: both candidates are models, both carry that word, and
        nothing in either row says which the flat name is bound to.

        Measured on 9.6.1: **94 pairs carry more than one candidate**, 50 of them in the flat
        namespace, and the tie-break that stood here -- prefer `domains.`, then alphabetical
        -- decided every one of them on a MODULE PATH'S SPELLING.  `final-state.md` reading
        10 is about exactly this: "AN ALIAS IS KEYED ON A SCHEMA SUBJECT, NEVER ON A NAME.  A
        name resolves to a DIFFERENT class of ours depending on which upstream module the
        import came from".  33 of the 94 were decided WRONG, `adcp.types.Format` among them:
        it took `core/format.json`'s deprecated registered format, whose required pair is
        `format_id` + `name`, where upstream's `_eager.py:939` reads
        `Format = _canonical_creative.Format` and the required pair is `format_kind` +
        `params`.

        So the subject is read off UPSTREAM'S OWN STATEMENT (`survey/upstream_aliases`),
        which is the same oracle key 14 is made of and the one place upstream says, in its
        own source, which object a name of theirs is.  **AND BOTH READINGS MUST CONFIRM IT**:
        the statement's terminal has to be one of the dump's own candidates for the pair.
        Upstream's source can name a declaration their public surface does not carry at that
        module at all -- measured, `_eager` reaches `adcp.types.CreateMediaBuyRequest` and
        `adcp.types.UpdateMediaBuyRequest` through `_forward_compat`, a private module the
        dump never walked, and `adcp.types.Result` through
        `content_standards/validate-content-delivery-response.json`, whose declaration does
        not record the flat namespace among its modules -- and choosing a subject the dump
        does not corroborate is a different and larger claim than choosing among the
        candidates it offers.  Where the two readings disagree, or where upstream's statement
        terminates in anything but a declaration, this returns nothing and the dump's own
        order answers exactly as before; the row carries the reason either way.

        **AND IT IS NOT AN IDENTITY GATE ON THE DOCUMENT KEYS, which was measured and is
        wrong.**  Reading 10's identity belongs to the choice of SUBJECT, not to the
        agreement of two emissions about one document: this script's own standing ruling is
        that "a differing identity is not a different subject where the document and the word
        both agree" (`core/product.json` compiles to 186 KB here and 215 KB there, and both
        are `Product`).  Gating `document+word` on signature equality was run: 93 of its 131
        rows report `differs`, BOUND falls from 327 names to 267, and `LegacyProduct`,
        `LegacyFormat`, `LegacyPackage` and `LegacyProductFilters` -- the legacy spellings
        that are supposed to keep the deprecated subject reachable -- all go
        `DOCUMENT-NO-WORD-NO-IDENTITY`.  The defect is upstream of the keys, and so is the fix.

        Returns `(declaration, why)` where `declaration` is one of `keys`, or `("", why)`.
        """
        if self.aliases is None:
            return "", "no upstream source was read, so the dump's own order answers"
        terminal, chain = self.aliases.trace(mod, name)
        if terminal.kind not in ("declared-class", "declared-function"):
            return "", (
                f"upstream's own statement ends in {terminal.kind}, which names no "
                "declaration, so the dump's own order answers"
            )
        said = f"{terminal.module}.{terminal.name}"
        if said not in keys:
            return "", (
                f"upstream's own statement names {said}, which the dump does not record as "
                f"carrying {name!r} at {mod}: the dump's own order answers"
            )
        return said, (
            f"upstream's own statement names {said} -- " + " ;; ".join(str(s) for s in chain)
        )

    def _bound(self, row: dict, how: str, targets: list[str], note: str) -> dict:
        """The BOUND row :meth:`resolve`'s own `bind` writes, for a key outside its body."""
        row.update(
            verdict="BOUND",
            how=how,
            target=targets,
            note=note,
            identity="union" if len(targets) > 1 else "stated",
            public=[self.public(t) for t in targets],
        )
        return row

    def asserted(self, mod: str, name: str) -> dict | None:
        """:data:`ASSERTED`'s row for ``mod.name``, verified against the OURS dump.

        **THIS IS THE NON-CIRCULAR REPLACEMENT FOR ``BOUND-WITHOUT-A-KEY``, and the
        difference is the EVIDENCE.**  That verdict asked :meth:`publishes` what the live
        tree binds, and for a word the ALIAS LAYER bound it answered with the artifact this
        join is generating -- so deleting the layer removed a justification that never
        existed and the -81 was the circularity leaving.  An entry here names a class in
        ``_schemas``, which the EMITTER wrote from a document, so the evidence survives the
        layer being deleted and the row says why the key cannot reach it.

        **AN ENTRY WHOSE TARGET IS NOT IN THE DUMP IS A FAILURE AND NOT A MISS**, which is
        the discipline ``survey/name_table.asserted`` already applies and the reason this is
        not a free-text override: a stale assertion is caught by the run that carries it
        rather than by a consumer's import.
        """
        if self.is_prior:
            #: **THE PRIOR LADDER MAY NOT CONSULT AN ASSERTION, because every assertion
            #: names a class of the CURRENT emission** -- ``entry["ours"]`` is an
            #: ``adcp.types._schemas`` path measured against the tree the writer runs over.
            #: Answered here, the prior join would hand :meth:`repin` a target its own dump
            #: does not declare and the re-pin would refuse a row the current ladder has
            #: already bound by assertion anyway.  So it declines, and the current join's
            #: own :meth:`asserted` -- which is asked FIRST in :meth:`resolve` -- is the one
            #: reading of the table there is.
            return None
        entry = ASSERTED.get(name) or _applied().get(name)
        if entry is None:
            return None
        where = entry.get("at")
        if where is not None and mod not in where:
            return None
        target = entry["ours"]
        if target not in self.ours["declarations"] and not target_resolves(target):
            raise SystemExit(
                f"ASSERTED[{name!r}] names {target}, which neither the ours dump declares "
                "nor an import resolves. An asserted binding that cannot be resolved is a "
                "stale assertion, not a miss -- re-measure the target and correct the entry."
            )
        return self._bound({"module": mod, "name": name}, "asserted", [target], entry["why"])

    def resolve(self, mod: str, name: str, _stated: bool = True) -> dict:
        declared = self.asserted(mod, name)
        if declared is not None:
            return declared
        row = self._by_dump(mod, name)
        if row.get("verdict") == "BOUND" or not _stated or self.aliases is None:
            return self.last_exit(mod, name, row)
        better = self.stated(mod, name)
        if better is None:
            return self.last_exit(mod, name, row)
        if better.get("verdict") == "BOUND":
            return better
        return self.last_exit(mod, name, {**row, **better})

    def last_exit(
        self, mod: str, name: str, row: dict[str, typing.Any]
    ) -> dict[str, typing.Any]:
        """The two readings that run after every key: the NODE, then the live tree.

        Ordered, and the order is the whole content of this function.  :meth:`repin` is a
        DERIVATION -- the prior ladder's key plus the document and the pointer it bound at --
        and :meth:`keep_a_live_binding` is the explicit absence of one, so a derived answer
        is always preferred to ``BOUND-WITHOUT-A-KEY``.  ``CLAUDE.md``'s own ruling is why
        this matters: a ``BOUND-WITHOUT-A-KEY`` row is justified by the artifact this join
        generates, and "a circular verdict is a deferred failure".
        """
        if row.get("verdict") != "BOUND":
            got = self.repin(mod, name, row)
            if got is not None:
                return got
        return self.keep_a_live_binding(mod, name, row)

    def repin(
        self, mod: str, name: str, row: dict[str, typing.Any]
    ) -> dict[str, typing.Any] | None:
        """**THE KEY, ASKED OF THE BUNDLE UPSTREAM COMPILED, AND TRANSPORTED THROUGH THE NODE.**

        Upstream 9.6.1's generated tree was compiled from bundle 3.2 and this tree emits
        3.3.  Six of the keys above select their candidate by CONTENT -- ``document+identity``
        and ``word+identity`` on signature equality, ``document+pointer-identity`` and
        ``document+pointer-structure`` on the node's own schema and shape,
        ``document+ordinal`` on a numbered family agreeing arm for arm, ``document+consts``
        on the values a branch pins.  **Every one of them is comparing two emissions of two
        DIFFERENT documents, so a bundle content change invalidates it by construction**, and
        the measurement says so: the 3.2 -> 3.3 bump stopped 224 rows binding and all 224
        had bound by one of those six.  The worked instance is
        ``media-buy/product-fields.json``, whose ``items.enum`` gained ``creative_policy``
        and ``installments``: upstream's 38-member signature stops equalling our 40-member
        enum, ``ProductResponseField`` reads ``DOCUMENT-NO-WORD-NO-IDENTITY``, and
        ``src/adcp/decisioning/_get_products_helpers.py`` -- which imports that word -- takes
        1,111 of the SDK suite's failures with it.

        **THIS IS ONE DEFECT AND NOT 224 SUBJECTS, so the repair is the key.**  Two hops,
        each valid on its own terms and neither of them a spelling:

        1. upstream's declaration against **our emission of THEIR bundle**
           (``--ours-was``, ``--bundle-was``), which is the whole ladder above re-run with
           nothing changed -- and it is the comparison those six keys were designed for and
           validated at, because both sides then compile the same document;
        2. the class that hop 1 named, looked up for the ``(document, pointer)`` it carries
           (``adcp.types._base.SchemaRef``, off ``__adcp_schema__``), and the CURRENT
           emission asked which class sits at that same node.

        ``survey/repin_applied_decisions.py`` is where the second hop is already stated and
        defended, for the sibling table, in words this method does not improve on: *"THE
        RE-PIN IS DERIVED FROM THE NODE AND NEVER FROM THE NAME.  A decision's subject is a
        position in a document ... and the class name is only how this tree spells it today.
        So the join is on ``(document, pointer)`` ... Nothing is matched on spelling, on a
        prefix or on a suffix, which is what makes this a re-measure rather than a guess."*

        **AND IT REFUSES RATHER THAN CHOOSING, with that instrument's own three answers.**
        Each is recorded on the row as ``repin_refused`` and the row keeps the verdict its
        own key gave it:

        * the prior ladder did not bind the name either -- then the bump is not what broke
          it and there is nothing to transport;
        * the prior emission records NO node for the class it named -- a declaration with no
          ``__adcp_schema__`` (a nested type alias, ``constraints``' scalars), so there is no
          position to carry;
        * the current emission declares nothing at that node -- the position stopped being
          declared, which is ``CLAUDE.md``'s ``CLOSED, WITH THE DOCUMENT NAMED`` row and the
          owner's call -- or declares SEVERAL, which is ``MAP IT ONE TO MANY`` and needs the
          row to say which is which.

        **`how` CARRIES BOTH HALVES** (``repin(document+identity)``), because "which key
        answered" and "on which bundle it answered" are different facts and a table that
        folded them together could not be asked whether a row survives the next bump.
        """
        if self.prior is None:
            return None
        was = self.prior.resolve(mod, name)
        if was.get("verdict") != "BOUND":
            return None
        here: list[str] = []
        refused: list[str] = []
        kinds: list[str] = []
        for target in was.get("target") or []:
            record = self.prior.ours["declarations"].get(target)
            ref = record.get("ref") if record else None
            if not ref:
                #: **THE DOCUMENT'S ONE UNRECORDED INNER NODE** -- the second reading, for
                #: the emitter gap :meth:`inner_without_a_node` states.  The document is
                #: still the key; what stands in for the pointer is "the inner declaration
                #: of this document the emitter wrote no pointer for", and it is accepted
                #: only where there is exactly ONE on each side.
                doc = (record or {}).get("module", "")
                doc = doc[len(OUR_GEN) + 1 :] if doc.startswith(OUR_GEN + ".") else ""
                was_inner = self.prior.inner_without_a_node(doc) if doc else []
                now_inner = self.inner_without_a_node(doc) if doc else []
                if was_inner == [target] and len(now_inner) == 1:
                    here.append(now_inner[0])
                    continue
                kinds.append(REPIN_NO_NODE)
                refused.append(
                    f"{REPIN_NO_NODE}: {target} is what the prior ladder named, the prior "
                    "emission records no node for it, and it is not the one unrecorded inner "
                    f"declaration of {doc or 'its module'} "
                    f"({len(was_inner)} then, {len(now_inner)} now)"
                )
                continue
            at = self.at_ref.get((ref[0], ref[1])) or []
            if not at:
                kinds.append(REPIN_GONE)
                refused.append(
                    f"{REPIN_GONE}: {target} sits at {ref[0]}{ref[1]} and this emission "
                    "declares nothing there, which is the owner's call"
                )
            elif len(at) > 1:
                kinds.append(REPIN_MANY)
                refused.append(
                    f"{REPIN_MANY}: {target} sits at {ref[0]}{ref[1]} and this emission "
                    f"declares {len(at)} classes there ({', '.join(sorted(at)[:3])}), so "
                    "which is which is not this key's to choose"
                )
            else:
                here.append(at[0])
        if refused or len(here) != len(was.get("target") or []):
            row["repin_refused"] = " ;; ".join(refused)
            row["repin_refused_kind"] = ",".join(sorted(set(kinds)))
            return None
        where = []
        for t in was["target"]:
            ref = self.prior.ours["declarations"][t].get("ref")
            where.append(ref[0] + ref[1] if ref else "its document's one unrecorded inner node")
        return {
            **row,
            **self._bound(
                dict(row),
                f"repin({was['how']})",
                here,
                "upstream's tree compiled the prior bundle, where the prior emission bound "
                f"this name to {', '.join(was['target'])} at {', '.join(where)}; this "
                f"emission declares {', '.join(here)} at the same node",
            ),
        }

    def keep_a_live_binding(self, mod: str, name: str, row: dict) -> dict:
        """`row`, unless it refuses a word THE TREE BINDS -- then the third verdict.

        **AT THE ONE EXIT AND NEVER PER VERDICT, which is the correction that made it
        right.**  Placed at the bottom of the key ladder first, this clause reached only the
        words that fall all the way through, and measured it left three --
        `LegacyProductFormatDeclaration`, `MediaBuyPackage` and `Refine` -- still vanishing
        from ``adcp.types.__all__``, because `UPSTREAM-AMBIGUOUS` is decided EARLY and
        returns before the ladder ends.  The ruling is not about where a verdict is reached;
        it is that **a live binding is never traded for a verdict**, and the only place that
        holds for every verdict there is and every verdict added later is the single exit.

        :meth:`publishes` is the test and it reads the tree, so the three shapes it answers
        for are the three a statement can be written from: one class or function, a UNION of
        them (decomposed through ``get_args``, which is what the writer's own union branch
        emits), and nothing.  A word bound to a module, to a value, or to nothing at all is
        left refused, because there is no import statement to keep.

        **AND THE PRIOR LADDER DOES NOT REACH IT**, because :meth:`publishes` reads the LIVE
        tree -- which is the current emission.  A prior-join row answered from it would carry
        a target the prior dump never declared, :meth:`repin` would find no node on it, and
        the refusal would read as "the position stopped being declared" when the truth is
        that the reading came from the wrong tree.  The current join's own call is unchanged
        and is still the single exit the ruling above is about.
        """
        if row.get("verdict") == "BOUND" or self.is_prior:
            return row
        held = self.publishes(mod, name)
        if not held:
            return row
        return {
            **row,
            "verdict": "BOUND-WITHOUT-A-KEY",
            "how": "",
            "identity": "no key",
            "target": held,
            "public": [list(k.rsplit(".", 1)) for k in held],
            "note": (
                f"no key of this instrument reaches it and the tree binds it to "
                f"{' | '.join(held)} today, so the binding is kept and the gap is this row; "
                f"the verdict a key would have recorded is {row.get('verdict')}"
            ),
        }

    def _by_dump(self, mod: str, name: str) -> dict:
        row: dict = {"module": mod, "name": name}
        keys = self.at.get((mod, name)) or []
        if not keys:
            # Upstream's flat namespace resolves every name through `_eager`, and their
            # PRIVATE modules are not on the surface `structural_signature` walks at all -- so
            # for both the name is looked for across their whole dump and accepted only where
            # ONE declaration carries it.  Several is an ambiguity this script will not pick
            # between, and none means the name is not a type of theirs and was never measured.
            keys = [k for k, r in self.theirs["declarations"].items() if name in r["names"]]
            if len(keys) > 1 and mod != "adcp.types":
                row["verdict"] = "UPSTREAM-AMBIGUOUS"
                row["candidates"] = keys[:4]
                return row
        if not keys and mod.rpartition(".")[2].startswith("_"):
            row["verdict"] = "UPSTREAM-PRIVATE-MODULE-NOT-A-TYPE"
            return row
        if not keys:
            row["verdict"] = "UNRESOLVABLE-UPSTREAM"
            return row
        keys.sort(key=lambda k: (not k.startswith(THEIR_GEN + "."), k))
        key = keys[0]
        # **AND WHERE THE DUMP OFFERS SEVERAL DECLARATIONS FOR ONE PAIR, WHICH ONE THE NAME
        # DENOTES IS A QUESTION OF IDENTITY AND NOT OF SPELLING** (:meth:`denoted`).  The
        # sort above is a tie-break over MODULE PATHS -- prefer their generated tree, then
        # alphabetical -- and where the pair is ambiguous that is the one place this script
        # keyed a subject on a name.  `denoted` reads upstream's own statement instead, and
        # the row carries both readings.
        chosen = ""
        if len(keys) > 1:
            said, why = self.denoted(mod, name, keys)
            row["pair_ambiguous"] = (
                f"{len(keys)} declarations of theirs carry {name!r} at {mod}; {why}"
            )
            if said:
                key, chosen = said, "stated-subject -> "
        their = self.theirs["declarations"][key]
        # **A NAME WHOSE DECLARATION IS NOT IN `adcp` AT ALL IS THE STANDARD LIBRARY'S.**
        # Their `_str_enum.StrEnum` dumps as `enum.StrEnum`, which is what their own module
        # says it is on this interpreter ("if sys.version_info >= (3, 11): from enum import
        # StrEnum as StrEnum"), and our generated enums subclass that very object.  So the
        # re-export is OBJECT-IDENTICAL by construction and mints nothing; the key is the
        # declaring module being outside this package, read off the dump and not listed.
        if key and not key.startswith("adcp."):
            foreign_mod, _, foreign_word = key.rpartition(".")
            row.update(
                verdict="BOUND",
                how="foreign",
                their_declaring=key,
                method=their["method"],
                target=[key],
                public=[[foreign_mod, foreign_word]],
                identity="same object",
                note=f"{key} is not declared in adcp at all",
            )
            return row
        their_mod = self.declaring(key)
        word = key[len(their_mod) + 1 :] if their_mod and key.startswith(their_mod + ".") else ""
        doc = their_document(their_mod)
        # **UPSTREAM'S OWN IDENTITY SAYS WHICH DOCUMENT, where their declaring module does
        # not.**  Their `aliases.py`, `_forward_compat.py` and `versioned_bases/` declare a
        # name whose `__module__` names no document -- a type alias, a versioned restatement
        # -- and for those the document is recovered from ANOTHER declaration OF THEIRS with
        # the SAME SIGNATURE whose module IS a document's.  The key is upstream's tree
        # agreeing with itself, which is the one place exact identity is not a cross-tree
        # claim at all, and it only ever supplies the DOCUMENT: ours is still chosen by a
        # word or an identity below.
        # **GATED ON UNIQUENESS WITHIN THEIR OWN TREE**, because without it an almost-empty
        # model relocates to whatever else is almost empty: measured, their
        # `base.AdCPBaseModel` landed on `brand_discovery`'s `DefaultLanguage` and their
        # `core.Protocol` enum on `a2ui/si-catalog.json`'s `Type`.  One signature carried by
        # exactly ONE declaration of theirs in a document module is not a coincidence of that
        # kind; several is, and the row says so instead.
        if doc is None and their["sig"]:
            alts = [
                a
                for a in self.by_their_sig.get(their["sig"], [])
                if their_document(self.declaring(a))
            ]
            if len(alts) == 1:
                doc = their_document(self.declaring(alts[0]))
                word = alts[0].rsplit(".", 1)[1]
                row["document_via"] = alts[0]
            elif alts:
                row["document_via_refused"] = (
                    f"{len(alts)} declarations of theirs share that signature"
                )
        row.update(their_declaring=key, method=their["method"], document=doc, word=word)
        in_doc = self.by_doc.get(doc or "", [])
        # **THE THREE-WAY SPLIT, asked BEFORE the keys so the keys can use it**
        # (``adcp-client-python-5wr6``).  A document the bundle holds that our tree
        # declares nothing at is one of two things, and the 241 rows that carried
        # ``DOCUMENT-WE-DO-NOT-COMPILE`` for it conflated them:
        #
        # * the document is a DEDUP TWIN (``declared_twin``): our tree declares the equal
        #   node at the twin, so the keys below are asked against THE TWIN'S declarations
        #   and the row binds to the class it already publishes.  Measured: the 33
        #   byte-identical ``core/async-response-refs/...`` documents against their
        #   ``media-buy/...`` twins;
        # * the document is genuinely uncompilable by our tree -- the one verdict that is
        #   an EMITTER DEFECT, which is what ``DOCUMENT-WE-DO-NOT-COMPILE`` keeps meaning.
        #
        # A document the bundle does not hold at all is neither, and takes its own verdict
        # at the bottom: upstream's module named a document path OUR bundle never carried
        # (``brand_discovery``, ``manifest_schema``, upstream's aggregate modules), which is
        # CLOSED -- no document of ours states the subject -- and not a defect in our
        # emitter.  The split is what ``0ae14904a`` owed as "the join needs to emit a
        # three-way split"; the gate that demanded it is
        # ``tests_emit/test_the_adapter_table_is_not_stale.py``'s clause 4.
        twin: str | None = None
        if doc and not in_doc and doc in self.documents:
            twin = self.declared_twin(doc)
            if twin is not None:
                in_doc = self.by_doc.get(twin, [])
                row["document_via_twin"] = twin
        root_word = self.root_of(doc) if doc else ""

        def bind(how: str, target, note: str = "") -> dict:
            tgts = target if isinstance(target, list) else [target]
            sigs = {self.ours["declarations"][t]["sig"] for t in tgts}
            row.update(
                verdict="BOUND",
                how=chosen + how,
                target=tgts,
                note=note,
                identity=(
                    "agrees"
                    if len(tgts) == 1 and their["sig"] and sigs == {their["sig"]}
                    else "union"
                    if len(tgts) > 1
                    else "differs"
                    if their["sig"]
                    else "none"
                ),
                public=[self.public(t) for t in tgts],
            )
            return row

        # 1 / 2: the document, and the word the document gives
        if doc and word:
            exact = self.in_module.get(OUR_GEN + "." + doc, {}).get(word)
            if exact:
                return bind("document+word", exact)
            recased = [
                k for k in in_doc if self.ours["declarations"][k]["word"].lower() == word.lower()
            ]
            if recased:
                return bind("document+word-recased", recased[0])

        # 3: the document proposes every declaration it makes, identity gates
        if doc and their["sig"]:
            gate = [k for k in in_doc if self.ours["declarations"][k]["sig"] == their["sig"]]
            if gate:
                return bind("document+identity", gate[0], f"{len(gate)} candidates agreed")

        # 4: their generator's collision suffix, by position in the document's own order
        suffix = re.fullmatch(r"(.*?)(\d+)", word or "")
        if doc and suffix:
            target, why = self.ordinal(doc, suffix.group(1), int(suffix.group(2)))
            if target:
                return bind("document+ordinal", target, why)
            row["ordinal_refused"] = why

        # 5: their word anywhere, identity gating -- this is how a `$ref` is followed
        if word and their["sig"]:
            gate = [
                k
                for k in self.by_word.get(word.lower(), [])
                if self.ours["declarations"][k]["sig"] == their["sig"]
            ]
            if gate:
                return bind("word+identity", gate[0], f"{len(gate)} candidates agreed")

        # 6: one document, one word, THE ROOT'S PREFIX ON ONE SIDE ONLY.  Both emitters
        # disambiguate an inner node by prefixing the document ROOT's word, and they do it on
        # different nodes: theirs says `VerifyBrandClaimPayload` where ours says `Payload`,
        # ours says `GetAdCPCapabilitiesResponseAccount` where theirs says `Account`.  The
        # prefix is the ROOT'S OWN WORD and nothing else is allowed to be stripped, so this
        # is one document, one word, and a prefix both sides derive from that document.
        if doc and word and root_word:
            # The prefix is the root's own word, or that word without the `Request`/`Response`
            # the document's path puts there: their `verify-brand-claim-response.json`
            # prefixes its nodes `VerifyBrandClaim` and ours leaves them bare (`Payload`), so
            # the stem is the prefix on that document and the full word is on others.  Two
            # forms, both read off the ROOT, and a hit must be UNIQUE in the document.
            stems = {root_word, re.sub(r"(Request|Response)$", "", root_word)}
            prefixed = {s + word for s in stems} | {
                word[len(s) :] for s in stems if word.startswith(s) and word != s
            }
            hit = [k for k in in_doc if self.ours["declarations"][k]["word"] in prefixed - {word}]
            if len(hit) == 1:
                return bind("document+root-prefix", hit[0], f"root word {root_word!r}")
            if len(hit) > 1:
                row["prefix_refused"] = f"{len(hit)} declarations of ours carry a prefixed form"

        # 7: they flattened a union we keep split -- AND A UNION OF BRANCHES IS NOT AN
        # ENUMERATION, which is what this key was measured to get wrong
        # (`adcp-client-python-69mi`).  The value-set reading was right and is kept as the
        # finding; what it licensed was not.  See :meth:`flattened`.
        if their["method"] == "enum":
            members = self.union(their["schema"])
            if members:
                row["flattened_enum"] = (
                    f"their one enumeration's values are exactly the union of "
                    f"{len(members)} of ours ({', '.join(members)}), and a union of arms is "
                    f"not an enumeration: `for f in <name>` and `<name>.MEMBER` are the "
                    f"contract their own code uses and `A | B` has neither"
                )

        # 8: THEIR OWN DECLARING MODULE, SITTING IN OUR TREE AT THEIR OWN BYTES.  Upstream's
        # name resolves to a declaration in a module of THEIRS that no document states -- a
        # hand-written one -- and the restore lane has put that very file at that very path
        # byte for byte (`survey/upstream_machinery.restored_paths`, which is blob identity
        # against the commit the classification pins and not "a file is at the path").  So
        # the subject is not a candidate to be found: it is upstream's own declaration, and
        # `isinstance` against it holds for the same reason it holds for `foreign` above --
        # the object is the one upstream's source created.
        #
        # **WHY THIS IS NOT `word-unique` WITH A WEAKER GATE, and the measurement that says
        # so.**  `word-unique` keys on a word being declared ONCE in our whole tree, and the
        # restore lane breaks that gate wherever one of upstream's hand-written classes
        # subclasses ours under a word our generated tree also carries: measured on
        # `dropin/lastthree`, the `canonical_creative` restore made `Creative`,
        # `CreativeManifest` and `ProductFormatDeclaration` each declared TWICE, and all
        # three rows -- bound by `word-unique` while that file was absent -- fell to
        # `NO-DOCUMENT-NO-SUBJECT` on the next run, to be answered by a flat spelling off
        # `adcp.types._restored` with nothing recording the subject.  This key keys on the
        # MODULE, which upstream's own statement names (`_eager.py:965
        # UpdateMediaBuySuccessResponse = _canonical_creative.UpdateMediaBuyResponse1`), so a
        # second declaration of the word elsewhere in our tree is not a tie at all.
        #
        # **AND ONLY WHERE NO DOCUMENT IS KNOWN**, which is an ordering between the keys and
        # NOT a rule about which word reaches them.  This clause used to carry the sentence
        # "which is the clause that keeps `adcp.types.Format` the document's", and
        # `adcp-client-python-sj14` is the row that says the sentence was both false as a
        # description and wrong as a ruling.  False, because `adcp.types.Format` never
        # reached this key to be turned away: :meth:`_by_dump` had already chosen
        # `domains/core/format.py`'s declaration as the row's SUBJECT off a tie-break over
        # module-path spellings, so the document the keys above read was `core/format.json`
        # and the clause was never consulted.  Wrong, because upstream's own `_eager.py:939`
        # reads `Format = _canonical_creative.Format` -- `format_kind` + `params`, where
        # `core/format.json`'s registered format is `format_id` + `name` and is marked
        # `deprecated: true` by the bundle itself.  With the subject chosen by upstream's
        # statement (:meth:`denoted`) the row arrives here with no document, this key
        # answers, and `ProductFormatDeclaration` -- which subclasses that very class --
        # satisfies `isinstance` against the flat word.  The ordering below is unchanged and
        # is still right: a word a document gives IS decided by the document keys above.
        # What moved is which declaration "the document" is read off.
        if doc is None and word and (their_mod, word) in self.restored_declarations():
            return bind(
                "restored-module+word",
                f"{their_mod}.{word}",
                f"{their_mod} is upstream's own file in our tree byte for byte",
            )

        # 9: their word, declared EXACTLY ONCE in our whole tree.  Their generator INLINES a
        # `$ref`'s target into the referring module and ours keeps the referenced document's
        # class, so the node is in a different document and the document key cannot reach it
        # (`sync-accounts-response`'s `CreditLimit` is `core/account.json`'s).  One word with
        # one declaration behind it is not the ambiguity a word key is warned about -- the
        # warning is about a word MANY classes carry -- so uniqueness is the gate and the
        # identity is reported beside it.
        # **AND ONLY WHERE NO DOCUMENT IS KNOWN AND THEIR NAME IS THEIR WORD.**  Measured
        # unrestricted, it bound their `get-creative-delivery-response.json`'s `Creative` to
        # the one `Creative` our tree declares -- which is the CAPABILITIES document's -- and
        # their `get-principal-response.json`'s `Result` to `ProvenanceVerificationItemResult`.
        # Where the document IS known, a word in a DIFFERENT document is a cross-document
        # claim and `word+identity` above is the key that is allowed to make it.  Where their
        # name differs from their word they are asserting a refinement of one class, and
        # which refinement is a reading and not a uniqueness.
        # **AND THE POOL EXCLUDES OUR TREE'S COPIES OF UPSTREAM'S OWN FILES, which is the
        # symmetric half of this script's standing rule about THEIR undocumented modules.**
        # That rule refuses `adcp.types.registry` on their side because "a word firing on one
        # of them would be exactly the 'identity equal under a word the bundle does not give'
        # that reading 10 refuses"; the same module is now VENDORED into our tree, so the same
        # word fires from our side and this key cannot tell the two cases apart.  Measured on
        # `dropin/lastthree`: the vendoring made `AuthorizedAgent` the only declaration of
        # that word in our tree, and this key bound upstream's `aliases.AuthorizedAgent` --
        # the `adagents.json` union of six arms -- to the registry OpenAPI model of that name,
        # identity `differs`, two unrelated subjects under one word.  A declaration of ours
        # that is upstream's own bytes is reached at upstream's own MODULE PATH (key 8) and
        # never by a word search.  `word+identity` above is left alone: its gate is exact
        # signature equality, which upstream's hand-written subclass of one of our classes
        # does not meet, and where it did meet it the object would be the right one.
        pool = [k for k in self.by_word.get(word.lower(), []) if not self.is_restored(k)]
        if word and name == word and doc is None and len(pool) == 1:
            return bind("word-unique", pool[0], "the only declaration of that word in our tree")

        # 10 / 11: THE POINTERS THE DOCUMENT STATES, which is where their generator's INLINED
        # node and our referenced document's class are one subject under two words.  Not one
        # letter of either side's spelling is read: the pool is
        # :meth:`pointer_pool` -- the declarations of ours the document states, inline or
        # through its own `$ref` -- and the selector is the declaration's own content.  Two
        # selectors in strength order, each required to be UNIQUE in the pool:
        #
        #   document+pointer-identity  the canonical schemas are EQUAL.  `ExperimentalFeature`
        #                              is `core/experimental-feature-id.json`, referenced at
        #                              `#/properties/experimental_features/items`, and the two
        #                              emissions agree to the digest.
        #   document+pointer-structure the DOCUMENT'S OWN structure agrees (:func:`shape`):
        #                              names, nesting, enumerated values, with every keyword a
        #                              generator adds dropped.  This is the key for a node two
        #                              emitters describe differently -- their `Accreditation`
        #                              and our `AccreditationsItem` are both the document's
        #                              `.../metrics/items/properties/accreditations/items`
        #                              and disagree only on what each added to `evidence_url`.
        #
        # **IT CANNOT BIND TWO UNRELATED SUBJECTS**, and the two reasons are the two halves:
        # the pool is bounded by ONE document -- their own declaring module's -- and by the
        # references THAT document states, so nothing outside what the document names is a
        # candidate at all; and the selector is the document's own vocabulary, where a tie
        # refuses the row instead of picking (`pointer_refused`).  A structure that names
        # nothing (:func:`names_nothing`) is refused outright, because every scalar alias of
        # a document shares it.
        if doc:
            pool = self.pointer_pool(doc)
            want = root_shape(their["schema"])
            if their["sig"]:
                hit = [k for k in pool if self.ours["declarations"][k]["sig"] == their["sig"]]
                if len(hit) == 1:
                    return bind(
                        "document+pointer-identity",
                        hit[0],
                        f"the document states it at {pool[hit[0]] or '#'}",
                    )
                if len(hit) > 1:
                    row["pointer_refused"] = (
                        f"{len(hit)} pointers of the document carry that schema"
                    )
            if not names_nothing(want) and "pointer_refused" not in row:
                hit = [k for k in pool if self.shape_of(k) == want]
                if len(hit) == 1:
                    return bind(
                        "document+pointer-structure",
                        hit[0],
                        f"the document states it at {pool[hit[0]] or '#'}",
                    )
                if len(hit) > 1:
                    row["pointer_refused"] = (
                        f"{len(hit)} pointers of the document carry that structure"
                    )

            # 11a: THE DOCUMENT'S OWN DISCRIMINATOR VALUES, which is the key the two above
            # cannot be -- and the one the owner's ruling of 2026-11-20 names: **THE
            # SIGNATURE IS A CONFIRMATION, NOT A KEY.**
            #
            # `document+pointer-identity` selects on signature equality and
            # `document+pointer-structure` on `shape`, and for a UNION BRANCH both are
            # exhausted while the document itself still says which branch is which.
            # Measured on `adagents.json`: upstream's `AuthorizedAgents1` pins
            # `{'authorization_type': 'property_ids'}`, our branch for that node is
            # `…AuthorizedAgentsItemPropertyIds` and pins the same, and the two sides'
            # signatures and structures agree on NEITHER -- 0 sig hits and 0 shape hits out
            # of a 50-candidate pool, so the row read `DOCUMENT-NO-WORD-NO-IDENTITY` and the
            # census recorded a live subject as having none.  §4 is what makes that reading
            # backwards: it forbids MINTING a public name no document states, and says
            # nothing about a word whose upstream CITATION is positional.
            # `AuthorizedAgents1` is a fact about upstream's spelling; the subject is the
            # document's.
            #
            # **THE SELECTOR IS THE DOCUMENT'S OWN VOCABULARY AND NOTHING ELSE**, which is
            # the same standard :func:`shape` is held to.  :func:`consts` is every root
            # property the schema pins a `const` on -- the discriminator and its kin -- so
            # the comparison is "both sides say this node is the one where
            # `authorization_type` is `property_ids`".  Not one letter of either side's
            # SPELLING is read, which is what separates this from the text rules this
            # instrument has already refused (de-pluralising a name, matching on a suffix).
            #
            # **AN EMPTY CONST SET IDENTIFIES NOTHING AND IS REFUSED OUTRIGHT**, for
            # :func:`names_nothing`'s reason one level over: a union whose branches pin
            # nothing has no discriminator, every branch of every union in the document
            # would match, and "whichever came first" is not a subject.  Unique in the pool
            # or the row is refused and says so.
            # **AND NEVER FOR THE BARE STEM OF A NUMBERED FAMILY, which is the guard the
            # accountability gate taught this key.**  Without it, upstream's bare
            # `AuthorizedAgents` -- whose dumped schema is its first branch's -- bound to
            # `…AuthorizedAgentsItemPropertyIds`, so a word denoting the UNION got one
            # specific branch, and `tests/fixtures/public_api_declarations.json` already
            # declares that word `lowered-not-a-subject` on §4's ruling: "an anonymous object
            # or enum under a property is not a subject".  The declaration was right and the
            # key was re-minting the word it declines.
            #
            # The owner's ruling is about a POSITIONAL CITATION -- `AuthorizedAgents1` -- and
            # the bare stem is not one.  So the question asked here is upstream's own: did
            # THEIR generator number this word's siblings in this document?  If `<word>1`
            # exists there, `<word>` is that family's root and a branch is the one thing it
            # cannot be.  Read off `their_word`, which is the same family reading
            # :meth:`ordinal` already makes, and not off our tree.
            # Keyed on the word WE PUBLISH (`name`) and not on the declaration the dump
            # resolved to: the flat row for `AuthorizedAgents` resolves to upstream's
            # `AuthorizedAgents1` declaration, so a guard on the resolved word sees a digit
            # and lets the stem through -- which is exactly the row that got it wrong.
            # **AND IT MUST NOT BIND A WORD TO A BRANCH OF THE UNION THAT WORD DENOTES**
            # (the owner's ruling of 2026-11-20).  That substitution is a RETARGET, and a
            # retarget outranks the binding being found at all: a word naming the union and
            # then naming one of its branches is the worst available outcome, which is the
            # rule `Format`/`LegacyFormat` exists to serve.
            #
            # **MEASURED, and the mechanism is upstream of this key.**  Upstream's bare
            # `AuthorizedAgents` resolves through the `upstream-source` path to THEIR
            # `AuthorizedAgents1` declaration, whose `consts` are branch 1's -- so this key
            # read branch 1's pins as the word's own and bound `AuthorizedAgents` to
            # `…AuthorizedAgentsItemPropertyIds`, one of the six branches it denotes.
            #
            # **THE GUARD IS ON THE CANDIDATE AND NOT ON THE WORD**, which is what three
            # attempts on the word got wrong: `name` carries no digit and the resolved `word`
            # does, the `upstream-source` path rebinds both before this key sees them, and the
            # six legitimate `AuthorizedAgentsBy*` branches arrive by the same route -- so
            # every reading of the two spellings either missed the stem or took the six with
            # it.  Asked of the candidate, both halves are facts and neither is a spelling:
            # the hit IS a branch of a union root this document states (our own
            # `branches` record), and the resolution IS the stem-to-numbered redirect
            # (`word` is `name` plus digits).  Together that is "the word denotes the union
            # and the candidate is one of its branches", and nothing else matches it.
            #
            # **REFUSED AND NEVER FALLEN THROUGH**, which the ruling says in as many words: a
            # wrong binding found by a later key is the same defect wearing a different
            # label, so `pointer_refused` is set and the keys below decline too.
            if (
                not row.get("pointer_refused")
                and (want_consts := consts(their["schema"]))
                and "pointer_refused" not in row
            ):
                mine = self.ours["declarations"]
                hit = [k for k in pool if consts(mine[k]["schema"]) == want_consts]
                waiting = self.a_discriminator_with_no_class(doc, pool, hit[0]) if hit else ""
                if len(hit) == 1 and waiting:
                    # **A BRANCH IS NOT WHAT A CONSTS MATCH ESTABLISHES** (the owner's
                    # ruling of 2026-11-20).  A branch's `consts` ARE the discriminator's
                    # value, so matching on them picks a branch for every word of the
                    # family -- and where the document states a discriminated `oneOf` and
                    # our walk emits no class AT the node, the branches are the only
                    # candidates in the pool, so the key reaches for one of them however
                    # the word is spelled.  Measured on
                    # `adagents.json#/oneOf/1/properties/authorized_agents/items`, which
                    # `survey/discriminated_without_base.py` reports as one of
                    # `adcp-client-python-lfir`'s 25 nodes stating a discriminator with no
                    # class at it: upstream publishes ONE declaration there under three
                    # words -- `AuthorizedAgents`, `AuthorizedAgents1` and
                    # `AuthorizedAgentsByPropertyId` -- so nothing on the row tells the
                    # union's word from a branch's, and a guard on the SPELLINGS cannot
                    # exist.  Refusing the candidate can, and it is the right scope: the
                    # word whose subject is the missing BASE gets no binding, and a word
                    # the tree already binds keeps it through `BOUND-WITHOUT-A-KEY`.
                    #
                    # REFUSED and never fallen through, because a wrong binding found by a
                    # later key is the same defect wearing a different label.
                    row["pointer_refused"] = waiting
                elif len(hit) == 1:
                    return bind(
                        "document+consts",
                        hit[0],
                        f"the document pins {want_consts} at {pool[hit[0]] or '#'} and "
                        f"nowhere else in it",
                    )
                if len(hit) > 1:
                    row["pointer_refused"] = (
                        f"{len(hit)} pointers of the document pin {want_consts}"
                    )

            # 11b: THE `items` POINTER, for a word that is the document's own property name
            # read singular (the owner's ruling of 2026-11-20, on the evidence for
            # `SyncCreativeResult`, `SyncCatalogResult` and `SyncAudiencesAudience`).
            #
            # **ONE RULE AND NOT THREE COINCIDENCES.**  Upstream's generator names an inline
            # node after the property that states it; §4 derives ours at the position, so an
            # ARRAY's element gets the property's name plus `Item`.  So their `Creative` and
            # our `CreativesItem` are both `#/properties/creatives/items`, their `Catalog`
            # and our `CatalogsItem` are `#/properties/catalogs/items`, and their `Audience`
            # and our `AudiencesItem` are `#/properties/audiences/items`.  Measured: 0 shape
            # hits out of 16 candidates for the first, with `names_nothing` False -- the
            # structure key is reaching and finding nothing equal, so the two emitters
            # disagree about a keyword `shape` keeps at exactly these nodes.
            #
            # **THE KEY IS THE POINTER THIS POOL ALREADY CARRIES, which is why it is not a
            # text rule about either tree.**  :meth:`pointer_pool` maps our declaration to
            # the pointer in the document that reaches it, so the candidate is selected by
            # the document's own path; what upstream's word is compared against is the last
            # PROPERTY SEGMENT of that pointer, which is a word the DOCUMENT states.  Both
            # the plural property and its singular element reading are tried, because the
            # document says `creatives` and upstream says `Creative`.
            #
            # **AND IT IS REFUSING TO LOSE A BINDING RATHER THAN MINTING ONE**: the committed
            # `aliases.py` binds exactly these three today, and `SyncCreativeResult` is the
            # founding measurement of `test_public_words_resolve.py`'s
            # `test_our_own_source_does_not_import_a_word_the_package_refuses`
            # -- `ImportError: cannot import name 'SyncCreativeResult' from 'adcp.types'`,
            # raised from a function-scope import in `src/adcp/server/_creative_batch.py`.
            if not row.get("pointer_refused") and word:
                hit = [k for k, p in pool.items() if items_pointer_names(p, word)]
                if len(hit) == 1:
                    return bind(
                        "document+items-pointer",
                        hit[0],
                        f"the document states {word!r} at {pool[hit[0]]}, whose element our "
                        "walk declares",
                    )
                if len(hit) > 1:
                    row["pointer_refused"] = (
                        f"{len(hit)} pointers of the document name {word!r} at an element"
                    )

        # 12: THE DOCUMENT'S CONSTRAINED-SCALAR POSITIONS, which the two keys above cannot
        # reach because at such a position OUR TREE DECLARES NOTHING.
        #
        # `core/acceptance-policy-profile-ids.json` is an array of `{type: string,
        # minLength: 1}` and our walk lowers the root to `AcceptancePolicyProfileIDs` and the
        # ELEMENT to `constraints.StrMinLen1` -- an `Annotated[str, Field(min_length=1)]`
        # that belongs to no document, which is `adcp.types.constraints`' own first
        # paragraph.  So the pointer pool above holds the root and nothing else, and
        # `document+pointer-identity` has no candidate to gate: upstream's class is a
        # declaration where ours is an annotation.  That is the structural lane's own
        # refusal said precisely -- "the array-ELEMENT and root-model cases need a different
        # KEY, not a looser one".
        #
        # **THE POOL IS §3a's L1 CATALOGUE, which is the COMPILER'S OWN RECORD of what it
        # lowered at each pointer** (`codegen.catalogue.collect_scalars`, the same call
        # `codegen/emit.py` makes to build `Module.constrained`).  So the candidate at a
        # pointer is not inferred here; it is the symbol the run emitted there.
        #
        # **AND THE SELECTOR IS THE DOCUMENT'S OWN NODE against THEIR emission.**  The
        # catalogue position states a type word and a constraint set; upstream's declaration
        # dumps a canonical root schema; the two are compared as the acceptance-bearing
        # keywords they are, with `codegen.catalogue.ANNOTATIONS` dropped for §3a's reason
        # (an annotation does not change what a node admits).  Not one letter of either
        # side's spelling is read, which is what keeps this off the two rules this epic has
        # already refuted: `x-entity` names an entity KIND and is stated at 3,338 sites, so
        # it cannot identify a node; and de-pluralising the document's name is a TEXT rule.
        # The pointer is neither.
        #
        # **UNIQUE IN THE DOCUMENT, and that is the gate doing the work.**  A constraint set
        # carries no name -- `StrMinLen1` stands for every `minLength: 1` string in the
        # bundle -- so the TYPE cannot discriminate and only the position can.  One document
        # stating two positions with one constraint set refuses the row and says so, rather
        # than handing upstream's word whichever came first.
        if doc and their.get("schema") and "pointer_refused" not in row:
            scalars = self.scalar_pool(doc)
            want = admits(json.loads(their["schema"]).get("root") or {})
            hit = sorted({(p, n) for p, (states, n) in scalars.items() if states == want})
            if len(hit) == 1:
                pointer, symbol = hit[0]
                key = f"{OUR_CONSTRAINTS}.{symbol}"
                row.update(
                    verdict="BOUND",
                    how="document+pointer-constraint",
                    target=[key],
                    public=[[OUR_CONSTRAINTS, symbol]],
                    identity="document",
                    note=(
                        f"the document states that constraint at {pointer or '#'} and "
                        f"nowhere else in it, and our walk lowers it to {symbol}"
                    ),
                )
                return row
            if len(hit) > 1:
                row["pointer_refused"] = (
                    f"{len(hit)} positions of the document state that constraint"
                )

        row["identity_anywhere"] = (self.by_sig.get(their["sig"]) or [])[:3]
        if their["method"] == "none":
            row["verdict"] = "NOT-A-TYPE"
        elif doc and in_doc:
            row["verdict"] = "DOCUMENT-NO-WORD-NO-IDENTITY"
        elif doc and doc not in self.documents:
            #: **THE SECOND WAY OF THE SPLIT** (``adcp-client-python-5wr6``): upstream's
            #: declaring module names a document path this bundle does not hold, so no
            #: document of OURS states the subject and the row is CLOSED -- the answer
            #: ``CLAUDE.md`` gives for "no document states the subject any more" -- and
            #: not an emitter defect.  Measured over the committed table: 180 rows sat
            #: here under the old spelling, ``brand_discovery`` 69, ``manifest_schema`` 15
            #: and upstream's aggregate ``core``/``media_buy`` modules among them.
            row["verdict"] = "DOCUMENT-NOT-IN-OUR-BUNDLE"
        elif doc:
            row["verdict"] = "DOCUMENT-WE-DO-NOT-COMPILE"
        else:
            row["verdict"] = "NO-DOCUMENT-NO-SUBJECT"
        return row

    def publishes(self, mod: str, name: str) -> list[str]:
        """Where the LIVE tree binds `mod.name`, as the declaring paths a statement needs.

        Read through ``getattr`` on the module rather than off a table, because the question
        is what a consumer writing that import gets TODAY -- and returned as
        ``<module>.<qualname>`` of each object, which is the DEFINING site and not the path
        the import went through, so what gets written imports the subject rather than
        another re-export of it.

        **A UNION IS DECOMPOSED AND NOT REFUSED**, which is the shape four of these take:
        ``Refine`` is three branches of ``media_buy/get-products-request.json`` joined with
        ``|``, so ``get_args`` is what names them, and the writer's own union branch emits
        exactly that form.  Measured: without this clause ``Refine``,
        ``PrincipalReadResult`` and ``PrincipalSyncResult`` kept vanishing while their
        branches were all right there.

        Empty for anything no `from X import Y` can be written from -- a module object, a
        value, a name the module does not bind, or a union with a member from outside
        ``adcp``.  Those are left to their refusal, which is honest: there is no binding to
        keep.
        """
        try:
            held = getattr(importlib.import_module(mod), name)
        except BaseException:  # noqa: BLE001 -- an unbound name publishes nothing
            return []
        members = list(typing.get_args(held)) or [held]
        out: list[str] = []
        for member in members:
            where = getattr(member, "__module__", None)
            word = getattr(member, "__qualname__", None)
            if not where or not word or not where.startswith("adcp.") or "." in word:
                return []
            out.append(f"{where}.{word}")
        return out


# --------------------------------------------------------------------------- the modules

#: **UPSTREAM'S `adcp.types.base` IS OUR `adcp.types.envelopes` AND NO TABLE SAYS SO.**  The
#: owner's ruling states the equivalence; the KEYS find it, which is the difference between an
#: adapter and a list.  `AdCPBaseModel`, `AdcpRequest`, `AdcpResponse` and `FailedResponse` are
#: each declared exactly once in our tree under exactly upstream's word, so `word-unique`
#: binds all four with nothing written here.  The three envelope words are added to that
#: module's `__all__` whether or not the measured demand asks for them, because the module
#: upstream published carries them and an adapter for a module owes the module's own names.
BASE_OWES = ("AdcpRequest", "AdcpResponse", "FailedResponse")


HEADER = '''"""{title}

**GENERATED by `survey/adapter_surface.py` -- do not edit.**  Regenerate with the three
commands in that file's docstring.

**AN ALIAS IS A NAME AND NEVER A SECOND TYPE.**  Every statement below is a re-export, so
the object reached here IS the object the walk emitted from the document: `isinstance` holds
across both spellings and nothing here declares a class, so reading 6's count of
declarations does not move.{example}

**WHY THIS MODULE EXISTS AT UPSTREAM'S OWN PATH.**  The flat namespace at `adcp.types`
itself is reading 10's ONE surface for a flat spelling -- the alias module that carried it
was deleted at ea2a58cf1 -- and it is enough for an application that writes
`from adcp.types import <Name>`.  It is not enough for upstream's own kept machinery, which
writes `from {module} import <Name>` at MODULE SCOPE -- so an absent module takes the whole
importing file and, through `adcp/__init__.py`, the top-level public API with it.  This
module is that import satisfied, and it is derived from the demand rather than listed.

A name upstream's module carried that no document of the pinned bundle states is NOT
invented here: it raises from `__getattr__` with the reason, which is reading 10's "a name
with no schema subject gets a migration note and never a class" said at the import that asks
for it.
"""

from __future__ import annotations

#: This module restates upstream's words and declares no subject of its own, so every survey
#: that walks our surface skips it -- the marker is the declaration and not a list kept
#: elsewhere (`survey/alias_surface.py`'s own `MODULE_MARKER`).
__adcp_restates_upstream__ = "adcp {version}"
'''

#: **A NAMED TRIPLE AND NOT A TEMPLATE**, which is the sentence obeying its own clause:
#: "a path a consumer can type is a claim about the artifact, so only a path that RESOLVES
#: can be checked" (`tests_emit/test_prose_resolves.py`).  A `<placeholder>` is the one
#: spelling no import can grade, so the example names a row of THIS module's own table and a
#: module with no bound name gets no example at all.
EXAMPLE = """

The triple, read off this module's own table::

    {module}.{word} is {target}.{inner}

so `from {module} import {word}` and `from {target} import {inner}` are two spellings of one
object, and `isinstance` holds against either."""

REFUSAL = """

#: **THE NAMES THIS MODULE CANNOT SERVE, each with the reason it cannot.**  Reading 10: "a
#: name with no schema subject gets a migration note and never a class".  Served as an
#: `AttributeError` carrying the reason, so `from {module} import X` fails where the name has
#: no subject and says WHY, rather than resolving to something that silently is not what the
#: caller asked for.
__adcp_refused__ = {refused}

#: **THE MODULE UPSTREAM PUBLISHES AS A NAMESPACE IS SERVED BY OURS**, or `None` where
#: upstream's module is not one.  Measured off their own source and never listed: of every
#: module in their hand-written type layer, exactly two bind nothing but plain re-exports of
#: their generated tree and declare no class or function of their own -- `_generated`
#: (2,981 bindings, 2,969 of them straight out of `adcp.types.domains`) and `error_details`
#: (98 and 96).  A module whose whole content is "every generated name" owes every generated
#: name, and a census over module-SCOPE imports cannot measure that: `adcp/server/mcp_tools`
#: reaches into it with `getattr`, so the demand showed 30 names and the suite then stopped
#: on `_generated.ValidateInputRequest` with every one of the 30 present.
__adcp_delegates_to__ = {delegate}


def __getattr__(name: str) -> object:
    why = __adcp_refused__.get(name)
    if why is not None:
        raise AttributeError(
            f"{{__name__}}.{{name}} is upstream's and has no subject in the pinned bundle: "
            f"{{why}}. See docs/migration-from-upstream.md"
        )
    # **DELEGATION IS A NAME AND NOT A SECOND ANSWER.**  The namespace reached here is OUR
    # own flat surface, whose names one lane already decided; this adds no decision of its
    # own, declares nothing, and is lazy -- so a module of 3,477 names costs nothing at
    # import.  The refusal table is read FIRST, because a verdict about this name at this
    # module outranks the namespace's answer to the same word.
    if __adcp_delegates_to__ is not None:
        import importlib

        held = importlib.import_module(__adcp_delegates_to__)
        try:
            return getattr(held, name)
        except AttributeError:
            pass
    raise AttributeError(f"module {{__name__!r}} has no attribute {{name!r}}")


def __dir__() -> list[str]:
    if __adcp_delegates_to__ is None:
        return sorted(__all__)
    import importlib

    return sorted(set(__all__) | set(dir(importlib.import_module(__adcp_delegates_to__))))
"""


def owner(module: str, target: Path, restored: frozenset[Path]) -> str | None:
    """Who holds this path, where it is NOT this writer's to write: the reason, or `None`.

    **THE WRITER OWNS A PATH THAT IS ABSENT OR THAT CARRIES ITS OWN MARKER, AND NOTHING
    ELSE.**  Read as a predicate over the path rather than as "the file exists", which is
    the distinction `adcp-client-python-smzq` is about: `target.exists()` is true of the
    writer's OWN last output, so skipping on it meant the instrument could never ADD A NAME
    to a module it had written -- a schema bump moved the table beside it and left every
    adapter module at its old contents, with nothing saying so.  The two clauses here are
    the two things that skip was standing in for, each said as what it actually is:

    * **upstream's own file, restored** (`survey/upstream_machinery.restored_paths`): the
      bytes at the path are upstream's at the commit the classification names.  Measured on
      this tree: six paths, and five of them -- `_legacy_assets`, `_scalar`, `_str_enum`,
      `_wire`, `error_narrowing` -- are paths this writer's own demand names.  Derived from
      the classification and never listed, so a module restored tomorrow is protected
      without this file changing.
    * **a module of OURS**: a path that exists, carries no marker of an adapter, and is not
      upstream's restored file either -- which is our EMITTED domain surface
      (`adcp.types.core` is a document's module of ours AND the name of a hand-written
      machinery module of theirs) or any other hand-authored module of the layer.  Where
      their path is already ours, ours wins (`survey/dropin/_dropin.py`'s own rule), read
      here at file granularity because this writes FILES and not a loader.

    Neither clause reads a module NAME, because the hazard is a path: upstream's
    `versioned_bases/_runtime.py` and our `_runtime.py` are two files whose module leaf is
    one word, and a name-keyed exclusion would protect ours as though it were theirs.

    And a third clause, which is this writer's own reach rather than someone's ownership:
    **A MODULE A LOADER ALREADY ANSWERS FOR IS NOT A FILE THIS WRITER CAN WRITE, and the
    import system is asked rather than the filesystem.**  `adcp.types.domains` is a package
    served by a FINDER that goes in front of `PathFinder` (`adcp/types/domains/__init__.py`
    binds `<mirror>.<rest>` to the built module `adcp.types._schemas.<rest>`), so EVERY
    module of that subtree is answered by the loader and not by a file -- including the ones
    whose directory exists.

    This clause read `target.parent.is_dir()` and that was measured wrong: `domains/` is a
    real directory, so the writer created `domains/core.py` and `domains/creative.py`, and
    both are files no import reaches.  `from adcp.types.domains.core import DomainBreakdown`
    raised `ImportError ... from 'adcp.types._schemas.core'` with that file sitting on disk,
    because the finder had already answered -- two modules written, two names served, zero
    imports satisfied, and nothing saying so.  `importlib.util.find_spec` is the reading that
    cannot be wrong about it: where a spec comes back whose origin is not this path, something
    else is already serving the name.
    """
    if target.resolve() in restored:
        return "upstream's own file, restored"
    #: **THE FLAT NAMESPACE IS THE ONE ROW WHOSE TARGET IS NOT ITS MODULE'S OWN FILE**, by
    #: this writer's own design: `adcp.types`'s `__init__` IS the package and is hand-written
    #: on purpose, so the flat names go to `_adapter.py` and that `__init__` imports them.
    #: A loader answering for `adcp.types` is therefore OUR `__init__` consuming this
    #: writer's output and not something else serving the name, which is the only case where
    #: the clause below would read a collaboration as a collision.
    try:
        spec = None if module == "adcp.types" else importlib.util.find_spec(module)
    except BaseException:  # noqa: BLE001 -- an unimportable parent is not a claim on the path
        spec = None
    if spec is not None and spec.origin not in (None, "built-in", "frozen"):
        #: **THE READING IS THE MODULE'S OWN PATH AGAINST THE ORIGIN'S, AND NEVER THE TARGET
        #: FILE'S.**  A loader that MAPS a module serves it from somewhere its own dotted
        #: name does not name -- `adcp.types.domains.core` is answered out of
        #: `types/_schemas/core/__init__.py` -- and that mismatch is the whole signal.  The
        #: target file is not the comparison, because this function is also asked about a
        #: tree that is not the live package (the gate writes into `tmp_path`), where the
        #: live origin is never the target and the clause would then refuse every path.
        leaf = "/".join(module[len("adcp.types") :].lstrip(".").split("."))
        origin = str(Path(spec.origin).as_posix())
        if not origin.endswith((f"/{leaf}.py", f"/{leaf}/__init__.py")):
            return f"a loader already answers for {module}, at {spec.origin}"
    if not target.parent.is_dir():
        return f"no directory at {target.parent.name}/ -- the module is served by a loader"
    if not target.exists():
        return None
    if MARKER in target.read_text():
        return None
    return "a module of ours, which this writer did not write"


#: Where a NAMESPACE module of upstream's is served from.  One entry, because our flat
#: surface is one namespace; the KEYS are measured (:func:`namespaces`) and never listed.
OUR_NAMESPACE = "adcp.types"

#: **THE RESERVED COMPAT ROOTS, and they are the whole of where a second spelling may
#: live** (``adcp-client-python-u1vy``, `docs/plan/alias-layer.md` §4's CONFINEMENT:
#: "the compat module exports the second spelling, and the domain surface does not").
#: A module path this writer can name that is NOT one of these presents as a DOMAIN
#: surface to a reader -- ``adcp.types.buyer`` and ``adcp.types.seller`` are upstream's own
#: hand-written curated partial surfaces, and ``adcp.types.domains.<word>`` is the shape
#: our own per-document mirror uses -- so a cross-domain binding written there is an
#: object reachable at two domain paths, which §1 forbids in bold capitals: "**'ONCE'
#: MEANS ONE NAME ON THE WHOLE SURFACE, NOT ONE PER DOMAIN.**"
COMPAT_ROOTS = frozenset(
    {
        "adcp.types",  # the flat namespace, served from `_adapter.py`
        "adcp.types.aliases",
        "adcp.types.legacy",
        #: upstream's published class names, bound to ours by ``emit_legacy_names`` -- "an
        #: alias is a second spelling of one object", that generator's own first paragraph.
        "adcp.types.legacy_names",
        "adcp.types.capabilities",
        #: **UPSTREAM'S OPT-IN IDENTITY MODULE, and it is `capabilities`' kind and not
        #: `buyer`'s.**  Upstream 10.2.1 publishes 21 words at `adcp.types.experimental_identity`
        #: -- `AccountCapabilities`, `TrustAgent`, `GrantAbsentDetails` and 18 more -- and every
        #: one is a second spelling of a class this tree emits from a document.  That is what a
        #: compat root IS; the module is not a curated partial surface of roles the way
        #: `buyer` and `seller` are, and nothing about it presents to a reader as a DOMAIN.
        #:
        #: **MEASURED 2026-12-10, and leaving it out is what cost the words.**  This tree used
        #: to carry a HAND-WRITTEN `experimental_identity.py` whose six locally-composed
        #: classes shadowed the layer; deleting it (the owner: *"We cannot have any manually
        #: created class that describes a type from the JSON schema"*) left 16 of the 21 words
        #: resolving through the ordinary keys and 5 bound only by :data:`ASSERTED`. With this
        #: path outside the set, :func:`_confined` confined all 27 of the module's rows away
        #: from it, the writer then refused a module with no rows left ("every one of its 0
        #: rows is refused"), and upstream's words reached nothing -- while the run REPORTED
        #: them served, naming our class's own path (`AccountCapabilities ->
        #: adcp.types.protocol.AccountManagementCapabilities`) rather than a binding of the
        #: word a consumer actually imports.
        "adcp.types.experimental_identity",
        "adcp.types._generated",
        "adcp.types.compat",
    }
)

#: **THE MODULES THE RESOLUTION GOVERNS, by the namespace key its table carries**
#: (``docs/plan/architecture.md`` §10a; ``docs/plan/alias-layer.md`` "The renderers").
#: ``survey/identifier-resolution.tsv`` holds one row per public ``(namespace,
#: identifier)`` over exactly these namespaces, and :func:`write_modules` RENDERS those
#: rows -- the import's target comes from the row and never from the join, and an
#: identifier the writer would bind with no row is a raise naming it, never a fallback.
#: The flat namespace's rows are keyed ``adcp.types._adapter`` because ``_adapter.py`` is
#: the module that binds them.
#:
#: A module path absent here (``_generated``, ``capabilities``, the delegating
#: namespaces) has no namespace in the committed table, so its bindings stay the join's
#: own rendering -- a recorded residue of the design, not a decision smuggled back in.
RESOLUTION_RENDERED: dict[str, str] = {
    "adcp.types": "adcp.types._adapter",
    "adcp.types.aliases": "adcp.types.aliases",
    "adcp.types.legacy": "adcp.types.legacy",
    "adcp.types.experimental_identity": "adcp.types.experimental_identity",
}


def _resolution_governs(out: Path) -> bool:
    """Is ``out`` the COMMITTED surface -- the one tree the resolution table describes?

    The table's rows are statements about ``src/adcp/types``; a gate handing
    :func:`write_modules` a ``tmp_path`` tree of forged rows is proving the ownership and
    confinement clauses, and the table carries no row for a forged identifier to render.
    So the row requirement binds exactly where the decided surface is being written, which
    is also the only tree a consumer imports.
    """
    committed = Path(__file__).resolve().parents[1] / "src" / "adcp" / "types"
    return out.resolve() == committed


@functools.cache
def _decided_rows(namespace: str) -> dict[str, tuple[str, str]]:
    """The resolution table's rows for ``namespace``, read once per run.

    ``codegen.facade.resolution_rows`` is the one reader every renderer shares; it refuses
    a missing table, a duplicated key and a table whose recorded emitted-tree digest is
    not the committed tree's -- so by the time a row reaches this writer, the table is
    known to describe the tree being written beside.
    """
    from codegen.facade import resolution_rows

    return resolution_rows(namespace)


def _public_pairs(row: dict) -> list:
    """The ``[module, word]`` pairs a row's ``public`` column holds, parsed and not split.

    A STR in the committed table's shape (a list literal) or the LIST the join hands the
    writer in memory -- the writer consumes both, and the forged rows of its own tests
    carry the list.
    """
    raw = row.get("public")
    if isinstance(raw, str):
        try:
            return list(ast.literal_eval(raw or "[]"))
        except (ValueError, SyntaxError):
            return []
    return list(raw or [])


def _confined(module: str, row: dict) -> bool:
    """Is this bound row forbidden at ``module`` by the confinement rule (u1vy)?

    A row is confined away from every module that presents as a domain surface unless the
    row's own public path IS that module -- the word is then the object's one domain path,
    not a second spelling of an object another domain declares.  ``public`` holds
    ``[module, word]`` pairs; a union row holds several, and ONE of them naming this
    module is enough (the union is the object's own declaration in pieces).

    The reserved compat roots are never confined: the whole carve-out they get IS the
    second spelling, which is what makes the layer a compat layer.
    """
    if module in COMPAT_ROOTS:
        return False
    return not any(
        isinstance(p, (list, tuple)) and len(p) == 2 and p[0] == module
        for p in _public_pairs(row)
    )


def namespaces(oracle: ua.Oracle | None) -> frozenset[str]:
    """Which modules of upstream's are PURE RE-EXPORT NAMESPACES of their generated tree.

    Read off their own source, as a property rather than as a list: every module-scope
    binding is a plain `import` out of `adcp.types.domains`, and the module declares no
    class and no function of its own.  Measured on 9.6.1: `adcp.types._generated` (2,981
    bindings, 2,969 from the generated tree) and `adcp.types.error_details` (98 and 96), and
    nothing else clears 0.75.  The threshold is `>= 0.9` with at least twenty bindings, and
    the declaration screen is what keeps a topic module with a few re-exports out.
    """
    if oracle is None:
        return frozenset()
    per: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for (module, _name), statement in oracle.bindings.items():
        if module.startswith(ua.THEIR_GEN):
            continue
        kind = statement.kind
        if kind in ("import", "import-as"):
            kind += "-gen" if statement.ref_module.startswith(ua.THEIR_GEN) else "-other"
        per[module][kind] += 1
    out = set()
    for module, kinds in per.items():
        total = sum(kinds.values())
        from_gen = kinds["import-gen"] + kinds["import-as-gen"]
        if total >= 20 and from_gen / total >= 0.9 and not (kinds["class"] or kinds["function"]):
            out.add(module)
    return frozenset(out)


def served_outside(out: Path, owned: set[Path]) -> set[str]:
    """Every word a module of ``out`` publishes that THIS WRITER does not write.

    **THE SCREEN'S EVIDENCE, AND WHY IT IS NOT CIRCULAR.**  A refusal row claims a word has
    no subject here.  Where another layer publishes that word, the claim is false and
    ``tests/test_public_words_resolve.py`` says so -- "refused but bound anyway, so the ROW
    is what is wrong".  The layers that answer are not this writer's: the emitter's
    ``_schemas``, ``_surface`` and per-domain modules, ``survey/emit_legacy_names.py``'s
    ``legacy_names``, and the hand-written helpers.  Reading THEM cannot justify a row this
    writer wrote, which is the whole failure of ``BOUND-WITHOUT-A-KEY``.

    **READ FROM THE AST AND NEVER THROUGH THE FACADE.**  ``adcp.types.__getattr__`` consults
    this layer, so importing the package to answer "is the word served" would route the
    question back through the artifact.  Each module's own ``__all__`` is a literal, so the
    AST answers it with no import and no ordering to get wrong -- and a module that states
    no ``__all__`` contributes nothing rather than everything.
    """
    words: set[str] = set()
    for path in sorted(out.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        #: **A MODULE'S EXISTENCE IS NOT THIS WRITER'S ROW, so ownership does not screen it.**
        #: `aliases.py`, `_adapter.py` and `_generated.py` are files this writer fills, and
        #: they are importable WORDS whatever rows go in them -- `from adcp.types import
        #: _generated` has always worked. The ownership test below applies to `__all__`,
        #: where a word this writer binds must not justify its own refusal row; a module
        #: name cannot be self-justifying because the file is there either way.
        words.add(path.stem)
        if path in owned:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for node in tree.body:
            if not isinstance(node, ast.Assign):
                continue
            if not any(isinstance(x, ast.Name) and x.id == "__all__" for x in node.targets):
                continue
            if isinstance(node.value, (ast.List, ast.Tuple)):
                words |= {
                    e.value for e in node.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)  # noqa: E501
                }
    return words


def stems_owed_flat(
    owed: dict[tuple[str, str], list[str]],
    join: Join,
    surface: Path,
) -> list[str]:
    """The CLUSTER-STEM words this run would serve nowhere, which the flat root then owes.

    **THE RULING THIS IMPLEMENTS (the owner, board thread 221): option A, compat-root
    rows, ADDITIVE.**  The correlation table decides a word and its subject, and 46 of its
    rows are the cluster stems -- the families whose base the re-emission closed
    (:data:`_STEM_CLOSED`) -- whose every asking module sits under ``adcp.types.domains.``,
    a path :func:`owner` refuses because a loader already answers for it out of the
    ``_schemas`` tree.  The row is true and changes nothing a consumer can import, which is
    the bead's alias-side defect in one sentence: **the words resolve nowhere.**  The flat
    root is the one reserved compat root a decided word is always servable at -- the shape
    ``AuthorizedAgents`` already carries on trunk -- so a stem word this run would serve
    nowhere is OWED there, and the writer needs no rule of its own to place it:
    ``adcp.types`` is a compat root the confinement never refuses.

    **ADDITIVE, AND THE TWO HALVES THAT KEEP IT SO.**  Minting a flat row over a word
    another layer already serves would put a second object at one word -- the shape
    ``adcp-client-python-u1vy``'s confinement exists to prevent -- so the rule fires only
    where BOTH hold:

    * **no asking module can serve the word.**  Every module that asks for it is a path
      :func:`owner` refuses (upstream's own restored file, a module of ours, or a path a
      loader answers for) or a module the confinement moves the word away from
      (:func:`_confined`: the row's public path is not that module and the module is no
      compat root).  Measured on this tree, the stems' askers are ``domains.adagents`` and
      ``domains.media_buy`` with its nested modules, every one loader-answered.
    * **no other layer publishes the word.**  :func:`served_outside`'s AST reading of the
      layers' own ``__all__``, and never the facade, which is the non-circular discipline
      that function exists for.  Measured: 13 of the 46 stem words are served by
      ``legacy_names`` branch-precise -- ``AuthorizedAgents10`` is
      ``HostedAudioFormatDeclaration`` there, and ``CommittedMetrics1`` and
      ``ProductRefinementRequests2..4`` likewise -- so they keep the object a consumer can
      already import, and the remaining 33 are the mint.

    **SCOPED TO THE STEMS, which is the ruling's own scope.**  The correlation table also
    carries 283 non-stem words whose rows sit at loader-answered modules
    (``AcceptProposalResponse1..7``, ``AdcpAgentsAuthorization21..213``, ...); minting
    those flat was named "a flat-surface decision of its own" and is NOT this rule.
    :data:`_STEM_CLOSED` is the screen, so only the defect class the bead measured gains
    the root.

    **THE READING IS OVER THE TREE THE CENSUS WALKED** (``surface``, this run's ``--src``),
    which is the tree ``--write`` rewrites in the committed flow -- the same one-tree
    assumption the ours dump carries.
    """
    asking: dict[str, set[str]] = collections.defaultdict(set)
    for mod, name in owed:
        asking[name].add(mod)
    restored = um.restored_paths()
    adapter = surface / "_adapter.py"
    #: **THE WRITER'S OWN FLAT FILE IS THE ONE PATH EXCLUDED from the "another layer
    #: publishes it" reading.**  Every other module under the surface -- ``legacy_names``,
    #: ``compat``, ``aliases``, the domain modules, ``_flat`` -- counts as a publisher, so
    #: the mint can never stand a second binding beside one that exists.
    published_elsewhere = served_outside(surface, {adapter})
    owed_flat: list[str] = []
    for word in sorted(_applied()):
        entry = _applied()[word]
        if not str(entry.get("why", "")).startswith(_STEM_CLOSED):
            continue
        if ("adcp.types", word) in owed or word in published_elsewhere:
            continue
        #: The row the join would bind at each asker, reduced to the one column
        #: :func:`_confined` reads: the subject's own public path.  ``Join.asserted``
        #: binds every asking module for a decided word -- the entry states no ``at`` --
        #: so the verdict is not in question here, only where the row may live.
        public = join.public(entry["ours"])
        row = {"public": [public] if public else []}
        for mod in sorted(asking.get(word, ())):
            rest = mod[len("adcp.types") :].lstrip(".")
            path = (
                adapter
                if not rest
                else surface.joinpath(*rest.split(".")).with_suffix(".py")
            )
            if owner(mod, path, restored) is not None:
                continue
            if _confined(mod, row):
                continue
            break  # a module that can serve this word does, and no mint is owed
        else:
            owed_flat.append(word)
    return owed_flat


#: Where the codemod's generated maps go.  ``src/adcp/migrate/v3_to_v4.py`` imports them.
CODEMOD = Path("src/adcp/migrate/_generated_maps.py")

#: Upstream's own address prefix, stripped to get the key ``v3_to_v4`` uses: its
#: ``GENERATED_POC_SOURCE_SYMBOL_MAP`` is keyed on the DEFINING private module stem --
#: ``("core.product_filters", "Country")`` -- which is this prefix removed.
_THEIR_PREFIX = "adcp.types.domains."

#: The generated file's own docstring, assembled rather than quoted so this module carries
#: no nested triple quote.
_CODEMOD_DOC = "\n".join(
    (
        'r"""The v3 -> v4 codemod\'s maps, GENERATED from the adapter table.',
        "",
        "**ONE GENERATOR, ONE TABLE, TWO OUTPUTS.**  ``survey/adapter_surface.py`` writes the",
        "alias layer a consumer imports today and this file, which is what rewrites a",
        "consumer's imports so that layer can be withdrawn.  Both are the same statement about",
        "the same rows -- an old name and the class holding its subject now -- so they are",
        "emitted together and cannot drift.",
        "",
        "**THE ALIAS LAYER IS A CRUTCH AND THIS IS ITS EXIT.**  These maps do not need",
        "``from adcp.types import AuthorizedAgents`` to work; they need to REWRITE it into the",
        "import that does.  That is why a key carries an ADDRESS and not only a symbol: the",
        "table's ``module`` column is upstream's path and ``public`` is the supported path of",
        "ours, which is exactly the pair a rewrite needs.",
        "",
        "**HAND-MAINTAINED ROWS MUST SHRINK.**  ``v3_to_v4.py`` keeps its own maps for what the",
        "table cannot express, and the suite gates that they only get smaller -- the same shape",
        "as the ``BOUND``-count gate.  A row typed out by hand goes stale when a subject moves,",
        "which is ``adcp-client-python-rpju``: ``(\"core.product_filters\", \"Country\")`` was",
        "written down as ``adcp.types.ProductFilterCountry`` and the subject has since moved to",
        "the shared scalar ``adcp.types.core.CountryCode``.  A generated row cannot do that.",
        "",
        "Regenerate with ``survey/adapter_surface.py ... --write-codemod``.  Do not edit.",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "",
    )
)


def codemod_maps(rows: list[dict]) -> tuple[dict, dict, dict]:
    """``(symbol map, (stem, symbol) map, the names no row can rewrite)``.

    A rewrite needs a destination that RESOLVES, so the value is the row's ``public`` pair
    and never its ``target``: ``adcp.types._schemas.core.country_code.CountryCode`` is where
    the class is declared and ``adcp.types.core.CountryCode`` is what a consumer may write.

    **A BARE SYMBOL IS MAPPED ONLY WHERE IT IS UNAMBIGUOUS.**  The same word describes
    different schemas in different generated modules, so a symbol two addresses disagree
    about is left to the keyed map -- the reasoning ``GENERATED_POC_SOURCE_SYMBOL_MAP``
    already carries in its own comment, applied to thousands of rows instead of 23.

    **A ROW WITH NO TARGET IS A NAME THE CODEMOD CANNOT REWRITE.**  Returned rather than
    dropped: that is the work a downstream repository does by hand, and it is what the
    unmapped count actually measures.
    """
    keyed: dict[tuple[str, str], str] = {}
    by_symbol: dict[str, set[str]] = collections.defaultdict(set)
    unrewritable: dict[str, str] = {}
    for row in rows:
        module, name = row.get("module") or "", row.get("name") or ""
        if not module.startswith(_THEIR_PREFIX) or not name:
            continue
        stem = module[len(_THEIR_PREFIX) :]
        public = row.get("public") or []
        pair = public[0] if public and public[0] else None
        if row.get("verdict") not in ("BOUND", "BOUND-WITHOUT-A-KEY") or not pair:
            unrewritable.setdefault(name, row.get("verdict") or "no verdict")
            continue
        keyed[(stem, name)] = f"{pair[0]}.{pair[1]}"
        by_symbol[name].add(f"{pair[0]}.{pair[1]}")
    symbols = {name: next(iter(found)) for name, found in by_symbol.items() if len(found) == 1}
    for name in {n for _, n in keyed}:
        unrewritable.pop(name, None)
    return symbols, keyed, unrewritable


def write_codemod(rows: list[dict], out: Path) -> tuple[int, int, int]:
    """Write :data:`CODEMOD`; return ``(symbols, keyed rows, names it cannot rewrite)``."""
    symbols, keyed, unrewritable = codemod_maps(rows)
    body = [_CODEMOD_DOC]
    body.append("#: Bare symbol -> the supported path, where ONE address answers for the word.\n")
    body.append("SYMBOL_MAP: dict[str, str] = {\n")
    body += [f'    "{n}": "{w}",\n' for n, w in sorted(symbols.items())]
    body.append("}\n\n")
    body.append("#: (defining private module stem, symbol) -> the supported path.  Keyed, because\n")
    body.append("#: the same word describes different schemas in different modules.\n")
    body.append("SOURCE_SYMBOL_MAP: dict[tuple[str, str], str] = {\n")
    body += [f'    ("{s}", "{n}"): "{w}",\n' for (s, n), w in sorted(keyed.items())]
    body.append("}\n\n")
    body.append("#: A name no row can rewrite, with the verdict saying why: the work a downstream\n")
    body.append("#: repository does BY HAND, and the honest reading of the unmapped count.\n")
    body.append("UNREWRITABLE: dict[str, str] = {\n")
    body += [f'    "{n}": "{w}",\n' for n, w in sorted(unrewritable.items())]
    body.append("}\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(body))
    return len(symbols), len(keyed), len(unrewritable)


def write_modules(
    rows: list[dict],
    out: Path,
    version: str,
    restored: frozenset[Path] | None = None,
    delegating: frozenset[str] = frozenset(),
) -> tuple[dict[str, tuple[int, int]], dict[str, str], dict[str, dict[str, str]], dict[str, int]]:
    """One module per upstream module the demand names, with its names and its refusals.

    **A PATH THIS WRITER DOES NOT OWN IS NEVER WRITTEN, AND A PATH IT OWNS IS REWRITTEN**
    (:func:`owner`, and `adcp-client-python-smzq` for the defect that is).  Those are the
    two halves of one repair and neither works alone: without the ownership reading a
    re-run overwrites upstream's restored machinery with generated re-exports, and with a
    blanket "the target exists" skip the instrument cannot add a name to its own module and
    stops being derived at the first schema bump.  A refusal is REPORTED with its reason
    (:func:`main` prints it) rather than recorded as a module written with no names.

    The FLAT namespace is written to `_adapter.py` for the same reason: `adcp.types`'s own
    `__init__` is the package, it is hand-written on purpose ("a package's own `__init__` IS
    the package, so it is bound before `__path__` is consulted"), and it resolves a flat name
    through a module rather than carrying a list.
    """
    #: Measured live by default (`survey/upstream_machinery.restored_paths`) and a PARAMETER
    #: so the gate can hand this function a tree of its own: the one thing worth proving
    #: about the clause is that a run targeting a restored path leaves its bytes alone, and
    #: a check that proved it against `src/adcp/types` would destroy the tree when it failed.
    restored = um.restored_paths() if restored is None else restored
    by_module: dict[str, list[dict]] = collections.defaultdict(list)
    for row in rows:
        by_module[row["module"]].append(row)
    # **A REFUSAL THAT CONTRADICTS THIS TABLE'S OWN BOUND ROW IS NOT A DECISION.**
    # The verdict is computed per ADDRESS, so one word can be `BOUND` at `adcp.types` and
    # refused at `adcp.types._adapter` for the same subject -- and `__adcp_refused__` is
    # written per module, so the refusal row then states the opposite of the table it came
    # from.  `tests/test_public_words_resolve.py` reads the word across the surface and
    # reported 73 such rows, every one "refused but bound anyway, so the ROW is what is
    # wrong".  It is: a word this table binds anywhere is served, and a module that cannot
    # serve it says nothing rather than claiming it has no subject.
    #
    # **THE EVIDENCE IS THE TABLE AND NEVER THE ARTIFACT.**  That is the whole difference
    # from `BOUND-WITHOUT-A-KEY`, which asked the live tree and so cited the alias layer as
    # the reason for generating the alias layer.  This reads the rows the join just decided.
    bound_anywhere = {row["name"] for row in rows if row["verdict"] in ("BOUND", "BOUND-WITHOUT-A-KEY")}  # noqa: E501
    #: And the words another LAYER publishes, which a table of classes cannot see: a module
    #: name, an ``Annotated`` alias, a hand-written helper.  :func:`served_outside` reads
    #: them off each module's own ``__all__`` through the AST.
    _mine = {
        out / "_adapter.py"
        if not m.removeprefix(OUR_NAMESPACE).lstrip(".")
        else out.joinpath(*m.removeprefix(OUR_NAMESPACE).lstrip(".").split(".")).with_suffix(".py")
        for m in {r["module"] for r in rows}
    }
    bound_anywhere |= served_outside(out, _mine)
    written: dict[str, tuple[int, int]] = {}
    refused_paths: dict[str, str] = {}
    #: **THE ROWS THE CONFINEMENT RULE MOVES** (``adcp-client-python-u1vy``), reported per
    #: module so the run SAYS what it confined instead of shrinking the surface quietly --
    #: the same principle the ``BOUND``-count gate holds.  Keyed by module, each entry the
    #: word and the public path it is still served at (a compat root always binds it).
    confined_rows: dict[str, dict[str, str]] = collections.defaultdict(dict)
    #: **THE MODULES THE CONFINEMENT RETIRES** -- a module at a domain-shaped path whose
    #: every binding was a cross-domain second spelling.  Nothing permitted remains for it
    #: to serve, and "a module of the surface that exports nothing is a defect" is
    #: ``tests_emit/test_the_surface_exports_something.py`` clause 1's own sentence, so the
    #: file is REMOVED rather than rewritten empty.  Measured on the first run of this rule:
    #: ``adcp.types.buyer`` and ``adcp.types.seller`` (upstream's hand-written curated
    #: partial surfaces, every name a cross-domain convenience) and
    #: ``adcp.types.domains.brand_discovery``.
    retired_modules: dict[str, int] = {}
    for module, group in sorted(by_module.items()):
        # **THE WHOLE MODULE PATH AND NOT ITS LEAF.**  A leaf collapses
        # `adcp.types.domains.core.format` onto `format.py` beside `capabilities.py`, which
        # is a file at a path no module names; the demand reached a nested module for the
        # first time on this branch and the flattening would have written four such files.
        rest = module[len("adcp.types") :].lstrip(".")
        target = (
            out / "_adapter.py" if not rest else out.joinpath(*rest.split(".")).with_suffix(".py")
        )
        held = owner(module, target, restored)
        if held is not None:
            refused_paths[module] = f"{target.name}: {held}"
            continue
        # **THE ROWS THIS MODULE RENDERS, where the resolution governs it** (§10a).  For a
        # governed module the join below still decides WHICH identifiers are candidates and
        # which are refused with a reason, but every BINDING's target is the row's -- the
        # writer formats, it never decides -- and a candidate with no row raises by name.
        resolved_ns = RESOLUTION_RENDERED.get(module) if _resolution_governs(out) else None
        decided = _decided_rows(resolved_ns) if resolved_ns is not None else None
        statements: list[str] = []
        unions: list[str] = []
        names: list[str] = []
        refused: dict[str, str] = {}
        for row in sorted(group, key=lambda r: r["name"]):
            # `BOUND-WITHOUT-A-KEY` writes its statement exactly as `BOUND` does: the ruling
            # is that a live binding is kept, so the only difference between the two is which
            # column a reader learns the gap from.
            if row["verdict"] not in ("BOUND", "BOUND-WITHOUT-A-KEY"):
                # **THE REASON IS THE RICHEST ONE THE ROW HOLDS, not the verdict alone.**
                # A verdict names the CLASS of refusal; the sentences below name THIS name's
                # own obstruction, and the obstruction is what a caller reading an
                # `AttributeError` needs.  Measured on the name that cost the most:
                # `GetProductsField` read `DOCUMENT-NO-WORD-NO-IDENTITY`, which says nothing
                # about the `anyOf` of two enumerations behind it.
                if row["name"] in bound_anywhere:
                    # Served at another address of this same table: see `bound_anywhere`.
                    continue
                if row["verdict"] == "NOT-A-TYPE" and "module" in (
                    row.get("stated_refused") or ""
                ):
                    # **A WORD THAT NAMES A MODULE IS NOT A WORD WITH NO SUBJECT.**
                    # `__adcp_refused__` exists to raise `AttributeError` with a reason for a
                    # name no document states; `aliases` and `generated` name MODULES of
                    # ours, which upstream's own tree also published as modules, and both are
                    # reachable -- `aliases` as a submodule and `generated` through
                    # `adcp/__init__.py`'s spelling map. `NOT-A-TYPE` is right about the KIND
                    # and writing it here would refuse a word the package serves, which is
                    # the contradiction `tests/test_public_words_resolve.py` reads as a stale
                    # row. The verdict stays in the TABLE, where the kind is the finding.
                    continue
                detail = row.get("flattened_enum") or row.get("stated_refused") or ""
                refused[row["name"]] = f"{row['verdict']}: {detail}" if detail else row["verdict"]
                continue
            # **CONFINEMENT (``adcp-client-python-u1vy``): a second spelling is served at a
            # reserved compat root and nowhere a reader could take for a domain.**  The row
            # still binds -- the table's target is unchanged and the flat root carries the
            # word -- so this is a REPORTED move and not a refusal: ``confined_rows`` names
            # the word and where it is still served, and the ``BOUND`` count does not move.
            if _confined(module, row):
                still = sorted(
                    {
                        f"{p[0]}.{p[1]}"
                        for p in _public_pairs(row)
                        if isinstance(p, (list, tuple)) and len(p) == 2
                    }
                )
                confined_rows[module][row["name"]] = "; ".join(still[:2])
                continue
            paths = [
                tuple(p) if p else tuple(k.rsplit(".", 1))
                for p, k in zip(row["public"], row["target"])
            ]
            if len(paths) > 1 and row.get("method") == "enum":
                # **AND NEVER FOR AN ENUMERATION**, the second half of the clause below and
                # the one `adcp-client-python-69mi` is about.  Refused HERE as well as at the
                # key, because this is the line that wrote the type: a union of arms has
                # neither `for f in <name>` nor `<name>.MEMBER`, so standing it in for an
                # enumeration changes the KIND of the name and costs an importing module its
                # whole package.  Defence in depth and not a duplicate reading -- the key
                # decides a binding, this decides whether a STATEMENT may be written.
                refused[row["name"]] = (
                    "UNION-OF-BRANCHES-IS-NOT-AN-ENUMERATION: upstream published one "
                    f"enumeration and the subject is {len(paths)} of ours"
                )
                continue
            if decided is not None:
                # **THE ROW IS THE BINDING.**  For a module the resolution governs, the
                # target comes from `survey/identifier-resolution.tsv` and never from the
                # join -- and a candidate with NO row is a raise naming it, so a missing
                # row is a build failure rather than a silent rebinding (the measured
                # 2026-12-13 shape: 31 `AuthorizedAgents<N>` words left the surface with
                # nothing reporting it).
                answer = decided.get(row["name"])
                if answer is None:
                    raise ValueError(
                        f"REFUSED: {module} would bind {row['name']!r} and "
                        f"survey/identifier-resolution.tsv carries no "
                        f"({resolved_ns}, {row['name']}) row -- a writer handed no row "
                        "writes nothing. Run `python -m survey resolution --write` after "
                        "the joins, review the diff as verdict transitions, then re-run "
                        "this writer"
                    )
                if answer == (resolved_ns, row["name"]):
                    # The row says the module DECLARES the identifier itself, which is the
                    # union-alias shape: the arms are the join's, the declaration is here,
                    # and the object delivered is the one the row states -- this module's
                    # own binding.
                    if len(paths) == 1:
                        raise ValueError(
                            f"REFUSED: the resolution row for ({resolved_ns}, "
                            f"{row['name']}) says the module declares the identifier "
                            "itself and the join offers one import -- the table and the "
                            "join disagree about the identifier's shape; re-run "
                            "`python -m survey resolution --write`"
                        )
                    for i, (mod, word) in enumerate(paths):
                        statements.append(f"from {mod} import {word} as _arm{i}_{row['name']}")
                    arms = " | ".join(f"_arm{i}_{row['name']}" for i in range(len(paths)))
                    unions.append(f"{row['name']} = {arms}")
                else:
                    if len(paths) > 1:
                        raise ValueError(
                            f"REFUSED: the resolution row for ({resolved_ns}, "
                            f"{row['name']}) names one import and the join offers "
                            f"{len(paths)} arms -- the table and the join disagree about "
                            "the identifier's shape; re-run `python -m survey resolution "
                            "--write`"
                        )
                    mod, word = answer
                    if not target_resolves(f"{mod}.{word}"):
                        raise ValueError(
                            f"REFUSED: the resolution row for ({resolved_ns}, "
                            f"{row['name']}) names {mod}.{word} and this tree does not "
                            "bind it -- a row whose target its module does not bind is a "
                            "stale table; re-run `python -m survey resolution --write` "
                            "against the committed tree"
                        )
                    statements.append(f"from {mod} import {word} as {row['name']}")
            elif len(paths) == 1:
                mod, word = paths[0]
                statements.append(f"from {mod} import {word} as {row['name']}")
            else:
                # **A UNION ALIAS IS STILL A NAME.**  The arms are imported under private
                # words and joined, so nothing is declared and every arm is the object the
                # walk emitted -- `get_args` over the alias returns them by identity.  Only
                # where upstream published a UNION: see the `enum` arm above.
                for i, (mod, word) in enumerate(paths):
                    statements.append(f"from {mod} import {word} as _arm{i}_{row['name']}")
                arms = " | ".join(f"_arm{i}_{row['name']}" for i in range(len(paths)))
                unions.append(f"{row['name']} = {arms}")
            names.append(row["name"])
        if module == "adcp.types.base":
            # The module upstream published carries the three envelope words whether or not
            # the measured demand asks for them, and an adapter for a module owes the
            # module's own names.  `word-unique` is the key; `BASE_OWES` is the demand.
            for word in BASE_OWES:
                if word not in names:
                    statements.append(f"from adcp.types.envelopes import {word} as {word}")
                    names.append(word)
        if decided is not None:
            # **EVERY ROW RENDERS OR THE RUN STOPS, which is the other direction of the
            # invariant.**  A row the loop above never bound means a screen declined an
            # identifier the resolution decided -- the silent-drop shape, now a raise with
            # the identifiers named instead of a word absent from `__all__` with nothing
            # reporting it.
            unrendered = sorted(set(decided) - set(names))
            if unrendered:
                raise ValueError(
                    f"REFUSED: {len(unrendered)} resolution row(s) for {resolved_ns} were "
                    f"not rendered into {target.name} -- the join no longer binds them or "
                    f"a screen declined them, so the table and the join disagree: "
                    f"{unrendered[:10]}. Run `python -m survey resolution --write` after "
                    "the joins and review the diff as verdict transitions"
                )
        # **A MODULE WITH NO NAME TO SERVE IS NOT CREATED, and one that already exists is
        # still rewritten.**  Both halves measured.  A refusal-only module buys exactly one
        # thing -- the import that fails says WHY -- and `from <module> import X` fails
        # either way, so it moves no blocked file: of the 19 of upstream's files this run
        # unblocked, none was unblocked by one.  What it costs is a module of the surface
        # that exports nothing, which `tests_emit/test_the_surface_exports_something.py`
        # calls a defect in its first sentence and reddens on twice; creating four of them
        # turned 6 of its failures into 14.  So the predicate is "no bound name AND no file
        # there yet": nothing new is minted, and `registry`, `guards` and
        # `canonical_creative` -- already on the tree, already red there -- keep being
        # rewritten, because a path this writer owns going stale is `smzq` all over again.
        if not names and not target.exists():
            refused_paths[module] = (
                f"{target.name}: every one of its {len(refused)} rows is refused, and a "
                "module of the surface that exports nothing is a defect of its own"
            )
            continue
        # **AND A MODULE THE CONFINEMENT EMPTIED IS RETIRED, NOT REWRITTEN EMPTY** (u1vy).
        # The rule above leaves a file that exists in place, because a refusal-only module
        # still raises with a reason at each word it refuses.  A module the confinement
        # rule emptied is worse than that: its every word was a CROSS-DOMAIN second
        # spelling -- the one shape §1's carve-out excludes -- and a rewrite would leave a
        # module of the surface exporting nothing, which clause 1 of
        # `tests_emit/test_the_surface_exports_something.py` calls a defect.  So the file is
        # REMOVED, and only where it carries this writer's own MARKER (a path of ours to
        # retire); a hand-written file at that path was never this writer's to delete.  The
        # run reports it in ``retired_modules`` with the count of names it carried, and the
        # words themselves stay served at the reserved roots that bind them.
        if (
            not names
            and module not in COMPAT_ROOTS
            and target.exists()
            and MARKER in target.read_text()
        ):
            target.unlink()
            retired_modules[module] = len(confined_rows.get(module, {}))
            refused_paths[module] = (
                f"{target.name}: retired -- every one of its "
                f"{len(confined_rows.get(module, {}))} bindings was a cross-domain second "
                "spelling confined to the compat roots (u1vy)"
            )
            continue
        example = ""
        if names:
            first = sorted(names)[0]
            row = next(r for r in group if r["name"] == first)
            path = row["public"][0] or row["target"][0].rsplit(".", 1)
            example = EXAMPLE.format(module=module, word=first, target=path[0], inner=path[1])
        body = HEADER.format(
            title=f"Upstream's `{module}`, served from our surface.",
            module=module,
            version=version,
            example=example,
        )
        # **THE IMPORTS COME FIRST AND THE UNIONS AFTER**, which is not cosmetic: a union
        # alias names the arms it joins, so one `sorted()` over both kinds put
        # `GetProductsField = _arm0... | _arm1...` above the lines that bind the arms and the
        # module raised `NameError` at import.
        body += "\n" + "\n".join(sorted(set(statements))) + "\n"
        if unions:
            body += "\n" + "\n".join(sorted(set(unions))) + "\n"
        body += "\n__all__ = [\n" + "".join(f'    "{n}",\n' for n in sorted(names)) + "]\n"
        body += REFUSAL.format(
            module=module,
            refused="{\n"
            + "".join(f'    "{k}": "{v}",\n' for k, v in sorted(refused.items()))
            + "}",
            delegate=f'"{OUR_NAMESPACE}"' if module in delegating else "None",
        )
        target.write_text(body)
        written[module] = (len(names), len(refused))
    return written, refused_paths, dict(confined_rows), retired_modules


# ------------------------------------------------------- the transitions between two joins

#: Where :func:`transitions` writes.  Under ``test-results/`` and never ``/tmp``, for
#: ``CLAUDE.md``'s reason: "a figure with no artifact is not a measurement".
TRANSITIONS = Path("test-results/adapter-transitions")


#: Where :func:`upstream_delta` writes the two collections' populations.
UPSTREAM_DELTA = Path("test-results/upstream-delta")

#: Where :func:`union_rows` writes the second key's union and its subject conflicts.
SECOND_KEY = Path("test-results/second-key")

#: Where :func:`public_subjects` writes what each published word DENOTES.
PUBLIC_SUBJECTS = Path("test-results/public-subjects")

#: The modules whose ``__all__`` is the published surface.  ``adcp`` and ``adcp.types`` are
#: the two a consumer imports from without naming a domain, and they are the two the
#: regeneration gate in ``docs/adapter-surface-pipeline.md`` already asks about.
PUBLISHED_AT = ("adcp", "adcp.types")


def public_subjects(out: Path = PUBLIC_SUBJECTS, was: Path | None = None) -> dict:
    """**WHAT EACH PUBLISHED WORD DENOTES: its ``(document, pointer)`` and nothing else.**

    The regeneration gate this repository has is *"does any live ``__all__`` name a word
    that RAISES"*, and ``CLAUDE.md`` records why a count is not it.  **It is still not
    enough, and ``AgentDeployment`` is the measurement.**  At `a177b7bcc` the word was
    `DeploymentAgent`; after the 3.3 re-emission the ordinal key rebound it to
    `DeploymentPlatform`; `adcp.__all__` read 769 names and 0 raise on BOTH sides, because
    the word kept resolving -- to the other branch of its union.  *"A public word that
    changes meaning while staying importable is the worst available outcome"*, and no
    measurement in the repository could see it.

    So the subject is read where it is STATED: ``__adcp_schema__``, which every emitted
    class carries and which names the document and the JSON pointer the compiler built it
    from.  A word whose ``(document, pointer)`` moved denotes a different position of a
    different or the same document, which is the definition of a changed meaning -- and a
    word whose CLASS NAME moved while its pointer did not is a rename and no consumer's
    problem (``CLAUDE.md``'s mapping section).  That distinction is the whole reason the
    pointer is the key and the class name is not.

    Four kinds, so a reader can tell an absence from a non-class:

    ``subject``     the word resolves to something carrying ``__adcp_schema__``
    ``no-subject``  it resolves, and the object states no node -- an enum of ours, a
                    constrained scalar, a function, a value
    ``raises``      ``__all__`` advertises it and ``getattr`` refuses: the gate that exists
    ``moved``       only in the comparison, and only against ``was``
    """
    out.mkdir(parents=True, exist_ok=True)
    now: dict[str, dict[str, str]] = {}
    for where in PUBLISHED_AT:
        module = importlib.import_module(where)
        for word in getattr(module, "__all__", ()):
            try:
                held = getattr(module, word)
            except Exception as refused:  # noqa: BLE001 -- the verdict IS the exception
                now[f"{where}.{word}"] = {"kind": "raises", "why": type(refused).__name__}
                continue
            ref = getattr(held, "__adcp_schema__", None)
            if ref is None:
                now[f"{where}.{word}"] = {
                    "kind": "no-subject",
                    "spelled": getattr(held, "__name__", type(held).__name__),
                }
                continue
            now[f"{where}.{word}"] = {
                "kind": "subject",
                "document": ref.document,
                "pointer": ref.pointer,
                "spelled": getattr(held, "__name__", type(held).__name__),
            }
    raises = sorted(k for k, v in now.items() if v["kind"] == "raises")
    report: dict = {
        "published_at": list(PUBLISHED_AT),
        "words": len(now),
        "raises": raises,
        "by_kind": dict(collections.Counter(v["kind"] for v in now.values())),
    }
    if was is not None and was.exists():
        before = json.loads(was.read_text())["subjects"]
        moved, renamed, gone, arrived = [], [], [], []
        for key, then in before.items():
            held = now.get(key)
            if held is None:
                gone.append(key)
            elif (then.get("document"), then.get("pointer")) != (
                held.get("document"),
                held.get("pointer"),
            ):
                moved.append(
                    {
                        "word": key,
                        "was": f"{then.get('document')}{then.get('pointer') or ''}"
                        f" ({then.get('spelled') or then['kind']})",
                        "now": f"{held.get('document')}{held.get('pointer') or ''}"
                        f" ({held.get('spelled') or held['kind']})",
                    }
                )
            elif then.get("spelled") != held.get("spelled"):
                renamed.append(
                    {"word": key, "was": then.get("spelled"), "now": held.get("spelled")}
                )
        arrived = sorted(set(now) - set(before))
        report |= {
            "was": str(was),
            "subject_moved": moved,
            "renamed_same_node": renamed,
            "gone": gone,
            "arrived": arrived,
        }
    report["subjects"] = now
    (out / "subjects.json").write_text(json.dumps(report, indent=1, sort_keys=True))
    print(f"the published surface: {len(now)} words over {', '.join(PUBLISHED_AT)}")
    for kind, n in sorted(report["by_kind"].items()):
        print(f"      {kind:12s} {n}")
    if raises:
        print(f"  RAISES: {len(raises)} -- {', '.join(w.rpartition('.')[2] for w in raises[:8])}")
    if was is not None and was.exists():
        print(
            f"  against {was}: SUBJECT MOVED {len(report['subject_moved'])}, renamed at the "
            f"same node {len(report['renamed_same_node'])}, gone {len(report['gone'])}, "
            f"arrived {len(report['arrived'])}"
        )
        for one in report["subject_moved"][:20]:
            print(f"      {one['word']}: {one['was']} -> {one['now']}")
    print(f"  report -> {out / 'subjects.json'}")
    return report


#: One row of the table, read back.  Every cell is a string because the table is a string:
#: :func:`read_table`'s own rule is that nothing is parsed out of a cell.
Row = dict[str, str]


def read_table(path: Path) -> dict[tuple[str, str], Row]:
    """One table read back, keyed ``(module, name)``.

    The two comment lines are skipped and the third is the header, which is the format
    :func:`main` writes.  Nothing is parsed out of a cell: the verdict, the key and the
    target are compared as the strings the table holds, because a transition is a change in
    what the table SAYS and re-deriving a cell here would be a second answer to the question
    the join already answered.
    """
    rows: dict[tuple[str, str], Row] = {}
    header: list[str] | None = None
    for line in path.read_text().splitlines():
        if line.startswith("#"):
            continue
        cells = line.split("\t")
        if header is None:
            header = cells
            continue
        row = dict(zip(header, cells, strict=False))
        rows[(row.get("module", ""), row.get("name", ""))] = row
    return rows


def transitions(old: Path, new: Path, out: Path = TRANSITIONS) -> dict[str, object]:
    """**DIFF THE VERDICT TRANSITIONS AND NEVER THE TOTALS**, over two joins of this table.

    ``CLAUDE.md``'s own measurement is why this exists and why it is a flag on the join
    rather than a reading of its summary: a regeneration held ``BOUND`` at **8,203 before
    and 8,203 after** and shipped a public word that raised, because a count is a sum and
    one row left ``BOUND`` while another arrived.  Over the same run three totals moved by
    one and the pair that caused it was invisible in all three -- only the TRANSITION
    ``adcp.types.VerifyBrandClaimsResponse: BOUND-WITHOUT-A-KEY -> NO-DOCUMENT-NO-SUBJECT``
    named the row.

    So this reports, per ``(module, name)``:

    * the full verdict matrix, old verdict -> new verdict;
    * every row that NEWLY BINDS, with the key that bound it;
    * every row that STOPPED BINDING, with the key it used to bind by -- which is the
      column that says whether a bundle bump broke a KEY or dropped a SUBJECT;
    * every row that stayed ``BOUND`` and MOVED TARGET, which no verdict count can see;
    * the rows the demand gained and lost, because a row absent from one side is not a
      transition and counting it as one is how a shrinking table reads as a stable one.
    """
    was, now = read_table(old), read_table(new)
    absent: Row = {"verdict": "(not in the table)"}
    matrix: collections.Counter[tuple[str, str]] = collections.Counter()
    newly: list[dict[str, object]] = []
    stopped: list[dict[str, object]] = []
    moved: list[dict[str, object]] = []
    for key in sorted(was.keys() | now.keys()):
        before, after = was.get(key, absent), now.get(key, absent)
        va, vb = before["verdict"], after["verdict"]
        matrix[(va, vb)] += 1
        bound_a, bound_b = va.startswith("BOUND"), vb.startswith("BOUND")
        if not bound_a and bound_b:
            newly.append(
                {
                    "at": key,
                    "was": va,
                    "how": after.get("how", ""),
                    "target": after.get("target", ""),
                }
            )
        elif bound_a and not bound_b:
            stopped.append(
                {
                    "at": key,
                    "now": vb,
                    "bound_by": before.get("how", ""),
                    "lost_target": before.get("target", ""),
                    "document": before.get("document", ""),
                    #: Upstream's own KIND for the name, carried because "which key broke"
                    #: and "what kind of declaration broke" are different questions and a
                    #: relaxation proposed for one kind can only ever reach that kind.
                    "method": before.get("method", ""),
                }
            )
        elif bound_a and bound_b and before.get("target") != after.get("target"):
            moved.append(
                {
                    "at": key,
                    "from": before.get("target", ""),
                    "to": after.get("target", ""),
                    "was_how": before.get("how", ""),
                    "how": after.get("how", ""),
                }
            )
    rows = {"old": len(was), "new": len(now)}
    bound = {
        "old": sum(1 for r in was.values() if r["verdict"].startswith("BOUND")),
        "new": sum(1 for r in now.values() if r["verdict"].startswith("BOUND")),
    }
    stopped_by_key = dict(collections.Counter(str(r["bound_by"]) for r in stopped).most_common())
    newly_by_key = dict(collections.Counter(str(r["how"]) for r in newly).most_common())
    report: dict[str, object] = {
        "old": str(old),
        "new": str(new),
        "rows": rows,
        "bound": bound,
        "matrix": {f"{a} -> {b}": n for (a, b), n in matrix.most_common()},
        "newly_binding": newly,
        "stopped_binding": stopped,
        "moved_target": moved,
        "stopped_by_key": stopped_by_key,
        "stopped_by_key_and_method": dict(
            collections.Counter(
                f"{r['bound_by']} / {r['method']}" for r in stopped
            ).most_common()
        ),
        "newly_by_key": newly_by_key,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "transitions.json").write_text(json.dumps(report, indent=1))
    print(f"transitions {old} -> {new}")
    print(f"  rows {rows['old']} -> {rows['new']}")
    print(f"  BOUND* {bound['old']} -> {bound['new']}")
    print(
        f"  newly binding {len(newly)}; stopped binding {len(stopped)}; "
        f"moved target {len(moved)}"
    )
    for label, counts in (
        ("stopped, by the key it used", stopped_by_key),
        ("newly, by the key that bound it", newly_by_key),
    ):
        if counts:
            print(f"  {label}:")
            for how, n in counts.items():
                print(f"      {how or '(no key)':34} {n:5}")
    print("  the verdict matrix, every pair that MOVED:")
    for pair, n in matrix.most_common():
        if pair[0] != pair[1]:
            print(f"      {pair[0]:30} -> {pair[1]:30} {n:5}")
    print(f"  report -> {out / 'transitions.json'}")
    return report


# ------------------------------------------------------------------- the SECOND upstream key

#: **WHY THERE ARE TWO KEYS AND NOT ONE, and it is the owner's own answer** (2026-12-08, asked
#: which way to go: *"So that it is reachable from 9.x and from 10.x."*).
#:
#: Every generated compatibility artefact of this repository was collected against upstream
#: ``adcp`` 9.6.1 (``4ed0bce87``), and the machinery the repository now SHIPS is upstream
#: 10.2.1 (``5c78857d8``).  A word 10.2.1 uses and 9.6.1 never had was therefore never in the
#: collection's population, so nothing downstream could bind it -- not because a key failed
#: but because the ask was never made.  Measured on the integration branch: of the 912 reds
#: reading "cannot import name X from Y", **12 had a row in the 9.6.1 table at the module the
#: import names.**
#:
#: **AND 9.6.1 MUST KEEP BINDING, which is what makes this two collections joined rather than
#: a replacement.**  9.6.1 is the version installed consumers have, and ``CLAUDE.md``'s
#: mapping section is about never breaking a name that existed.  So a word is reachable if
#: EITHER upstream states it, and the two halves are kept as two TABLES:
#:
#:   * a table is the faithful record of ONE collection against ONE release, which is what
#:     :func:`transitions` needs -- a merged table changes its own population and every
#:     verdict transition then reads as a row that moved;
#:   * **the two keys do not need the same transport.**  Upstream 9.6.1 pins AdCP 3.2.7 and
#:     this tree emits 3.3.0, so every content key of the 9.6.1 join compares two emissions
#:     of two DIFFERENT documents and needs :meth:`Join.repin`'s hop through ``--ours-was``.
#:     Upstream 10.2.1 pins **3.3.0, the bundle we emit** (both trees' ``src/adcp/ADCP_VERSION``
#:     say so), so for the second key both sides already agree on the document and the hop has
#:     nothing to transport.  One merged dump would force one ladder on both.
#:
#: The union is **ADDITIVE OVER THE SHIPPED SURFACE** (:func:`union_rows`): the second table
#: adds pairs the primary's demand never held and fills primary rows that bind to nothing, and
#: it never moves a target the primary already binds.  Where both bind the same word to
#: DIFFERENT subjects, ``CLAUDE.md``'s four-shape table applies and picking a winner silently
#: is the failure it forbids -- so the status quo is kept, the row is recorded in
#: ``conflicts.json`` with both targets, and the decision is the owner's.
SECOND_KEY_RULE = "additive over the primary; a subject conflict keeps the primary and is reported"


def _from_table(row: Row) -> dict[str, object]:
    """One table row, in the shape the WRITER consumes.

    ``read_table``'s rule is that nothing is parsed out of a cell, which is right for a
    transition diff and wrong for the writer: :func:`write_modules` indexes ``public`` and
    ``target`` as LISTS (``zip(row["public"], row["target"])``), and on the string a table
    holds that zip walks characters.  Measured: with the cells left as strings the first
    unioned module came out holding ``from [ import '`` -- a file that does not parse.

    So exactly two cells are parsed, both written by ``str()`` over a list, and a cell that
    does not parse becomes the empty list rather than an exception: a malformed row must be
    refused by the writer's own predicates, not take the run.
    """
    out: dict[str, object] = dict(row)
    out["public"] = _public_pairs(row)
    raw: object = row.get("target")
    if isinstance(raw, str):
        try:
            parsed = ast.literal_eval(raw or "[]")
        except (ValueError, SyntaxError):
            parsed = []
        out["target"] = list(parsed) if isinstance(parsed, (list, tuple)) else [parsed]
    try:
        out["pairs"] = int(row.get("pairs") or 0)
    except ValueError:
        out["pairs"] = 0
    return out


def _bound_cell(row: dict[str, object]) -> bool:
    """Does this row BIND?  ``BOUND`` and ``BOUND-WITHOUT-A-KEY``, the writer's own pair.

    ``BOUND-WITHOUT-A-KEY`` is counted as binding because the writer writes its statement
    exactly as it writes ``BOUND``'s -- and it is never allowed to FILL a primary row here,
    for ``CLAUDE.md``'s reason: no key reaches the word, the layer binds it on its own output,
    and importing that circularity across a second collection would make a deferred failure
    deferred twice.  :func:`union_rows` tests for it by name.
    """
    return str(row.get("verdict", "")).startswith("BOUND")


def upstream_delta(dumps: list[Path], out: Path = UPSTREAM_DELTA) -> dict[str, object]:
    """**THE TWO COLLECTIONS' POPULATIONS, and which release states each word.**

    The question the second key exists to answer is "how many words does only 9.6.1 state,
    how many only 10.2.1, and how many both" -- and of the BOTH, how many mean the same
    subject.  This is the measurement before any join, so a row of the union can be read
    against the population it came from.

    The unit is the PAIR ``(module, name)``, because that is what the demand is keyed on and
    what a table row is; the bare WORD is counted beside it, because the flat facade resolves
    a word without a module and the two populations are not the same size.

    **THE SUBJECT IS DECIDED BY THE DECLARATION AND CORROBORATED BY THE SIGNATURE, never by
    the spelling** -- the same rule every key of this module follows.  For a pair both
    collections state:

    ``same-declaration``   the declaration keys the two dumps offer INTERSECT.  One subject,
                           one row serves both, and nothing is decided.
    ``moved-declaration``  the keys are disjoint and the SIGNATURES intersect: upstream moved
                           the declaration between releases and the structure is the same
                           subject.  Still one row.
    ``declaration-differs``  keys disjoint, signatures disjoint, and BOTH sides carry a
                           signature.
    ``undecidable``        keys disjoint and at least one side carries no signature at all
                           (upstream's ``method: none`` -- a module binding, not a type).
                           Structure cannot answer, so it is reported rather than resolved.

    **``declaration-differs`` IS A CANDIDATE AND NOT A VERDICT, which is why it is not called
    a conflict here.**  Measured 2026-12-08: 75 pairs reach it and 68 of those are upstream's
    own GENERATOR RENUMBERING -- ``AudioFormatGroupAsset`` denotes ``core.format.Assets33`` in
    9.6.1 and ``Assets34`` in 10.2.1, which ``CLAUDE.md``'s "codegen variant numbering is
    unstable" paragraph describes exactly: inserting one sibling shifts the whole window.  The
    word is the same subject and only upstream's ordinal moved.  Whether a word is a SUBJECT
    conflict is decided one layer down, by :func:`union_rows`, where both releases' tables
    have resolved their declaration to a class of OURS and the disagreement is about the
    target rather than about their own numbering.

    **AND TWO OF THE 75 ARE A SWAP, which is the row worth reading.**
    ``PrincipalReadFailedResult`` is ``get_principal_response.Result5`` in 9.6.1 and ``Result``
    in 10.2.1, while ``PrincipalUnconfiguredResult`` is ``Result`` in 9.6.1 and ``Result4`` in
    10.2.1 -- upstream's branch order itself moved, so a key that read the ordinal off one
    release and applied it to the other would bind each of the two to the other's subject.
    """
    blobs = []
    for path in dumps:
        blob = json.loads(path.read_text())
        assert blob.get("version") not in (None, "", "unknown"), (
            f"{path} records no version, and every figure below is a claim about one"
        )
        blobs.append((blob["version"], str(path), blob))
    assert len({v for v, _, _ in blobs}) == len(blobs), (
        "two collections claiming the same version is the MISLABEL "
        "structural_signature.dump's --version exists to stop: "
        f"{[v for v, _, _ in blobs]}"
    )

    def index(
        blob: dict[str, typing.Any],
    ) -> tuple[dict[tuple[str, str], set[str]], dict[str, set[str]]]:
        pairs: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
        sigs: dict[str, set[str]] = collections.defaultdict(set)
        for key, row in blob["declarations"].items():
            for mod in row["modules"]:
                for word in row["names"]:
                    pairs[(mod, word)].add(key)
            if row["sig"]:
                sigs[key].add(row["sig"])
        return pairs, sigs

    (va, _, ba), (vb, _, bb) = blobs[0], blobs[1]
    pa, sa = index(ba)
    pb, sb = index(bb)
    both = pa.keys() & pb.keys()
    #: Counted for every pair, LISTED only where the declaration disagrees: the
    #: ``same-declaration`` arm is most of the population and a row of it says nothing a
    #: reader has to read.
    counted: collections.Counter[str] = collections.Counter()
    kinds: dict[str, list[dict[str, object]]] = collections.defaultdict(list)
    for pair in sorted(both):
        ka, kb = pa[pair], pb[pair]
        if ka & kb:
            kind = "same-declaration"
        else:
            siga = {s for k in ka for s in sa.get(k, ())}
            sigb = {s for k in kb for s in sb.get(k, ())}
            if siga & sigb:
                kind = "moved-declaration"
            elif siga and sigb:
                kind = "declaration-differs"
            else:
                kind = "undecidable"
        counted[kind] += 1
        if kind != "same-declaration":
            kinds[kind].append({"at": list(pair), va: sorted(ka), vb: sorted(kb)})
    counts = dict(sorted(counted.items()))
    sizes = {va: len(pa), vb: len(pb)}
    report: dict[str, object] = {
        "collections": {
            v: {"dump": p, "declarations": len(b["declarations"]), "pairs": sizes[v]}
            for v, p, b in blobs
        },
        "pairs": {
            f"only {va}": len(pa.keys() - pb.keys()),
            f"only {vb}": len(pb.keys() - pa.keys()),
            "both": len(both),
        },
        "words": {
            f"only {va}": len({w for _, w in pa} - {w for _, w in pb}),
            f"only {vb}": len({w for _, w in pb} - {w for _, w in pa}),
            "both": len({w for _, w in pa} & {w for _, w in pb}),
        },
        "of the pairs both state": counts,
        f"only {vb}, a sample": [list(p) for p in sorted(pb.keys() - pa.keys())[:40]],
        f"only {va}, a sample": [list(p) for p in sorted(pa.keys() - pb.keys())[:40]],
        "declaration_differs": kinds.get("declaration-differs", []),
        "moved_declarations": kinds.get("moved-declaration", [])[:200],
        "undecidable": kinds.get("undecidable", [])[:200],
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "delta.json").write_text(json.dumps(report, indent=1))
    print(f"the two collections, {va} and {vb}:")
    for v, p, b in blobs:
        print(f"  {v:10} {len(b['declarations']):7} declarations  {p}")
    for label, block in (("pairs (module, name)", "pairs"), ("bare words", "words")):
        print(f"  {label}:")
        counted_block = typing.cast("dict[str, int]", report[block])
        for k, n in counted_block.items():
            print(f"      {k:22} {n:7}")
    print("  of the pairs BOTH state, by what the declaration says:")
    for k, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"      {k:22} {n:7}")
    print(f"  report -> {out / 'delta.json'}")
    return report


def union_rows(
    rows: list[dict[str, object]], tables: list[Path], out: Path = SECOND_KEY
) -> tuple[list[dict[str, object]], dict[str, object]]:
    """**THE SECOND KEY'S UNION: a word is reachable if EITHER upstream states it.**

    ``rows`` is the PRIMARY join's -- the collection whose bindings already ship -- and each
    of ``tables`` is another upstream's table, read back as it was written.  The union is
    additive and the three cases are the only three:

    ``added``   the pair is not in the primary's demand at all, because the primary's
                collection never stated it.  This is the whole population the first key could
                not see, and it is the reason the second key exists.
    ``filled``  the primary has the pair and binds it to nothing, and the other collection
                binds it.  A gap closed by evidence the primary did not hold.
    ``kept``    the primary binds it.  The other table changes nothing, whatever it says.

    And one case that is not a case: both bind the word to DIFFERENT targets.  That is a
    SUBJECT CONFLICT, ``CLAUDE.md``'s four-shape table applies, and *"uniqueness of a WORD is
    not identity of a SUBJECT"* (the owner on ``Account``, 2026-12-08).  Resolving it by
    precedence is what this function must not do, so the primary -- the status quo, the
    binding a consumer has today -- is kept unchanged and the row is written out with both
    targets for the owner to rule on.  Nothing is picked and nothing moves.

    ``BOUND-WITHOUT-A-KEY`` never FILLS.  No key reaches such a word; the thing binding it is
    the artifact this join generates, which ``CLAUDE.md`` records as a deferred failure -- and
    importing it across a second collection would defer it twice.
    """
    index = {(r["module"], r["name"]): r for r in rows}
    added: list[dict[str, object]] = []
    filled: list[dict[str, object]] = []
    keyed: list[dict[str, object]] = []
    conflicts: list[dict[str, object]] = []
    per_table: dict[str, dict[str, int]] = {}
    for path in tables:
        read = read_table(path)
        stats: collections.Counter[str] = collections.Counter()
        for key, raw in sorted(read.items()):
            other = _from_table(raw)
            mine = index.get(key)
            if mine is None:
                other["second_key"] = f"added from {path.name}"
                index[key] = other
                stats["added"] += 1
                if _bound_cell(other):
                    added.append(
                        {"at": list(key), "verdict": other["verdict"], "target": other["target"]}
                    )
                continue
            if not _bound_cell(other):
                stats["other does not bind"] += 1
                continue
            if not _bound_cell(mine):
                if other["verdict"] == "BOUND-WITHOUT-A-KEY":
                    stats["refused: the other table binds it on its own output"] += 1
                    continue
                filled.append(
                    {
                        "at": list(key),
                        "was": mine["verdict"],
                        "now": other["verdict"],
                        "how": other.get("how", ""),
                        "target": other["target"],
                    }
                )
                other["second_key"] = f"filled from {path.name}"
                index[key] = other
                stats["filled"] += 1
                continue
            if [*typing.cast("list[str]", mine.get("target") or [])] != [
                *typing.cast("list[str]", other.get("target") or [])
            ]:
                conflicts.append(
                    {
                        "at": list(key),
                        "primary": {
                            "target": mine["target"],
                            "how": mine.get("how", ""),
                            "document": mine.get("document", ""),
                        },
                        str(path.name): {
                            "target": other["target"],
                            "how": other.get("how", ""),
                            "document": other.get("document", ""),
                        },
                    }
                )
                stats["SUBJECT CONFLICT, primary kept"] += 1
                continue
            # **A CIRCULAR VERDICT THE OTHER COLLECTION HAS A KEY FOR, and the targets are
            # the SAME word.**  ``BOUND-WITHOUT-A-KEY`` means no key reaches the name and the
            # thing binding it is the artifact this join generates, which ``CLAUDE.md``
            # records as a deferred failure: *"a circular verdict is a deferred failure, and
            # the repair is evidence that outlives the layer"*.  Where the second collection
            # reaches the same class by a real key, that evidence exists -- so the row is
            # upgraded and the statement the writer emits does not move a byte, because the
            # two verdicts write the same ``from ... import ... as ...`` line.
            #
            # **ONLY WHERE THE TARGET IS UNCHANGED**, which the branch above has already
            # established.  An upgrade that also moved the target would be resolving a
            # conflict by precedence under another name, and that is the one thing this
            # function must not do.
            if mine["verdict"] == "BOUND-WITHOUT-A-KEY" and other["verdict"] == "BOUND":
                keyed.append(
                    {"at": list(key), "how": other.get("how", ""), "target": other["target"]}
                )
                other["second_key"] = f"keyed from {path.name}"
                index[key] = other
                stats["a circular verdict given a key, same target"] += 1
                continue
            stats["kept, the two agree"] += 1
        per_table[str(path)] = dict(stats)
    united = sorted(index.values(), key=lambda r: (r["module"], r["name"]))
    report: dict[str, object] = {
        "rule": SECOND_KEY_RULE,
        "primary_rows": len(rows),
        "union_rows": len(united),
        "per_table": per_table,
        "added": added,
        "filled": filled,
        "given_a_key": keyed,
        "subject_conflicts": conflicts,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "union.json").write_text(json.dumps(report, indent=1))
    print(f"  the second key: {len(rows)} primary rows -> {len(united)} after the union")
    for shown, stats_ in per_table.items():
        print(f"      {shown}")
        for k, n in sorted(stats_.items(), key=lambda kv: -kv[1]):
            print(f"          {k:52} {n:6}")
    print(
        f"      BOUND* after the union {sum(1 for r in united if _bound_cell(r)):6}  "
        f"(newly reachable: {len(added)} added + {len(filled)} filled; "
        f"{len(keyed)} circular verdicts given a key)"
    )
    print(f"      SUBJECT CONFLICTS, reported and NOT resolved: {len(conflicts)}")
    for c in conflicts[:10]:
        at = typing.cast("list[str]", c["at"])
        print(f"          {at[0]}.{at[1]}")
    print(f"  report -> {out / 'union.json'}")
    return united, report


# --------------------------------------------------------------------------- main


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--dump-ours", type=Path, metavar="PATH")
    #: **THE TRANSITIONS BETWEEN TWO JOINS, which is the reading a count cannot give**
    #: (:func:`transitions`).  Two tables in, one artifact out; no dump and no bundle, so a
    #: reader can diff the committed table against a fresh one without re-running phase 1.
    parser.add_argument(
        "--transitions",
        type=Path,
        nargs=2,
        metavar=("OLD.tsv", "NEW.tsv"),
        help="diff two joins of this table by verdict TRANSITION rather than by total",
    )
    parser.add_argument(
        "--transitions-out", type=Path, default=TRANSITIONS, metavar="DIR"
    )
    #: **THE TWO COLLECTIONS' POPULATIONS, before any join** (:func:`upstream_delta`).  Two
    #: ``structural_signature --dump`` artifacts in, one artifact out; no bundle and no
    #: emission, because "which release states this word" is a fact about the two upstreams
    #: and about nothing of ours.
    parser.add_argument(
        "--upstream-delta",
        type=Path,
        nargs=2,
        metavar=("A.sig.json", "B.sig.json"),
        help="which words each upstream collection states, and of the shared ones which "
        "name the same subject",
    )
    parser.add_argument("--delta-out", type=Path, default=UPSTREAM_DELTA, metavar="DIR")
    #: **THE SECOND KEY** (:data:`SECOND_KEY_RULE`, :func:`union_rows`).  Another upstream's
    #: table, unioned into what the WRITER sees and never into ``--table``: the table this run
    #: writes stays the faithful record of THIS collection, which is what
    #: :func:`transitions` has to be able to diff.
    parser.add_argument(
        "--union-table",
        type=Path,
        nargs="*",
        default=[],
        metavar="TSV",
        help="another upstream's table, unioned into the writer's rows -- additive, and a "
        "subject conflict is reported rather than resolved",
    )
    parser.add_argument("--union-out", type=Path, default=SECOND_KEY, metavar="DIR")
    #: **THE UNION, READ BACK OFF THE COMMITTED TABLES AND WITH NO JOIN AT ALL** -- the same
    #: shape ``--transitions`` has, and for the same reason: two tables are inputs a reader
    #: can check, and re-running the join to find out what the union says would consult the
    #: LIVE TREE, which by then carries the previous run's own output.  Measured: re-joining
    #: 9.6.1 after its own write turned 7 ``DOCUMENT-NO-WORD-NO-IDENTITY`` rows into
    #: ``BOUND-WITHOUT-A-KEY`` and moved 3 targets, over byte-identical dumps -- the
    #: circularity ``CLAUDE.md`` records, seen from the other side.
    parser.add_argument(
        "--union-only",
        type=Path,
        metavar="PRIMARY.tsv",
        help="union --union-table into THIS table and report, reading tables only",
    )
    #: **WHAT EACH PUBLISHED WORD DENOTES** (:func:`public_subjects`).  No dump, no bundle and
    #: no join: it reads the LIVE tree's two ``__all__``s, which is the only place the
    #: question "did this word's subject move" can be asked.  ``--subjects-was`` is a prior
    #: run's artifact and is what turns the reading into the gate.
    parser.add_argument(
        "--public-subjects",
        action="store_true",
        help="read what every published word DENOTES -- its (document, pointer)",
    )
    parser.add_argument(
        "--subjects-out", type=Path, default=PUBLIC_SUBJECTS, metavar="DIR"
    )
    parser.add_argument("--subjects-was", type=Path, metavar="PATH")
    parser.add_argument("--src", type=Path, default=HERE.parent / "src")
    parser.add_argument("--census", action="store_true")
    parser.add_argument("--census-json", type=Path, metavar="PATH")
    parser.add_argument("--ours", type=Path, metavar="PATH")
    parser.add_argument("--upstream", type=Path, metavar="PATH")
    parser.add_argument("--table", type=Path, metavar="PATH")
    parser.add_argument("--report", type=Path, metavar="PATH")
    parser.add_argument("--write", type=Path, metavar="DIR")
    parser.add_argument(
        "--write-codemod",
        type=Path,
        nargs="?",
        const=CODEMOD,
        metavar="PATH",
        help="also write the v3->v4 codemod maps from the same rows",
    )
    #: **THE BUNDLE A RUN READS**, which is the published one with the build's patch sets
    #: applied (`codegen.patch.for_build`) -- the same derivation `./check` and
    #: `tests_emit/fresh.py` take, so the pointers the keys below read off a document are the
    #: pointers the emitter wrote into `__adcp_schema__`.  Named rather than assumed: the
    #: unpatched bundle is a different document set and would state different references.
    #:
    #: **AND IT IS THE BUNDLE THIS TREE EMITS, NOT THE ONE UPSTREAM COMPILED, which is the
    #: distinction the 3.2 -> 3.3 bump made load-bearing.**  The pointer pools, the ordinal
    #: families and the scalar catalogue are all read off this bundle and compared against
    #: ``__adcp_schema__``, which the emitter wrote from the bundle IT read -- so a default
    #: that lagged the emission walked the wrong documents.  Measured over the 3.3 emission:
    #: ``--bundle schemas/cache/3.2`` against ``schemas/cache/3.3`` is 46 ``document+consts``
    #: rows that do not bind and 2 ``document+pointer-constraint`` rows that bind to a
    #: position the document no longer states.  Upstream's own bundle is ``--bundle-was``.
    parser.add_argument("--bundle", type=Path, default=HERE.parent / "schemas/cache/3.3")
    #: **OUR EMISSION OF THE BUNDLE UPSTREAM COMPILED, and the bundle it read** -- the two
    #: halves of :meth:`Join.repin`'s first hop.  Optional: with neither, every key behaves
    #: exactly as it did and a row the bump broke stays broken, which is how the key's own
    #: yield is measured.  The dump is a ``--dump-ours`` taken over the tree at the commit
    #: where it last compiled ``--bundle-was``::
    #:
    #:     S=$(mktemp -d); git archive <that commit> src/adcp | tar -x -C "$S"
    #:     PYTHONPATH="$S/src:." python survey/adapter_surface.py \
    #:         --dump-ours test-results/join/our-was.json
    parser.add_argument("--ours-was", type=Path, metavar="PATH")
    parser.add_argument("--bundle-was", type=Path, default=HERE.parent / "schemas/cache/3.2")
    # **THE SUBSET OF `patch.BUILD` THE PRIOR BUNDLE TAKES, and it is not optional any more.**
    # A REPLACEMENT entry is a whole file computed from ONE published text, so
    # `patch._authored_against` refuses it against any other -- which makes the full `BUILD`
    # inapplicable to a second bundle BY CONSTRUCTION.  Hop 1 of the two-hop transport emits
    # bundle 3.2 to compare upstream 9.6.1's declarations against our emission of the bundle
    # upstream compiled, so it is exactly such a second bundle: five of the nine sets only ADD
    # or EXTRACT and are portable, the four that REPLACE are not.  `codegen/__main__.py` takes
    # the same flag for the same reason, and the two must be given the same subset or the
    # pointer keys this join reads come from a bundle the dump was not emitted from.
    parser.add_argument(
        "--patch-sets-was",
        nargs="*",
        default=None,
        metavar="SET",
        help="the patch sets the --bundle-was derivation takes, defaulting to every set of "
        "patch.BUILD; pass the non-replacing subset, matching the --patch-sets the prior "
        "tree was emitted with",
    )
    #: **UPSTREAM'S SUITE IS PART OF THE CORPUS** (:func:`corpus`), and it is named rather
    #: than assumed: on this branch `tests/` is upstream's own suite byte for byte and
    #: `tests_emit/` is ours, so the directory that holds the DEMAND is upstream's.
    parser.add_argument("--suite", type=Path, default=HERE.parent / "tests")
    #: The oracle for a name upstream BINDS rather than declares, read off their own source
    #: at the commit the machinery classification pins.  `--no-upstream-source` runs the
    #: thirteen dump-keys alone, which is how the key's own yield is measured.
    parser.add_argument("--no-upstream-source", action="store_true")
    args = parser.parse_args()

    if args.public_subjects:
        public_subjects(args.subjects_out, args.subjects_was)
        return
    if args.transitions:
        transitions(args.transitions[0], args.transitions[1], args.transitions_out)
        return
    if args.upstream_delta:
        upstream_delta(list(args.upstream_delta), args.delta_out)
        return
    if args.union_only:
        if not args.union_table:
            parser.error("--union-only needs at least one --union-table")
        primary = [_from_table(r) for r in read_table(args.union_only).values()]
        union_rows(primary, list(args.union_table), args.union_out)
        return
    if args.dump_ours:
        dump_ours(args.dump_ours)
        return
    if args.census or args.census_json:
        c = census(args.src, args.suite)
        print_census(c)
        if args.census_json:
            args.census_json.write_text(json.dumps(c, indent=0))
        if not args.ours:
            return
    if not (args.ours and args.upstream):
        parser.error("the join needs --ours and --upstream")

    from codegen import patch

    c = census(args.src, args.suite)
    oracle = None if args.no_upstream_source else ua.Oracle.at()
    if oracle is not None:
        print(
            f"upstream's own source at {oracle.rev}: {len(oracle.bindings)} module-scope bindings"
        )
    theirs = json.loads(args.upstream.read_text())
    #: **THE PRIOR LADDER, built from the same upstream dump and the same oracle**, so the
    #: only thing that differs between the two joins is which emission of which bundle our
    #: side is -- which is exactly the variable :meth:`Join.repin` is about.
    prior = None
    if args.ours_was:
        prior = Join(
            json.loads(args.ours_was.read_text()),
            theirs,
            patch.for_build(
                args.bundle_was,
                patch.BUILD if args.patch_sets_was is None else tuple(args.patch_sets_was),
            ),
            oracle,
            is_prior=True,
        )
        print(
            f"the prior ladder: {len(prior.ours['declarations'])} declarations of ours over "
            f"{args.bundle_was}, for the node re-pin"
        )
    join = Join(
        json.loads(args.ours.read_text()),
        theirs,
        patch.for_build(args.bundle),
        oracle,
        prior=prior,
    )
    owed = demand(c)
    # **A WORD UPSTREAM DECLARES IS OWED WHETHER A CONSUMER IMPORTS IT OR NOT.**
    #
    # `demand` is a census of what the scanned files IMPORT, so a public word nobody has
    # imported yet gets no row -- and a mapping table with no row for a name upstream
    # publishes cannot answer the only question asked of it. Measured: upstream's
    # `GovernanceAgent as CoreGovernanceAgent` is collected (the dump's row for
    # `...core.account.GovernanceAgent` carries names `['CoreGovernanceAgent',
    # 'GovernanceAgent']` and names `adcp.types.aliases` among its modules), and the table
    # had no `CoreGovernanceAgent` row because the join spent the row's SECOND word. Same
    # for `BuildCreativeResponse3`.
    #
    # So the demand is unioned with every (module, word) the upstream dump declares
    # publicly. A word with no importing file carries no `files`, which is the honest
    # record: owed because upstream publishes it, not because anything has asked.
    for key, declared in join.theirs["declarations"].items():
        if not declared.get("deliberate"):
            continue
        for mod in declared["modules"]:
            for word in declared["names"]:
                owed.setdefault((mod, word), [])
    # **THE CLUSTER STEMS DECIDED BY THE CORRELATION TABLE ARE OWED AT THE FLAT ROOT**
    # (the owner's ruling, board thread 221: option A, compat-root rows, additive --
    # :func:`stems_owed_flat`'s own docstring is the ruling's record).  The pairs are owed
    # BEFORE the rows loop so the join resolves them like any other ask: `Join.asserted`
    # binds the word to the subject the decision names, the flat root is a compat root the
    # confinement never refuses, and the writer places the row at `_adapter.py` with no
    # new rule of its own -- the same statement `AuthorizedAgents` has carried on trunk.
    stems = stems_owed_flat(owed, join, args.src / "adcp" / "types")
    for word in stems:
        owed.setdefault(("adcp.types", word), [])
    rows = []
    for (mod, name), files in sorted(owed.items()):
        row = join.resolve(mod, name)
        row["files"] = sorted(set(files))
        row["pairs"] = len(files)
        rows.append(row)

    # **A MODULE OF THEIRS NO DOCUMENT OF THE BUNDLE STATES IS REFUSED WHOLE**, and the test
    # is the rows themselves: not one of its names reaches a document ours compiles, and not
    # one has an identity of ours agreeing.  `adcp.types.registry` is generated from
    # `schemas/registry-openapi.yaml` and `adcp.types.core` is hand-written machinery -- so a
    # word key firing on one of their names (`ValidationResult`, which our `property` domain
    # also happens to declare) would be the "identity equal under a word the bundle does not
    # give" that reading 10 refuses.  Decided per MODULE because the subject is the module's:
    # a wholly undocumented module's agreements are coincidences of vocabulary.
    per_module: dict[str, list[dict]] = collections.defaultdict(list)
    for row in rows:
        per_module[row["module"]].append(row)
    for module, group in per_module.items():
        if module == "adcp.types":
            continue
        if any(r.get("document") or r.get("identity") in ("agrees", "same object") for r in group):
            continue
        for row in group:
            if row["verdict"] == "BOUND":
                row.update(
                    verdict="MODULE-HAS-NO-BUNDLE-SUBJECT",
                    refused_binding={"how": row.pop("how"), "target": row.pop("target")},
                )

    print(
        f"upstream adcp {join.version}; demand {len(rows)} names over "
        f"{sum(r['pairs'] for r in rows)} pairs"
    )
    for verdict, n in collections.Counter(r["verdict"] for r in rows).most_common():
        print(
            f"  {verdict:30} {n:5} names  "
            f"{sum(r['pairs'] for r in rows if r['verdict'] == verdict):5} pairs"
        )
    print("  BOUND by key:")
    for how, n in collections.Counter(r.get("how") for r in rows if "how" in r).most_common():
        print(f"      {how:24} {n:5}")
    print("  identity, as corroboration and never as the proposal:")
    for i, n in collections.Counter(
        r.get("identity") for r in rows if r["verdict"] == "BOUND"
    ).most_common():
        print(f"      {i:24} {n:5}")
    if stems:
        #: **THE MINT IS REPORTED, because a surface that grew quietly is the failure the
        #: ``BOUND``-count gate exists to prevent.**  Each word names the ruling that owes
        #: it, and the count is the one a re-run must reproduce.
        print(
            f"  cluster stems owed at the flat root (option A): {len(stems)} words, "
            "served nowhere else this run"
        )
        print(f"      e.g. {', '.join(stems[:3])}")
    #: **THE NODE RE-PIN, REPORTED AS ITSELF** -- what it bound, by the prior key, and what
    #: it declined and why.  A key whose yield is invisible in the summary is a key nobody
    #: can gate, which is the whole lesson of the 8,203-before-8,203-after regeneration.
    if prior is not None:
        #: ``in`` and not ``startswith``: :meth:`Join.stated` re-enters :meth:`Join.resolve`
        #: and prefixes what it gets (``upstream-source -> repin(document+identity)``), so a
        #: prefix test under-counts this key by exactly the rows upstream's own source found.
        repinned = [r for r in rows if "repin(" in str(r.get("how", ""))]
        declined = [r for r in rows if r.get("repin_refused")]
        print(
            f"  the node re-pin bound {len(repinned)} names and declined {len(declined)}, "
            f"over our emission of {args.bundle_was}"
        )
        for how, n in collections.Counter(r["how"] for r in repinned).most_common():
            print(f"      {how:34} {n:5}")
        for why, n in collections.Counter(
            r.get("repin_refused_kind", "") for r in declined
        ).most_common():
            print(f"      DECLINED {n:5}  {why}")
    private = [r for r in rows if r["verdict"] == "BOUND" and None in (r.get("public") or [1])]
    print(f"  bound to a class our surface DECLARES but does not EXPORT: {len(private)}")
    stated = [r for r in rows if r.get("stated_by")]
    print(
        f"  upstream's own source was read for: {len(stated)} names  "
        f"({sum(1 for r in stated if r['verdict'] == 'BOUND')} bound, "
        f"{sum(1 for r in stated if r.get('stated_refused'))} refused with a reason)"
    )
    for why, n in collections.Counter(
        (r.get("stated_refused") or "").split(":")[0] for r in stated if r.get("stated_refused")
    ).most_common(8):
        print(f"      {n:5}  {why[:92]}")

    if args.table:
        #: `method` is upstream's own KIND for the name -- `model`, `enum`, `adapter`,
        #: `none` -- read off their dump and recorded because `adcp-client-python-69mi` is a
        #: defect of KIND and not of name: a union of arms over the right values is still
        #: the wrong thing where upstream published an enumeration, and a table with no
        #: `method` column cannot be asked whether that happened.
        cols = (
            "module",
            "name",
            "verdict",
            "how",
            "identity",
            "method",
            "document",
            "word",
            "their_declaring",
            "target",
            "public",
            "pairs",
            "note",
            #: **WHICH DECLARATION THE PAIR DENOTES, where the dump offered several**
            #: (:meth:`Join.denoted`).  Reported as its own column because the subject a
            #: key was asked about is prior to the key: a row bound by `document+word`
            #: off the wrong one of two candidates reads identically to a right one, and
            #: `adcp-client-python-sj14` is that row.
            "pair_ambiguous",
            "flattened_enum",
            "stated_by",
            "stated_terminal",
            "stated_refused",
            #: **WHY THE NODE RE-PIN DECLINED**, in :meth:`Join.repin`'s own words.  Its own
            #: column for the reason ``repin_applied_decisions`` gives: the three answers
            #: that are not a re-pin are each a different question for a different owner --
            #: a position no longer declared is the owner's call, a position declaring
            #: several is ``MAP IT ONE TO MANY`` -- and a row that folded them into the
            #: verdict could not be asked which.
            "repin_refused",
        )
        with args.table.open("w") as fh:
            fh.write(f"# survey/adapter_surface.py over upstream adcp {join.version}\n")
            # **THE RECORDED ASK, LANDED: one header line that records the join's head**
            # (test_the_adapter_table_is_not_stale's own docstring names it: "the stronger
            # fix is one header line in survey/adapter_surface.py").  A re-join that binds
            # identically still moves this line, so a regeneration always leaves a commit
            # the staleness gate can read -- a byte-identical join is no longer invisible.
            head = subprocess.run(
                ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False
            ).stdout.strip()
            fh.write(f"# joined at {head or 'uncommitted'}\n")
            fh.write("\t".join(cols) + "\n")
            for row in rows:
                fh.write("\t".join(str(row.get(c, "")).replace("\t", " ") for c in cols) + "\n")
        print(f"  table -> {args.table}")
    if args.report:
        args.report.write_text(json.dumps({"version": join.version, "rows": rows}, indent=1))
    #: **THE SECOND KEY IS APPLIED AFTER ``--table`` AND BEFORE ``--write``**, which is the
    #: whole of its placement: the table is the record of THIS collection and the surface is
    #: the union of both.  Swap the order and the committed table stops being diffable
    #: against its own history, which is the one thing :func:`transitions` needs of it.
    written_rows, served_versions = rows, [join.version]
    if args.union_table:
        written_rows, _union = union_rows(rows, list(args.union_table), args.union_out)
        served_versions += [p.stem.rpartition("-")[2] or p.stem for p in args.union_table]
    if args.write:
        delegating = namespaces(oracle)
        print(f"  modules upstream publishes as a NAMESPACE, measured: {sorted(delegating)}")
        written, refused_paths, confined, retired = write_modules(
            written_rows, args.write, " + ".join(served_versions), delegating=delegating
        )
        for module, n in sorted(written.items()):
            print(f"  wrote {module:34} {n[0]:5} names, {n[1]:4} refused")
        for module, why in sorted(refused_paths.items()):
            print(f"  NOT WRITTEN {module:28} {why}")
        #: **THE CONFINEMENT REPORT, printed because a surface that shrank quietly is the
        #: failure the ``BOUND``-count gate exists to prevent** (u1vy).  Each line names the
        #: module a second spelling left and where the word is still served.
        for module, words in sorted(confined.items()):
            print(
                f"  CONFINED {module:31} {len(words):5} cross-domain words, "
                "served at the compat roots:"
            )
            for word, still in sorted(words.items())[:3]:
                print(f"      {word} -> {still}")
            if len(words) > 3:
                print(f"      ... and {len(words) - 3} more")
        for module, n in sorted(retired.items()):
            print(f"  RETIRED {module:32} {n:5} cross-domain bindings were its whole content")
    if getattr(args, "write_codemod", None):
        # The codemod rewrites a CONSUMER'S import, so it owes every name either upstream
        # published -- the same union the surface serves and not the primary's half of it.
        symbols, keyed, unrewritable = write_codemod(written_rows, args.write_codemod)
        print(f"  codemod {args.write_codemod}")
        print(f"    rows it CAN rewrite, keyed (stem, symbol)  {keyed}")
        print(f"    of those, unambiguous by bare symbol       {symbols}")
        print(f"    names it CANNOT rewrite -- by hand         {unrewritable}")


if __name__ == "__main__":
    main()
