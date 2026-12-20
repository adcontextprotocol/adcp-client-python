"""Revision coverage classifies flight exclusions without editing obligations."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from adcp.reporting.ledger.coverage import (
    ReportingCoverageRecord,
    build_reporting_coverage,
    revision_reporting_coverage,
)
from adcp.reporting.ledger.package_roster import (
    CompletePackageRoster,
    MissingHistoricalPackageRoster,
    PerMediaBuyPackageRoster,
    UnsupportedMediaBuyRoster,
)
from adcp.reporting.ledger.producer import revision_content_sha256
from adcp.reporting.ledger.status import _revision_to_wire
from adcp.reporting.ledger.store import (
    InMemoryReportingLedgerStore,
    LedgerConflictError,
    validate_revision_coverage,
)
from adcp.reporting.source import MediaBuyConstituentV1, PackageItemConstituentV1

from ._generation_support import configuration, obligation_for, revision_for


def _manifest(*items, observed_at):
    return SimpleNamespace(coverage=SimpleNamespace(constituents=items), observed_at=observed_at)


def _evidence(constituent, status):
    return SimpleNamespace(
        constituent=constituent, constituent_id=constituent.constituent_id, status=status
    )


def test_not_owed_buy_reclassifies_only_the_revision() -> None:
    obligation = obligation_for(configuration())
    constituent = MediaBuyConstituentV1(
        constituent_id="constituent-1",
        media_buy_id=obligation.media_buy_ids[0],
        product_id="product-1",
    )
    coverage = revision_reporting_coverage(
        obligation, _manifest(_evidence(constituent, "not_owed"), observed_at=obligation.period.end)
    )
    assert coverage.status == "full"
    assert coverage.not_owed_media_buy_ids == obligation.media_buy_ids
    assert coverage.fully_covered_media_buy_ids == ()
    revision, _ = revision_for(obligation)
    assert _revision_to_wire(revision, obligation)["coverage"][
        "fully_covered_media_buy_ids"
    ] == list(obligation.media_buy_ids)
    published = _revision_to_wire(replace(revision, coverage=coverage), obligation)
    assert published["coverage"]["not_owed_media_buy_ids"] == list(obligation.media_buy_ids)
    assert "not_owed_media_buy_ids" not in _revision_to_wire(revision, obligation)["coverage"]


def test_package_not_owed_uses_frozen_per_buy_roster() -> None:
    config = replace(configuration(), media_buy_ids=("mb_1", "mb_2"))
    obligation = obligation_for(config)
    frozen = build_reporting_coverage(
        obligation.media_buy_ids,
        PerMediaBuyPackageRoster(
            {"mb_1": CompletePackageRoster(("p1",)), "mb_2": CompletePackageRoster(("p2",))}
        ),
        obligation.scope_resolved_at,
    )
    obligation = replace(obligation, package_ids=frozen.package_ids, coverage=frozen)
    manifest = _manifest(
        _evidence(
            PackageItemConstituentV1(constituent_id="c1", product_id="product-1", package_id="p1"),
            "not_owed",
        ),
        _evidence(
            PackageItemConstituentV1(constituent_id="c2", product_id="product-2", package_id="p2"),
            "present",
        ),
        observed_at=obligation.period.end,
    )
    retained = ReportingCoverageRecord.from_wire(frozen.to_storage_wire())
    assert retained.package_media_buy_ids == (("p1", "mb_1"), ("p2", "mb_2"))
    revised = revision_reporting_coverage(replace(obligation, coverage=retained), manifest)
    assert revised.not_owed_media_buy_ids == ("mb_1",)
    assert revised.not_owed_package_ids == ("p1",)
    assert revised.fully_covered_media_buy_ids == ("mb_2",)
    assert revised.covered_package_ids == ("p2",)
    assert frozen.to_wire()["covered_package_ids"] == ["p1", "p2"]


def test_unattributed_package_exclusion_is_rejected() -> None:
    config = replace(configuration(), media_buy_ids=("mb_1", "mb_2"))
    obligation = obligation_for(config)
    frozen = build_reporting_coverage(
        obligation.media_buy_ids, CompletePackageRoster(("p1",)), obligation.scope_resolved_at
    )
    assert frozen.package_media_buy_ids == ()
    obligation = replace(obligation, package_ids=frozen.package_ids, coverage=frozen)
    manifest = _manifest(
        _evidence(
            PackageItemConstituentV1(constituent_id="c1", product_id="product-1", package_id="p1"),
            "not_owed",
        ),
        observed_at=obligation.period.end,
    )
    with pytest.raises(ValueError, match="frozen media-buy attribution"):
        revision_reporting_coverage(obligation, manifest)


def test_shared_package_exclusion_is_rejected() -> None:
    config = replace(configuration(), media_buy_ids=("mb_1", "mb_2"))
    obligation = obligation_for(config)
    frozen = build_reporting_coverage(
        obligation.media_buy_ids,
        PerMediaBuyPackageRoster(
            {"mb_1": CompletePackageRoster(("p1",)), "mb_2": CompletePackageRoster(("p1",))}
        ),
        obligation.scope_resolved_at,
    )
    obligation = replace(obligation, package_ids=frozen.package_ids, coverage=frozen)
    manifest = _manifest(
        _evidence(
            PackageItemConstituentV1(constituent_id="c1", product_id="product-1", package_id="p1"),
            "not_owed",
        ),
        observed_at=obligation.period.end,
    )
    with pytest.raises(ValueError, match="unambiguous media-buy attribution"):
        revision_reporting_coverage(obligation, manifest)


@pytest.mark.parametrize(
    ("remaining", "status"),
    [
        (MissingHistoricalPackageRoster(), "unknown"),
        (UnsupportedMediaBuyRoster("offering_unsupported", ("p2",)), "none"),
    ],
)
def test_revision_status_ignores_excluded_buy_and_package(remaining, status) -> None:
    obligation = obligation_for(replace(configuration(), media_buy_ids=("mb_1", "mb_2")))
    frozen = build_reporting_coverage(
        obligation.media_buy_ids,
        PerMediaBuyPackageRoster({"mb_1": CompletePackageRoster(("p1",)), "mb_2": remaining}),
        obligation.scope_resolved_at,
    )
    obligation = replace(
        obligation, package_ids=frozen.package_ids, coverage=frozen, coverage_status="partial"
    )
    manifest = _manifest(
        _evidence(
            PackageItemConstituentV1(constituent_id="c1", product_id="product-1", package_id="p1"),
            "not_owed",
        ),
        observed_at=obligation.period.end,
    )
    coverage = revision_reporting_coverage(obligation, manifest)
    assert coverage.status == status
    assert coverage.not_owed_media_buy_ids == ("mb_1",)
    assert coverage.not_owed_package_ids == ("p1",)
    revision, _ = revision_for(obligation)
    revision = replace(revision, coverage=coverage, row_count=0, control_totals=())
    validate_revision_coverage(obligation, revision, [])
    with pytest.raises(LedgerConflictError, match="cannot contribute"):
        validate_revision_coverage(obligation, revision, [{"package_id": "p1"}])
    with pytest.raises(ValueError, match="status contradicts"):
        replace(coverage, status="partial")


def test_exemptions_only_apply_to_revisions() -> None:
    obligation = obligation_for(configuration())
    coverage = ReportingCoverageRecord(
        status="full",
        evaluated_at=obligation.period.end,
        media_buy_ids=obligation.media_buy_ids,
        not_owed_media_buy_ids=obligation.media_buy_ids,
    )
    with pytest.raises(ValueError, match="obligation coverage"):
        replace(obligation, coverage=coverage)


async def test_not_owed_revision_identity_cannot_replay_as_measured() -> None:
    ledger = InMemoryReportingLedgerStore()
    config = configuration()
    await ledger.put_configuration(config)
    obligation = obligation_for(config)
    await ledger.commit_obligation(obligation)
    frozen = build_reporting_coverage(obligation.media_buy_ids, None, obligation.scope_resolved_at)
    not_owed = replace(
        frozen,
        evaluated_at=obligation.period.end,
        fully_covered_media_buy_ids=(),
        not_owed_media_buy_ids=obligation.media_buy_ids,
    )
    revision, _ = revision_for(obligation)
    revision = replace(
        revision,
        row_count=0,
        control_totals=(),
        revision_content_sha256=revision_content_sha256(
            reporting_revision_id=revision.reporting_revision_id,
            row_count=0,
            control_totals=(),
            reporting_rows=[],
        ),
        coverage=not_owed,
    )
    assert await ledger.commit_revision(revision, []) == revision
    assert await ledger.commit_revision(revision, []) == revision
    with pytest.raises(LedgerConflictError, match="different content"):
        await ledger.commit_revision(replace(revision, coverage=frozen), [])
