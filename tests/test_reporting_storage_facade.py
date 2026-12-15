"""One storage decision: ``memory_storage()`` / ``postgres_storage(...)`` (AdCP 3.3)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from adcp.reporting import SubscriptionOptions
from adcp.reporting.service import ReliableReportingConfigurationError, ReliableReportingService
from adcp.storage import ReportingStorage, memory_storage
from tests.test_reliable_reporting_service import DEFINITION
from tests.test_reporting_subscription_managed import (
    OFFERING,
    START,
    SUBSCRIPTION,
    Seller,
    _ByBuySource,
    _context,
    _ctx,
)


def _service(storage: ReportingStorage, **kwargs) -> ReliableReportingService:
    from adcp.reporting.testing import DeterministicReportingClock

    service = ReliableReportingService(
        storage=storage,
        account_context=_context,
        clock=DeterministicReportingClock(START),
        read_jitter_window=timedelta(0),
        subscriptions=SubscriptionOptions(definitions={OFFERING["offering_id"]: DEFINITION}),
        **kwargs,
    )
    service.sources.register("gam", _ByBuySource(), capability_offerings=[OFFERING])
    return service


def test_memory_storage_is_process_local() -> None:
    storage = memory_storage()
    assert storage.durability == "process-local" and not storage.durable
    assert storage.check_schema is None and storage.close is None


@pytest.mark.asyncio
async def test_one_storage_object_backs_every_store() -> None:
    storage = memory_storage()
    service = _service(storage)
    platform = service.install(Seller())
    assert service.store is storage.ledger
    response = await platform.sync_principal(
        {
            "idempotency_key": "storage-facade-key-0001",
            "configuration": {"reporting_subscriptions": [SUBSCRIPTION]},
        },
        _ctx(),
    )
    assert response.result.kind == "applied"
    # The principal record and the engine state live in the storage's stores.
    assert await storage.principals.get(_ctx().caller_identity) is not None
    assert await storage.subscriptions.list_principals() == [_ctx().caller_identity]
    await service.run_worker()


@pytest.mark.asyncio
async def test_process_local_storage_is_refused_in_production(monkeypatch) -> None:
    monkeypatch.setattr("adcp.storage.development_environment", lambda: False)
    service = _service(memory_storage())
    service.install(Seller())
    with pytest.raises(ReliableReportingConfigurationError) as refused:
        await service.initialize()
    error = refused.value
    assert error.code == "REPORTING_STORAGE_NOT_DURABLE" and error.recovery == "correctable"
    assert "postgres_storage" in str(error) and "ADCP_ENV=development" in str(error)


@pytest.mark.asyncio
async def test_in_memory_stores_without_storage_are_refused_too(monkeypatch) -> None:
    monkeypatch.setattr("adcp.storage.development_environment", lambda: False)
    service = ReliableReportingService.memory(
        account_context=_context,
        subscriptions=SubscriptionOptions(definitions={OFFERING["offering_id"]: DEFINITION}),
    )
    service.sources.register("gam", _ByBuySource(), capability_offerings=[OFFERING])
    service.install(Seller())
    with pytest.raises(ReliableReportingConfigurationError) as refused:
        await service.initialize()
    assert refused.value.code == "REPORTING_STORAGE_NOT_DURABLE"
    assert "the reporting ledger" in str(refused.value)


@pytest.mark.parametrize("env", ["development", "test"])
def test_adcp_env_allows_process_local_storage(monkeypatch, env: str) -> None:
    import sys

    from adcp.storage import development_environment

    monkeypatch.setenv("ADCP_ENV", env)
    assert development_environment()
    monkeypatch.setenv("ADCP_ENV", "production")
    monkeypatch.delitem(sys.modules, "pytest")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    assert not development_environment()


def test_storage_and_store_are_exclusive() -> None:
    storage = memory_storage()
    with pytest.raises(ReliableReportingConfigurationError, match="not both"):
        ReliableReportingService(storage=storage, store=storage.ledger, account_context=_context)
    with pytest.raises(ReliableReportingConfigurationError, match="storage="):
        ReliableReportingService(account_context=_context)


def test_migrations_are_numbered_files_with_their_upgrade_notes() -> None:
    pytest.importorskip("adcp_reporting_storage")
    from adcp_reporting_storage.migrations import MigrationStatus, describe, migrations

    shipped = migrations()
    assert [item.version for item in shipped] == [
        "0001",
        "0002",
        "0003",
        "0004",
        "0005",
        "0006",
        "0007",
        "0008",
        "0009",
        "0010",
        "0011",
        "0012",
        "0013",
    ]
    widened, offerings, contract, events = shipped[1], shipped[5], shipped[6], shipped[7]
    scope = shipped[8]
    assert widened.name == "reporting_subscription_generations"
    assert widened.includes == ("ledger/reporting_ledger_account_generations.sql",)
    assert offerings.name == "reporting_status_checkpoint_offerings"
    assert offerings.includes == ("ledger/reporting_status_checkpoint_offerings.sql",)
    # Expand (#1856): rolling-deploy safe, so no upgrade needs stopped workers ...
    for item in (widened, offerings):
        assert "Rolling-deploy safe" in item.description
    assert not any(item.stopped_worker for item in shipped)
    assert shipped[-2].name == "reporting_status_walks"
    assert shipped[-2].additive
    assert shipped[-1].name == "reporting_adjustment_media_buy_deltas"
    assert shipped[-1].includes == ("ledger/reporting_ledger_reconciliation.sql",)
    assert shipped[-1].additive and not shipped[-1].stopped_worker
    # ... and the contract step runs only on request, once earlier releases stopped.
    assert contract.name == "reporting_contract_generation_keys" and contract.contract
    assert contract.includes == (
        # Completes the expand of status tables an earlier release created late.
        "ledger/reporting_status_checkpoint_offerings.sql",
        "ledger/reporting_ledger_contract.sql",
        "ledger/reporting_ledger_reconciliation.sql",
        "ledger/reporting_status_checkpoint_offerings.sql",
    )
    assert "python -m adcp migrate --contract" in contract.description
    assert [item.version for item in shipped if item.contract] == ["0007"]
    # The issue-event outbox (#1258) is additive: applied even while 0007 waits.
    assert events.name == "reporting_issue_events" and events.additive and not events.contract
    assert events.includes == ("ledger/reporting_issue_events.sql",)
    # The configuration scope mode is one defaulted column: additive too.
    assert scope.name == "reporting_all_media_buys" and scope.additive
    assert scope.includes == ("ledger/reporting_ledger.sql",)
    assert shipped[9].name == "reporting_finality_evidence"
    assert shipped[9].additive and not shipped[9].contract and not shipped[9].stopped_worker
    assert shipped[10].name == "reporting_data_through_precision"
    assert shipped[10].includes == ("ledger/reporting_ledger_data_through_precision.sql",)
    assert [item.version for item in shipped if item.additive] == [
        "0008",
        "0009",
        "0010",
        "0011",
        "0012",
        "0013",
    ]
    for item in shipped:
        assert item.statements(), item.version  # every include resolves
    lines = describe([MigrationStatus(item, None) for item in shipped])
    assert lines[1] == "0002 reporting_subscription_generations: pending"
    assert lines[6] == (
        "0007 reporting_contract_generation_keys: pending  [contract: run once every "
        "earlier-release reporting process has stopped: python -m adcp migrate --contract]"
    )


def test_an_unknown_upgrade_header_is_refused() -> None:
    pytest.importorskip("adcp_reporting_storage")
    from adcp_reporting_storage.migrations import _parse

    with pytest.raises(ValueError, match="unknown upgrade"):
        _parse("0009_x.sql", "-- adcp-migration: 0009 x\n-- adcp-upgrade: contracted\n")
    assert _parse("0009_x.sql", "-- adcp-migration: 0009 x\n-- adcp-upgrade: contract\n").contract
    assert _parse("0009_x.sql", "-- adcp-migration: 0009 x\n-- adcp-upgrade: additive\n").additive


def test_a_held_contract_step_lets_only_the_additive_migrations_after_it_through() -> None:
    pytest.importorskip("adcp_reporting_storage")
    from adcp_reporting_storage.migrations import Migration, _past_held_contract

    def step(version: str, *, contract: bool = False, additive: bool = False) -> Migration:
        return Migration(version, f"m{version}", False, (), "", "", contract, additive)

    pending = [
        step("0006"),
        step("0007", contract=True),
        step("0008", additive=True),
        step("0009"),
        step("0010", additive=True),
    ]
    # 0009 may depend on the contract, so the walk stops there; 0010 waits behind it.
    assert [item.version for item in _past_held_contract(pending)] == ["0006", "0008"]
    assert [item.version for item in _past_held_contract(pending[:2])] == ["0006"]
    # A second contract step is not additive either: nothing after it is planned,
    # exactly as migrate() stops there.
    second = [*pending[:3], step("0009", contract=True), step("0010", additive=True)]
    assert [item.version for item in _past_held_contract(second)] == ["0006", "0008"]


def test_only_the_uncontracted_check_is_the_contract_refusal() -> None:
    pytest.importorskip("adcp_reporting_storage")
    from types import SimpleNamespace

    from adcp_reporting_storage.migrations import (
        ReportingUpgradeNotContractedError,
        upgrade_not_contracted_error,
    )

    from adcp.reporting.ledger.store import LedgerConflictError

    class _Error(Exception):
        def __init__(self, sqlstate: str, constraint: str | None) -> None:
            super().__init__(sqlstate)
            self.sqlstate = sqlstate
            self.diag = SimpleNamespace(constraint_name=constraint)

    refused = upgrade_not_contracted_error(_Error("23514", "reporting_configurations_uncontracted"))
    assert isinstance(refused, ReportingUpgradeNotContractedError)
    assert isinstance(refused, LedgerConflictError)  # handled like every ledger conflict
    assert refused.code == "REPORTING_UPGRADE_NOT_CONTRACTED"
    assert "python -m adcp migrate --contract" in str(refused)
    assert upgrade_not_contracted_error(_Error("23514", "reporting_obligations_check")) is None
    assert upgrade_not_contracted_error(_Error("23505", "x_uncontracted")) is None
    assert upgrade_not_contracted_error(ValueError("no sqlstate")) is None


def test_migrate_cli_requires_a_database(capsys) -> None:
    from adcp_reporting_storage.migrations.cli import main

    with pytest.raises(SystemExit):
        main(["--status", "--dsn", ""])
    assert "DATABASE_URL" in capsys.readouterr().err


def test_python_m_adcp_migrate_dispatches_to_the_storage_distribution(monkeypatch, capsys) -> None:
    pytest.importorskip("adcp_reporting_storage")
    import sys

    from adcp.__main__ import main

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ADCP_DATABASE_URL", raising=False)
    monkeypatch.setattr(sys, "argv", ["adcp", "migrate", "--status"])
    with pytest.raises(SystemExit):
        main()
    assert "DATABASE_URL" in capsys.readouterr().err


def test_postgres_storage_resolves_through_the_entry_point() -> None:
    pytest.importorskip("adcp_reporting_storage")
    from adcp_reporting_storage.storage import postgres_storage as direct

    from adcp.storage import _plugin

    assert _plugin("adcp.storage", "postgres") is direct


# -- the storage contract shared with adcp-reporting-storage (#1763) ---------


def test_storage_declares_the_contract_adcp_reads_with() -> None:
    pytest.importorskip("adcp_reporting_storage")
    import adcp_reporting_storage
    from adcp_reporting_storage.contract import STORAGE_CONTRACT, adcp_storage_contract

    assert adcp_reporting_storage.STORAGE_CONTRACT == STORAGE_CONTRACT == 6
    assert adcp_storage_contract() == STORAGE_CONTRACT
    adcp_reporting_storage.require_adcp_contract()  # the workspace pair agrees


def test_storage_classifies_an_adcp_without_a_declared_contract_by_its_columns(
    monkeypatch,
) -> None:
    """adcp 10.0.0b4/b5 declare nothing; their column lists name the contract."""
    pytest.importorskip("adcp_reporting_storage")
    import sys

    from adcp_reporting_storage.contract import adcp_storage_contract

    from adcp.reporting.ledger import _record_rows

    monkeypatch.setitem(sys.modules, "adcp.reporting.ledger.storage_contract", None)
    assert adcp_storage_contract() == 2
    monkeypatch.setattr(
        _record_rows,
        "_OBLIGATION_COLUMNS",
        _record_rows._OBLIGATION_COLUMNS.replace(", offering_id", ""),
    )
    assert adcp_storage_contract() == 1  # 9.x and 10.0.0b0-b3


def test_a_postgres_store_refuses_an_adcp_of_another_contract(monkeypatch) -> None:
    pytest.importorskip("adcp_reporting_storage")
    pytest.importorskip("psycopg_pool")
    from adcp_reporting_storage import contract
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    from adcp.reporting import ReliableReportingConfigurationError

    assert PgReportingLedgerStore.storage_contract == contract.STORAGE_CONTRACT
    monkeypatch.setattr(contract, "adcp_storage_contract", lambda: 1)
    with pytest.raises(ReliableReportingConfigurationError) as refused:
        PgReportingLedgerStore(pool=object())
    error = refused.value
    assert error.code == "REPORTING_SCHEMA_BEHIND" and error.recovery == "correctable"
    assert error.config_field == "adcp-reporting-storage"
    assert "storage contract 1" in str(error) and "implements contract 6" in str(error)
    assert "Install adcp 10.4.4 or later" in str(error)
    assert "adcp-reporting-storage 0.2.0b0 with this adcp" in str(error)
    monkeypatch.setattr(contract, "adcp_storage_contract", lambda: 7)
    with pytest.raises(ReliableReportingConfigurationError, match="newer than"):
        PgReportingLedgerStore(pool=object())


def test_a_contract_four_adcp_is_directed_to_the_last_compatible_storage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pytest.importorskip("adcp_reporting_storage")
    pytest.importorskip("psycopg_pool")
    from adcp_reporting_storage import contract
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    from adcp.reporting import ReliableReportingConfigurationError

    monkeypatch.setattr(contract, "adcp_storage_contract", lambda: 4)
    with pytest.raises(ReliableReportingConfigurationError) as refused:
        PgReportingLedgerStore(pool=object())
    assert "adcp-reporting-storage 0.2.0b12 with this adcp" in str(refused.value)
