# -*- coding: utf-8 -*-
"""服务端详情页:与客户端实例详情同构(同一个 CenterShell 骨架、同一套章节风格)。

为什么单独成文件而不是塞进 ``instance_manager``:那边是 1300+ 行且承载客户端
全部逻辑,把服务端并进去既难读也容易碰坏已跑通的路径。``CenterShell`` 本来就是
为「多页面共用一套左菜单+右面板」设计的,这里新建一个用同一骨架即为「同一套配置」。

**「高级选项」折叠分组**:KubeJS、server.properties 这类不是每天都碰的东西收进
可折叠分组;展开状态按**服务端各自**记忆(写进该服务端的 ``.amcl-server.json``),
这样「工作服」和「和朋友玩的那个服」互不干扰。
"""
from __future__ import annotations

from launcher_app.core.i18n import t
import os

from PySide6.QtCore import QObject, QUrl

from launcher_app.ui.quick_center import PageHandle, QuickCenterShell
from launcher_app.ui.workspace.quick_theme import QML_DIR, theme
from launcher_app.servers.server_packs import (list_servers, read_candidate_report,
                          read_server_ui_state, write_server_ui_state)

#: 高级选项分组的持久化键
ADVANCED_KEY = 'advanced_open'


def server_sections():
    """章节定义(名称, 分组 id 或 None)。分组 id 为 None 表示顶层章节。

    抽成纯数据便于单测断言「服务端与客户端章节对齐」这件事本身。
    """
    return [
        ('概览', None),
        ('Mod', None),
        ('玩家名单', None),
        ('运行配置', None),
        ('备份·存档', None),
        ('高级选项', '__group__'),
        ('server.properties', 'advanced'),
        ('诊断', 'advanced'),
    ]


class ServerDetailsController:
    """Shared server-details behavior bound to an existing ServerDetails.qml root."""

    # ---------- 生命周期 ----------
    def reveal(self):
        """Reveal the current page without rebuilding the shared Quick scene."""
        self._root.reveal()

    def set_server(self, server: dict, force: bool = False):
        """填充某个服务端记录;同一个服务端重复调用直接跳过(避免无谓重建)。"""
        if server is None:
            self._clear()
            return
        server_id = server.get('id')
        if (not force and self.shell is not None
                and getattr(self, 'server_id', None) == server_id):
            return
        self.server = server
        self.server_id = server_id
        self.server_dir = server.get('path') or ''
        self._rebuild()

    def _drop_shell(self):
        """销毁当前菜单/页面模型,并清掉共享场景里的旧章节页。"""
        if self.shell is not None:
            self.shell.detach()
            self.shell = None
        self._root.setProperty("entries", [])
        self._root.setProperty("active", -1)
        self._root.setProperty("openingRoutes", [])
        placeholder = self._placeholder.rootObject()
        self._root.clearPages(placeholder)
        self._root.showPage(placeholder)

    def _clear(self):
        self._drop_shell()
        self.server = None
        self.server_id = None

    def _rebuild(self):
        self._drop_shell()
        self.shell = QuickCenterShell(self._root, self.surface, host=self.host)
        opened = bool(read_server_ui_state(self.server, ADVANCED_KEY, False))
        for label, group in server_sections():
            if group == '__group__':
                self.shell.add_section_group('advanced', label, open_state=opened)
            elif group:
                self.shell.add_grouped_section(
                    group, label, self._builder_for(label), lazy=True)
            else:
                self.shell.add_section(label, self._builder_for(label), lazy=label != '概览')
        if os.path.isdir(os.path.join(self.server_dir, 'kubejs')):
            from launcher_app.features.kubejs_tools import FEATURE_NAME, build_page
            self.shell.add_grouped_section('advanced', FEATURE_NAME,
                                           lambda: build_page(self.server_dir, 'server', self._create_page),
                                           lazy=True)
        self.shell.menu.groupToggled.connect(self._persist_advanced)
        self.shell.switch_to(0)

    def _persist_advanced(self, group_id: str, opened: bool):
        if group_id == 'advanced' and self.server is not None:
            write_server_ui_state(self.server, ADVANCED_KEY, bool(opened))

    def _builder_for(self, label: str):
        return {
            '概览': self._build_overview,
            'Mod': self._build_mods,
            '玩家名单': self._build_players,
            '运行配置': self._build_runtime,
            '备份·存档': self._build_backups,
            'server.properties': self._build_properties,
            '诊断': self._build_diagnosis,
        }[label]

    # ---------- 各章节 ----------
    def _create_page(self, component: str, properties: dict):
        """Create one section page as a child of the shared ServerDetails scene."""
        url = QUrl.fromLocalFile(str(QML_DIR / component)).toString()
        item = self._root.createPage(url, {"colors": theme(), **properties})
        if item is None:
            raise RuntimeError(f"服务端详情页加载失败: {component}")
        return PageHandle(item)

    def _report_page(self, heading, summary, files=()):
        return self._create_page("ServerReport.qml", {
            "heading": t(heading), "summary": summary, "files": list(files),
        })

    def _build_overview(self) -> QWidget:
        report = (self.server or {}).get('report') or {}
        rows = [
            ('名称', (self.server or {}).get('name') or '未命名'),
            ('类型', '候选服务端' if (self.server or {}).get('candidate') else '普通服务端'),
            ('Minecraft', report.get('minecraftVersion') or '未确认'),
            ('加载器', f"{report.get('loader', 'unknown')} {report.get('loaderVersion') or ''}".strip()),
            ('目录', self.server_dir or '未确认'),
            ('验证状态', (report.get('verification') or {}).get('label') or '未验证'),
        ]
        lines = [f'{t(name)}：{value}' for name, value in rows]
        warnings = report.get('warnings') or []
        if warnings:
            lines.extend(('', t('转换时的提醒')))
            lines.extend('· ' + str(item) for item in warnings)
        return self._report_page('概览', '\n'.join(lines))

    def _build_mods(self) -> QWidget:
        names = listable_mods(os.path.join(self.server_dir, 'mods'))
        disabled = sum(is_disabled(name) for name in names)
        summary = t('共 {v0} 个：启用 {v1} · 已停用 {v2}').format(
            v0=len(names), v1=len(names) - disabled, v2=disabled)
        return self._report_page('Mod', summary, [
            {'caption': f'{t(state_text(name))}  ·  {name}', 'disabled': is_disabled(name)}
            for name in names])

    def _build_players(self):
        from launcher_app.servers.server_detail_forms import player_page_properties, setup_player_page
        page = self._create_page('ServerPlayers.qml', player_page_properties())
        setup_player_page(page.rootObject(), self.server_dir)
        return page

    def _build_runtime(self):
        from launcher_app.servers.server_detail_forms import runtime_page_properties, setup_runtime_page
        page = self._create_page('ServerRuntime.qml',
                                 runtime_page_properties(self.server_dir, self.server.get('report') or {}))
        setup_runtime_page(page.rootObject(), self.server_dir)
        return page

    def _build_backups(self) -> QWidget:
        lines = []
        rows = [
            ('世界目录', os.path.join(self.server_dir, 'world')),
            ('mods', os.path.join(self.server_dir, 'mods')),
            ('crash-reports', os.path.join(self.server_dir, 'crash-reports')),
        ]
        for name, path in rows:
            exists = os.path.isdir(path)
            count = ''
            if exists:
                try:
                    count = f'（{len(os.listdir(path))} 项）'
                except OSError:
                    count = ''
            state = '存在' if exists else '不存在'
            lines.append(f'{t(name)}：{t(state)}{count}')
        world_size = self._dir_size(os.path.join(self.server_dir, 'world'))
        lines.append(f"{t('世界占用')}：{world_size}")
        return self._report_page('备份·存档', '\n'.join(lines))

    @staticmethod
    def _dir_size(path: str) -> str:
        """世界目录大小(人类可读);失败返回「未知」。"""
        if not os.path.isdir(path):
            return '未知'
        total = 0
        for base, _dirs, files in os.walk(path):
            for name in files:
                try:
                    total += os.path.getsize(os.path.join(base, name))
                except OSError:
                    continue
        for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
            if total < 1024 or unit == 'TB':
                return f'{total:.1f} {unit}' if unit != 'B' else f'{total} B'
            total /= 1024.0
        return '未知'

    def _build_properties(self) -> QWidget:
        from launcher_app.servers.server_properties_io import properties_path, server_running
        from launcher_app.servers.server_properties_ui import edit_server_properties
        directory = self.server_dir
        path = properties_path(directory)

        def description(message=''):
            if not os.path.isfile(path):
                state = t('⚠ 还没有 server.properties（服务端首次启动后会自动生成）。')
            elif server_running(directory):
                state = t('⛔ 服务端正在运行：现在不能改配置，请先停止服务端。')
            else:
                state = t('✅ 可以编辑。')
            return '\n'.join(filter(None, [t('文件：{v0}').format(v0=path), state, message]))

        page = self._create_page('Overview.qml', dict(
            heading='server.properties', body=description(),
            actions=[t('打开可视化编辑…'), t('打开所在目录')]))
        def choose(index):
            if index == 0:
                result = edit_server_properties(directory, self)
                page.rootObject().setProperty('body', description(result['message']))
            else:
                from os_platform.openpath import open_path
                open_path(directory)
        page.rootObject().chosen.connect(choose)
        return page

    def _build_diagnosis(self) -> QWidget:
        return self._report_page('诊断', self._diagnose_text())

    def _diagnose_text(self) -> str:
        """跑一遍只读诊断并返回 Markdown 表格文本。"""
        from launcher_app.resources.mod_deps import read_mod_metadata
        from launcher_app.servers.server_log_diagnosis import build_diagnosis, suggestions_to_markdown
        mods_dir = os.path.join(self.server_dir, 'mods')
        mods = []
        if os.path.isdir(mods_dir):
            for name in sorted(os.listdir(mods_dir)):
                lowered = name.lower()
                if not lowered.endswith(('.jar', '.jar.disabled')):
                    continue
                path = os.path.join(mods_dir, name)
                if not os.path.isfile(path) or os.path.islink(path):
                    continue
                info = read_mod_metadata(path) or {}
                mods.append({'file': name, 'modId': str(info.get('id') or ''),
                             'name': str(info.get('name') or name),
                             'environment': info.get('environment', 'unknown'),
                             'description': '', 'disabled': lowered.endswith('.disabled'),
                             'path': path})
        log_text = self._collect_log()
        result = build_diagnosis(mods, log_text)
        return suggestions_to_markdown(result)

    def _collect_log(self) -> str:
        """收集日志用于诊断与 KubeJS 报错定位(只读)。

        来源包含:
        - ``.amcl-runtime/logs/`` 下**最近几个**托管日志(Forge 完整输出,KubeJS 报错
          就在里面)。不能只读"当前"那一个——服务端每次启动都会新建日志,而上一次
          启动的报错仍留在旧文件里,只读当前文件会查不到。
        - ``logs/latest.log``、``logs/kubejs/server.log``、最新崩溃报告。

        每份取尾部 1200 行:报错常在很早的位置,截太短就找不到。
        """
        chunks = []
        runtime_logs = os.path.join(self.server_dir, '.amcl-runtime', 'logs')
        if os.path.isdir(runtime_logs):
            try:
                files = [os.path.join(runtime_logs, name)
                         for name in os.listdir(runtime_logs)
                         if name.endswith('.log')]
            except OSError:
                files = []
            files.sort(key=lambda path: os.path.getmtime(path), reverse=True)
            for path in files[:3]:
                chunks.extend(self._read_tail(path))
        candidates = [
            os.path.join(self.server_dir, 'logs', 'latest.log'),
            os.path.join(self.server_dir, 'logs', 'kubejs', 'server.log'),
        ]
        crashes = os.path.join(self.server_dir, 'crash-reports')
        if os.path.isdir(crashes):
            reports = sorted(f for f in os.listdir(crashes) if f.endswith('.txt'))
            if reports:
                candidates.append(os.path.join(crashes, reports[-1]))
        for path in candidates:
            chunks.extend(self._read_tail(path))
        return '\n'.join(chunks)

    @staticmethod
    def _read_tail(path: str, lines: int = 1200) -> list:
        """读文件尾部若干行;不存在/读不了返回空列表(不抛)。"""
        if not os.path.isfile(path):
            return []
        try:
            with open(path, encoding='utf-8', errors='replace') as stream:
                content = stream.read().splitlines()
        except OSError:
            return []
        return ['\n'.join(content[-lines:])]

def _bind_server_details(controller, root, host, surface):
    """Bind a server-details controller to an existing ServerDetails.qml root."""
    controller.host = host
    controller._root = root
    controller.surface = surface if surface is not None else host
    controller.server = None
    controller.server_dir = ''
    controller.shell = None
    controller._placeholder = controller._create_page("ServerReport.qml", {
        "heading": t('未选择服务端。'), "summary": "",
    })
    controller._root.showPage(controller._placeholder.rootObject())




class ServerDetailsScene(ServerDetailsController, QObject):
    def __init__(self, host, root, surface=None):
        super().__init__(host)
        _bind_server_details(self, root, host, surface)


#: 与 ``InstanceDetailsView`` 对应的别名,便于主窗口沿用同一命名习惯。


# Mod 文件扫描与状态文案是 ServerReport.qml 的纯数据输入。
# 圆点和颜色由 QML 根据 disabled 与主题 token 绘制，不再构造 Widget 列表项。
STATE_ENABLED = '启用'
STATE_DISABLED = '已停用'


def is_disabled(filename: str) -> bool:
    """按 .jar / .jar.disabled 判定是否停用(与 set_server_mod_enabled 的规则一致)。"""
    return str(filename or '').lower().endswith('.disabled')


def state_text(filename: str) -> str:
    return STATE_DISABLED if is_disabled(filename) else STATE_ENABLED


def is_mod_file(filename: str) -> bool:
    return str(filename or '').lower().endswith(('.jar', '.jar.disabled'))


def listable_mods(directory: str, *, skip_links: bool = True) -> list:
    """列出目录下可显示的 mod 文件名(已排序);目录不存在返回空列表。"""
    if not directory or not os.path.isdir(directory):
        return []
    names = []
    for name in sorted(os.listdir(directory)):
        if not is_mod_file(name):
            continue
        path = os.path.join(directory, name)
        if skip_links and os.path.islink(path):
            continue
        if not os.path.isfile(path):
            continue
        names.append(name)
    return names


def __getattr__(name):
    # Legacy QQuickWidget details wrapper; production uses ServerDetailsScene.
    if name != "ServerDetailsView":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class ServerDetailsView(ServerDetailsController, QuickSurface):
        """可嵌入主窗口的服务端详情视图(非模态,支持 set_server 复用)。"""

        def __init__(self, parent=None):
            super().__init__("ServerDetails.qml", {"entries": [], "active": -1}, parent)
            _bind_server_details(self, self.rootObject(), self, self)


    globals()["ServerDetailsView"] = ServerDetailsView
    return ServerDetailsView
