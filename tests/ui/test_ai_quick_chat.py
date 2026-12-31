import json
from pathlib import Path

from PySide6.QtCore import QObject, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from launcher_app.ai.assistant_ui import _ChatInput
from launcher_app.ai.chat_view import ChatEntry, ChatView


def test_compact_chat_layout_and_visual_artifacts(qtbot, qapp, request):
    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    composer = _ChatInput(view)
    view.resize(480, 640)
    view.show()
    QTest.qWait(120)

    transcript = view.form
    input_area = composer.area
    colors = view.rootObject().property("colors")
    assert colors["chat_panel"] == colors["wallpaper_panel"]
    assert view.tools.property("actions").toVariant() == []
    assert view.tools.property("height") == 0
    assert input_area.property("height") == 100 + input_area.property("extraHeight")
    assert transcript.property("height") > 400
    assert input_area.property("y") >= transcript.property("y") + transcript.property("height")

    folder = Path(request.config.getoption("--ui-artifacts")) / "chat-layout"
    folder.mkdir(parents=True, exist_ok=True)
    assert view.grab().save(str(folder / "initial.png"))

    view.set_entries([
        ChatEntry("system", "AI 助手就绪。选中实例后提问。"),
        ChatEntry("user", "帮我检查这个实例的 Mod。"),
        ChatEntry("ai", "可以。我先读取实例信息和 Mod 清单，再检查客户端与服务端差异。"),
    ])
    QTest.qWait(120)
    assert view.grab().save(str(folder / "messages.png"))
    (folder / "geometry.json").write_text(json.dumps({
        "width": view.width(),
        "height": view.height(),
        "transcriptHeight": transcript.property("height"),
        "inputHeight": input_area.property("height"),
    }, indent=2), encoding="utf-8")


def test_shared_history_uses_native_rows_and_preserves_selection(qtbot, qapp, request):
    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    view.resize(420, 200)
    view.show()
    entries = [ChatEntry("amcl", "Session ready"), ChatEntry("user", "Hello")]
    view.set_entries(entries)
    qapp.processEvents()
    root = view.form
    scroll = root.findChild(QObject, "transcriptScroll")
    assert scroll.property("count") == 2
    assert root.findChild(QObject, "chatText") is None
    assert scroll.messageAt(0).property("kind") == "amcl"
    root.selectAll()
    selection = root.property("selection")
    assert "Session ready" in selection and "Hello" in selection
    assert scroll.messageAt(0).property("hasSelection")
    root.copySelection()
    assert qapp.clipboard().text() == selection
    qapp.clipboard().clear()
    view.set_entries(entries)
    assert root.property("selection") == selection
    root.setProperty("showWelcome", True)
    assert not scroll.isVisible()
    root.setProperty("showWelcome", False)
    assert scroll.isVisible()
    entries.extend(ChatEntry("user", str(i)) for i in range(60))
    view.set_entries(entries)
    QTest.qWait(30)
    assert scroll.property("contentY") > 0
    scroll.setProperty("contentY", 40)
    qapp.processEvents()
    view.set_entries(entries + [ChatEntry("ai", "Latest")])
    qapp.processEvents()
    assert scroll.property("contentY") == 40


def test_native_message_actions_and_streaming_delegate(qtbot, qapp, request):
    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    view.resize(520, 420)
    view.show()
    entries = [ChatEntry("ai", "first\nsecond"),
               ChatEntry("tool", tool_id=4, name="list_mods", result="a.jar"),
               ChatEntry("table", columns=["Mod"], rows=[["create"]])]
    view.set_entries(entries, tool_level={4: 1}.get, expanded_ai={0})
    qapp.processEvents()
    scroll = view.form.findChild(QObject, "transcriptScroll")
    scroll.forceLayout()
    first = scroll.messageAt(0)
    assert first.property("action") == "ai:0"
    assert first.property("actionText") == "[展开]"
    links = []
    view.form.linkChosen.connect(lambda url: links.append(url.toString()))
    first.findChild(QObject, "messageAction").click()
    assert links == ["ai:0"]

    stable = scroll.messageAt(1)
    view.set_entries(entries[:2] + [ChatEntry("ai", "streaming")],
                     tool_level={4: 1}.get)
    qapp.processEvents()
    scroll.forceLayout()
    assert scroll.messageAt(1) is stable
    assert scroll.property("count") == 3


def test_question_free_text_and_reset(qtbot, request):
    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    panel = _ChatInput(view)
    view.resize(360, 100)
    replies = []
    view.show()
    panel.setText("unsent draft")
    collapsed_height = panel.area.property("extraHeight")
    panel.questionSubmitted.connect(replies.append)
    panel.show_question("First", ["one", "two"])
    root = panel.question
    field = root.findChild(QObject, "extra")
    field.setProperty("text", "  extra  ")
    QTest.keyClick(view, Qt.Key_Return)
    assert replies == [["extra"]]
    panel.show_question("Next", [])
    root.finish()
    assert replies[-1] == []
    assert panel.area.property("extraHeight") > collapsed_height
    panel.hide_question()
    assert panel.area.property("extraHeight") == collapsed_height and panel.text() == "unsent draft"
    panel.area.setProperty("skinEditor", True)
    assert panel.area.property("extraHeight") > collapsed_height
    panel.area.setProperty("skinEditor", False)
    assert panel.area.property("extraHeight") == collapsed_height

def test_composer_draft_keys_and_clipboard_image(qtbot, qapp, request):
    from PySide6.QtGui import QImage
    from launcher_app.ai.assistant_ui import _ChatInput

    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    composer = _ChatInput(view)
    view.resize(480, 140)
    view.show()
    qapp.processEvents()
    send = composer.form.findChild(QObject, "send")
    image_tool = composer.form.findChild(QObject, "image")
    assert composer.form.findChild(QObject, "voice") is None
    assert not hasattr(composer, "voiceClicked")
    assert send.property("height") == image_tool.property("height") == 34
    assert send.property("width") >= 32
    composer.setFocus()
    composer.setText("draft")
    sent, images = [], []
    composer.returnPressed.connect(lambda: sent.append(composer.text()))
    composer.imagePasted.connect(images.append)
    composer.set_has_model(False)
    QTest.keyClick(view, Qt.Key_Return)
    assert composer.text() == "draft" and not sent
    composer.set_has_model(True)
    QTest.keyClick(view, Qt.Key_Return)
    assert sent == ["draft"]
    QTest.keyClick(view, Qt.Key_Return, Qt.ShiftModifier)
    assert "\n" in composer.text() and len(sent) == 1
    image = QImage(4, 4, QImage.Format_RGB32)
    image.fill(Qt.red)
    qapp.clipboard().setImage(image)
    try:
        composer.set_vision_enabled(False)
        composer.paste()
        composer.set_vision_enabled(True)
        composer.paste()
        assert len(images) == 1 and images[0].size() == image.size()
    finally:
        qapp.clipboard().clear()

def test_running_composer_stops_without_sending_draft(qtbot, request):
    from launcher_app.ai.assistant_ui import _ChatInput
    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    composer = _ChatInput(view)
    composer.setText("next message")
    composer.set_has_model(False)
    composer.form.setProperty("running", True)
    button = composer.form.findChild(QObject, "stop")
    with qtbot.waitSignal(composer.stopClicked):
        button.click()
    assert composer.text() == "next message"
    composer.form.setProperty("running", False)
    assert composer.form.findChild(QObject, "send") is not None


def test_archive_uses_structured_native_rows_in_narrow_view(qtbot, qapp, request):
    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    view.resize(280, 420)
    view.rootObject().setCurrentIndex(1)
    view.show()
    archive = view.rootObject().findChild(QObject, "archive")
    empty = archive.findChild(QObject, "archiveEmpty")
    restore = archive.findChild(QObject, "archiveRestore")
    remove = archive.findChild(QObject, "archiveDelete")
    assert empty.isVisible() and not restore.property("enabled")

    title = "很长的归档标题 wraps cleanly without exposing its file path"
    archive.replaceRecords([
        {"title": title, "createdAt": "2026-12-14 14:00:00", "count": 12},
        {"title": "第二条会话", "createdAt": "2026-12-13 09:30:00", "count": 3},
    ])
    qapp.processEvents()
    archive_list = archive.findChild(QObject, "archiveList")
    archive_list.forceLayout()
    archive_list.setProperty("currentIndex", 0)
    qtbot.waitUntil(lambda: archive_list.property("currentItem") is not None)
    first = archive_list.property("currentItem")
    assert archive_list.property("count") == 2 and not empty.isVisible()
    assert first.findChild(QObject, "archiveTitle").property("text") == title
    assert first.findChild(QObject, "archiveTitle").property("width") <= archive_list.property("width")
    metadata = first.findChild(QObject, "archiveMetadata").property("text")
    assert "2026-12-14" in metadata and "12" in metadata

    restored = []
    archive.restoreRequested.connect(restored.append)
    first.click()
    assert archive_list.property("currentIndex") == 0
    assert restore.property("enabled") and remove.property("enabled")
    QTest.keyClick(view, Qt.Key_Return)
    assert restored == [0]
    for name in ("archiveSave", "archiveRestore", "archiveDelete"):
        button = archive.findChild(QObject, name)
        assert button.property("x") >= 0
        assert button.property("x") + button.property("width") <= archive.property("width")

    archive.replaceRecords([])
    assert empty.isVisible() and not restore.property("enabled")
    assert archive_list.property("currentIndex") == -1
