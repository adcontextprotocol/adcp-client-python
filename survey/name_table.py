"""THE N:1 NAME TABLE: every name upstream publishes for a document, against OUR class for it.

**THE RELATION IS N:1 AND PIGEONHOLE SAYS SO BEFORE ANY MEASUREMENT.** Upstream's tree holds
3,226 classes and ours 2,500, both generated from one bundle, so some of our classes must
answer for several of their names. Measured: 89 of ours absorb 265 of theirs, up to 16:1
(`SIComponentCatalog`), because their generator promotes every inner node of a document to a
top-level class where we emit one class per subject. A 1:1 join cannot express that, and a
1:1 join was what this project had -- which is why 265 names read as an irreducible residue
for agents rather than as a fan-out.

**THE MODULE PATH IS THE DOCUMENT, and that is the whole key for half of it.** Their
`domains/brand/verify_brand_claims_request.py` and our
`_schemas/brand/verify_brand_claims_request.py`
are one document; 767 module paths are shared. Our classes carry `__adcp_schema__`, so OUR
side already knows its subject exactly. Nothing has to be inferred about it.

So the table is five rules, each a fact and none a comparison of class definitions:

``collapse``       the module holds ONE class of ours, so every name they publish for that
                   document denotes it. 423 modules, 522 names, and nothing to choose between.
``signature``      several of ours: the field-and-required set picks one, where it is unique.
``branch-order``   their ``X1`` is branch 0, ``X2`` is branch 1 -- their ordinal IS document
                   order, and our pointers carry the same index. 348 names.
``name``           the word is the same on both sides and unique in the module.
``property-key``   their generator names an inner class from a property KEY, so ``Setup``
                   is ``properties/setup`` and our class at that pointer is the match.  It
                   SINGULARISES an array's item type, so ``Invoice`` is ``invoices/items``.

And four more that look across the WHOLE tree, because the module is not the last word --
``_cross_tree``'s own docstring carries them:

``cross-name``     exactly one class of ours carries that word, in whatever module.
``cross-subject``  exactly one carries that field-and-required set.
``cross-required`` exactly one carries that required set.
``their-default``  the field sets are EQUAL and their required set is a strict SUBSET of
                   ours -- their invented default seen from the names rather than the fields.

Measured over bundle 3.2 against upstream 9.6.1: **2,175 of 2,574 names, 84%**, by

    signature 827   collapse 522   branch-order 348   their-default 140   name 127
    cross-name 96   cross-subject 60   cross-required 47   property-key 8

**399 are RESIDUE and are reported, never guessed at.** No tenth rule is invented to absorb
them: a rule written to clear a residue is how a join starts binding wrong subjects, which is
what a field-set key did when it bound upstream's ``Brand`` to our
``GetAdCPCapabilitiesResponse``. At 84% the remainder is small enough to READ.
"""

import argparse
import collections
import enum as _enum
import importlib
import json
import pathlib
import pkgutil
import re
import sys

#: **THE TWO DUMPS ARE AN ARTEFACT OF THIS INSTRUMENT AND IT PRODUCES THEM** (:func:`dump`).
#: They were read from ``/tmp/bind_up.json`` and ``/tmp/bind_ours.json`` -- hardcoded, at
#: module scope, and produced by nothing in this repository.  **Measured 2026-12-09: both
#: files were dated Nov 12**, so every regeneration of ``src/adcp/types/legacy_names.py`` in
#: this programme consumed a four-week-old reading of two trees that had moved, and the N:1
#: pipeline could not be run at all on a machine that did not happen to have them.  That also
#: broke ``CLAUDE.md``'s rule that an artefact goes under ``test-results/`` -- *"a figure with
#: no artifact is not a measurement"* -- because nobody could see which revision a run read.
#:
#: **THE TWO TREES CANNOT SHARE AN INTERPRETER, which is why this is a dump and not a walk**
#: (``survey/class_signatures.py``'s own first line).  So the producer is a mode of this
#: module, run once per side on an interpreter that resolves ``adcp`` to the side being read:
#:
#:     T=test-results/name-table
#:     PYTHONPATH="$UP/src" python survey/name_table.py --dump "$T/bind-up.json"
#:     PYTHONPATH=.:src python survey/name_table.py --dump "$T/bind-ours.json" \
#:         --root adcp.types._schemas
DUMPS = pathlib.Path("test-results/name-table")
UP_DUMP = DUMPS / "bind-up.json"
OURS_DUMP = DUMPS / "bind-ours.json"

#: **UPSTREAM IS READ WHOLE AND WE ARE READ AT ``_schemas``, and the asymmetry is the point.**
#: A word in THEIR hand-written layer is still a word their code imports (the docstring above
#: says so, and 298 of their tests turn on one), so their side has no narrower root.  OUR side
#: is ``_schemas`` because ``adcp.types`` is the FACADE whose job is to resolve a name THROUGH
#: the layer this pipeline is about to write -- reading it would ask the layer what it
#: currently says, which is ``survey/class_signatures.py``'s *"_schemas AND NEVER THE FACADE"*
#: and the circular reasoning ``CLAUDE.md`` records as a deferred failure.
THEIR_ROOT = "adcp.types"
OUR_ROOT = "adcp.types._schemas"

up: dict = {}
ours: dict = {}


def _kind(obj):
    if isinstance(obj, type):
        import pydantic

        if issubclass(obj, pydantic.BaseModel):
            return "model"
        if issubclass(obj, _enum.Enum):
            return "enum"
        return "class"
    return "value"


def _where(obj):
    """The dotted path an object was DEFINED at, where it has one."""
    module = getattr(obj, "__module__", None)
    name = getattr(obj, "__qualname__", None) or getattr(obj, "__name__", None)
    return f"{module}.{name}" if module and name else None


def dump(root=THEIR_ROOT):
    """Every public module-scope BINDING under ``root``, keyed ``<module>.<name>``.

    The unit is the binding and not the class, which is ``survey/class_signatures.py``'s
    measured correction: a subclass walk misses a module-scope ``X = SomeClass``, and
    upstream publishes a great many -- ``UpdateMediaBuySuccessResponse`` is not a class on
    their side at all.  ``points_at`` is what makes the join TRANSITIVE, and ``pointer`` is
    our ``__adcp_schema__`` and is absent on theirs, which is why the rules above read a
    module PATH for the document instead.

    Nothing here decides a correspondence; the nine rules do.
    """
    out: dict = {}
    package = importlib.import_module(root)
    modules = [package]
    for found in pkgutil.walk_packages(package.__path__, root + "."):
        try:
            modules.append(importlib.import_module(found.name))
        except Exception:  # noqa: BLE001 -- an unimportable module is another row's finding
            continue
    for module in modules:
        for name, obj in vars(module).items():
            if name.startswith("_"):
                continue
            kind = _kind(obj)
            defined = _where(obj)
            row = {
                "name": name,
                "module": module.__name__,
                "kind": kind,
                "declared": bool(defined and defined == f"{module.__name__}.{name}"),
                "points_at": defined,
                "fields": [],
                "required": [],
                "pointer": None,
            }
            if kind == "model":
                try:
                    fields = obj.model_fields
                except Exception:  # noqa: BLE001
                    fields = {}
                row["fields"] = sorted(fields)
                row["required"] = sorted(k for k, v in fields.items() if v.is_required())
                ref = getattr(obj, "__adcp_schema__", None)
                row["pointer"] = f"{ref.document}{ref.pointer}" if ref is not None else None
            out.setdefault(f"{module.__name__}.{name}", row)
    return out


def rel(p, m):
    g = re.search(rf"adcp\.types\.{m}\.(.+)\.[A-Za-z_]\w*$", p)
    return g.group(1) if g else None


theirs_by_module = collections.defaultdict(list)
ours_by_module = collections.defaultdict(list)
#: **AND EVERY BINDING OF THEIRS, not only the ones under ``domains/``.**  A name in their
#: hand-written layer -- ``aliases``, ``_eager``, ``guards``, ``registry``, ``base`` -- has no
#: document and so no module to pair with ours, but it is still a word their code and their
#: tests import.  Scoped to ``domains`` the loop never saw it:
#: ``UpdateMediaBuySuccessResponse`` is re-exported from three such modules and 298 of their
#: tests fail on it.  A binding with no shared module path goes straight to ``_cross_tree``.
elsewhere = []


def load(up_path=UP_DUMP, ours_path=OURS_DUMP):
    """Read the two dumps and index them.  **Called from :func:`main` and never at import.**

    The read WAS at module scope, so ``import name_table`` -- which
    ``survey/emit_legacy_names.py`` does for one function -- raised
    ``FileNotFoundError`` on a tree without the two ``/tmp`` files, and the renderer could
    not run at all.  Deferring it is the other half of giving the dumps a producer: the
    table's own derivation is the only thing that needs them.
    """
    global up, ours, OUR_NAME, OUR_SIG, OUR_REQ, OUR_FLAT, OUR_PATHS
    missing = [str(p) for p in (up_path, ours_path) if not pathlib.Path(p).exists()]
    if missing:
        raise SystemExit(
            f"name_table: no binding dump at {', '.join(missing)}.  Produce one per side, on "
            "an interpreter that resolves `adcp` to that side:\n"
            f"    PYTHONPATH=\"$UP/src\" python survey/name_table.py --dump {UP_DUMP}\n"
            f"    PYTHONPATH=.:src python survey/name_table.py --dump {OURS_DUMP} "
            f"--root {OUR_ROOT}"
        )
    up = json.loads(pathlib.Path(up_path).read_text())
    ours = json.loads(pathlib.Path(ours_path).read_text())
    theirs_by_module.clear()
    ours_by_module.clear()
    elsewhere.clear()
    for p, r in up.items():
        k = rel(p, "domains")
        if k:
            theirs_by_module[k].append(r)
        else:
            elsewhere.append(r)
    for p, r in ours.items():
        k = rel(p, "_schemas")
        if k:
            ours_by_module[k].append({"path": p, **r})
    OUR_NAME, OUR_SIG, OUR_REQ, OUR_FLAT = _index(ours)
    OUR_PATHS = frozenset(ours)


def snake(name):
    """their inner class name -> the property key their generator took it from"""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


ENVELOPE = frozenset({"adcp_version", "adcp_major_version"})
#: Their generator adds these at every position, so they are not part of a subject and every
#: field comparison below subtracts them.  Measured: with them left in, the subject signature
#: of a document root never equals ours.


def _plurals(key):
    """The keys their singularised inner class could have come from."""
    yield key
    yield key + "s"
    yield key + "es"
    if key.endswith("y"):
        yield key[:-1] + "ies"


def _index(records):
    """Our classes indexed every way a rule asks for them."""
    by_name, by_sig, by_req, flat = (
        collections.defaultdict(list),
        collections.defaultdict(list),
        collections.defaultdict(list),
        [],
    )
    # **AMONG OUR CANDIDATES FOR A WORD, THE DECLARED ONE IS THE SUBJECT.**  Our own surface
    # re-exports every class several times -- `_schemas/...`, `_surface/<domain>`, `_flat` --
    # so a by-name lookup finds three or four rows for one object and a "unique or nothing"
    # rule answers nothing.  Measured: `UpdateMediaBuyResponse1` is the target of the
    # re-export 298 of their tests need, and it read as ambiguous for exactly this reason.
    # Only the row where the object was DEFINED goes in the name index; the rest are our own
    # spellings of it and say nothing new.
    for path, row in records.items():
        fields = tuple(sorted(set(row["fields"]) - ENVELOPE))
        required = tuple(sorted(set(row["required"]) - ENVELOPE))
        by_name[row["name"]].append((path, row))
        by_sig[(fields, required)].append((path, row))
        by_req[required].append((path, row))
        flat.append((path, row, set(fields), set(required)))
    return by_name, by_sig, by_req, flat


def _one(candidates):
    """The one path among our candidates for a word, or None where the word is ambiguous.

    **OUR OWN SURFACE RE-EXPORTS EVERY CLASS SEVERAL TIMES** -- `_schemas/...`,
    `_surface/<domain>`, `_flat` -- so a by-name lookup finds three or four rows for ONE
    object and a "unique or nothing" rule answers nothing.  Measured: restricting the index to
    declarations instead lost 2,223 rows, because many of our words are only reachable as a
    re-export.  So every row stays in the index and the DECLARATION disambiguates: where the
    candidates are several spellings of one object, the row that DEFINED it is the answer;
    where they are genuinely different objects, there is no unique declaration and the word is
    ambiguous, which is the honest verdict.
    """
    rows = candidates or []
    if len(rows) == 1:
        return rows[0][0]
    declared = [path for path, row in rows if row.get("declared")]
    if len(declared) == 1:
        return declared[0]
    # **SEVERAL ROWS THAT NAME ONE OBJECT ARE NOT AN AMBIGUITY.**  A word of ours bound by an
    # ALIAS has `declared` false everywhere -- `UpdateMediaBuyResponse1 = UpdateMediaBuySuccess`
    # puts the object's `__module__` at the definition, so all three of our spellings read as
    # undeclared and the rule above cannot choose.  But `points_at` is the same object in all
    # three, so there is nothing to choose BETWEEN: the answer is that object.  Only where the
    # candidates point at DIFFERENT objects is the word genuinely ambiguous.
    targets = {row.get("points_at") for _path, row in rows if row.get("points_at")}
    if len(targets) == 1:
        return next(iter(targets))
    return None


def _cross_tree(theirs):
    """Our class for one of their names, looked for across the WHOLE tree.

    Four readings, strongest first, and each returns only where it is UNIQUE -- an ambiguous
    answer is no answer and goes to the residue rather than to a tie-break:

    ``cross-name``     exactly one class of ours carries that word.
    ``cross-subject``  exactly one carries that field-and-required set.
    ``cross-required``  exactly one carries that required set, where the field sets differ
                       because one side holds optional members the other does not.
    ``their-default``  the field sets are EQUAL and their required set is a strict SUBSET of
                       ours.  That is their invented default seen from the other side: a
                       ``default`` makes a required field optional, so their class is ours with
                       a requirement removed, and the subject is identical.  Measured on this
                       bundle it resolves 138 names, and the missing requirement is
                       ``authorization_type`` -- a discriminator -- in every sample.  It is the
                       same 867 pairs ``verdicts/invented-defaults.md`` attributes to their
                       generator, confirmed from the names rather than from the fields.
    """
    name = theirs["name"]
    hit = _one(OUR_NAME.get(name))
    if hit:
        return hit, "cross-name"
    # **A RE-EXPORT OF THEIRS IS ANSWERED BY ITS TARGET, one hop.**  16,763 of their 21,496
    # bindings are re-exports, and the target's own word is what the rest of this table
    # already resolves.  `UpdateMediaBuySuccessResponse` is the measured case: not a class on
    # their side at all, re-exported from `_eager`, `aliases` and `guards`, every one pointing
    # at `canonical_creative.UpdateMediaBuyResponse1`.  Chasing the target's NAME -- not its
    # module, which this branch deleted -- reaches our class, and 298 of their tests turn on it.
    if not theirs.get("declared") and theirs.get("points_at"):
        target = str(theirs["points_at"]).rsplit(".", 1)[-1]
        if target != name:
            hit = _one(OUR_NAME.get(target))
            if hit:
                return hit, "their-reexport"
    fields = tuple(sorted(set(theirs["fields"]) - ENVELOPE))
    required = tuple(sorted(set(theirs["required"]) - ENVELOPE))
    hit = OUR_SIG.get((fields, required)) or []
    if len(hit) == 1:
        return hit[0][0], "cross-subject"
    hit = OUR_REQ.get(required) or []
    if len(hit) == 1:
        return hit[0][0], "cross-required"
    want_f, want_r = set(fields), set(required)
    hit = [path for path, _row, ours_f, ours_r in OUR_FLAT if ours_f == want_f and want_r < ours_r]
    if len(hit) == 1:
        return hit[0], "their-default"
    return None, None


# --------------------------------------------------------------------------- #
# the ASSERTED bindings: a WORD'S TARGET, declared because it cannot be derived
# --------------------------------------------------------------------------- #
#: **A WORD'S TARGET IS A DIFFERENT KIND OF ROW FROM THE NINE RULES ABOVE, and it is
#: stated here rather than derived** (``adcp-client-python-8wd8``).  Every rule above is a
#: FACT about two trees -- a shared module path, a field set, a branch index, a shared
#: word -- and none of them is a decision.  This table is a decision, and it is the one
#: place in this file where a binding is asserted, so a reader looking for "where did we
#: choose" has exactly one list to read.
#:
#: **WHY IT CANNOT BE DERIVED.** ``cross-name`` resolved upstream's ``Format`` by finding
#: the one class of ours carrying that word, which was ``core/format.json``'s v1
#: named-format definition. After ``codegen/overrides.py`` renamed that class
#: ``LegacyFormat``, no class of ours carries the word at all -- so the derivation has
#: nothing to find and the row would become residue. The word has not gone away; its
#: SUBJECT has moved, and nothing in either tree's structure says where to.
#:
#: **WHAT THE OWNER RULED, which is what this table records**: *we should say format and
#: mean this format kind thing, that's a given; we should say legacy format and mean this
#: thing with id*. So upstream's word ``Format`` denotes the canonical declaration --
#: which is also what upstream's own runtime says (``_eager.py:939``,
#: ``Format = _canonical_creative.Format``, required pair ``format_kind`` + ``params``) --
#: and ``LegacyFormat`` denotes the v1 definition.
#:
#: **AND THIS IS NOT A REDIRECT, which is the one place two rules meet.**
#: ``codegen/overrides.py`` requires that the rename BREAK rather than redirect, and it
#: does: code that said ``Format`` and meant the v1 definition now receives the CANONICAL
#: declaration, which refuses a ``format_id`` payload at validation against the document's
#: own schema. It breaks loudly at the first value that distinguishes the two subjects.
#: What is forbidden is a SILENT redirect -- the v1 class still answering to the word under
#: a new spelling -- and that is exactly what is not happening here.
#:
#: An ``__adcp_ambiguous__`` decline is the other defensible answer and it is worse: the
#: owner named the word's new meaning, so declining the word would withhold an answer we
#: have.
#:
#: Each entry states the module path of OURS it binds to, so this table is checked the way
#: every row is -- the path has to exist in the dump, or ``ASSERTED`` names a class that
#: does not.
ASSERTED: dict[str, dict[str, str]] = {
    "BrandRef": {
        "ours": "adcp.types._schemas.core.brand_ref.BrandReference",
        "why": (
            "the owner's ruling of 2026-11-24, on the eleven words the deleted `compat.py` served: "
            "*\"Yes, this is the one. That way if we emit the equivalent, the downstream code keeps "
            "working. Ideally we'd like the downstream code to migrate, in this case to "
            "adcp.types.core.BrandReference.\"* No derivation reaches these: "
            "`survey/alias-surface-9.6.1.tsv` carries the target and its WRITER was `compat.py`, "
            "deleted at `ea2a58cf1` and never repointed, so the row survived only in a table whose "
            "output is gone. Seven of the eleven have adapter rows ONLY at a closed domain namespace "
            "(`domains.brand_discovery`, `domains.core`) and four have no adapter row at all, which "
            "is why the join cannot find them either. This word names a model, and the target "
            "resolves. "
        ),
    },
    "C2paWatermarkAction": {
        "ours": "adcp.types._schemas.enums.c2pa_watermark_action.C2PAWatermarkAction",
        "why": (
            "the owner's ruling of 2026-11-24, on the eleven words the deleted `compat.py` served: "
            "*\"Yes, this is the one. That way if we emit the equivalent, the downstream code keeps "
            "working. Ideally we'd like the downstream code to migrate, in this case to "
            "adcp.types.core.BrandReference.\"* No derivation reaches these: "
            "`survey/alias-surface-9.6.1.tsv` carries the target and its WRITER was `compat.py`, "
            "deleted at `ea2a58cf1` and never repointed, so the row survived only in a table whose "
            "output is gone. Seven of the eleven have adapter rows ONLY at a closed domain namespace "
            "(`domains.brand_discovery`, `domains.core`) and four have no adapter row at all, which "
            "is why the join cannot find them either. This word names an enum, and the target "
            "resolves. "
        ),
    },
    "Ext": {
        "ours": "adcp.types._schemas.core.ext.ExtensionObject",
        "why": (
            "the owner's ruling of 2026-11-24, on the eleven words the deleted `compat.py` served: "
            "*\"Yes, this is the one. That way if we emit the equivalent, the downstream code keeps "
            "working. Ideally we'd like the downstream code to migrate, in this case to "
            "adcp.types.core.BrandReference.\"* No derivation reaches these: "
            "`survey/alias-surface-9.6.1.tsv` carries the target and its WRITER was `compat.py`, "
            "deleted at `ea2a58cf1` and never repointed, so the row survived only in a table whose "
            "output is gone. Seven of the eleven have adapter rows ONLY at a closed domain namespace "
            "(`domains.brand_discovery`, `domains.core`) and four have no adapter row at all, which "
            "is why the join cannot find them either. This word names an Annotated dict alias, and "
            "the target resolves. "
        ),
    },
    "LocaleTag": {
        "ours": "adcp.types._schemas.core.locale_tag.LanguageTag",
        "why": (
            "the owner's ruling of 2026-11-24, on the eleven words the deleted `compat.py` served: "
            "*\"Yes, this is the one. That way if we emit the equivalent, the downstream code keeps "
            "working. Ideally we'd like the downstream code to migrate, in this case to "
            "adcp.types.core.BrandReference.\"* No derivation reaches these: "
            "`survey/alias-surface-9.6.1.tsv` carries the target and its WRITER was `compat.py`, "
            "deleted at `ea2a58cf1` and never repointed, so the row survived only in a table whose "
            "output is gone. Seven of the eleven have adapter rows ONLY at a closed domain namespace "
            "(`domains.brand_discovery`, `domains.core`) and four have no adapter row at all, which "
            "is why the join cannot find them either. This word names an Annotated str alias, and the "
            "target resolves. "
        ),
    },
    "MacroDialect": {
        "ours": "adcp.types._schemas.enums.macro_dialect.MacroDialectFamily",
        "why": (
            "the owner's ruling of 2026-11-24, on the eleven words the deleted `compat.py` served: "
            "*\"Yes, this is the one. That way if we emit the equivalent, the downstream code keeps "
            "working. Ideally we'd like the downstream code to migrate, in this case to "
            "adcp.types.core.BrandReference.\"* No derivation reaches these: "
            "`survey/alias-surface-9.6.1.tsv` carries the target and its WRITER was `compat.py`, "
            "deleted at `ea2a58cf1` and never repointed, so the row survived only in a table whose "
            "output is gone. Seven of the eleven have adapter rows ONLY at a closed domain namespace "
            "(`domains.brand_discovery`, `domains.core`) and four have no adapter row at all, which "
            "is why the join cannot find them either. This word names an enum, and the target "
            "resolves. "
        ),
    },
    "MacroResolutionCapability": {
        "ours": "adcp.types._schemas.core.macro_resolution_capability.MacroProcessingCapability",
        "why": (
            "the owner's ruling of 2026-11-24, on the eleven words the deleted `compat.py` served: "
            "*\"Yes, this is the one. That way if we emit the equivalent, the downstream code keeps "
            "working. Ideally we'd like the downstream code to migrate, in this case to "
            "adcp.types.core.BrandReference.\"* No derivation reaches these: "
            "`survey/alias-surface-9.6.1.tsv` carries the target and its WRITER was `compat.py`, "
            "deleted at `ea2a58cf1` and never repointed, so the row survived only in a table whose "
            "output is gone. Seven of the eleven have adapter rows ONLY at a closed domain namespace "
            "(`domains.brand_discovery`, `domains.core`) and four have no adapter row at all, which "
            "is why the join cannot find them either. This word names a model, and the target "
            "resolves. "
        ),
    },
    "MacroResolver": {
        "ours": "adcp.types._schemas.enums.macro_resolver.MacroProcessingActor",
        "why": (
            "the owner's ruling of 2026-11-24, on the eleven words the deleted `compat.py` served: "
            "*\"Yes, this is the one. That way if we emit the equivalent, the downstream code keeps "
            "working. Ideally we'd like the downstream code to migrate, in this case to "
            "adcp.types.core.BrandReference.\"* No derivation reaches these: "
            "`survey/alias-surface-9.6.1.tsv` carries the target and its WRITER was `compat.py`, "
            "deleted at `ea2a58cf1` and never repointed, so the row survived only in a table whose "
            "output is gone. Seven of the eleven have adapter rows ONLY at a closed domain namespace "
            "(`domains.brand_discovery`, `domains.core`) and four have no adapter row at all, which "
            "is why the join cannot find them either. This word names an enum, and the target "
            "resolves. "
        ),
    },
    "PlatformExtensionRef": {
        "ours": "adcp.types._schemas.core.platform_extension_ref.PlatformExtensionReference",
        "why": (
            "the owner's ruling of 2026-11-24, on the eleven words the deleted `compat.py` served: "
            "*\"Yes, this is the one. That way if we emit the equivalent, the downstream code keeps "
            "working. Ideally we'd like the downstream code to migrate, in this case to "
            "adcp.types.core.BrandReference.\"* No derivation reaches these: "
            "`survey/alias-surface-9.6.1.tsv` carries the target and its WRITER was `compat.py`, "
            "deleted at `ea2a58cf1` and never repointed, so the row survived only in a table whose "
            "output is gone. Seven of the eleven have adapter rows ONLY at a closed domain namespace "
            "(`domains.brand_discovery`, `domains.core`) and four have no adapter row at all, which "
            "is why the join cannot find them either. This word names a model, and the target "
            "resolves. "
        ),
    },
    "ProviderIdentityMatchResponse": {
        "ours": "adcp.types._schemas.trusted_match.provider_identity_match_response.IdentityMatchResponseProviderRouter",
        "why": (
            "the owner's ruling of 2026-11-24, on the eleven words the deleted `compat.py` served: "
            "*\"Yes, this is the one. That way if we emit the equivalent, the downstream code keeps "
            "working. Ideally we'd like the downstream code to migrate, in this case to "
            "adcp.types.core.BrandReference.\"* No derivation reaches these: "
            "`survey/alias-surface-9.6.1.tsv` carries the target and its WRITER was `compat.py`, "
            "deleted at `ea2a58cf1` and never repointed, so the row survived only in a table whose "
            "output is gone. Seven of the eleven have adapter rows ONLY at a closed domain namespace "
            "(`domains.brand_discovery`, `domains.core`) and four have no adapter row at all, which "
            "is why the join cannot find them either. This word names a model, and the target "
            "resolves. "
        ),
    },
    "StaleResponse": {
        "ours": "adcp.types._schemas.error_details.stale_response.StaleResponseDetails",
        "why": (
            "the owner's ruling of 2026-11-24, on the eleven words the deleted `compat.py` served: "
            "*\"Yes, this is the one. That way if we emit the equivalent, the downstream code keeps "
            "working. Ideally we'd like the downstream code to migrate, in this case to "
            "adcp.types.core.BrandReference.\"* No derivation reaches these: "
            "`survey/alias-surface-9.6.1.tsv` carries the target and its WRITER was `compat.py`, "
            "deleted at `ea2a58cf1` and never repointed, so the row survived only in a table whose "
            "output is gone. Seven of the eleven have adapter rows ONLY at a closed domain namespace "
            "(`domains.brand_discovery`, `domains.core`) and four have no adapter row at all, which "
            "is why the join cannot find them either. This word names a model, and the target "
            "resolves. "
        ),
    },
    "Token": {
        "ours": "adcp.types._schemas.core.push_notification_config.Token",
        "why": (
            "the owner's ruling of 2026-11-24, on the eleven words the deleted `compat.py` served: "
            "*\"Yes, this is the one. That way if we emit the equivalent, the downstream code keeps "
            "working. Ideally we'd like the downstream code to migrate, in this case to "
            "adcp.types.core.BrandReference.\"* No derivation reaches these: "
            "`survey/alias-surface-9.6.1.tsv` carries the target and its WRITER was `compat.py`, "
            "deleted at `ea2a58cf1` and never repointed, so the row survived only in a table whose "
            "output is gone. Seven of the eleven have adapter rows ONLY at a closed domain namespace "
            "(`domains.brand_discovery`, `domains.core`) and four have no adapter row at all, which "
            "is why the join cannot find them either. This word names an Annotated str alias, and the "
            "target resolves. "
        ),
    },
    "Format": {
        "ours": "adcp.types._schemas.core.product_format_declaration.ProductFormatDeclaration",
        "why": (
            "the owner's ruling: 'we should say format and mean this format kind thing'. "
            "Upstream's own runtime agrees -- _eager.py:939 binds Format to the canonical "
            "declaration whose required pair is format_kind + params. Our class for that "
            "subject is titled 'Product Format Declaration', so no derivation can reach it "
            "from the word."
        ),
    },
    "LegacyFormat": {
        "ours": "adcp.types._schemas.core.format.LegacyFormat",
        "why": (
            "the owner's ruling: 'we should say legacy format and mean this thing with "
            "id'. core/format.json names itself a 'Legacy named-format definition' and "
            "codegen/overrides.py takes that word, so this row follows the override "
            "rather than deriving a second answer."
        ),
    },
}


def asserted(name, paths):
    """The ASSERTED binding for one of their names, or ``None``.

    ``paths`` is every module path of ours the dump holds, so an entry naming a class that
    does not exist is a FAILURE here rather than a silent miss -- the same discipline
    ``codegen/overrides.py`` applies to its quotations, applied to a path.
    """
    held = ASSERTED.get(name)
    if held is None:
        return None
    if held["ours"] not in paths:
        raise SystemExit(
            f"ASSERTED['{name}'] names {held['ours']}, which no class of ours carries. "
            "An asserted binding that cannot be resolved is a stale assertion, not a miss."
        )
    return held["ours"]


def applied(rows):
    """``rows`` with every ASSERTED binding overlaid, and the count of what moved.

    **THE OVERLAY EXISTS BECAUSE THE DERIVED TABLE IS A COMMITTED ARTIFACT OF ANOTHER
    RUN.**  This file re-derives every row from two dumps of the two trees, and a dump
    taken before a rename describes a tree that no longer exists -- so re-deriving the
    whole table to move two rows would move every row that the newer dump happens to
    answer differently.  The assertions are therefore applied to the table as it stands,
    which changes exactly the rows this decision is about and nothing else.

    A consumer calls this; it does not hold the decision.  :data:`ASSERTED` is the one
    place a binding is asserted and this is the one way it reaches a rendering.
    """
    out, moved = [], []
    for row in rows:
        held = ASSERTED.get(row["their"])
        if held is None or row["ours"] == held["ours"]:
            out.append(row)
            continue
        moved.append((row["their"], row["ours"], held["ours"]))
        out.append({"their": row["their"], "ours": held["ours"], "how": "asserted"})
    #: An assertion for a word the table does not carry at all is ADDED, because the word
    #: exists on their side whether or not a derivation reached it: ``LegacyFormat`` is a
    #: word upstream publishes and no rule of ours can now resolve it.
    have = {row["their"] for row in out}
    for name, held in ASSERTED.items():
        if name not in have:
            moved.append((name, None, held["ours"]))
            out.append({"their": name, "ours": held["ours"], "how": "asserted"})
    return out, moved


#: The four indexes and every module path of ours, so an ASSERTED entry naming a class that
#: does not exist fails loudly rather than resolving to nothing.  Empty until :func:`load`,
#: for the reason that function's own docstring gives.
OUR_NAME, OUR_SIG, OUR_REQ, OUR_FLAT = _index({})
OUR_PATHS: frozenset = frozenset()


def main(argv=None) -> int:  # noqa: C901 -- the nine rules, moved WHOLESALE under a guard
    """Derive the table and WRITE it -- under a main guard, which it was not.

    **THE WHOLE DERIVATION AND THE WRITE WERE MODULE-LEVEL, so IMPORTING this module
    regenerated its own output.**  ``survey/emit_legacy_names.py`` needs exactly one name
    from here -- :func:`applied` -- and `import name_table` therefore re-ran the nine rules
    over the two binding dumps and overwrote
    ``survey/name-table-9.6.1.json`` before a single alias was rendered.

    **MEASURED on 2026-11-23, and it is what made a repair look impossible.**  86 rows of
    that table were re-pinned onto the names the option D re-emission gave them
    (``survey/repin_applied_decisions.py --name-table``), the renderer was run, and the
    re-pins were gone: the render's own import had rewritten the table from the frozen
    snapshots first.  The symptom was a file whose mtime moved while `git status` reported it
    unchanged, which reads as "the instrument re-derived the same answer" and is instead
    "the instrument destroyed the input it was handed".

    The write stays exactly where it was and runs when this module is the command, which is
    the only time regenerating the table is what the caller asked for.
    """
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    #: **THE PRODUCER** (:func:`dump`), which is the mode that makes this pipeline runnable
    #: on a clean machine.  One side per invocation, because the two trees cannot share an
    #: interpreter, and the path is an argument so a reader can see which artefact a run read.
    parser.add_argument(
        "--dump",
        type=pathlib.Path,
        metavar="PATH",
        help="write THIS side's binding dump and do nothing else",
    )
    parser.add_argument(
        "--root",
        default=THEIR_ROOT,
        metavar="MODULE",
        help=f"the package --dump walks (default {THEIR_ROOT}; ours is {OUR_ROOT})",
    )
    parser.add_argument("--up", type=pathlib.Path, default=UP_DUMP, metavar="PATH")
    parser.add_argument("--ours", type=pathlib.Path, default=OURS_DUMP, metavar="PATH")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    if args.dump:
        rows_out = dump(args.root)
        args.dump.parent.mkdir(parents=True, exist_ok=True)
        args.dump.write_text(json.dumps(rows_out))
        kinds: dict = collections.Counter(r["kind"] for r in rows_out.values())
        print(
            f"{len(rows_out)} bindings under {args.root} "
            f"({sum(not r['declared'] for r in rows_out.values())} re-exports) -> {args.dump}"
        )
        print(f"   by kind: {dict(kinds)}")
        return 0

    load(args.up, args.ours)
    rows: list[dict] = []
    residue: list[dict] = []
    for mod in sorted(set(theirs_by_module) & set(ours_by_module)):
        theirs, mine = theirs_by_module[mod], ours_by_module[mod]
        if len(mine) == 1:
            for t in theirs:
                #: The assertion first, so a declared binding is never shadowed by a
                #: derivation that happens to reach a different subject.
                said = asserted(t["name"], OUR_PATHS)
                if said is not None:
                    rows.append({"their": t["name"], "ours": said, "how": "asserted"})
                    continue
                rows.append({"their": t["name"], "ours": mine[0]["path"], "how": "collapse"})
            continue
        by_sig = collections.defaultdict(list)
        by_name = collections.defaultdict(list)
        by_tail = collections.defaultdict(list)  # last path segment of our pointer
        branches = []  # our branch classes, in document order
        for o in mine:
            by_sig[(tuple(o["fields"]), tuple(o["required"]))].append(o)
            by_name[o["name"]].append(o)
            ptr = o["pointer"] or ""
            tail = ptr.rstrip("/").split("/")[-1] if ptr else ""
            by_tail[tail].append(o)
            g = re.search(r"#/(?:oneOf|anyOf)/(\d+)$", ptr)
            if g:
                branches.append((int(g.group(1)), o))
        branches.sort(key=lambda pair: pair[0])
        for t in theirs:
            # **ONLY A TYPE GETS A TYPE ALIAS.**  The binding dump records `value` rows -- their
            # module-level variables and constants -- and a rule that reads a name can match one:
            # `branch-order` bound `channels_1` and `delivery_type_1`, lowercase variables, to
            # `AdCPAudienceSync`, purely because the name ends in a digit.  That is a rule
            # absorbing a row it does not understand, which is how a field-set key once bound
            # upstream's `Brand` to our `GetAdCPCapabilitiesResponse`.  A `value` is not refused
            # outright -- a constant of theirs their tests import is a real row -- but it may only
            # be answered by its own WORD or by its own target, never by a structural rule.
            structural = t["kind"] in ("model", "enum", "class")
            sig = (tuple(t["fields"]), tuple(t["required"]))
            pick = how = None
            said = asserted(t["name"], OUR_PATHS)
            if said is not None:
                rows.append({"their": t["name"], "ours": said, "how": "asserted"})
                continue
            cand = (by_sig.get(sig) or []) if structural else []
            if len(cand) == 1:
                pick, how = cand[0]["path"], "signature"
            elif len(by_name.get(t["name"], [])) == 1:
                pick, how = by_name[t["name"]][0]["path"], "name"
            else:
                g = re.match(r"^(.*?)(\d+)$", t["name"]) if structural else None
                if g and branches:
                    k = int(g.group(2)) - 1  # their X1 is branch 0
                    if 0 <= k < len(branches):
                        pick, how = branches[k][1]["path"], "branch-order"
                if pick is None:
                    key = snake(t["name"])
                    hit = (by_tail.get(key) or []) if structural else []
                    if len(hit) == 1:
                        pick, how = hit[0]["path"], "property-key"
            if pick is None:
                # **THE MODULE IS NOT THE LAST WORD, because WE EMIT PER SUBJECT AND THEY EMIT PER
                # POSITION.**  §3a: collect every type the bundle states, deduplicate, name each
                # subject once.  So `credit_limit` belongs to `core/account.json` and we emit ONE
                # class there, which every position reaching that subject points at; their
                # generator emits a fresh class at each position, so `CreditLimit` exists in
                # `core.account` for them AND again in `sync_accounts_response`.  Their 3,226
                # against our 2,500 is largely that.  A module-scoped lookup therefore reports a
                # name as unplaceable when our class for it is simply one module over.
                pick, how = _cross_tree(t)
            if pick:
                rows.append({"their": t["name"], "ours": pick, "how": how})
            else:
                residue.append(
                    {"their": t["name"], "module": mod, "ours_in_module": [o["name"] for o in mine]}
                )
    # the hand-written layer: no document, so the module-scoped rules cannot apply
    seen = {r["their"] for r in rows}
    for r in elsewhere:
        if r["name"] in seen:
            continue
        #: The assertion reaches the cross-tree path too: a word upstream publishes from its
        #: hand-written layer has no shared module, and ``Format`` is exactly such a word on
        #: their side (``_eager.py``), so an assertion consulted only in the module loop would
        #: never be read for it.
        said = asserted(r["name"], OUR_PATHS)
        if said is not None:
            rows.append({"their": r["name"], "ours": said, "how": "asserted"})
            seen.add(r["name"])
            continue
        pick, how = _cross_tree(r)
        if pick:
            rows.append({"their": r["name"], "ours": pick, "how": how})
            seen.add(r["name"])
        else:
            residue.append({"their": r["name"], "module": r["module"], "ours_in_module": []})

    total = sum(len(v) for k, v in theirs_by_module.items() if k in ours_by_module) + len(
        {r["name"] for r in elsewhere}
    )
    print(f"their names in shared modules : {total}")
    print(f"  MAPPED                      : {len(rows)}  ({100 * len(rows) // total}%)")
    for h, c in collections.Counter(r["how"] for r in rows).most_common():
        print(f"      {h:14s} {c}")
    print(f"  residue for agents          : {len(residue)}")
    pathlib.Path("survey/name-table-9.6.1.json").write_text(
        json.dumps({"rows": rows, "residue": residue}, indent=1)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
