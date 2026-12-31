import os
from PySide6.QtCore import Qt, QSize, QTimer, QPoint, QRect
from PySide6.QtGui import QGuiApplication
from launcher_app.ui.updater_dialog import UpdateDialog
import launcher_app.core.i18n as i18n
from launcher_app.core.i18n import t
import paths
from os_platform.openpath import open_path
from launcher_app.extensions.skill_manager import SkillManagerDialog


class WorkspacePanels:
    def open_skin_editor(self,button):
        from launcher_app.ui.skin_studio.page import SkinPageScene, _capture_window_shot
        from launcher_app.ui.skin_studio.scene_config import scene_config
        from launcher_app.ui.ui_anim import is_animations_enabled
        shot, shot_path = ("", "")
        if self.main_tabs.currentWidget() is not getattr(self, "skin_page", None) and is_animations_enabled():
            # Grab before attaching a fresh SkinStudio scene: on Windows RHI,
            # grabWindow() deadlocks with the render thread when newly mounted
            # QQuickPaintedItems have not rendered a frame yet.
            shot, shot_path = _capture_window_shot(self)
        if not hasattr(self,"skin_page"):
            page_root = self.workspace_shell.create_page(
                "SkinStudio.qml", {"config": scene_config()}, name="skin")
            self.skin_page = SkinPageScene(self, page_root, self)
            self.main_tabs.add_scene_page(self.skin_page, "skin", "", nav=False)
        if self.main_tabs.currentWidget() is not self.skin_page:
            self.skin_page.enter(button, shot=shot, shot_path=shot_path)

    def open_settings(self, tab: str | None = None):
        """在主窗口中打开两种模式共用的设置页。"""
        self.settings_center.refresh_backup_settings()
        if tab == "mirror":
            self.settings_center.shell.switch_by_label(t("MIRROR"))
        if self._settings_open:
            return
        self._settings_restore = {
            'page': self.main_tabs.currentWidget(),
            'dock_visible': self.ai_dock.isVisible(),
            'download_visible': self.dl_indicator.isVisible(),
        }
        self._settings_open = True
        self.ai_dock.hide()
        self.main_tabs.setMaximumWidth(16777215)
        self.main_tabs.setCurrentWidget(self.settings_page)
        self.dl_indicator.raise_()
        self._update_mode_button()
        self._recompute_wallpaper()
        self.settings_center.reveal()

    def _close_settings(self):
        self.settings_center.flush_autosave()
        if not self._settings_open:
            return
        saved = self._settings_restore
        self._settings_open = False
        if hasattr(self, "settings_surface"):
            self.settings_surface.clear()
        if self._ai_focus_mode:
            self.main_tabs.setMaximumWidth(300)
            self.main_tabs.setCurrentWidget(self.ai_focus_sidebar)
        else:
            self.main_tabs.setCurrentWidget(saved["page"])
        self.ai_dock.setVisible(saved['dock_visible'])
        self.dl_indicator.setVisible(saved['download_visible'])
        self.dl_indicator.raise_()
        self._update_mode_button()
        self._recompute_wallpaper()

    def _update_mode_button(self):
        self.main_tabs.sync_navigation()

    def _on_settings_applied(self):
        """设置窗口保存后:刷新本窗口与各处联动。"""
        s = self.settings_center.settings
        self.settings = s
        from launcher_app.ui.ui_anim import set_animations_enabled
        set_animations_enabled(s.get("ui_animations_enabled", True))
        self.ai_dock.apply_settings(s)
        self.skill_mgr.settings = s
        self.resource_center.set_ui_mode(s.get("ui_mode", "beginner"))
        self.refresh_instances()   # 游戏目录可能被改了,重新扫描
        self._watch_versions_dir()   # 游戏目录若变更,把监听指向新的 versions/
        self._on_visual_settings_changed()   # 主题/壁纸/遮罩变化 → 立即生效
        self.statusBar().showMessage("设置已保存")

    def _on_visual_settings_changed(self):
        """颜色/壁纸/动画自动保存后只刷新外观，避免重扫实例和重载 AI。"""
        self.settings = self.settings_center.settings
        from launcher_app.ui.ui_style import (set_theme_mode, apply_global_dark_palette,
                              popup_menu_style, refresh_theme)
        set_theme_mode(self.settings.get('ui_theme', 'system'))
        apply_global_dark_palette(QGuiApplication.instance())
        refresh_theme()
        self.title_bar.refresh_theme()
        self.ai_dock._dock_header.refresh_theme()
        from launcher_app.ui.ui_anim import set_animations_enabled
        set_animations_enabled(self.settings.get("ui_animations_enabled", True))
        self.apply_background()
        self._apply_dock_separator_style()
        self.dl_indicator.update()
        self.home_panel.refresh_visual()
        from .quick_theme import refresh_surfaces
        refresh_surfaces()

    def _on_system_color_scheme_changed(self, *_):
        """System mode selects an app theme, then refreshes all app surfaces."""
        if self.settings_center.appearance.property("themeKey") != 'system':
            return
        self.settings_center.refresh_wallpaper_defaults()
        self._on_visual_settings_changed()

    def _on_runtime_settings_changed(self):
        """Java 首选等设置保存后立即供启动服务读取，不做昂贵的界面刷新。"""
        self.settings = self.settings_center.settings

    def apply_background(self):
        """按设置应用背景壁纸 + 遮罩 + 面板/按钮/文本框透明化(阶段 2 · 决策 2)。"""
        from launcher_app.ui.ui_background import (mask_strength,
                                   input_style_qss, scroll_surface_qss)
        from launcher_app.ui.ui_tokens import set_wallpaper_active, is_wallpaper_active
        from launcher_app.ui.wallpaper_assets import blur_strength
        self.wallpaper_preview.reset(blur_strength(self.settings))
        pix = self.wallpaper_preview.committed_frame(self.settings)
        mask = mask_strength(self.settings)
        active = pix is not None
        self._wallpaper_source = pix
        self._wallpaper_mask = mask
        self._recompute_wallpaper()
        from launcher_app.ui.ui_style import card_btn_style, refresh_theme
        changed = is_wallpaper_active() != active
        set_wallpaper_active(active)
        app = QGuiApplication.instance()
        if app is not None and hasattr(app, "setStyleSheet"):
            new_qss = card_btn_style("4px 8px") + scroll_surface_qss()
            if active:
                new_qss += input_style_qss()
            if app.styleSheet() != new_qss:
                app.setStyleSheet(new_qss)
        if changed:
            refresh_theme()
            from .quick_theme import refresh_surfaces
            refresh_surfaces()
        self._apply_dock_separator_style()

    def _apply_dock_separator_style(self):
        """Give the AI dock a visible, generous resize seam."""
        if not getattr(self, "isWidgetType", lambda: False)():
            return
        from launcher_app.ui.ui_style import current_color
        base = current_color('btn_border')
        hover = current_color('accent')
        style = (
            f'QMainWindow::separator {{ background: {base}; width: 7px; height: 7px; }}'
            f'QMainWindow::separator:hover {{ background: {hover}; }}')
        if style != self.styleSheet():
            self.setStyleSheet(style)

    def _recompute_wallpaper(self):
        """Publish the asset to active views; keep dock compatibility state here."""
        from launcher_app.ui.wallpaper_presenter import present_wallpaper
        settings_open = getattr(self, '_settings_open', False)
        focus = getattr(self, '_ai_focus_mode', False) and not settings_open
        disabled = getattr(self, '_wallpaper_source', None) is None
        settings_surface = (getattr(self, "settings_surface", None)
                            or getattr(self, "settings_page", None))
        focus_surface = getattr(self, "ai_focus_sidebar", None) if focus or disabled else None
        if focus_surface is not None and not getattr(focus_surface, "isWidgetType", lambda: False)():
            # Shared-scene sidebars already sit above the workspace background.
            focus_surface = None
        canvas = present_wallpaper(
            getattr(self, '_wallpaper_source', None),
            getattr(self, '_wallpaper_mask', 0.55),
            background=getattr(self, '_background', None),
            settings_surface=settings_surface if settings_open else None,
            focus_surface=focus_surface,
            focus_width=self.width() if focus else 0,
            dock_width=self._ai_dock_width() if not settings_open and not focus else 0,
        )
        if canvas is not None:
            self._wallpaper_scaled = canvas.pixmap
            self._wallpaper_ox, self._wallpaper_oy = canvas.x, canvas.y
            self._sync_ai_wallpaper()

    def _ai_dock_width(self) -> int:
        """右侧 AI dock 的当前宽度(用于共享画布覆盖「中央 + dock」的左右跨度)。
        用 isHidden 而非 isVisible:初始布局阶段 isVisible 可能尚未置真。"""
        try:
            d = getattr(self, "ai_dock", None)
            if d is not None and d.parentWidget() is self and not d.isFloating() and not d.isHidden():
                return max(0, d.width())
        except Exception:
            pass
        return 0

    def _sync_ai_wallpaper(self):
        """按 AI 窗口相对主窗口的位置同步壁纸。"""
        if hasattr(self, "ai_dock") and hasattr(self.ai_dock, "_sync_wallpaper_view"):
            self.ai_dock._sync_wallpaper_view()

    def open_update_dialog(self):
        """设置 → 检查更新:AMCL 启动器 + bridge-mod(帮助菜单已移除,入口并入设置菜单)"""
        dlg = UpdateDialog(self)
        dlg.exec()

    def _sync_ai_mode_entry(self, *_):
        dock = self.ai_dock
        dock._dock_header.mode_button.setVisible(
            self._ai_focus_mode or (dock.isFloating() and dock.tabs.currentIndex() == 0))

    def _queue_ai_mode_change(self):
        entering = not self._ai_focus_mode
        QTimer.singleShot(0, self, lambda: self._finish_ai_focus_mode(entering))

    def _toggle_ai_focus_mode(self):
        self._finish_ai_focus_mode(not self._ai_focus_mode)

    def _ai_focus_rail_width(self) -> int:
        """Match VersionHome.railWidth so the left AI list reads like the normal rail."""
        return max(250, min(360, int(self.width() * 0.3)))

    def _finish_ai_focus_mode(self, entering):
        """Reuse the live AI dock so its messages, tools and input stay intact."""
        if entering == self._ai_focus_mode:
            return
        if entering:
            if self._settings_open:
                self._close_settings()
            dock = self.ai_dock
            embedded = getattr(dock, "_embedded_ai", False)
            if dock.tabs.currentIndex() == 5:
                # The screenshot picker is a transient chat sub-page; AI mode
                # always starts from chat instead of restoring a hidden picker.
                dock.screenshot_picker.close()
            self._ai_focus_restore = {
                'page': self.main_tabs.currentWidget(),
                'visible': dock.isVisible(),
                'floating': dock.isFloating(),
                'geometry': dock.geometry(),
                'width': dock.width(),
                'features': dock.features(),
                'tab': dock.tabs.currentIndex(),
                'status_visible': self.statusBar().isVisible(),
                'download_visible': self.dl_indicator.isVisible(),
            }
            self.ai_focus_sidebar.refresh_from_home()
            if dock.isFloating():
                dock.hide()
                dock.setFloating(False)
            dock.setFeatures(type(dock.features())(0))
            dock.tabs.setCurrentIndex(0)
            dock.set_focus_mode(True)
            current = self.instance_list.currentItem()
            dock.update_focus_target(
                current.data(Qt.ItemDataRole.UserRole) if current else None)
            header = dock._dock_header
            header.mode_button.setProperty("text", t('常规模式'))
            scene_mode = getattr(dock, "_scene_mode", None)
            if scene_mode is not None:
                scene_mode.setProperty("text", t('常规模式'))
            header.tasks_button.setVisible(False)
            header.archive_button.setVisible(False)
            header.controls.setVisible(False)
            header.chat_button.setProperty("text", t('对话'))
            self.main_tabs.setCurrentWidget(self.ai_focus_sidebar)
            if not embedded:
                self.main_tabs.setMaximumWidth(300)
            dock.show()
            self.statusBar().hide()
            self.dl_indicator.hide()
            self._ai_focus_mode = True
            self._recompute_wallpaper()
            QTimer.singleShot(0, lambda: dock.set_docked_width(
                max(320, self.width() - self._ai_focus_rail_width())))
            QTimer.singleShot(0, self._recompute_wallpaper)
            QTimer.singleShot(0, dock.input.setFocus)
        else:
            saved = getattr(self, '_ai_focus_restore', {})
            self._ai_focus_mode = False
            self.main_tabs.setMaximumWidth(16777215)
            self.main_tabs.setCurrentWidget(saved["page"])
            dock = self.ai_dock
            header = dock._dock_header
            header.mode_button.setProperty("text", t('AI 模式'))
            scene_mode = getattr(dock, "_scene_mode", None)
            if scene_mode is not None:
                scene_mode.setProperty("text", t('AI 模式'))
            header.tasks_button.setVisible(True)
            header.archive_button.setVisible(True)
            header.chat_button.setProperty("text", t('聊天'))
            dock.setFeatures(saved.get('features', dock.features()))
            dock.tabs.setCurrentIndex(saved.get('tab', 0))
            if saved.get('floating'):
                dock.hide()
                dock.setFloating(True)
                dock.setGeometry(saved['geometry'])
            else:
                QTimer.singleShot(0, lambda: dock.set_docked_width(saved.get('width', 360)))
            # Restore the compact QML layout only after the native floating
            # transition. Otherwise Windows can retain the focus-mode frame.
            dock.set_focus_mode(False)
            header.update_floating_state(dock.isFloating())
            dock.setVisible(saved.get('visible', True))
            if saved.get('tab', 0) == 0:
                QTimer.singleShot(0, dock, self._restore_composer_focus)
            self.statusBar().setVisible(saved.get('status_visible', True))
            self.dl_indicator.setVisible(saved.get('download_visible', False))
            self.dl_indicator.raise_()
            self._ai_focus_restore = None
        self._sync_ai_mode_entry()
        self._update_mode_button()
        self._remember_ai_focus_mode()
        from launcher_app.ui.ui_anim import reveal
        reveal(self.main_tabs.currentWidget())
        QTimer.singleShot(0, self._refresh_central_geometry)

    def _remember_ai_focus_mode(self):
        enabled = bool(self._ai_focus_mode)
        self.settings["ai_focus_mode"] = enabled
        center = getattr(self, "settings_center", None)
        if center is not None:
            try:
                center.settings["ai_focus_mode"] = enabled
            except (AttributeError, TypeError):
                pass
        from settings import update_settings
        try:
            update_settings(lambda live: live.__setitem__("ai_focus_mode", enabled))
        except OSError:
            pass

    def _restore_ai_mode_on_startup(self):
        if not self._ai_focus_mode and bool(self.settings.get("ai_focus_mode")):
            self._finish_ai_focus_mode(True)

    def _restore_composer_focus(self, attempt=0):
        """Reactivate a floating tool window and confirm its Quick input focus."""
        dock = self.ai_dock
        if (not dock.isFloating() or not dock.isVisible()
                or dock.tabs.currentIndex() != 0):
            return
        active = QGuiApplication.focusWindow()
        floating = getattr(dock, "_floating_window", None)
        if attempt and active not in (None, self, floating):
            return
        from PySide6.QtCore import QObject
        draft = dock.input.form.findChild(QObject, "draft")
        quick = dock.history.quickWindow()
        focus_item = quick.activeFocusItem() if quick is not None else None
        if attempt and focus_item is not None and focus_item != draft:
            return
        dock.raise_()
        dock.activateWindow()
        dock.input.setFocus()
        ready = dock.isActiveWindow() and draft.property("activeFocus")
        # Native reparenting can clear an initially successful forceActiveFocus
        # one event later. Confirm twice; stop as soon as the user picks another
        # Quick control or another application window.
        if attempt < 5 and (attempt < 2 or not ready):
            QTimer.singleShot(40, dock,
                              lambda: self._restore_composer_focus(attempt + 1))

    def _toggle_ai(self, checked: bool):
        """显示/隐藏右侧 AI 对话栏(靠其自身标题/关闭控制,不再有菜单入口)"""
        if checked:
            self.open_chat_window()
        else:
            self.ai_dock.hide()

    def open_online_center(self):
        self.main_tabs.navigate(self.main_tabs.indexOf(self.online_center))

    def _open_resource_page(self, page_index: int):
        """首页常用操作直达资源中心，避免新建游戏/下载 Mod 被埋进二级菜单。"""
        if not hasattr(self, "resource_center") or not hasattr(self, "main_tabs"):
            return
        idx = self.main_tabs.indexOf(self.resource_center)
        if idx >= 0:
            self.main_tabs.navigate(idx)
        self.resource_center.switch_to(int(page_index))

    def open_tutorial(self):
        """Keep older tutorial entry points on the current spotlight walkthrough."""
        self.open_guide_demo()

    def open_guide_demo(self, intro: bool = False):
        """用聚光遮罩引导首次下载、选版本/加载器和启动；不执行下载。"""
        # 兼容显式请求旧基础知识页的调用；首次引导和设置重播均直接进入遮罩。
        if intro:
            try:
                from launcher_app.ui.tutorial_intro import TutorialIntroDialog
                if TutorialIntroDialog(self).exec() != 1:
                    return   # 用户跳过基础知识 → 不继续引导
            except Exception:
                pass

        from launcher_app.ui.guide_overlay import GuideDriver
        from launcher_app.ui.tutorial_steps import first_game_steps
        self._guide_driver = GuideDriver(self, first_game_steps())
        self._guide_driver.finished.connect(lambda: self.statusBar().showMessage("引导教程演示结束"))
        self._guide_driver.start()

    def sync_skill_manager(self):
        """Propagate immediate native-page changes to the other launcher surfaces."""
        self.home_panel.set_smart_import_enabled(
            self.skill_mgr.is_enabled('smart_import'))
        clients = self.settings.get('mcp_clients', [])
        center = getattr(self, 'settings_center', None)
        if center is not None:
            center.settings['mcp_clients'] = clients
            mcp_page = getattr(center, '_mcp_settings', None)
            if mcp_page is not None:
                from launcher_app.browser.mcp_config import format_mcp_entries
                mcp_page.setProperty('clients', format_mcp_entries(clients))

    def open_skill_manager(self):
        """设置等外部入口仍可使用独立原生窗口；AI 顶部入口使用内嵌页。"""
        dlg = SkillManagerDialog(self.skill_mgr, self)
        dlg.exec()
        WorkspacePanels.sync_skill_manager(self)

    def send_game_command_dialog(self):
        """手动给运行中的游戏发指令(如 /summon zombie)。也可在 AI 输入框直接输 / 开头。"""
        from launcher_app.ui.quick_inputs import ask_text
        from launcher_app.instances.game_command import send_command
        cmd, ok = ask_text(self, t('发送游戏指令'),
                                       t('输入游戏指令(如 summon zombie,可省略开头的 /):'))
        if not ok or not cmd.strip():
            return
        result = send_command(cmd, self)
        if "\n" in result:
            from launcher_app.ui.ui_notifications import inline_notice
            inline_notice(self, t('游戏指令'), result)
        else:
            self.statusBar().showMessage(result)

    def _on_ai_visibility(self, visible: bool):
        if visible and self.ai_dock.isFloating():
            self.ai_dock._dock_header.snap.follow()
        if hasattr(self, "dl_indicator"):
            QTimer.singleShot(0, self, self._place_download_ball)
        if getattr(self, "_wallpaper_source", None) is not None:
            self._recompute_wallpaper()

    def _open_status_ball(self):
        if self.ai_dock.isVisible():
            # 状态球是 AI 窗口的开关：已展开时再点一次收回。
            self.ai_dock.animate_floating_hide()
        elif self.task_center.has_pending_confirmation:
            self.task_center.present()
        elif self.task_center.has_incomplete_import or self.dl_indicator._failed:
            record = next((record for state in ('incomplete', 'failed')
                           for record in reversed(self.task_center.tasks.values())
                           if record.state == state), None)
            if record:
                self.task_center.show_task(record.id)
            else:
                self.open_download_detail()
        else:
            self.open_chat_window()

    def open_task_window(self):
        if self._ai_focus_mode:
            self._toggle_ai_focus_mode()
        self.ai_dock.open_task_status()
        self._show_assistant_window()

    def open_chat_window(self):
        self.ai_dock.tabs.setCurrentIndex(0)
        self._show_assistant_window()

    def _show_assistant_window(self):
        dock = self.ai_dock
        if self._ai_focus_mode:
            self._finish_ai_focus_mode(False)
        was_visible = dock.isVisible()
        # 点击状态球 / AI 入口的首次打开直接使用独立浮窗，不再先落成
        # 右侧停靠栏。先切浮窗再 show，避免主页面窗口宽度瞬间让位再恢复。
        dock.setFloating(True)
        dock.show()
        if not was_visible:
            dock.animate_floating_open()
        dock.raise_()
        dock.activateWindow()

    def ai_context(self) -> str:
        from launcher_app.ai.context_builder import launcher_context
        item = self.instance_list.currentItem()
        instance = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        return launcher_context(self.settings, instance, i18n.get_language(), self.skill_mgr.ai_hints())

    # ---- 查看:图标/列表视图切换 ----
    def set_view_mode(self, list_widget, icon_mode: bool, key: str):
        """切换实例 Quick 网格或列表视图，并记住设置。"""
        if list_widget is self.instance_list:
            self.home_panel.library_view.rootObject().setProperty("tiles", bool(icon_mode))
        setting_key = f"view_icons_{key}"
        value = bool(icon_mode)
        if self.settings.get(setting_key) == value:
            return
        self.settings[setting_key] = value
        from settings import update_setting
        try:
            update_setting(setting_key, value)
        except OSError:
            # 启动时布局只能读配置；配置目录不可写不应让窗口打不开。
            pass

    # ---- 文件菜单动作 ----
    def open_game_dir(self):
        """打开游戏目录(所有版本共用文件的根目录)"""
        os.makedirs(paths.GAME_DIR, exist_ok=True)
        open_path(paths.GAME_DIR)

    def clear_instances(self):
        self._instance_actions().clear()
