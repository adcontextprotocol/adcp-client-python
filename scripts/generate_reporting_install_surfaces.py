"""Regenerate ``adcp_reporting_storage/ledger/install_surfaces.json``.

Each entry is the exact catalog fingerprint a fresh install of one installer
(under one set of DDL-changing options) produces. ``create_schema()`` skips its
DDL, and takes no lock, when the live catalog matches an entry that covers its
DDL. Run this after changing any DDL file an installer runs::

    ADCP_PG_TEST_URL=postgresql://postgres@localhost:5432/adcp_test \\
        python scripts/generate_reporting_install_surfaces.py

``tests/conformance/reporting/test_reporting_schema_install_locks.py`` fails
until the bundled manifest matches.
"""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

MANIFEST = (
    Path(__file__).resolve().parents[1]
    / "packages/adcp-reporting-storage/src/adcp_reporting_storage/ledger/install_surfaces.json"
)


@asynccontextmanager
async def fresh_pool(url: str) -> AsyncIterator[Any]:
    from psycopg import AsyncConnection, sql
    from psycopg_pool import AsyncConnectionPool

    schema = f"adcp_install_surface_{secrets.token_hex(6)}"
    async with await AsyncConnection.connect(url, autocommit=True) as admin:
        await admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            async with AsyncConnectionPool(
                url,
                kwargs={"options": f"-csearch_path={schema}"},
                min_size=1,
                max_size=4,
                open=False,
            ) as pool:
                await pool.wait(timeout=10)
                yield pool
        finally:
            await admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


async def record(url: str, name: str, factory: Any, options: dict[str, bool]) -> dict[str, Any]:
    """Install one installer into a fresh schema and fingerprint what it created."""
    from adcp_reporting_storage import _schema_install

    plans: list[tuple[str, ...]] = []
    original = _schema_install.install_schema

    async def capture(connection: Any, plan: Any, *args: Any, **kwargs: Any) -> bool:
        plans.append(tuple(plan))
        return await original(connection, plan, *args, **kwargs)

    _schema_install.install_schema = capture  # type: ignore[assignment]
    try:
        async with fresh_pool(url) as pool:
            await factory(pool=pool, **options).create_schema()
            (plan,) = set(plans)
            async with pool.connection() as connection:
                return await _schema_install.surface_record(connection, name, plan)
    finally:
        _schema_install.install_schema = original  # type: ignore[assignment]


async def generate(url: str) -> dict[str, Any]:
    from adcp_reporting_storage._schema_install import OPTIONS, installers, surface_name

    surfaces = [
        await record(url, surface_name(name, options), factory, options)
        for name, factory in installers()
        for options in OPTIONS
    ]
    return {
        "generated_by": "scripts/generate_reporting_install_surfaces.py",
        "surfaces": surfaces,
    }


def main() -> int:
    url = os.environ.get("ADCP_PG_TEST_URL")
    if not url:
        print("set ADCP_PG_TEST_URL to a PostgreSQL database", file=sys.stderr)
        return 2
    manifest = asyncio.run(generate(url))
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"wrote {len(manifest['surfaces'])} install surfaces to {MANIFEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
