from __future__ import annotations

import argparse
import ctypes
import os
import shlex
import signal
import subprocess
from pathlib import Path
from typing import Any


def add_codex_arguments(
    parser: argparse.ArgumentParser,
    *,
    default_codex: str | Path = "codex",
) -> None:
    parser.add_argument("--codex", default=str(default_codex))
    parser.add_argument(
        "--codex-command",
        help="Codex command prefix, for example: npx.cmd -y @openai/codex@0.145.0",
    )
    parser.add_argument(
        "--codex-npx-version",
        help="Run Codex through npx with the requested @openai/codex version.",
    )


def codex_command_prefix(args: argparse.Namespace) -> list[str]:
    if getattr(args, "codex_npx_version", None):
        npx = "npx.cmd" if os.name == "nt" else "npx"
        return [npx, "-y", f"@openai/codex@{args.codex_npx_version}"]
    if getattr(args, "codex_command", None):
        return split_command(args.codex_command)
    codex = getattr(args, "codex", "codex")
    return [str(codex)]


def split_command(command: str) -> list[str]:
    if os.name != "nt":
        return shlex.split(command)
    ctypes.windll.shell32.CommandLineToArgvW.argtypes = [
        ctypes.c_wchar_p,
        ctypes.POINTER(ctypes.c_int),
    ]
    ctypes.windll.shell32.CommandLineToArgvW.restype = ctypes.POINTER(ctypes.c_wchar_p)
    argc = ctypes.c_int()
    argv = ctypes.windll.shell32.CommandLineToArgvW(command, ctypes.byref(argc))
    if not argv:
        raise ValueError(f"cannot parse command prefix: {command}")
    try:
        return [argv[index] for index in range(argc.value)]
    finally:
        ctypes.windll.kernel32.LocalFree(argv)


def format_command(command: list[str]) -> str:
    if os.name == "nt":
        return subprocess.list2cmdline(command)
    return shlex.join(command)


def normalize_trace_text(text: object) -> str:
    return str(text).replace("\\\\", "/").replace("\\", "/").lower()


def contains_path(text: object, needles: list[str] | tuple[str, ...]) -> bool:
    normalized = normalize_trace_text(text)
    return any(normalize_trace_text(needle) in normalized for needle in needles)


def popen_start_kwargs() -> dict[str, Any]:
    if os.name != "nt":
        return {"start_new_session": True}
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    return {"creationflags": creationflags} if creationflags else {}


def kill_process_tree(process: subprocess.Popen[Any]) -> None:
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


def communicate_or_kill(
    process: subprocess.Popen[Any],
    *,
    input_data: bytes | str | None = None,
    timeout: int | float | None = None,
) -> tuple[int | None, bool]:
    try:
        process.communicate(input=input_data, timeout=timeout)
        return process.returncode, False
    except subprocess.TimeoutExpired:
        kill_process_tree(process)
        process.communicate()
        return None, True
