"""Test-only legacy ResourceBrowser backed by the production QML browser scene."""
from PySide6.QtCore import QObject, Qt, Signal

from launcher_app.ui import resource_center as _rc

# Preserve the old module globals the legacy class bodies rely on.
globals().update({key: value for key, value in vars(_rc).items() if not key.startswith("__")})

from launcher_app.ui.resource_center import (ResourceBrowserQmlController,
                                             _resource_browser_config, _FavoriteSignalBridge,
                                             _QmlItemProxy)
from launcher_app.ui.workspace.quick_window import QuickWindow
from launcher_app.ui.resource_results import ResourceResultsModel


class ResourceBrowser(ResourceBrowserQmlController, QuickWindow):
    """资源浏览器:复用生产 ResourceBrowserPage.qml 场景与 QML 控制器。"""

    def __init__(self, project_type: str, label: str, sub_dir: str,
                 on_download, get_instance_loader, parent=None, is_modpack: bool = False,
                 favorite_mode: bool = False):
        model = ResourceResultsModel(None)
        QuickWindow.__init__(self, "ResourceBrowserPage.qml", {
            "config": _resource_browser_config(project_type, label, is_modpack, favorite_mode),
            "entries": model.rows,
        }, parent)
        model.setParent(self)
        model.rows.setParent(model)
        bridge = _FavoriteSignalBridge(self)
        ResourceBrowserQmlController.__init__(
            self, project_type, label, sub_dir, on_download, get_instance_loader,
            is_modpack, self.rootObject(), self, self, model, bridge)
        self.constraints_surface = _QmlItemProxy(self.constraints, self)
        self.constraints_surface._parent_proxy = None
        self.ver_combo._parent_proxy = self.download_section
        self.fav_btn._parent_proxy = self.download_section
        self.dl_btn._parent_proxy = self.download_section
        self.detail_column = _QmlItemProxy(self.download_section._item.parentItem(), self)
        self.download_section._parent_proxy = self.detail_column


class FavoriteBrowser(ResourceBrowser):
    """Reuse the resource list/detail/download layout; hydrate bookmarks on selection."""
    def __init__(self, *args, **kwargs):
        kwargs['favorite_mode'] = True
        super().__init__(*args, **kwargs)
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
