# -*- coding: utf-8 -*-
"""
「下载新资源」综合入口:像逛商场一样挑资源。

- 左侧可折叠菜单栏:首页 / 实例 / Mod / 光影包 / 数据包 / 资源包
- 右侧分类面板:
  - 首页:分类大卡片入口 + 最新版本提示(最新版 mod 生态一般很不好)
  - 实例:下载新实例向导(版本树 → 加载器 → 光影/优化)
  - Mod / 光影包 / 数据包 / 资源包:同一套"资源浏览器"
    (搜索 + 目标实例 + 筛选 + 结果列表 + 详情面板,信息丰富)

设计要点:
- 目标实例在 ResourceCenter 层全局共享:在一个分类页选了实例,其他分类页一并生效。
- 搜索 / 项目详情 / 版本列表全部走后台线程(异步),不卡 UI。
- 「游戏版本 / 加载器 / 版本」三个组合框由项目数据填充,版本真正驱动下载。
"""
from __future__ import annotations
from launcher_app.ui.ui_anim import reveal_content, set_expanded
from launcher_app.ui.ui_notifications import task_notice, task_warning, inline_notice, inline_warning, action_question
from launcher_app.ui.task_center import task_question
import os
import time
import urllib.parse
import collections

from PySide6.QtQuick import QQuickPaintedItem
from PySide6.QtCore import QObject, QPoint, QPointF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication

from launcher_app.core.i18n import t
from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.ui.quick_center import PageHandle, QuickCenterShell
from launcher_app.ui.workspace.quick_theme import QML_DIR, theme
from launcher_app.ui.ui_style import (card_btn_style, hint_style, list_style,
                      muted_color, panel_style, popup_panel_style, text_color, set_style,
                      accent_color, warning_color, current_color, resource_control_style)


# 资源分类(左侧菜单 + Modrinth project_type + 安装目录子文件夹)
# 每个资源分类首批先加载前 20 个，弱网下更快出首屏；翻页同批大小保证游标一致。
RESOURCE_SEARCH_LIMIT = 20

RESOURCE_CATEGORIES = [
    ("mod", "🧩 Mod", "mods"),
    ("shader", "🌄 光影包", "shaderpacks"),
    ("datapack", "🗂 数据包", "datapacks"),
    ("resourcepack", "🎨 资源包", "resourcepacks"),
]
FLEXIBLE_VERSION_TYPES = frozenset(('shader', 'datapack', 'resourcepack'))

# 标签(分类)多级菜单结构:按逻辑分组(中文组名→Modrinth 分类)。替代以前"手输标签"。
# - mod/modpack 的 Modrinth 分类全是 header="categories"(扁平)→ 按语义分组;
# - shader/resourcepack 用 Modrinth 的 header 分组(特性/风格/分辨率/性能影响);
# - datapack 在 Modrinth 暂无分类标签 → 空(按钮禁用)。
_CATEGORY_GROUPS = {
    "mod": [
        ("玩法", ["adventure", "cursed", "game-mechanics", "magic", "minigame", "mobs", "worldgen"]),
        ("内容", ["decoration", "economy", "equipment", "food", "storage", "transportation"]),
        ("功能", ["library", "management", "social", "technology", "utility"]),
        ("性能", ["optimization"]),
    ],
    "modpack": [
        ("玩法", ["adventure", "combat", "magic", "quests", "multiplayer"]),
        ("内容", ["kitchen-sink", "challenging"]),
        ("性能", ["optimization", "lightweight"]),
    ],
    "shader": [
        ("特性", ["atmosphere", "bloom", "colored-lighting", "foliage", "path-tracing",
                  "pbr", "reflections", "shadows"]),
        ("风格", ["cartoon", "cursed", "fantasy", "realistic", "semi-realistic", "vanilla-like"]),
        ("性能影响", ["high", "low", "medium", "potato", "screenshot"]),
    ],
    "resourcepack": [
        ("分辨率", ["128x", "16x", "256x", "32x", "48x", "512x+", "64x", "8x-"]),
        ("特性", ["audio", "blocks", "core-shaders", "entities", "environment", "equipment",
                  "fonts", "gui", "items", "locale", "models"]),
        ("风格", ["combat", "cursed", "decoration", "modded", "realistic", "simplistic",
                  "themed", "tweaks", "utility", "vanilla-like"]),
    ],
    "datapack": [],   # 数据包暂无分类标签
}


def _tag_groups(project_type: str) -> list:
    """项目类型 → [(中文组名, [Modrinth 分类...]), ...];空 = 该类型无分类。"""
    return _CATEGORY_GROUPS.get(project_type, [])

def _resource_decision(parent, title, prompt, options=()):
    from launcher_app.ui.workspace.quick_dialog import QuickDialog
    dialog = QuickDialog(parent, "ResourceDecision.qml", title, (420, 190), {
        "options": list(options), "labels": dict(prompt=prompt, ok=t("确定"), cancel=t("取消"))})
    try:
        dialog.exec()
        return dialog.content.property("result")
    finally:
        dialog.deleteLater()


class _PopupWallpaper(QQuickPaintedItem):
    def paint(self, painter):
        if not self.image.isNull():
            painter.drawImage(-self.x_offset, -self.y_offset, self.image)
            painter.fillRect(self.boundingRect(), self.tint)


class ResourcePopupScene(QObject):
    """QML Popup adapter for the shared resource browser."""

    closed = Signal()

    def __init__(self, page_root, surface):
        super().__init__(surface)
        self.surface = surface
        self.popup = page_root.findChild(QObject, "resourceTargetPopup")
        self.targets = page_root.findChild(QObject, "resourceTargets")
        if self.popup is None or self.targets is None:
            raise RuntimeError("ResourceBrowserPage.qml is missing target popup")
        self.ai_pin_provider = None
        self.popup.closed.connect(self.closed.emit)

    def isVisible(self):
        return bool(self.popup.property("opened") or self.popup.property("visible"))

    def show(self):
        self.popup.open()

    def hide(self):
        self.popup.close()

    def resize(self, width, height):
        self.popup.setProperty("width", width)
        self.popup.setProperty("height", height)

    def move(self, x, y):
        self.popup.setProperty("x", x)
        self.popup.setProperty("y", y)

    def width(self):
        return int(self.popup.property("width") or 0)

    def height(self):
        return int(self.popup.property("height") or 0)

    def raise_(self):
        pass

    def setMinimumWidth(self, width):
        pass

    def setMaximumWidth(self, width):
        pass

    def set_shared_view(self, *args, **kwargs):
        pass

    def mapFromGlobal(self, pos):
        local = self.surface.mapFromGlobal(pos)
        point = self.targets.mapFromScene(QPointF(local.x(), local.y()))
        return QPoint(round(point.x()), round(point.y()))



class ResourceBrowserController:
    """Shared state and business logic for ResourceBrowser; mixed into the QWidget view."""

    def __init__(self, project_type: str, label: str, sub_dir: str,
                 on_download, get_instance_loader, is_modpack: bool = False, owner=None):
        self._owner = owner if owner is not None else self
        self.project_type = project_type
        self.label = label
        self.sub_dir = sub_dir            # mods / shaderpacks / ...
        self.on_download = on_download    # (slug, version, inst, custom_dir) -> 结果
        self.get_instance_loader = get_instance_loader
        self.is_modpack = is_modpack      # 整合包:下载 .mrpack 并导入成"新实例",不装进已有实例
        self.on_modpack_download = None   # 整合包下载回调(hit, version) -> 由外层注入

        # 目标实例:镜像全局共享的(inst, custom_dir);真正的单一来源在 ResourceCenter
        self.selected_inst = None
        self.custom_dir = None
        self._target_getter = lambda: (None, None)
        self._target_setter = lambda inst, dir_: None

        # 后台任务(网络请求不卡 UI)，带缓存与同请求合并
        self._async_cache = {}
        self._async_tasks = set()
        self._async_inflight = {}  # cache_key -> 等待同一结果的回调，避免连续点击重复请求

        # 是否已加载过「默认浏览」(打开页即显示列表);已加载则不重复拉取
        self._search_pending = False
        self._auto_loaded = False
        # 分页(滚动到底加载更多)
        self._offset = 0            # 已加载结果数(游标)
        self._no_more = False       # 是否已没有更多
        self._more_loading = False  # 是否正在加载更多(防重入)
        self._search_params = None  # (source, query, order, tags, game_version, loader)
        self._search_generation = 0 # 丢弃更早搜索晚到的结果
        self._selection_generation = 0  # 丢弃更早资源详情/版本晚到的结果
        self._version_generation = 0    # 同一资源切换筛选时也只接受最后一次版本请求
        self._loaded_versions = None     # 文件全集；更换目标实例时只调整优先顺序
        # 只加载当前可见行，最多四张并行；CF 图标仍不缓存。
        self._icon_loaded = {}          # row -> 已启动请求或无图
        self._icon_queue = collections.deque()   # 待拉图标的 (list_item, slug, url)
        self._icon_active = 0
        self._icon_concurrency = 4
        self._icon_generation = 0
        self._icon_visibility_timer = QTimer(self._owner)
        self._icon_visibility_timer.setSingleShot(True)
        self._icon_visibility_timer.timeout.connect(self._enqueue_visible_icons)
        self._icon_visibility_timer.start(120)   # 列表填充/滚动后稍等,等布局稳定再算可见行
        self._icon_placeholder = self._make_placeholder_icon(44)   # 列表项左侧固定占位(图到前先占住)

    @staticmethod
    def _make_placeholder_icon(size: int = 44):
        """预置的占位图标(淡灰圆角方块):列表项左侧固定占位,文本从它右侧开始。"""
        try:
            from PySide6.QtGui import QColor, QPainter, QPixmap, QIcon
            pix = QPixmap(size, size)
            pix.fill(Qt.GlobalColor.transparent)
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setBrush(QColor("#2b2f3a")); p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(1, 1, size - 2, size - 2, 8, 8)
            p.end()
            return QIcon(pix)
        except Exception:
            return QIcon()

    def _dialog_parent(self):
        return self if getattr(self, "isWidgetType", lambda: False)() else self._owner

    def _build_tag_menu(self):
        groups = _tag_groups(self.project_type)
        supported = self._source() != 'curseforge'
        self.constraints.setProperty('tagsAvailable', bool(groups) and supported)
        caption = (t('已选 {v0} 项').format(v0=len(self._selected_tags)) if self._selected_tags else t('全部'))
        if not supported:
            caption = t('不支持', 'Unavailable')
        elif not groups:
            caption = t('NO_TAGS')
        self.constraints.setProperty('tagCaption', caption)
        self.constraints.setProperty('selectedTags', sorted(self._selected_tags))

    def _initial_icon(self, h):
        """列表项初始图标:整合包无封面时逐级回退(加载器图标 → 草方块 → 占位)。"""
        if self.is_modpack and not h.get("icon_url"):
            return self._modpack_fallback_icon(h)
        return self._icon_placeholder

    def _modpack_fallback_icon(self, h):
        """整合包封面回退:有加载器 → 加载器图标;否则草方块;再否则占位。
        TODO:加载器图标暂为通用齿轮;待补 Fabric/Forge/NeoForge 官方 logo(需下载源+许可确认)。"""
        if h.get("loaders"):
            from launcher_app.ui.theme_icon import theme_icon
            ic = theme_icon("loader", 44)
            if not ic.isNull():
                return ic
        g = self._grass_block_icon()
        return g if not g.isNull() else self._icon_placeholder

    @staticmethod
    def _grass_block_icon(size: int = 44):
        """草方块图标(icons/grass_block.png),失败返回空 QIcon。"""
        import os
        from PySide6.QtGui import QIcon, QPixmap
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "icons", "grass_block.png")
        try:
            if os.path.isfile(p):
                pm = QPixmap(p)
                if not pm.isNull():
                    return QIcon(pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                                           Qt.TransformationMode.SmoothTransformation))
        except Exception:
            pass
        return QIcon()

    def _on_tag_toggled(self, tag, checked):
        if checked:
            self._selected_tags.add(tag)
        else:
            self._selected_tags.discard(tag)
        self._build_tag_menu()
        self.do_search()

    def _clear_tags(self):
        if self._selected_tags:
            self._selected_tags.clear()
            self._build_tag_menu()   # 重建,取消所有勾选 + 清空项禁用
            self.do_search()

    def _clear_search_filters(self):
        """清除本页的搜索条件，并只发起一次刷新。"""
        self.search_form.setProperty("query", "")
        self._selected_tags.clear()
        self._build_tag_menu()
        self.constraints.setProperty('versionIndex', 0)
        self.constraints.setProperty('loaderIndex', 0)
        self.do_search()

    # ---- 目标实例(全局共享) ----
    def _set_target_hooks(self, getter, setter):
        self._target_getter = getter
        self._target_setter = setter

    def populate_game_versions(self, manifest: dict):
        """填充实际游戏版本，不推断推荐版本。"""
        previous = self._current_gv()
        self.game_versions = ['', *(v['id'] for v in manifest.get('versions', []) if v.get('type') == 'release')]
        if previous and previous == (self.selected_inst or {}).get('base') and previous not in self.game_versions:
            self.game_versions.append(previous)
        self._show_game_versions(previous)

    def _show_game_versions(self, selected):
        self.constraints.setProperty('versions', [t('任意', 'Any'), *self.game_versions[1:]])
        self.constraints.setProperty('versionIndex', self.game_versions.index(selected) if selected in self.game_versions else 0)

    def set_instances(self, instances: list):
        """刷新实例卡片(可选的安装目标),并反映当前全局目标。"""
        self.instances = list(instances)
        self.targets.setProperty('instances', [dict(id=i['id'], label=i['label']) for i in self.instances])
        self.cards_scroll.resize(self.cards_scroll.width(), min(300, 75 + 46 * len(self.instances)))
        self._sync_target_ui()

    def _choose_target(self, index):
        if index == -1:
            self._select_none()
        elif 0 <= index < len(self.instances):
            self._select_inst(self.instances[index])

    def _pin_target(self, pos):
        point = self.cards_scroll.mapFromGlobal(pos)
        index = self.targets.hitIndex(point.x(), point.y())
        if 0 <= index < len(self.instances):
            return self._instance_pin_snapshot(self.instances[index])

    @staticmethod
    def _instance_pin_snapshot(inst):
        import paths
        directory = os.path.join(paths.GAME_DIR, "versions", inst["id"])
        return {"id": directory, "kind": "instance", "instance": inst["id"],
                "name": inst.get("name") or inst["id"], "directory": directory,
                "minecraft": inst.get("base") or inst["id"],
                "loader": inst.get("loader") or "vanilla"}

    def _apply_inst_cards(self, inst_id):
        """把卡片勾选状态对齐到某个实例(inst_id 为 None 时勾"无")。"""
        self.targets.setProperty('selectedId', inst_id or '')

    def _sync_target_ui(self):
        """把全局目标反映到本浏览器的文案/勾选状态。不触发 setter,避免递归。"""
        inst, dir_ = self._target_getter()
        previous_target = getattr(self, '_filter_target', None)
        target = (inst.get('id'), inst.get('base'), inst.get('loader')) if inst else None
        self._filter_target = target
        self.selected_inst = inst
        self.custom_dir = dir_
        filters_changed = previous_target != target and self.project_type == 'mod'
        if filters_changed:
            version = (inst or {}).get('base') or ''
            if version not in self.game_versions:
                self.game_versions.append(version)
            self._show_game_versions(version)
            loader = str((inst or {}).get('loader') or '').lower()
            self.constraints.setProperty('loaderIndex', self.loader_values.index(loader) if loader in self.loader_values else 0)
        self.targets.setProperty('folder', f"{t('INSTALL_TO')}: {dir_}" if dir_ and not inst else '')
        if inst is not None:
            self.target_button.setProperty('text', t('▸ 目标实例: {v0}').format(v0=(inst['id'])))
            self._apply_inst_cards(inst["id"])
        elif dir_:
            self.target_button.setProperty('text', t('▸ 目标实例: 自定义目录'))
            self._apply_inst_cards(None)
        else:
            self.target_button.setProperty('text', t('▸ 目标实例: 未选择'))
            self._apply_inst_cards(None)
        if (self.project_type in ('datapack', 'resourcepack')
                and getattr(self, '_current', None) and self._loaded_versions is not None):
            self._fill_versions(self._loaded_versions, preserve_selection=True)
        self._refresh_compatibility_report()
        self._refresh_download_warning()
        if filters_changed:
            if self._loaded_versions is not None:
                self._fill_versions(self._loaded_versions)
            if self._search_params is not None:
                self.do_search()

    def _select_inst(self, inst):
        """选中某实例:更新本地卡片+筛选,并广播到全局(其他分类页一并生效)。"""
        self._apply_inst_cards(inst["id"])
        # 选中后收起悬浮层,标题箭头复位
        self._close_inst_popup()
        self._target_setter(inst, None)
        self._refresh_download_warning()

    def _select_none(self):
        """选择“无”实例时立即打开文件夹选择器，设置自定义安装目录。"""
        self._close_inst_popup()
        import paths
        start_dir = self.custom_dir or paths.GAME_DIR
        self.pick_custom_dir(start_dir)

    def _close_inst_popup(self):
        """收起目标实例悬浮层并复位标题箭头。"""
        self.inst_popup.hide()
        self._cards_last_closed = time.time()
        self.target_button.setProperty('text',
            "▸ " + self.target_button.property('text')[2:])

    def _on_popup_closed_autoclose(self):
        """浮窗被点外面/其他途径关闭时,记录时刻(供按钮防重开守卫),并复位箭头。"""
        if self.inst_popup.isVisible():
            return
        self._cards_last_closed = time.time()
        if self.target_button.property('text').startswith("▾"):
            self.target_button.setProperty('text',
                "▸ " + self.target_button.property('text')[2:])

    def pick_custom_dir(self, game_dir: str):
        """用户用文件管理器选安装位置(装到其他启动器的目录)。"""
        from launcher_app.ui.file_picker import pick_folder
        d = pick_folder(self.window(), t("PICK_FOLDER"), game_dir)
        if d:
            self._target_setter(None, d)

    # ---- 异步基础设施 ----
    def _async(self, cache_key, fetch, on_done, cache: bool = True):
        """后台线程跑网络请求 fetch(),完成后回主线程调 on_done(结果)。
        cache=True 时按 cache_key 缓存,第二次直接同步回调;False 则总是重新请求。"""
        if cache and cache_key in self._async_cache:
            on_done(self._async_cache[cache_key])
            return
        if cache and cache_key in self._async_inflight:
            self._async_inflight[cache_key].append(on_done)
            return
        if cache:
            self._async_inflight[cache_key] = [on_done]

        task = BackgroundTask(lambda _task: fetch(), self._owner)
        self._async_tasks.add(task)

        def apply_result(result):
            if cache:
                self._async_cache[cache_key] = result
                callbacks = self._async_inflight.pop(cache_key, [])
            else:
                callbacks = [on_done]
            for callback in callbacks:
                try:
                    callback(result)
                except Exception:
                    pass

        task.succeeded.connect(apply_result)
        task.failed.connect(lambda _error: apply_result(None))
        task.finished.connect(lambda: self._async_tasks.discard(task))
        task.start()

    # ---- 搜索 ----
    def _current_gv(self):
        """返回当前全局游戏版本值;「无(全部版本)」或空 → None(不按版本过滤)。"""
        i = self.constraints.property('versionIndex')
        return self.game_versions[i] or None if 0 <= i < len(self.game_versions) else None

    def _current_loader(self):
        i = self.constraints.property('loaderIndex')
        return self.loader_values[i] if 0 <= i < len(self.loader_values) else None

    def _source(self):
        return self.sources[self.order_form.property('sourceIndex')][0]

    def _on_source_changed(self):
        # 分类标签是 Modrinth 专有字段，切换来源时不要留下看似仍有效的标签筛选。
        if self._source() == "curseforge":
            self._selected_tags.clear()
        self._build_tag_menu()
        if self.search_form.property("query").strip() or self._auto_loaded or self._search_pending:
            self.do_search()

    def do_search(self, *, limit=RESOURCE_SEARCH_LIMIT, on_settled=None):
        self._search_generation += 1
        generation = self._search_generation
        query = self.search_form.property("query").strip()
        # 允许空关键词:打开资源页即「默认浏览」(空 query → 按 sort_combo 排序,默认 downloads)。
        # 顶部条件筛选资源项目；具体文件在右侧详情中选择。
        order = self.orders[self.order_form.property('sortIndex')][0]
        tags = ",".join(sorted(self._selected_tags))
        self._last_query = query
        self._offset = 0
        self._no_more = False
        source = self._source()
        gv, loader = self._current_gv(), self._current_loader()
        loader = loader if self.project_type in ('mod', 'modpack') else None
        self._search_params = (source, query, order, tags, gv, loader)
        self._search_pending = True
        selected = self.result_list.currentItem()
        self._search_previous_hit = selected.data(Qt.ItemDataRole.UserRole) if selected else None
        self._search_scroll = self.result_list.form.property('offset')
        context = ' / '.join(str(v) for v in (gv, loader) if v) or '全部版本'
        name = (self.selected_inst or {}).get('id')
        self.search_state.setProperty("caption", t('正在更新{v0} · {v1}… 原列表暂供参考').format(v0=(f"「{name}」的兼容资源" if name else "资源列表"), v1=(context)))
        self.search_state.setProperty("busy", True)
        self.search_state.setProperty("retryVisible", False)
        page = getattr(self, 'page', None)
        if page is not None:
            page.setProperty("listBusy", True)
            page.setProperty("loadFailed", False)
        self.result_list.setEnabled(False)
        self._more_loading = False
        self._selection_generation += 1
        self._version_generation += 1
        self._current = None
        self._set_files([], [])
        self.dl_btn.setEnabled(False)
        self._refresh_download_warning()
        self._source_offsets = {}
        self._source_exhausted = {}

        def fetch():
            from launcher_app.resources.resource_catalog import search_page
            return search_page(source, self.project_type, query, order, tags, game_version=gv, loader=loader, limit=limit)

        def done(result):
            if on_settled is not None:
                try:
                    on_settled()
                except Exception:
                    pass
            if generation != self._search_generation:
                return
            self._search_pending = False
            self.search_state.setProperty("busy", False)
            self.result_list.setEnabled(True)
            if page is not None:
                page.setProperty("listBusy", False)
            if result is None or (not result.get('hits') and result.get('errors')):
                if self.result_list.count() > 0:
                    if page is not None:
                        page.setProperty("loadFailed", False)
                    self.search_state.setProperty("caption", t('更新失败，保留原列表供参考。请重试，或调整筛选条件。'))
                else:
                    # 首次加载失败、没有可保留的旧列表：显示醒目的失败说明与重试卡片，
                    # 而不是留下一块空白且被禁用的列表。
                    if page is not None:
                        page.setProperty("loadFailed", True)
                    self.search_state.setProperty("caption", t('更新失败：社区源连接超时或网络不稳定，请点击重试。'))
                self.search_state.setProperty("retryVisible", True)
                self._no_more = True
                self._auto_loaded = False
                return
            if page is not None:
                page.setProperty("loadFailed", False)
            self._apply_search_page(result)
            count = len(result['hits'])
            self.search_state.setProperty("caption",
                t('已更新 · {v0} · {v1} 项资源').format(v0=(context), v1=(count)) +
                (t('（部分来源暂不可用）') if result.get('errors') else '') if count else
                t('没有匹配 {v0} 的资源，可调整筛选或切换实例').format(v0=(context)))
            previous = self._search_previous_hit or {}
            restored = False
            for row in range(self.result_list.count()):
                item = self.result_list.item(row)
                hit = item.data(Qt.ItemDataRole.UserRole) or {}
                if previous and (hit.get('source'), hit.get('slug')) == (previous.get('source'), previous.get('slug')):
                    self.result_list.setCurrentRow(row)
                    self.result_list.form.restore(self._search_scroll)
                    restored = True
                    break
            if not restored:
                self._on_selected(None, None)

        self._async(("search", source, query, self.project_type, order, tags, gv, loader),
                    fetch, done, cache=False)

    def _apply_search_page(self, result, append=False):
        if result is None:
            self._fill_results(None, append=append)
            return
        self._source_offsets = result['offsets']
        self._source_exhausted = result['exhausted']
        self._fill_results(result['hits'], append=append)
        self._no_more = result['no_more']
        for source, error in result['errors'].items():
            label = 'CurseForge' if source == 'curseforge' else 'Modrinth'
            self.result_list.append(f'{label}：{error}')

    def maybe_auto_load(self):
        """打开/切到本资源页时,若搜索框为空,自动触发一次「默认浏览」。
        已加载过默认浏览(或正在显示)则不再重复拉取;不覆盖用户已输入的关键词。"""
        if self.search_form.property("query").strip():
            return
        if self._search_pending or getattr(self, "_auto_loaded", False):
            return
        self.do_search()

    def _on_sort_changed(self):
        """排序变化对当前关键词和筛选条件立即生效。"""
        self.do_search()

    def _on_search_filter_changed(self, *_args):
        if self._search_params is not None:
            self.do_search()

    def _refresh_versions_global(self):
        """游戏版本/加载器变化只刷新当前资源的文件版本列表。"""
        if self.project_type in FLEXIBLE_VERSION_TYPES:
            return
        if getattr(self, "_current", None):
            self._refresh_versions()

    def _fill_results(self, hits, append=False):
        if not append:
            self._icon_generation += 1
            self.result_list.clear()
            # 清掉旧的行索引懒加载状态:新列表行索引从 0 重新开始,不清会误跳过新前几行
            # (旧索引 0..8 已标"加载过" → 新前几行不拉图,只拉下方 9+ 的行 → 观感"只加载下面")
            self._icon_loaded = {}
            self._icon_queue = collections.deque()
        if hits is None:
            if not append:
                self._auto_loaded = False
                self.result_list.append(t("SEARCH_FAILED_CHECK_NETWORK"))
            self._more_loading = False
            return
        for h in hits:
            author = h.get("author", "")
            dl = f"⬇{h.get('downloads', 0):,}" if h.get("downloads") else ""
            meta = "  ".join(x for x in (author, dl) if x)
            text = f"{h['title']}\n{h.get('description', '')[:60]}" + (f"\n{meta}" if meta else "")
            self.result_list.append(text, h, self._initial_icon(h))
        if not hits and not append and not self.result_list.count():
            self.result_list.append(t("NO_RESULTS"))
        # 记录默认浏览是否已加载(空关键词的结果),供 maybe_auto_load 判断是否重复拉取
        if not append:
            self._auto_loaded = (getattr(self, "_last_query", "") == "")
        # 分页游标 + 是否还有更多(不足一页 = 到底了)
        self._offset += len(hits)
        self._no_more = len(hits) < 30
        self._more_loading = False
        # 只给当前可见的条目按顺序懒加载图标(用户没看到的先不拉不存)
        self._icon_visibility_timer.start(80)

    def _pin_resource(self, pos):
        item = self.result_list.itemAt(self.result_list.mapFromGlobal(pos))
        hit = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if not isinstance(hit, dict):
            return None
        source = hit.get("source") or "modrinth"
        project_id = hit.get("curseforge_id") if source == "curseforge" else hit.get("project_id") or hit.get("slug")
        if project_id is None:
            return None
        return {"id": f"resource:{source}:{project_id}", "kind": "resource",
                "name": hit.get("title") or hit.get("slug") or str(project_id),
                "source": source, "project_id": str(project_id),
                "resource_type": self.project_type, "description": hit.get("description") or "",
                "url": hit.get("website_url") or (f"https://modrinth.com/project/{project_id}" if source == "modrinth" else ""),
                "target_instance": (self.selected_inst or {}).get("id") or "未选择",
                "version_selection": ("未固定具体版本；文件标签供参考，可选择其他版本"
                                      if self.project_type in FLEXIBLE_VERSION_TYPES else
                                      "未固定具体版本，下载前需确认与目标实例兼容")}

    def _maybe_load_more(self, value: int = 0):
        """滚动到底附近 → 加载下一页(分页)。"""
        if getattr(self, '_search_pending', False) or not self.result_list.isEnabled():
            return
        if getattr(self, "_more_loading", False) or getattr(self, "_no_more", False):
            return
        if getattr(self, "_search_params", None) is None:
            return
        maximum = self.result_list.form.property('maxOffset')
        if maximum <= 0 or self.result_list.form.property('offset') < maximum - 40:
            return
        self._load_more()

    def _load_more(self):
        """加载下一页结果并追加到列表。"""
        self._more_loading = True
        source, query, order, tags, gv, loader = self._search_params
        generation = self._search_generation
        expected_params = self._search_params
        offset = self._offset

        offsets = dict(self._source_offsets)
        exhausted = dict(self._source_exhausted)

        def fetch():
            from launcher_app.resources.resource_catalog import search_page
            return search_page(source, self.project_type, query, order, tags, offsets, exhausted, game_version=gv, loader=loader, limit=RESOURCE_SEARCH_LIMIT)

        def on_done(result):
            if generation != self._search_generation or self._search_params != expected_params:
                return
            self._apply_search_page(result, append=True)

        self._async(("more", source, query, self.project_type, order, tags, gv, loader, offset),
                    fetch, on_done, cache=False)

    # ---- 详情面板 ----
    def _mcmod_url(self, display_name: str) -> str:
        """构造在 MC百科(mcmod.cn)按名搜索该 Mod 的链接;用 quote 编码中文/特殊字符。
        mcmod 用自己的 class id,与 Modrinth slug 非 1:1,故用「按名搜索」最稳。"""
        return "https://search.mcmod.cn/s?key=" + urllib.parse.quote(display_name)

    def _resource_links(self, hit, name):
        from html import escape
        source = hit.get('source', 'modrinth')
        query = urllib.parse.quote(name)
        kind = self.project_type
        routes = {'mod': 'mods', 'modpack': 'modpacks', 'shader': 'shaders',
                  'datapack': 'datapacks', 'resourcepack': 'resourcepacks'}
        classes = {'mod': 'mc-mods', 'modpack': 'modpacks', 'shader': 'shaders',
                   'datapack': 'data-packs', 'resourcepack': 'texture-packs'}
        if source == 'curseforge':
            cf_url = hit.get('website_url') or f'https://www.curseforge.com/projects/{hit["curseforge_id"]}'
            mr_url = hit.get('modrinth_url') or f'https://modrinth.com/{routes.get(kind, "mods")}?q={query}'
            mr_label = 'Modrinth' if hit.get('modrinth_url') else 'Modrinth 搜索'
            cf_label = 'CurseForge'
        else:
            project = urllib.parse.quote(str(hit.get('project_id') or hit.get('slug')), safe='')
            mr_url = f'https://modrinth.com/project/{project}'
            cf_url = hit.get('curseforge_url') or f'https://www.curseforge.com/minecraft/search?class={classes.get(kind, "mc-mods")}&search={query}'
            mr_label = 'Modrinth'
            cf_label = 'CurseForge' if hit.get('curseforge_url') else 'CurseForge 搜索'
        links = [('MC百科', self._mcmod_url(name)), (mr_label, mr_url), (cf_label, cf_url)]
        return ' · '.join(f'<a style="color: {accent_color()}; text-decoration: underline;" '
                         f'href="{escape(url, quote=True)}">{escape(label)}</a>' for label, url in links)

    def _open_mcmod_link(self, url: str):
        """点击链接 → 系统浏览器打开 mcmod 搜索页。仅用户主动打开,无爬取/缓存/入库。"""
        QDesktopServices.openUrl(QUrl(url))

    def _on_selected(self, current, _prev):
        self._selection_generation += 1
        if current is None:
            self._current = None
            self.desc.reset(t("SELECT_A_PROJECT_ON_THE_LEFT"))
            self.dl_btn.setEnabled(False)
            self._refresh_download_warning()
            self.download_section.hide()
            return
        h = current.data(Qt.ItemDataRole.UserRole)
        if not h:
            self.download_section.hide()
            return
        self._current = h
        self.download_section.show()
        self.desc.setProperty('compatVisible', False)
        self.desc.setProperty('expanded', False)
        self.desc.reset("")
        self.desc.setProperty("loaded", True)
        for w in (self.ver_combo, self.dl_btn, self.fav_btn):
            w.setVisible(True)
        # 收藏保存定位信息，详情和文件列表仍由平台实时提供。
        self.fav_btn.setEnabled(True)
        self.desc.setProperty("title", h["title"])
        # 「在 MC百科查看」链接:用显示名(优先已替换的中文名)按名搜索,中文最准;
        # 标题为空 → 退回 slug/描述(纯英文标题即 Modrinth 原名,也直接可用)。
        name = (h.get("title") or "").strip()
        if not name:
            name = (h.get("slug") or "").strip()
        if not name:
            name = (h.get("description") or "").strip()[:80]
        self.desc.setProperty("links", self._resource_links(h, name))
        meta = []
        if h.get("author"):
            meta.append(f"作者:{h['author']}")
        if h.get("downloads"):
            meta.append(f"⬇{h['downloads']:,}")
        meta.append("来源: CurseForge" if h.get("source") == "curseforge" else "来源: Modrinth")
        if h.get("categories"):
            meta.append("·".join(h["categories"][:6]))
        self.desc.setProperty("meta", "  ".join(meta))
        self.desc.setProperty("compatRange", t('正在读取兼容范围…'))
        self.desc.setProperty("rangeTip", "")
        self.desc.setProperty('original', h.get("description", ""))
        self.desc.setProperty('note', "")
        self.desc.setProperty('note', '')
        self._update_fav_btn()
        # 直接加载当前项目的文件版本；无需额外请求项目详情。
        self._loaded_versions = None
        self._set_files([], [])
        self.dl_btn.setEnabled(False)
        self._refresh_versions()
        self._load_compatibility_range(h, self._selection_generation)
        # 后台线程翻译 Mod 描述(不卡 UI);若关闭开关则保持原文
        self._start_desc_translation(h)

    def _load_compatibility_range(self, hit: dict, generation: int):
        """Summarize all declared file versions, independent of download filters."""
        source = hit.get('source', 'modrinth')
        slug = hit.get('slug')

        def fetch():
            if source == 'curseforge':
                import launcher_app.resources.curseforge as curseforge
                return curseforge.list_mod_file_compatibility(hit['curseforge_id'])
            import launcher_app.resources.modrinth as modrinth
            return modrinth.list_mod_versions(slug, None, None, detailed=True)

        def done(result):
            current = getattr(self, '_current', None) or {}
            if generation != self._selection_generation or current.get('slug') != slug:
                return
            if result is None:
                self.desc.setProperty("compatRange", t('兼容范围暂时无法读取'))
                return
            if source == 'curseforge':
                records = result.get('versions') or []
                partial = bool(result.get('partial'))
            else:
                records, partial = result, False
            summary, full = format_compatibility(records, partial=partial, source=source)
            self.desc.setProperty("compatRange", summary)
            self.desc.setProperty("rangeTip", full)

        key = ('ver', source, slug, None, None) if source != 'curseforge' else ('compat-range', slug)
        self._async(key, fetch, done, cache=source != 'curseforge')

    def _favorite_folder(self):
        import launcher_app.core.favorites as favs
        provider = getattr(self, 'favorite_folder', None)
        return (provider() if provider else None) or favs.DEFAULT_FOLDER

    def _fav_current(self):
        """收藏当前资源本体到默认收藏夹，不绑定任何指定版本。"""
        import launcher_app.core.favorites as favs
        folder = self._favorite_folder()
        h = getattr(self, "_current", None)
        if not h or not h.get("slug"):
            return
        slug = h["slug"]
        name = h.get("title") or slug
        d = favs.load()
        was_saved = favs.is_favorited(d, folder, slug)
        if was_saved:
            favs.remove(d, folder, slug)
        else:
            favs.add_reference(d, folder, h, self.project_type)
        favs.save(d)
        self._update_fav_btn()
        self.fav_btn.setToolTip(f"已取消收藏 {name}" if was_saved else f"已收藏 {name} → {folder}")
        self.favorite_changed.emit()

    def _fav_selected_version(self):
        """收藏当前下拉框选择的指定版本；它归属在同一个泛用收藏下。"""
        import launcher_app.core.favorites as favs
        folder = self._favorite_folder()
        h = getattr(self, "_current", None)
        if not h or not h.get("slug"):
            return
        version = (self.file_choice.property('currentText') or "").strip()
        if not version:
            self.fav_btn.setToolTip("请先在详情中选择一个具体文件版本")
            return
        slug = h["slug"]
        name = h.get("title") or slug
        data = favs.load()
        favs.add_reference(data, folder, h, self.project_type)
        added = favs.add_version(data, folder, slug, name, version)
        favs.save(data)
        self._update_fav_btn()
        self.fav_btn.setToolTip("已收藏指定版本" if added else "该指定版本已经收藏")
        self.favorite_changed.emit()

    def _update_fav_btn(self):
        if not hasattr(self, "fav_btn"):
            return
        import launcher_app.core.favorites as favs
        folder = self._favorite_folder()
        h = getattr(self, "_current", None)
        slug = h.get("slug", "") if h else ""
        data = favs.load()
        if slug and favs.is_favorited(data, folder, slug):
            self.favorite_button.setProperty('text', "★")
            self.favorite_button.setProperty('hint', t('取消收藏'))
        else:
            self.favorite_button.setProperty('text', "☆")
            self.favorite_button.setProperty('hint', t('收藏资源'))
        version = (self.file_choice.property('currentText') or "").strip()
        saved_versions = favs.versions(data, folder, slug) if slug else []
        self.favorite_button.setProperty('versionLabel', t('✓ 已收藏该版本') if version and version in saved_versions else t('＋ 收藏当前版本'))

    def _start_desc_translation(self, h, *, manual=False):
        """自动显示缓存；用户点击后才后台生成当前资源的翻译。

        遵守 mod_translate 规则:
        - `ai_mod_translate` 关 → 直接显示原文(无翻译调用);
        - 本身已中文 / 空文本 → 原样;
        - 命中缓存 → 秒回(二次打开不再触发推理);
        - 引擎不可用 → 优雅显示原文 + 失败标注,不报错。
        结果只在当前选中的项目没变时才应用(避免快速切换时旧结果覆盖新选择)。"""
        self._desc_translation_generation = getattr(self, "_desc_translation_generation", 0) + 1
        self.desc.setProperty('original', h.get('description') or '')
        self.desc.setProperty('translation', '')
        generation = self._desc_translation_generation
        self.desc.setProperty('translateVisible', False)
        self.desc.setProperty('translateEnabled', True)
        self.desc.setProperty('translateText', t('生成翻译'))
        desc = (h.get("description") or "").strip()
        requested_slug = h.get("slug", "")
        if not desc:
            self.desc.setProperty('note', '')
            return
        if h.get("source") == "curseforge":
            # CurseForge 条款禁止缓存 API 数据；描述送去翻译会形成外部处理与
            # 本地翻译缓存，因此该来源只展示 API 返回的原文摘要。
            self.desc.setProperty('note', '')
            return
        try:
            import launcher_app.resources.mod_translate as mod_translate
            if not mod_translate.enabled():
                self.desc.setProperty('note', '')
                return
            # 本身已中文 → 无需翻译,也不闪"翻译中"占位
            if mod_translate._has_cjk(desc):
                self.desc.setProperty('note', '')
                return
        except Exception:
            self.desc.setProperty('note', '')
            return

        # 先查描述缓存(按 slug 键,跨版本复用;命中直接显示,不再推理)
        import launcher_app.ui.image_cache as image_cache
        self._desc_translation_cache_key = mod_translate.description_cache_key(requested_slug, desc)
        cached = image_cache.get_cached_desc(self._desc_translation_cache_key)
        if cached:
            cur0 = getattr(self, "_current", None)
            if cur0 and cur0.get("slug") == requested_slug:
                self._show_description_translation(cached)
                self.desc.setProperty('note', t("CACHED_TRANSLATION"))
                self.desc.setProperty('caution', False)
            return

        # 未缓存的描述由用户主动生成，避免浏览资源时自动加载本地模型。
        self.desc.setProperty('translateVisible', True)
        if not manual:
            self.desc.setProperty('note', '')
            return
        self.desc.setProperty('translateEnabled', False)
        self.desc.setProperty('translateText', t('正在生成…'))
        self.desc.setProperty('note', t('正在准备模型并生成翻译，首次加载可能需要一些时间。'))
        self.desc.setProperty('caution', False)

        def fetch():
            try:
                import launcher_app.resources.mod_translate as mod_translate
                return mod_translate.translate_text_safe(desc, slug=requested_slug, field="description")
            except Exception:
                return None

        def on_done(result):
            # 结果只在当前选中的项目仍等于本次请求时应用
            cur = getattr(self, "_current", None)
            if (not cur or cur.get("slug") != requested_slug
                    or generation != self._desc_translation_generation):
                return
            self.desc.setProperty('translateEnabled', True)
            self.desc.setProperty('translateText', t('重试翻译'))
            self._apply_translation(result)
            if isinstance(result, dict) and (result.get("translated") or result.get("source") in ("already_cn", "original")):
                self.desc.setProperty('translateVisible', False)
            if not result:
                self.desc.setProperty('note', t('翻译未完成，可以点击重试。'))

        # cache=False:让 mod_translate 每次重新读 enabled()/缓存,避免把"关闭时"的
        # 结果长期缓存到 _async_cache(否则用户之后打开开关也不生效)。
        self._async(("tr", requested_slug), fetch, on_done, cache=False)

    def _show_description_translation(self, text):
        original = (getattr(self, '_current', None) or {}).get('description') or ''
        self.desc.setProperty('original', original)
        if not text or text.strip() == original.strip():
            return
        self.desc.setProperty('translation', text)

    def _apply_translation(self, result):
        """把翻译结果应用到详情面板:中文 + 机翻标注 / 失败/关闭 → 原文。"""
        if not result or not isinstance(result, dict):
            # 未知异常:保持原文,清掉提示
            self.desc.setProperty('note', '')
            return
        source = result.get("source")
        text = result.get("text") or ""
        cur = getattr(self, "_current", None)
        slug = (cur or {}).get("slug", "") if cur else ""
        # 成功拿到文本(机翻或译文)→ 写回描述缓存(按 slug 键,跨版本复用)
        if result.get("translated") and text and slug:
            try:
                import launcher_app.ui.image_cache as image_cache
                image_cache.set_cached_desc(getattr(self, '_desc_translation_cache_key', slug), text)
            except Exception:
                pass
        if source == "disabled":
            self.desc.setProperty('original', text)
            self.desc.setProperty('note', '')
            return
        if source == "already_cn" or source == "original":
            self.desc.setProperty('original', text)
            self.desc.setProperty('note', '')
            return
        if source == "failed":
            self.desc.setProperty('original', text)
            from launcher_app.resources.mod_translate import translation_error_message
            reason = translation_error_message(result.get("error"))
            self.desc.setProperty('note',
                t("TRANSLATION_FAILED_SHOWING_ORIGINAL") + (t('\n原因：{v0}').format(v0=(reason)) if reason else ""))
            self.desc.setProperty('caution', True)
            return
        if result.get("machine"):
            self._show_description_translation(text)
            note = t("MACHINE_TRANSLATION_SEE_ORIGINAL_FOR_ACCURACY")
            if result.get("confidence") == "low":
                note = t("MACHINE_TRANSLATION_LOW_CONFIDENCE_SEE_ORIGINAL")
            self.desc.setProperty('note', note)
            self.desc.setProperty('caution', True)
            return
        # 兜底:显示原文
        self.desc.setProperty('original', text)
        self.desc.setProperty('note', '')

    # ---- 图标懒加载：可见行优先，限制并发，不积压离屏下载 ----
    def _on_icon_visibility(self, *_):
        """滚动/范围改变/列表变化 → 稍等布局稳定后重新计算可见行入队。"""
        if self._icon_visibility_timer.isActive():
            self._icon_visibility_timer.stop()
        self._icon_visibility_timer.start(120)

    def _visible_rows(self) -> list:
        form = self.result_list.form
        stride = form.property('stride')
        offset = max(0, form.property('offset'))
        first = int(offset // stride)
        import math
        end = math.ceil((offset + form.height()) / stride)
        return range(first, min(end, self.result_list.count()))

    def _enqueue_visible_icons(self):
        """按当前视口重建待处理队列；离屏且未启动的请求直接丢弃。"""
        try:
            self._icon_queue.clear()
            for i in self._visible_rows():
                item = self.result_list.item(i)
                if item is None:
                    continue
                if i in self._icon_loaded:
                    continue
                h = item.data(Qt.ItemDataRole.UserRole) or {}
                slug = h.get("slug", "")
                icon_url = h.get("icon_url", "")
                if not slug or not icon_url:
                    self._icon_loaded[i] = True   # 无图/无url:标"处理过",不再反复看
                    continue
                if any(q[1] == slug for q in self._icon_queue):   # 已在队列(同slug复用)
                    continue
                self._icon_queue.append((item, slug, icon_url))
            self._pump_icon_queue()
        except Exception:
            pass

    def _pump_icon_queue(self):
        """有限并行下载；网络在线程中执行，图片只在 GUI 线程创建。"""
        visible = set(self._visible_rows())
        while self._icon_queue and self._icon_active < self._icon_concurrency:
            item, slug, url = self._icon_queue.popleft()
            row = item.row()
            if row not in visible or row in self._icon_loaded:
                continue
            h = item.data(Qt.ItemDataRole.UserRole) or {}
            self._icon_loaded[row] = True
            self._icon_active += 1
            generation = self._icon_generation

            def worker(hit=h, icon_url=url, icon_slug=slug):
                if hit.get("source") == "curseforge":
                    # 仅加载到当前卡片，不写入图标缓存。
                    import requests
                    response = requests.get(icon_url, timeout=12)
                    return response.content if response.status_code == 200 else None
                import launcher_app.ui.image_cache as image_cache
                return image_cache.load_icon(icon_slug, icon_url, size=48)

            self._async(("__icon__", generation, id(item), slug), worker,
                        lambda data, target=item, gen=generation:
                            self._end_icon((target, data, gen)), cache=False)

    def _end_icon(self, payload):
        """主线程:给条目设图标(成功才设),然后继续拉下一张。"""
        item, data, generation = payload
        self._icon_active -= 1
        if generation != self._icon_generation:
            self._pump_icon_queue()
            return
        icon = None
        if data:
            from PySide6.QtGui import QIcon, QPixmap
            pix = QPixmap()
            if pix.loadFromData(data):
                icon = QIcon(pix.scaled(
                    48, 48, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))
        if icon is not None and item is not None:
            try:
                if item.model() is self.result_list.rows:   # 条目可能已被清空/重建
                    from launcher_app.ui.resource_results import set_cover
                    set_cover(item, icon)
            except Exception:
                pass
        self._pump_icon_queue()

    def _refresh_versions(self):
        if not getattr(self, "_current", None):
            return
        self._version_generation += 1
        version_generation = self._version_generation
        current = dict(self._current)
        slug = current["slug"]
        generation = self._selection_generation
        # Detail filters are built from this resource's actual file declarations.
        gv, loader = None, None
        self._set_files([], [dict(label=t("LOADING"), tip="")])
        self.ver_combo.setEnabled(False)
        self.dl_btn.setEnabled(False)
        self._refresh_download_warning()

        def fetch():
            if current.get("source") == "curseforge":
                import launcher_app.resources.curseforge as curseforge
                return curseforge.list_mod_files(current["curseforge_id"], gv or None,
                                                max_files=500, loader=None)
            import launcher_app.resources.modrinth as modrinth
            # Pack tags are useful guidance, but exact Minecraft and mod-loader
            # filters hide files that may work across several game versions.
            if self.project_type in FLEXIBLE_VERSION_TYPES:
                return modrinth.list_mod_versions(slug, None, None, detailed=True)
            # gv 为空 → 不按版本过滤,列该 mod 全部可用版本
            return modrinth.list_mod_versions(slug, gv or None, loader, detailed=True)

        def done(versions):
            selected = getattr(self, "_current", None) or {}
            if (generation != self._selection_generation
                    or version_generation != self._version_generation
                    or selected.get("slug") != slug):
                return
            self._fill_versions(versions)

        cache_gv = gv
        cache_loader = loader
        self._async(("ver", current.get("source", "modrinth"), slug, cache_gv, cache_loader), fetch,
                    done, cache=current.get("source") != "curseforge")

    def _fill_versions(self, versions, *, preserve_selection=False):
        self._loaded_versions = list(versions or [])
        records = [v for v in self._loaded_versions if isinstance(v, dict)]
        loaders = sorted({str(value).lower() for v in records for value in v.get('loaders', [])})
        mc_versions = {str(value) for v in records for value in v.get('game_versions', [])}
        import re
        def version_key(value):
            return tuple(int(part) for part in re.findall(r'\d+', value)), value
        mc_versions = sorted(mc_versions, key=version_key, reverse=True)
        prior_loader, prior_version = self._file_filter_values() if preserve_selection else (
            self._current_loader(), self._current_gv())
        for values, prior in ((loaders, prior_loader), (mc_versions, prior_version)):
            if self.project_type == 'mod' and prior and prior not in values:
                values.insert(0, prior)
        self.file_loaders = [None, *loaders]
        self.file_versions = [None, *mc_versions]
        all_label = t('全部', 'All')
        names = {'neoforge': 'NeoForge', 'liteloader': 'LiteLoader'}
        form = self.file_filters
        form.setProperty('loaderLabels', [all_label, *(names.get(v, v.title()) for v in loaders)])
        form.setProperty('versionLabels', [all_label, *mc_versions])
        form.setProperty('loaderIndex', self.file_loaders.index(prior_loader) if prior_loader in loaders else 0)
        form.setProperty('versionIndex', self.file_versions.index(prior_version) if prior_version in mc_versions else 0)
        form.setProperty('hasLoaders', any(v.get('loaders') for v in records))
        self._render_versions(preserve_selection=preserve_selection)

    def _file_filter_values(self):
        loader = self.file_filters.property('loaderIndex')
        version = self.file_filters.property('versionIndex')
        return (self.file_loaders[loader] if 0 <= loader < len(self.file_loaders) else None,
                self.file_versions[version] if 0 <= version < len(self.file_versions) else None)

    def _set_files(self, records, choices, index=0):
        self.file_records = records
        self.file_choice.setProperty('choices', choices)
        self.file_choice.setProperty('currentIndex', index if choices else -1)

    def _selected_file(self):
        index = self.file_choice.property('currentIndex')
        return self.file_records[index] if 0 <= index < len(self.file_records) else None

    def _file_selected(self, *_):
        self._update_fav_btn()
        self._refresh_compatibility_report()
        self._refresh_download_warning()

    def _render_versions(self, *, preserve_selection=False):
        """Filter actual file objects by declared loader and compatible MC version."""
        previous = self._selected_file() if preserve_selection else None
        versions = list(self._loaded_versions or [])
        loader, mc_version = self._file_filter_values()
        if loader:
            versions = [v for v in versions if isinstance(v, dict) and
                        loader in [str(value).lower() for value in v.get('loaders', [])]]
        if mc_version:
            versions = [v for v in versions if isinstance(v, dict) and mc_version in v.get('game_versions', [])]
        if not versions:
            self._set_files([], [dict(label=t("没有匹配的文件版本", "No matching file versions"), tip="")])
            self.ver_combo.setEnabled(False)
            self.dl_btn.setEnabled(False)
            self._refresh_download_warning()
            return
        target_gv = ((self.selected_inst or {}).get('base')
                     if self.project_type in ('datapack', 'resourcepack') else None)
        if target_gv:
            # Exact declarations are convenient defaults, but every file stays
            # selectable because packs can work across undeclared game versions.
            versions = sorted(versions, key=lambda v: target_gv in (v.get('game_versions') or [])
                              if isinstance(v, dict) else False, reverse=True)
        choices = []
        for v in versions:
            support = ""
            if isinstance(v, dict):
                label = v.get("label") or v.get("filename") or "?"
                declared = bool(target_gv and target_gv in (v.get('game_versions') or []))
                if declared:
                    label = f"✓ {label} · 标注适配 {target_gv}"
                if v.get("game_versions") or v.get("loaders"):
                    support = " · ".join(filter(None, [
                        ", ".join(v.get("game_versions") or []),
                        ", ".join(v.get("loaders") or [])]))
                    if target_gv and not declared:
                        support += f"\n未标注 {target_gv}，仍可手动下载；请在游戏中确认效果。"
            else:
                label = v
            choices.append(dict(label=label, tip=support))
        selected_index = versions.index(previous) if previous in versions else 0
        self._set_files(versions, choices, selected_index)
        self.ver_combo.setEnabled(True)
        self._update_fav_btn()
        self.dl_btn.setEnabled(True)
        self._refresh_compatibility_report()
        self._refresh_download_warning()

    def _refresh_download_warning(self, *_args):
        """Warn about a manually selected file without preventing its download."""
        if not hasattr(self, 'download_warning'):
            return
        version = self._selected_file()
        inst = getattr(self, 'selected_inst', None)
        if not isinstance(version, dict):
            self.download_warning.hide()
            return
        show_all = (getattr(self, 'show_all_versions_btn', None) is not None and
                    self.show_all_versions_btn.isChecked())
        reasons = []
        game_versions = version.get('game_versions') or []
        loaders = [str(value).lower() for value in version.get('loaders') or []]
        base = (inst or {}).get('base') or (self._current_gv() if self.project_type == 'modpack' else None)
        loader = ((inst or {}).get('loader') or
                  (self._current_loader() if self.project_type == 'modpack' else '') or '').lower()
        if base and game_versions and base not in game_versions:
            reasons.append(f"未标注适配 MC {base}")
        if self.project_type in ('mod', 'modpack') and loader and loader != 'vanilla' and loaders and loader not in loaders:
            reasons.append(f"未标注支持 {loader.title()}")
        if reasons:
            self.download_warning.rootObject().setProperty("caption", t('⚠ 可能不兼容：') + "，".join(reasons) + t('。仍可下载。'))
            self.download_warning.show()
        elif show_all and inst and self.project_type == 'mod' and (not game_versions or not loaders):
            self.download_warning.rootObject().setProperty("caption", t('⚠ 文件兼容标签不完整，可能不兼容；仍可下载。'))
            self.download_warning.show()
        elif show_all and not inst and self.project_type != 'modpack':
            self.download_warning.rootObject().setProperty("caption", t('⚠ 未选择目标实例，无法确认文件兼容性；仍可下载。'))
            self.download_warning.show()
        else:
            self.download_warning.hide()

    def _refresh_compatibility_report(self, *_args):
        """异步生成详情卡上的 Mod 兼容报告，不阻塞浏览或下载。"""
        if self.project_type != "mod" or not getattr(self, "_current", None):
            self.desc.setProperty('compatVisible', False)
            return
        if self._current.get("source") == "curseforge":
            self.desc.setProperty('compatVisible', True)
            self.desc.setProperty('expandable', False)
            self.desc.setProperty('expanded', False)
            self.desc.setProperty('summary',
                t('CurseForge 文件兼容标签仅供参考；可在详情中调整加载器和兼容 MC 条件后选择下载。该来源暂不提供依赖图和自动前置下载。'))
            return
        version = self._selected_file()
        gv = self._current_gv()
        loader = self._current_loader()
        if not version:
            self.desc.setProperty('compatVisible', True)
            self.desc.setProperty('summary', t('选择一个具体 Mod 版本后，显示依赖与兼容报告。'))
            self.desc.setProperty('expanded', False)
            self.desc.setProperty('expandable', False)
            return
        self.desc.setProperty('compatVisible', True)
        self.desc.setProperty('expandable', False)
        self.desc.setProperty('expanded', False)
        self.desc.setProperty('summary', t('正在检查 Minecraft 版本、加载器与依赖…'))
        slug = self._current["slug"]
        target_dir = (os.path.join(self.get_instance_dir(self.selected_inst['id']), 'mods')
                      if self.selected_inst else self.custom_dir)
        version_label = version.get("version_number", "?") if isinstance(version, dict) else version
        version_key = (version.get("id") or version_label) if isinstance(version, dict) else version

        def fetch():
            import launcher_app.resources.modrinth as modrinth
            deps = modrinth.resolve_dependencies(slug, gv or None, loader or None, version)
            installed = modrinth.installed_mod_identifiers(target_dir) if target_dir else set()
            return deps, installed

        def done(result):
            cur = getattr(self, "_current", None)
            active_target = (os.path.join(self.get_instance_dir(self.selected_inst['id']), 'mods')
                             if self.selected_inst else self.custom_dir)
            if (not cur or cur.get("slug") != slug or self._selected_file() != version
                    or active_target != target_dir):
                return
            from launcher_app.resources.modrinth import dependency_is_installed
            deps, installed = result
            deps = deps or {"required": [], "optional": [], "incompatible": []}
            required = [dep for dep in deps.get("required", [])
                        if not dependency_is_installed(dep, installed)]
            present = [dep for dep in deps.get("required", [])
                       if dependency_is_installed(dep, installed)]
            optional = deps.get("optional", [])
            incompatible = deps.get("incompatible", [])
            status = f"已选 Mod {version_label}；下方是该文件声明的依赖。"
            if incompatible:
                status += f"\n不建议同装 {len(incompatible)} 个已声明冲突项。"
            elif required:
                status += f"\n将自动加入 {len(required)} 个必需前置到同一下载任务。"
            elif present:
                status += "\n必需前置均已安装，可直接下载。"
            else:
                status += "\n未声明必需前置，可直接下载。"
            if optional:
                status += f"\n另有 {len(optional)} 个可选联动 Mod（不会自动下载）。"
            if present:
                status += f"\n已有 {len(present)} 个必需前置，将跳过下载。"
            self.desc.setProperty('summary', status)
            lines = []
            if required:
                lines.append("必需前置（确认下载后自动加入）：\n" + "\n".join("· " + d["title"] for d in required))
            if present:
                lines.append("已安装的必需前置（跳过）：\n" + "\n".join("· " + d["title"] for d in present))
            if optional:
                lines.append("可选联动（仅介绍，不自动下载）：\n" + "\n".join("· " + d["title"] for d in optional))
            if incompatible:
                lines.append("声明冲突：\n" + "\n".join("· " + d["title"] for d in incompatible))
            self.desc.setProperty('details', "\n\n".join(lines) or t('Modrinth 未为这个版本声明额外依赖或冲突。'))
            self.desc.setProperty('expandable', True)

        self._async(("compat", slug, gv, loader, version_key, target_dir), fetch, done)

    # ---- 下载 ----
    def _download(self):
        if getattr(self, '_search_pending', False) or not self.result_list.isEnabled():
            return
        if not getattr(self, "_current", None):
            return
        if self.is_modpack:
            # 整合包:下载 .mrpack → 导入成新实例(无需目标实例)
            if self.on_modpack_download:
                self.on_modpack_download(self._current, self._selected_file())
            else:
                self.target_button.setProperty('checked', True)
                self._toggle_cards()
                self.target_button.setProperty('text', t('▾ 整合包下载未接好(请联系开发者)'))
            return
        inst = self.selected_inst
        if inst is None and not self.custom_dir:
            self.target_button.setProperty('checked', True)
            self._toggle_cards()
            self.target_button.setProperty('text', t('▾ 请先选目标实例(或选"无"手动选目录)'))
            return
        target = None
        if inst:
            instance_dir = self.get_instance_dir(inst["id"])
            if self.project_type == 'datapack':
                saves_dir = os.path.join(instance_dir, 'saves')
                try:
                    worlds = (sorted(name for name in os.listdir(saves_dir)
                                     if os.path.isfile(os.path.join(saves_dir, name, 'level.dat')))
                              if os.path.isdir(saves_dir) else [])
                except OSError:
                    worlds = []
                if not worlds:
                    self.target_button.setProperty('text', t('▾ 此实例还没有存档；先创建世界或选择手动目录'))
                    return
                def after_world(name):
                    if name not in worlds:
                        return
                    target_world = os.path.join(saves_dir, name, "datapacks")
                    self.on_download(self._current, self._selected_file(),
                                     inst, target_world, self.sub_dir)
                show_choice = getattr(self._dialog_parent(), "_prompt_system_choice", None)
                if callable(show_choice) and show_choice(
                        t("安装到哪个世界？"), [(name, name) for name in worlds], after_world):
                    return
                index = _resource_decision(self._dialog_parent(), t("选择数据包目标存档"), t("安装到哪个世界？"), worlds)
                if not 0 <= index < len(worlds):
                    return
                after_world(worlds[index])
                return
            else:
                target = os.path.join(instance_dir, self.sub_dir)
        elif self.custom_dir:
            target = self.custom_dir
        self.on_download(self._current, self._selected_file(),
                         inst, target, self.sub_dir)

    def get_instance_dir(self, instance_id: str) -> str:
        """实例游戏目录(由外层注入)"""
        return self._instance_dir(instance_id)

    def set_instance_dir_fn(self, fn):
        self._instance_dir = fn


def _resource_overlay_geometry(host, geometry):
    if geometry == "favorites":
        x, y = 14 + 150 + 12 + 8, 14 + 8 + 38 + 8
        return x, y, host.width() - x - 14 - 8, host.height() - y - 14 - 8
    x, y = 14 + 150 + 12, 14
    return x, y, host.width() - x - 14, host.height() - y - 14


class _NoLegacyHost:
    """Compatibility placeholder for tests that only check legacy visibility."""

    def isVisible(self):
        return False

    def hide(self):
        pass

    def show(self):
        pass

    def position(self, *args, **kwargs):
        pass


def _resource_browser_config(project_type, label, is_modpack=False, favorite_mode=False):
    sources = [{"key": "all", "label": t('全部', 'All')},
               {"key": "modrinth", "label": "Modrinth"},
               {"key": "curseforge", "label": "CurseForge"}]
    orders = [{"key": "downloads", "label": t('下载量')},
              {"key": "relevance", "label": t('相关度')},
              {"key": "updated", "label": t('最近更新')}]
    return {
        "isModpack": bool(is_modpack),
        "favoriteMode": bool(favorite_mode),
        "modpackHint": t("选择整合包，在详情中选择文件版本并下载为新实例",
                         "Choose a modpack and file version to install as a new instance"),
        "searchHint": t(f"搜索{label},回车确认(如 sodium / 钠 / 名字)", f"Search {label}, press Enter..."),
        "searchCaption": t('搜索', 'Search'),
        "orderingLabels": {"source": t('来源', 'Source'), "sort": t('排序', 'Sort'),
                           "clear": t('清除筛选', 'Clear filters')},
        "sources": sources,
        "orders": orders,
        "constraintLabels": {"any": t('任意', 'Any'), "tags": t('标签'), "clear": t('CLEAR_ALL_TAGS'),
                             "version": t('版本'), "loader": t('加载器')},
        "groups": [{"title": t(title), "tags": tags}
                   for title, tags in _tag_groups(project_type)],
        "loaders": [t('任意', 'Any'), 'Fabric', 'Forge', 'NeoForge', 'Quilt'],
        "loaderEnabled": project_type in ('mod', 'modpack'),
        "descriptionLabels": {"original": t('原文'), "translation": t('译文'),
                              "compat": t('兼容与依赖'), "less": t('收起依赖详情'),
                              "more": t('查看依赖详情')},
        "fileFiltersLabels": {"loader": t('加载器', 'Loader'), "version": t('版本', 'Version'),
                              "all": t('全部', 'All')},
        "favoriteHint": t('收藏资源', 'Favorite resource'),
        "favoriteVersionLabel": t('＋ 收藏当前版本'),
        "downloadText": t('DOWNLOAD'),
        "retryText": t('重试'),
        "loadingText": t('正在加载社区资源… 网络较慢时请稍候'),
        "loadFailedTitle": t('社区资源暂时没加载出来'),
        "loadFailedText": t('连接社区平台（Modrinth / CurseForge）超时或网络不稳定。可点击重试，或在右上角切换来源后重试。'),
        "targetText": t('▸ 目标实例: 未选择'),
        "targetNoneLabel": t('NONE_PICK_FOLDER'),
        "statusCaption": t("选择目标实例后，将自动更新兼容资源"),
    }


class _FavoriteSignalBridge(QObject):
    favorite_changed = Signal()


class _QmlItemProxy:
    """QWidget-shaped view over one QML item for the shared resource browser."""

    def __init__(self, item, host=None):
        self._item = item
        self._host = host

    def __getattr__(self, name):
        return getattr(self._item, name)

    def rootObject(self):
        return self._item

    def setProperty(self, name, value):
        return self._item.setProperty(name, value)

    def property(self, name):
        return self._item.property(name)

    def setEnabled(self, value):
        self._item.setProperty("enabled", bool(value))

    def isEnabled(self):
        return bool(self._item.property("enabled"))

    def hide(self):
        self._item.setProperty("visible", False)

    def show(self):
        self._item.setProperty("visible", True)

    def isVisible(self):
        return bool(self._item.property("visible"))

    def setVisible(self, value):
        self._item.setProperty("visible", bool(value))

    def rect(self):
        from PySide6.QtCore import QRect
        return QRect(0, 0, int(self._item.property("width") or 0),
                     int(self._item.property("height") or 0))

    def geometry(self):
        from PySide6.QtCore import QRect
        return QRect(int(self._item.property("x") or 0), int(self._item.property("y") or 0),
                     int(self._item.property("width") or 0), int(self._item.property("height") or 0))

    def mapToGlobal(self, point):
        if self._host is not None and hasattr(self._host, "mapToGlobal"):
            return self._host.mapToGlobal(self._host.rect().center())
        from PySide6.QtCore import QPoint
        return QPoint(0, 0)

    def isHidden(self):
        return not self.isVisible()

    def setToolTip(self, text):
        self._item.setProperty("tip", str(text))

    def mapTo(self, widget, point):
        if self._host is not None and hasattr(self._host, "mapTo"):
            return self._host.mapTo(widget, point)
        return point

    def parentWidget(self):
        return getattr(self, "_parent_proxy", None)


class _QmlResultList(QObject):
    """ResourceResultsModel + QML ListView with the old ResourceResults surface."""

    currentItemChanged = Signal(object, object)

    def __init__(self, form, model, surface, host):
        super().__init__(host)
        self.form = form
        self._model = model
        self._surface = surface
        self.rows = model.rows
        model.bind_form(form)
        model.currentItemChanged.connect(self.currentItemChanged.emit)

    def append(self, caption, hit=None, icon=None):
        self._model.append(caption, hit, icon)

    def count(self):
        return self._model.count()

    def item(self, index):
        return self._model.item(index)

    def currentRow(self):
        return self._model.currentRow()

    def currentItem(self):
        return self._model.currentItem()

    def setCurrentRow(self, index):
        self._model.setCurrentRow(index)

    def clear(self):
        self._model.clear()

    def setEnabled(self, value):
        self.form.setProperty("enabled", bool(value))

    def isEnabled(self):
        return bool(self.form.property("enabled"))

    def mapFromGlobal(self, pos):
        try:
            scene_point = self._surface.mapToScene(self._surface.mapFromGlobal(pos))
            return self.form.mapFromScene(scene_point).toPoint()
        except Exception:
            return pos

    def itemAt(self, pos):
        return self._model.item(self.form.rowAt(pos.x(), pos.y()))


class _SplitFacade:
    """Compatibility for FavoriteBrowser tests that inspect the old two-pane splitter."""

    def count(self):
        return 2


class ResourceBrowserQmlController(ResourceBrowserController):
    """ResourceBrowserController bound to the shared ResourceBrowserPage.qml."""

    def __init__(self, project_type, label, sub_dir, on_download, get_instance_loader,
                 is_modpack, page, surface, host, model, bridge):
        ResourceBrowserController.__init__(
            self, project_type, label, sub_dir, on_download, get_instance_loader,
            is_modpack, owner=host)
        self.page = page
        self.surface = surface
        self.host = host
        self.split = _SplitFacade()
        self._bridge = bridge
        self.favorite_changed = bridge.favorite_changed

        def child(name):
            item = page.findChild(QObject, name)
            if item is None:
                raise RuntimeError(f"资源浏览器缺少控件: {name}")
            return item

        self.sources = [('all', t('全部', 'All')), ('modrinth', 'Modrinth'),
                        ('curseforge', 'CurseForge')]
        self.orders = [('downloads', t('下载量')), ('relevance', t('相关度')),
                       ('updated', t('最近更新'))]
        self.game_versions = ['']
        self.loader_values = [None, 'fabric', 'forge', 'neoforge', 'quilt']
        self.file_records = []
        self.file_loaders = [None]
        self.file_versions = [None]
        self._selected_tags = set()

        self.search_form = child("resource_search")
        self.order_form = child("resource_ordering")
        self.constraints = child("resource_constraints")
        self.search_state = child("resource_status")
        self.desc = child("resource_description")
        self.description = _QmlItemProxy(self.desc, host)
        self.file_choice = child("resource_file_choice")
        self.ver_combo = _QmlItemProxy(self.file_choice, host)
        self.file_filters = child("resource_file_filters")
        self.target_button = child("resource_target_button")
        self.inst_cards_toggle = _QmlItemProxy(self.target_button, host)
        self.favorite_button = child("resource_favorite")
        self.fav_btn = _QmlItemProxy(self.favorite_button, host)
        self.dl_btn = _QmlItemProxy(child("resource_download_button"), host)
        self.download_section = _QmlItemProxy(child("resource_download_section"), host)
        self.download_warning = _QmlItemProxy(child("resource_download_warning"), host)
        self.modpack_hint = _QmlItemProxy(child("resource_modpack_hint"), host)
        self.result_list = _QmlResultList(child("resource_results"), model, surface, host)
        self.ai_pin_provider = self._pin_resource

        self.cards_scroll = ResourcePopupScene(page, surface)
        self.cards_scroll.ai_pin_provider = self._pin_target
        self.cards_scroll.resize(380, 100)
        self.inst_popup = self.cards_scroll
        self.targets = self.cards_scroll.targets
        self.targets.choose.connect(self._choose_target)
        self.cards_scroll.closed.connect(self._on_popup_closed_autoclose)

        self.search_form.submitted.connect(self.do_search)
        self.order_form.clearFilters.connect(self._clear_search_filters)
        self.order_form.sourceIndexChanged.connect(self._on_source_changed)
        self.order_form.sortIndexChanged.connect(self._on_sort_changed)
        self.constraints.changed.connect(self._on_search_filter_changed)
        self.constraints.toggleTag.connect(self._on_tag_toggled)
        self.constraints.clearTags.connect(self._clear_tags)
        self.result_list.currentItemChanged.connect(self._on_selected)
        self.result_list.form.offsetChanged.connect(self._on_icon_visibility)
        self.result_list.form.maxOffsetChanged.connect(self._on_icon_visibility)
        self.result_list.form.offsetChanged.connect(self._maybe_load_more)
        self.desc.openLink.connect(self._open_mcmod_link)
        self.desc.translate.connect(
            lambda: self._start_desc_translation(self._current or {}, manual=True))
        self.file_choice.activated.connect(self._file_selected)
        self.file_filters.changed.connect(
            lambda: self._render_versions(preserve_selection=True))
        self.favorite_button.clicked.connect(self._fav_current)
        self.favorite_button.favoriteVersion.connect(self._fav_selected_version)
        self.dl_btn.clicked.connect(self._download)
        self.target_button.clicked.connect(self._toggle_cards)
        self.search_state.retry.connect(self.do_search)
        self._sync_result_count = lambda: page.setProperty("resultCount", self.result_list.count())
        model.rows.rowsInserted.connect(lambda *_args: self._sync_result_count())
        model.rows.rowsRemoved.connect(lambda *_args: self._sync_result_count())
        model.rows.modelReset.connect(lambda *_args: self._sync_result_count())
        self._sync_result_count()

        self.desc.reset(t("SELECT_A_PROJECT_ON_THE_LEFT"))
        self.dl_btn.setEnabled(False)
        self.download_section.hide()
        self.download_warning.hide()
        self._build_tag_menu()
        self._sync_target_ui()

    def do_search(self, **kwargs):
        return super().do_search(**kwargs)

    def isVisible(self):
        return bool(self.page.property("visible") and self.host.isVisible())

    def window(self):
        return self.host.window()

    def parentWidget(self):
        return self.host

    def _toggle_cards(self):
        if self.inst_popup.isVisible():
            self._close_inst_popup()
            return
        if time.time() - getattr(self, "_cards_last_closed", 0) < 0.3:
            return
        self.target_button.setProperty("checked", True)
        text = self.target_button.property("text") or ""
        self.target_button.setProperty("text", "▾ " + text[2:])
        self.inst_popup.resize(max(380, self.inst_popup.width()),
                               min(300, 75 + 46 * len(self.instances)))
        self.inst_popup.move(100, 100)
        self.inst_popup.show()
        self.inst_popup.raise_()

    def _apply_shared_wallpaper(self, popup):
        pass


class FavoriteBrowserQmlController(ResourceBrowserQmlController):
    """Shared-scene favorite list; reuses the resource browser controller."""

    def __init__(self, page, surface, host, model, bridge, on_download, get_instance_loader):
        ResourceBrowserQmlController.__init__(
            self, 'mod', t('收藏'), 'mods', on_download, get_instance_loader,
            False, page, surface, host, model, bridge)
        self.favorite_folder = lambda: None
        self._bookmark_generation = 0

    @staticmethod
    def resolve_bookmark(bookmark):
        reference = bookmark.get('_favorite_ref', {})
        source = reference.get('source') or bookmark.get('source', 'modrinth')
        if source == 'curseforge':
            import launcher_app.resources.curseforge as curseforge
            project_id = reference.get('project_id') or bookmark['slug'].removeprefix('curseforge-')
            hit = curseforge.get_mod(int(project_id))
        else:
            import launcher_app.resources.modrinth as modrinth
            hit = dict(modrinth.get_project(reference.get('project_id') or bookmark['slug']),
                       source='modrinth')
        return dict(hit, _favorite_ref=reference, _favorite_loaded=True)

    def _on_selected(self, current, previous):
        self._bookmark_generation = getattr(self, '_bookmark_generation', 0) + 1
        generation = self._bookmark_generation
        if current is None:
            return super()._on_selected(current, previous)
        bookmark = current.data(Qt.ItemDataRole.UserRole)
        if not isinstance(bookmark, dict):
            return super()._on_selected(None, previous)
        reference = bookmark.get('_favorite_ref', {})
        source = reference.get('source') or bookmark.get('source', 'modrinth')
        slug = bookmark['slug']
        self._current = None
        self.download_section.hide()
        self.desc.reset(t('正在从来源平台读取资源…'))
        self.desc.setProperty("title", bookmark.get('title', slug))

        def fetch():
            return self.resolve_bookmark(bookmark)

        def done(hit):
            if generation != self._bookmark_generation or self.result_list.currentItem() is not current:
                return
            if not hit:
                self.desc.setProperty("emptyText", t('暂时无法读取资源。检查网络或 API 设置后重新选择；收藏标记仍保留。'))
                url = reference.get('url')
                if url and urllib.parse.urlparse(url).scheme in ('http', 'https'):
                    from html import escape
                    self.desc.setProperty("links", t('<a href="{v0}">打开收藏的资源页面</a>').format(v0=(escape(url, quote=True))))
                return
            kind = hit.get('project_type') or reference.get('resource_type') or 'mod'
            if kind not in ('mod', 'modpack', 'shader', 'datapack', 'resourcepack'):
                self.desc.setProperty("emptyText", t('此收藏的资源类型暂不支持下载。'))
                return
            self.project_type = kind
            self.sub_dir = {'mod': 'mods', 'shader': 'shaderpacks', 'datapack': 'datapacks',
                            'resourcepack': 'resourcepacks', 'modpack': ''}[kind]
            self.is_modpack = kind == 'modpack'
            self.inst_cards_toggle.setVisible(not self.is_modpack)
            hit['_favorite_ref'] = reference
            current.setData(hit, Qt.ItemDataRole.UserRole)
            current.setText(hit.get('title', slug) + '\n' + hit.get('description', '')[:60])
            self._icon_loaded.pop(current.row(), None)
            self._icon_visibility_timer.start(80)
            super(FavoriteBrowserQmlController, self)._on_selected(current, previous)

        if bookmark.get('_favorite_loaded'):
            done(bookmark)
        else:
            self._async(('favorite-project', source, slug, generation), fetch, done, cache=False)


def _bind_resource_center(controller, root, host, surface, auto_load_versions):
    controller.host = host
    controller.surface = surface
    controller._root = root
    controller._instance_dir = lambda iid: iid
    controller._on_download_cb = None
    controller._get_inst_loader = lambda inst: inst.get("loader")

    # 全局目标实例(四个分类页共享)
    controller._shared_inst = None
    controller._shared_dir = None
    controller.version_manifest = None
    controller._manifest_ready_pages = set()

    # ---- 共享菜单场景（2.0 页面全部是 QML，不再创建 QWidget 覆盖层） ----
    menu_specs = [
        (t("HOME"), "home", ""),
        (t("INSTANCES"), "instances", t("新建 / 导入游戏实例", "Create or import a game instance")),
        (t("MODPACKS"), "modpack", t("Mod + 配置的一键成品合集", "Ready-to-play mods and configurations")),
        (t("MODS"), "mod", t("改玩法 / 加功能,需加载器", "Add gameplay and features with a mod loader")),
        (t("SHADERS"), "shader", t("只改画面渲染(光线/水面)", "Change lighting, water and rendering")),
        (t("DATAPACKS"), "datapack", t("配方 / 生成,原版支持", "Vanilla recipes and world generation")),
        (t("RESOURCEPACKS"), "resourcepack", t("纹理 / 音效 / 界面外观", "Textures, sounds and interface appearance")),
        (t("FAVORITES"), "favorite", t("收藏的资源与整合包", "Saved resources and modpacks")),
        (t("LAUNCHER_PLUGINS"), "utility", t("额外启动器功能", "Extend the launcher")),
    ]
    controller._category_descriptions = [description for _, _, description in menu_specs]
    controller._legacy_host = _NoLegacyHost()
    controller.shell = QuickCenterShell(root, surface, host=controller.host)
    controller.shell.on_show = controller._on_page_shown
    controller.menu = controller.shell.menu
    controller.stack = controller.shell.stack
    controller._last_index = -1
    controller._store_generation = 0

    controller.browsers = {}
    controller._browser_pages = {}

    # 实例面板:下载新实例向导放在共享场景内(旧包装仍可独立构造)
    from launcher_app.resources.download_tab import (DownloadTabController,
                                                      download_tab_properties)
    controller._download_page = controller._create_page("InstanceDownload.qml", download_tab_properties())
    download_controller = DownloadTabController(
        auto_load_versions, controller._download_page.rootObject(), host)
    controller._download_page._controller = download_controller
    controller.download_tab = download_controller
    controller.download_tab.bind_start(controller._on_start_instance)

    # 整合包:像 Mod 一样浏览 Modrinth 整合包,点「下载」自动导入成新实例
    controller._create_browser_page("modpack", t("MODPACKS"), "", is_modpack=True)
    mp = controller.browsers["modpack"]
    mp.on_modpack_download = controller._on_modpack_download
    mp.set_instance_dir_fn(controller._instance_dir)
    mp._set_target_hooks(controller._get_shared_target, controller._set_shared_target)

    # 资源浏览器:Mod / 光影 / 数据包 / 资源包
    for ptype, label, sub in RESOURCE_CATEGORIES:
        controller._create_browser_page(ptype, label, sub)
        br = controller.browsers[ptype]
        br.set_instance_dir_fn(controller._instance_dir)
        br._set_target_hooks(controller._get_shared_target, controller._set_shared_target)

    # 收藏只保存书签，项目详情按需从原平台读取。
    controller._favorites_page = controller._build_favorites()
    for browser in controller.browsers.values():
        browser.favorite_changed.connect(controller._reload_favorites)

    # 启动器插件:占位页(插件生态建设中,先给入口)
    controller._store_page = controller._build_plugins_placeholder()

    controller.shell.add_section(t("HOME"), controller._build_home, lazy=True, icon="home")
    controller.shell.add_section(t("INSTANCES"),
                                 lambda: controller._download_page, icon="instances")
    controller.shell.add_section(t("MODPACKS"),
                                 lambda: controller._browser_pages["modpack"], icon="modpack")
    category_menu_labels = {"mod": t("MODS"), "shader": t("SHADERS"),
                            "datapack": t("DATAPACKS"), "resourcepack": t("RESOURCEPACKS")}
    for ptype, _label, _sub in RESOURCE_CATEGORIES:
        controller.shell.add_section(category_menu_labels[ptype],
                                     lambda pt=ptype: controller._browser_pages[pt],
                                     icon=ptype)
    controller.shell.add_section(t("FAVORITES"),
                                 lambda: controller._favorite_toolbar_page, icon="favorite")
    controller.shell.add_section(t("LAUNCHER_PLUGINS"), lambda: controller._store_page, icon="utility")
    controller.switch_to(0)


class ResourceCenterController:
    """下载新资源:左侧可折叠菜单 + 右侧分类面板(首页/实例/Mod/光影/数据包/资源包)。"""

    def _dialog_parent(self):
        return self if getattr(self, "isWidgetType", lambda: False)() else getattr(self, 'host', self)

    # ---- 全局目标实例 ----
    def _get_shared_target(self):
        return self._shared_inst, self._shared_dir

    def _set_shared_target(self, inst, dir_):
        self._shared_inst = inst
        self._shared_dir = dir_
        for br in [*self.browsers.values(), self.favorite_browser]:
            br._sync_target_ui()

    # ---- 菜单 ----
    def set_version_manifest(self, manifest):
        if self.version_manifest == manifest:
            return
        self.version_manifest = manifest
        self._manifest_ready_pages.clear()
        if self.surface.isVisible():
            self._prepare_version_controls(self.stack.currentIndex())

    def _create_page(self, component: str, properties: dict):
        url = QUrl.fromLocalFile(str(QML_DIR / component)).toString()
        item = self._root.createPage(url, {"colors": theme(), **properties})
        if item is None:
            raise RuntimeError(f"资源页加载失败: {component}")
        return PageHandle(item, self.host)

    def _create_browser_page(self, project_type, label, sub_dir, is_modpack=False):
        from launcher_app.ui.resource_results import ResourceResultsModel
        model = ResourceResultsModel(self)
        model.rows.setParent(model)
        page = self._create_page("ResourceBrowserPage.qml", {
            "config": _resource_browser_config(project_type, label, is_modpack),
            "entries": model.rows,
        })
        bridge = _FavoriteSignalBridge(self._dialog_parent())
        controller = ResourceBrowserQmlController(
            project_type, label, sub_dir, self._browser_download, self._get_inst_loader,
            is_modpack, page.rootObject(), self.surface, self._dialog_parent(), model, bridge)
        page._controller = controller
        self.browsers[project_type] = controller
        self._browser_pages[project_type] = page
        return page

    def _legacy_page(self, widget, root=None, geometry="page"):
        raise TypeError("2.0 资源页必须是 QML 页面，不再支持 QWidget 工厂")

    def _page_widget(self, idx):
        handle = self.stack.widget(idx)
        controller = getattr(handle, "_controller", None)
        if controller is not None:
            return controller
        return handle

    def _prepare_version_controls(self, idx):
        if not self.version_manifest or idx in self._manifest_ready_pages:
            return
        page = self._page_widget(idx)
        if page is self.download_tab:
            self.download_tab._fill_tree(self.version_manifest)
        elif hasattr(page, "populate_game_versions"):
            page.populate_game_versions(self.version_manifest)
        else:
            return
        self._manifest_ready_pages.add(idx)

    def reveal(self):
        """Reveal the current resource page without rebuilding the shared Quick scene."""
        self._root.reveal()

    def prefetch_categories(self):
        """点进「下载新资源」时后台预取各分类首批前 20 个结果，弱网也提前备好列表。

        已加载好或正在搜索的分类不重复请求；并发限制为 2，避免弱网连接被同时打满。
        """
        queue = getattr(self, "_prefetch_queue", None)
        if queue is None:
            queue = []
            self._prefetch_queue = queue
            self._prefetch_queued = set()
            self._prefetch_running = set()
        queued = self._prefetch_queued
        running = self._prefetch_running
        for ptype in ("mod", "modpack", "shader", "resourcepack", "datapack"):
            browser = self.browsers.get(ptype)
            if browser is None or getattr(browser, "_search_pending", False):
                continue
            if getattr(browser, "_auto_loaded", False) and browser.result_list.count() > 0:
                continue
            if ptype in queued or ptype in running:
                continue
            queued.add(ptype)
            queue.append(ptype)
        self._drain_prefetch()

    def _drain_prefetch(self):
        queue = self._prefetch_queue
        queued = self._prefetch_queued
        running = self._prefetch_running
        while queue and len(running) < 2:
            ptype = queue.pop(0)
            browser = self.browsers.get(ptype)
            if browser is None:
                queued.discard(ptype)
                continue
            queued.discard(ptype)
            if getattr(browser, "_search_pending", False):
                continue
            running.add(ptype)
            browser.do_search(on_settled=lambda pt=ptype: self._on_prefetch_done(pt))

    def _on_prefetch_done(self, ptype):
        self._prefetch_running.discard(ptype)
        self._drain_prefetch()

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "shell", None) is not None:
            self._prepare_version_controls(self.shell.current_index())

    # ---- 共享场景与原生覆盖层 ----
    def _position_legacy(self, geometry=None):
        pass

    def _hide_legacy(self):
        pass

    def _show_legacy(self, handle):
        pass

    def _on_page_shown(self, row, handle):
        provider_owner = handle
        if provider_owner is not None and getattr(provider_owner, "ai_pin_provider", None) is None:
            controller = getattr(provider_owner, "_controller", None)
            if controller is not None:
                provider_owner = controller
        provider = getattr(provider_owner, "ai_pin_provider", None)
        if provider is None and provider_owner is not None and callable(getattr(provider_owner, "pin", None)):
            provider = provider_owner.pin
        if provider is not None:
            self.surface.ai_pin_provider = provider
        else:
            try:
                del self.surface.ai_pin_provider
            except AttributeError:
                pass
        sensitive = bool(getattr(provider_owner, "ai_pin_sensitive", False))
        self.surface.setProperty("ai_pin_sensitive", sensitive)
        self._activate(row)

    def _activate(self, idx):
        self._prepare_version_controls(idx)
        if idx == 8 and not self._store_generation:
            self._refresh_store()
        if idx == 7 and self._last_index != idx:
            self._reload_favorites()
        cur = self._page_widget(idx)
        if hasattr(cur, "maybe_auto_load"):
            cur.maybe_auto_load()
        self._last_index = idx

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_legacy_host"):
            self._position_legacy()

    def switch_to(self, idx: int):
        if not 0 <= idx < self.menu.count():
            return
        if self.menu.current() != idx:
            self.menu.select(idx)
            return
        self._activate(idx)

    # ---- 首页 ----
    def _build_home(self):
        page = self._create_page("Resources.qml", {
            "heading": t("RESOURCES"),
            "latest": t("LATEST_RELEASE_LATEST_SNAPSHOT"),
            "hint": t("TIP_THE_NEWEST_MC_VERSION_USUALLY_HAS_POOR_MOD_SUPPORT_PREFER_ACTIVE_VERSIONS_LIKE_1_21_1_1_20_1"),
            "categories": [dict(row, description=self._category_descriptions[row["route"]])
                           for row in self.menu.entries()[1:]],
        })
        page.rootObject().chosen.connect(self.switch_to)
        self.resource_home = page
        return page

    def _build_favorites(self):
        import launcher_app.core.favorites as favs
        from launcher_app.ui.resource_results import ResourceResultsModel
        self._favorite_types = [None, 'mod', 'modpack', 'shader', 'datapack', 'resourcepack', 'unknown']
        model = ResourceResultsModel(self)
        model.rows.setParent(model)
        page = self._create_page("FavoritesPage.qml", {
            "config": _resource_browser_config('mod', t('收藏'), favorite_mode=True),
            "entries": model.rows,
            "types": [t(label) for label in
                      ("全部资源", "Mod", "整合包", "光影", "数据包", "资源包", "未分类")],
            "labels": dict(
                folder=t("收藏夹"), add=t("新建"), deleteFolder=t("删除收藏夹"),
                name=t("收藏夹名称:"), remove=t("从收藏夹移除"),
                removeVersion="移除指定版本收藏", copy="复制到 →")})
        self._favorite_toolbar_page = page
        self.bookmarks = page.rootObject().findChild(QObject, "bookmarks")
        if self.bookmarks is None:
            raise RuntimeError("收藏页工具栏加载失败")
        self._favorite_metadata = {}
        self._favorite_load_generation = 0
        self.bookmarks.chooseFolder.connect(lambda: self._refresh_fav_cards(self._current_fav_folder()))
        self.bookmarks.typeIndexChanged.connect(self._filter_favorite_items)
        self.bookmarks.addFolder.connect(self._on_fav_add_folder)
        self.bookmarks.deleteFolder.connect(self._on_fav_del_folder)
        self.bookmarks.manage.connect(self._manage_favorite)
        bridge = _FavoriteSignalBridge(self._dialog_parent())
        self.favorite_browser = FavoriteBrowserQmlController(
            page.rootObject(), self.surface, self._dialog_parent(), model, bridge,
            self._browser_download, self._get_inst_loader)
        page._controller = self.favorite_browser
        self.favorite_browser.on_modpack_download = self._on_modpack_download
        self.favorite_browser.set_instance_dir_fn(self._instance_dir)
        self.favorite_browser._set_target_hooks(self._get_shared_target, self._set_shared_target)
        self.favorite_browser.favorite_folder = self._current_fav_folder
        self.favorite_browser.favorite_changed.connect(self._reload_favorites)
        def menu_at(index):
            item = self.favorite_browser.result_list.item(index)
            hit = item.data(Qt.ItemDataRole.UserRole) if item else None
            if isinstance(hit, dict):
                self._fav_card_menu(hit['slug'])
        self.favorite_browser.result_list.form.contextRequested.connect(menu_at)
        self._fav_data = favs.load()
        self._refresh_fav_folders()
        return self.favorite_browser

    # ---- 收藏页操作 ----
    def _refresh_fav_folders(self, preferred=None):
        import launcher_app.core.favorites as favs
        self._folder_names = list(favs.folders(self._fav_data))
        self.bookmarks.setProperty("folders", self._folder_names)
        index = self._folder_names.index(preferred) if preferred in self._folder_names else 0
        self.bookmarks.setProperty("folderIndex", index if self._folder_names else -1)
        self._refresh_fav_cards(self._current_fav_folder())

    def _reload_favorites(self):
        """从磁盘重读收藏；资源详情刚收藏后和切回收藏页时都会刷新。"""
        import launcher_app.core.favorites as favs
        self._favorite_metadata.clear()
        current = self._current_fav_folder()
        self._fav_data = favs.load()
        self._refresh_fav_folders(current)

    def _refresh_fav_cards(self, folder):
        import launcher_app.core.favorites as favs
        hits = []
        for slug, entry in favs.items(self._fav_data, folder).items() if folder else []:
            source = entry.get('source') or ('curseforge' if slug.startswith('curseforge-') else 'modrinth')
            hits.append({'slug': slug, 'source': source, 'title': entry.get('name') or slug,
                         'description': '选择后从来源平台读取详情', '_favorite_ref': dict(entry, source=source)})
        self._favorite_hits = hits
        self._filter_favorite_items()
        self._favorite_load_generation += 1
        generation = self._favorite_load_generation
        if self.stack.currentIndex() != 7:
            return
        pending = [hit for hit in hits if hit['slug'] not in self._favorite_metadata]
        if not pending:
            return
        def fetch():
            from concurrent.futures import ThreadPoolExecutor
            from launcher_app.core.task_context import submit
            def one(bookmark):
                try:
                    return bookmark['slug'], FavoriteBrowserQmlController.resolve_bookmark(bookmark)
                except Exception:
                    return bookmark['slug'], None
            with ThreadPoolExecutor(max_workers=4) as pool:
                futures = [submit(pool, one, hit) for hit in pending]
                return dict(future.result() for future in futures)
        def done(results):
            if generation != self._favorite_load_generation or self._current_fav_folder() != folder:
                return
            self._favorite_metadata.update({slug: hit for slug, hit in (results or {}).items() if hit})
            self._filter_favorite_items()
        self.favorite_browser._async(('favorite-list', generation, folder), fetch, done, cache=False)

    def _filter_favorite_items(self, *_args):
        kind = self._favorite_types[self.bookmarks.property("typeIndex")]
        hits = []
        for bookmark in getattr(self, '_favorite_hits', []):
            hit = dict(self._favorite_metadata.get(bookmark['slug']) or bookmark)
            # Folder-specific saved versions/labels remain separate from live project metadata.
            hit['_favorite_ref'] = bookmark['_favorite_ref']
            actual_type = hit.get('project_type') or hit['_favorite_ref'].get('resource_type') or 'unknown'
            if kind is None or kind == actual_type:
                hits.append(hit)
        current = self.favorite_browser.result_list.currentItem()
        selected = (current.data(Qt.ItemDataRole.UserRole) or {}).get('slug') if current else None
        self.favorite_browser._fill_results(hits)
        self.favorite_browser._no_more = True
        for row, hit in enumerate(hits):
            if hit['slug'] == selected:
                self.favorite_browser.result_list.setCurrentRow(row)
                break

    def _fav_card_menu(self, slug):
        self._menu_slug = slug
        cur = self._current_fav_folder()
        reference = (self._fav_data.get(cur) or {}).get(slug) or {}
        self.bookmarks.openActions(reference.get("versions", []), [f for f in self._folder_names if f != cur])

    def _manage_favorite(self, operation, value):
        if operation == "copy":
            self._copy_fav(self._menu_slug, value)
        elif operation == "version":
            self._remove_fav_version(self._menu_slug, value)
        elif operation == "remove":
            self._remove_fav(self._menu_slug)

    def _current_fav_folder(self):
        index = self.bookmarks.property("folderIndex")
        return self._folder_names[index] if 0 <= index < len(self._folder_names) else None

    def _copy_fav(self, slug, to_folder):
        import launcher_app.core.favorites as favs
        cur = self._current_fav_folder()
        if cur and favs.copy(self._fav_data, cur, to_folder, slug):
            favs.save(self._fav_data)
            self._refresh_fav_cards(cur)

    def _remove_fav(self, slug):
        import launcher_app.core.favorites as favs
        cur = self._current_fav_folder()
        if cur:
            favs.remove(self._fav_data, cur, slug)
            favs.save(self._fav_data)
            self._refresh_fav_cards(cur)

    def _remove_fav_version(self, slug, version):
        """右键指定版本 → 只移除该版本，泛用收藏本体继续保留。"""
        def do_remove():
            import launcher_app.core.favorites as favs
            folder = self._current_fav_folder()
            entry = favs.get(self._fav_data, folder, slug) if folder else None
            if entry and version in entry.get("versions", []):
                entry["versions"].remove(version)
                favs.save(self._fav_data)
                self._refresh_fav_cards(folder)
        prompt = t('取消收藏版本「{v0}」').format(v0=version)
        show_inline = getattr(self._dialog_parent(), "_prompt_system_confirm", None)
        if callable(show_inline) and show_inline(prompt, do_remove, confirm_label=t('移除')):
            return
        if _resource_decision(self._dialog_parent(), t("从收藏夹移除"), prompt) < 0:
            return
        do_remove()

    def _on_fav_dropped(self, slug, to_folder):
        """收藏卡片拖到某文件夹 → 跨夹复制。"""
        import launcher_app.core.favorites as favs
        cur = self._current_fav_folder()
        if cur and cur != to_folder and favs.copy(self._fav_data, cur, to_folder, slug):
            favs.save(self._fav_data)
            self._refresh_fav_cards(cur)

    def _on_fav_add_folder(self, text):
        import launcher_app.core.favorites as favs
        text = text.strip()
        if text and text not in self._fav_data:
            self._fav_data[text] = {}
            favs.save(self._fav_data)
            self._refresh_fav_folders()

    def _on_fav_del_folder(self):
        import launcher_app.core.favorites as favs
        folder = self._current_fav_folder()
        if folder is None:
            return
        if folder == favs.DEFAULT_FOLDER:
            inline_notice(self._dialog_parent(), t('删除收藏夹'), t('默认收藏夹不能删除'))
            return
        def do_delete():
            self._fav_data.pop(folder, None)
            favs.save(self._fav_data)
            self._refresh_fav_folders()
        prompt = t('删除收藏夹「{v0}」?').format(v0=folder)
        show_inline = getattr(self._dialog_parent(), "_prompt_system_confirm", None)
        if callable(show_inline) and show_inline(prompt, do_delete, confirm_label=t('删除')):
            return
        if _resource_decision(self._dialog_parent(), t("删除收藏夹"), prompt) >= 0:
            do_delete()

    def _build_plugins_placeholder(self):
        labels = dict(title=t('🧩 启动器插件商店'), note=t('浏览官方插件，或粘贴分享码查找插件。安装后到设置 → 插件启用。'),
                      share=t('粘贴 AMCL 插件分享码'), parse=t('解析分享码'), advanced=t('高级：仓库源'),
                      registry=t('仓库源:'), url=t('仓库 plugins.json 地址,如 https://raw.githubusercontent.com/…/plugins.json'),
                      add=t('添加仓库'), remove=t('删除选中'), plugins=t('仓库里的插件:'), refresh=t('刷新插件列表'),
                      install=t('安装选中插件'), busy=t('正在下载安装…'), copy=t('复制分享码'), settings=t("OPEN_PLUGIN_MANAGER"))
        page = self._create_page("ResourceStore.qml", {"labels": labels})
        page.rootObject().setObjectName("plugins_page")
        self.store = page.rootObject()
        self._store_entries = []
        actions = dict(parse=self._import_plugin_share, add=self._add_registry, remove=self._del_registry,
                       refresh=self._refresh_store, install=self._install_store_plugin, copy=self._copy_plugin_share,
                       settings=self._open_plugin_settings)
        self.store.action.connect(lambda key: actions[key]())
        self._store_generation = 0
        return page

    def _selected_plugin(self):
        index = self.store.property("selectedIndex")
        return self._store_entries[index] if 0 <= index < len(self._store_entries) else None

    def _copy_plugin_share(self):
        import launcher_app.extensions.plugin_manager as plugin_manager
        entry = self._selected_plugin()
        if not entry:
            inline_notice(self._dialog_parent(), t('分享插件'), t('请先选择一个插件。'))
            return
        registry = entry.get('_registry_url')
        if not registry:
            inline_warning(self._dialog_parent(), t('分享插件'), t('没有找到该插件的清单来源，请刷新列表。'))
            return
        QGuiApplication.clipboard().setText(plugin_manager.make_plugin_share_code(
            registry, entry['name'], entry.get('category')))
        inline_notice(self._dialog_parent(), t('分享插件'), t('分享码已复制'))

    def _import_plugin_share(self):
        import launcher_app.extensions.plugin_manager as plugin_manager
        try:
            locator = plugin_manager.parse_plugin_share_code(self.store.property("shareText"))
        except ValueError as error:
            task_warning(self._dialog_parent(), t('插件分享码'), str(error))
            return
        previous = getattr(self, '_plugin_share_task', None)
        if previous is not None and previous.is_running:
            return
        self._store_generation += 1
        generation = self._store_generation
        self.store.setProperty("parsing", True)
        task = BackgroundTask(lambda current: plugin_manager.load_registry(locator['registry']), self)
        self._plugin_share_task = task

        def loaded(rows):
            self.store.setProperty("parsing", False)
            if generation != self._store_generation:
                return
            entry = next((row for row in rows if row['name'] == locator['plugin']), None)
            if entry is None:
                task_warning(self._dialog_parent(), t('插件分享码'), t('清单不可访问，或没有找到这个插件。'))
                return
            entry = dict(entry, _registry_url=locator['registry'])
            category = plugin_manager.plugin_category(entry['name'], entry.get('category') or locator['category'])
            self._store_entries = [entry]
            self.store.setProperty("entries", [f"{entry.get('title') or entry['name']} · {category}\n来源：{locator['registry']}\n{entry.get('description', '')}"])
            self.store.setProperty("selectedIndex", 0)

        def failed(error):
            self.store.setProperty("parsing", False)
            if generation == self._store_generation:
                task_warning(self._dialog_parent(), t('插件分享码'), str(error))

        task.succeeded.connect(loaded)
        task.failed.connect(failed)
        task.start()

    def _registries(self) -> list:
        """读当前插件仓库源设置。"""
        from settings import load_settings
        s = load_settings()
        return s.get("plugin_registries", []) or []

    def _save_registries(self, regs: list):
        from settings import load_settings, save_settings
        s = load_settings()
        s["plugin_registries"] = regs
        save_settings(s)

    def _add_registry(self):
        u = self.store.property("registryText").strip()
        if not u:
            return
        regs = list(self._registries())
        if any(r.get("url") == u for r in regs):
            self.store.setProperty("registryText", "")
            return
        regs.append({"url": u, "name": u.split("/")[-1] or u})
        self._save_registries(regs)
        self.store.setProperty("registryText", "")
        self._refresh_store()

    def _del_registry(self):
        cur = self.store.property("registryIndex")
        regs = list(self._registries())
        if 0 <= cur < len(regs):
            regs.pop(cur)
            self._save_registries(regs)
            self._refresh_store()

    def _refresh_store(self):
        import launcher_app.extensions.plugin_manager as plugin_manager
        regs = self._registries()
        self.store.setProperty("registries", [r.get("url", "") for r in regs])
        self._store_generation += 1
        generation = self._store_generation
        if not regs:
            self._show_store_entries({}, regs)
            return
        self.store.setProperty("emptyMessage", t("加载中…"))
        task = BackgroundTask(lambda _: plugin_manager.list_remote_plugins(regs), self)
        def complete(result):
            if generation == self._store_generation:
                self._show_store_entries(result, regs)
        task.succeeded.connect(complete)
        task.failed.connect(lambda _: complete({}))
        task.finished.connect(task.deleteLater)
        task.start()

    def _show_store_entries(self, merged, regs):
        import launcher_app.extensions.plugin_manager as plugin_manager
        self._store_entries = []
        captions = []
        for name, e in sorted(merged.items()):
            title = e.get("title") or name
            ver = e.get("version") or ""
            desc = (e.get("description") or "")[:60]
            repo = (e.get("repo") or "").split("/")[-1]
            category = plugin_manager.plugin_category(name, e.get('category'))
            captions.append(f"{title} ({ver}) · {category}   [{repo}]\n{desc}")
            self._store_entries.append(e)
        self.store.setProperty("entries", captions)
        self.store.setProperty("selectedIndex", -1)
        self.store.setProperty("emptyMessage", t('还没有仓库源,请先在上面添加一个仓库 URL。') if not regs else
                               t('(仓库里没有可安装的插件,或拉取失败)'))

    def _install_store_plugin(self):
        """安装选中的仓库插件(单文件下载+落盘)。"""
        import launcher_app.extensions.plugin_manager as plugin_manager
        entry = self._selected_plugin()
        if entry is None:
            inline_notice(self._dialog_parent(), t('安装插件'), t('请先选择一个插件。'))
            return
        if not entry.get('name'):
            inline_notice(self._dialog_parent(), t('安装插件'), t('当前条目不是可安装的插件，请刷新列表后选择插件。'))
            return
        current_task = getattr(self, '_plugin_install_task', None)
        if current_task is not None and current_task.is_running:
            return
        from launcher_app.core.background_tasks import BackgroundTask
        self.store.setProperty("installing", True)
        owner = self._dialog_parent().window()
        while owner is not None and not hasattr(owner, 'report_download_done'):
            owner = owner.parentWidget()
        title = '插件：' + str(entry.get('title') or entry['name'])
        if owner is not None:
            owner.report_download_progress(title, f"正在下载插件 {entry.get('title') or entry['name']}…", 0, 1)
        task = BackgroundTask(lambda current: plugin_manager.install_remote_plugin(dict(entry)), self)
        self._plugin_install_task = task

        def finish(result):
            self.store.setProperty("installing", False)
            if result.get('ok'):
                message = f"已安装插件 {result.get('name', '')}：{result.get('path', '')}\n重启启动器后生效，可到设置 → 插件启用。"
            else:
                message = f"插件安装失败：{result.get('error', '未知')}"
            if owner is not None:
                owner.report_download_done(title, bool(result.get('ok')), message)
                owner.statusBar().showMessage('插件安装完成，重启后生效' if result.get('ok') else '插件安装失败，点击下载指示器查看日志', 8000)
            elif result.get('ok'):
                inline_notice(self._dialog_parent(), t('安装插件'), message)
            else:
                task_warning(self._dialog_parent(), t('安装插件'), message)

        task.succeeded.connect(finish)
        task.failed.connect(lambda error: finish({'ok': False, 'error': error}))
        task.start()

    def _open_plugin_settings(self):
        """打开 设置(切到插件页)。"""
        win = self._dialog_parent().window()
        while win is not None and not callable(getattr(win, 'open_settings', None)):
            win = win.parentWidget()
        if win is not None:
            win.open_settings()
            win.settings_center.shell.switch_by_label(t('PLUGINS'))
        else:
            inline_warning(self._dialog_parent(), t('插件管理'), t('无法打开设置，请从标题栏进入设置 → 插件。'))

    def set_ui_mode(self, mode: str):
        """界面模式(对外叫「全面 / 摘要」,内部 beginner/expert 兼容旧配置):
        全面(beginner)= 显示科普/提示;摘要(expert)= 隐藏科普、精简提示。
        ⚠️ 规范:以后新增界面提示/科普,都要来这里按模式做显隐(见 docs/archive/项目规划.md 界面规范)。
        """
        self._ui_mode = "expert" if str(mode or "") in ("expert", "summary") else "beginner"
        full = self._ui_mode != "expert"
        if hasattr(self, "resource_home"):
            self.resource_home.rootObject().setProperty("showHint", full)

    def is_full_mode(self) -> bool:
        """当前是否为「全面」模式(显示科普/详细提示)。"""
        return getattr(self, "_ui_mode", "beginner") != "expert"

    # ---- 对外接口 ----
    def set_hooks(self, instance_dir, on_download, on_start_instance,
                  on_import_modpack=None, on_modpack_download=None):
        """注入:实例目录函数 / 下载回调 / 开始下载实例回调 / 导入整合包回调 / 整合包下载回调"""
        self._instance_dir = instance_dir
        self._on_download_cb = on_download
        self._on_start_cb = on_start_instance
        self._on_import_cb = on_import_modpack
        self._on_modpack_cb = on_modpack_download
        for br in [*self.browsers.values(), self.favorite_browser]:
            br.set_instance_dir_fn(instance_dir)
        if self.download_tab is not None and on_import_modpack:
            self.download_tab.bind_import(on_import_modpack)
        if on_modpack_download and "modpack" in self.browsers:
            self.browsers["modpack"].on_modpack_download = on_modpack_download

    def set_latest_versions(self, release: str, snapshot: str):
        self.resource_home.rootObject().setProperty("latest",
            t(f"最新正式版: {release} | 最新快照版: {snapshot}",
              f"Latest release: {release} | Latest snapshot: {snapshot}"))

    def refresh_browser_instances(self, instances: list):
        """刷新各资源浏览器里的目标实例卡片(反映全局目标)。"""
        from launcher_app.instances.instance_metadata import HORIZON_EDITION
        instances = [instance for instance in instances if instance.get('edition') != HORIZON_EDITION]
        for br in [*self.browsers.values(), self.favorite_browser]:
            br.set_instances(instances)

    def _browser_download(self, hit, version, inst, target_dir, sub_dir):
        if self._on_download_cb:
            self._on_download_cb(hit, version, inst, target_dir, sub_dir)

    def _on_modpack_download(self, hit, version):
        """整合包下载:转发给主窗口(下载 .mrpack 并导入成新实例)"""
        if getattr(self, "_on_modpack_cb", None):
            self._on_modpack_cb(hit, version)

    def _on_start_instance(self):
        if hasattr(self, "_on_start_cb") and self._on_start_cb:
            self._on_start_cb()


class ResourceCenterScene(ResourceCenterController, QObject):
    """Scene-only resource controller for a shared workspace shell."""

    def __init__(self, host, root, surface=None, auto_load_versions=True):
        super().__init__(host)
        _bind_resource_center(self, root, host, surface if surface is not None else host,
                              auto_load_versions)


# Compatibility exports; rules are owned by the resource domain.
from launcher_app.resources.resource_compatibility import LOADER_NAMES, _PREFERRED, _version_key, format_compatibility


def __getattr__(name):
    # Legacy QQuickWidget wrappers; production uses ResourceCenterScene.
    if name not in ("PopupCard", "ResourceCenter"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_window import QuickWindow

    class PopupCard(QuickWindow):
        """Native popup positioning with a single Qt Quick target list and backdrop."""
        closed = Signal()

        def __init__(self, parent=None):
            from PySide6.QtGui import QImage
            super().__init__("ResourceTargets.qml", dict(folderLabel=t("NONE_PICK_FOLDER")), parent)
            self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
            self._wallpaper = _PopupWallpaper(self.quickWindow().contentItem())
            self._wallpaper.image = QImage()
            self._wallpaper.setZ(-1)

        def set_shared_view(self, scaled, vx, vy, mask=0.6):
            from PySide6.QtGui import QImage
            from launcher_app.ui.ui_background import mask_color
            layer = self._wallpaper
            layer.image = scaled.toImage() if scaled is not None else QImage()
            layer.x_offset, layer.y_offset = int(vx), int(vy)
            layer.tint = mask_color()
            layer.tint.setAlphaF(max(0.0, min(1.0, mask)))
            layer.setSize(self.size().toSizeF())
            layer.update()

        def closeEvent(self, event):
            self.closed.emit()
            super().closeEvent(event)

    class ResourceCenter(ResourceCenterController, QuickWindow):
        """下载新资源:左侧可折叠菜单 + 右侧分类面板(首页/实例/Mod/光影/数据包/资源包)。"""

        def __init__(self, parent=None, *, auto_load_versions: bool = True):
            super().__init__("ResourceCenter.qml", {"entries": [], "active": -1}, parent)
            _bind_resource_center(self, self.rootObject(), self, self, auto_load_versions)
    globals()["PopupCard"] = PopupCard
    globals()["ResourceCenter"] = ResourceCenter
    return globals()[name]
