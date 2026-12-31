import os

from PySide6.QtCore import QUrl

from launcher_app.ui import file_picker


def test_split_filters_accepts_native_filter_strings():
    assert file_picker._split_filters('图片 (*.png);;所有文件 (*)') == [
        '图片 (*.png)', '所有文件 (*)']
    assert file_picker._split_filters(['A (*.txt)', 'B (*)']) == [
        'A (*.txt)', 'B (*)']
    assert file_picker._split_filters('') == []


def test_pick_file_uses_quick_dialog_and_normalizes_the_chosen_url(monkeypatch, tmp_path):
    from launcher_app.ui.workspace import quick_dialog

    saved = {}

    class Signal:
        def __init__(self):
            self.slots = []

        def connect(self, slot):
            self.slots.append(slot)

        def emit(self, value):
            for slot in list(self.slots):
                slot(value)

    class FakeContent:
        picked = Signal()
        dismiss = Signal()

    chosen = tmp_path / 'picked.png'

    class FakeDialog:
        def __init__(self, parent, component, title, size, properties):
            saved.update(component=component, title=title, size=size,
                         properties=properties)
            self.content = FakeContent()

        def setOpacity(self, _value):
            pass

        def accept(self):
            pass

        def exec(self):
            self.content.picked.emit([QUrl.fromLocalFile(str(chosen))])
            return 1

        def deleteLater(self):
            pass

    monkeypatch.setattr(quick_dialog, 'QuickDialog', FakeDialog)
    monkeypatch.setattr(file_picker, '_owner_window', lambda _parent: object())
    path = file_picker.pick_file(
        None, '选文件', r'C:\tmp', '图片 (*.png);;所有文件 (*)')
    assert path == os.path.normpath(str(chosen))
    assert saved['component'] == 'FilePicker.qml'
    assert saved['properties']['filters'] == ['图片 (*.png)', '所有文件 (*)']
    assert saved['properties']['folderMode'] is False
    assert saved['properties']['multiple'] is False
