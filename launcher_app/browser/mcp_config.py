"""Shared MCP client configuration formatting and validation.

The launcher agent consumes these entries on the next AI request. Saving a
configuration is intentionally separate from connecting to the remote server.
"""
import shlex
from urllib.parse import urlsplit


_STDIO_TRANSPORTS = ("stdio", "local", "command", "process")


def format_mcp_entry(client: dict) -> str:
    """Legacy one-line form: HTTP URL or ``name>=command``."""
    if (client.get("transport") or "http").strip().lower() in _STDIO_TRANSPORTS:
        command = client.get("command")
        if isinstance(command, list):
            command = shlex.join([str(value) for value in command])
        return f"{client.get('name', 'mcp')}>={command or ''}"
    return client.get("url", "")


def format_mcp_entries(clients: list) -> str:
    return ";".join(format_mcp_entry(client) for client in clients or []
                    if isinstance(client, dict))


def parse_mcp_entries(text: str) -> list:
    """Parse the legacy semicolon form while preserving its comma compatibility."""
    entries = []
    raw = (text or "").replace(",", ";")
    for index, line in enumerate(raw.split(";")):
        line = line.strip()
        if not line:
            continue
        if ">=" in line:
            name, command = line.split(">=", 1)
            name = name.strip() or f"mcp{index + 1}"
            try:
                command_list = shlex.split(command.strip())
            except Exception:
                command_list = [command.strip()] if command.strip() else []
            if command_list:
                entries.append({"name": name, "transport": "stdio", "command": command_list})
        else:
            entries.append({"name": f"mcp{index + 1}", "transport": "http", "url": line.strip()})
    return entries


def mcp_client_rows(clients: list) -> list:
    """Flatten persisted entries for editable Quick delegates."""
    rows = []
    for index, client in enumerate(clients or []):
        if not isinstance(client, dict):
            continue
        transport = (client.get("transport") or "http").strip().lower()
        name = str(client.get("name") or f"mcp{index + 1}")
        if transport in _STDIO_TRANSPORTS:
            command = client.get("command", "")
            if isinstance(command, list):
                command = shlex.join([str(value) for value in command])
            rows.append({"name": name, "transport": "stdio", "target": str(command or "")})
        else:
            rows.append({"name": name, "transport": "http", "target": str(client.get("url", "") or "")})
    return rows


def parse_mcp_client_rows(rows: list) -> list:
    """Validate Quick rows without attempting network or subprocess connections."""
    if hasattr(rows, "toVariant"):
        rows = rows.toVariant()
    clients = []
    for index, row in enumerate(rows or []):
        if not isinstance(row, dict):
            raise ValueError(f"第 {index + 1} 个 MCP 条目的格式不正确。")
        name = str(row.get("name") or "").strip() or f"mcp{index + 1}"
        target = str(row.get("target") or "").strip()
        transport = str(row.get("transport") or "http").strip().lower()
        if transport == "http":
            if not target:
                raise ValueError(f"第 {index + 1} 个 MCP 条目缺少 HTTP 地址。")
            parsed = urlsplit(target)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValueError(f"第 {index + 1} 个 MCP 条目的 HTTP 地址无效。")
            clients.append({"name": name, "transport": "http", "url": target})
        elif transport in _STDIO_TRANSPORTS:
            if not target:
                raise ValueError(f"第 {index + 1} 个 MCP 条目缺少 stdio 命令。")
            try:
                command = shlex.split(target)
            except ValueError as error:
                raise ValueError(f"第 {index + 1} 个 MCP 条目的 stdio 命令引号不完整。") from error
            if not command:
                raise ValueError(f"第 {index + 1} 个 MCP 条目缺少 stdio 命令。")
            clients.append({"name": name, "transport": "stdio", "command": command})
        else:
            raise ValueError(f"第 {index + 1} 个 MCP 条目使用了不支持的传输方式。")
    return clients
