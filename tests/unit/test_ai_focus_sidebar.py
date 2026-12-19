from types import SimpleNamespace

from PySide6.QtCore import Qt

from launcher_app.ai.ai_focus_mode import AIFocusSidebarController


def test_ai_sidebar_instance_title_omits_version_and_loader(monkeypatch):
    class Item:
        def data(self, role):
            if role == Qt.ItemDataRole.UserRole:
                return {'id': 'demo', 'name': '我的实例',
                        'label': '我的实例  (fabric ← 1.20.1)'}
            return None

    class Instances:
        def count(self):
            return 1

        def item(self, row):
            return Item()

    class Sessions:
        def __init__(self):
            self.props = {}

        def setProperty(self, name, value):
            self.props[name] = value

    monkeypatch.setattr(
        'launcher_app.ai.chat_archive.list_sessions', lambda: [])
    controller = AIFocusSidebarController()
    controller.launcher = SimpleNamespace(
        instance_list=Instances(), ai_dock=None,
        home_panel=SimpleNamespace(current_instance=lambda: None))
    controller.sessions = Sessions()
    controller._launch_state = 'idle'
    controller.refresh_sessions()
    assert controller.sessions.props['sessions'][0]['title'] == '我的实例'
