"""The shared detail tab follows the selected client or server instance."""
import unittest

from PySide6.QtWidgets import QApplication, QTabWidget, QWidget

_app = QApplication.instance() or QApplication([])

from launcher_app.core.i18n import t
from main import MainWindow


class _Content(QWidget):
    def __init__(self):
        super().__init__()
        self.payload = None

    def set_instance(self, instance, _root):
        self.payload = instance

    def set_server(self, server):
        self.payload = server


class _Home:
    _server_mode = False

    def __init__(self):
        self.instance = None
        self.server_center = self

    def current_instance(self):
        return self.instance

    def selected(self):
        return self.server


class _Host:
    _leave_mode_for_details = MainWindow._leave_mode_for_details
    _sync_details_tab = MainWindow._sync_details_tab
    _show_instance_details = MainWindow._show_instance_details
    _show_server_details = MainWindow._show_server_details

    def __init__(self):
        self.main_tabs = QTabWidget()
        self.main_tabs.addTab(QWidget(), t("MY_INSTANCES"))
        from launcher_app.ui.workspace.quick_surface import QuickSurface
        self.details_placeholder = QuickSurface("DetailsEmpty.qml", {})
        self.instance_details = _Content()
        self.server_details = _Content()
        self.detail_pages = (self.instance_details, self.server_details, self.details_placeholder)
        for page in self.detail_pages:
            self.main_tabs.addTab(page, "")
        self.home_panel = _Home()

    def close(self):
        self.main_tabs.deleteLater()
        QApplication.processEvents()


class DetailsTabTests(unittest.TestCase):
    def setUp(self):
        self.host = _Host()
        self.addCleanup(self.host.close)

    def test_client_and_server_open_as_workspace_pages(self):
        instance = {"id": "client"}
        server = {"id": "server"}
        self.host._show_instance_details(instance)
        self.assertIs(self.host.main_tabs.currentWidget(), self.host.instance_details)
        self.assertIs(self.host.instance_details.payload, instance)
        self.host._show_server_details(server)
        self.assertIs(self.host.main_tabs.currentWidget(), self.host.server_details)
        self.assertIs(self.host.server_details.payload, server)

    def test_updating_details_in_background_keeps_current_page(self):
        home = self.host.main_tabs.currentWidget()
        self.host._show_server_details({"id": "server"}, switch=False)
        self.assertIs(self.host.main_tabs.currentWidget(), home)
        self.assertEqual(self.host.server_details.payload, {"id": "server"})

    def test_empty_selection_shows_help_in_shared_tab(self):
        self.host._sync_details_tab()
        self.assertIs(self.host.main_tabs.currentWidget(), self.host.details_placeholder)
        self.assertIn("实例", self.host.details_placeholder.rootObject().property("message"))
        self.host.home_panel._server_mode = True
        self.host.home_panel.server = None
        self.host._sync_details_tab()
        self.assertIs(self.host.main_tabs.currentWidget(), self.host.details_placeholder)
        self.assertIn("服务端", self.host.details_placeholder.rootObject().property("message"))


if __name__ == "__main__":
    unittest.main()
