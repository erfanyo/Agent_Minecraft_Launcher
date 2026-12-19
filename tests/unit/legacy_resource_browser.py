"""Test-only legacy QWidget ResourceBrowser classes moved out of production."""
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QSplitter, QVBoxLayout, QWidget

from launcher_app.ui import resource_center as _rc

# Preserve the old module globals the legacy class bodies rely on.
globals().update({key: value for key, value in vars(_rc).items() if not key.startswith("__")})


class ResourceBrowser(ResourceBrowserController, QWidget):
    """资源浏览器(Mod / 光影包 / 数据包 / 资源包共用):
    目标实例(可折叠,全局共享) + 筛选 + 搜索(异步) + 结果列表 + 详情面板(版本/加载器/下载)。"""

    favorite_changed = Signal()

    def __init__(self, project_type: str, label: str, sub_dir: str,
                 on_download, get_instance_loader, parent=None, is_modpack: bool = False):
        QWidget.__init__(self, parent)
        ResourceBrowserController.__init__(self, project_type, label, sub_dir,
                                           on_download, get_instance_loader, is_modpack)
        self._build_ui()

    def _build_ui(self):
        # ---- 搜索区 ----
        from launcher_app.ui.workspace.quick_surface import QuickSurface
        search = QuickSurface("ResourceSearch.qml", dict(
            hint=t(f"搜索{self.label},回车确认(如 sodium / 钠 / 名字)", f"Search {self.label}, press Enter..."),
            caption=t('搜索', 'Search')))
        search.setObjectName("resource_search")
        self.search_form = search.rootObject()
        self.search_form.submitted.connect(self.do_search)
        self.sources = [('all', t('全部', 'All')), ('modrinth', 'Modrinth'), ('curseforge', 'CurseForge')]
        self.orders = [('downloads', t('下载量')), ('relevance', t('相关度')), ('updated', t('最近更新'))]
        ordering = QuickSurface('ResourceOrdering.qml', dict(
            sources=[dict(key=k, label=v) for k, v in self.sources],
            orders=[dict(key=k, label=v) for k, v in self.orders],
            labels=dict(source=t('来源', 'Source'), sort=t('排序', 'Sort'), clear=t('清除筛选', 'Clear filters'))))
        ordering.setObjectName('filter_source')
        self.order_form = ordering.rootObject()
        self.order_form.clearFilters.connect(self._clear_search_filters)

        # 标签(分类)多级菜单:替代以前"手输标签"。点开是一棵分组菜单,可多选。
        self._selected_tags = set()
        self.game_versions = ['']
        self.loader_values = [None, 'fabric', 'forge', 'neoforge', 'quilt']
        self.constraints_surface = QuickSurface('ResourceConstraints.qml', dict(
            groups=[dict(title=t(title), tags=tags) for title, tags in _tag_groups(self.project_type)],
            loaders=[t('任意', 'Any'), 'Fabric', 'Forge', 'NeoForge', 'Quilt'],
            loaderEnabled=self.project_type in ('mod', 'modpack'), labels=dict(any=t('任意', 'Any'),
                tags=t('标签'), clear=t('CLEAR_ALL_TAGS'), version=t('版本'), loader=t('加载器'))))
        self.constraints = self.constraints_surface.rootObject()
        self.constraints.changed.connect(self._on_search_filter_changed)
        self.constraints.toggleTag.connect(self._on_tag_toggled)
        self.constraints.clearTags.connect(self._clear_tags)
        self._build_tag_menu()
        control_height = max(36, self.fontMetrics().height() + 16)

        # ---- 目标实例(折叠):装到哪个实例的对应目录(全局共享) ----
        self.inst_cards_toggle = QuickSurface('ActionButton.qml', dict(text=t('▸ 目标实例: 未选择')))
        self.target_button = self.inst_cards_toggle.rootObject()
        self.target_button.clicked.connect(self._toggle_cards)
        set_style(self.inst_cards_toggle, card_btn_style)
        self.instances = []
        self.cards_scroll = PopupCard(self)
        self.targets = self.cards_scroll.rootObject()
        self.targets.choose.connect(self._choose_target)
        self.cards_scroll.ai_pin_provider = self._pin_target
        self.cards_scroll.resize(380, 100)

        # ---- 筛选(游戏版本 + 加载器)——全局一套,移到底部「版本与下载」展开区;
        #      不再用独立的 filter_version/filter_loader(方案一:与下载参数合一) ----
        # (原 filter_version/filter_loader 移除;全局筛选 = 底部 gv_combo/loader_combo)

        # ---- 结果列表 + 详情面板 ----
        from launcher_app.ui.resource_results import ResourceResults
        self.result_list = ResourceResults()
        self.result_list.ai_pin_provider = self._pin_resource
        self.result_list.currentItemChanged.connect(self._on_selected)
        self.result_list.form.offsetChanged.connect(self._on_icon_visibility)
        self.result_list.form.maxOffsetChanged.connect(self._on_icon_visibility)
        self.result_list.form.offsetChanged.connect(self._maybe_load_more)

        self.description = QuickSurface('ResourceDescription.qml', dict(labels=dict(
            original=t('原文'), translation=t('译文'), compat=t('兼容与依赖'),
            less=t('收起依赖详情'), more=t('查看依赖详情'))))
        self.desc = self.description.rootObject()
        self.desc.openLink.connect(self._open_mcmod_link)
        self.desc.translate.connect(lambda: self._start_desc_translation(self._current or {}, manual=True))
        self.desc.reset(t("SELECT_A_PROJECT_ON_THE_LEFT"))
        # ---- 全局版本/加载器(方案一:搜索筛选 + 下载默认合一,底部卡显示) ----
        # 游戏版本用版本树(按大版本分组,点大版本自动选推荐版),不再是可编辑下拉。
        self.ver_combo = QuickSurface('ResourceFileChoice.qml', {})
        self.file_choice = self.ver_combo.rootObject()
        self.file_records = []
        self.file_loaders = [None]
        self.file_versions = [None]
        self.dl_btn = QuickSurface('ActionButton.qml', dict(text=t('DOWNLOAD'), primary=True))
        self.dl_btn.rootObject().clicked.connect(self._download)
        self.dl_btn.setEnabled(False)
        self.file_choice.activated.connect(self._file_selected)

        # 顶部筛选项目，详情面板选择具体文件并执行下载。
        self.split = QSplitter(Qt.Orientation.Horizontal)
        self.split.addWidget(self.result_list)
        self.detail_column = QWidget()
        self.detail_column.setObjectName('resource_detail')
        self.detail_column.setMinimumWidth(260)
        self.detail_column.setMaximumWidth(500)
        set_style(self.detail_column, lambda: f"QWidget#resource_detail {{ border: 1px solid {current_color('panel_border')};"
                  f" border-radius: 12px; background: transparent; }}")
        detail_layout = QVBoxLayout(self.detail_column)
        detail_layout.setContentsMargins(14, 14, 14, 14)
        detail_layout.setSpacing(0)
        detail_layout.addWidget(self.description, 1)
        self.split.addWidget(self.detail_column)
        self.split.setChildrenCollapsible(False)
        self.split.setSizes([440, 280])   # 列表更宽,右窄条更窄

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        if self.is_modpack:
            # 整合包=一键全集:下载后作为「新实例」导入,无需选目标实例/目录
            self.modpack_hint = self._notice(t("选择整合包，在详情中选择文件版本并下载为新实例", "Choose a modpack and file version to install as a new instance"))
            layout.addWidget(self.modpack_hint)
        search.setFixedHeight(control_height)
        layout.addWidget(search)
        filters = QWidget()
        filters.setObjectName('resource_filters')
        set_style(filters, lambda: 'QWidget#resource_filters {' + panel_style() +
                  '} QLabel { background: transparent; border: none; color: ' + text_color() + '; }')
        grid = QGridLayout(filters)
        grid.setContentsMargins(12, 10, 12, 10)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        ordering.setFixedHeight(control_height)
        grid.addWidget(ordering, 0, 0, 1, 6)
        self.constraints_surface.setFixedHeight(control_height)
        grid.addWidget(self.constraints_surface, 1, 0, 1, 6)
        layout.addWidget(filters)
        status = self._notice(t("选择目标实例后，将自动更新兼容资源"), retryText=t("重试"))
        self.search_state = status.rootObject()
        self.search_state.retry.connect(self.do_search)
        layout.addWidget(status)
        layout.addWidget(self.split, 1)
        self._build_detail_downloads()

        # 切换排序时,若处于默认浏览(空关键词)则重新拉取
        self.order_form.sourceIndexChanged.connect(self._on_source_changed)
        self.order_form.sortIndexChanged.connect(self._on_sort_changed)

    def _notice(self, caption, **properties):
        from launcher_app.ui.workspace.quick_surface import QuickSurface
        surface = QuickSurface("ResourceNotice.qml", {"caption": caption, **properties})
        root = surface.rootObject()
        def fit():
            surface.setFixedHeight(max(1, round(root.implicitHeight())))
        root.implicitHeightChanged.connect(fit)
        fit()
        return surface

    def _build_detail_downloads(self):
        self.download_section = QWidget(self.detail_column)
        self.download_section.setObjectName('resource_download_section')
        set_style(self.download_section, lambda: f'QWidget#resource_download_section {{ border: none;'
                  f' border-top: 1px solid {current_color("panel_border")}; background: transparent; }}'
                  f'QLabel {{ color: {text_color()}; border: none; background: transparent; }}')
        policy = self.download_section.sizePolicy()
        policy.setHorizontalPolicy(type(policy).Policy.Preferred)
        policy.setVerticalPolicy(type(policy).Policy.Fixed)
        self.download_section.setSizePolicy(policy)
        section = QVBoxLayout(self.download_section)
        section.setContentsMargins(0, 12, 0, 0)
        section.setSpacing(8)
        from launcher_app.ui.workspace.quick_surface import QuickSurface
        filters = QuickSurface('ResourceFileFilters.qml', dict(labels=dict(
            loader=t('加载器', 'Loader'), version=t('版本', 'Version'), all=t('全部', 'All'))))
        self.file_filters = filters.rootObject()
        self.file_filters.changed.connect(lambda: self._render_versions(preserve_selection=True))
        filters.setFixedHeight(max(74, self.fontMetrics().height() * 2 + 42))
        section.addWidget(filters)
        section.addWidget(self.ver_combo)
        section.addWidget(self.inst_cards_toggle)
        self.inst_cards_toggle.setVisible(not self.is_modpack)
        self.inst_popup = self.cards_scroll
        self.inst_popup.setObjectName("inst_popup")
        self.inst_popup.setMinimumWidth(320)
        self.inst_popup.setMaximumWidth(600)
        self.inst_popup.hide()
        self.inst_popup.closed.connect(self._on_popup_closed_autoclose)
        self.fav_btn = QuickSurface('ResourceFavorite.qml', dict(text='☆',
            hint=t('收藏资源', 'Favorite resource'), versionLabel=t('＋ 收藏当前版本')))
        self.favorite_button = self.fav_btn.rootObject()
        self.favorite_button.clicked.connect(self._fav_current)
        self.favorite_button.favoriteVersion.connect(self._fav_selected_version)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addWidget(self.fav_btn)
        actions.addWidget(self.dl_btn, 1)
        section.addLayout(actions)
        height = max(36, self.fontMetrics().height() + 16)
        for control in (self.ver_combo, self.inst_cards_toggle, self.fav_btn, self.dl_btn):
            control.setFixedHeight(height)
            control.setFont(self.font())
        self.fav_btn.setFixedWidth(height)
        self.download_warning = self._notice("", warning=True)
        self.download_warning.hide()
        section.addWidget(self.download_warning)
        self.detail_column.layout().addWidget(self.download_section)
        self.download_section.hide()
        self._sync_target_ui()

    def _toggle_cards(self):
        """点目标实例按钮:打开/收起悬浮层。"""
        if self.inst_popup.isVisible():
            self._close_inst_popup()
            return
        if time.time() - getattr(self, "_cards_last_closed", 0) < 0.3:
            return   # 刚被点外部自动关闭:这次点击不重复打开
        self.target_button.setProperty('text', "▾ " + self.target_button.property('text')[2:])
        self.inst_popup.resize(max(380, self.inst_cards_toggle.width()), self.cards_scroll.height())
        self._popup_above(self.inst_popup, self.inst_cards_toggle)
        self._apply_shared_wallpaper(self.inst_popup)
        self.inst_popup.show()
        self.inst_popup.raise_()

    def _popup_above(self, popup, anchor):
        """把浮窗放在 anchor 附近,并限制在当前屏幕可用区域内。"""
        g = anchor.mapToGlobal(anchor.rect().topLeft())
        screen = QGuiApplication.screenAt(g) or QGuiApplication.primaryScreen()
        available = screen.availableGeometry() if screen else self.window().geometry()
        popup.setMaximumWidth(max(280, available.width() - 24))
        if popup.width() > available.width() - 24:
            popup.resize(available.width() - 24, popup.height())
        # 优先放在按钮上方；若上方空间不足，则放在下方，并让列表区滚动。
        above = g.y() - available.top() - 12
        below = available.bottom() - (g.y() + anchor.height()) - 12
        room = max(above, below)
        max_height = max(120, min(420, room))
        if popup.height() > max_height:
            popup.resize(popup.width(), max_height)
        x = max(available.left() + 12, min(g.x(), available.right() - popup.width() - 12))
        if above >= popup.height() or above >= below:
            y = g.y() - popup.height()
        else:
            y = g.y() + anchor.height()
        y = max(available.top() + 12, min(y, available.bottom() - popup.height() - 12))
        popup.move(x, y)

    def _apply_shared_wallpaper(self, popup):
        """把主窗共享壁纸片段同步给弹层(按相对中央区位置),壁纸透出。"""
        if not hasattr(popup, "set_shared_view"):
            return
        win = self.window()
        cg = getattr(win, "_background", None)
        scaled = getattr(win, "_wallpaper_scaled", None)
        if popup is None or cg is None or scaled is None:
            popup.set_shared_view(None, 0, 0, 0.6)
            return
        ox = getattr(win, "_wallpaper_ox", 0)
        oy = getattr(win, "_wallpaper_oy", 0)
        mask = getattr(win, "_wallpaper_mask", 0.6)
        dg = popup.mapToGlobal(popup.rect().topLeft())
        cgt = cg.mapToGlobal(cg.rect().topLeft())
        popup.set_shared_view(scaled, ox + dg.x() - cgt.x(), oy + dg.y() - cgt.y(), mask)

    def _row(self, *widgets):
        r = QHBoxLayout()
        for w in widgets:
            r.addWidget(w, 1)
        return r

class FavoriteBrowser(ResourceBrowser):
    """Reuse the resource list/detail/download layout; hydrate bookmarks on selection."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        layout = self.layout()
        def hide_item(item):
            if item.widget():
                item.widget().hide()
            elif item.layout():
                nested = item.layout()
                for index in range(nested.count()):
                    hide_item(nested.itemAt(index))
        while layout.count():
            item = layout.takeAt(0)
            if item.widget() is not self.split:
                hide_item(item)
        layout.addWidget(self.split, 1)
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
            hit = dict(modrinth.get_project(reference.get('project_id') or bookmark['slug']), source='modrinth')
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
            super(FavoriteBrowser, self)._on_selected(current, previous)
        if bookmark.get('_favorite_loaded'):
            done(bookmark)
        else:
            self._async(('favorite-project', source, slug, generation), fetch, done, cache=False)
