"""Snapshot-local projection state must follow the exact visible evidence."""

from dataclasses import replace
from datetime import timedelta

import pytest

from adcp.reporting.ledger.delivery_models import ReportingDeliveryPrincipal
from adcp.reporting.ledger.notification_models import ReportingNotificationError
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    lifecycle_intents,
    with_replay_lifecycles,
)
from adcp.reporting.materializer.capture import private_snapshot

from ._generation_support import NOW, configuration, obligation_for, revision_for
from .test_reporting_notification_outbox import statement

BUYER = ReportingDeliveryPrincipal("acct_a", "buyer")


def visible_snapshot() -> ReportingStatusSnapshot:
    config = configuration()
    obligation = obligation_for(config)
    revision, _ = revision_for(obligation)
    return ReportingStatusSnapshot(
        config.account_id,
        NOW,
        (config,),
        (obligation,),
        (revision,),
        statuses=(statement(obligation),),
        consumer_ids=("buyer",),
        changes=((1, "obligation", obligation.reporting_obligation_id, "buyer"),),
    )


def test_private_snapshot_preserves_exact_visible_boundary() -> None:
    snapshot = visible_snapshot()
    assert not lifecycle_intents(snapshot)
    assert private_snapshot(snapshot, BUYER) is snapshot
    with pytest.raises(ReportingNotificationError, match="private_snapshot_unavailable"):
        private_snapshot(snapshot, ReportingDeliveryPrincipal("acct_b", "buyer"))


@pytest.mark.parametrize("change", ["consumer", "generation", "revision", "status", "sequence"])
def test_visibility_change_discards_projection_state(change: str) -> None:
    expected = visible_snapshot()
    other = configuration(consumer_id="other")
    foreign = obligation_for(other)
    revision, _ = revision_for(foreign)
    if change == "consumer":
        snapshot = replace(expected, consumer_ids=("buyer", "other"))
    elif change == "generation":
        snapshot = replace(
            expected,
            configurations=(*expected.configurations, other),
            obligations=(*expected.obligations, foreign),
        )
    elif change == "revision":
        snapshot = replace(expected, revisions=(*expected.revisions, revision))
    elif change == "status":
        snapshot = replace(expected, statuses=(*expected.statuses, statement(foreign, "other")))
    else:
        snapshot = replace(
            expected, changes=(*expected.changes, (2, "revision", "hidden", "buyer"))
        )
    lifecycle_intents(snapshot)
    visible = private_snapshot(snapshot, BUYER)
    assert visible == expected
    assert visible._index is not snapshot._index
    assert private_snapshot(visible, BUYER) is visible


def test_time_change_discards_projection_state() -> None:
    snapshot = visible_snapshot()
    lifecycle_intents(snapshot)
    moved = replace(snapshot, as_of=NOW + timedelta(seconds=1))
    assert private_snapshot(moved, BUYER)._index is not snapshot._index


def test_equal_records_at_replay_boundary_do_not_share_projection_state() -> None:
    snapshot = visible_snapshot()
    lifecycle_intents(snapshot)
    replay = with_replay_lifecycles(replace(snapshot), snapshot)
    assert replay == snapshot
    assert private_snapshot(replay, BUYER)._index is not snapshot._index


def test_changed_evidence_at_same_time_replans_lifecycle() -> None:
    snapshot = visible_snapshot()
    assert not lifecycle_intents(snapshot)
    status = replace(snapshot.statuses[0], consumer_status="revision_missing")
    changed = replace(snapshot, statuses=(status,))
    visible = private_snapshot(changed, BUYER)
    assert [i.action for i in lifecycle_intents(visible)] == ["ensure_mismatch"]
    assert visible._index is not snapshot._index
    assert not lifecycle_intents(snapshot)


def test_statement_matching_preserves_first_owner_and_all_matches() -> None:
    from adcp.reporting.ledger.status_projection import status_matches_obligation

    snapshot = visible_snapshot()
    first = snapshot.obligations[0]
    second = replace(first, reporting_obligation_id="rpo_second", delivery_config_version=2)
    by_period = replace(snapshot.statuses[0], reporting_obligation_id=None)
    by_both = replace(snapshot.statuses[0], reporting_obligation_id=second.reporting_obligation_id)
    foreign = replace(by_both, account_id="acct_b")
    snapshot = replace(
        snapshot,
        obligations=(first, second),
        statuses=(by_period, by_both, foreign, snapshot.statuses[0]),
    )
    for position, status in enumerate(snapshot.statuses):
        expected = next(
            (o for o in snapshot.obligations if status_matches_obligation(status, o)), None
        )
        assert snapshot._index.owner_at(position) is expected
    for obligation in snapshot.obligations:
        assert snapshot._index.statuses_matching(obligation) == tuple(
            s for s in snapshot.statuses if status_matches_obligation(s, obligation)
        )


def test_open_period_boundary_discards_projection_state() -> None:
    from adcp.reporting.ledger.period_close import bound_to_period_closes

    base = visible_snapshot()
    end = base.obligations[0].period.end
    pending = replace(base.configurations[0], delivery_config_id="pending")
    snapshot = replace(
        base, as_of=end + timedelta(seconds=1), configurations=(*base.configurations, pending)
    )
    lifecycle_intents(snapshot)
    bounded = bound_to_period_closes(private_snapshot(snapshot, BUYER))
    assert bounded.snapshot.as_of == end
    assert not bounded.snapshot.obligations and not bounded.snapshot.revisions
    assert not bounded.snapshot.changes and bounded.changes_through == 0
    assert bounded.snapshot._index is not snapshot._index
