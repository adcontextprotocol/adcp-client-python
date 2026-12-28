from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest

from tests.test_mcp_schema_materialization import EXPECTED_PUBLIC_SHA256

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = "3.2.0-beta.6"
KEY = "idem-0123456789abcdef"

PREAMBLE = """
    import json
    import socket
    import sys
    from pathlib import Path


    def refuse(*args, **kwargs):
        raise AssertionError("installed schemas must load offline")


    socket.socket.connect = refuse
    socket.getaddrinfo = refuse

    import adcp

    assert Path(adcp.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
"""

FORMATS = ("list_creative_formats", "request", "ListCreativeFormatsRequest")
FORMATS_RESPONSE = ("list_creative_formats", "sync", "ListCreativeFormatsResponse")
PAYLOADS: list[tuple[str, str, str, dict[str, Any], bool]] = [
    (*FORMATS, {"include_pricing": True}, True),
    (*FORMATS, {"type": "native"}, True),
    (*FORMATS, {"publisher_domain": 5}, False),
    (*FORMATS_RESPONSE, {"formats": [], "status": "completed", "sandbox": "yes"}, False),
    (
        "check_governance",
        "sync",
        "CheckGovernanceResponse",
        {
            "status": "completed",
            "check_id": "chk_1",
            "plan_id": "plan_1",
            "verdict": "approved",
            "explanation": "Within the approved plan",
            "expires_at": "2026-10-02T12:00:00Z",
            "governance_context": "gc_1",
        },
        True,
    ),
    (
        "get_signals",
        "sync",
        "GetSignalsResponse",
        {"status": "completed", "signals": [], "cache_scope": "public"},
        True,
    ),
    (
        "report_plan_adjustment",
        "request",
        "ReportPlanAdjustmentRequest",
        {
            "action": "review",
            "plan_id": "plan_1",
            "adjustment_id": "adj_1",
            "decision": "accept",
            "idempotency_key": KEY,
        },
        True,
    ),
    (
        "report_plan_outcome",
        "request",
        "ReportPlanOutcomeRequest",
        {
            "plan_id": "plan_1",
            "check_id": "chk_1",
            "governance_context": "gc_1",
            "outcome": "completed",
            "seller_response": {"seller_reference": "buy_1"},
            "idempotency_key": KEY,
        },
        True,
    ),
]


def run(command: list[str], *, cwd: Path, timeout: int = 600) -> str:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    result = subprocess.run(
        command, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout
    )
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-3000:]
    return result.stdout


@pytest.fixture(scope="module")
def distributions(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    directory = tmp_path_factory.mktemp("beta6-distributions")
    for name, options in (("sdist", []), ("direct", ["--wheel"])):
        run([sys.executable, "-m", "build", *options, "--outdir", str(directory / name)], cwd=ROOT)
    shutil.copy2(next((directory / "sdist").glob("*.tar.gz")), directory / "direct")
    return {name: directory / name for name in ("direct", "sdist")}


@pytest.fixture(scope="module", params=["direct", "sdist"])
def installed(
    request: pytest.FixtureRequest,
    distributions: dict[str, Path],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, Path]:
    uv = shutil.which("uv")
    assert uv is not None, "uv is required for isolated artifact installation"
    directory = tmp_path_factory.mktemp(f"beta6-installed-{request.param}")
    venv = directory / "venv"
    run([uv, "venv", "--python", sys.executable, str(venv)], cwd=directory)
    python = venv / "bin" / "python"
    wheel = next(distributions[request.param].glob("*.whl"))
    run([uv, "pip", "install", "--python", str(python), str(wheel)], cwd=directory)
    return directory, python


def probe(installed: tuple[Path, Path], code: str, *arguments: str) -> str:
    directory, python = installed
    script = textwrap.dedent(PREAMBLE) + textwrap.dedent(code)
    return run([str(python), "-I", "-c", script, *arguments], cwd=directory)


@pytest.mark.parametrize("name", ["direct", "sdist"])
def test_release_artifacts_pass_the_distribution_check(
    distributions: dict[str, Path], name: str
) -> None:
    script = ROOT / "scripts" / "ci" / "check_distribution_size.py"
    run([sys.executable, str(script), str(distributions[name])], cwd=ROOT)


def test_installed_beta6_public_models_and_versioned_bases(installed: tuple[Path, Path]) -> None:
    probe(
        installed,
        """
        from adcp.types.v32 import ListCreativesRequest

        import adcp.types.v32 as models
        import adcp.types.versioned_bases.v32 as bases

        assert ListCreativesRequest.schema_version == "3.2-beta.6"
        ListCreativesRequest.model_validate({})
        for module in (models, bases):
            assert len(module.__all__) > 190
            for name in module.__all__:
                getattr(module, name)
        """,
    )


def test_installed_beta6_validation_matches_source(installed: tuple[Path, Path]) -> None:
    probe(
        installed,
        """
        import adcp.types.v32 as models
        from adcp.validation.schema_loader import get_validator

        failures = []
        for tool, direction, model_name, payload, valid in json.loads(sys.argv[1]):
            validator = get_validator(tool, direction, version="3.2-beta.6")
            if validator is None or validator.is_valid(payload) is not valid:
                failures.append(("validator", tool, direction, payload))
            try:
                model = getattr(models, model_name).model_validate(payload)
            except ValueError:
                accepted = False
            else:
                accepted = True
                validator.validate(model.model_dump(mode="json", exclude_unset=True))
            if accepted is not valid:
                failures.append(("model", tool, direction, payload))
        assert not failures, failures
        """,
        json.dumps(PAYLOADS),
    )


def test_installed_beta6_tools_list_digest(installed: tuple[Path, Path]) -> None:
    probe(
        installed,
        """
        import hashlib

        from adcp.server import ADCPHandler, mcp_tools


        class Handler(ADCPHandler):
            async def get_products(self, params, context=None):
                return {"products": []}

            async def get_reporting_status(self, params, context=None):
                return {}

            def get_adcp_version(self):
                return sys.argv[1]


        tools = mcp_tools.get_tools_for_handler(
            Handler(), schema_mode="compact", advertise_output_schemas=True
        )
        canonical = json.dumps(tools, sort_keys=True, separators=(",", ":")).encode()
        assert hashlib.sha256(canonical).hexdigest() == sys.argv[2]
        """,
        BUNDLE,
        EXPECTED_PUBLIC_SHA256[BUNDLE],
    )
