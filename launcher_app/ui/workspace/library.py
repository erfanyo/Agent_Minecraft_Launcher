from launcher_app.ui.ui_notifications import inline_notice
import base64
import json
import os
from PySide6.QtCore import Qt, QSize, QTimer, QFileSystemWatcher
from PySide6.QtGui import QColor, QIcon, QImageReader, QPainter, QPixmap
from launcher_app.core.i18n import t
from launcher_app.instances.instance_metadata import HORIZON_EDITION
from launcher_app.ui.workspace.instance_catalog import InstanceItem
import paths
from os_platform.openpath import open_path
from settings import load_settings


class LibraryActions:
    def refresh_instances(self):
        """扫描实例,刷新:我的版本列表 + 下载 Mod 卡片 + versions 里的实例记录"""
        from launcher_app.instances.instance_catalog_service import fingerprint
        scanned_fingerprint = fingerprint(paths.GAME_DIR)
        shown = self.instance_catalog.refresh()

        # 1) 我的版本列表(带封面)
        # 保留当前选中:versions/ 目录变动会触发防抖自动刷新(500ms),clear() 会把当前项
        # 清成 None → currentItemChanged(None) → 详情页被"自动取消"。这里 blockSignals
        # 重建列表、按 id 复原选中,最后统一同步一次 UI(恢复选中 / 实例真的没了→None)。
        _cur_item = self.instance_list.currentItem()
        _cur_id = (_cur_item.data(Qt.ItemDataRole.UserRole) or {}).get("id") if _cur_item else None
        # 优先保留当前会话已选实例；首次打开时依次尝试“上次选中的实例”和
        # “上次启动的实例”。都从列表中找不到且列表非空时回退到第 1 项，方便直接启动。
        _settings = self.settings if isinstance(self.settings, dict) else {}
        _preferred_id = str(
            _cur_id
            or _settings.get("last_selected_instance")
            or _settings.get("last_played_instance")
            or ""
        )
        self.instance_list.blockSignals(True)
        try:
            self.instance_list.clear()
            for inst in shown:
                item = InstanceItem(inst["label"])
                item.setData(Qt.ItemDataRole.UserRole, inst)
                icon = self._instance_icon(inst["id"])
                if icon:
                    item.setIcon(icon)
                self.instance_list.addItem(item)
            _restore = None
            if _preferred_id:
                for _i in range(self.instance_list.count()):
                    _d = self.instance_list.item(_i).data(Qt.ItemDataRole.UserRole)
                    if _d and _d.get("id") == _preferred_id:
                        _restore = self.instance_list.item(_i)
                        break
            if _restore is None:
                _first = self.instance_list.item(0)
                if _first is not None:
                    _restore = _first
            if _restore is not None:
                self.instance_list.setCurrentItem(_restore)
        finally:
            self.instance_list.blockSignals(False)
        # 刷新后统一同步一次当前选择(复原的实例,或已消失→None)
        self.home_panel._on_selection_changed(self.instance_list.currentItem(), None)
        # 同步到首页面板(实例数量 + 当前选择态)
        self.home_panel.set_current_instances(shown)
        if getattr(self, '_ai_focus_mode', False):
            self.ai_focus_sidebar.refresh_from_home()

        # 3) 实例记录(实例清单备忘,可手动编辑补充)
        self.instance_catalog.write_record(shown)

        # 4) 资源中心的目标实例卡片(Mod/光影/数据包浏览器)
        self.resource_center.refresh_browser_instances(shown)
        self._instance_fingerprint = scanned_fingerprint
        self._watch_versions_dir()

    # ---- 实例目录文件变动 → 自动刷新实例列表 ----
    def _setup_instance_watcher(self):
        """监听 versions/ 目录:子文件夹新增/删除 → 防抖后刷新「实例(共x个)」列表。"""
        self._inst_watcher = None
        self._inst_refresh_timer = QTimer(self)
        self._inst_refresh_timer.setSingleShot(True)
        self._inst_refresh_timer.setInterval(500)   # 防抖:多次文件变动合并成一次刷新
        self._inst_refresh_timer.timeout.connect(self._on_instance_dir_debounced)
        self._inst_poll_timer = QTimer(self)
        self._inst_poll_timer.setInterval(3000)
        self._inst_poll_timer.timeout.connect(self._on_instance_dir_debounced)
        self._inst_poll_timer.start()
        try:
            self._inst_watcher = QFileSystemWatcher(self)
            self._inst_watcher.directoryChanged.connect(self._on_instance_dir_changed)
            self._watch_versions_dir()
        except Exception as e:
            self._inst_watcher = None
            self._log_feedback(f"实例目录监听初始化失败:{e}", "警告")

    def _watch_versions_dir(self):
        """(重新)把监听指向当前游戏目录的 versions/。游戏目录变更时也调用。"""
        if getattr(self, '_inst_watcher', None) is None:
            return
        try:
            dirs = self._inst_watcher.directories()
            if dirs:
                self._inst_watcher.removePaths(dirs)
            versions_dir = os.path.join(paths.GAME_DIR, "versions")
            if os.path.isdir(paths.GAME_DIR):
                self._inst_watcher.addPath(paths.GAME_DIR)
            if os.path.isdir(versions_dir):
                self._inst_watcher.addPath(versions_dir)
                with os.scandir(versions_dir) as entries:
                    children = [entry.path for entry in entries
                                if entry.is_dir() and not entry.name.startswith('_')]
                if children:
                    self._inst_watcher.addPaths(children)
        except Exception as e:
            self._log_feedback(f"监听 versions/{os.path.basename(paths.GAME_DIR)} 失败:{e}", "警告")

    def _on_instance_dir_changed(self, _path: str):
        """versions/ 目录有变动:重启防抖计时器(合并连续变动)。"""
        # 正在游戏内/下载等忙时也允许,但防抖+避免 TidyBase 迁移又触发自身
        self._inst_refresh_timer.start()

    def _on_instance_dir_debounced(self):
        """防抖到期:确实有变动才刷新。避免 refresh→tidy→目录变动→refresh 死循环。"""
        try:
            from launcher_app.instances.instance_catalog_service import fingerprint
            if fingerprint(paths.GAME_DIR) == getattr(self, '_instance_fingerprint', None):
                return
            self.refresh_instances()
        except Exception as e:
            self._log_feedback(f"实例目录变动刷新失败:{e}", "警告")

    def _resource_downloads(self):
        controller = getattr(self, '_resource_download_controller', None)
        if controller is None:
            from launcher_app.ui.resource_download_controller import ResourceDownloadController
            controller = ResourceDownloadController(
                parent=self, submit=self._run_download,
                show_status=lambda text: self.statusBar().showMessage(text),
                game_root=lambda: paths.GAME_DIR)
            self._resource_download_controller = controller
        return controller

    def _resource_download(self, hit, version, inst, target_dir, sub_dir):
        return self._resource_downloads().download(hit, version, inst, target_dir, sub_dir)

    def _resource_download_modpack(self, hit, version):
        return self._resource_downloads().download_pack(hit, version)

    def _tidy_base_versions(self):
        """兼容旧调用；整理逻辑由实例目录服务负责。"""
        self.instance_catalog.tidy_base_versions()

    @staticmethod
    def _instance_icon(instance_id: str):
        """Prefer a modpack/launcher icon, then JSON favicon, then fallback."""
        instance_dir = os.path.join(paths.GAME_DIR, "versions", instance_id)
        for relative in ("icon.png", "instance.png", "pack.png", "logo.png",
                         os.path.join("PCL", "Logo.png"),
                         os.path.join(".minecraft", "icon.png"),
                         os.path.join(".minecraft", "instance.png")):
            image_path = os.path.join(instance_dir, relative)
            try:
                if (not os.path.isfile(image_path) or os.path.islink(image_path)
                        or os.path.getsize(image_path) > 5 * 1024 * 1024):
                    continue
                reader = QImageReader(image_path)
                dimensions = reader.size()
                if (dimensions.width() <= 0 or dimensions.height() <= 0
                        or dimensions.width() > 4096 or dimensions.height() > 4096):
                    continue
                reader.setScaledSize(dimensions.scaled(
                    QSize(64, 64), Qt.AspectRatioMode.KeepAspectRatio))
                image = reader.read()
                if not image.isNull():
                    return QIcon(QPixmap.fromImage(image))
            except (OSError, TypeError, ValueError):
                continue
        try:
            vjson = os.path.join(instance_dir, instance_id + ".json")
            with open(vjson, encoding="utf-8") as f:
                data = json.load(f)
            favicon = data.get("favicon")
            if favicon:
                pixmap = QPixmap()
                if pixmap.loadFromData(base64.b64decode(favicon)):
                    return QIcon(pixmap)
        except Exception:
            pass
        return LibraryActions._placeholder_icon(instance_id)

    @staticmethod
    def _placeholder_icon(instance_id: str):
        """生成占位封面:按名字哈希选颜色,画上名字前两个字符"""
        palette = ["#5B8DEF", "#6BCB77", "#FF6B6B", "#FFD93D", "#B980F0",
                   "#4ECDC4", "#F78FB3", "#82B74B", "#E07B54", "#3E7CB1"]
        idx = sum(ord(c) for c in instance_id) % len(palette)
        pixmap = QPixmap(64, 64)
        pixmap.fill(QColor(palette[idx]))
        painter = QPainter(pixmap)
        painter.setPen(QColor("white"))
        font = painter.font()
        font.setPointSize(20)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, instance_id[:2])
        painter.end()
        return QIcon(pixmap)

    def write_cheat_sheet(self, instances: list):
        """兼容旧调用；写入实例记录并保留用户备注。"""
        self.instance_catalog.write_record(instances)

    def launch_selected_instance(self, inst=None):
        """启动"我的版本"里选中的实例(双击或按钮)"""
        if inst is None:
            item = self.instance_list.currentItem()
            inst = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if not isinstance(inst, dict) or not inst.get('id'):
            self.statusBar().showMessage("请先选一个实例(双击也可以直接启动)")
            return
        self.selected_version = {**inst, "local": True, "type": "instance"}
        self.statusBar().showMessage(f"启动实例: {inst['id']}")
        self.launch_selected()

    # ---- 右键菜单 ----
    def _instance_menu(self, pos):
        """实例右键:一键配置 / 重命名 / 备份 / 打开目录 / 删除实例"""
        item = self.instance_list.itemAt(pos)
        if item is None:
            return
        inst = item.data(Qt.ItemDataRole.UserRole)
        self._show_instance_menu(inst, self.instance_list.mapToGlobal(pos))

    def _instance_menu_entries(self, inst):
        """Build the shared instance commands without creating a widget action."""
        if not inst or not inst.get("id"):
            return []
        entries = []
        if inst.get("edition") == HORIZON_EDITION:
            entries.append({"kind": "command", "key": "horizon", "label": t('更换 Horizon 版本…')})
        else:
            children = [
                {"kind": "command", "key": "bridge", "label": t('Bridge Mod（推荐）…')},
                {"kind": "command", "key": "rcon", "label": t('RCON（临时方案）…'),
                 "hint": t('临时方案:需要 Lan Server Properties + 进世界按 ESC → 对局域网开放')},
            ]
            children.extend(self._command_setup()._online_mod_menu_entries(inst))
            entries.append({"kind": "submenu", "label": t('一键配置'), "children": children})
        entries.extend([
            {"kind": "command", "key": "rename", "label": t('重命名实例…')},
            {"kind": "command", "key": "backup", "label": t('备份实例')},
            {"kind": "command", "key": "folder", "label": t('打开实例目录')},
            {"kind": "separator", "separator": True},
            {"kind": "command", "key": "delete", "label": t('删除实例…')},
        ])
        return entries

    def _show_instance_menu(self, inst, global_pos):
        """Show the native Quick menu in the main instance catalogue."""
        entries = self._instance_menu_entries(inst)
        if entries:
            self.home_panel.library_view.open_menu(inst, entries, global_pos)

    def _on_instance_menu_command(self, inst, command):
        """Dispatch commands shared by the home catalogue and AI sidebar."""
        if not inst or not inst.get("id"):
            return False
        actions = {
            "horizon": lambda: self._change_horizon_version(inst),
            "bridge": lambda: self._one_click_bridge_for(inst),
            "rcon": lambda: self._one_click_rcon_for(inst),
            "essential": lambda: self._one_click_online_mod_for(inst, "essential"),
            "e4mc": lambda: self._one_click_online_mod_for(inst, "e4mc"),
            "rename": lambda: self._rename_instance(inst),
            "backup": lambda: self.backup_current_instance(inst),
            "folder": lambda: open_path(self.game_dir_for(inst["id"])),
            "delete": lambda: self._delete_instance(inst),
        }
        action = actions.get(command)
        if action is None:
            return False
        action()
        return True

    def _change_horizon_version(self, inst):
        self._open_resource_page(1)
        self.download_tab.open_horizon(inst)

    def _current_instance(self):
        """「我的版本」当前选中的实例;没选中返回 None"""
        item = self.instance_list.currentItem()
        if item is None:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _command_setup(self):
        controller = getattr(self, '_command_setup_controller', None)
        if controller is None:
            from launcher_app.ui.command_setup_controller import CommandSetupController
            controller = CommandSetupController(
                parent=self, game_dir_for=self.game_dir_for, submit=self._run_download,
                show_status=self.statusBar().showMessage, clear_status=self.statusBar().clearMessage)
            self._command_setup_controller = controller
        return controller

    def _one_click_config_kind(self, kind: str):
        """「我的版本」首页「一键配置 ▾」按钮 → 按用户选择执行 bridge-mod / RCON / 自动。"""
        inst = self._current_instance()
        if inst is None:
            inline_notice(self, t('一键配置'), t('请先在「我的版本」里选中一个实例'))
            return
        if kind == "bridge":
            self._one_click_bridge_for(inst)
        elif kind == "rcon":
            self._one_click_rcon_for(inst)
        elif kind in ("essential", "e4mc"):
            self._one_click_online_mod_for(inst, kind)
        else:
            self._one_click_config_for(inst)

    def _one_click_config_current(self):
        """「我的版本」顶部:一键配置下拉菜单(未来扩展更多配置项)"""
        inst = self._current_instance()
        if inst is None:
            inline_notice(self, t('一键配置'), t('请先在「我的版本」里选中一个实例'))
            return
        self._one_click_config_for(inst)

    # ---- 一键配置:bridge-mod(正式方案,本地指令口) ----
    def _one_click_bridge_current(self):
        inst = self._current_instance()
        if inst is None:
            inline_notice(self, t('一键配置'), t('请先在「我的版本」里选中一个实例'))
            return
        self._one_click_bridge_for(inst)

    def _one_click_bridge_for(self, inst):
        return self._command_setup()._one_click_bridge_for(inst)

    def _check_bridge_async(self, inst, on_ready):
        return self._command_setup()._check_bridge_async(inst, on_ready)

    def _on_bridge_status_ready(self, inst, payload):
        return self._command_setup()._on_bridge_status_ready(inst, payload)

    # ---- 一键配置:RCON(临时方案,需要开局域网) ----
    def _one_click_rcon_current(self):
        inst = self._current_instance()
        if inst is None:
            inline_notice(self, t('一键配置'), t('请先在「我的版本」里选中一个实例'))
            return
        self._one_click_rcon_for(inst)

    def _one_click_rcon_for(self, inst):
        return self._command_setup()._one_click_rcon_for(inst)

    def _add_online_mod_menu_items(self, menu, inst):
        return self._command_setup()._add_online_mod_menu_items(menu, inst)

    def _one_click_online_mod_for(self, inst, slug):
        return self._command_setup()._one_click_online_mod_for(inst, slug)

    def _one_click_config_for(self, inst):
        return self._command_setup()._one_click_config_for(inst)

    def _on_config_auto_ready(self, inst, payload):
        return self._command_setup()._on_config_auto_ready(inst, payload)

    def _install_bridge_mod(self, inst):
        return self._command_setup()._install_bridge_mod(inst)

    def _install_lan_server_properties(self, inst):
        return self._command_setup()._install_lan_server_properties(inst)

    def open_instance_manager(self, inst):
        """打开共用详情标签中的客户端实例详情。"""
        if inst is not None:
            self._show_instance_details(inst)
        else:
            self._sync_details_tab()

    def _on_instance_selected(self, inst):
        """同步 AI 目标；详情标签可见时同步当前客户端实例。"""
        if isinstance(inst, dict) and inst.get('id'):
            self._remember_selected_instance(str(inst['id']))
        if (self.main_tabs.currentWidget() in getattr(self, 'detail_pages', ())
                and not getattr(self.home_panel, '_server_mode', False)):
            self._sync_details_tab()
        if hasattr(self, 'ai_dock'):
            self.ai_dock.update_focus_target(inst)

    def _remember_selected_instance(self, instance_id):
        """把首页选中的实例写入配置，下次启动即使没玩过也能恢复选中。"""
        if not instance_id or getattr(self, '_last_saved_selected_id', None) == instance_id:
            return
        if isinstance(self.settings, dict) and self.settings.get('last_selected_instance') == instance_id:
            self._last_saved_selected_id = instance_id
            return
        try:
            from settings import update_setting
            update_setting('last_selected_instance', instance_id)
            self._last_saved_selected_id = instance_id
            if isinstance(self.settings, dict):
                self.settings['last_selected_instance'] = instance_id
        except Exception:
            pass

    def _sync_details_tab(self):
        """按首页当前模式，在同一个标签里显示客户端或服务端详情。"""
        if getattr(self.home_panel, '_server_mode', False):
            server = self.home_panel.server_center.selected()
            if server is not None:
                self._show_server_details(server)
                return
            prompt = t('请先在“我的实例”中选择一个服务端。')
        else:
            inst = self.home_panel.current_instance()
            if inst is not None:
                self._show_instance_details(inst)
                return
            prompt = t('请先在“我的实例”中选择一个实例。')
        self.details_placeholder.rootObject().setProperty("message", prompt)
        self.main_tabs.setCurrentWidget(self.details_placeholder)

    def _leave_mode_for_details(self):
        if getattr(self, "_settings_open", False):
            self._close_settings()
        if getattr(self, "_ai_focus_mode", False):
            self._finish_ai_focus_mode(False)

    def _show_instance_details(self, inst, switch: bool = True):
        if switch:
            self._leave_mode_for_details()
        self.instance_details.set_instance(inst, paths.GAME_DIR)
        if switch:
            self.main_tabs.setCurrentWidget(self.instance_details)

    def _hide_instance_details(self):
        self._sync_details_tab()

    # ---- 服务端详情(与实例详情同构) ----
    def _on_server_selected(self, server):
        """详情标签可见时同步当前服务端。"""
        if (self.main_tabs.currentWidget() in getattr(self, "detail_pages", ())
                and getattr(self.home_panel, '_server_mode', False)):
            self._sync_details_tab()

    def _show_server_details(self, server, switch: bool = True):
        if switch:
            self._leave_mode_for_details()
        self.server_details.set_server(server)
        if switch:
            self.main_tabs.setCurrentWidget(self.server_details)

    def _hide_server_details(self):
        self._sync_details_tab()

    def _open_details_for_current(self):
        """左侧「实例详情」按钮:按当前左侧面板所处模式决定打开哪个详情页。

        客户端模式未选实例时给出提示,而不是默默什么都不做——那是之前
        「点了没反应」的问题来源。
        """
        home = self.home_panel
        if getattr(home, '_server_mode', False):
            server = home.server_center.selected()
            if server is None:
                inline_notice(self, t('实例详情'), t('请先在右侧选中一个服务端。'), anchor=home.details_btn)
                return
            self._show_server_details(server)
            return
        inst = home.current_instance()
        if inst is None:
            inline_notice(self, t('实例详情'), t('请先在右侧选中一个实例。'), anchor=home.details_btn)
            return
        self._show_instance_details(inst)

    def _smart_import_path(self, path: str):
        """「导入服务端 → 智能导入」:交给既有的智能导入流程。"""
        from launcher_app.ui.smart_import_ui import start_smart_import
        start_smart_import(self, path)

    def _on_main_tab_changed(self, idx: int):
        """主标签页切换时短暂显现新页面。"""
        w = self.main_tabs.widget(idx) if 0 <= idx < self.main_tabs.count() else None
        if self.main_tabs.is_workspace_page(w):
            self._reveal_workspace_content(w)
        if (w is self.resource_center and self.resource_center.version_manifest is None
                and not self.version_manifest.is_loading and not self._manifest_retry_timer.isActive()):
            self.load_versions()
        self._update_mode_button()

    def _reveal_workspace_content(self, w):
        from launcher_app.ui.ui_anim import reveal, reveal_content
        if w is self.resource_center:
            prefetch = getattr(w, "prefetch_categories", None)
            if callable(prefetch):
                prefetch()
            reveal_page = getattr(w, "reveal", None)
            if callable(reveal_page):
                reveal_page()
            else:
                reveal_content(self.resource_center.stack)
        elif w is getattr(self, 'online_center', None) and w is not None:
            reveal_page = getattr(w, "reveal", None)
            if callable(reveal_page):
                reveal_page()
            else:
                reveal_content(w.shell.stack)
        elif w is self.home_panel:
            reveal_content(self.home_panel._right_panel)
        elif w in self.detail_pages:
            reveal_page = getattr(w, "reveal", None)
            if callable(reveal_page):
                reveal_page()
            else:
                shell = getattr(w, "shell", None)
                reveal_content(shell.stack if shell is not None else w)
        elif w is not None:
            reveal(w)

    def _home_open_instance_manager(self, inst):
        """「我的版本」首页 → 实例设置/版本设置 需要打开实例管理时调用。

        没选中实例就提示,避免打开一个空管理界面让人困惑。"""
        if inst is None:
            inline_notice(self, t("INSTANCE_SETTINGS"),
                                    t("SELECT_AN_INSTANCE_ON_THE_RIGHT_FIRST"))
            return
        self.open_instance_manager(inst)

    def _on_login_changed(self):
        """首页登录卡片改了离线昵称 → 重读设置,刷新登录显示。"""
        self.settings = load_settings()
        self.home_panel.refresh_login()
        if hasattr(self, "ai_focus_sidebar"):
            self.ai_focus_sidebar.refresh()
        self.statusBar().showMessage(t("LOGIN_INFO_UPDATED"))

    def _instance_actions(self):
        from launcher_app.instances.instance_actions import InstanceActions
        from launcher_app.ui.instance_actions_controller import InstanceActionsController
        from settings import update_setting
        preparing = lambda: self.download_tasks.is_running or (self._launch_task is not None and self._launch_task.is_running)
        return InstanceActionsController(
            parent=self, service_factory=lambda: InstanceActions(paths.GAME_DIR),
            busy_any=lambda: bool(self._running_instances) or preparing(),
            busy_instance=lambda instance: instance in self._running_instances or preparing(),
            settings=lambda: self.settings,
            save_last_played=lambda instance: update_setting('last_played_instance', instance),
            refresh=self.refresh_instances, select=self._select_instance_by_id,
            reload_versions=self.load_versions, show_status=self.statusBar().showMessage,
            log_feedback=self._log_feedback)

    def _confirm_instance_action(self, action, instance=None):
        """首页共享场景：删除实例/清空实例在页内展开确认，不弹确认窗。"""
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        if action == "clear":
            prompt = t('确定要删除所有实例吗?\n(versions 目录会被清空,共用文件保留)')
        else:
            prompt = t('确定删除实例 {v0} 吗?\n(只删该实例,共用文件保留)').format(
                v0=(instance.get('id') if isinstance(instance, dict) else ''))
        self._pending_instance_action = (action, instance)
        root.setProperty("instanceConfirmPrompt", prompt)
        root.setProperty("instanceConfirmPending", True)
        return True

    def _confirm_pending_instance_action(self):
        pending = getattr(self, "_pending_instance_action", None)
        self._pending_instance_action = None
        if not pending:
            return
        action, instance = pending
        controller = self._instance_actions()
        if action == "clear":
            controller.clear(confirm=False)
        elif action == "delete" and instance:
            controller.delete(instance, confirm=False)

    def _request_instance_rename(self, instance, prompt):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        self._pending_instance_rename = instance
        root.setProperty("renamePrompt", str(prompt))
        root.setProperty("renameValue", str(instance.get('name') or instance.get('id') or ""))
        root.setProperty("renamePlaceholder", t('重命名实例'))
        root.setProperty("renamePending", True)
        return True

    def _confirm_pending_instance_rename(self, name):
        instance = getattr(self, "_pending_instance_rename", None)
        self._pending_instance_rename = None
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is not None:
            root.setProperty("renamePending", False)
        if not instance:
            return
        self._instance_actions().rename(instance, (name or "").strip())

    def _request_cloud_link_import(self):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            from launcher_app.ui.browser_downloads import start_cloud_browser_import
            start_cloud_browser_import(self)
            return
        root.setProperty("cloudLinkPrompt", t('从网盘链接导入（正在努力完善功能）'))
        root.setProperty("cloudLinkPlaceholder", t('粘贴网盘分享链接'))
        root.setProperty("cloudLinkValue", "")
        root.setProperty("cloudLinkPending", True)

    def _confirm_cloud_link_import(self, text):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is not None:
            root.setProperty("cloudLinkPending", False)
        text = (text or "").strip()
        if not text:
            return
        from launcher_app.ui.browser_downloads import start_cloud_browser_import
        start_cloud_browser_import(self, text)

    def _show_server_confirm(self, prompt, label, action):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        self._pending_server_confirm_action = action
        root.setProperty("serverConfirmPrompt", str(prompt))
        root.setProperty("serverConfirmLabel", str(label))
        root.setProperty("serverConfirmPending", True)
        return True

    def _confirm_server_force_stop(self, server, state):
        """首页共享场景：强制结束服务端在页内展开确认，不弹确认窗。"""
        controller = getattr(getattr(self, "home_panel", None), "server_center", None)
        prompt = t(
            '将强制结束「{v0}」（PID {v1}）。\n这不会正常保存世界，可能丢失未保存的内容。确定继续？').format(
            v0=(server.get('name')), v1=(state.get('pid')))
        return self._show_server_confirm(
            prompt, t('强制结束'),
            lambda: controller.force_stop(confirmed=True) if controller is not None else None)

    def _confirm_pending_server_force_stop(self):
        action = getattr(self, "_pending_server_confirm_action", None)
        self._pending_server_confirm_action = None
        if callable(action):
            action()

    def _confirm_server_runtime_action(self, prompt, action, label=None):
        """首页共享场景：服务端运行库导出/补全确认在页内展开。"""
        return self._show_server_confirm(prompt, label or t('继续'), action)

    def _prompt_server_runtime_text(self, prompt, default, callback):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        self._pending_server_runtime_prompt = ("text", callback)
        root.setProperty("serverPrompt", str(prompt))
        root.setProperty("serverTextValue", str(default or ""))
        root.setProperty("serverPromptTextPending", True)
        return True

    def _confirm_server_runtime_text(self, value):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is not None:
            root.setProperty("serverPromptTextPending", False)
        pending = getattr(self, "_pending_server_runtime_prompt", None)
        self._pending_server_runtime_prompt = None
        if pending and pending[0] == "text":
            pending[1]((value or "").strip() or None)

    def _prompt_server_runtime_choice(self, prompt, options, callback):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        self._pending_server_runtime_prompt = ("choice", callback)
        root.setProperty("serverChoicePrompt", str(prompt))
        root.setProperty("serverChoices", [{"key": str(o), "label": str(o)} for o in options])
        root.setProperty("serverPromptChoicePending", True)
        return True

    def _confirm_server_runtime_choice(self, key):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is not None:
            root.setProperty("serverPromptChoicePending", False)
        pending = getattr(self, "_pending_server_runtime_prompt", None)
        self._pending_server_runtime_prompt = None
        if pending and pending[0] == "choice":
            pending[1](str(key) if key else None)

    def _confirm_command_setup(self, prompt, action):
        """首页共享场景：一键配置下载确认在页内展开，不弹确认窗。"""
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        self._pending_command_setup = action
        root.setProperty("setupConfirmPrompt", str(prompt))
        root.setProperty("setupConfirmPending", True)
        return True

    def _confirm_pending_command_setup(self):
        action = getattr(self, "_pending_command_setup", None)
        self._pending_command_setup = None
        if callable(action):
            action()

    def _prompt_system_confirm(self, prompt, on_confirm, on_cancel=None,
                               confirm_label=None, cancel_label=None,
                               option_text=None, on_option=None, single_action=False):
        """首页共享场景的通用确认：供没有独立内联块的系统级提问使用。"""
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        self._pending_system_confirm = (on_confirm, on_cancel, on_option)
        root.setProperty("systemConfirmPrompt", str(prompt))
        root.setProperty("systemConfirmConfirmLabel", str(confirm_label or t('确认')))
        root.setProperty("systemConfirmCancelLabel", str(cancel_label or t('取消')))
        root.setProperty("systemConfirmOptionText", str(option_text or ''))
        root.setProperty("systemConfirmSingleAction", bool(single_action))
        root.setProperty("systemConfirmPending", True)
        return True

    def _confirm_system_confirm(self, accepted, option_checked=False):
        pending = getattr(self, "_pending_system_confirm", None)
        self._pending_system_confirm = None
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is not None:
            root.setProperty("systemConfirmPending", False)
        if not pending:
            return
        action = pending[0] if accepted else pending[1]
        if callable(action):
            action()
        if option_checked and callable(pending[2]):
            pending[2]()

    def _prompt_system_choice(self, prompt, options, callback):
        """首页共享场景的通用选择：options 为 [(key, label), ...]。"""
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is None:
            return False
        self._pending_system_choice = callback
        root.setProperty("systemChoicePrompt", str(prompt))
        root.setProperty("systemChoiceChoices", [
            {"key": str(key), "label": str(label)} for key, label in options])
        root.setProperty("systemChoicePending", True)
        return True

    def _confirm_system_choice(self, key):
        root = getattr(getattr(self, "home_panel", None), "_root", None)
        if root is not None:
            root.setProperty("systemChoicePending", False)
        action = getattr(self, "_pending_system_choice", None)
        self._pending_system_choice = None
        if callable(action):
            action(str(key or ""))

    def _select_instance_by_id(self, instance_id):
        for index in range(self.instance_list.count()):
            item = self.instance_list.item(index)
            if (item.data(Qt.ItemDataRole.UserRole) or {}).get('id') == instance_id:
                self.instance_list.setCurrentItem(item)
                break

    def backup_current_instance(self, inst):
        self._instance_actions().backup(inst)

    def _rename_instance(self, inst):
        self._instance_actions().rename(inst)

    def _delete_instance(self, inst):
        self._instance_actions().delete(inst)
