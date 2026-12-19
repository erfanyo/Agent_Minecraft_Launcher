# -*- coding: utf-8 -*-
"""
设置中心:单一 Qt Quick 场景(SettingsCenter.qml)承载左菜单、各设置页与底部提示;
`SettingsShell` 保留按索引/标签切页的旧接口。解决原「设置弹窗(模态)」挡住引导遮罩的问题。

保存:颜色/壁纸/动画与 Java 管理自动保存；其余设置由底部按钮统一应用。
"""
from __future__ import annotations
from launcher_app.ui.ui_notifications import task_notice, task_warning, inline_notice, inline_warning, action_question
from launcher_app.ui.task_center import task_question
import threading
import uuid

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication

from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.ui.settings_shell import HintProxy, PageHandle, SettingsShell
from launcher_app.resources.downloader import MIRROR_SOURCES, MIRROR_STRATEGIES, MIRROR_REGION_PRESETS
from launcher_app.core.i18n import t
import paths
from paths import DEFAULT_GAME_DIR
from os_platform.openpath import open_path
from settings import update_settings
from launcher_app.ui.ui_style import (card_btn_style, muted_color, set_style,
                      COLOR_BLIND_PRESETS, check_readability, panel_style, text_color,
                      accent_color, danger_color, success_color, current_color, popup_menu_style)


from launcher_app.browser.mcp_config import (
    format_mcp_entry as _fmt_mcp_entry,
    parse_mcp_entries as _parse_mcp_entries,
)


class SettingsCenterController:
    """Shared SettingsCenter behavior bound to an existing SettingsCenter.qml root."""

    def _dialog_parent(self):
        return self if getattr(self, 'isWidgetType', lambda: False)() else getattr(self, 'host', self)

    def _create_page(self, component: str, properties: dict):
        """Create one settings page as a child of the shared Quick scene."""
        from PySide6.QtCore import QUrl
        from launcher_app.ui.workspace.quick_theme import QML_DIR, theme

        url = QUrl.fromLocalFile(str(QML_DIR / component)).toString()
        item = self._root.createPage(url, {"colors": theme(), **properties})
        if item is None:
            raise RuntimeError(f"设置页加载失败: {component}")
        return PageHandle(item)

    def reveal(self):
        """Reveal the live settings page without rebuilding it."""
        self._root.reveal()

    def _models_edited(self):
        self._models_dirty = True
        self._queue_settings_save()

    def _queue_settings_save(self, *_):
        self._settings_save_timer.start()

    def flush_autosave(self):
        if self._visual_dirty:
            self._visual_save_timer.stop()
            self._save_visual_settings()
        if self._settings_save_timer.isActive():
            self._settings_save_timer.stop()
            self.apply(automatic=True)

    def _should_show_ai_settings(self) -> bool:
        if (bool(self.settings.get("ai_configured", False))
                or bool((self.settings.get("ai_cloud_api_key")
                         or self.settings.get("ai_api_key") or "").strip())):
            return True
        try:
            import launcher_app.ai.model_registry as model_registry
            return model_registry.is_downloaded("qwen3.5-0.8b-xlam-q4km")
        except Exception:
            return False

    def refresh_ai_config_visibility(self):
        """Add the AI settings page after a model is installed or API is configured."""
        if self._should_show_ai_settings() and not hasattr(self, "ai_form"):
            self.shell.add_section(t("AI_ASSISTANT"), self._build_ai)

    # ================= 游戏 =================
    def _build_game(self) -> QWidget:
        from launcher_app.ui.jvm_options_editor import labels as jvm_labels
        from launcher_app.ui.memory_meter import budget_stats
        saved = int(self.settings.get("memory_gb", 0) or 0)
        labels = {"budget": "内存分配", "auto": "自动分配内存",
                  "autoHint": "自动：每次启动时根据当前可用内存、该实例历史峰值或 Mod 数量估算。\n手动：使用下方指定的 Java 堆上限。",
                  "manual": "手动内存:", "jvm": "JVM 启动参数", "storage": "游戏目录与版本隔离",
                  "isolate": "独立游戏目录", "isolateHint": "各版本的存档、配置和 Mod 分开保存",
                  "directory": "游戏目录:", "browse": "浏览…", "useDefault": "默认",
                  "hint": "可以是任意位置,包括 PCL2 / 官方启动器创建的 .minecraft(自动读取里面的实例)"}
        self.game_page = self._create_page("GameSettings.qml", {
            "labels": {key: t(value) for key, value in labels.items()}, "jvmLabels": jvm_labels(),
            "stats": budget_stats(saved), "automatic": saved <= 0, "memory": max(1, min(64, saved or 4)),
            "isolated": bool(self.settings.get("version_isolation", True)),
            "directory": self.settings.get("game_dir") or DEFAULT_GAME_DIR,
            "jvmArguments": self.settings.get("jvm_args") or "",
        })
        root = self.game_page.rootObject()
        root.edited.connect(self._queue_settings_save)
        def refresh_budget():
            root.setProperty("stats", budget_stats(0 if root.property("automatic") else root.property("memory")))
        root.budgetChanged.connect(refresh_budget)
        timer = QTimer(self, interval=2000)
        timer.timeout.connect(
            lambda: refresh_budget() if self.surface.isVisible() and root.property("visible") else None)
        timer.start()
        root.browse.connect(self._browse_game_dir)
        root.useDefault.connect(lambda: self._set_game_dir(DEFAULT_GAME_DIR))
        return self.game_page

    def _set_game_dir(self, directory):
        self.game_page.rootObject().setProperty("directory", directory)
        self._queue_settings_save()

    def _browse_game_dir(self):
        from launcher_app.ui.file_picker import pick_folder
        start = self.game_page.rootObject().property("directory") or DEFAULT_GAME_DIR
        directory = pick_folder(self._dialog_parent(), t("选择 Minecraft 游戏目录"), start)
        if directory:
            self._set_game_dir(directory)

    def _build_backup(self) -> QWidget:
        self.backup_page = self._create_page("BackupSettings.qml", {
            "remind": bool(self.settings.get("backup_remind_on_exit", True)),
            "automatic": bool(self.settings.get("backup_auto_on_exit", False)),
            "labels": {
                "title": t("退出游戏后的备份策略"),
                "remind": t("退出时提醒备份"),
                "remindHint": t("只在本次游玩修改了本地世界后提醒；在提醒里勾选不再提示后，可在这里恢复。"),
                "automatic": t("退出时自动备份"),
                "automaticHint": t("每次退出且本地世界有变化时自动备份；启用后不再弹出提醒。"),
                "location": t("备份保存在游戏目录的 backups/{instance_name}/ 下。联机服务器游玩不会触发本地世界备份。"),
            },
        })
        self.backup_page.rootObject().edited.connect(self._queue_settings_save)
        return self.backup_page

    def refresh_backup_settings(self):
        from settings import load_settings
        current = load_settings()
        root = self.backup_page.rootObject()
        root.setProperty("remind", bool(current.get("backup_remind_on_exit", True)))
        root.setProperty("automatic", bool(current.get("backup_auto_on_exit", False)))

    # ================= 语言 / 个性化 =================
    def _build_language(self) -> QWidget:
        from launcher_app.core.i18n import list_packs

        choices = [{"label": label, "key": key} for label, key in
                   ((t("自动(跟随系统)"), "auto"), ("中文", "zh"), ("English (preview)", "en"))]
        for key, meta in list_packs().items():
            if key not in {"auto", "zh", "en"}:
                label = t('语言包：{name} ({id})').format(name=t(meta['name']), id=key)
                choices.append({"label": label, "key": key})
        index = next((i for i, row in enumerate(choices)
                      if row["key"] == self.settings.get("language", "auto")), 0)
        self.language_page = self._create_page("LanguageSettings.qml", {
            "choices": choices, "initialIndex": index,
            "syncEnabled": bool(self.settings.get("sync_minecraft_language", True)),
            "labels": {
                "title": t("语言与游戏同步"), "picker": t("启动器语言:"),
                "sync": t("启动时同步 Minecraft 语言"),
                "help": t("开启：每次启动前把实例 options.txt 的语言设为当前启动器语言；关闭后可在游戏内独立选择。"),
                "restart": t("切换启动器语言后需要重启。语言同步可让新启动的实例跟随这里的选择。"),
            },
        })
        return self.language_page

    # ================= 个性化 =================
    def _build_ui(self) -> QWidget:
        from settings.appearance import appearance_properties
        self.appearance_page = self._create_page("AppearanceSettings.qml",
                                                 appearance_properties(self.settings))
        self.appearance = self.appearance_page.rootObject()
        self._wallpaper_blur_custom = self.settings.get("ui_wallpaper_blur") is not None
        self._wallpaper_mask_custom = self.settings.get("ui_wallpaper_mask") is not None
        self._wallpaper_user_path = self.appearance.property("userPath")
        self.appearance.visualEdited.connect(self._queue_visual_autosave)
        self.appearance.modeEdited.connect(self._queue_settings_save)
        self.appearance.themeEdited.connect(self._on_theme_combo_changed)
        self.appearance.strengthEdited.connect(self._preview_wallpaper)
        self.appearance.command.connect(self._appearance_action)
        self.appearance.imageDropped.connect(self._drop_wallpaper)
        self.appearance.colorPicked.connect(self._color_picked)
        self._refresh_color_btn_text()
        self._update_readability()
        return self.appearance_page

    def _appearance_action(self, action, value):
        if action == "color":
            names = {"accent": "强调色", "text": "文字色", "muted": "次要文字", "panel_bg": "背景色"}
            if value in names:
                self._pick_color(value, t(names[value]))
        elif action == "template":
            self._apply_cb_preset(value)
        elif action == "defaults":
            self._reset_wallpaper_defaults()
        elif action == "resetColors":
            self._reset_colors()
        elif action == "wallpaper":
            self._pick_wallpaper_image()

    def _drop_wallpaper(self, url):
        from pathlib import Path
        if url.isLocalFile():
            path = Path(url.toLocalFile())
            if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp", ".webp"}:
                self._import_wallpaper_image(str(path))

    def _copy_mcp_link(self):
        QGuiApplication.clipboard().setText(getattr(self, "_mcp_url", ""))
        if hasattr(self, "_mcp_status"):
            self._mcp_status.setText(t('已复制 HTTP 链接 → 客户端「http」选项填它'))

    def _clear_cache(self, kind: str):
        """清除 Mod 图片/描述缓存:kind='icons' 或 'desc'。清完提示删了多少个。"""
        try:
            import launcher_app.ui.image_cache as image_cache
            if kind == "icons":
                n = image_cache.clear_icons()
                msg = f"已清除 {n} 个图片缓存。"
            else:
                n = image_cache.clear_desc()
                msg = f"已清除 {n} 条描述翻译缓存。"
            inline_notice(self._dialog_parent(), t('清除缓存'), msg)
        except Exception as e:
            inline_warning(self._dialog_parent(), t('清除缓存'), t('清除失败:{v0}: {v1}').format(v0=(type(e).__name__), v1=(e)))

    def _preview_wallpaper(self, mask):
        if mask:
            self._wallpaper_mask_custom = True
        else:
            self._wallpaper_blur_custom = True
        self.wallpaper_preview.emit(self.appearance.property("maskValue"), self.appearance.property("blurValue"))
        self._queue_visual_autosave()

    def _on_theme_combo_changed(self):
        from launcher_app.ui.ui_tokens import set_theme_mode
        set_theme_mode(self.appearance.property("themeKey"))
        self.refresh_wallpaper_defaults()
        self._queue_visual_autosave()

    def refresh_wallpaper_defaults(self):
        from launcher_app.ui.ui_background import blur_strength, mask_strength
        if not self._wallpaper_mask_custom:
            self.appearance.setProperty("maskValue", round(mask_strength({}) * 100))
        if not self._wallpaper_blur_custom:
            self.appearance.setProperty("blurValue", blur_strength({}))

    def _reset_wallpaper_defaults(self):
        self._wallpaper_mask_custom = False
        self._wallpaper_blur_custom = False
        self.refresh_wallpaper_defaults()
        self._queue_visual_autosave()

    def _queue_visual_autosave(self, *_):
        self._visual_dirty = True
        if self.appearance.property("dragging"):
            self._visual_save_timer.stop()
        else:
            self._visual_save_timer.start()

    def _save_preserving_accounts(self):
        """其他设置页的旧快照不能覆盖登录卡片刚切换的账户。"""
        account_keys = {"username", "offline_accounts", "login_method",
                        "ms_credentials", "microsoft_accounts"}
        def change(live):
            live.update({key: value for key, value in self.settings.items()
                         if key not in account_keys})
            self.settings = live
        update_settings(change)

    def _save_visual_settings(self):
        """只保存可即时回退的外观项，不触发实例重扫或 AI 重载。"""
        self._collect_visual_settings()
        self._save_preserving_accounts()
        try:
            from launcher_app.ui.ui_anim import set_animations_enabled
            set_animations_enabled(self.settings["ui_animations_enabled"])
        except Exception:
            pass
        self._visual_dirty = False
        self._notify_visual_saved()

    def _collect_visual_settings(self):
        root = self.appearance
        self.settings.update(ui_theme=root.property("themeKey"), ui_wallpaper_source=root.property("sourceKey"),
                             ui_wallpaper_preset=root.property("presetKey"), ui_wallpaper_user_path=self._wallpaper_user_path,
                             ui_wallpaper_mask=root.property("maskValue") if self._wallpaper_mask_custom else None,
                             ui_wallpaper_blur=root.property("blurValue") if self._wallpaper_blur_custom else None,
                             ui_animations_enabled=root.property("animations"))

    def _notify_visual_saved(self):
        if hasattr(self, "_autosave_hint"):
            self._autosave_hint.setText(t("外观已自动保存 ✓"))
        self.visual_changed.emit()

    def _pick_wallpaper_image(self):
        """选本地图片 → 复制进 AMCL/cache/wallpapers/(遵循文件放置约定),记录相对路径。"""
        from launcher_app.ui.file_picker import pick_file
        path = pick_file(
            self._dialog_parent(), t('选择壁纸图片'), "", t('图片 (*.png *.jpg *.jpeg *.bmp *.webp)'))
        if not path:
            return
        self._import_wallpaper_image(path)

    def _import_wallpaper_image(self, path):
        import os
        import shutil
        from PySide6.QtGui import QImageReader
        from paths import cache_dir
        # Validate contents, not just the extension; reject corrupt/non-image files.
        reader = QImageReader(path)
        size = reader.size()
        if not size.isValid() or size.width() * size.height() > 40_000_000:
            task_warning(self._dialog_parent(), t('选择壁纸'), t('图片无法读取或太大，请选择不超过 4000 万像素的图片。'))
            return
        if reader.read().isNull():
            task_warning(self._dialog_parent(), t('选择壁纸'), t('这张图片没能打开，换一张试试？'))
            return
        try:
            wall_dir = cache_dir("wallpapers")
            ext = os.path.splitext(path)[1].lower() or ".png"
            name = f"user_{uuid.uuid4().hex}{ext}"
            shutil.copy2(path, os.path.join(wall_dir, name))
            self._wallpaper_user_path = os.path.join("wallpapers", name)
            self.appearance.setProperty("userPath", os.path.basename(path))
            self.appearance.setProperty("sourceKey", "user")
            self._queue_visual_autosave()
        except Exception as e:
            task_warning(self._dialog_parent(), t('选择壁纸'), t('复制图片失败:{v0}: {v1}').format(v0=(type(e).__name__), v1=(e)))

    def _gen_mcp_files(self):
        """生成 MCP 连接/客户端配置文件,写到启动器创建的 AMCL 文件夹。"""
        import json as _json, os as _os, paths as _paths
        cfg = {
            "name": "amcl",
            "transport": "http",
            "http_url": self._mcp_url,
            "stdio": {"command": self._mcp_pyexe, "args": [self._mcp_main_py, "--mcp"]},
            "command": f'"{self._mcp_pyexe}" "{self._mcp_main_py}" --mcp-http 8766',
            "note": "客户端选 http → 用 http_url;选 本地命令/stdio → 用 stdio 的 command+args;"
                    "或在本机该命令行启动。",
        }
        d = _paths.CONFIG_DIR
        _os.makedirs(d, exist_ok=True)
        cfg_path = _os.path.join(d, "mcp_config.json")
        with open(cfg_path, "w", encoding="utf-8") as f:
            _json.dump(cfg, f, ensure_ascii=False, indent=2)
        cmd_path = _os.path.join(d, "mcp_http.cmd")
        with open(cmd_path, "w", encoding="utf-8") as f:
            f.write('@echo off\r\nchcp 65001 >nul\r\necho AMCL MCP HTTP: '
                    + self._mcp_url + '\r\necho 客户端选 http 填上面地址, Ctrl+C 停止。\r\n'
                    + f'"{self._mcp_pyexe}" "{self._mcp_main_py}" --mcp-http 8766\r\npause\r\n')
        if hasattr(self, "_mcp_status"):
            self._mcp_status.setText(t('已生成 {v0} 与 {v1}(在 AMCL 文件夹)').format(v0=(cfg_path), v1=(cmd_path)))

    # ---- 配色(自定义主题) ----
    def _refresh_color_btn_text(self):
        from launcher_app.ui.ui_style import get_custom_colors
        self.appearance.setProperty("custom", get_custom_colors())

    def _update_readability(self):
        from launcher_app.ui.ui_style import get_custom_colors
        warnings = check_readability(get_custom_colors())
        self.appearance.setProperty("warning", bool(warnings))
        self.appearance.setProperty("readability", "\n".join(warnings) if warnings else t("配色可读性良好（文字、强调色与背景对比适中）。"))

    def _apply_cb_preset(self, name):
        from launcher_app.ui.ui_style import apply_color_blind_preset
        if not name:
            return
        cols = apply_color_blind_preset(name)
        if not cols:
            return
        from launcher_app.ui.ui_style import set_custom_colors
        set_custom_colors(cols)
        self.settings["ui_custom_colors"] = cols
        self._save_preserving_accounts()
        self._notify_visual_saved()
        self._refresh_color_btn_text()
        self._retheme()
        self._update_readability()

    def _pick_color(self, slot: str, label: str):
        from launcher_app.ui.ui_style import get_custom_colors
        cur = get_custom_colors()
        start = cur.get(slot) or accent_color()
        self.appearance.chooseColor(slot, f"选择{label}", start)

    def _color_picked(self, slot: str, value: str):
        from PySide6.QtGui import QColor
        from launcher_app.ui.ui_style import get_custom_colors, set_custom_colors
        c = QColor(value)
        if not c.isValid():
            return
        cur = get_custom_colors()
        cols = dict(cur); cols[slot] = c.name()
        set_custom_colors(cols)
        self.settings["ui_custom_colors"] = cols
        self._save_preserving_accounts()
        self._notify_visual_saved()
        self._refresh_color_btn_text()
        self._retheme()
        self._update_readability()

    def _reset_colors(self):
        from launcher_app.ui.ui_style import clear_custom_colors
        clear_custom_colors()
        self.settings["ui_custom_colors"] = {}
        self._save_preserving_accounts()
        self._notify_visual_saved()
        self._refresh_color_btn_text()
        self._retheme()
        self._update_readability()

    def _retheme(self):
        """自定义配色改了 → 实时重刷整应用上色(之前要重启才生效)。
        也清空主题化图标缓存,让图标颜色跟随新配色。"""
        try:
            from launcher_app.ui.ui_style import refresh_theme
            refresh_theme()
        except Exception:
            pass
        try:
            from launcher_app.ui.theme_icon import recolor_icons
            recolor_icons()
        except Exception:
            pass

    def _open_update(self):
        p = self._dialog_parent().window()
        if p is not None and hasattr(p, "open_update_dialog"):
            p.open_update_dialog()

    def _open_guide(self):
        p = self._dialog_parent().window()
        if p is not None and hasattr(p, "open_guide_demo"):
            p.open_guide_demo()

    def _open_changelog(self):
        """更新日志对话框(从首页标签页搬来;首次打开时才拉取)。"""
        from launcher_app.ui.changelog_dialog import ChangelogDialog
        ChangelogDialog(self._dialog_parent()).exec()

    # ================= 系统 =================
    def _build_system(self) -> QWidget:
        labels = {
            "maintenance": "启动器维护", "intro": "更新、教程和缓存都放在这里；不会影响你的游戏存档或已安装的 Mod。",
            "notifications": "任务提示集中到状态球", "notificationHint": "关闭可恢复传统提示窗口；文件选择、授权、EULA 和 AI 交互保留专用界面。",
            "update": "CHECK_FOR_UPDATES", "changelog": "更新日志", "guide": "REPLAY_GUIDED_TUTORIAL",
            "reset": "恢复所有“不再提示”", "restored": "已恢复全部提示",
            "resetHint": "恢复杀毒接续说明、内存建议、备份提醒及插件推荐提示；不会启用插件或更改杀毒设置。",
            "cache": "缓存管理", "cacheHint": "清除后不会删 Mod、实例或存档；下次打开资源详情时会重新下载图片或翻译。",
            "icons": "清除 Mod 图片缓存", "desc": "清除描述翻译缓存",
        }
        self.system_page = self._create_page("SystemSettings.qml", {
            "labels": {key: t(value) for key, value in labels.items()},
            "notifications": bool(self.settings.get("ui_task_notifications", True)),
        })
        self.system_page.setProperty("ai_pin_sensitive", True)
        root = self.system_page.rootObject()

        def restore_notices():
            from launcher_app.ui.optional_notices import reset_optional_notices
            restored = reset_optional_notices()
            keys = ('dismissed_notices', 'ignore_memory_launch_advice', 'backup_remind_on_exit',
                    'plugin_prompt_declined', 'plugin_prompt_seen')
            for key in keys:
                self.settings[key] = restored[key]
            self.backup_page.rootObject().setProperty("remind", True)
            owner = self._dialog_parent().window()
            if isinstance(getattr(owner, 'settings', None), dict):
                owner.settings.update({key: restored[key] for key in keys})
            root.setProperty("restored", True)

        actions = {"update": self._open_update, "changelog": self._open_changelog, "guide": self._open_guide,
                   "reset": restore_notices, "icons": lambda: self._clear_cache("icons"),
                   "desc": lambda: self._clear_cache("desc")}
        root.action.connect(lambda name: actions[name]())
        root.edited.connect(self._queue_settings_save)
        root.editFinished.connect(self.flush_autosave)
        return self.system_page

    # ================= 软件信息 =================
    def _build_software_info(self) -> QWidget:
        from settings.software_info import software_info_properties
        self.software_info_page = self._create_page("SoftwareInfo.qml", software_info_properties())
        return self.software_info_page

    def _build_java(self) -> QWidget:
        self.java_page = self._create_page("JavaSettings.qml", {"labels": {
            "title": t("Java 运行时管理"),
            "help": t("启动器会按 Minecraft 版本自动选择 Java。这里可以准备 Java 8/17/21/25，或登记整合包要求的特殊 Java；单个实例仍可在「实例详情 → 启动设置」中覆盖。"),
            "prepare": t("准备 Java…"), "add": t("添加已有 Java…"), "scan": t("重新扫描"),
            "folder": t("打开运行时目录"),
        }})
        root = self.java_page.rootObject()
        root.prepare.connect(self._install_java)
        root.scan.connect(self._refresh_java_list)
        root.browse.connect(self._add_existing_java)
        root.openFolder.connect(self._open_java_runtime_dir)
        self._refresh_java_list()
        return self.java_page

    def _java_status(self, text):
        self.java_page.rootObject().setProperty("statusText", text)

    def _set_java_busy(self, busy):
        self.java_page.rootObject().setProperty("busy", busy)

    def _run_java_task(self, work, on_success, initial_status: str):
        if self._java_task is not None and self._java_task.is_running:
            self._java_status(t("已有 Java 任务正在进行…"))
            return
        self._java_status(initial_status)
        self._set_java_busy(True)
        task = BackgroundTask(work, self._dialog_parent())
        self._java_task = task
        task.status.connect(self._java_status)
        task.progress.connect(
            lambda done, total: self._java_status(
                t('处理中… {v0}%').format(v0=(int(done * 100 / total) if total else 0))))
        task.succeeded.connect(on_success)
        task.failed.connect(lambda error: self._java_status(t('Java 操作失败：{v0}').format(v0=(error))))
        task.finished.connect(lambda: self._set_java_busy(False))
        task.start()

    def _refresh_java_list(self):
        preferred = dict(self.settings.get("java_paths") or {})
        self._run_java_task(
            lambda _task: __import__('launcher_app.runtime.java_manager', fromlist=['*']).list_java_installations(
                paths.RUNTIME_DIR, preferred.values()),
            self._show_java_installations,
            "正在后台扫描 Java，不会阻塞设置页…",
        )

    def _show_java_installations(self, installations):
        root = self.java_page.rootObject()
        rows = installations or []
        root.setProperty("installations", rows)
        root.setProperty("selected", -1)
        self._java_status(t('找到 {v0} 个 Java，启动时会按游戏版本自动选择。').format(v0=len(rows))
                          if rows else t('没有找到 Java；可让启动器准备 Java 8/17/21/25。'))

    def _add_existing_java(self):
        from launcher_app.ui.file_picker import pick_file
        path = pick_file(
            self._dialog_parent(), t('添加已有 Java'), "", t('Java (java.exe javaw.exe);;所有文件 (*)'))
        if not path:
            return
        self._run_java_task(
            lambda _task: (path, __import__('launcher_app.runtime.java_manager', fromlist=['*']).java_major(path)),
            lambda result: self._remember_java(*result),
            "正在识别 Java 版本…",
        )

    def _install_java(self, major: int):
        def work(task):
            from launcher_app.runtime.java_manager import ensure_java
            return ensure_java(
                paths.RUNTIME_DIR, major, max_major=major, prefer_managed=True,
                status_callback=task.report_status,
                progress_callback=task.report_progress,
            )
        self._run_java_task(
            work,
            lambda path, m=major: self._remember_java(path, m),
            f"正在准备 Java {major}…",
        )

    def _remember_java(self, path: str, major: int):
        if not path or int(major or 0) <= 0:
            self._java_status(t("无法读取这个 Java 的版本，请确认选择的是 java.exe。"))
            return
        preferred = dict(self.settings.get("java_paths") or {})
        preferred[str(int(major))] = path
        self.settings["java_paths"] = preferred
        self._save_preserving_accounts()
        self.runtime_changed.emit()
        self._java_status(t('Java {v0} 已准备好。').format(v0=(major)))
        QTimer.singleShot(0, self._refresh_java_list)

    def _selected_java(self):
        root = self.java_page.rootObject()
        index = root.property("selected")
        rows = root.property("installations")
        return rows[index] if 0 <= index < len(rows) else None

    def _prefer_selected_java(self):
        info = self._selected_java()
        if not info:
            self._java_status(t("请先选中一个 Java。"))
            return
        self._remember_java(info["path"], info["major"])

    def _forget_selected_java(self):
        info = self._selected_java()
        if not info:
            self._java_status(t("请先选中一个 Java。"))
            return
        preferred = dict(self.settings.get("java_paths") or {})
        if preferred.get(str(info["major"])) == info["path"]:
            preferred.pop(str(info["major"]), None)
            self.settings["java_paths"] = preferred
            self._save_preserving_accounts()
            self.runtime_changed.emit()
        self._refresh_java_list()

    def _open_java_runtime_dir(self):
        import os
        os.makedirs(paths.RUNTIME_DIR, exist_ok=True)
        open_path(paths.RUNTIME_DIR)

    def _reopen_tutorial(self):
        p = self._dialog_parent().window()
        if p is not None and hasattr(p, "open_tutorial"):
            p.open_tutorial()

    # ================= AI 助手 =================
    def _build_security(self):
        """安全页：整合包杀毒检查 + 浏览器助手外部连接。"""
        from launcher_app.ui.security_settings import (SecuritySettingsController,
                                                       security_settings_properties)
        page = self._create_page("SecuritySettings.qml", security_settings_properties(self.settings))
        self.security_page = page
        self.security_form = SecuritySettingsController(self.settings, page.rootObject(), self)
        self.security_form.changed.connect(self._queue_settings_save)
        page.rootObject().edited.connect(self._queue_settings_save)
        page.rootObject().editFinished.connect(self.flush_autosave)
        self.browser_page = page
        return self.security_form

    def _build_models(self) -> QWidget:
        """模型管理独立页(DSH 风格卡片):服务商/API 密钥/模型目录 + 内置模型卡片。"""
        from launcher_app.ai.model_cards import ModelCardsController, model_sources_properties
        root = self._create_page("ModelSources.qml",
                                 model_sources_properties(self.settings)).rootObject()
        self.model_cards = ModelCardsController(self.settings, root, self)
        return self.model_cards

    def _build_ai(self) -> QWidget:
        from launcher_app.ai.preferences_form import AISettingsController, preference_properties

        def current_model_settings():
            current = dict(self.settings)
            if hasattr(self, 'model_cards'):
                current.update(self.model_cards.values())
            return current

        root = self._create_page("AIPreferences.qml",
                                 preference_properties(self.settings, current_model_settings())).rootObject()
        self.ai_form = AISettingsController(self.settings, root, self._dialog_parent(),
                                            model_settings=current_model_settings)
        self.ai_form.changed.connect(self._queue_settings_save)
        return self.ai_form

    def _is_model_downloaded(self) -> bool:
        try:
            import launcher_app.ai.model_registry as model_registry
            return model_registry.is_downloaded("qwen3.5-0.8b-xlam-q4km")
        except Exception:
            return False

    def _init_model_dl_button(self):
        if not hasattr(self, "model_dl_btn"):
            return   # 旧下载按钮已移除(下载入口改为内置模型卡片),此方法保留兼容但不再有控件
        ready = self._is_model_downloaded()
        if ready:
            self.model_dl_btn.setText(t("READY"))
            self.model_dl_btn.setEnabled(False)
            self.model_dl_status.setText(t("LOCAL_MODEL_DOWNLOADED_READY"))
        else:
            self.model_dl_btn.setText(t("DOWNLOAD_LOCAL_MODEL"))
            self.model_dl_btn.setEnabled(True)
            self.model_dl_status.setText(t("NOT_DOWNLOADED_500MB_CLICK_TO_START"))

    def _start_model_download(self):
        if not hasattr(self, "model_dl_btn"):
            return
        if self._model_downloading:
            return
        if self._is_model_downloaded():
            self._init_model_dl_button()
            return
        self._model_downloading = True
        self.model_dl_btn.setEnabled(False)
        self.model_dl_btn.setText(t("DOWNLOADING_0"))
        self.model_dl_status.setText(t("DOWNLOADING_LOCAL_MODEL_MIRROR_FIRST"))
        host = self._dialog_parent().window()
        if host is not None and hasattr(host, "model_download_progress"):
            host.model_download_progress("正在下载本地模型(约500MB,镜像优先)…", 0, 1)

        def worker():
            ok, msg = True, "✅ 本地模型下载完成,之后可用内置本地模型。"
            try:
                import launcher_app.ai.model_registry as model_registry
                model_registry.download("qwen3.5-0.8b-xlam-q4km",
                                        progress_callback=lambda d, total: self._dl_progress.emit(d, total))
            except Exception as e:
                ok = False
                msg = f"❌ 本地模型下载失败:{type(e).__name__}: {str(e)[:200]}"
            self._dl_finished.emit(ok, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _on_model_dl_progress(self, done, total):
        if not hasattr(self, "model_dl_btn"):
            return
        pct = int(done * 100 / total) if total else 0
        self.model_dl_btn.setText(t(f"下载中 {pct}%…", f"Downloading {pct}%…"))
        host = self._dialog_parent().window()
        if host is not None and hasattr(host, "model_download_progress"):
            host.model_download_progress("", done, total)

    def _on_model_dl_finished(self, ok, msg):
        if not hasattr(self, "model_dl_btn"):
            return
        self._model_downloading = False
        self.model_dl_status.setText(msg)
        host = self._dialog_parent().window()
        if host is not None and hasattr(host, "model_download_done"):
            host.model_download_done(ok, msg)
        if ok:
            self.model_dl_btn.setText(t("READY"))
            self.model_dl_btn.setEnabled(False)
        else:
            self.model_dl_btn.setText(t("DOWNLOAD_LOCAL_MODEL"))
            self.model_dl_btn.setEnabled(True)

    # ================= 镜像源 =================
    def _build_mirror(self) -> QWidget:
        labels = {"title": "下载来源与镜像策略", "region": "地区推荐:", "strategy": "下载策略:", "source": "镜像站:",
                  "regionHint": "地区推荐只填写下方策略和镜像站；欧洲、美洲、非洲与中东优先使用官方 CDN。",
                  "custom": "自定义镜像", "help": "与 BMCLAPI 同构：填 base 地址，自动映射 libraries / assets / version 等路径。",
                  "name": "名称,如 我的镜像", "url": "base 地址,如 https://mirror.example.com", "add": "添加", "remove": "删除选中"}
        regions = [{"key": "", "label": t("选择地区推荐…")}]
        for key, (name, strategy, source) in MIRROR_REGION_PRESETS.items():
            regions.append({"key": key, "label": t(name), "strategy": strategy, "source": source})
        strategies = [{"key": key, "label": t(item["name"]), "hint": t(item["desc"])}
                      for key, item in MIRROR_STRATEGIES.items()]
        sources = self._mirror_choices()
        strategy = self.settings.get("mirror_strategy", "smart_official")
        source = self.settings.get("mirror_source", "bmclapi")
        self.mirror_page = self._create_page("MirrorSettings.qml", {
            "labels": {key: t(text) for key, text in labels.items()}, "regions": regions,
            "strategies": strategies, "sources": sources, "customRows": self._custom_mirrors,
            "strategy": strategy if strategy in MIRROR_STRATEGIES else strategies[0]["key"],
            "sourceKey": source if any(row["key"] == source for row in sources) else "bmclapi",
        })
        root = self.mirror_page.rootObject()
        root.addMirror.connect(self._add_custom_mirror)
        root.removeMirror.connect(self._remove_custom_mirror)
        root.edited.connect(self._queue_settings_save)
        return self.mirror_page

    def _build_plugins(self) -> QWidget:
        from launcher_app.extensions import plugin_manager as pm
        labels = {"hint": "插件 = 启动器的可选功能模块。\n核心组件(启动/实例/下载/设置/AI)不在插件列表里,保证稳定。",
                  "restart": "RESTART_TO_APPLY", "restartHint": "插件启停/新增后需重启启动器才生效。",
                  "thirdParty": "允许 AI 制作 / 第三方插件（可执行本机 Python 代码，未经沙箱隔离）", "allow": "允许第三方插件",
                  "warning": "第三方插件可以读写本机文件、访问网络及运行程序。\n此开关不代表插件已审核或已隔离。\n\n请输入以下文字确认：\n",
                  "settings": "插件设置", "empty": "还没有插件。把 .py 插件放进启动器的 plugins/ 目录即可;或让 AI 按模板生成一个(见「插件模板」)。",
                  "ok": "确定", "cancel": "取消"}
        self._plugin_phrase = "我已清楚ai制作/第三方插件的风险"
        groups = {"Mod 管理": [], "功能": []}
        metas = pm.discover_plugins_meta()
        self._plugin_states = {}
        self._plugin_headers = {}
        for identity, _ in pm.discover_plugins():
            meta = metas.get(identity, {})
            name = meta.get("name") or identity
            self._plugin_states[identity] = self._plugin_enabled(identity, meta)
            version = meta.get("api_version", 0)
            warning = "" if version == pm.PLUGIN_API_VERSION else t("需要更新：此插件声明 API {v0}，当前启动器需要 API {v1}。").format(v0=version or t("未声明"), v1=pm.PLUGIN_API_VERSION)
            groups[pm.plugin_category(identity)].append({
                "id": identity, "name": name, "description": meta.get("description") or "", "warning": warning,
                "accessibleName": t("启用插件 {v0}").format(v0=name), "tip": self._describe_plugin(identity, None),
                "settings": bool(meta.get("has_settings")),
            })
        self.plugin_page = self._create_page("PluginsSettings.qml", {
            "groups": [{"label": t(label), "plugins": entries} for label, entries in groups.items()],
            "labels": {key: t(value) for key, value in labels.items()} | {"phrase": self._plugin_phrase},
            "enabledPlugins": self._plugin_states, "thirdParty": bool(self.settings.get("third_party_plugins_enabled")),
        })
        root = self.plugin_page.rootObject()
        root.thirdPartyRequested.connect(self._toggle_third_party_plugins)
        root.toggledPlugin.connect(self._toggle_plugin)
        root.settingsRequested.connect(self._goto_plugin_setting)
        root.restartRequested.connect(self._restart_launcher)
        return self.plugin_page

    def _plugin_enabled(self, identity, meta):
        return identity not in (self.settings.get("plugins_disabled") or []) and (
            meta.get("default_enabled", True) or identity in (self.settings.get("plugins_enabled") or []))

    def _toggle_third_party_plugins(self, checked, phrase):
        if checked and phrase.strip() != self._plugin_phrase:
            return
        self.settings["third_party_plugins_enabled"] = bool(checked)
        update_settings(lambda live: live.update(third_party_plugins_enabled=bool(checked)))
        self.plugin_page.rootObject().setProperty("thirdParty", bool(checked))
        self._autosave_hint.setText(t("第三方插件设置已保存，重启启动器后生效"))

    def _plugin_page_with_toggle(self, pid, build_fn):
        from launcher_app.extensions import plugin_manager as pm
        from launcher_app.extensions.qml_page import QmlPage
        meta = pm.discover_plugins_meta().get(pid, {})
        name = meta.get("name") or pid
        wrapper = self._create_page("PluginPage.qml", {
            "name": name,
            "accessibleName": t("启用插件 {v0}").format(v0=name),
            "enabledPlugin": self._plugin_enabled(pid, meta),
        })
        root = wrapper.rootObject()
        self._plugin_headers[pid] = root
        root.toggle.connect(lambda checked: self._toggle_plugin(pid, checked))
        descriptor = getattr(build_fn, "__self__", None)
        if isinstance(descriptor, QmlPage):
            content = root.mountInline(descriptor.source)
            if content is None:
                raise RuntimeError(f"插件设置页加载失败: {pid}")
            if descriptor.setup:
                descriptor.setup(content)
            if pid == 'mcp_server':
                self._mcp_settings = content
                content.clientsChanged.connect(self._queue_settings_save)
            return wrapper
        built = build_fn()
        from launcher_app.ui.quick_center import ScenePage
        if isinstance(built, ScenePage):
            from PySide6.QtCore import QUrl
            from launcher_app.ui.workspace.quick_theme import QML_DIR, theme
            content = root.mountComponent(
                QUrl.fromLocalFile(str(QML_DIR / built.component)).toString(),
                {"colors": theme(), **(built.properties or {})})
            if content is None:
                raise RuntimeError(f"插件设置页加载失败: {pid}")
            if built.bind:
                built.bind(content, self._dialog_parent())
            return wrapper
        raise TypeError("2.0 插件设置页必须是 QmlPage 或 ScenePage，不再支持 QWidget 页面")

    def _restart_launcher(self):
        """重启启动器(插件新增/启停后生效)。"""
        try:
            self.flush_autosave()
            import os, sys
            if getattr(sys, "frozen", False):   # PyInstaller exe
                import shutil
                exe = sys.executable
                os.spawnv(os.P_NOWAIT, exe, [exe])
            else:
                import subprocess
                project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                subprocess.Popen([sys.executable, os.path.join(project_root, 'main.py')],
                                 cwd=project_root)
            for window in QGuiApplication.topLevelWindows():
                window.close()
        except Exception as e:
            inline_warning(self._dialog_parent(), t('重启'), t('重启失败:{v0}: {v1}').format(v0=(type(e).__name__), v1=(e)))

    def _goto_plugin_setting(self, name: str):
        """跳到某插件的独立设置页(在设置左菜单单开一行,标签为 插件:<显示名>)。
        若插件未启用(默认关,其设置行未加载),提示先启用。"""
        try:
            import launcher_app.extensions.plugin_manager as plugin_manager
            meta = plugin_manager.discover_plugins_meta().get(name, {})
            display = meta.get("name") or name
            if self.shell.switch_by_label(f"插件:{display}"):
                return
            inline_notice(self._dialog_parent(), t('插件设置'),
                                    t('「{v0}」目前未启用(默认关闭)。\n请先把它的开关打开,再点⚙进入设置。').format(v0=(display)))
        except Exception:
            pass

    def _describe_plugin(self, name: str, mod) -> str:
        """给插件页面显示该插件注册了哪些内容。"""
        import launcher_app.extensions.plugin_manager as plugin_manager
        bits = []
        ntools = sum(1 for k in plugin_manager.TOOLS if k.startswith(f"{name}__"))
        if ntools:
            bits.append(f"AI 工具 ×{ntools}")
        nsk = sum(1 for c in plugin_manager.SKILLS if c.id.startswith(f"{name}_"))
        if nsk:
            bits.append(f"技能 ×{nsk}")
        return "注册内容: " + " · ".join(bits) if bits else ""

    def _toggle_plugin(self, name: str, checked: bool):
        """切换插件启禁状态(存 settings,下次启动生效)。checked=True=启用。
        默认关闭的插件启用时记入 plugins_enabled;禁用时从 plugins_disabled 移除。"""
        disabled = set(self.settings.get("plugins_disabled", []) or [])
        enabled_over = set(self.settings.get("plugins_enabled", []) or [])
        if checked:
            disabled.discard(name)
            enabled_over.add(name)     # 默认关/被禁的都显式启用
        else:
            disabled.add(name)
            enabled_over.discard(name)
        self.settings["plugins_disabled"] = sorted(disabled)
        self.settings["plugins_enabled"] = sorted(enabled_over)
        disabled_value, enabled_value = sorted(disabled), sorted(enabled_over)
        def persist(live):
            live['plugins_disabled'] = disabled_value
            live['plugins_enabled'] = enabled_value
        update_settings(persist)
        self._plugin_states[name] = checked
        self.plugin_page.rootObject().setProperty("enabledPlugins", dict(self._plugin_states))
        if name in self._plugin_headers:
            self._plugin_headers[name].setProperty("enabledPlugin", checked)
        self._autosave_hint.setText(t('插件设置已保存，重启启动器后生效'))

    def _mirror_choices(self):
        rows = [{"key": key, "label": t(info["name"]), "hint": t(info["desc"])} for key, info in MIRROR_SOURCES.items()]
        for item in self._custom_mirrors:
            rows.append({"key": "custom:" + item.get("id", ""), "label": t("自定义: {v0}").format(v0=item.get("name", "?")),
                         "hint": t("自定义镜像:{v0} — {v1}").format(v0=item.get("name", ""), v1=item.get("url", ""))})
        return rows

    def _add_custom_mirror(self, name, url):
        name, url = name.strip(), url.strip()
        if not name or not url:
            inline_warning(self._dialog_parent(), t("镜像源"), t("请填写名称和地址"))
            return
        if not url.startswith(("http://", "https://")):
            inline_warning(self._dialog_parent(), t("镜像源"), t("地址必须以 http:// 或 https:// 开头"))
            return
        identity = uuid.uuid4().hex[:8]
        self._custom_mirrors.append({"id": identity, "name": name, "url": url.rstrip("/")})
        root = self.mirror_page.rootObject()
        root.setProperty("sources", self._mirror_choices())
        root.setProperty("customRows", self._custom_mirrors)
        root.setProperty("sourceKey", "custom:" + identity)
        root.clearInputs()
        self._queue_settings_save()

    def _remove_custom_mirror(self, identity):
        self._custom_mirrors = [item for item in self._custom_mirrors if item.get("id") != identity]
        root = self.mirror_page.rootObject()
        if root.property("sourceKey") == "custom:" + identity:
            root.setProperty("sourceKey", "bmclapi")
        root.setProperty("sources", self._mirror_choices())
        root.setProperty("customRows", self._custom_mirrors)
        root.setProperty("selectedId", "")
        self._queue_settings_save()

    # ================= 保存 =================
    def apply(self, automatic=False):
        if hasattr(self, 'ai_form'):
            from launcher_app.browser.public_web import parse_domains
            try:
                parse_domains(self.ai_form.values()['ai_web_allowed_domains'])
            except ValueError as error:
                self._autosave_hint.setText(t('尚未保存网页域名：') + str(error))
                return
        system = self.system_page.rootObject()
        self.settings["ui_task_notifications"] = system.property("notifications")
        try:
            from launcher_app.runtime.jvm_options import parse_jvm
            game = self.game_page.rootObject()
            arguments = game.property("jvmArguments").strip()
            parse_jvm(arguments)
            self.settings["jvm_args"] = arguments
        except ValueError as error:
            if automatic:
                self._autosave_hint.setText(t('尚未保存：') + str(error))
            else:
                inline_warning(self._dialog_parent(), t('JVM 参数'), str(error))
            return
        self.settings["memory_gb"] = 0 if game.property("automatic") else game.property("memory")
        self.settings["version_isolation"] = game.property("isolated")
        backup = self.backup_page.rootObject()
        self.settings["backup_remind_on_exit"] = backup.property("remind")
        self.settings["backup_auto_on_exit"] = backup.property("automatic")
        self.settings["game_dir"] = game.property("directory").strip()
        self.settings["language"] = self.language_page.rootObject().property("languageKey")
        self.settings["sync_minecraft_language"] = self.language_page.rootObject().property("syncEnabled")
        self.settings["ui_mode"] = self.appearance.property("modeKey")
        if hasattr(self, "ai_form"):
            self.settings.update(self.ai_form.values())
        if hasattr(self, "security_form"):
            self.settings.update(self.security_form.values())
        if self._models_dirty:
            self.settings.update(self.model_cards.values())
        self.settings["mirror_strategy"] = self.mirror_page.rootObject().property("strategy")
        self.settings["mirror_source"] = self.mirror_page.rootObject().property("sourceKey")
        self.settings["custom_mirrors"] = self._custom_mirrors
        self._collect_visual_settings()
        mcp_page = getattr(self, "_mcp_settings", None)
        if mcp_page is not None:
            self.settings["mcp_clients"] = _parse_mcp_entries(mcp_page.property("clients"))
        if hasattr(self, "browser_page"):
            browser = self.browser_page.rootObject()
            allowed, token = browser.property("allowed"), browser.property("token").strip()
            changed = (self.settings.get("browser_agent_enabled", False) != allowed or
                       self.settings.get("browser_extension_token", "") != token)
            self.settings.update(browser_agent_enabled=allowed, browser_extension_token=token)
            if changed:
                from launcher_app.browser.browser_agent import close
                close()
        self._save_preserving_accounts()
        self._models_dirty = False
        paths.set_game_dir(self.settings["game_dir"])
        try:
            import launcher_app.core.i18n as i18n
            i18n.set_language(self.settings["language"])
        except Exception:
            pass
        self.applied.emit()
        self._autosave_hint.setText(t('设置已自动保存；插件启停需重启后生效'))


def _bind_settings_center(controller, root, host, surface, settings, initial_tab):
    """Bind a settings controller to an existing SettingsCenter.qml root."""
    controller.host = host
    controller.surface = surface if surface is not None else host
    controller._root = root
    controller.settings = dict(settings)
    controller._custom_mirrors = [dict(c) for c in controller.settings.get("custom_mirrors", []) or []]
    controller._model_downloading = False
    controller._java_task = None
    controller._models_dirty = False
    controller._visual_dirty = False
    controller._visual_save_timer = QTimer(controller)
    controller._visual_save_timer.setSingleShot(True)
    controller._visual_save_timer.setInterval(220)
    controller._visual_save_timer.timeout.connect(controller._save_visual_settings)
    controller._dl_progress.connect(controller._on_model_dl_progress)
    controller._dl_finished.connect(controller._on_model_dl_finished)

    controller.shell = SettingsShell(root, controller.surface, host=host)
    controller._autosave_hint = HintProxy(root)
    controller._settings_save_timer = QTimer(controller)
    controller._settings_save_timer.setSingleShot(True)
    controller._settings_save_timer.setInterval(650)
    controller._settings_save_timer.timeout.connect(lambda: controller.apply(automatic=True))

    controller.shell.add_section(t("GAME"), controller._build_game)
    controller.shell.add_section(t("备份"), controller._build_backup)
    controller.shell.add_section("Java", controller._build_java, lazy=True)
    controller.shell.add_section(t("语言"), controller._build_language)
    controller.shell.add_section(t("个性化"), controller._build_ui)
    controller.shell.add_section(t("SYSTEM"), controller._build_system)
    controller.shell.add_section(t("安全"), controller._build_security)
    controller.shell.add_section(t("模型"), controller._build_models)
    controller.shell.add_section(t("软件信息"), controller._build_software_info, lazy=True)
    if controller._should_show_ai_settings():
        controller.shell.add_section(t("AI_ASSISTANT"), controller._build_ai)
    controller.shell.add_section(t("MIRROR"), controller._build_mirror)
    controller.shell.add_section(t("PLUGINS"), controller._build_plugins)
    from launcher_app.features.registry import settings_pages
    for feature_id, feature_name, builder in settings_pages():
        if feature_id == "browser_assistant":
            # 已并入“安全”页（SecuritySettings.qml）。
            continue
        elif feature_id == "mcp_server":
            page = controller._create_page("McpServerPage.qml", {})
            root_page = page.rootObject()
            setup = getattr(builder, "setup", None)
            if setup is not None:
                setup(root_page)
            controller._mcp_settings = root_page
            controller.shell.add_section(t(feature_name), lambda p=page: p)
        else:
            continue
    # 插件注册的独立设置页:在左菜单【各单开一行】(按插件名)。
    # 只在插件【启用】时才加(关闭/默认关未启用的插件不占菜单);可用齿轮从插件页进入,或启用后出现。
    controller._plugin_settings_rows = []
    try:
        import launcher_app.extensions.plugin_manager as plugin_manager
        disabled = set(controller.settings.get("plugins_disabled", []) or [])
        enabled_override = set(controller.settings.get("plugins_enabled", []) or [])
        pm_meta = plugin_manager.discover_plugins_meta()
        for pid in sorted(pm_meta.keys()):
            if not pm_meta[pid].get("has_settings"):
                continue
            default_on = pm_meta[pid].get("default_enabled", True)
            is_on = (pid not in disabled) and (default_on or pid in enabled_override)
            if not is_on:
                continue   # 未启用 → 不显示设置行
            build_fn = plugin_manager.plugin_settings_page(pid)
            if build_fn:
                controller.shell.add_section(t(f"插件:{pm_meta[pid].get('name') or pid}"),
                                       lambda p=pid, b=build_fn: controller._plugin_page_with_toggle(p, b))
                controller._plugin_settings_rows.append(pid)
    except Exception:
        pass
    if not initial_tab or not controller.shell.switch_by_label(initial_tab):
        controller.shell.switch_to(0)

    language = controller.language_page.rootObject()
    language.languageKeyChanged.connect(controller._queue_settings_save)
    language.syncEnabledChanged.connect(controller._queue_settings_save)
    if hasattr(controller, 'model_cards'):
        controller.model_cards.changed.connect(controller._models_edited)


class SettingsCenterScene(SettingsCenterController, QObject):
    applied = Signal()
    visual_changed = Signal()
    wallpaper_preview = Signal(int, int)
    runtime_changed = Signal()
    _dl_progress = Signal(int, int)
    _dl_finished = Signal(bool, str)

    def __init__(self, host, root, surface=None, settings=None, initial_tab=None):
        super().__init__(host)
        _bind_settings_center(self, root, host, surface if surface is not None else host,
                              dict(settings or {}), initial_tab)


def __getattr__(name):
    # Legacy QQuickWidget wrapper; production uses SettingsCenterScene in the shared shell.
    if name != "SettingsCenter":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class SettingsCenter(SettingsCenterController, QuickSurface):
        applied = Signal()   # 保存后发出,主窗口据此刷新(set_ui_mode / ai_dock 等)
        visual_changed = Signal()  # 轻量外观设置已自动保存，只刷新外观，不重扫实例
        wallpaper_preview = Signal(int, int)  # mask percent, blur radius
        runtime_changed = Signal()  # Java 等运行时设置已保存，只同步内存配置
        _dl_progress = Signal(int, int)
        _dl_finished = Signal(bool, str)

        def __init__(self, settings: dict, parent=None, initial_tab: str | None = None):
            super().__init__("SettingsCenter.qml", {
                "entries": [], "active": -1,
                "hint": t("设置自动保存；插件启停需重启后生效"),
            }, parent)
            _bind_settings_center(self, self.rootObject(), self, self, settings, initial_tab)

    globals()["SettingsCenter"] = SettingsCenter
    return SettingsCenter
