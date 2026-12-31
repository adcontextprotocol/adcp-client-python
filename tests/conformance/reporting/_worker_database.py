from __future__ import annotations

import os
import secrets

import pytest

DATABASE_PER_WORKER = "ADCP_PG_DATABASE_PER_WORKER"


def pytest_configure(config: pytest.Config) -> None:
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    url = os.environ.get("ADCP_PG_TEST_URL")
    if not (worker and url and os.environ.get(DATABASE_PER_WORKER)):
        return
    from psycopg import connect, sql
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    database = f"{conninfo_to_dict(url).get('dbname')}_{worker}_{secrets.token_hex(4)}"
    name = sql.Identifier(database)
    with connect(url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(name))

    def drop() -> None:
        with connect(url, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(name))

    config.add_cleanup(drop)
    os.environ["ADCP_PG_TEST_URL"] = make_conninfo(url, dbname=database)
