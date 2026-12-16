"""A stuck child is a failing bounded contract, never successful evidence."""

import asyncio
import signal
import sys

import pytest

from ._reliable_support import ServiceProcess


async def _blocked_service(*, pipe_holding_descendant: bool = False) -> asyncio.subprocess.Process:
    script = (
        "import json, subprocess, sys; "
        "descendant = subprocess.Popen([sys.executable, '-c', "
        "'import time; time.sleep(60)']); "
        "print(json.dumps({'point': 'blocked', 'backend_pid': descendant.pid}), flush=True); "
        "sys.stdin.read()"
        if pipe_holding_descendant
        else 'import sys; print(\'{"point":"blocked"}\', flush=True); sys.stdin.read()'
    )
    return await asyncio.wait_for(
        asyncio.create_subprocess_exec(
            sys.executable,
            "-u",
            "-c",
            script,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            start_new_session=True,
        ),
        10,
    )


async def test_parent_deadline_reports_exact_child_and_only_kills_its_owned_process():
    blocked = ServiceProcess(await _blocked_service(), "deadline-probe")
    independent = ServiceProcess(await _blocked_service(), "independent-probe")
    try:
        await blocked.event("blocked")
        await independent.event("blocked")
        with pytest.raises(
            AssertionError, match=r"role=deadline-probe .*deadline:never .*last_point=blocked"
        ):
            await blocked.event("never", timeout_seconds=0)
        await blocked.kill()
        assert blocked.process.returncode is not None
        assert independent.process.returncode is None
    finally:
        await blocked.kill()
        await independent.kill()


async def test_kill_stops_descendants_holding_service_pipes():
    service = ServiceProcess(
        await _blocked_service(pipe_holding_descendant=True), "descendant-probe"
    )
    try:
        await service.event("blocked")
        assert service.process.stdout is not None
        await asyncio.wait_for(asyncio.gather(service.kill(), service.kill()), 5)
        assert await asyncio.wait_for(service.process.stdout.read(), 1) == b""
    finally:
        await service.kill()

    assert service.process.returncode == -signal.SIGKILL
