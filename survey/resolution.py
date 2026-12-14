"""THE RESOLUTION: one (module, attribute) per public (namespace, identifier), and the verdict.

    PYTHONPATH=.:src python -m survey resolution            # measure, report drift
    PYTHONPATH=.:src python -m survey resolution --write    # also rewrite the committed table

**WHAT THIS IS.**  ``.drafts/design-one-identifier-resolution.md`` §1.2 places one step --
THE RESOLUTION -- between the joins and every module writer, and this instrument is that
step built as a MEASUREMENT first (§5 step 1): the value column is LIFTED from the live
surface, so the table states what is, with every claim and the verdict that explains it
attached.  The writers do not render from it yet; the gate
(``tests/test_identifier_resolution_is_total.py``) holds the table and the surface to each
other per row, by identity and by verdict TRANSITION, never by a count.

**ONE ROW PER (namespace, identifier)** over exactly the compat namespaces (§2.1):
``adcp.types`` (the flat root -- the contested one), and the five rendered modules
``adcp.types._adapter`` / ``.aliases`` / ``.legacy`` / ``.legacy_names`` /
``.experimental_identity``.  The domain namespaces ``adcp.types.<domain>.<document>`` are
NOT here: the emitted tree is a function of the bundle and this table may not touch it.

**THE CLAIM SOURCES are all committed artifacts** -- ``codegen/published.json``, the two
adapter tables ``survey/adapter-surface-9.6.1.tsv`` / ``-10.2.1.tsv``,
``survey/name-table-9.6.1.json``, the emitted tree under ``src/adcp/types/_schemas``
(every class's ``__name__`` and ``__adcp_schema__``), ``adcp.core``'s hand-written words
and the vendored ``adcp.types.registry``.

**THE PRECEDENCE IS THE OWNER'S (2026-11-23, ``survey/name_conflicts.py``) and this table
APPLIES it, it does not invent it:**

* an OWED upstream identifier wins; the emitted name yields -- verdict
  ``OWED-WINS-EMITTED-YIELDS``, and the ``pending`` column records the title patch owed at
  the emitted class's own document;
* a MINTED alias that collides is dropped; nothing is owed it -- ``MINTED-DROPPED``;
* two emitted names colliding take the document's next-nearest word, never an ordinal --
  ``NEXT-NEAREST-WORD`` (no live row carries it today: every such collision is already
  either spelled apart by the speller or refused into ``_flat.__adcp_ambiguous__``);
* both upstream releases binding one identifier to DIFFERENT subjects is reported as
  ``ESCALATED`` -- no precedence resolves it (§7 of the design);
* an unexported emitted class sharing its ``__name__`` with a word another subject
  legitimately holds is ``INNER-COINCIDENCE`` -- recorded so the gate can tell a
  coincidence from a theft, never silently;
* the vendored registry loses any contested spelling and keeps its uncontested words
  (owner, 2026-11-18) -- ``VENDORED-YIELDS`` names the rows where it lost.  The design's
  §2.2 states the rule (rank 6) without naming a verdict token for it; this spelling is
  that gap filled, and it is declared here rather than folded into ``UNCONTESTED`` so the
  contest stays visible.

**EVIDENCE OUTLIVES THE LAYERS.**  Each row's evidence names a document and pointer a
later reader can re-derive from the bundle -- never a previous run's output, which is
CLAUDE.md's circular-verdict rule (``BOUND-WITHOUT-A-KEY -> NO-DOCUMENT-NO-SUBJECT``) made
a column.

Writes ``test-results/resolution/`` always, and ``survey/identifier-resolution.tsv`` only
under ``--write``.  The committed table's header carries the upstream revisions it
consumed and the digest of the emitted tree it was decided against, which is the gate's
staleness check.
"""

from __future__ import annotations

import argparse
import ast
import collections
import csv
import hashlib
import importlib
import json
import pathlib
import pkgutil
import sys
from dataclasses import dataclass, field

REPO = pathlib.Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:  # `python survey/resolution.py` and pytest both reach here
    sys.path.insert(0, str(REPO))

#: The committed artifact this instrument writes under ``--write`` and the gate reads.
TABLE = REPO / "survey" / "identifier-resolution.tsv"

#: The report directory -- a figure with no artifact is not a measurement.
OUT = REPO / "test-results" / "resolution"

#: The two joins, by upstream release.  Their first two comment lines are provenance and
#: are copied into this table's own header.
ADAPTER_TABLES = {
    "9.6.1": REPO / "survey" / "adapter-surface-9.6.1.tsv",
    "10.2.1": REPO / "survey" / "adapter-surface-10.2.1.tsv",
}

#: Upstream's published structures, committed -- the compiler's own claim source.
PUBLISHED = REPO / "codegen" / "published.json"

#: The N:1 name table ``survey/emit_legacy_names.py`` renders from.
NAME_TABLE = REPO / "survey" / "name-table-9.6.1.json"

#: The emitted tree the value column was decided against; its digest is the staleness key.
SCHEMAS_DIR = REPO / "src" / "adcp" / "types" / "_schemas"

#: The compat namespaces -- §2.1's key space, and nothing else.  Domain namespaces are the
#: compiler's §4 output and are deliberately absent.
NAMESPACES = (
    "adcp.types",
    "adcp.types._adapter",
    "adcp.types.aliases",
    "adcp.types.legacy",
    "adcp.types.legacy_names",
    "adcp.types.experimental_identity",
)

#: Which of UPSTREAM's module paths each namespace answers for in the adapter tables.
#: ``_adapter`` serves upstream's module-scope ``adcp.types`` demand; ``legacy_names`` is
#: rendered from the name table and has no adapter-table module of its own.
UPSTREAM_PATH = {
    "adcp.types": "adcp.types",
    "adcp.types._adapter": "adcp.types",
    "adcp.types.aliases": "adcp.types.aliases",
    "adcp.types.legacy": "adcp.types.legacy",
    "adcp.types.legacy_names": None,
    "adcp.types.experimental_identity": "adcp.types.experimental_identity",
}

#: Adapter-table verdicts that make a word a TYPE obligation.  Everything else in the
#: verdict column (``NOT-A-TYPE``, ``NO-DOCUMENT-NO-SUBJECT``, ...) is recorded as a claim
#: but does not bind a subject.
BOUND_VERDICTS_PREFIX = "BOUND"

#: ``pending`` overrides where the design names the discharge more precisely than the
#: generic "title patch owed" sentence.  §6.1: the colliding title was OURS, so no
#: upstream issue is owed -- the repair is re-titling our own patch.
PENDING_OVERRIDES = {
    (
        "adcp.types",
        "GetProductsSubmittedResponse",
    ): "patches/9302 re-title owed at media-buy/get-products-response.json#/oneOf/4",
}

COLUMNS = (
    "namespace",
    "identifier",
    "module",
    "attribute",
    "claims",
    "verdict",
    "evidence",
    "pending",
)


@dataclass
class Row:
    namespace: str
    identifier: str
    module: str
    attribute: str
    claims: str
    verdict: str
    evidence: str
    pending: str

    def key(self) -> tuple[str, str]:
        return (self.namespace, self.identifier)

    def tsv(self) -> str:
        cells = (
            self.namespace,
            self.identifier,
            self.module,
            self.attribute,
            self.claims,
            self.verdict,
            self.evidence,
            self.pending,
        )
        return "\t".join(c.replace("\t", " ").replace("\n", " ") for c in cells)


@dataclass
class Resolution:
    meta: dict[str, str]
    rows: list[Row] = field(default_factory=list)

    def by_key(self) -> dict[tuple[str, str], Row]:
        return {row.key(): row for row in self.rows}


# --------------------------------------------------------------------------- claim sources


def tree_digest() -> str:
    """The emitted tree's content digest -- what the table was decided AGAINST.

    Every file under ``_schemas``, sorted by relative path, path and bytes both hashed, so
    a moved file and an edited file both move the digest.  ``__pycache__`` is excluded
    because bytecode is the interpreter's, not the emission's.
    """
    digest = hashlib.sha256()
    for path in sorted(SCHEMAS_DIR.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        digest.update(str(path.relative_to(SCHEMAS_DIR)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def adapter_rows(release: str) -> dict[tuple[str, str], dict[str, str]]:
    """The join table's rows keyed ``(module, name)`` -- its own key, read as stated."""
    with ADAPTER_TABLES[release].open() as handle:
        lines = [line for line in handle if not line.startswith("#")]
    out: dict[tuple[str, str], dict[str, str]] = {}
    for row in csv.DictReader(lines, delimiter="\t"):
        out[(row["module"], row["name"])] = row
    return out


def adapter_provenance(release: str) -> str:
    """The first two comment lines of a join table: what it joined, and at what commit."""
    with ADAPTER_TABLES[release].open() as handle:
        return " ".join(line.lstrip("# ").strip() for line, _ in zip(handle, range(2)))


def upstream_type_words(release: str) -> frozenset[str]:
    """Every word upstream published AS A TYPE anywhere in a release's tree.

    The same reading as :func:`survey.name_conflicts.upstream_words` -- a name is judged
    over ALL its rows -- generalised to either table.  Its exclusion set is imported, not
    copied, so the two instruments cannot drift apart on what a non-obligation is.
    """
    from survey.name_conflicts import NOT_AN_OBLIGATION

    verdicts: dict[str, set[str]] = {}
    for (_, name), row in adapter_rows(release).items():
        verdicts.setdefault(name, set()).add(row["verdict"])
    return frozenset(n for n, held in verdicts.items() if held - NOT_AN_OBLIGATION)


def published_words() -> frozenset[str]:
    """Every word ``codegen/published.json`` binds, module-scoped or node-scoped.

    Document-scoped: these feed the compiler's in-tree aliases (§3.2), so for a FLAT word
    they are recorded as a claim (``PUBLISHED-DOC``) and rank nothing -- the flat exposure
    of an in-tree alias arrives through ``_flat`` as an EMITTED-EXPORT claim instead.
    """
    data = json.loads(PUBLISHED.read_text())
    words: set[str] = set()
    for classes in data.get("modules", {}).values():
        words.update(classes)
    for node in data.get("nodes", {}).values():
        words.update(node.get("at", {}))
    return frozenset(words)


def published_meta() -> str:
    data = json.loads(PUBLISHED.read_text())
    return f"named {data.get('named', '?')}, bundle {data.get('nodes_bundle', '?')}"


def name_table_words() -> frozenset[str]:
    """The words ``survey/name-table-9.6.1.json`` resolves -- ``legacy_names``'s source."""
    data = json.loads(NAME_TABLE.read_text())
    return frozenset(row["their"].rsplit(".", 1)[-1] for row in data["rows"])


def emitted_owners() -> tuple[dict[str, list[tuple[type, str]]], dict[str, str]]:
    """Every emitted class grouped by its own ``__name__``, plus module -> document.

    The same keying as the shadow gate's ``_emitted_by_name``
    (``tests/test_the_facade_does_not_shadow_an_emitted_class.py``): declaring module,
    ``__adcp_schema__`` present, the class's OWN name and never the binding in front of
    it -- and ``isinstance(obj, type)`` rather than a pydantic filter, because an emitted
    ENUM owns its name exactly as a model does.  Returned with the objects, because the
    gate's question is identity and not spelling.
    """
    import adcp.types._schemas as schemas

    owners: dict[str, list[tuple[type, str]]] = collections.defaultdict(list)
    module_doc: dict[str, str] = {}
    for found in pkgutil.walk_packages(schemas.__path__, schemas.__name__ + "."):
        try:
            module = importlib.import_module(found.name)
        except Exception:  # noqa: BLE001 - an unimportable module declares nothing here
            continue
        for obj in vars(module).values():
            if not isinstance(obj, type):
                continue
            ref = getattr(obj, "__adcp_schema__", None)
            if ref is None or obj.__module__ != found.name:
                continue
            module_doc.setdefault(found.name, ref.document)
            owners[obj.__name__].append((obj, f"{ref.document}{ref.pointer}"))
    return dict(owners), module_doc


def stub_import_map() -> dict[str, tuple[str, str]]:
    """The facade's one-real-import-per-word block: identifier -> (module, attribute).

    ``codegen.facade.literal_stub_imports`` writes it from the same ``_OWNED``/``_SPELLED``
    tables the runtime routes through, so it IS the facade's own answer in the shape §2.1
    asks the value column to carry.
    """
    tree = ast.parse((REPO / "src" / "adcp" / "types" / "__init__.py").read_text())
    out: dict[str, tuple[str, str]] = {}
    for node in tree.body:
        if (
            isinstance(node, ast.If)
            and isinstance(node.test, ast.Name)
            and node.test.id == "TYPE_CHECKING"
        ):
            for statement in node.body:
                if isinstance(statement, ast.ImportFrom) and statement.module:
                    for alias in statement.names:
                        out[alias.asname or alias.name] = (statement.module, alias.name)
    return out


def module_import_map(namespace: str) -> dict[str, tuple[str, str]]:
    """A rendered compat module's bindings: ``from M import A as I`` -> ``I: (M, A)``.

    A name the module DECLARES itself (the four union assignments in ``_adapter`` and
    ``aliases``) is its own: ``I: (namespace, I)``.
    """
    path = REPO / "src" / "adcp" / "types" / (namespace.rsplit(".", 1)[1] + ".py")
    tree = ast.parse(path.read_text())
    out: dict[str, tuple[str, str]] = {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                out[alias.asname or alias.name] = (node.module, alias.name)
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and not target.id.startswith("_"):
                    out[target.id] = (namespace, target.id)
    return out


# ------------------------------------------------------------------------------ derivation


def _evidence(served: object, module: str, module_doc: dict[str, str]) -> str:
    """A document a later reader can re-derive from the bundle, where one exists."""
    ref = getattr(served, "__adcp_schema__", None)
    if ref is not None:
        return f"{ref.document}{ref.pointer}"
    if module in module_doc:
        return f"{module_doc[module]}# (the module's own document)"
    if module.startswith("adcp.core") or module == "adcp.types.core":
        return "adcp/core.py -- the hand-written SDK surface, no bundle document"
    if module.startswith("adcp.types.registry"):
        return "vendored OpenAPI registry projection, no core-schema document"
    return ""


def _escalated(
    upstream_path: str | None,
    identifier: str,
    old: dict[tuple[str, str], dict[str, str]],
    new: dict[tuple[str, str], dict[str, str]],
) -> tuple[str, str] | None:
    """Both releases bind the identifier at this path to DIFFERENT subjects, or None."""
    if upstream_path is None:
        return None
    a = old.get((upstream_path, identifier))
    b = new.get((upstream_path, identifier))
    if not a or not b:
        return None
    if not (
        a["verdict"].startswith(BOUND_VERDICTS_PREFIX)
        and b["verdict"].startswith(BOUND_VERDICTS_PREFIX)
    ):
        return None
    if a["target"] and b["target"] and a["target"] != b["target"]:
        return (a["target"], b["target"])
    return None


def derive() -> Resolution:
    """The whole table, derived from the claim sources and the LIVE surface.

    Pure: writes nothing, so the gate can call it beside the committed artifact.
    """
    import adcp.types._lookup as lookup
    import adcp.types._surface._flat as flat
    import adcp.types.registry as registry

    owners, module_doc = emitted_owners()
    stub = stub_import_map()
    tables = {release: adapter_rows(release) for release in ADAPTER_TABLES}
    upstream_any = {release: upstream_type_words(release) for release in ADAPTER_TABLES}
    doc_words = published_words()
    legacy_words = name_table_words()
    sdk = lookup.sdk_words()
    flat_exports = frozenset(flat.__all__)
    flat_ambiguous = frozenset(flat.__adcp_ambiguous__)
    registry_words = frozenset(registry.__all__)

    meta = {
        "emitted-tree-digest": f"sha256:{tree_digest()}",
        "adapter-surface-9.6.1.tsv": adapter_provenance("9.6.1"),
        "adapter-surface-10.2.1.tsv": adapter_provenance("10.2.1"),
        "codegen/published.json": published_meta(),
        "survey/name-table-9.6.1.json": f"rows {len(legacy_words)} distinct words",
    }

    rows: list[Row] = []
    for namespace in NAMESPACES:
        ns_module = importlib.import_module(namespace)
        advertised = list(getattr(ns_module, "__all__"))
        upstream_path = UPSTREAM_PATH[namespace]
        import_map = stub if namespace == "adcp.types" else module_import_map(namespace)

        for identifier in sorted(set(advertised)):
            served = getattr(ns_module, identifier)

            # -- the ONE (module, attribute) the identifier delivers, lifted live --------
            module, attribute = import_map.get(identifier, ("", ""))
            if module:
                bound = getattr(importlib.import_module(module), attribute, None)
                if bound is not served:
                    module = ""  # the rendered import and the runtime disagree: fall back
            if not module:
                if isinstance(served, type):
                    module, attribute = served.__module__, served.__name__
                else:
                    module, attribute = namespace, identifier

            # -- claims ------------------------------------------------------------------
            claims: list[str] = []
            owed = False
            for release, table in tables.items():
                row = table.get((upstream_path, identifier)) if upstream_path else None
                if row is not None:
                    claims.append(f"OWED@adapter-{release}:{row['verdict']}")
                    owed = owed or row["verdict"].startswith(BOUND_VERDICTS_PREFIX)
            if namespace == "adcp.types.legacy_names" and identifier in legacy_words:
                claims.append("NAME-TABLE@survey/name-table-9.6.1.json")
            if namespace == "adcp.types":
                if identifier in sdk:
                    claims.append("SDK@adcp.core")
                if identifier in flat_exports:
                    claims.append("EMITTED-EXPORT@_flat.__all__")
                if identifier in flat_ambiguous:
                    claims.append("EMITTED-AMBIGUOUS@_flat.__adcp_ambiguous__")
                if identifier in doc_words:
                    claims.append("PUBLISHED-DOC@codegen/published.json")
                if identifier in registry_words:
                    claims.append("VENDORED@adcp.types.registry")

            named = owners.get(identifier, [])
            inner = [(cls, node) for cls, node in named if cls is not served]
            if inner:
                first = inner[0][1]
                more = f",+{len(inner) - 1}" if len(inner) > 1 else ""
                claims.append(f"INNER({len(inner)})@{first}{more}")

            served_name = getattr(served, "__name__", None)
            is_alias = isinstance(served, type) and served_name != identifier
            # Upstream publishing the word AS A TYPE anywhere in its importable tree is
            # what creates a flat obligation (``name_conflicts.upstream_words``'s own
            # reading, over both releases).  A ``published.json`` bind is DOCUMENT-scoped
            # -- it feeds the in-tree aliases, not the flat word -- so it is recorded as a
            # PUBLISHED-DOC claim above and ranks nothing here: ``Location`` and
            # ``Payload`` are bound by documents upstream AND minted by our facade at the
            # flat root, and bucket (iii) is about the flat root.
            published_anywhere = any(identifier in words for words in upstream_any.values())
            if is_alias and not published_anywhere:
                claims.append("MINTED@facade-alias")

            if not claims:
                claims.append(f"RENDERED@{namespace}")

            # -- verdict: which rule fired (the owner's precedence, applied) -------------
            conflict = _escalated(upstream_path, identifier, tables["9.6.1"], tables["10.2.1"])
            pending = ""
            if conflict:
                verdict = "ESCALATED"
                claims.append(f"SUBJECT-9.6.1={conflict[0]}")
                claims.append(f"SUBJECT-10.2.1={conflict[1]}")
            elif namespace != "adcp.types":
                verdict = "UNCONTESTED"
            elif inner and not any(cls is served for cls, _ in named):
                # an emitted class owns the identifier and the surface serves another object.
                # A served object NAMED the identifier (the DOMAIN_ONLY arrangement --
                # another class of the same name, e.g. the vendored registry's) is a
                # coincidence, never a yield: nothing was renamed and no patch is owed.
                if served_name == identifier:
                    verdict = "INNER-COINCIDENCE"
                elif is_alias and not published_anywhere:
                    # rank 4: a minted alias on an emitted name is DROPPED, whatever the
                    # owner count -- nobody published the word, so nothing is owed it
                    verdict = "MINTED-DROPPED"
                    pending = "drop owed: nobody published the word and an emitted class owns it"
                elif len(named) == 1 and (owed or published_anywhere):
                    verdict = "OWED-WINS-EMITTED-YIELDS"
                    pending = PENDING_OVERRIDES.get(
                        (namespace, identifier),
                        f"title patch owed at {named[0][1]}",
                    )
                else:
                    verdict = "INNER-COINCIDENCE"
            elif inner:
                # the surface serves one of several same-named emitted classes; the rest
                # keep their domain paths (the DOMAIN_ONLY arrangement)
                verdict = "INNER-COINCIDENCE"
            elif identifier in registry_words and served is not getattr(registry, identifier):
                verdict = "VENDORED-YIELDS"
            else:
                verdict = "UNCONTESTED"

            rows.append(
                Row(
                    namespace=namespace,
                    identifier=identifier,
                    module=module,
                    attribute=attribute,
                    claims="; ".join(claims),
                    verdict=verdict,
                    evidence=_evidence(served, module, module_doc),
                    pending=pending,
                )
            )
    return Resolution(meta=meta, rows=rows)


# -------------------------------------------------------------------------- serialisation


def render(resolution: Resolution) -> str:
    lines = ["# survey/identifier-resolution.tsv -- `python -m survey resolution --write`"]
    lines += [f"# {key}: {value}" for key, value in resolution.meta.items()]
    lines.append("\t".join(COLUMNS))
    lines += [row.tsv() for row in resolution.rows]
    return "\n".join(lines) + "\n"


def parse(text: str) -> Resolution:
    meta: dict[str, str] = {}
    body: list[str] = []
    for line in text.splitlines():
        if line.startswith("#"):
            stripped = line.lstrip("# ")
            if ": " in stripped:
                key, _, value = stripped.partition(": ")
                meta[key] = value
            continue
        body.append(line)
    rows = [
        Row(**{column: record.get(column, "") or "" for column in COLUMNS})
        for record in csv.DictReader(body, delimiter="\t")
    ]
    return Resolution(meta=meta, rows=rows)


def transitions(committed: Resolution, fresh: Resolution) -> dict[str, list[str]]:
    """What MOVED between the committed table and a fresh derivation, row by row.

    Transitions and never totals: ``BOUND 8,203 -> 8,203`` across a real break is the
    measured failure of a count, so the diff names every row that arrived, left, changed
    its verdict, or moved its object.
    """
    old, new = committed.by_key(), fresh.by_key()
    added = [f"{ns}\t{word}\t{new[(ns, word)].verdict}" for ns, word in sorted(set(new) - set(old))]
    removed = [
        f"{ns}\t{word}\t{old[(ns, word)].verdict}" for ns, word in sorted(set(old) - set(new))
    ]
    verdict_moved = [
        f"{ns}\t{word}\t{old[key].verdict} -> {new[key].verdict}"
        for key in sorted(set(old) & set(new))
        for ns, word in [key]
        if old[key].verdict != new[key].verdict
    ]
    value_moved = [
        f"{ns}\t{word}\t{old[key].module}.{old[key].attribute}"
        f" -> {new[key].module}.{new[key].attribute}"
        for key in sorted(set(old) & set(new))
        for ns, word in [key]
        if (old[key].module, old[key].attribute) != (new[key].module, new[key].attribute)
    ]
    return {
        "added": added,
        "removed": removed,
        "verdict": verdict_moved,
        "value": value_moved,
    }


def report(resolution: Resolution, moved: dict[str, list[str]] | None) -> str:
    counts = collections.Counter(row.verdict for row in resolution.rows)
    per_ns = collections.Counter(row.namespace for row in resolution.rows)
    lines = [
        "THE RESOLUTION, measured",
        "",
        f"rows: {len(resolution.rows)} over {len(per_ns)} namespaces",
        "",
        "per namespace:",
        *(f"  {ns:40s} {n:6d}" for ns, n in per_ns.most_common()),
        "",
        "verdicts:",
        *(f"  {verdict:28s} {n:6d}" for verdict, n in counts.most_common()),
        "",
        "contested rows (everything not UNCONTESTED):",
    ]
    for row in resolution.rows:
        if row.verdict != "UNCONTESTED":
            lines.append(
                f"  {row.namespace}\t{row.identifier}\t{row.verdict}"
                f"\t-> {row.module}.{row.attribute}"
                + (f"\t[pending: {row.pending}]" if row.pending else "")
            )
    if moved is None:
        lines += ["", "no committed table to diff against (first run)"]
    else:
        lines += ["", "transitions against the committed table (the gate's subject):"]
        for kind, entries in moved.items():
            lines.append(f"  {kind}: {len(entries)}")
            lines += [f"    {entry}" for entry in entries[:50]]
    return "\n".join(lines) + "\n"


def _main() -> int:
    parser = argparse.ArgumentParser(prog="resolution", description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="rewrite survey/identifier-resolution.tsv"
    )
    parser.add_argument("--out", type=pathlib.Path, default=OUT)
    ns = parser.parse_args()

    fresh = derive()
    if not fresh.rows:
        raise SystemExit("REFUSED: the derivation produced no rows -- the surface did not import")

    moved: dict[str, list[str]] | None = None
    if TABLE.exists():
        moved = transitions(parse(TABLE.read_text()), fresh)

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "resolution.json").write_text(
        json.dumps(
            {
                "meta": fresh.meta,
                "rows": [row.__dict__ for row in fresh.rows],
                "transitions": moved,
            },
            indent=1,
        )
        + "\n"
    )
    text = report(fresh, moved)
    (ns.out / "report.txt").write_text(text)
    print(text.split("contested rows")[0])
    if moved is not None:
        print("transitions:", {kind: len(entries) for kind, entries in moved.items()})

    if ns.write:
        TABLE.write_text(render(fresh))
        print(f"written: {TABLE}")
    print(f"written: {ns.out / 'report.txt'}")
    print(f"written: {ns.out / 'resolution.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
