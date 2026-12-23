"""Packed schema projections behave exactly like the expanded trees they replace.

Wheels and sdists ship each version's ``bundled/`` and ``mcp/`` projections as
one ``projections.pack`` (``adcp.validation._projection_pack``). Source
checkouts keep the expanded trees, so the rest of the suite only exercises the
file layout; these tests build the packed layout from the same cache and
require every loader answer to match.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from adcp.validation import schema_loader
from adcp.validation._projection_pack import (
    PACK_FILENAME,
    SENTINEL,
    ProjectionPack,
    build_pack,
    is_runtime_projection,
    projection_files,
)

_CACHE = Path(__file__).resolve().parent.parent / "schemas" / "cache"
# The versions setup.py ships in every wheel.
_SHIPPED_VERSIONS = ("3.0", "3.1", "3.1.15", "3.2", "3.3")
_PARITY_VERSIONS = ("3.0", "3.3")


def _packed_copy(source: Path, destination: Path) -> Path:
    """Lay ``source`` out the way ``setup.py`` installs it."""

    def ignore(directory: str, names: list[str]) -> set[str]:
        if Path(directory) == source:
            return {name for name in names if name in {"bundled", "mcp"}}
        return set()

    shutil.copytree(source, destination, ignore=ignore)
    (destination / PACK_FILENAME).write_bytes(build_pack(source))
    return destination


@pytest.fixture(scope="module")
def packed_roots(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    base = tmp_path_factory.mktemp("packed-schemas")
    return {
        version: _packed_copy(_CACHE / version, base / version) for version in _SHIPPED_VERSIONS
    }


@pytest.fixture
def use_root(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[Path], None]]:
    def select(root: Path) -> None:
        schema_loader._reset_for_tests()
        monkeypatch.setattr(
            schema_loader,
            "_resolve_schema_root",
            lambda bundle_key=None: schema_loader._SchemaRoot(root),
        )

    yield select
    schema_loader._reset_for_tests()


@pytest.mark.parametrize("version", _SHIPPED_VERSIONS)
def test_pack_holds_every_runtime_projection(packed_roots: dict[str, Path], version: str) -> None:
    pack = ProjectionPack.read(packed_roots[version] / PACK_FILENAME)
    expected = projection_files(_CACHE / version)
    assert pack.names() == expected
    assert expected, "every shipped version has bundled task schemas"
    for name in expected[:: max(1, len(expected) // 25)]:
        assert json.dumps(pack.document(name)) == json.dumps(
            json.loads((_CACHE / version / name).read_text())
        )
    assert not (packed_roots[version] / "bundled").exists()
    assert not (packed_roots[version] / "mcp").exists()


def test_pack_documents_are_independent(packed_roots: dict[str, Path]) -> None:
    pack = ProjectionPack.read(packed_roots["3.3"] / PACK_FILENAME)
    name = next(n for n in pack.names() if n.endswith("get-products-response.json"))
    first = pack.document(name)
    first["properties"].clear()
    assert pack.document(name)["properties"]


def test_pack_refuses_a_missing_document(packed_roots: dict[str, Path]) -> None:
    pack = ProjectionPack.read(packed_roots["3.0"] / PACK_FILENAME)
    with pytest.raises(FileNotFoundError):
        pack.document("bundled/media-buy/no-such-request.json")


def test_pack_refuses_the_reserved_key(tmp_path: Path) -> None:
    (tmp_path / "bundled").mkdir()
    (tmp_path / "bundled" / "x-request.json").write_text(json.dumps({SENTINEL: 1}))
    with pytest.raises(ValueError, match="reserved pack key"):
        build_pack(tmp_path)


def test_pack_preserves_key_order_and_number_types(tmp_path: Path) -> None:
    shared = {"type": "object", "description": "d" * 200, "properties": {"b": {}, "a": {}}}
    document = {"z": 1.0, "a": [shared, shared, 2], "m": {"shared": shared}}
    (tmp_path / "bundled").mkdir()
    (tmp_path / "bundled" / "x-request.json").write_text(json.dumps(document))
    pack = ProjectionPack(build_pack(tmp_path).decode("utf-8"))
    assert json.dumps(pack.document("bundled/x-request.json")) == json.dumps(document)


def test_only_the_production_mcp_profile_is_shipped() -> None:
    assert is_runtime_projection("bundled/media-buy/get-products-request.json")
    assert is_runtime_projection(
        "mcp/2026-07-28/profiles/production/media-buy/get-products-request.json"
    )
    assert not is_runtime_projection("mcp/2026-07-28/media-buy/get-products-request.json")
    assert not is_runtime_projection(
        "mcp/2026-07-28/profiles/creative/media-buy/get-products-request.json"
    )
    assert not is_runtime_projection("core/product.json")
    assert not is_runtime_projection("bundled/README.md")


def _loader_answers(version: str) -> dict[str, Any]:
    answers: dict[str, Any] = {
        "keys": schema_loader.list_validator_keys(version=version),
        "release": schema_loader.get_bundle_adcp_version(version=version),
    }
    for key in answers["keys"]:
        tool, direction = key.split("::")
        answers[f"{key}:schema"] = schema_loader.get_schema(tool, direction, version=version)
        answers[f"{key}:portable"] = schema_loader.get_portable_schema(
            tool, direction, version=version
        )
        if direction in ("request", "sync"):
            answers[f"{key}:mcp"] = schema_loader.get_mcp_schema(tool, direction, version=version)
            answers[f"{key}:url"] = schema_loader.get_schema_url(tool, direction, version=version)
        validator = schema_loader.get_validator(tool, direction, version=version)
        assert validator is not None
        answers[f"{key}:errors"] = sorted(
            (list(error.absolute_path), error.message, list(error.absolute_schema_path))
            for error in validator.iter_errors({})
        )
    return answers


@pytest.mark.parametrize("version", _PARITY_VERSIONS)
def test_packed_root_matches_expanded_root(
    packed_roots: dict[str, Path], use_root: Callable[[Path], None], version: str
) -> None:
    use_root(_CACHE / version)
    expanded = _loader_answers(version)
    use_root(packed_roots[version])
    state = schema_loader._ensure_state(version)
    assert state is not None and not state.root.bundled.is_dir()
    packed = _loader_answers(version)
    assert packed["keys"] == expanded["keys"]
    assert any(key.endswith(":mcp") for key in packed) or version == "3.0"
    for key, value in expanded.items():
        assert json.dumps(packed[key]) == json.dumps(value), key


def test_packed_root_is_found_without_expanded_projections(
    packed_roots: dict[str, Path], tmp_path: Path
) -> None:
    root = schema_loader._SchemaRoot(packed_roots["3.3"])
    assert root.exists()
    assert root.projection_files("bundled")
    mcp_files = root.projection_files("mcp")
    assert mcp_files
    assert all({"profiles", "production"} <= set(path.parts) for path in mcp_files)
    assert not schema_loader._SchemaRoot(tmp_path).exists()


def _write(root: Path, relative: str, document: Any) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document))


@pytest.mark.parametrize(
    "reference",
    [
        "https://adcontextprotocol.org/schemas/3.3.0/mcp/2026-07-28/profiles/creative/x.json",
        "/schemas/3.3.0/bundled/media-buy/missing-response.json",
        "../../creative/x.json#/$defs/a",
    ],
)
def test_pack_refuses_a_reference_to_an_unpacked_projection(tmp_path: Path, reference: str) -> None:
    _write(
        tmp_path,
        "mcp/2026-07-28/profiles/production/media-buy/x-request.json",
        {"properties": {"a": {"$ref": reference}}},
    )
    _write(tmp_path, "mcp/2026-07-28/profiles/creative/x.json", {"type": "string"})
    _write(tmp_path, "bundled/media-buy/x-request.json", {"type": "object"})
    with pytest.raises(ValueError, match="projection missing from the pack"):
        build_pack(tmp_path)


def test_pack_accepts_references_inside_the_pack_and_to_modular_schemas(tmp_path: Path) -> None:
    production = "mcp/2026-07-28/profiles/production"
    _write(tmp_path, f"{production}/core/shared.json", {"type": "string"})
    _write(
        tmp_path,
        f"{production}/media-buy/x-request.json",
        {
            "properties": {
                "packed": {
                    "$ref": f"https://adcontextprotocol.org/schemas/3.3.0/{production}/core/shared.json"
                },
                "relative": {"$ref": "../core/shared.json#/type"},
                "modular": {"$ref": "/schemas/3.3.0/core/context.json"},
                "outside": {"$ref": "https://example.com/schema.json"},
                "local": {"$ref": "#/properties/packed"},
            }
        },
    )
    pack = ProjectionPack(build_pack(tmp_path).decode("utf-8"))
    assert f"{production}/core/shared.json" in pack


@pytest.mark.slow
def test_built_wheel_serves_validators_and_mcp_schemas(tmp_path: Path) -> None:
    """A wheel built by setup.py's build_py answers loader calls from its packs."""
    import os
    import subprocess
    import sys
    import zipfile

    repository = Path(__file__).resolve().parent.parent
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    dist = tmp_path / "dist"
    subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--outdir", str(dist)],
        cwd=repository,
        env=env,
        check=True,
        capture_output=True,
        timeout=900,
    )
    wheel = next(dist.glob("*.whl"))
    installed = tmp_path / "installed"
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(installed)
    schemas = installed / "adcp" / "_schemas"
    for version in _SHIPPED_VERSIONS:
        assert (schemas / version / PACK_FILENAME).is_file()
        assert not (schemas / version / "bundled").exists()
        assert not (schemas / version / "mcp").exists()
    probe = (
        "import adcp, json\n"
        "from adcp.validation import schema_loader as s\n"
        "state = s._ensure_state(None)\n"
        "print(json.dumps([adcp.__file__, str(state.root.root),\n"
        "  s.get_validator('get_products', 'request') is not None,\n"
        "  s.get_mcp_schema('get_products', 'request') is not None]))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=tmp_path,
        env={**env, "PYTHONPATH": str(installed)},
        check=True,
        capture_output=True,
        text=True,
    )
    module_file, root, has_validator, has_mcp_schema = json.loads(result.stdout.splitlines()[-1])
    assert Path(module_file).is_relative_to(installed)
    assert Path(root).is_relative_to(schemas)
    assert has_validator and has_mcp_schema
