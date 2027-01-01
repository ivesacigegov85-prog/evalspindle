"""Explicitly trusted subprocesses. A disposable cwd is not an OS sandbox."""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ..core.models import AgentSpec, Reply, Turn, canonical
from ..core.safety import AgentError


async def terminate(process: asyncio.subprocess.Process) -> None:
    if sys.platform == "win32":
        if process.returncode is None:
            with contextlib.suppress(OSError):
                killer = await asyncio.create_subprocess_exec(
                    str(Path(os.environ["SYSTEMROOT"]) / "System32" / "taskkill.exe"),
                    "/PID",
                    str(process.pid),
                    "/F",
                    "/T",
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                await killer.wait()
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    if process.returncode is None:
        with contextlib.suppress(ProcessLookupError):
            process.kill()
    # A pipe that filled after rejecting an oversized reply can block wait() even
    # after the OS has killed the process. Drain buffered bytes without retaining them.
    with contextlib.suppress(TimeoutError, OSError):
        async with asyncio.timeout(2):
            if process.stdout:
                while await process.stdout.read(65536):
                    pass
            await process.wait()


async def local_process(turn: Turn, agent: AgentSpec, limit: int) -> Reply:
    cmd = agent.command
    if agent.adapter == "python":
        cmd = [
            sys.executable,
            "-I",
            str(Path(__file__).with_name("worker.py")),
            agent.target or "",
            str(Path.cwd()),
        ]
    env = {
        k: os.environ[k]
        for k in ("PATH", "SYSTEMROOT", "WINDIR", "LANG", "LC_ALL", "PATHEXT")
        if k in os.environ
    }
    env.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8", EVALSPINDLE_MAX_OUTPUT_TOKENS=str(limit))
    args: dict[str, Any]
    if sys.platform == "win32":
        args = {"creationflags": subprocess.CREATE_NO_WINDOW}
    else:
        args = {"start_new_session": True}
    with tempfile.TemporaryDirectory(prefix="evalspindle-") as work:
        env.update(HOME=work, TEMP=work, TMP=work, TMPDIR=work, USERPROFILE=work)
        child = await asyncio.create_subprocess_exec(
            *cmd,
            env=env,
            cwd=work,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            **args,
        )
        try:
            assert child.stdin and child.stdout

            async def send() -> None:
                assert child.stdin
                with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                    child.stdin.write(canonical(turn).encode() + b"\n")
                    await child.stdin.drain()
                child.stdin.close()

            async def read() -> bytes:
                assert child.stdout
                buffer = bytearray()
                while chunk := await child.stdout.read(32768):
                    buffer.extend(chunk)
                    if len(buffer) > 1_000_000:
                        raise AgentError("Agent output exceeds 1 MB")
                return bytes(buffer)

            _, data = await asyncio.gather(send(), read())
            if await child.wait():
                raise AgentError(f"Process exited with status {child.returncode}")
            try:
                return Reply.model_validate_json(data)
            except ValidationError as exc:
                raise AgentError("Process must return one JSON Reply on stdout") from exc
        finally:
            await terminate(child)
