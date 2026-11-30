"""The reporting lock order: status tables before every other reporting table."""

from __future__ import annotations

import pytest

pytest.importorskip("psycopg")

from adcp_reporting_storage._schema_install import STATUS_TABLES, lock_rank  # noqa: E402


def test_status_tables_rank_before_every_other_reporting_table() -> None:
    names = [
        "adcp_reporting_owed_set_progress",
        "reporting_configurations",
        "reporting_status_scope_checkpoints",
        "reporting_issue_waiver_bindings",
        "reporting_status_dirty",
        "reporting_status_accounts",
    ]
    assert sorted(names, key=lock_rank) == [
        "reporting_issue_waiver_bindings",
        "reporting_status_accounts",
        "reporting_status_scope_checkpoints",
        "adcp_reporting_owed_set_progress",
        "reporting_configurations",
        # An A/B ledger table, written by every ledger commit: not a status table.
        "reporting_status_dirty",
    ]
    assert "reporting_status_accounts" in STATUS_TABLES
    assert "reporting_status_dirty" not in STATUS_TABLES


@pytest.mark.parametrize("owned", [False, True])
def test_empty_ledger_replacement_locks_status_tables_first(owned: bool) -> None:
    from adcp_reporting_storage.migration import _replacement_steps
    from psycopg import sql

    steps = _replacement_steps(sql, owned=owned)
    next(steps)  # SHOW transaction_isolation
    steps.send([("read committed",)])  # -> the schema lock
    steps.send([])  # -> current_schema()
    steps.send([("reporting",)])  # -> reporting_configurations' columns
    # An owned surface has consumer_id; a legacy one does not.
    steps.send([("consumer_id",)] if owned else [("account_id",)])  # -> the tables
    statement = steps.send(
        [
            (1, "adcp_reporting_owed_set_progress", "r"),
            (2, "reporting_configurations", "r"),
            (3, "reporting_issue_waiver_bindings", "r"),
            (4, "reporting_status_accounts", "r"),
        ]
    )
    # A bounded lock_timeout first, so no request sits in the lock queue.
    assert "lock_timeout" in str(statement.query)
    statement = steps.send([])
    locked = []
    while "LOCK TABLE" in repr(statement.query):
        locked.append(repr(statement.query).split("Identifier(")[1].split(")")[0])
        statement = steps.send([])
    assert locked == [
        "'reporting', 'reporting_issue_waiver_bindings'",
        "'reporting', 'reporting_status_accounts'",
        "'reporting', 'adcp_reporting_owed_set_progress'",
        "'reporting', 'reporting_configurations'",
    ]
