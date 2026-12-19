# -*- coding: utf-8 -*-
"""本体 MCP Server 功能:把启动器工具暴露给外部 AI 宿主(MCP 客户端)。

服务默认不启动；在设置 → MCP Server 中按需点启动。仅绑定 127.0.0.1。
"""
import threading
from pathlib import Path

FEATURE_ID = "mcp_server"
FEATURE_NAME = "MCP Server"
FEATURE_DESCRIPTION = "把启动器工具暴露给 MCP 客户端(Claude Desktop/VS Code 等),让外部 AI 能调用启动器能力。默认关闭,按需拉起到本地端口。"
FEATURE_VERSION = "0.2.0"
FEATURE_API_VERSION = 1

_MCP_PAGE = Path(__file__).resolve().parents[1] / "ui" / "workspace" / "qml" / "McpServerPage.qml"

# 全局:插件内维护的服务实例(附到模块,避免多实例)
_srv = None
_srv_lock = threading.Lock()


def _get_server(port: int):
    global _srv
    with _srv_lock:
        if _srv is None:
            from launcher_app.browser.mcp_server import MCPHttpServer
            _srv = MCPHttpServer("127.0.0.1", port)
        elif _srv.port != port:
            _srv.stop()
            from launcher_app.browser.mcp_server import MCPHttpServer
            _srv = MCPHttpServer("127.0.0.1", port)
        return _srv


def status(port: int = 8766) -> dict:
    srv = _srv
    running = bool(srv is not None and getattr(srv, "port", port) == port and srv.is_running())
    return {"running": running, "url": f"http://127.0.0.1:{port}/mcp" if running else ""}


def start_server(port: int = 8766) -> bool:
    try:
        srv = _get_server(int(port))
        srv.start()
        return True
    except Exception:
        return False


def stop_server() -> bool:
    srv = _srv
    if srv is not None:
        srv.stop()
        return True
    return False


def register(api):
    # ---- AI 工具:让启动器 AI 能查 MCP 服务状态 ----
    def mcp_status(args: dict):
        port = int((args or {}).get("port", 8766))
        st = status(port)
        return ("✅ MCP Server 运行中: " + st["url"] if st["running"]
                else "❌ MCP Server 未运行(可在 设置→MCP Server 启动)")

    api.register_tool(name="mcp_status", description="查询本启动器 MCP Server(HTTP)是否在运行。",
                      parameters={"type": "object",
                                  "properties": {"port": {"type": "integer", "description": "端口,默认 8766"}},
                                  "required": []},
                      handler=mcp_status)

    def setup(root):
        from settings import load_settings
        port = int(api.get_config("port", 8766) or 8766)
        root.setProperty("port", port)
        from launcher_app.browser.mcp_config import format_mcp_entries
        root.setProperty("clients", format_mcp_entries(load_settings().get("mcp_clients", [])))

        def refresh():
            state = status(root.property("port"))
            root.setProperty("address", state["url"] if state["running"] else "")
            root.setProperty("message", "运行中" if state["running"] else "未运行")

        def start():
            if start_server(root.property("port")):
                refresh()
            else:
                root.setProperty("message", "启动失败，请检查端口是否已被占用。")

        def stop():
            stop_server()
            refresh()

        def change_port(port):
            api.set_config("port", port)
            refresh()

        root.startRequested.connect(start)
        root.stopRequested.connect(stop)
        root.portEdited.connect(change_port)
        refresh()

    api.register_settings_page(api.qml_page(_MCP_PAGE.read_text(encoding="utf-8"), setup))
