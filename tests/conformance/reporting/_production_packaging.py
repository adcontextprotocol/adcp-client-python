"""Build and inspect actual production distributions; fixtures never alias SDK source."""

import importlib.util as _importlib_util


def _storage_split():
    """True when the adcp on sys.path predates the storage split (#1510).

    Its stores still live in adcp.reporting and the storage package must not
    be used. Evaluated at each import, after the script has set up sys.path.
    """
    return _importlib_util.find_spec("adcp.reporting.ledger.pg") is not None


import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

from .test_reporting_notification_packaging import (
    ROOT,
    STORAGE_SRC,
    run_step,
    storage_distribution,
    storage_source,
)

ASSETS = (
    "ledger/reporting_materializer.sql",
    "materializer/required_schema.json",
    "ledger/reporting_receipt_ingestion.sql",
    "receipts/required_schema.json",
    "ledger/reporting_feed.sql",
    "feed/required_schema.json",
    "ledger/reporting_status_notifications.sql",
    "outbox/required_status_schema.json",
    "ledger/reporting_status_selector_version.sql",
    "outbox/required_status_selector_schema.json",
    "ledger/reporting_projection.sql",
    "ledger/reporting_status_checkpoint_offerings.sql",
    "ledger/reporting_projection_notifications.sql",
    "ledger/reporting_projection_feed.sql",
    "projection/required_schema.json",
    "ledger/reporting_production.sql",
    "production/required_schema.json",
)
SCHEMAS = (
    "core/reporting-delivery-config-state.json",
    "media-buy/get-reporting-status-response.json",
    "bundled/media-buy/get-reporting-status-response.json",
    "mcp/2026-07-28/profiles/production/media-buy/get-reporting-status-response.json",
    "protocol/get-adcp-capabilities-response.json",
    "bundled/protocol/get-adcp-capabilities-response.json",
)
# The pinned bundle key: a stable release collapses to MAJOR.MINOR (3.3); a
# prerelease kept its full identifier (3.3.0-rc.3).
RETAINED_SCHEMA_VERSIONS = ("3.3",)
# The packaged compliance tree keeps the exact release (src/adcp/_compliance/3.3.0).
RETAINED_COMPLIANCE_RELEASES = ("3.3.0",)


def production_schema_hashes():
    return {
        version: {
            name: hashlib.sha256((ROOT / "schemas/cache" / version / name).read_bytes()).hexdigest()
            for name in SCHEMAS
        }
        for version in RETAINED_SCHEMA_VERSIONS
    }


def production_modules():
    paths = [
        p
        for part in ("reporting/production", "reporting/projection")
        for p in (ROOT / "src/adcp" / part).glob("*.py")
    ]
    paths += [
        ROOT / "src/adcp" / name
        for name in (
            "_version.py",
            "server/mcp_tools.py",
            "server/a2a_server.py",
            "decisioning/dispatch.py",
            "signing/verifier.py",
            "signing/webhook_verifier.py",
            "signing/webhook_signer.py",
            "reporting/feed/request.py",
            "reporting/feed/errors.py",
            "reporting/ledger/status_server.py",
            "reporting/ledger/status.py",
            "reporting/ledger/status_snapshot.py",
            "reporting/ledger/status_projection.py",
            "reporting/ledger/reconciliation_projection.py",
            "reporting/ledger/schedule.py",
            "reporting/ledger/producer.py",
            "reporting/ledger/pg.py",
            "reporting/ledger/producer_progress.py",
            "reporting/materializer/memory.py",
            "reporting/materializer/pg.py",
            "reporting/materializer/publication.py",
            "reporting/materializer/service.py",
            "reporting/materializer/verification.py",
            "reporting/feed/request.py",
            "reporting/feed/errors.py",
            "reporting/ledger/status_server.py",
            "reporting/feed/snapshot.py",
            "reporting/feed/projection.py",
            "reporting/feed/memory.py",
            "reporting/feed/pg.py",
            "reporting/ownership.py",
            "reporting/_timestamp.py",
            "reporting/_reconcile.py",
            "reporting/receipts/handler.py",
            "reporting/outbox/memory.py",
            "reporting/outbox/_schema.py",
            "reporting/outbox/_activity_pg.py",
            "reporting/outbox/worker.py",
            "validation/schema_loader.py",
            "types/base.py",
            "types/v32.py",
            "types/versioned.py",
            "types/domains/core/reporting_delivery_capabilities.py",
            "types/domains/core/reporting_delivery_config.py",
            "types/domains/media_buy/get_media_buy_delivery_request.py",
            "types/domains/bundled/protocol/get_adcp_capabilities_response.py",
        )
    ]
    modules = {}
    for p in paths:
        relative = p.relative_to(ROOT / "src/adcp")
        if not p.exists() and str(relative).startswith("reporting/"):
            # The PostgreSQL stores moved to the storage distribution (#1510).
            p = STORAGE_SRC / relative.relative_to("reporting")
            name = "adcp_reporting_storage." + str(relative.relative_to("reporting"))
        else:
            name = "adcp." + str(relative)
        modules[name.removesuffix(".py").replace("/", ".").removesuffix(".__init__")] = (
            hashlib.sha256(p.read_bytes()).hexdigest()
        )
    return modules


def inspect_distribution(wheel, source):
    """Check both wheels of a current build; the stores and DDL are in the storage wheel."""
    modules = production_modules()
    assets = {name: (STORAGE_SRC / name).read_bytes() for name in ASSETS}
    with (
        zipfile.ZipFile(wheel) as archive,
        tarfile.open(source) as sdist,
        zipfile.ZipFile(storage_distribution(wheel)) as storage_archive,
        tarfile.open(storage_source(wheel)) as storage_sdist,
    ):
        prefix = sdist.getnames()[0].split("/")[0]
        storage_prefix = storage_sdist.getnames()[0].split("/")[0]
        for name, digest in modules.items():
            member = name.replace(".", "/") + ".py"
            zipped, tarred, tar_prefix = archive, sdist, prefix
            if name.startswith("adcp_reporting_storage."):
                zipped, tarred, tar_prefix = storage_archive, storage_sdist, storage_prefix
            if member not in zipped.namelist():
                member = name.replace(".", "/") + "/__init__.py"
            raw = zipped.read(member)
            assert hashlib.sha256(raw).hexdigest() == digest
            assert tarred.extractfile(f"{tar_prefix}/src/{member}").read() == raw
        for name, raw in assets.items():
            assert storage_archive.read("adcp_reporting_storage/" + name) == raw
            assert (
                storage_sdist.extractfile(
                    f"{storage_prefix}/src/adcp_reporting_storage/{name}"
                ).read()
                == raw
            )
        for version in RETAINED_COMPLIANCE_RELEASES:
            compliance = ROOT / "src/adcp/_compliance" / version
            assert compliance.is_dir(), compliance
            for path in sorted(compliance.rglob("*")):
                if path.is_file():
                    name = path.relative_to(ROOT / "src").as_posix()
                    assert archive.read(name) == path.read_bytes()
                    assert sdist.extractfile(f"{prefix}/src/{name}").read() == path.read_bytes()
    return modules, {name: hashlib.sha256(raw).hexdigest() for name, raw in assets.items()}


def copied_fixtures(root, label):
    destination = root / ("production-" + label)
    destination.mkdir(mode=0o700)
    shutil.copytree(
        ROOT / "tests", destination / "tests", ignore=shutil.ignore_patterns("__pycache__")
    )
    shutil.copy2(ROOT / "examples/reporting_production.py", destination / "adopter.py")
    assert not (destination / "adcp").exists() and not (destination / "src").exists()
    return destination


def source_basis(wheel, source, *, evidence, label):
    """Record actual build inputs; a dirty checkout's HEAD is lineage only."""

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    head, tree = (git("rev-parse", value).decode().strip() for value in ("HEAD", "HEAD^{tree}"))
    dirty = bool(git("status", "--porcelain=v1", "-uall"))
    members = []
    with tarfile.open(source) as archive:
        prefix = archive.getnames()[0].split("/")[0] + "/"
        for member in archive.getmembers():
            if not member.isfile():
                continue
            relative = Path(member.name.removeprefix(prefix))
            if any(p.endswith(".egg-info") for p in relative.parts):
                continue
            path = ROOT / relative
            if not path.is_file():
                continue  # Generated sdist metadata is identified by its archive digest.
            raw = archive.extractfile(member).read()
            assert path.read_bytes() == raw, relative
            members.append(
                {
                    "path": str(relative),
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
            )
    raw_manifest = (json.dumps(sorted(members, key=lambda r: r["path"]), indent=2) + "\n").encode()
    evidence.mkdir(parents=True, exist_ok=True, mode=0o700)
    manifest = evidence / (label + "-build-inputs.json")
    with manifest.open("xb") as stream:
        stream.write(raw_manifest)
    basis = {
        "kind": "development-export" if dirty else "git-commit",
        "head": head,
        "tree": tree,
        "clean": not dirty,
        "head_role": "parent lineage only" if dirty else "actual built commit",
        "build_input_manifest": str(manifest),
        "build_input_count": len(members),
        "build_input_manifest_sha256": hashlib.sha256(raw_manifest).hexdigest(),
        "sdist_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "wheel_sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
    }
    if dirty:
        patch = git("diff", "--binary", "HEAD")
        patch_file = evidence / (label + "-development.patch")
        with patch_file.open("xb") as stream:
            stream.write(patch)
        basis["patch_sha256"] = hashlib.sha256(patch).hexdigest()
        basis["patch"] = str(patch_file)
        new_files = {
            p.decode(): hashlib.sha256((ROOT / p.decode()).read_bytes()).hexdigest()
            for p in git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0")
            if p and (ROOT / p.decode()).is_file()
        }
        new_manifest = evidence / (label + "-development-new-files.json")
        raw_new = (json.dumps(new_files, indent=2, sort_keys=True) + "\n").encode()
        with new_manifest.open("xb") as stream:
            stream.write(raw_new)
        basis["new_files_manifest"] = str(new_manifest)
        basis["new_files_manifest_sha256"] = hashlib.sha256(raw_new).hexdigest()
    if os.environ.get("ADCP_PRODUCTION_EVIDENCE"):
        retained = evidence / (label + "-artifacts")
        retained.mkdir(mode=0o700)
        for path in (wheel, source):
            shutil.copy2(path, retained / path.name)
        basis["retained_artifacts"] = str(retained)
    return basis


def historical_schema_fixtures(root):
    """Copy superseded reference inputs separately from wheel contents.

    The installed suite retains historical rejection and correction controls.
    These versions are no longer shipped bundles. The source-layout fallback
    can read explicit test inputs without changing installed SDK code or the
    public protocol-version allowlist.
    """
    assert not root.resolve().is_relative_to(ROOT.resolve())
    references = []
    for version in ("3.2.0-beta.6", "3.2.0-rc.3", "3.2.0-rc.6"):
        source = ROOT / "schemas/cache" / version
        destination = root / "schemas/cache" / version
        expected = {
            str(p.relative_to(source)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(source.rglob("*.json"))
        }
        assert expected
        if not destination.exists():
            shutil.copytree(source, destination)
        actual = {
            str(p.relative_to(destination)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(destination.rglob("*.json"))
        }
        assert actual == expected
        references.append({"version": version, "root": str(destination), "files": expected})
    return references


def installed_production(root, python, wheel, source, *, label, driver_absent):
    from ._installed_progress import ProgressMonitor

    fixture_root = copied_fixtures(root, label)
    script = fixture_root / "run_installed.py"
    shutil.copy2(Path(__file__).with_name("_production_installed.py"), script)
    installer = (
        [shutil.which("uv"), "pip", "install", "--python", str(python)]
        if shutil.which("uv")
        else [str(python), "-m", "pip", "install"]
    )
    run_step(
        [
            *installer,
            "pytest==9.1.1",
            "pytest-asyncio==1.4.0",
            "respx==0.23.1",
            "asgi-lifespan==2.1.0",
            "mypy==1.20.2",
        ],
        label=label + "-production-conformance-dependencies",
        cwd=root,
        timeout=180,
    )
    modules, assets = inspect_distribution(wheel, source)
    tests = sorted(
        {
            *ROOT.glob("tests/conformance/reporting/test_reporting_production*.py"),
            *ROOT.glob("tests/conformance/reporting/test_reporting_projection*.py"),
        }
    )
    tests = [
        p
        for p in tests
        if p.name
        not in {
            "test_reporting_production_packaging.py",
            "test_reporting_production_rolling.py",
            # Parent-harness controls run in the existing source PG gate.
            # Deliberate child stalls do not belong inside the installed gate.
            "test_reporting_production_harness.py",
        }
    ]
    tests += [
        ROOT / name
        for name in (
            "tests/conformance/reporting/test_reporting_tier_projection.py",
            "tests/conformance/reporting/test_reporting_schedule_schema.py",
            "tests/conformance/reporting/test_reporting_materializer_progress.py",
            "tests/conformance/reporting/test_reporting_publication_time.py",
            "tests/test_reporting_revision_ownership.py",
            "tests/test_reporting_capability_models.py",
            "tests/test_reporting_scope_models.py",
            "tests/test_reporting_exact_request_models.py",
            "tests/test_reporting_feed_numeric_parameters.py",
            "tests/conformance/signing/test_webhook_rc4_vectors.py",
            "tests/conformance/signing/test_webhook_signature_http.py",
            "tests/conformance/signing/test_webhook_signature_emission.py",
            "tests/conformance/signing/test_revocation_checker_boundary.py",
            "tests/test_reporting_production_public.py",
            "tests/test_schema_datetime_formats.py",
            "tests/test_mcp_schema_materialization.py",
            "tests/test_purchase_continuation_unbundled.py",
        )
    ]
    evidence = Path(os.environ.get("ADCP_PRODUCTION_EVIDENCE", str(root / "production-evidence")))
    progress = ProgressMonitor(evidence / (label + "-progress.json"))
    settings = {
        "workspace": str(ROOT),
        "fixtures": str(fixture_root),
        "label": label,
        "modules": modules,
        "assets": assets,
        "schemas": production_schema_hashes(),
        "historical_reference_schemas": historical_schema_fixtures(root),
        "tests": [str(p.relative_to(ROOT)) for p in tests],
        "driver_absent": driver_absent,
        "python": [3, 10],
        "source_basis": source_basis(wheel, source, evidence=evidence, label=label),
        "wheel_sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
        "evidence": str(evidence),
        "progress": str(progress.path),
    }
    result = json.loads(
        run_step(
            [str(python), "-I", str(script)],
            label=label + "-installed-production",
            cwd=fixture_root,
            value=settings,
            timeout=2400 if not driver_absent else 1800,
            progress=progress,
        )
    )
    print(json.dumps({"installed_production": label, **result}), flush=True)
    assert result["result"]["valid"], result["result"]
    return result
