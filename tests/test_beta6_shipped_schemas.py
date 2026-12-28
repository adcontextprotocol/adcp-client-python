from __future__ import annotations

import shutil
import subprocess
import sys
import textwrap
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urldefrag, urljoin

import pytest
from jsonschema import Draft7Validator

from adcp.validation import schema_loader
from scripts.ci.check_distribution_size import BETA6_BUNDLE, beta6_files

SOURCE_TREE = Path(__file__).resolve().parents[1] / "schemas" / "cache" / BETA6_BUNDLE
PIN = "3.2-beta.6"
ASSERTIONS = frozenset(Draft7Validator.VALIDATORS) | {"then", "else"}
NAMED_SCHEMAS = {"properties", "patternProperties", "dependencies"}
UNORDERED = {"required", "enum", "type"}

BUILD_EVERY_TYPE = """
    import sys
    from pathlib import Path

    from adcp.validation import schema_loader

    tree = Path(sys.argv[1])
    resolve = schema_loader._resolve_schema_root
    schema_loader._resolve_schema_root = lambda key=None: (
        schema_loader._SchemaRoot(tree) if key == tree.name else resolve(key)
    )

    import adcp.types.v32 as models
    import adcp.types.versioned_bases.v32 as bases

    for module in (models, bases):
        for name in module.__all__:
            getattr(module, name)
    assert schema_loader._states[tree.name].root.root == tree
"""


@pytest.fixture(scope="module")
def shipped_tree(tmp_path_factory: pytest.TempPathFactory) -> Path:
    tree = tmp_path_factory.mktemp("shipped") / BETA6_BUNDLE
    for name in beta6_files():
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCE_TREE / name, tree / name)
    return tree


@pytest.fixture(autouse=True)
def isolated_loader() -> Iterator[None]:
    schema_loader._reset_for_tests()
    yield
    schema_loader._reset_for_tests()


def load_from(monkeypatch: pytest.MonkeyPatch, tree: Path) -> dict[str, tuple[Any, Any, Any]]:
    resolve = schema_loader._resolve_schema_root
    with monkeypatch.context() as patch:
        patch.setattr(
            schema_loader,
            "_resolve_schema_root",
            lambda key=None: (
                schema_loader._SchemaRoot(tree) if key == BETA6_BUNDLE else resolve(key)
            ),
        )
        schema_loader._reset_for_tests()
        loaded = {}
        for key in schema_loader.list_validator_keys(version=PIN):
            tool, direction = key.split("::")
            validator = schema_loader.get_validator(tool, direction, version=PIN)
            portable = schema_loader.get_portable_schema(tool, direction, version=PIN)
            assert validator is not None and portable is not None, key
            transport = None
            if direction in ("request", "sync"):
                transport = schema_loader.get_mcp_schema(tool, direction, version=PIN)
                assert transport is not None, key
            loaded[key] = (validator, portable, transport)
    return loaded


def dereference(validator: Any, node: Any, base: str) -> tuple[Any, str]:
    while isinstance(node, dict) and "$ref" in node:
        url = urljoin(base, node["$ref"])
        node = validator.resolver.resolve_from_url(url)
        base = urldefrag(url)[0]
    return node, base


def subschemas(keyword: str, left: Any, right: Any) -> list[tuple[str, Any, Any]] | None:
    if keyword in NAMED_SCHEMAS:
        if set(left) != set(right):
            return None
        return [(f"{keyword}/{name}", left[name], right[name]) for name in left]
    if isinstance(left, list) and isinstance(right, list):
        if keyword in UNORDERED:
            return [] if sorted(map(repr, left)) == sorted(map(repr, right)) else None
        if len(left) != len(right):
            return None
        return [(f"{keyword}/{i}", a, b) for i, (a, b) in enumerate(zip(left, right))]
    if isinstance(left, dict) and isinstance(right, dict) and keyword not in ("const", "default"):
        return [(keyword, left, right)]
    return [] if left == right else None


def assertion_difference(left: Any, right: Any) -> str | None:
    pending = [("#", left.schema, left.resolver.base_uri, right.schema, right.resolver.base_uri)]
    compared: set[tuple[int, int]] = set()
    while pending:
        path, a, a_base, b, b_base = pending.pop()
        a, a_base = dereference(left, a, a_base)
        b, b_base = dereference(right, b, b_base)
        if (id(a), id(b)) in compared:
            continue
        compared.add((id(a), id(b)))
        if not isinstance(a, dict) or not isinstance(b, dict):
            if a != b:
                return path
            continue
        keywords = ASSERTIONS & a.keys()
        if keywords != ASSERTIONS & b.keys():
            return path
        for keyword in keywords:
            children = subschemas(keyword, a[keyword], b[keyword])
            if children is None:
                return f"{path}/{keyword}"
            pending += [(f"{path}/{name}", x, a_base, y, b_base) for name, x, y in children]
    return None


def test_shipped_beta6_files_load_like_the_source_bundle(
    shipped_tree: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = load_from(monkeypatch, SOURCE_TREE)
    shipped = load_from(monkeypatch, shipped_tree)

    assert shipped.keys() == source.keys()
    validators = {
        key: difference
        for key in source
        if (difference := assertion_difference(source[key][0], shipped[key][0]))
    }
    assert validators == {}
    assert [key for key in source if source[key][1] != shipped[key][1]] == []
    assert [key for key in source if source[key][2] != shipped[key][2]] == []


def test_shipped_beta6_files_build_every_public_type(shipped_tree: Path) -> None:
    probe = subprocess.run(
        [sys.executable, "-c", textwrap.dedent(BUILD_EVERY_TYPE), str(shipped_tree)],
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert probe.returncode == 0, probe.stderr[-3000:]
