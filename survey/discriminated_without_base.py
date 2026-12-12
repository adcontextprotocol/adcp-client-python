"""Which nodes state a dispatch and which of them our tree declares a class for.

    PYTHONPATH=.:tests_emit .venv/bin/python survey/discriminated_without_base.py

**THE READINGS ARE IMPORTABLE AND THE GATE IMPORTS THEM** (``adcp-client-python-lfir``).
``tests_emit/test_discriminated_base.py`` calls :func:`keyword_sites`,
:func:`dispatching_sites` and :func:`stamped` rather than carrying a list of the pointers
this script printed on the day it was read -- which is the whole difference between a check
that is red on the 26th node and one that enumerates today's 25 and passes forever after
they are fixed. Two derivations of one population is how a gate comes to disagree with the
survey it cites, so there is one derivation and it lives here.

Nothing here is a judgement: :func:`case_of` reads the branches and says which of §4's
three dispatch sources the node has, and the split between A, B and C decides whether a gap
is one fix or several.
"""

import collections
import importlib
import json
import pkgutil
import sys
from pathlib import Path

import pydantic

REPO = Path(__file__).parent.parent
sys.path.insert(0, str(REPO / "tests_emit"))
sys.path.insert(0, str(REPO))

import fresh  # noqa: E402

from codegen import bundle  # noqa: E402

__all__ = [
    "bindings",
    "case_of",
    "declared",
    "dispatching_sites",
    "keyword_sites",
    "nodes_of",
    "stamped",
]


#: The keywords whose values the descent opens, by the shape the value has. One table, so
#: :func:`keyword_sites` and :func:`nodes_of` cannot come apart about which nodes exist.
_MAPPINGS = ("properties", "patternProperties", "$defs", "definitions")
_SINGLE = ("items", "additionalProperties", "contains", "not", "if", "then", "else")
_LISTS = ("anyOf", "oneOf", "allOf", "prefixItems")


def _descend(node, document, pointer, visit):
    """Every schema position under ``node``, handed to ``visit`` with its pointer."""
    if isinstance(node, list):
        for index, item in enumerate(node):
            _descend(item, document, f"{pointer}/{index}", visit)
        return
    if not isinstance(node, dict):
        return
    visit(node, document, pointer)
    for keyword, value in node.items():
        if keyword in _MAPPINGS and isinstance(value, dict):
            for key, sub in value.items():
                _descend(sub, document, f"{pointer}/{keyword}/{key}", visit)
        elif keyword in _SINGLE:
            _descend(value, document, f"{pointer}/{keyword}", visit)
        elif keyword in _LISTS and isinstance(value, list):
            for index, item in enumerate(value):
                _descend(item, document, f"{pointer}/{keyword}/{index}", visit)


def _documents():
    return sorted(bundle.portable(fresh.BUNDLE))


def nodes_of(bundle_dir=None):
    """``(document, pointer)`` -> the raw node, over every portable document."""
    out = {}

    def visit(node, document, pointer):
        out[(document, pointer)] = node

    for document in _documents():
        _descend(json.loads((fresh.BUNDLE / document).read_text()), document, "#", visit)
    return out


def keyword_sites():
    """``(document, pointer, propertyName)`` for every node STATING ``discriminator``.

    The keyword is what makes a site findable by reading the bundle, and it is NOT what
    makes the node need a class: §6's own row is "Nothing on the class ... it CONFIRMS a
    dispatch key the branches already state -- it does not establish one". So this is the
    population the ticket was raised over and :func:`dispatching_sites` is the population
    the compiler actually owes a base to -- measured, 40 nodes against this one's 24, and
    the 16 in the difference dispatch with no keyword written down.
    """
    found = []

    def visit(node, document, pointer):
        if isinstance(node.get("discriminator"), dict) and (
            node.get("oneOf") or node.get("anyOf")
        ):
            found.append((document, pointer, node["discriminator"].get("propertyName")))

    for document in _documents():
        _descend(json.loads((fresh.BUNDLE / document).read_text()), document, "#", visit)
    return found


def dispatching_sites():
    """``(document, pointer)`` for every node whose BRANCHES derive §4's first source.

    Asked through the compiler's own derivation -- ``codegen.lower.union.discriminator``,
    reached by ``union.dispatches`` -- so the population this grades is the population the
    predicate at ``union.lower``'s dispatch ranges over, and not a second reading of what a
    dispatch is. That is why the gate can be red on a node nobody has written down: a
    document the next bundle adds joins this set by being compiled.
    """
    from codegen import emit
    from codegen.lower import union

    found = set()
    original = union.dispatches

    def spy(node, mod):
        verdict = original(node, mod)
        if verdict:
            pointer = node.pointer if node.pointer.startswith("#") else "#" + node.pointer
            found.add((mod.document, pointer))
        return verdict

    union.dispatches = spy
    try:
        emit.emit(fresh.BUNDLE, _documents())
    finally:
        union.dispatches = original
    return found


def bindings():
    """``(document, pointer)`` -> ``[(binding name, class), ...]`` our tree declares there.

    Read off the IMPORTED classes' own ``__adcp_schema__`` and never off emitted text: the
    subject is whether a consumer has a class to ``isinstance`` against, and a class is
    what answers that.

    The pair is kept because the two readers of this walk need different halves, and
    collapsing either one loses a measurement:

    * :func:`stamped` wants every NAME, so a class answering to two words reports two --
      ``A2UIBoundValue`` and ``A2UiBoundValue`` at ``a2ui/bound-value.json#``;
    * :func:`declared` wants each CLASS once, so a question about fields or branches is not
      asked twice of one object.

    Counting a binding as a class is its own recorded error -- "3,145 emitted names, 437
    over 30 characters" was 3,145 bindings over 2,401 classes, in
    docs/plan/measurements-that-returned-the-wrong-answer.md.
    """
    import adcp.types._schemas as schemas

    out = collections.defaultdict(list)
    for found in pkgutil.walk_packages(schemas.__path__, schemas.__name__ + "."):
        try:
            module = importlib.import_module(found.name)
        except Exception:
            continue
        for name, obj in vars(module).items():
            if (
                isinstance(obj, type)
                and issubclass(obj, pydantic.BaseModel)
                and getattr(obj, "__adcp_schema__", None) is not None
            ):
                ref = obj.__adcp_schema__
                out[(ref.document, ref.pointer)].append((name, obj))
    return out


def declared():
    """``(document, pointer)`` -> each CLASS our tree declares at that node, once.

    What a caller asking about the OBJECT needs -- its fields, its branches, its MRO.
    Filtering :func:`stamped`'s values for ``isinstance(obj, type)`` answers ZERO, because
    those values are strings, and that zero reads as "the tree declares no classes". It cost
    one reading of ``test-results/union-parent-fields`` before a probe of the return value
    caught it.
    """
    out = collections.defaultdict(list)
    for node, pairs in bindings().items():
        seen = []
        for _, obj in pairs:
            if obj not in seen:
                seen.append(obj)
        out[node] = seen
    return out


def stamped():
    """``(document, pointer)`` -> the symbols our tree declares AT that node.

    Every BINDING name, which is what a gate asking "does a consumer have a word to import
    at this node" reads.
    """
    out = collections.defaultdict(list)
    for node, pairs in bindings().items():
        out[node] = [name for name, _ in pairs]
    return out


def _target(ref, document, nodes, known):
    """The node a ``$ref`` names, LOCAL or CROSS-DOCUMENT.

    Following the cross-document one is not a nicety: at
    ``core/assets/card-asset.json#/properties/media`` and
    ``core/offering-asset-group.json#/properties/items/items`` every branch is a ``$ref``
    to another document and the const that discriminates them is stated THERE.  Read with
    local refs only, those two sites report "no branch pins the key" -- which is a fact
    about the reader and not about the documents, and it is the difference between
    reporting one fix and reporting two.
    """
    if ref.startswith("#"):
        return nodes.get((document, "#" + ref.split("#")[-1]))
    path, _, fragment = ref.partition("#")
    #: The bundle-relative path, which is what follows the version segment of the
    #: published URI.  Matched against the documents the bundle actually holds rather than
    #: parsed, so a URI this reader does not understand resolves to nothing instead of to
    #: a guess.
    for candidate in known:
        if path.endswith("/" + candidate):
            return nodes.get((candidate, "#" + fragment if fragment else "#"))
    return None


def pinned(branch, key, document, nodes, known):
    """The const ``branch`` pins ``key`` to, or None."""
    seen = 0
    while isinstance(branch, dict) and isinstance(branch.get("$ref"), str) and seen < 8:
        where = document if branch["$ref"].startswith("#") else None
        target = _target(branch["$ref"], document, nodes, known)
        if target is None:
            return None
        if where is None:
            for candidate in known:
                if branch["$ref"].partition("#")[0].endswith("/" + candidate):
                    document = candidate
                    break
        branch, seen = target, seen + 1
    if not isinstance(branch, dict):
        return None
    for holder in [branch, *(c for c in branch.get("allOf", []) if isinstance(c, dict))]:
        about = holder.get("properties")
        if isinstance(about, dict) and isinstance(about.get(key), dict):
            own = about[key]
            if "const" in own:
                return own["const"]
            members = own.get("enum")
            if isinstance(members, list) and len(members) == 1:
                return members[0]
    return None


def case_of(document, pointer, key, nodes=None, known=None):
    """Which of §4's dispatch sources this node has, read off the branches.

    Case A is the one the compiler already implements: every branch PINS the named property
    to a const and the consts are distinct, so the dispatch is a mapping the document wrote
    down.  Where the key is named and the branches do not pin it, no const exists to key on
    and the base needs a callable discriminator instead -- which is a different emission, so
    the split decides whether this is one fix or two.
    """
    nodes = nodes if nodes is not None else nodes_of()
    known = known if known is not None else _documents()
    node = nodes.get((document, pointer)) or {}
    branches = node.get("oneOf") or node.get("anyOf") or []
    if not key:
        return "C: no propertyName", []
    pins = [pinned(branch, key, document, nodes, known) for branch in branches]
    if all(pin is not None for pin in pins) and len(set(map(repr, pins))) == len(pins):
        return "A: every branch pins the key to a distinct const", pins
    if any(pin is not None for pin in pins):
        return "B: the key is named, some branches pin it", pins
    return "C: the key is named, no branch pins it", pins


def _main():
    sites = keyword_sites()
    have = stamped()
    nodes = nodes_of()
    known = _documents()
    missing = [(d, p, k) for d, p, k in sites if (d, p) not in have]
    print(f"nodes stating a discriminator beside a oneOf/anyOf : {len(sites)}")
    print(f"  with a class of ours AT THE NODE                 : {len(sites) - len(missing)}")
    print(f"  with NO class at the node                        : {len(missing)}")

    split = collections.Counter()
    rows = []
    for document, pointer, key in missing:
        verdict, pins = case_of(document, pointer, key, nodes, known)
        split[verdict.split(":")[0]] += 1
        rows.append((verdict, key, document, pointer, pins))
    print("\n--- WHICH CASE EACH OF THE MISSING SITES IS")
    for kind, count in sorted(split.items()):
        print(f"  case {kind}: {count}")
    for verdict, key, document, pointer, pins in sorted(rows):
        print(f"   [{verdict[0]}] propertyName={key!r:20s} pins={pins}")
        print(f"       {document}{pointer}")

    held = collections.Counter()
    for document, pointer, key in sites:
        if (document, pointer) in have:
            held[case_of(document, pointer, key, nodes, known)[0].split(":")[0]] += 1
    print(f"\n--- the same reading over the {len(sites) - len(missing)} that ALREADY have a class")
    for kind, count in sorted(held.items()):
        print(f"  case {kind}: {count}")

    # **THE WIDER POPULATION, and it is the one the compiler owes a base to.**  §4 derives
    # the dispatch from the BRANCHES and §6 says the keyword only confirms it, so a node
    # dispatching without the keyword is the same subject as one dispatching with it.
    dispatching = dispatching_sites()
    unbased = sorted(site for site in dispatching if site not in have)
    print(f"\n--- nodes whose BRANCHES derive a dispatch, keyword or not : {len(dispatching)}")
    print(f"  of those, stating the discriminator keyword              : "
          f"{len(dispatching & {(d, p) for d, p, _ in sites})}")
    print(f"  with NO class at the node                                : {len(unbased)}")
    for document, pointer in unbased:
        print(f"       {document}{pointer}")


if __name__ == "__main__":
    _main()
