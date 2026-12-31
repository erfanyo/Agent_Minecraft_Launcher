# -*- coding: utf-8 -*-
"""
实例管理对话框(类似 PCL 的实例管理,右键实例 → 管理):
- Mod 管理:列出 / 启用 / 禁用 / 删除已装 Mod(.jar ↔ .jar.disabled)
- 数据包管理:按存档列出 datapacks + 从 Modrinth 下载(datapack 分类)
- 光影包管理:shaderpacks 列表 + 从 Modrinth 下载(shader 分类)
- 插件分区:皮肤(YSM)/枪包(TACZ)/投影原理图 等 mod 专属目录管理页由插件提供,
  装了对应 mod 才出现(见 plugin_manager.register_instance_section)
- 运行配置:一键配置(下拉菜单,未来持续扩展;当前含 RCON 一键配置)
- 备份·存档:手动备份、备份历史(查看/删除)、查看存档、FTB Backups 频率联动
"""
from launcher_app.core.i18n import t
from launcher_app.instances.instance_metadata import HORIZON_EDITION
from launcher_app.ui.ui_notifications import inline_notice
import os
import re

from os_platform.openpath import open_path  # 跨平台打开文件/文件夹(替代 os.startfile)
from PySide6.QtCore import QObject, QUrl, Qt
from PySide6.QtWidgets import QWidget

from launcher_app.ui.quick_center import PageHandle, QuickCenterShell, ScenePage
from launcher_app.ui.workspace.quick_theme import QML_DIR, theme



def _plugin_instance_sections(host) -> list:
    """问插件系统:这个实例该显示哪些插件分区 → ``[(label, build_fn, plugin_id)]``。

    插件系统没起来(单测/精简启动)时安静地返回空——实例详情本身必须照常可用。
    """
    try:
        import launcher_app.extensions.plugin_manager as pm
        return pm.instance_sections_for(lambda *keys: host._has_mod(*keys))
    except Exception:
        return []


def _instance_section_ctx(host):
    """给插件分区的上下文:只暴露实例标识、目录和目录操作(见 InstanceSectionContext)。"""
    import launcher_app.extensions.plugin_manager as pm
    return pm.InstanceSectionContext(
        host.inst_id, host.inst_dir, host.game_dir,
        has_mod=lambda *keys: host._has_mod(*keys),
        open_dir=host._open_dir,
        status=getattr(host, 'status_msg', None))


from launcher_app.ui.instance_resource_actions import InstanceResourceActions


class InstanceManagerController(InstanceResourceActions):
    """Shared instance-details behavior bound to an existing InstanceDetails.qml root."""

    def _dialog_parent(self):
        return self if isinstance(self, QWidget) else getattr(self, "host", self)

    def set_instance(self, instance: dict, game_dir: str, force=False):
        """(重新)填充某实例的详情:清掉旧页面,在同一 Quick 场景内重建菜单与页面。"""
        # 从实例详情里的菜单打开某个功能时，主窗口也会再次把同一实例传进来。
        # 不要因此重建场景，否则它会按默认值回到「概览」。
        if (not force and self.shell is not None and self.inst_id == instance.get("id")
                and self.game_dir == game_dir
                and (instance.get('edition') != HORIZON_EDITION or self._inst_base == instance.get('base'))):
            return
        # 清旧内容
        self._drop_shell()
        self._mods_built = False
        self._pack_lists = {}
        self._resource_labels = {}
        self.inst_id = instance["id"]
        self._inst_base = instance.get("base") or instance["id"]
        self._inst_loader = instance.get("loader")
        self._inst_edition = instance.get('edition')
        self.game_dir = game_dir
        self.inst_dir = os.path.join(game_dir, "versions", instance["id"])

        self.shell = QuickCenterShell(self._root, self.surface, host=self.host)
        self.shell.on_show = self._on_page_shown
        if self._inst_edition == HORIZON_EDITION:
            self.shell.add_section(t('概览'), self._build_horizon_overview)
            self.shell.add_section(t('备份·存档'), self._build_backup_tab, lazy=True)
            self.shell.add_section(t("游戏截图"), self._build_screenshots, lazy=True)
            self.shell.switch_to(0)
            self._position_legacy()
            return
        # 概览:实例基本信息 + 快捷操作
        self.shell.add_section(t("概览"), self._build_overview_tab)
        # 设置:单个实例的启动选项(分配内存等;完全体以后完善)
        self.shell.add_section(t("设置"), self._build_instance_settings_tab, lazy=True)
        self.shell.add_section(t('修改'), self._build_modify_page, lazy=True)
        # 导出:整合包导出(按目录选文件,类似 Windows 选安装路径)
        self.shell.add_section(t("导出"), self._build_export_tab, lazy=True)
        self.shell.add_section(t("Mod"), self._build_mods_page, lazy=True)
        self.shell.add_section(t("数据包"), lambda: self._build_pack_page("datapack"), lazy=True)
        self.shell.add_section(t("光影包"), lambda: self._build_pack_page("shader"), lazy=True)
        self.shell.add_section(t("资源包"), lambda: self._build_pack_page("resourcepack"), lazy=True)
        # 本体资源分区与扩展分区共用接口，按实例已有 Mod 显示。
        for label, build_fn, _plugin_id in _plugin_instance_sections(self):
            self.shell.add_section(label, lambda label=label, fn=build_fn: self._build_plugin_page(label, fn), lazy=True)
        self.shell.add_section(t("指令库"), self._build_command_tab, lazy=True)
        self.shell.add_section(t("运行配置"), self._build_config_tab, lazy=True)
        self.shell.add_section(t("备份·存档"), self._build_backup_tab, lazy=True)
        self.shell.add_section(t("游戏截图"), self._build_screenshots, lazy=True)
        self.shell.switch_to(0)
        self._position_legacy()

    # ---------- 共享场景与原生覆盖层 ----------
    def reveal(self):
        """Reveal the current instance page without rebuilding the shared Quick scene."""
        self._root.reveal()

    def _create_page(self, component: str, properties: dict):
        url = QUrl.fromLocalFile(str(QML_DIR / component)).toString()
        item = self._root.createPage(url, {"colors": theme(), **properties})
        if item is None:
            raise RuntimeError(f"实例页加载失败: {component}")
        return PageHandle(item)

    def _clear_pin_provider(self):
        try:
            del self.surface.ai_pin_provider
        except AttributeError:
            pass

    def _drop_shell(self):
        if self.shell is not None:
            self.shell.detach()
            self.shell = None
        self._root.setProperty("entries", [])
        self._root.setProperty("active", -1)
        self._root.setProperty("openingRoutes", [])
        placeholder = self._placeholder.rootObject()
        self._root.clearPages(placeholder)
        self._root.showPage(placeholder)
        self._clear_pin_provider()
        self.surface.setProperty("ai_pin_sensitive", False)

    def _position_legacy(self):
        pass

    def _show_legacy(self, handle):
        pass

    def _hide_legacy(self):
        pass

    def _on_page_shown(self, row, handle):
        provider = getattr(handle, "ai_pin_provider", None) if handle is not None else None
        if provider is None and handle is not None and callable(getattr(handle, "pin", None)):
            provider = handle.pin
        if provider is not None:
            self.surface.ai_pin_provider = provider
        else:
            self._clear_pin_provider()
        sensitive = bool(getattr(handle, "ai_pin_sensitive", False)) if handle is not None else False
        self.surface.setProperty("ai_pin_sensitive", sensitive)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_legacy_host"):
            self._position_legacy()

    def _build_screenshots(self):
        from launcher_app.ui.screenshot_gallery import (ScreenshotGalleryController,
                                                        screenshot_gallery_properties)
        page = self._create_page("Screenshots.qml", screenshot_gallery_properties())
        controller = ScreenshotGalleryController(
            self.inst_dir, self.game_dir, self._inst_edition == HORIZON_EDITION,
            page.rootObject(), self._dialog_parent())
        page._controller = controller
        return controller

    def _build_horizon_overview(self):
        page = self._create_page("Overview.qml", {
            "heading": self.inst_id, "body": t("Horizon 构建 {tag}").format(tag=self._inst_base),
            "actions": [t("▶ 启动游戏"), t("更换 Horizon 版本…"), t("打开实例目录")],
        })
        actions = (self._launch_instance,
                   lambda: self._dialog_parent().window()._change_horizon_version(self._inst_dict()),
                   lambda: self._open_dir(self.inst_dir))
        page.rootObject().chosen.connect(lambda index: actions[index]())
        return page

    # ---------- 概览 ----------
    def _build_overview_tab(self):
        from launcher_app.ui.maintenance_ui import overview_actions, run
        summary = t('<b>{v0}</b><br>加载器: {v1}<br>基础版本: {v2}<br>目录: {v3}<br><br>Mod 数: {v4} · 存档: {v5}')
        # Convert only the translated template; values such as paths remain plain text.
        body = summary.partition("<br>")[2].replace("<br>", "\n").format(
            v0=self.inst_id, v1=self._inst_loader or t("原版"), v2=self._inst_base,
            v3=self.inst_dir, v4=len(self._mod_files()), v5=len(self._save_names()))
        card = self._create_page("Overview.qml", {
            "heading": self.inst_id, "body": body,
            "actions": [t("▶ 启动游戏"), t("打开实例目录")],
            "maintenanceTitle": t("维护与修复"), "maintenance": overview_actions(),
        })
        card.rootObject().maintain.connect(lambda action: run(self, action))
        card.rootObject().chosen.connect(lambda index: self._launch_instance()
                                         if index == 0 else self._open_dir(self.inst_dir))
        snapshot = {"id": self.inst_dir, "name": self.inst_id, "kind": "instance",
                    "instance": self.inst_id, "directory": self.inst_dir,
                    "minecraft": self._inst_base, "loader": self._inst_loader or "vanilla"}
        card.ai_pin_provider = lambda pos: dict(snapshot)
        return card

    # ---------- 实例级设置(启动选项) ----------
    def _build_instance_settings_tab(self):
        from launcher_app.ui.instance_launch_options import (InstanceLaunchOptionsController,
                                                              launch_options_properties)
        page = self._create_page("InstanceLaunchOptions.qml",
                                 launch_options_properties(self.inst_dir, self._inst_base))
        controller = InstanceLaunchOptionsController(
            self.inst_dir, self._inst_base, self._open_global_java_settings,
            page.rootObject(), self._dialog_parent())
        page._controller = controller
        return controller

    def _build_modify_page(self):
        from launcher_app.ui.maintenance_ui import connect_modify, modify_properties
        page = self._create_page("InstanceModify.qml", modify_properties(self))
        connect_modify(self, page.rootObject())
        return page

    def _open_global_java_settings(self):
        root = self._dialog_parent().window()
        settings_center = getattr(root, "settings_center", None)
        main_tabs = getattr(root, "main_tabs", None)
        if settings_center is None or main_tabs is None:
            self.status_msg("请到主窗口「设置 → Java」管理运行时")
            return
        index = main_tabs.indexOf(settings_center)
        if index >= 0:
            main_tabs.setCurrentIndex(index)
        settings_center.shell.switch_by_label("Java")

    def _launch_instance(self):
        """从概览快捷启动本实例(复用主窗口 launch_selected_instance)。"""
        try:
            from PySide6.QtGui import QGuiApplication
            mw = QGuiApplication.focusWindow()
            if mw is not None and hasattr(mw, "launch_selected_instance"):
                mw.launch_selected_instance(self._inst_dict())
            else:
                self.status_msg("请到主窗口「我的实例」启动")
        except Exception as e:
            self.status_msg(f"启动失败:{e}")

    def _inst_dict(self) -> dict:
        data = {"id": self.inst_id, "base": self._inst_base, "loader": self._inst_loader}
        if self._inst_edition:
            data['edition'] = self._inst_edition
        return data

    def _save_names(self) -> list:
        saves_dir = os.path.join(self.inst_dir, "saves")
        if not os.path.isdir(saves_dir):
            return []
        return [n for n in sorted(os.listdir(saves_dir))
                if os.path.isdir(os.path.join(saves_dir, n))]

    # ---------- 导出整合包 ----------
    def _build_export_tab(self):
        page = self._create_page("InstanceExport.qml", {
            "heading": t("导出整合包:按文件勾选,打包成 .zip 分享给朋友"),
            "description": t("支持两级:① 只打包整合包内容(mods/config/光影/资源包等,默认勾包内容、不勾存档/日志等个人记录);② 也可勾「带上启动器」做成两层压缩包(外包 = 启动器 exe + 本整合包,朋友解压即装)。"),
            "serverHint": t("安装对应服务端运行库，可先启动测试并排除客户端 Mod，最后生成服务端 ZIP；不会只把客户端 mods/config 原样压缩。"),
            "hint": t("导出前建议先在「备份·存档」里备份一下,避免误选。"),
            "actions": [t("打开导出向导…"), t("导出为服务端…"), t("仅手动导出服务端内容（不含运行库）…")],
        })
        actions = (self._open_export_dialog, self._open_server_builder_dialog, self._open_server_export_dialog)
        page.rootObject().chosen.connect(lambda index: actions[index]())
        return page

    def _open_export_dialog(self):
        from launcher_app.resources.export_modpack import open_pack_export
        base, loader, lver = self._inst_base, self._inst_loader, self._detect_loader_version()
        open_pack_export(self._dialog_parent(), instance_id=self.inst_id, instance_dir=self.inst_dir,
                         base=base, loader=loader or "", loader_version=lver or "")

    def _open_server_export_dialog(self):
        from launcher_app.resources.export_modpack import open_pack_export
        open_pack_export(self._dialog_parent(), instance_id=self.inst_id, instance_dir=self.inst_dir,
                         base=self._inst_base, loader=self._inst_loader or '',
                         loader_version=self._detect_loader_version() or '', server_mode=True)

    def _open_server_builder_dialog(self):
        from launcher_app.servers.server_pack_builder_ui import open_server_pack_builder
        open_server_pack_builder(
            self._dialog_parent(), instance_id=self.inst_id, instance_dir=self.inst_dir,
            game_dir=self.game_dir, minecraft=self._inst_base,
            loader=self._inst_loader or '', loader_version=self._detect_loader_version() or '')

    def _detect_loader_version(self) -> str:
        """从实例版本 JSON / 目录名推断加载器版本(如 fabric-loader-0.19.3-1.21.1 → 0.19.3)。"""
        import re
        inst_id = self.inst_id or ""
        # fabric-loader-<ver>-<mc>
        m = re.search(r"fabric-loader-([^-]+)-", inst_id)
        if m:
            return m.group(1)
        # forge:<mc>-forge-<ver>
        m = re.search(r"-forge-([\d.]+)", inst_id)
        if m:
            return m.group(1)
        # neoforge-<ver>
        m = re.search(r"neoforge-([\d.]+)", inst_id)
        if m:
            return m.group(1)
        # 兜底:读版本 json 里的 "id"/"inheritsFrom" 或 libraries 里的加载器
        try:
            import json as _json
            from launcher_app.instances.instances import find_instance_version_json
            vjson = find_instance_version_json(self.inst_dir, self.inst_id)
            if vjson and os.path.isfile(vjson):
                with open(vjson, encoding="utf-8") as f:
                    jd = _json.load(f)
                for lib in jd.get("libraries", []) or []:
                    n = str(lib.get("name", "")).lower()
                    if "fabric-loader" in n or 'quilt-loader' in n:
                        return n.split(":")[-1].split("@")[0] or ""
                    if "minecraftforge" in n and ":" in n:
                        # net.minecraftforge:forge:1.20.1-47.4.23 → 47.4.23
                        ver = n.split(":")[-1];
                        mm = re.search(r"-([\d.]+)$", ver)
                        if mm: return mm.group(1)
        except Exception:
            pass
        return ""

    # ---------- 工具 ----------
    def _mod_files(self) -> list:
        mods_dir = os.path.join(self.inst_dir, "mods")
        if not os.path.isdir(mods_dir):
            return []
        return sorted(f for f in os.listdir(mods_dir)
                      if f.lower().endswith(".jar") or f.lower().endswith(".disabled"))

    def _has_mod(self, *keys) -> bool:
        if 'kubejs' in keys and os.path.isdir(os.path.join(self.inst_dir, 'kubejs')):
            return True
        low = " ".join(f.lower() for f in self._mod_files())
        return any(k in low for k in keys)

    def _open_dir(self, path: str):
        os.makedirs(path, exist_ok=True)
        open_path(path)

    # ---------- Mod 管理 ----------
    def _build_mods_tab(self):
        from launcher_app.ui.instance_resources import InstanceResources
        self.mods_list = InstanceResources(self, "mods")
        self._mods_built = True
        self._resource_labels["mods"] = self.mods_list.root
        return self.mods_list

    def _build_mods_page(self):
        from launcher_app.ui.instance_resources import (InstanceResourcesController,
                                                         instance_resources_properties)
        page = self._create_page("InstanceResources.qml", instance_resources_properties("mods"))
        controller = InstanceResourcesController(
            self, "mods", page.rootObject(), self._dialog_parent())
        page._controller = controller
        self.mods_list = controller
        self._mods_built = True
        self._resource_labels["mods"] = controller.root
        return controller

    def _refresh_mods(self):
        self.mods_list.reload()

    def _open_dep_graph(self):
        """「Mod 依赖网络」:后台解析依赖(带进度条)→ 打开网络图。"""
        mods_dir = os.path.join(self.inst_dir, "mods")
        jars = self._mod_files()
        if not jars:
            inline_notice(self._dialog_parent(), t('Mod 依赖网络'),
                                    t('该实例还没有可分析的 Mod\n(先在 mods 目录放几个 mod,或去下载页装)'))
            return
        from launcher_app.core.background_tasks import BackgroundTask
        from launcher_app.resources.mod_deps import build_graph
        instance = self.inst_dir
        if getattr(self, "_graph_task", None) and self._graph_task.is_running:
            return
        task = self._graph_task = BackgroundTask(lambda job: build_graph(mods_dir, progress_cb=job.report_progress), self)
        def status(message):
            if self.inst_dir == instance:
                self.mods_list.root.setProperty("status", message)
        task.progress.connect(lambda done,total: status(f"{t('Mod 依赖网络')}  {done}/{total}"))
        def on_done(graph):
            if self.inst_dir != instance:
                return
            status("")
            if graph.stats()["edges"] == 0:
                inline_notice(self._dialog_parent(), t('Mod 依赖网络'),
                                        t('没解析出 mod 间的依赖关系(可能都只依赖游戏本体/加载器,或元数据不完整)。可点节点看每个 mod 信息。'))
                return
            from launcher_app.resources.mod_graph import open_mod_dependency_graph
            # 依赖分析就在当前实例的 Mod 页内展开，不占用 AI 浮窗；
            # 返回列表后再次进入会保留筛选、高亮、平移和缩放状态。
            open_mod_dependency_graph(
                self.inst_id, graph, instance, self._dialog_parent(), resources=self.mods_list)

        task.succeeded.connect(on_done)
        task.failed.connect(status)
        task.finished.connect(lambda: setattr(self, "_graph_task", None))
        task.finished.connect(task.deleteLater)
        task.start()

    # ---------- 数据包 / 光影包(共用结构) ----------
    def _build_pack_tab(self, ptype: str):
        from launcher_app.ui.instance_resources import InstanceResources
        page = self._pack_lists[ptype] = InstanceResources(self, ptype)
        self._resource_labels[ptype] = page.root
        return page

    def _build_pack_page(self, ptype: str):
        from launcher_app.ui.instance_resources import (InstanceResourcesController,
                                                         instance_resources_properties)
        page = self._create_page("InstanceResources.qml", instance_resources_properties(ptype))
        controller = InstanceResourcesController(
            self, ptype, page.rootObject(), self._dialog_parent())
        page._controller = controller
        self._pack_lists[ptype] = controller
        self._resource_labels[ptype] = controller.root
        return controller

    def _refresh_pack_list(self, ptype):
        self._pack_lists[ptype].reload()

    # ---------- 插件实例分区 ----------
    def _build_plugin_page(self, label: str, build_fn):
        from launcher_app.extensions.qml_page import QmlPage
        descriptor = getattr(build_fn, "__self__", None)
        if isinstance(descriptor, QmlPage):
            item = self._root.createInlinePage(descriptor.source)
            if item is None:
                raise RuntimeError(f"实例插件页加载失败: {label}")
            if descriptor.setup:
                descriptor.setup(item)
            return PageHandle(item)
        built = build_fn(_instance_section_ctx(self))
        if isinstance(built, ScenePage):
            page, controller = built.create(self._create_page, self)
            if controller is not None:
                page._controller = controller
            return page
        if built is None:
            return self._create_page("ServerReport.qml", {"heading": label, "summary": ""})
        raise TypeError("2.0 实例插件页必须是 QmlPage 或 ScenePage，不再支持 QWidget 页面")

    def _game_version(self) -> str:
        return self._inst_base

    # ---------- 指令库(模板 + 每实例自定义指令) ----------
    def _build_command_tab(self):
        from launcher_app.ai.command_templates import (BUCKET_NAME, BUCKET_TEMPLATES,
                                       COMMAND_TEMPLATES, version_bucket)
        # 按实例版本选模板表:1.20.5+ 物品改成「组件方括号」,与老 NBT 写法完全不同。
        # 早期这里固定用 COMMAND_TEMPLATES(≤1.20.4 的 NBT),于是 1.21.1 实例从指令库
        # 插进指令框的附魔/装备指令必然失败 —— 也就是"复杂指令一拼就错"的来源之一。
        bucket = version_bucket(getattr(self, "_inst_base", "") or "")
        groups = []
        for category, templates in (BUCKET_TEMPLATES.get(bucket) or COMMAND_TEMPLATES).items():
            entries = []
            for name, command, descriptions in templates:
                keys = list(dict.fromkeys(re.findall(r"\{(\w+)\}", command)))
                fields = [{"key": key, "hint": t(descriptions[i]) if i < len(descriptions) else key}
                          for i, key in enumerate(keys)]
                entries.append({"label": t(name), "command": command, "fields": fields})
            groups.append({"label": t(category), "entries": entries})
        properties = {"groups": groups, "labels": {
            "version": t("模板已按实例版本适配:{v0} → {v1}").format(v0=self._inst_base or t("未知版本"), v1=t(BUCKET_NAME.get(bucket, ""))),
            "category": t("模板分类:"), "template": t("指令模板:"), "preview": t("生成的指令:"),
            "send": t("发送到游戏"), "copy": t("复制"),
            "custom": t("本实例自定义指令(独立保存,可记 mod 专属指令/NBT):"), "add": t("添加自定义指令…"),
            "remove": t("删除所选"), "confirm": t("确认"), "cancel": t("取消"), "question": t("删除这条自定义指令?"),
            "name": t("名称(如:模组专属召唤):"), "body": t("指令内容(可含 NBT):"),
        }}
        # 直接调用（没有选中实例/未创建场景）时保留独立页面，供既有测试与独立入口使用。
        if self.shell is None:
            from launcher_app.ui.workspace.quick_window import QuickWindow
            templates = QuickWindow("InstanceCommands.qml", properties)
        else:
            templates = self._create_page("InstanceCommands.qml", properties)
        from pathlib import Path
        from PySide6.QtGui import QGuiApplication
        from launcher_app.ui.custom_commands import connect_commands
        root = templates.rootObject()
        connect_commands(root, Path(self.inst_dir), self.inst_id)
        root.send.connect(self._cmd_send)
        root.copyRequested.connect(lambda command: QGuiApplication.clipboard().setText(command))
        return templates

    def _cmd_send(self, cmd):
        if not cmd.strip():
            return
        main = self.parent()
        from launcher_app.instances.game_command import send_command
        results = []
        for line in cmd.splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                results.append(send_command(line, main))
        inline_notice(self._dialog_parent(), t('发送结果'), "\n".join(results))

    # ---------- 运行配置:一键配置(下拉菜单,未来持续扩展) ----------
    def _build_config_tab(self):
        page = self._create_page("InstanceConnection.qml", {"labels": {
            "heading": t("游戏内连接配置"), "configure": t("一键配置"), "refresh": t("刷新状态"),
            "bridge": t("一键配置 bridge-mod(本地指令口,推荐)"), "rcon": t("一键配置 RCON(临时方案)"),
            "rconHint": t("临时方案:需要 Lan Server Properties,进世界后按 ESC → 对局域网开放"),
            "help": t("「一键配置」集中管理各类运行配置:点下拉按钮选择要配置的项目。\n以后会逐渐添加更多配置项,都从这里进入。"),
        }})
        page.ai_pin_sensitive = True
        root = page.rootObject()
        root.setProperty("ai_pin_sensitive", True)
        directory = self.inst_dir
        root.refresh.connect(lambda: root.setProperty("status", self._config_status(directory)))
        root.rcon.connect(lambda: self._one_click_rcon(directory, root))
        root.bridge.connect(self._one_click_bridge)
        root.refresh.emit()
        return page

    @staticmethod
    def _config_status(directory):
        """显示 RCON 当前状态:已就绪 / 待配置 / 未装 mod"""
        from launcher_app.instances.game_command import has_lan_server_properties, read_rcon_config
        rc = read_rcon_config(directory)
        if rc:
            return t('✅ RCON 已就绪:端口 {v0},密码 {v1}\n(游戏重新进入世界后即可直接发指令)').format(v0=(rc['port']), v1=(rc['password']))
        if has_lan_server_properties(directory):
            return t('🔧 已检测到 Lan Server Properties,但 RCON 还没配置。\n点「一键配置 ▾ → 一键配置 RCON」自动写好 server.properties。')
        else:
            return t('⚠️ 未检测到 Lan Server Properties mod。\n先在「下载 Mod」页搜 lanserverproperties 装到该实例,再回来一键配置。')

    def _one_click_bridge(self):
        """一键配置 bridge-mod(本地指令口,推荐):委托主窗口执行。

        注意(踩坑):本页是被 addTab/addWidget 嵌进主窗口的,``self.parent()`` 并不等于
        主窗口;实例详情又是 ``InstanceManagerDialog()`` 无 parent 创建的,于是早期实现
        ``hasattr(self.parent(), "_one_click_bridge_for")`` 永远不成立 → 落到 else 分支,
        只把下面那行状态小字改掉、**不弹任何对话框**(用户看到的就是"点了没反应、
        说好的确认框也没有")。现在改为沿父链向上找主窗口,并保证一定有可见反馈。
        """
        handler = self._bridge_handler()
        if handler is not None:
            handler._one_click_bridge_for({"id": self.inst_id,
                                           "base": self._inst_base,
                                           "loader": self._inst_loader})
            return
        inline_notice(
            self._dialog_parent(), t('一键配置 · bridge-mod'),
            t('请在主窗口「我的版本」页使用「一键配置 ▾ → 一键配置 bridge-mod」。\n(此处未能定位到主窗口,可能是从独立窗口打开的实例详情)'))

    def _bridge_handler(self):
        """沿 QObject 父链找到带 _one_click_bridge_for 的主窗口(嵌入层级可能有多层)。"""
        obj = self.parent()
        for _ in range(12):
            if obj is None:
                return None
            if hasattr(obj, "_one_click_bridge_for"):
                return obj
            obj = obj.parent()
        return None

    def _one_click_rcon(self, directory, root):
        """一键配置 RCON(临时方案,需对局域网开放)"""
        from launcher_app.instances.game_command import ensure_rcon_config
        msg = ensure_rcon_config(directory)
        root.setProperty("status", msg)
        if "已自动配置" in msg or "已配置好" in msg:
            self.status_msg("RCON 一键配置完成(临时方案:进世界按 ESC → 对局域网开放)")

    # ---------- 备份 · 存档 ----------
    def _build_backup_tab(self):
        from launcher_app.ui.instance_backups import (InstanceBackupsController, backups_properties)
        has_ftb = self._inst_edition != HORIZON_EDITION
        page = self._create_page("InstanceBackups.qml", backups_properties(has_ftb))
        controller = InstanceBackupsController(
            self.inst_id, self.inst_dir, self.game_dir, has_ftb,
            self._open_dir, page.rootObject(), self._dialog_parent())
        page._controller = controller
        return controller

    # ---------- 杂项 ----------
    def _show_maintenance_confirm(self, prompt, action):
        """共享实例页：维护操作在页面底部展开内联确认，不弹确认窗。"""
        root = getattr(self, "_root", None)
        if root is None:
            return False
        self._pending_maintenance_action = action
        root.setProperty("confirmText", str(prompt))
        root.setProperty("confirmLabel", t('继续'))
        root.setProperty("cancelLabel", t('取消'))
        root.setProperty("confirmPending", True)
        return True

    def _confirm_maintenance_action(self):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("confirmPending", False)
        action = getattr(self, "_pending_maintenance_action", None)
        self._pending_maintenance_action = None
        if callable(action):
            action()

    def status_msg(self, text: str):
        if self.parent():
            sb = getattr(self.parent(), "statusBar", None)
            if sb:
                sb().showMessage(text)


class _NoLegacyHost:
    def isVisible(self):
        return False

    def hide(self):
        pass

    def show(self):
        pass

    def clear(self):
        pass

    def position(self, *args, **kwargs):
        pass


def _bind_instance_manager(controller, root, host, surface, instance=None, game_dir=None):
    """Bind an instance-details controller to an existing InstanceDetails.qml root."""
    controller.host = host
    controller._root = root
    controller.surface = surface if surface is not None else host
    controller._mods_built = False
    controller._pack_lists = {}
    controller._resource_labels = {}
    controller.inst_id = None
    controller.inst_dir = None
    controller.game_dir = None
    controller.shell = None
    controller._legacy_host = _NoLegacyHost()
    controller._placeholder = controller._create_page("ServerReport.qml", {
        "heading": t("未选择实例。"), "summary": "",
    })
    controller._root.showPage(controller._placeholder.rootObject())
    root.confirmAction.connect(controller._confirm_maintenance_action)
    if instance is not None:
        controller.set_instance(instance, game_dir)


class InstanceManagerScene(InstanceManagerController, QObject):
    def __init__(self, host, root, surface=None, instance=None, game_dir=None):
        super().__init__(host)
        _bind_instance_manager(self, root, host, surface, instance, game_dir)


def __getattr__(name):
    # Legacy QQuickWidget details wrapper; production uses InstanceManagerScene.
    if name != "InstanceManagerDialog":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_window import QuickWindow

    class InstanceManagerDialog(InstanceManagerController, QuickWindow):
        """实例详情(可嵌入标签页):无模态,支持 set_instance 复用;也用 `InstanceDetailsView` 别名。"""

        def __init__(self, instance: dict = None, game_dir: str = None, parent=None):
            super().__init__("InstanceDetails.qml", {"entries": [], "active": -1}, parent)
            _bind_instance_manager(self, self.rootObject(), self, self, instance, game_dir)
    globals()["InstanceManagerDialog"] = InstanceManagerDialog
    return InstanceManagerDialog
