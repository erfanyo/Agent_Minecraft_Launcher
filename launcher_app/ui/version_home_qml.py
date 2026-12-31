"""Shared Qt Quick home page for the client/server launcher workspace."""
from PySide6.QtCore import QObject, QPoint, QPointF, Signal

from launcher_app.core.i18n import t
from launcher_app.ui.workspace.instance_catalog import InstanceCatalog
from launcher_app.ui.workspace.instance_library import (
    InstanceLibraryController, InstanceRows,
)
from launcher_app.ui.workspace.selection_card import InstanceSettingsCardController
from launcher_app.ui.version_home import AccountSurfaceController, VersionHomeController
from launcher_app.servers.server_center import server_workspace_labels
from launcher_app.servers.server_center_qml import ServerWorkspaceQml


class _AccountSignals(QObject):
    changed = Signal()
    open_settings_requested = Signal()
    _avatar_ready = Signal(str, bytes)


class _AccountCardQml(AccountSurfaceController):
    def __init__(self, form, host):
        self.form = form
        self.host = host
        self._bridge = _AccountSignals(host)
        self.changed = self._bridge.changed
        self.open_settings_requested = self._bridge.open_settings_requested
        self._avatar_ready = self._bridge._avatar_ready
        self.bind_account(form)

    def window(self):
        return self.host.window()


class _SelectionSignals(QObject):
    clicked = Signal()


class _SelectionCardQml(InstanceSettingsCardController):
    def __init__(self, form, host):
        self.form = form
        self._bridge = _SelectionSignals(host)
        self.clicked = self._bridge.clicked
        form.inspect.connect(self.clicked.emit)
        self.set_client_mode(None)

    def rootObject(self):
        return self.form

    def setToolTip(self, text):
        self._tooltip = text


class _HomeActionQml(QObject):
    clicked = Signal()
    more_requested = Signal(QPoint)
    commandChosen = Signal(str)

    def __init__(self, form, host):
        super().__init__(host)
        self.form = form
        form.clicked.connect(self.clicked.emit)
        form.commandChosen.connect(self.commandChosen.emit)
        form.moreRequested.connect(self._more_requested)

    def _more_requested(self, x, y):
        global_pos = self.form.mapToGlobal(QPointF(round(x), round(y)))
        self.more_requested.emit(global_pos.toPoint())

    def rootObject(self):
        return self.form

    def setText(self, label):
        self.form.setProperty("text", label)

    def text(self):
        return self.form.property("text")

    def set_menu(self, entries, *, open_on_click=True, arrow="▾"):
        rows = [dict(entry) for entry in (entries or [])]
        self.form.setProperty("menuEntries", rows)
        self.form.setProperty("menuOnClick", bool(rows) and open_on_click)
        self.form.setProperty("moreText", arrow)
        self.form.setProperty("showMore", bool(rows))

    def menu_entries(self):
        return list(self.form.property("menuEntries") or [])

    def choose(self, key):
        return self.form.choose(key)

    def click(self):
        if self.isEnabled():
            self.form.click()

    def setToolTip(self, text):
        self._tooltip = text
        # QML 的悬停提示由 ActionButton.tipText 驱动(统一主题化 AppToolTip)。
        self.form.setProperty("tipText", str(text or ""))

    def setEnabled(self, value):
        self.form.setProperty("enabled", bool(value))

    def isEnabled(self):
        return bool(self.form.property("enabled"))


class _QmlRootProxy:
    def __init__(self, item, surface):
        self._item = item
        self._surface = surface

    def rootObject(self):
        return self._item

    def quickWindow(self):
        method = getattr(self._surface, "quickWindow", None)
        if callable(method):
            return method()
        window = getattr(self._item, "window", None)
        return window() if callable(window) else None

    def __getattr__(self, name):
        return getattr(self._item, name)


class _QmlHomeTabs:
    def __init__(self, owner, root):
        self.owner = owner
        self.root = root
        self._labels = ["", ""]

    def count(self):
        return len(self._labels)

    def currentIndex(self):
        return int(self.root.property("section"))

    def setCurrentIndex(self, index):
        self.root.setProperty("section", int(index))

    def tabText(self, index):
        return self._labels[index] if 0 <= index < len(self._labels) else ""

    def setTabText(self, index, text):
        if 0 <= index < len(self._labels):
            self._labels[index] = text
            self.root.setProperty("sections", list(self._labels))

    def widget(self, index):
        return None

    def currentWidget(self):
        if self.currentIndex() == self.owner._server_tab_index:
            return self.owner.server_center
        return None


class _QmlInstanceLibrary(QObject, InstanceLibraryController):
    menu_requested = Signal(object, QPoint)
    command_requested = Signal(object, str)

    def __init__(self, source, host, root):
        super().__init__(host)
        self.source = source
        self.form = root
        self.rows = InstanceRows(source.model(), self)
        root.setProperty("catalog", self.rows)
        root.selectRow.connect(source.setCurrentRow)
        root.activateRow.connect(self._activate)
        root.menuAt.connect(self._menu)
        root.instanceCommand.connect(self._menu_command)
        root.foldersDropped.connect(self._drop_folders)
        source.currentRowChanged.connect(self.sync_selection)
        self._menu_instance = None
        self.ai_pin_provider = None

    def rootObject(self):
        return self.form

    def mapToGlobal(self, point):
        result = self.form.mapToGlobal(QPointF(point))
        return result.toPoint()

    def mapFromGlobal(self, point):
        result = self.form.mapFromGlobal(QPointF(point))
        return result.toPoint()

    def setFocus(self):
        self.form.forceActiveFocus()


def _bind_version_home(controller, root, host, surface):
    """Bind the home controller to an existing VersionHome.qml root."""
    controller.host = host
    controller._root = root
    controller.surface = surface if surface is not None else host
    controller._right_panel = controller.surface
    controller._server_mode = False
    controller._smart_import_enabled = False
    controller._version_tab_index = 0
    controller._server_tab_index = 1

    def child(name):
        item = root.findChild(QObject, name)
        if item is None:
            raise RuntimeError(f"我的实例页缺少控件: {name}")
        return item

    controller.login_card = _AccountCardQml(child("account_card"), host)
    controller.login_card.changed.connect(controller.login_changed.emit)
    controller.login_card.open_settings_requested.connect(controller.open_settings_requested.emit)

    controller.inst_card = _SelectionCardQml(child("instance_card"), host)
    controller.inst_card.clicked.connect(controller.instance_details_requested.emit)

    controller.details_btn = _HomeActionQml(child("details_action"), host)
    controller.details_btn.setText(t("实例详情"))
    controller.details_btn.setToolTip(t('查看当前实例/服务端的详细信息、Mod、配置与日志'))
    controller.details_btn.clicked.connect(controller.instance_details_requested.emit)

    controller.import_btn = _HomeActionQml(child("import_action"), host)
    controller.import_btn.clicked.connect(controller._on_import_primary)
    controller.import_btn.commandChosen.connect(controller._on_import_command)

    controller.config_btn = _HomeActionQml(child("config_action"), host)
    controller.config_btn.commandChosen.connect(controller._on_config_command)

    controller.launch_btn = _HomeActionQml(child("launch_action"), host)
    controller.launch_btn.clicked.connect(controller._on_primary_launch)
    controller.launch_btn.commandChosen.connect(controller._on_launch_command)

    controller.storage_selector = _QmlRootProxy(child("storage_selector"), controller.surface)
    storage = child("storage_selector")
    storage.selected.connect(controller._on_game_dir_changed)
    storage.removeRequested.connect(controller._request_remove_game_dir)
    root.storageRemoveConfirmed.connect(lambda: controller._remove_game_dir(confirm=False))
    storage.sectionRequested.connect(controller._on_section_requested)
    controller._fill_game_dir_combo()

    controller.instance_list = InstanceCatalog(controller)
    controller.instance_list.ai_pin_provider = controller._pin_instance
    controller.instance_list.currentItemChanged.connect(controller._on_selection_changed)
    controller.instance_list.itemActivated.connect(controller._launch_current_via_key)
    controller.library_view = _QmlInstanceLibrary(
        controller.instance_list, controller, child("instance_library"))
    controller.library_view.ai_pin_provider = controller._pin_instance

    controller.server_center = ServerWorkspaceQml(host, child("server_workspace"))
    controller.tabs = _QmlHomeTabs(controller, root)
    controller._fill_tab_labels()

    controller.server_center.count_changed.connect(controller._set_server_count)
    controller.server_center.selection_changed.connect(controller._on_server_selection_changed)
    controller.server_center.details_requested.connect(controller.instance_details_requested.emit)
    controller.server_center.running_changed.connect(
        lambda _: controller._update_server_launch_button())

    root.sectionPicked.connect(controller._on_section_changed)
    root.launchConfirmed.connect(controller._confirm_extra_launch)
    root.instanceConfirmConfirmed.connect(controller._confirm_instance_action)
    root.serverConfirmConfirmed.connect(controller._confirm_server_force_stop_ui)
    root.setupConfirmConfirmed.connect(controller._confirm_command_setup_ui)
    root.instanceRenameConfirmed.connect(controller._confirm_instance_rename_ui)
    root.cloudLinkConfirmed.connect(controller._confirm_cloud_link_ui)
    root.packImportTextConfirmed.connect(controller._confirm_pack_import_text_ui)
    root.packImportChoiceChosen.connect(controller._confirm_pack_import_choice_ui)
    root.serverPromptTextConfirmed.connect(controller._confirm_server_prompt_text_ui)
    root.serverPromptChoiceChosen.connect(controller._confirm_server_prompt_choice_ui)
    root.importReviewConfirmed.connect(controller._confirm_import_review_ui)
    root.smartSourceChoiceChosen.connect(controller._confirm_smart_source_choice_ui)
    root.systemConfirmDecided.connect(controller._confirm_system_confirm_ui)
    root.systemChoiceChosen.connect(controller._confirm_system_choice_ui)
    controller._set_client_mode()
    controller._on_selection_changed(None, None)
    controller._on_home_tab_changed(0)


class VersionHomeSceneMixin(VersionHomeController):
    def _fill_tab_labels(self):
        self.tabs._labels = [t("客户端"), t("服务端")]
        self.tabs.root.setProperty("sections", list(self.tabs._labels))
        self.set_instance_count(0)
        self._set_server_count(len(self.server_center.servers))

    def _on_section_requested(self, index):
        self._root.setProperty("section", int(index))

    def _on_section_changed(self, index):
        self._on_home_tab_changed(int(index))

    def _confirm_extra_launch(self):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("launchConfirmPending", False)
        self.launch_confirmed.emit()

    def _confirm_instance_action(self):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("instanceConfirmPending", False)
        self.instance_action_confirmed.emit()

    def _confirm_server_force_stop_ui(self):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("serverConfirmPending", False)
        self.server_force_stop_confirmed.emit()

    def _confirm_command_setup_ui(self):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("setupConfirmPending", False)
        self.command_setup_confirmed.emit()

    def _confirm_instance_rename_ui(self, name):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("renamePending", False)
        self.instance_rename_confirmed.emit(str(name or ""))

    def _confirm_cloud_link_ui(self, text):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("cloudLinkPending", False)
        self.cloud_link_confirmed.emit(str(text or ""))

    def _confirm_pack_import_text_ui(self, value):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("packImportTextPending", False)
        self.pack_import_text_confirmed.emit(str(value or ""))

    def _confirm_pack_import_choice_ui(self, key):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("packImportChoicePending", False)
        self.pack_import_choice_chosen.emit(str(key or ""))

    def _confirm_server_prompt_text_ui(self, value):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("serverPromptTextPending", False)
        self.server_prompt_text_confirmed.emit(str(value or ""))

    def _confirm_server_prompt_choice_ui(self, key):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("serverPromptChoicePending", False)
        self.server_prompt_choice_chosen.emit(str(key or ""))

    def _confirm_import_review_ui(self):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("importReviewPending", False)
        self.import_review_confirmed.emit()

    def _confirm_smart_source_choice_ui(self, key):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("smartSourceChoicePending", False)
        self.smart_source_choice_chosen.emit(str(key or ""))

    def _confirm_system_confirm_ui(self, accepted, option_checked=False):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("systemConfirmPending", False)
        self.system_confirm_decided.emit(bool(accepted), bool(option_checked))

    def _confirm_system_choice_ui(self, key):
        root = getattr(self, "_root", None)
        if root is not None:
            root.setProperty("systemChoicePending", False)
        self.system_choice_chosen.emit(str(key or ""))


def version_home_properties():
    return {
        "accountLabels": AccountSurfaceController.account_labels(),
        "storageLabels": {"caption": t("存储路径:"), "remove": t('移除路径…'),
                          "removeConfirm": t('移除'), "removeCancel": t('取消')},
        "launchLabels": {"continueLabel": t('继续启动'), "cancelLabel": t('取消'),
                         "deleteLabel": t('删除'), "forceStopLabel": t('强制结束'),
                         "renameConfirm": t('确定'), "importConfirm": t('确认导入')},
        "serverLabels": server_workspace_labels(),
        "emptyText": t("VERSION_HOME_NO_INSTANCE_SELECTED"),
    }


class VersionHomeScene(VersionHomeSceneMixin, QObject):
    """Scene-only home controller for a shared workspace shell."""

    open_instance_manager_requested = Signal(object)
    open_settings_requested = Signal()
    login_changed = Signal()
    one_click_config_requested = Signal(str)
    import_modpack_requested = Signal()
    import_cloud_requested = Signal()
    open_resources_requested = Signal(int)
    tutorial_requested = Signal()
    instance_selected = Signal(object)
    refresh_requested = Signal()
    launch_requested = Signal(object)
    instance_details_requested = Signal()
    smart_import_requested = Signal(str)
    launch_confirmed = Signal()
    instance_action_confirmed = Signal()
    server_force_stop_confirmed = Signal()
    command_setup_confirmed = Signal()
    instance_rename_confirmed = Signal(str)
    cloud_link_confirmed = Signal(str)
    pack_import_text_confirmed = Signal(str)
    pack_import_choice_chosen = Signal(str)
    server_prompt_text_confirmed = Signal(str)
    server_prompt_choice_chosen = Signal(str)
    import_review_confirmed = Signal()
    smart_source_choice_chosen = Signal(str)
    system_confirm_decided = Signal(bool, bool)
    system_choice_chosen = Signal(str)

    def __init__(self, host, root, surface=None):
        super().__init__(host)
        _bind_version_home(self, root, host, surface)




def __getattr__(name):
    # Legacy QQuickWidget wrapper; production uses VersionHomeScene in the shared shell.
    if name != "VersionHomeQml":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_window import QuickWindow

    class VersionHomeQml(VersionHomeSceneMixin, QuickWindow):
        """Home page rendered by the shared VersionHome.qml scene."""

        open_instance_manager_requested = Signal(object)
        open_settings_requested = Signal()
        login_changed = Signal()
        one_click_config_requested = Signal(str)
        import_modpack_requested = Signal()
        import_cloud_requested = Signal()
        open_resources_requested = Signal(int)
        tutorial_requested = Signal()
        instance_selected = Signal(object)
        refresh_requested = Signal()
        launch_requested = Signal(object)
        instance_details_requested = Signal()
        smart_import_requested = Signal(str)
        launch_confirmed = Signal()
        instance_action_confirmed = Signal()
        server_force_stop_confirmed = Signal()
        command_setup_confirmed = Signal()
        instance_rename_confirmed = Signal(str)
        cloud_link_confirmed = Signal(str)
        pack_import_text_confirmed = Signal(str)
        pack_import_choice_chosen = Signal(str)
        server_prompt_text_confirmed = Signal(str)
        server_prompt_choice_chosen = Signal(str)
        import_review_confirmed = Signal()
        smart_source_choice_chosen = Signal(str)
        system_confirm_decided = Signal(bool, bool)
        system_choice_chosen = Signal(str)

        def __init__(self, parent=None):
            super().__init__("VersionHome.qml", version_home_properties(), parent)
            _bind_version_home(self, self.rootObject(), self, self)
    globals()["VersionHomeQml"] = VersionHomeQml
    return VersionHomeQml
