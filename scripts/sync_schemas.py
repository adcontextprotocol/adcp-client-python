#!/usr/bin/env python3
"""Sync AdCP schemas, skills, and selected vectors from the protocol bundle.

Downloads a single gzipped tarball at
https://adcontextprotocol.org/protocol/{version}.tgz, verifies the bundle
against its SHA-256 sidecar, and extracts the `schemas/` tree into
`schemas/cache/` and protocol-managed skills into `skills/`. Replaces the
prior per-file sync.

Published releases additionally ship Sigstore keyless sidecars (`.tgz.sig` +
`.tgz.crt`). When present, this script shells out to `cosign verify-blob`
to prove the bundle was built by the adcontextprotocol/adcp release
workflow. Only unaudited legacy/development targets may retain checksum-only
trust when their sidecars are missing.

The target version comes from `src/adcp/ADCP_VERSION`. For an unaudited target
whose bundle is not published, sync may fall back to `latest.tgz` (the dev snapshot).
Audited published pins in `schemas/releases/` instead always require their
exact bundle and sidecars, source URL, and signing identity. They never allow
fallback or signature bypass. `--require-signed-release` also rejects a target
without an audited pin.

Environment variables:
  ADCP_BASE_URL       Override the protocol host (default: https://adcontextprotocol.org).
                      Set to point at a fixture CDN for cross-SDK CI or pre-release testing.
                      Trailing slashes are stripped automatically. Do NOT include "/protocol".
                      An audited published pin rejects an alternate host.
  ADCP_SKIP_SIGNATURE Set to "1" to skip Sigstore verification and trust the SHA-256 only.
                      An audited published pin rejects this bypass.

Usage:
    python scripts/sync_schemas.py              # sync schemas + skills
    python scripts/sync_schemas.py --no-skills  # schemas + selected vectors
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).parent.parent
CACHE_DIR = REPO_ROOT / "schemas" / "cache"
PATCHES_DIR = REPO_ROOT / "schemas" / "patches"
SKILLS_DIR = REPO_ROOT / "skills"
COMPATIBILITY_VECTORS_DIR = (
    REPO_ROOT / "tests" / "conformance" / "vectors" / "products-only-brief-compatibility"
)
REQUEST_SIGNING_VECTORS_DIR = REPO_ROOT / "tests" / "conformance" / "vectors" / "request-signing"
REQUEST_SIGNING_MANIFEST = REPO_ROOT / "tests" / "conformance" / "signing" / "vector_manifest.json"
VERSION_FILE = REPO_ROOT / "src" / "adcp" / "ADCP_VERSION"
RELEASE_PINS_DIR = REPO_ROOT / "schemas" / "releases"
COMPLIANCE_DIR = REPO_ROOT / "src" / "adcp" / "_compliance"


# Load ``resolve_bundle_key`` directly from its source file. Going through
# the package (``from adcp.validation.version import ...``) would trigger
# ``adcp/__init__.py``, which eagerly imports generated Pydantic models —
# during ``make regenerate-schemas`` those models are mid-regeneration and
# may not be importable yet (chicken-and-egg). ``importlib.util`` loads
# the module file in isolation, no package init.
def _load_resolve_bundle_key():
    import importlib.util

    src = REPO_ROOT / "src" / "adcp" / "validation" / "version.py"
    spec = importlib.util.spec_from_file_location("_adcp_bundle_key", src)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.resolve_bundle_key


resolve_bundle_key = _load_resolve_bundle_key()

_ADCP_BASE = os.environ.get("ADCP_BASE_URL", "https://adcontextprotocol.org").rstrip("/")
# Reject overrides ending in /protocol — appending our own /protocol below
# would silently produce //protocol and 404 against any sensible CDN. Fail
# loud at module import so the typo surfaces immediately.
if _ADCP_BASE.endswith("/protocol"):
    raise ValueError(
        f"ADCP_BASE_URL={_ADCP_BASE!r} ends with '/protocol'. The script "
        "appends '/protocol' itself — pass only the protocol host "
        "(e.g. https://adcontextprotocol.org)."
    )
BUNDLE_BASE_URL = _ADCP_BASE + "/protocol"
USER_AGENT = "adcp-python-sdk/3.0"

# Sigstore keyless verification identity. Must match the upstream release
# workflow — see adcontextprotocol/adcp#2273. Accepts any branch or tag ref;
# the trust gate is upstream `release.yml`'s `on.push.branches` allowlist
# (currently main, 3.0.x, 2.6.x), which is what determines which refs can
# produce a signature in the first place. `refs/tags/*` is forward-compat
# for any future post-tag re-signing flow. Aligned with adcp-client (TS) and
# adcp-go, which both use the same `refs/(heads|tags)/.*` pattern.
COSIGN_IDENTITY_REGEX = (
    r"^https://github\.com/adcontextprotocol/adcp/"
    r"\.github/workflows/release\.yml@refs/(heads|tags)/.*$"
)
COSIGN_OIDC_ISSUER = "https://token.actions.githubusercontent.com"

# Additional bundles to sync alongside the primary pin. Default stays on
# ADCP_VERSION; entries here ship in the wheel as opt-in caches keyed by
# their bundle key (``schemas/cache/{bundle_key}/``), so adopters whose
# wire traffic declares a forthcoming-version ``adcp_version`` route through
# the matching validator without changing the SDK's compile-time pin or
# generated types. Prereleases keep their full identifier (see
# ``resolve_bundle_key``).
#
# Keep the supported 3.1 validation cache on its signed maintenance release.
# Generated Pydantic types and the primary SDK pin remain on 3.3.
# Retain cache/3.1.15 for exact-source compatibility continuations.
PREVIEW_VERSIONS: tuple[str, ...] = ("3.2.12", "3.1.27")


def get_target_adcp_version() -> str:
    """Read target AdCP version from ADCP_VERSION file (e.g. "3.0.0-rc.3")."""
    if VERSION_FILE.exists():
        return VERSION_FILE.read_text().strip()
    return "latest"


def _http_get(url: str) -> bytes:
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req) as response:
        return response.read()


def _http_get_optional(url: str) -> bytes | None:
    """GET returning None on 404 instead of raising."""
    try:
        return _http_get(url)
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise


def fetch_bundle(version: str) -> tuple[bytes, str]:
    """Fetch the bundle and expected checksum for a version.

    Returns:
        (tgz_bytes, expected_sha256_hex)
    """
    tgz_bytes = _http_get(f"{BUNDLE_BASE_URL}/{version}.tgz")
    sha_text = _http_get(f"{BUNDLE_BASE_URL}/{version}.tgz.sha256").decode()
    expected = sha_text.split()[0].strip().lower()
    return tgz_bytes, expected


def fetch_bundle_with_fallback(version: str) -> tuple[bytes, str, str]:
    """Fetch a pinned bundle; fall back to `latest` if not published yet.

    Returns:
        (tgz_bytes, expected_sha256_hex, effective_version)
    """
    try:
        data, sha = fetch_bundle(version)
        return data, sha, version
    except HTTPError as exc:
        if exc.code != 404 or version == "latest":
            raise
        print(f"  ! {version}.tgz not published yet; falling back to latest.tgz")
        data, sha = fetch_bundle("latest")
        return data, sha, "latest"


def fetch_signature_sidecars(version: str) -> tuple[bytes | None, bytes | None]:
    """Fetch Sigstore `.sig` and `.crt` sidecars for a version.

    Returns:
        (sig_bytes, crt_bytes), or (None, None) if either sidecar is missing.
    """
    sig = _http_get_optional(f"{BUNDLE_BASE_URL}/{version}.tgz.sig")
    crt = _http_get_optional(f"{BUNDLE_BASE_URL}/{version}.tgz.crt")
    if sig is None or crt is None:
        return None, None
    return sig, crt


def verify_cosign_signature(
    tgz_bytes: bytes,
    sig_bytes: bytes,
    crt_bytes: bytes,
    *,
    certificate_identity: str | None = None,
) -> None:
    """Verify the bundle with `cosign verify-blob`.

    Raises RuntimeError if cosign is not installed or verification fails.
    """
    if shutil.which("cosign") is None:
        raise RuntimeError(
            "Bundle has Sigstore signature sidecars but `cosign` is not installed.\n"
            "  Install: https://docs.sigstore.dev/cosign/installation/\n"
            "  Audited signed releases require signature verification."
        )

    with tempfile.TemporaryDirectory() as tmp:
        tgz_path = Path(tmp) / "bundle.tgz"
        sig_path = Path(tmp) / "bundle.tgz.sig"
        crt_path = Path(tmp) / "bundle.tgz.crt"
        tgz_path.write_bytes(tgz_bytes)
        sig_path.write_bytes(sig_bytes)
        crt_path.write_bytes(crt_bytes)

        result = subprocess.run(
            [
                "cosign",
                "verify-blob",
                "--signature",
                str(sig_path),
                "--certificate",
                str(crt_path),
                (
                    "--certificate-identity"
                    if certificate_identity
                    else "--certificate-identity-regexp"
                ),
                certificate_identity or COSIGN_IDENTITY_REGEX,
                "--certificate-oidc-issuer",
                COSIGN_OIDC_ISSUER,
                str(tgz_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    if result.returncode != 0:
        raise RuntimeError(
            "Cosign signature verification failed.\n"
            f"  stdout: {result.stdout.strip()}\n"
            f"  stderr: {result.stderr.strip()}"
        )


def load_release_pin(version: str) -> dict | None:
    """Read reviewed immutable identity metadata, never downloaded trust policy."""
    if version != Path(version).name:
        raise RuntimeError("invalid audited release pin version")
    path = RELEASE_PINS_DIR / f"{version}.json"
    if not path.is_file():
        return None
    pin = json.loads(path.read_text(encoding="utf-8"))
    release_workflow = (
        "https://github.com/adcontextprotocol/adcp/.github/workflows/release.yml@refs/heads/"
    )
    allowed_identities = {release_workflow + "main"}
    if re.fullmatch(r"3\.1\.\d+", version):
        allowed_identities.add(release_workflow + "3.1.x")
    # Stable 3.2 patches are published by the reviewed maintenance workflow.
    # Keep the exact identity in the audited pin; no wildcard or fallback.
    if re.fullmatch(r"3\.2\.[0-9]+", version):
        allowed_identities.add(release_workflow + "3.2.x")
    # Stable 3.3 patches come from the 3.3 maintenance workflow; 3.3.0 came from main.
    if re.fullmatch(r"3\.3\.[1-9][0-9]*", version):
        allowed_identities.add(release_workflow + "3.3.x")
    if (
        pin.get("version") != version
        or pin.get("bundle_url") != f"https://adcontextprotocol.org/protocol/{version}.tgz"
        or pin.get("certificate_oidc_issuer") != COSIGN_OIDC_ISSUER
        or pin.get("certificate_identity") not in allowed_identities
    ):
        raise RuntimeError("invalid audited release pin identity")
    return pin


def fetch_signed_release(version: str, pin: dict) -> bytes:
    """Fail closed on the official source, all four pinned assets and real cosign."""
    if os.environ.get("ADCP_SKIP_SIGNATURE") == "1":
        raise RuntimeError("ADCP_SKIP_SIGNATURE is forbidden for an audited signed release")
    if BUNDLE_BASE_URL != "https://adcontextprotocol.org/protocol":
        raise RuntimeError("an audited signed release requires the official protocol source")
    artifacts = {}
    for suffix in (".tgz", ".tgz.sha256", ".tgz.sig", ".tgz.crt"):
        name = version + suffix
        data = _http_get(f"{BUNDLE_BASE_URL}/{name}")
        expected = pin["artifacts"][name]
        if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
            raise RuntimeError(f"{name} does not match the audited release pin")
        artifacts[suffix] = data
    data = artifacts[".tgz"]
    if artifacts[".tgz.sha256"].split()[0].decode() != hashlib.sha256(data).hexdigest():
        raise RuntimeError("checksum sidecar disagrees with the audited release pin")
    verify_cosign_signature(
        data,
        artifacts[".tgz.sig"],
        artifacts[".tgz.crt"],
        certificate_identity=pin["certificate_identity"],
    )
    return data


def _extract_bundle(
    tgz_bytes: bytes, effective_version: str
) -> tuple[Path, tempfile.TemporaryDirectory[str]]:
    """Extract the bundle to a temporary directory and return the bundle root.

    The caller is responsible for closing the returned TemporaryDirectory.
    Use as a context manager: ``with tmpdir: ...``
    """
    tmpdir: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory()
    try:
        with tarfile.open(fileobj=io.BytesIO(tgz_bytes), mode="r:gz") as tf:
            names = set()
            for member in tf.getmembers():
                path = Path(member.name)
                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or not path.parts
                    or path.parts[0] != f"adcp-{effective_version}"
                    or not (member.isfile() or member.isdir())
                    or member.name in names
                ):
                    raise RuntimeError("unsafe or unexpected protocol bundle member")
                names.add(member.name)
            tf.extractall(tmpdir.name, filter="data")
    except Exception:
        tmpdir.cleanup()
        raise
    bundle_root = Path(tmpdir.name) / f"adcp-{effective_version}"
    return bundle_root, tmpdir


def _read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict[str, object]) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def normalize_latest_fallback_cache(
    dest: Path, target_version: str, effective_version: str
) -> None:
    """Stamp a ``latest.tgz`` fallback cache when it already declares the target prerelease.

    Fresh prerelease bundles can briefly exist only as ``latest.tgz`` while the
    semver-named artifact is still publishing. In that case the copied schemas
    land under the pinned bundle key, but the upstream ``schemas/index.json``
    still identifies itself as ``latest``. CI drift checks compare that value
    to ``src/adcp/ADCP_VERSION``, so make the cache self-consistent only when
    the schema manifest proves this latest bundle is the requested prerelease.
    """
    if effective_version != "latest" or target_version == "latest":
        return

    manifest_path = dest / "manifest.json"
    index_path = dest / "index.json"
    if not manifest_path.exists() or not index_path.exists():
        return

    manifest = _read_json(manifest_path)
    manifest_version = manifest.get("adcp_version")
    if manifest_version != target_version:
        raise RuntimeError(
            f"latest.tgz schema manifest declares adcp_version={manifest_version!r}, "
            f"not requested target {target_version!r}; refusing to stamp fallback cache."
        )

    index = _read_json(index_path)
    index["adcp_version"] = target_version
    index["baseUrl"] = f"/schemas/{target_version}"
    versioning = index.get("versioning")
    if isinstance(versioning, dict):
        note = versioning.get("note")
        if isinstance(note, str):
            versioning["note"] = note.replace("AdCP latest", f"AdCP {target_version}").replace(
                "/schemas/latest", f"/schemas/{target_version}"
            )
    _write_json(index_path, index)

    schema_ref = manifest.get("$schema")
    if isinstance(schema_ref, str):
        manifest["$schema"] = schema_ref.replace("/schemas/latest/", f"/schemas/{target_version}/")
        _write_json(manifest_path, manifest)


def replace_cache_from_bundle(
    bundle_root: Path,
    bundle_key: str,
    *,
    target_version: str | None = None,
    effective_version: str | None = None,
) -> int:
    """Extract the bundle's ``schemas/`` tree into ``CACHE_DIR/{bundle_key}/``.

    Per-version layout: ``schemas/cache/3.0/``, ``schemas/cache/2.5/``,
    ``schemas/cache/3.1.0-beta.1/``. Replaces only the target bundle key's
    subtree, leaving sibling versions intact.

    Returns the number of files written.
    """
    schemas_src = bundle_root / "schemas"
    if not schemas_src.is_dir():
        raise RuntimeError(f"Bundle missing expected directory: {bundle_root.name}/schemas/")

    dest = CACHE_DIR / bundle_key
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(schemas_src, dest)
    if target_version is not None and effective_version is not None:
        normalize_latest_fallback_cache(dest, target_version, effective_version)

    return sum(1 for _ in dest.rglob("*") if _.is_file())


def apply_tracked_patches() -> int:
    """Apply every ``schemas/patches/*.patch`` file to the freshly-extracted
    schema cache, in lex order.

    Patches are unified diffs with a comment header (Patch / Reason / Filed
    / Upstream status / Drop when). See ``schemas/patches/README.md`` for
    the convention.

    Each patch resolves to one of three states:

    1. **Alive** — applies cleanly. The script applies it and continues.
    2. **Dead** — already applied (the patch reverse-applies cleanly).
       Upstream landed this change. Script fails loudly with the directive
       to delete the patch with a documented rationale; silently no-op'ing
       would let stale patches linger forever.
    3. **Broken** — neither forward- nor reverse-application succeeds.
       Upstream restructured the target file. Script fails loudly; the
       operator must either update the patch hunks against the new shape
       or delete the patch outright.

    Returns the number of patches applied. ``0`` is a valid, expected
    state when ``schemas/patches/`` is empty (e.g., immediately after the
    infrastructure lands, before any patches are filed against it).

    Exits the process on any patch failure — matches the rest of
    ``sync_schemas.py``'s fail-loud posture so CI surfaces patch breakage
    instead of producing a quietly-divergent cache.
    """
    if not PATCHES_DIR.is_dir():
        # Directory doesn't exist yet — no patches, nothing to do. Don't
        # create the directory here; that's an explicit setup step.
        return 0

    patch_files = sorted(PATCHES_DIR.glob("*.patch"))
    if not patch_files:
        return 0

    print(f"\nApplying {len(patch_files)} tracked patch(es) from schemas/patches/...")
    applied = 0
    for patch_path in patch_files:
        state = _classify_patch(patch_path)
        if state == "alive":
            _apply_patch(patch_path)
            print(f"  ✓ Applied: {patch_path.name}")
            applied += 1
        elif state == "dead":
            print(
                f"\n✗ Patch is DEAD (upstream already has this change): "
                f"{patch_path.name}\n"
                "  Upstream landed the patched shape — the patch is no longer\n"
                "  needed. Delete the .patch file with a commit message naming\n"
                "  the upstream version that landed the feature, and fold any\n"
                "  consumer-code updates (Pydantic models, dict helpers, tests)\n"
                "  that depended on the pre-upstream shape.",
                file=sys.stderr,
            )
            sys.exit(1)
        else:  # broken
            print(
                f"\n✗ Patch is BROKEN (neither forward- nor reverse-applies): "
                f"{patch_path.name}\n"
                "  Upstream restructured the target file in a way the patch\n"
                "  cannot follow. Either update the patch hunks against the\n"
                "  new shape or delete the patch outright with a documented\n"
                "  rationale (e.g. 'upstream removed this surface; SDK\n"
                "  helpers also removed').",
                file=sys.stderr,
            )
            sys.exit(1)
    return applied


def _classify_patch(patch_path: Path) -> str:
    """Classify a patch as ``"alive"``, ``"dead"``, or ``"broken"``.

    Uses ``git apply --check`` from the repo root (paths in the diff are
    repo-root-relative). Tries forward
    first; on forward-failure, tries reverse to distinguish dead from broken.
    """
    if _patch_dry_run(patch_path, reverse=False):
        return "alive"
    if _patch_dry_run(patch_path, reverse=True):
        return "dead"
    return "broken"


def _patch_dry_run(patch_path: Path, *, reverse: bool) -> bool:
    """Return True iff ``git apply --check`` reports the patch can apply.

    ``git apply`` is used instead of the platform ``patch`` utility because
    BSD patch leaves ``.orig`` backup files even after successful fuzzy
    applications. On failure we capture and discard diagnostics because the
    caller only needs the state-machine boolean.
    """
    args = ["git", "apply", "--check"]
    if reverse:
        args.append("--reverse")
    args.append(str(patch_path))
    result = subprocess.run(
        args,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0


def _apply_patch(patch_path: Path) -> None:
    """Apply a patch for real. Raises on any failure.

    Pre-classification guarantees the dry-run succeeded, so the only way
    this can fail at this point is a TOCTOU change on the working tree
    between ``_classify_patch`` and here — vanishingly unlikely under CI
    but worth surfacing rather than swallowing.
    """
    args = ["git", "apply", str(patch_path)]
    result = subprocess.run(
        args,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Patch {patch_path.name} passed dry-run but failed to apply: "
            f"{result.stderr.strip() or result.stdout.strip()}"
        )


def sync_skills_from_bundle(bundle_root: Path, skills_dir: Path) -> int:
    """Sync protocol-managed skills from the bundle into skills_dir.

    Reads manifest.json to enumerate canonical skills, then copies each
    skill directory, excluding nested schemas/ subdirs (the SDK already has
    those in schemas/cache/). SDK-local skills not in the manifest are left
    untouched. Previous versions are snapshotted as <name>.previous siblings.

    Returns the number of skill files written.
    """
    manifest_path = bundle_root / "manifest.json"
    if not manifest_path.exists():
        print("  ! No manifest.json in bundle — skipping skill sync")
        return 0

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    skill_names = manifest.get("contents", {}).get("skills", [])
    if not isinstance(skill_names, list) or not skill_names:
        print("  ! No skills listed in bundle manifest — skipping skill sync")
        return 0

    skills_dir.mkdir(parents=True, exist_ok=True)
    count = 0

    for name in skill_names:
        if not isinstance(name, str):
            print(f"  ! Skipping non-string skill entry: {name!r}")
            continue

        # Guard against path traversal: reject names containing "/" or that
        # resolve to a different basename (e.g. "good/../evil" or "../evil").
        if "/" in name or name != Path(name).name:
            raise RuntimeError(f"Unsafe skill name rejected: {name!r}")

        src = bundle_root / "skills" / name
        if not src.is_dir():
            print(f"  ! Skill directory missing in bundle: skills/{name}/ — skipping")
            continue

        dst = skills_dir / name
        prev = skills_dir / f"{name}.previous"
        if dst.exists():
            if prev.is_dir():
                shutil.rmtree(prev)
            elif prev.exists():
                prev.unlink()
            shutil.copytree(dst, prev)
            shutil.rmtree(dst)

        # Copy the skill tree, excluding embedded schemas/ subdirs —
        # those duplicate the canonical schemas/cache/ tree the SDK already has.
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("schemas"))
        count += sum(1 for _ in dst.rglob("*") if _.is_file())

    return count


def sync_compatibility_vectors_from_bundle(bundle_root: Path, dest: Path) -> int:
    """Vendor the signed products-only compatibility vectors used by SDK tests.

    The release tarball is already checksum- and Sigstore-verified before this
    function runs. Keeping the extraction in this script preserves provenance
    and prevents a later manual download from silently drifting from the schema
    pin.
    """

    src = bundle_root / "compliance" / "test-vectors" / "products-only-brief-compatibility"
    if not src.is_dir():
        raise RuntimeError("Bundle missing products-only-brief compatibility test vectors")
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest)
    return sum(1 for path in dest.rglob("*") if path.is_file())


def sync_request_signing_vectors_from_bundle(
    bundle_root: Path,
    dest: Path,
    manifest_path: Path,
    *,
    effective_version: str,
) -> int:
    """Vendor and pin request-signing vectors from the verified release bundle."""

    relative_source = Path("compliance") / "test-vectors" / "request-signing"
    src = bundle_root / relative_source
    if not src.is_dir():
        raise RuntimeError("Bundle missing request-signing compliance test vectors")
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest)

    files = {
        path.relative_to(dest).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in dest.rglob("*")
        if path.is_file()
    }
    manifest = (
        _read_json(manifest_path)
        if manifest_path.is_file()
        else {
            "$comment": (
                "Completeness pin for the vendored AdCP request-signing conformance "
                "vectors. Generated by scripts/sync_schemas.py; do not hand-edit."
            )
        }
    )
    manifest["spec_version"] = effective_version
    manifest["source"] = (
        f"adcontextprotocol/adcp @ v{effective_version} -- "
        f"dist/compliance/{effective_version}/test-vectors/request-signing/"
    )
    manifest["files"] = dict(sorted(files.items()))
    _write_json(manifest_path, manifest)
    return len(files)


def sync_packaged_compliance(bundle_root: Path, *, pin: dict) -> int:
    """Ship unmodified current vectors and their signed-release provenance offline."""
    version = pin["version"]
    manifest = _read_json(bundle_root / "manifest.json")
    if manifest.get("adcp_version") != version or manifest.get("published_version") != version:
        raise RuntimeError("signed bundle manifest disagrees with the audited release pin")
    dest = COMPLIANCE_DIR / version
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    shutil.copytree(bundle_root / "compliance" / "test-vectors", dest / "test-vectors")
    (dest / "universal").mkdir()
    shutil.copy2(
        bundle_root / "compliance" / "universal" / "reporting-core.yaml",
        dest / "universal" / "reporting-core.yaml",
    )
    shutil.copy2(bundle_root / "manifest.json", dest / "bundle-manifest.json")
    files = {
        path.relative_to(dest).as_posix(): {
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in sorted(dest.rglob("*"))
        if path.is_file()
    }
    # Record the signed bytes separately from the deterministic SDK cache
    # transformation. Reuse the owned reference repair, not a second subtly
    # different implementation and not any program from the release bundle.
    import importlib.util

    repair_path = REPO_ROOT / "scripts" / "fix_schema_refs.py"
    spec = importlib.util.spec_from_file_location("_adcp_schema_refs", repair_path)
    assert spec is not None and spec.loader is not None
    repair = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(repair)
    repair.SCHEMAS_DIR = CACHE_DIR / version
    schemas = {}
    for path in sorted((bundle_root / "schemas").rglob("*.json")):
        relative = path.relative_to(bundle_root / "schemas").as_posix()
        raw = path.read_bytes()
        data = json.loads(raw)
        repair.fix_refs(data, repair.SCHEMAS_DIR / relative)
        cached = json.dumps(data, indent=2).encode("utf-8")
        schemas[relative] = {
            "signed_bytes": len(raw),
            "signed_sha256": hashlib.sha256(raw).hexdigest(),
            "cache_bytes": len(cached),
            "cache_sha256": hashlib.sha256(cached).hexdigest(),
        }
    _write_json(
        dest / "provenance.json",
        {
            "release": pin,
            "files": files,
            "cache_transformation": {
                "script": "scripts/fix_schema_refs.py",
                "sha256": hashlib.sha256(repair_path.read_bytes()).hexdigest(),
                "operations": [
                    "remove every $id",
                    "convert /schemas/ references to relative cache paths",
                    "json.dumps(indent=2), UTF-8, no final newline",
                ],
            },
            "schemas": schemas,
        },
    )
    return len(files)


def _sync_one(
    target_version: str,
    *,
    sync_skills: bool,
    sync_compatibility_vectors: bool = False,
    sync_request_signing_vectors: bool = False,
    target_bundle_key: str | None = None,
    require_signed_release: bool = False,
) -> tuple[int, int, str, str]:
    """Download, verify, and extract a single bundle into the cache.

    Returns ``(schema_count, skill_count, effective_version, bundle_key)``.
    Exits the process on any failure — matches the prior single-bundle main()
    semantics so that adding an unreachable preview bundle still fails CI
    loud rather than silently shipping a stale cache.

    ``target_bundle_key``, when set, overrides ``resolve_bundle_key(target_version)``
    — used by the primary-pin path so a ``latest.tgz`` fallback still writes
    under the pinned target's key rather than the literal ``latest``.
    """
    print(f"Fetching {target_version}.tgz + checksum...")
    try:
        pin = load_release_pin(target_version)
        if require_signed_release and pin is None:
            raise RuntimeError(f"no audited release pin for {target_version}")
        if pin is not None:
            tgz_bytes = fetch_signed_release(target_version, pin)
            expected_sha = pin["artifacts"][target_version + ".tgz"]["sha256"]
            effective_version = target_version
        else:
            tgz_bytes, expected_sha, effective_version = fetch_bundle_with_fallback(target_version)
    except (HTTPError, URLError, RuntimeError) as exc:
        print(f"\n✗ Failed to download bundle: {exc}", file=sys.stderr)
        sys.exit(1)

    actual_sha = hashlib.sha256(tgz_bytes).hexdigest()
    if actual_sha != expected_sha:
        print(
            f"\n✗ Checksum mismatch for adcp-{effective_version}.tgz:\n"
            f"  expected: {expected_sha}\n"
            f"  actual:   {actual_sha}",
            file=sys.stderr,
        )
        sys.exit(1)
    print(f"  ✓ Checksum verified ({actual_sha[:12]}…, {len(tgz_bytes):,} bytes)")

    if pin is not None:
        print("  ✓ Audited release and exact signing identity verified; no fallback allowed")
    elif os.environ.get("ADCP_SKIP_SIGNATURE") == "1":
        print("  ! Skipping Sigstore verification (ADCP_SKIP_SIGNATURE=1)")
    else:
        try:
            sig_bytes, crt_bytes = fetch_signature_sidecars(effective_version)
        except (HTTPError, URLError) as exc:
            print(f"\n✗ Failed to fetch signature sidecars: {exc}", file=sys.stderr)
            sys.exit(1)

        if sig_bytes is None or crt_bytes is None:
            print(f"  ! No Sigstore sidecars for adcp-{effective_version} (checksum-only trust)")
        else:
            try:
                verify_cosign_signature(tgz_bytes, sig_bytes, crt_bytes)
            except RuntimeError as exc:
                print(f"\n✗ {exc}", file=sys.stderr)
                sys.exit(1)
            print(
                "  ✓ Sigstore signature verified "
                "(issued to adcontextprotocol/adcp release workflow)"
            )

    try:
        bundle_root, tmpdir = _extract_bundle(tgz_bytes, effective_version)
    except (tarfile.TarError, RuntimeError) as exc:
        print(f"\n✗ Failed to extract bundle: {exc}", file=sys.stderr)
        sys.exit(1)

    bundle_key = target_bundle_key or resolve_bundle_key(target_version)

    with tmpdir:
        if pin is not None:
            manifest = _read_json(bundle_root / "manifest.json")
            if (
                manifest.get("adcp_version") != target_version
                or manifest.get("published_version") != target_version
            ):
                raise RuntimeError("signed bundle manifest disagrees with the audited release pin")
        try:
            schema_count = replace_cache_from_bundle(
                bundle_root,
                bundle_key,
                target_version=target_version,
                effective_version=effective_version,
            )
        except (OSError, shutil.Error, RuntimeError) as exc:
            print(f"\n✗ Failed to extract schemas: {exc}", file=sys.stderr)
            sys.exit(1)

        skill_count = 0
        if sync_skills:
            try:
                skill_count = sync_skills_from_bundle(bundle_root, SKILLS_DIR)
            except (OSError, shutil.Error, RuntimeError) as exc:
                print(f"\n✗ Failed to sync skills: {exc}", file=sys.stderr)
                sys.exit(1)

        if sync_compatibility_vectors:
            try:
                vector_count = sync_compatibility_vectors_from_bundle(
                    bundle_root, COMPATIBILITY_VECTORS_DIR
                )
                print(f"  ✓ Synced {vector_count} compatibility vector files")
            except (OSError, shutil.Error, RuntimeError) as exc:
                print(f"\n✗ Failed to sync compatibility vectors: {exc}", file=sys.stderr)
                sys.exit(1)

        if sync_request_signing_vectors:
            try:
                vector_count = sync_request_signing_vectors_from_bundle(
                    bundle_root,
                    REQUEST_SIGNING_VECTORS_DIR,
                    REQUEST_SIGNING_MANIFEST,
                    effective_version=effective_version,
                )
                print(f"  ✓ Synced and pinned {vector_count} request-signing vector files")
            except (OSError, shutil.Error, RuntimeError) as exc:
                print(f"\n✗ Failed to sync request-signing vectors: {exc}", file=sys.stderr)
                sys.exit(1)

        if pin is not None and sync_compatibility_vectors:
            count = sync_packaged_compliance(bundle_root, pin=pin)
            print(f"  ✓ Packaged {count} original compliance/manifest files with provenance")

    return schema_count, skill_count, effective_version, bundle_key


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Sync AdCP schemas and skills from the protocol bundle."
    )
    parser.add_argument(
        "--require-signed-release",
        action="store_true",
        help="Require an audited immutable release pin, all sidecars and exact cosign identity.",
    )
    parser.add_argument(
        "--no-skills",
        action="store_true",
        help="Skip skill sync; schemas and selected compliance vectors still sync.",
    )
    args = parser.parse_args()

    target_version = get_target_adcp_version()
    if "ADCP_BASE_URL" in os.environ:
        print(f"  ! ADCP_BASE_URL override active: {_ADCP_BASE}")
    print(f"Syncing AdCP protocol bundle from {BUNDLE_BASE_URL}...")
    print(f"Target version: {target_version}")
    if PREVIEW_VERSIONS:
        print(f"Preview bundles: {', '.join(PREVIEW_VERSIONS)}")
    print(f"Schema cache: {CACHE_DIR}")
    if not args.no_skills:
        print(f"Skills dir:   {SKILLS_DIR}")
    print()

    # Always key the primary cache by the SDK's pinned target, not the
    # effective version. When ``effective_version == "latest"`` (fallback
    # because the pinned bundle isn't published yet), ``resolve_bundle_key``
    # would reject the literal string; more importantly, the loader looks
    # up by the SDK pin, so writing latest's contents under the target's
    # bundle key is what makes the loader find them.
    primary_bundle_key = resolve_bundle_key(target_version)
    schema_count, skill_count, effective_version, bundle_key = _sync_one(
        target_version,
        sync_skills=not args.no_skills,
        sync_compatibility_vectors=True,
        sync_request_signing_vectors=True,
        target_bundle_key=primary_bundle_key,
        require_signed_release=args.require_signed_release,
    )

    print(f"\n✓ Successfully synced {schema_count} schema files")
    if not args.no_skills:
        print(f"✓ Successfully synced {skill_count} skill files")
    print(f"  Effective version: adcp-{effective_version}")
    print(f"  Bundle key:       {bundle_key}")
    print(f"  Schema location:  {CACHE_DIR / bundle_key}")
    if not args.no_skills:
        print(f"  Skills location:  {SKILLS_DIR}")

    # Preview bundles ship for runtime validation routing only — they
    # populate ``schemas/cache/{bundle_key}/`` so wire traffic declaring
    # the matching ``adcp_version`` validates against the correct schema,
    # but generated Pydantic types stay aligned with the primary pin.
    # Skills are intentionally skipped for previews so SDK-shipped skill
    # text doesn't fork by version.
    for preview in PREVIEW_VERSIONS:
        if preview == target_version:
            continue
        print(f"\n--- Preview bundle: {preview} (validation-only) ---")
        preview_schemas, _, preview_effective, preview_key = _sync_one(
            preview,
            sync_skills=False,
            require_signed_release=args.require_signed_release,
        )
        print(f"  ✓ Synced {preview_schemas} schema files into {CACHE_DIR / preview_key}/")
        if preview_effective != preview:
            # Fall-back was OK for the primary pin (e.g. ``latest.tgz`` is
            # fine when a fresh release is mid-publish), but for a
            # preview pin a fallback means the SDK shipping a stale cache
            # under the preview's bundle key — validator routing would
            # serve the wrong schema for v3.1 wire traffic. Fail loud so
            # CI catches it instead of producing a quietly-misrouted
            # build.
            print(
                f"\n✗ Preview pin {preview!r} fell back to "
                f"{preview_effective!r}; expected an exact match. The "
                "preview bundle for this pin is not published — either "
                "(a) wait for the upstream release to land, or "
                "(b) remove the pin from PREVIEW_VERSIONS in "
                "scripts/sync_schemas.py.",
                file=sys.stderr,
            )
            sys.exit(1)

        # Additional bundles need the same offline reference normalization as
        # the primary cache gets from make regenerate-schemas. Otherwise an
        # absolute /schemas/ ref can escape to file:///schemas at validation.
        subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "fix_schema_refs.py"),
                "--bundle-key",
                preview_key,
            ],
            check=True,
        )

    # Apply tracked hand-patches once, AFTER every bundle (primary +
    # previews) has been extracted into ``schemas/cache/``. Doing this in
    # the main entry point — not per-bundle inside ``_sync_one`` — keeps
    # patch state coherent: a patch against ``schemas/cache/3.0/...``
    # would otherwise apply on the primary 3.0 pass and then misclassify
    # as "dead" on the subsequent 3.1 preview pass (its target file is
    # already patched). One pass at the end avoids that artifact.
    #
    # See schemas/patches/README.md for the patch-file convention and the
    # lifecycle a patch follows (alive → dead → broken). Failure modes
    # exit non-zero from inside ``apply_tracked_patches``.
    patch_count = apply_tracked_patches()
    if patch_count:
        print(f"\n✓ Applied {patch_count} tracked patch(es) from schemas/patches/")


if __name__ == "__main__":
    main()
