from __future__ import annotations

import subprocess
import tarfile
from pathlib import Path

from adcp.validation.version import resolve_bundle_key

ROOT = Path(__file__).resolve().parents[3]


def _git(*arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    assert result.returncode == 0, (
        "rolling gate requires exact reviewed release history; fetch-depth: 0",
        result.stderr,
    )
    return result.stdout


def export_release_source(sha: str, target: Path) -> None:
    bundle = resolve_bundle_key(_git("show", f"{sha}:src/adcp/ADCP_VERSION"))
    archive = target.with_name(f"{target.name}.tar")
    _git("archive", f"--output={archive}", sha, "--", "src", f"schemas/cache/{bundle}")
    with tarfile.open(archive) as contents:
        contents.extractall(target, filter="data")
    archive.unlink()
