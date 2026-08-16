"""Run bounded subprocesses and return normalized execution receipts."""

from __future__ import annotations

import os
import signal
import subprocess
from pathlib import Path
from typing import Any, Sequence


def _popen_start_kwargs() -> dict[str, Any]:
    if os.name != "nt":
        return {"start_new_session": True}
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    return {"creationflags": creationflags} if creationflags else {}


def _kill_process_tree(process: subprocess.Popen[Any]) -> None:
    if os.name != "nt":
        try:
            os.killpg(process.pid, signal.SIGKILL)
            return
        except ProcessLookupError:
            return
        except OSError:
            pass
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
                check=False,
            )
            if process.poll() is not None:
                return
        except (OSError, subprocess.TimeoutExpired):
            pass
    process.kill()


def _output_tail(value: str | bytes, limit: int = 8000) -> str:
    text = (
        value.decode("utf-8", errors="replace")
        if isinstance(value, bytes)
        else value
    )
    return text if len(text) <= limit else text[-limit:]


def _merge_process_output(
    first: str | bytes | None,
    second: str | bytes | None,
) -> str:
    """Normalize mixed subprocess output without duplicating a captured prefix."""

    first_text = _output_tail(first or "", 1_000_000_000)
    second_text = _output_tail(second or "", 1_000_000_000)
    if second_text.startswith(first_text):
        return second_text
    return first_text + second_text


def _drain_terminated_process(
    process: subprocess.Popen[str],
    *,
    timeout: float = 5.0,
) -> tuple[str | bytes | None, str | bytes | None]:
    """Drain a terminated process with bounded waits only."""

    try:
        return process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        try:
            process.kill()
        except OSError:
            pass
        try:
            stdout, stderr = process.communicate(timeout=1.0)
        except subprocess.TimeoutExpired as final_exc:
            stdout, stderr = final_exc.stdout, final_exc.stderr
            for stream in (process.stdout, process.stderr):
                if stream is not None:
                    stream.close()
        return (
            _merge_process_output(exc.stdout, stdout),
            _merge_process_output(exc.stderr, stderr),
        )


def run_process(
    command: Sequence[str],
    cwd: Path,
    *,
    timeout: float,
    output_limit: int = 8000,
    environment: dict[str, str] | None = None,
    output_encoding: str | None = None,
) -> dict[str, Any]:
    """Run one command with a hard timeout and normalized bounded output."""

    try:
        process = subprocess.Popen(
            list(command),
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding=output_encoding,
            env=environment,
            **_popen_start_kwargs(),
        )
    except OSError as exc:
        return {
            "status": "tool_error",
            "command": list(command),
            "exit_code": None,
            "stdout": "",
            "stderr": str(exc),
        }
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        _kill_process_tree(process)
        stdout, stderr = _drain_terminated_process(process)
        return {
            "status": "timeout",
            "command": list(command),
            "exit_code": None,
            "stdout": _output_tail(
                _merge_process_output(exc.stdout, stdout),
                output_limit,
            ),
            "stderr": _output_tail(
                _merge_process_output(exc.stderr, stderr),
                output_limit,
            ),
        }
    return {
        "status": "pass" if process.returncode == 0 else "fail",
        "command": list(command),
        "exit_code": process.returncode,
        "stdout": _output_tail(stdout, output_limit),
        "stderr": _output_tail(stderr, output_limit),
    }
