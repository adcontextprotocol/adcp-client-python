"""One compact file per AdCP version for the bundled and MCP schema projections.

Each AdCP release publishes its modular schemas (``core/``, ``media-buy/``,
...) plus two projections of them: ``bundled/`` (one schema per task with
every reference inlined) and ``mcp/`` (self-contained transport schemas for
MCP ``tools/list``). The projections repeat the same inlined definitions in
every file, so a 3.3 bundle's ~95 MB of projection JSON holds about 7 MB of
distinct content. Shipped as individual files they made up most of the wheel,
and each release's wheel and sdist count against PyPI's per-project size limit.

The wheel therefore carries the projections of each version as one pack
file, :data:`PACK_FILENAME`, at the root of that version's schema directory.
The pack stores every distinct JSON subtree once: a document, or a subtree
of it, is an *entry*, and an entry that occurs inside another is replaced by
``{SENTINEL: <entry index>}``. Reading a document expands those references
back, so callers receive exactly the parsed JSON the original file held,
with the same key order. :func:`build_pack` verifies that for every document
before returning.

Only the projection files the SDK reads at runtime are packed: all of
``bundled/`` and the ``profiles/production`` MCP profile (whose references
stay inside that profile). The other MCP profiles are build artifacts of the
protocol release and are not shipped.

Pack layout (UTF-8, newline separated, deterministic for a given input)::

    line 0      {"format": FORMAT, "documents": {"<relative path>": <entry>, ...}}
    line 1..N   one JSON value per entry, in entry order

This module is stdlib-only and imports nothing from :mod:`adcp`: ``setup.py``
loads it by path to write packs at build time.
"""

from __future__ import annotations

import json
import posixpath
import threading
from collections.abc import Iterable, Iterator
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import unquote, urlparse

#: File name of a version's pack, beside its modular schema directories.
#: Not ``*.json``: the modular-schema walkers must never register it.
PACK_FILENAME = "projections.pack"
FORMAT = "adcp-schema-projections/1"
#: Key of an entry reference. JSON Schema documents never use a NUL key;
#: :func:`build_pack` refuses an input that does.
SENTINEL = "\u0000"
#: Subtrees shorter than this many serialized characters stay inline: a
#: reference to them would cost about as much as the subtree itself.
_MIN_SHARED_CHARS = 128


def is_runtime_projection(relative_path: str) -> bool:
    """Whether a schema-root-relative path is a projection the SDK reads.

    Mirrors :mod:`adcp.validation.schema_loader`: every ``bundled/`` task
    schema, and the MCP documents under ``profiles/production``.
    """
    parts = PurePosixPath(relative_path).parts
    if not parts or not relative_path.endswith(".json"):
        return False
    if parts[0] == "bundled":
        return True
    return parts[0] == "mcp" and "profiles" in parts and "production" in parts


def projection_files(version_root: Path) -> list[str]:
    """Return the sorted relative paths of the runtime projections on disk."""
    found: list[str] = []
    for top in ("bundled", "mcp"):
        directory = version_root / top
        if not directory.is_dir():
            continue
        for file in directory.rglob("*.json"):
            if file.is_file():
                relative = file.relative_to(version_root).as_posix()
                if is_runtime_projection(relative):
                    found.append(relative)
    return sorted(found)


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _references(value: Any) -> Iterator[str]:
    """Every non-fragment ``$ref`` value in a schema document."""
    if isinstance(value, dict):
        reference = value.get("$ref")
        if isinstance(reference, str) and not reference.startswith("#"):
            yield reference
        for child in value.values():
            yield from _references(child)
    elif isinstance(value, list):
        for child in value:
            yield from _references(child)


def _reference_target(document_path: str, reference: str) -> str:
    """The schema-root-relative path a ``$ref`` names, as the loader resolves it.

    Canonical references (``https://adcontextprotocol.org/schemas/<v>/...``
    or ``/schemas/<v>/...``) name a path below the version segment; others are
    relative to the referring document.
    """
    parsed = urlparse(reference)
    if parsed.scheme or parsed.path.startswith("/schemas/"):
        _, _, versioned = parsed.path.partition("/schemas/")
        _, _, relative = versioned.partition("/")
        return posixpath.normpath(unquote(relative))
    return posixpath.normpath(
        posixpath.join(posixpath.dirname(document_path), unquote(parsed.path))
    )


def _check_reference_closure(documents: dict[str, Any]) -> None:
    """Refuse a pack whose documents reference a projection it does not hold.

    The loader reads projections only from the pack, so a reference into
    ``bundled/`` or ``mcp/`` that the pack omits would fail at runtime, long
    after the build. References to modular schemas stay plain files.
    """
    for name, document in documents.items():
        for reference in _references(document):
            target = _reference_target(name, reference)
            top = PurePosixPath(target).parts[0] if target not in ("", ".") else ""
            if top in ("bundled", "mcp") and target not in documents:
                raise ValueError(
                    f"{name} references {reference}, a projection missing from the pack"
                )


def build_pack(version_root: Path, relative_paths: Iterable[str] | None = None) -> bytes:
    """Pack the runtime projections under ``version_root``.

    Raises :class:`ValueError` when a document uses the reserved
    :data:`SENTINEL` key, references a projection the pack would not hold, or
    does not read back exactly as parsed.
    """
    names = sorted(relative_paths) if relative_paths is not None else projection_files(version_root)
    entries: list[str] = []
    entry_index: dict[str, int] = {}

    def intern(serialized: str) -> int:
        index = entry_index.get(serialized)
        if index is None:
            index = len(entries)
            entry_index[serialized] = index
            entries.append(serialized)
        return index

    def encode(value: Any) -> Any:
        if isinstance(value, dict):
            if SENTINEL in value:
                raise ValueError("schema uses the reserved pack key")
            encoded: Any = {key: encode(child) for key, child in value.items()}
        elif isinstance(value, list):
            encoded = [encode(child) for child in value]
        else:
            return value
        serialized = _dump(encoded)
        if len(serialized) < _MIN_SHARED_CHARS:
            return encoded
        return {SENTINEL: intern(serialized)}

    originals: dict[str, Any] = {}
    documents: dict[str, int] = {}
    for name in names:
        document = json.loads((version_root / name).read_text(encoding="utf-8"))
        originals[name] = document
        encoded = encode(document)
        if isinstance(encoded, dict) and set(encoded) == {SENTINEL}:
            documents[name] = encoded[SENTINEL]
        else:
            documents[name] = intern(_dump(encoded))
    _check_reference_closure(originals)

    header = _dump({"format": FORMAT, "documents": documents})
    data = "\n".join([header, *entries]).encode("utf-8")

    pack = ProjectionPack(data.decode("utf-8"))
    for name, original in originals.items():
        if _dump(pack.document(name)) != _dump(original):
            raise ValueError(f"packed schema does not round-trip: {name}")
    return data


class ProjectionPack:
    """Read access to one version's packed projections."""

    def __init__(self, data: str) -> None:
        lines = data.split("\n")
        header = json.loads(lines[0])
        if not isinstance(header, dict) or header.get("format") != FORMAT:
            raise ValueError("unsupported schema projection pack")
        documents = header.get("documents")
        if not isinstance(documents, dict):
            raise ValueError("schema projection pack has no document index")
        self._documents: dict[str, int] = documents
        self._entries = lines[1:]

    @classmethod
    def read(cls, path: Path) -> ProjectionPack:
        return cls(path.read_text(encoding="utf-8"))

    def names(self) -> list[str]:
        """Sorted relative paths of every packed document."""
        return sorted(self._documents)

    def __contains__(self, relative_path: object) -> bool:
        return relative_path in self._documents

    def document(self, relative_path: str) -> Any:
        """Return a freshly parsed copy of one packed document.

        Raises :class:`FileNotFoundError` for a path the pack does not hold,
        as reading a missing file would.
        """
        index = self._documents.get(relative_path)
        if index is None:
            raise FileNotFoundError(relative_path)
        return self._entry(index)

    def _entry(self, index: int) -> Any:
        return json.loads(self._entries[index], object_hook=self._expand)

    def _expand(self, value: dict[str, Any]) -> Any:
        if len(value) == 1 and SENTINEL in value:
            return self._entry(value[SENTINEL])
        return value


_cache_lock = threading.Lock()
_cache: dict[Path, ProjectionPack] = {}


def load_pack(path: Path) -> ProjectionPack:
    """Return the pack at ``path``, read once per process."""
    cached = _cache.get(path)
    if cached is not None:
        return cached
    with _cache_lock:
        cached = _cache.get(path)
        if cached is None:
            cached = ProjectionPack.read(path)
            _cache[path] = cached
        return cached
