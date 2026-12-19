# AMCL 桌面工作区

默认入口是项目根目录的 `main.py`。它分派桌面、MCP 和子进程模式。桌面初始化在 `startup.py`，主窗口的服务与各页之间的连接在 `window.py`。

| 想改的内容 | 对应文件 |
| --- | --- |
| 双栏启动页、当前实例卡片 | 上级目录的 `version_home.py`、`qml/SelectionCard.qml`、`qml/InstanceLibrary.qml` 和它们的 Python 适配层 |
| 横向主导航、竖向分区菜单、教程定位 | `qml/Navigation.qml`、`tab_host.py`、上级目录的 `left_menu.py` |
| 资源中心首页 | `qml/Resources.qml`、上级目录的 `resource_center.py` |
| 实例与联机概览 | `qml/Overview.qml`、上级目录的 `instance_manager.py` 和 `online_center.py` |
| AI 工作区会话列表 | `qml/Sessions.qml`、`launcher_app/ai/ai_focus_mode.py` |
| 动效、交互态和颜色 | `qml/ActionButton.qml`、`quick_surface.py`、上级目录的 `ui_tokens.py` |
| 系统窗口边框、缩放、拖放、退出 | `window_frame.py`、`window_events.py` |
| 实例管理、启动进程、导入下载 | `library.py`、`sessions.py`、`tasks.py` |
| 设置、AI 停靠、独立联机窗口 | `panels.py` |

QML 组件通过属性接收展示数据，通过信号报告点击。下载、启动、账号操作及确认仍由 Python 里原有的业务入口执行。首页左侧的启动操作读取右侧列表选中的实例；服务端模式复用相同位置。右侧边缘的 AI 按钮打开独立对话窗口。

共享主窗口（`WorkspaceShell`）现在由 `quick_window.py` 的 `QuickWindowSurface` 直接载入 `QQuickView`，页面是同一 QML 场景里的 Item；旧包装、独立设置/弹窗和未迁的兼容层仍使用 `QuickSurface`（`QQuickWidget`）与 `QuickDialog`（`QQuickView`）。`QuickWindowSurface` 提供少量 QWidget 风格兼容方法（`window()`、`windowHandle()`、`rect()` 等）；需要 QWidget 父窗口的 `QFileDialog` 静态调用通过 `widget_parent()` 退化为无父窗口的模态对话框。新增 Qt QML 模块依赖时同步更新 `tools/pyinstaller_hooks/hook-PySide6.QtQml.py`，并验证独立程序启动。

开发时运行 `.venv\Scripts\python.exe main.py`。可以通过 `AML_DATA_DIR` 指向空目录试用独立配置。导航点击回归测试位于 `tests/ui/test_quick_navigation.py`。
