from __future__ import annotations

import argparse
import json
import queue
import subprocess
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TextIO

from .contract_snapshot import SUPPORTED_PLATFORMS, tools_by_name


MCP_PROTOCOL_VERSION = "2025-06-18"


class ContractCaptureError(RuntimeError):
    """The pinned official MCP server did not return a complete tool contract."""


def write_json_atomically(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    with temporary_path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    temporary_path.replace(path)


def parse_configuration(values: list[str]) -> dict[str, str]:
    configuration: dict[str, str] = {}
    for value in values:
        key, separator, item = value.partition("=")
        if not separator or not key or not item:
            raise ContractCaptureError(
                f"capture configuration must use a non-empty key=value pair: {value!r}"
            )
        if key in configuration:
            raise ContractCaptureError(f"duplicate capture configuration key: {key}")
        configuration[key] = item
    return configuration


def start_line_reader(stream: TextIO, destination: queue.Queue[str | None]) -> None:
    def read_lines() -> None:
        try:
            for line in stream:
                destination.put(line)
        finally:
            destination.put(None)

    threading.Thread(target=read_lines, daemon=True).start()


def send_message(process: subprocess.Popen[str], message: dict[str, Any]) -> None:
    if process.stdin is None:
        raise ContractCaptureError("official MCP server stdin is unavailable")
    process.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
    process.stdin.flush()


def receive_response(
    messages: queue.Queue[str | None],
    *,
    request_id: str,
    timeout_seconds: float,
    stderr_lines: list[str],
) -> dict[str, Any]:
    while True:
        try:
            line = messages.get(timeout=timeout_seconds)
        except queue.Empty as error:
            detail = "\n".join(stderr_lines[-20:])
            raise ContractCaptureError(
                f"timed out waiting for MCP response {request_id!r}\n{detail}"
            ) from error
        if line is None:
            detail = "\n".join(stderr_lines[-20:])
            raise ContractCaptureError(
                f"official MCP server exited before response {request_id!r}\n{detail}"
            )
        try:
            message = json.loads(line)
        except json.JSONDecodeError as error:
            raise ContractCaptureError(f"official MCP server emitted non-JSON stdout: {line!r}") from error
        if not isinstance(message, dict):
            raise ContractCaptureError("official MCP server emitted a non-object JSON-RPC message")
        if message.get("id") != request_id:
            continue
        if "error" in message:
            raise ContractCaptureError(
                f"official MCP server rejected {request_id!r}: {message['error']!r}"
            )
        return message


def start_stderr_reader(stream: TextIO, destination: list[str]) -> None:
    def read_lines() -> None:
        destination.extend(line.rstrip("\r\n") for line in stream)

    threading.Thread(target=read_lines, daemon=True).start()


def capture_stdio_contract(
    command: list[str],
    *,
    platform: str,
    repository: str,
    version: str,
    revision: str,
    configuration: dict[str, str],
    timeout_seconds: float,
) -> dict[str, Any]:
    if not command:
        raise ContractCaptureError("an official MCP server command is required")
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        bufsize=1,
    )
    if process.stdout is None or process.stderr is None:
        process.kill()
        raise ContractCaptureError("official MCP server pipes are unavailable")
    messages: queue.Queue[str | None] = queue.Queue()
    stderr_lines: list[str] = []
    start_line_reader(process.stdout, messages)
    start_stderr_reader(process.stderr, stderr_lines)
    try:
        initialize_request = {
            "jsonrpc": "2.0",
            "id": "initialize-1",
            "method": "initialize",
            "params": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "official-contract-capture", "version": "1"},
            },
        }
        send_message(process, initialize_request)
        initialize_response = receive_response(
            messages,
            request_id="initialize-1",
            timeout_seconds=timeout_seconds,
            stderr_lines=stderr_lines,
        )
        send_message(
            process,
            {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        )

        pages = []
        cursor: str | None = None
        page_number = 1
        while True:
            request_id = f"tools-list-{page_number}"
            params = {} if cursor is None else {"cursor": cursor}
            request = {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": "tools/list",
                "params": params,
            }
            send_message(process, request)
            response = receive_response(
                messages,
                request_id=request_id,
                timeout_seconds=timeout_seconds,
                stderr_lines=stderr_lines,
            )
            pages.append({"request": request, "response": response})
            result = response.get("result")
            if not isinstance(result, dict):
                raise ContractCaptureError(f"{request_id} response has no result object")
            next_cursor = result.get("nextCursor")
            if next_cursor is None:
                break
            if not isinstance(next_cursor, str) or not next_cursor:
                raise ContractCaptureError(f"{request_id} returned an invalid nextCursor")
            cursor = next_cursor
            page_number += 1

        snapshot = {
            "schema_version": 1,
            "platform": platform,
            "upstream": {
                "repository": repository,
                "version": version,
                "revision": revision,
            },
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "capture": {
                "transport": "stdio",
                "protocol_version": MCP_PROTOCOL_VERSION,
                "configuration": configuration,
                "server_info": initialize_response.get("result", {}).get("serverInfo", {}),
            },
            "tools_list": {"pages": pages},
        }
        tools_by_name(snapshot)
        return snapshot
    finally:
        if process.stdin is not None:
            process.stdin.close()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)


def parser() -> argparse.ArgumentParser:
    command_parser = argparse.ArgumentParser(
        description="Capture the complete tools/list contract from a pinned official stdio MCP server."
    )
    command_parser.add_argument("--platform", required=True, choices=SUPPORTED_PLATFORMS)
    command_parser.add_argument("--repository", required=True)
    command_parser.add_argument("--version", required=True)
    command_parser.add_argument("--revision", required=True)
    command_parser.add_argument("--configuration", action="append", default=[])
    command_parser.add_argument("--timeout-seconds", type=float, default=30.0)
    command_parser.add_argument("--output", required=True, type=Path)
    command_parser.add_argument("command", nargs=argparse.REMAINDER)
    return command_parser


def main(argv: list[str] | None = None) -> int:
    arguments = parser().parse_args(argv)
    command = arguments.command[1:] if arguments.command[:1] == ["--"] else arguments.command
    try:
        snapshot = capture_stdio_contract(
            command,
            platform=arguments.platform,
            repository=arguments.repository,
            version=arguments.version,
            revision=arguments.revision,
            configuration=parse_configuration(arguments.configuration),
            timeout_seconds=arguments.timeout_seconds,
        )
        write_json_atomically(arguments.output, snapshot)
        print(
            json.dumps(
                {"output": str(arguments.output), "tool_count": len(tools_by_name(snapshot))},
                sort_keys=True,
            )
        )
        return 0
    except (ContractCaptureError, OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
