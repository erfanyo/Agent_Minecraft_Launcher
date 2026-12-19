"""AMCL process entry point."""
import json
import os
import sys
import tempfile

if __name__ == '__main__' and '--amcl-java-probe' in sys.argv:
    _probe_index = sys.argv.index('--amcl-java-probe')
    _probe_java = sys.argv[_probe_index + 1]
    _probe_output = sys.argv[_probe_index + 2]
    from launcher_app.runtime.java_manager import java_version_probe
    _probe_major, _probe_error = java_version_probe(_probe_java)
    with open(_probe_output, 'w', encoding='utf-8') as _probe_file:
        json.dump({'major': _probe_major, 'error': _probe_error}, _probe_file, ensure_ascii=False)
    raise SystemExit(0 if _probe_major else 1)
_CI_STARTUP_SMOKE = __name__ == '__main__' and '--amcl-ci-smoke' in sys.argv
if _CI_STARTUP_SMOKE:
    sys.argv.remove('--amcl-ci-smoke')
    # Windows 单文件包只携带实际使用的 qwindows 平台插件；源码 CI 才用 offscreen。
    if not (getattr(sys, 'frozen', False) and sys.platform == 'win32'):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    os.environ.setdefault('AML_DATA_DIR', os.path.join(tempfile.gettempdir(), 'amcl-ci-smoke'))
# Wayland does not expose top-level window coordinates needed to align the
# floating AI wallpaper with the main window. Prefer XWayland when DISPLAY is
# available, with native Wayland as fallback; respect an explicit user choice.
# WSLg also needs software rendering for its translucent Qt window.
# This must run before importing PySide6.
if __name__ == '__main__' and not _CI_STARTUP_SMOKE:
    if sys.platform.startswith('linux') and os.environ.get('DISPLAY'):
        os.environ.setdefault('QT_QPA_PLATFORM', 'xcb;wayland')
    try:
        from os_platform.system import is_wsl
        if is_wsl():
            os.environ.setdefault('QT_OPENGL', 'software')
            os.environ.setdefault('LIBGL_ALWAYS_SOFTWARE', '1')
    except Exception:
        pass
if __name__ == '__main__' and '--amcl-memory-relief' in sys.argv:
    from launcher_app.runtime.memory_relief import main as memory_relief_main
    raise SystemExit(memory_relief_main(sys.argv[sys.argv.index('--amcl-memory-relief') + 1]))
# Dispatch before importing Qt or constructing the launcher in the helper process.
if __name__ == '__main__' and '--amcl-plugin-web-window' in sys.argv:
    from launcher_app.extensions.plugin_web_worker import main as web_window_main
    raise SystemExit(web_window_main())
if __name__ == '__main__' and '--amcl-server-host' in sys.argv:
    from launcher_app.servers.server_host import main as server_host_main
    _server_host_index = sys.argv.index('--amcl-server-host')
    raise SystemExit(server_host_main(sys.argv[_server_host_index + 1:]))
if __name__ == "__main__":
    import sys as _sys
    if "--mcp" in _sys.argv:
        # MCP 服务模式(stdio):供外部 AI 宿主调用启动器工具,不启动 GUI
        from launcher_app.browser.mcp_server import serve
        serve()
        raise SystemExit(0)
    if "--mcp-http" in _sys.argv:
        # MCP Streamable-HTTP 模式:POST /mcp → 供「http」连接。--mcp-http [port]
        from launcher_app.browser.mcp_server import serve_http
        port = 8766
        try:
            i = _sys.argv.index("--mcp-http")
            if i + 1 < len(_sys.argv) and _sys.argv[i + 1].isdigit():
                port = int(_sys.argv[i + 1])
        except Exception:
            pass
        serve_http(port=port)
        raise SystemExit(0)
    from launcher_app.ui.workspace.startup import run_gui
    run_gui(_CI_STARTUP_SMOKE)
else:
    from launcher_app.ui.workspace.window import MainWindow
