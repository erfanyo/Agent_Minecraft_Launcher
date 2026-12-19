"""Regression tests for native-chat session controls with isolated archives."""
from types import SimpleNamespace

import pytest

from tests.unit.legacy_ai_dock import AIChatDock
from launcher_app.ai.chat_view import ChatEntry


class SignalProbe:
    def __init__(self):
        self.calls = 0

    def emit(self):
        self.calls += 1


class InputProbe:
    def __init__(self):
        self.value = "未发送草稿"
        self.focused = False

    def clear(self):
        self.value = ""

    def setFocus(self):
        self.focused = True


class TabsProbe:
    def __init__(self):
        self.index = 1

    def setCurrentIndex(self, index):
        self.index = index


class ArchiveProbe:
    def __init__(self):
        self.rows = None

    def replaceRecords(self, rows):
        self.rows = list(rows)


class ItemProbe:
    def __init__(self, value):
        self.value = value

    def data(self, _role):
        return self.value


class InstanceListProbe:
    def __init__(self):
        self.items = [ItemProbe({"id": "first"}), ItemProbe({"id": "second"})]
        self.current = self.items[0]

    def count(self):
        return len(self.items)

    def item(self, index):
        return self.items[index]

    def currentItem(self):
        return self.current

    def setCurrentItem(self, item):
        self.current = item

    def setCurrentRow(self, row):
        self.current = self.items[row] if row >= 0 else None


@pytest.fixture
def archive_dir(tmp_path, monkeypatch):
    import launcher_app.ai.chat_archive as archive

    monkeypatch.setattr(archive, "ARCHIVE_DIR", str(tmp_path))
    monkeypatch.setattr("launcher_app.ai.assistant.inline_notice", lambda *args, **kwargs: None)
    return tmp_path


@pytest.fixture
def dock():
    instance_list = InstanceListProbe()
    probe = SimpleNamespace(
        main=SimpleNamespace(instance_list=instance_list),
        _chat_messages=[{"role": "user", "content": "保留问题"}],
        _entries=[ChatEntry("user", "保留问题"), ChatEntry("ai", "保留回答")],
        _session_instance_id="second",
        _session_dirty=True,
        _agent_running=False,
        _focus_show_history=True,
        _tool_expand_levels={4: 2},
        _expanded_ai={1},
        _archive_records=[],
        archive_form=ArchiveProbe(),
        archive_changed=SignalProbe(),
        conversation_changed=SignalProbe(),
        input=InputProbe(),
        tabs=TabsProbe(),
        renders=0,
    )
    probe._render_all = lambda: setattr(probe, "renders", probe.renders + 1)
    probe.save_current_session = lambda **kwargs: AIChatDock.save_current_session(probe, **kwargs)
    probe._refresh_archive_list = lambda: AIChatDock._refresh_archive_list(probe)

    def append_system(text):
        probe._entries.append(ChatEntry("system", text))
        probe._render_all()

    probe._append_system = append_system
    return probe


def test_save_restore_recovers_messages_instance_page_and_focus(archive_dir, dock):
    assert AIChatDock.save_current_session(dock)
    assert len(list(archive_dir.glob("*.json"))) == 1
    assert not dock._session_dirty and dock.archive_changed.calls == 1
    assert len(dock._archive_records) == 1 and len(dock.archive_form.rows) == 1
    row = dock.archive_form.rows[0]
    assert row["title"] == "保留问题" and row["count"] == 2
    assert row["createdAt"] and "path" not in row and "instance_id" not in row
    path = dock._archive_records[0]["path"]

    dock._chat_messages[:] = [{"role": "user", "content": "另一个会话"}]
    dock._entries[:] = [ChatEntry("user", "另一个会话")]
    dock._session_instance_id = "first"
    dock._session_dirty = False
    dock.main.instance_list.setCurrentRow(0)
    dock.tabs.setCurrentIndex(1)
    dock.input.focused = False

    assert AIChatDock.load_session_path(dock, path)
    assert dock._chat_messages == [{"role": "user", "content": "保留问题"}]
    assert [(entry.kind, entry.text) for entry in dock._entries[:2]] == [
        ("user", "保留问题"), ("ai", "保留回答")]
    assert dock._entries[-1].kind == "system"
    assert dock._session_instance_id == "second"
    assert dock.main.instance_list.currentItem().data(None)["id"] == "second"
    assert dock.tabs.index == 0 and dock.input.focused
    assert dock._tool_expand_levels == {} and dock._expanded_ai == set()
    assert not dock._session_dirty and dock.conversation_changed.calls == 1


def test_new_session_archives_dirty_chat_and_clears_transient_state(archive_dir, dock):
    assert AIChatDock.new_session(dock)
    assert len(list(archive_dir.glob("*.json"))) == 1
    assert dock._chat_messages == [] and dock._entries == []
    assert dock._session_instance_id == "" and not dock._session_dirty
    assert dock.input.value == "" and dock.input.focused
    assert dock.tabs.index == 0 and not dock._focus_show_history
    assert dock._tool_expand_levels == {} and dock._expanded_ai == set()
    assert dock.conversation_changed.calls == 1


def test_delete_refreshes_archive_list(archive_dir, dock):
    assert AIChatDock.save_current_session(dock)
    assert len(dock._archive_records) == 1
    AIChatDock._delete_selected(dock, 0)
    assert list(archive_dir.glob("*.json")) == []
    assert dock._archive_records == [] and dock.archive_form.rows == []
    assert dock.archive_changed.calls == 2


def test_running_agent_blocks_new_and_restored_sessions(archive_dir, dock, monkeypatch):
    import launcher_app.ai.chat_archive as archive

    saved = archive.save_session(dock._chat_messages, dock._entries)
    original_messages = list(dock._chat_messages)
    original_entries = list(dock._entries)
    dock._agent_running = True
    notices = []
    monkeypatch.setattr("launcher_app.ai.assistant.inline_notice",
                        lambda *args, **kwargs: notices.append(args))

    assert not AIChatDock.new_session(dock)
    assert not AIChatDock.load_session_path(dock, saved["path"])
    assert dock._chat_messages == original_messages and dock._entries == original_entries
    assert dock.input.value == "未发送草稿" and dock.tabs.index == 1
    assert len(notices) == 2
