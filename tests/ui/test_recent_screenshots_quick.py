"""Embedded recent-screenshot picker: narrow layout, multi-select, cancel, lifecycle."""
import hashlib
import os
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QUrl, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from launcher_app.ai.assistant_ui import ScreenshotPicker, _ChatInput
from launcher_app.ai.chat_view import ChatView
from launcher_app.core.i18n import t


def write_shot(path: Path, color: str) -> None:
    image = QImage(160, 100, QImage.Format.Format_RGB32)
    image.fill(QColor(color))
    assert image.save(str(path))


def make_game(tmp_path: Path):
    game = tmp_path / "game"
    shots = game / "screenshots"
    shots.mkdir(parents=True)
    version = game / "versions" / "demo" / "screenshots"
    version.mkdir(parents=True)
    old = shots / "2026-12-13_21.00.00.png"
    versioned = version / "2026-12-14_23.59.59_long_screenshot_name_for_the_narrow_picker.png"
    newest = shots / "2026-12-15_00.30.00.png"
    write_shot(old, "#1f4e79")
    write_shot(versioned, "#2e7d32")
    write_shot(newest, "#b26a00")
    os.utime(old, (1_700_000_000, 1_700_000_000))
    os.utime(versioned, (1_700_000_100, 1_700_000_100))
    os.utime(newest, (1_700_000_200, 1_700_000_200))
    (shots / "not-a-screenshot.txt").write_text("ignored", encoding="utf-8")
    return game, [newest, versioned, old]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def as_list(value):
    return value.toVariant() if hasattr(value, "toVariant") else list(value or [])


def test_embedded_recent_screenshots_narrow_multiselect_and_cancel(qtbot, qapp, tmp_path, request):
    game, ordered = make_game(tmp_path)
    before = {path: (digest(path), path.stat().st_mtime_ns) for path in ordered}
    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    composer = _ChatInput(view)
    view.resize(300, 640)
    view.show()
    QTest.qWait(120)

    root = view.rootObject()
    form = root.findChild(QObject, "recentScreenshots")
    assert form is not None
    picker = ScreenshotPicker(form, view)
    picked, dismissed = [], []
    picker.picked.connect(lambda paths: picked.append(list(paths)))
    picker.dismissed.connect(lambda: dismissed.append(True))

    recent_clicked = []
    composer.recentClicked.connect(lambda: recent_clicked.append(True))
    composer.form.findChild(QObject, "recent").click()
    QTest.qWait(60)
    assert recent_clicked == [True]

    # Another test in the full UI run may leave a modal dialog open; the picker
    # must not create one of its own.
    existing_modal = QApplication.modalWindow()
    picker.open(str(game))
    root.setCurrentIndex(5)
    QTest.qWait(150)
    assert root.currentIndex() == 5 and form.isVisible()
    assert QApplication.modalWindow() is existing_modal
    assert not composer.area.isVisible()

    shots = as_list(form.property("shots"))
    assert [row["name"] for row in shots] == [path.name for path in ordered]
    assert all("path" not in row for row in shots)
    for row, path in zip(shots, ordered):
        assert Path(QUrl(row["url"]).toLocalFile()) == path
        assert row["date"]
    assert form.property("hint") == t('共找到最近 {v0} 张截图:双击添加,或选中多张点[添加]').format(v0=3)
    assert form.findChild(QObject, "recentTitle").property("text") == t("最近截图")

    grid = form.findChild(QObject, "recentGrid")
    add = form.findChild(QObject, "recentAdd")
    cancel = form.findChild(QObject, "recentCancel")
    assert grid.property("count") == 3
    assert grid.property("columnCount") == 1
    assert grid.property("cellWidth") >= grid.property("width") - 16
    assert form.property("width") <= view.width()
    assert not add.property("enabled")
    assert add.property("text") == t("添加选中")

    form.toggle(0)
    form.toggle(2)
    qapp.processEvents()
    assert as_list(form.property("selected")) == [0, 2]
    assert add.property("enabled")
    assert add.property("text") == t("添加选中") + " (2)"

    folder = Path(request.config.getoption("--ui-artifacts")) / "recent-screenshots"
    folder.mkdir(parents=True, exist_ok=True)
    QTest.qWait(120)
    assert view.grab().save(str(folder / "embedded-narrow-selected.png"))

    add.click()
    qapp.processEvents()
    assert picked == [[str(ordered[0]), str(ordered[2])]]
    assert as_list(form.property("selected")) == []

    # Real double-click on the first card adds just that item.
    picker.open(str(game))
    root.setCurrentIndex(5)
    QTest.qWait(150)
    view.activateWindow()
    view.setFocus()
    QTest.qWait(80)
    grid_x, grid_y = grid.property("x"), grid.property("y")
    cell_w, cell_h = grid.property("cellWidth"), grid.property("cellHeight")
    # ChatView has no window chrome; StackLayout uses 8px side margins and 4px top.
    first_card = QPoint(int(8 + form.property("x") + grid_x + cell_w / 2),
                        int(4 + form.property("y") + grid_y + cell_h / 2))
    QTest.mouseDClick(view, Qt.MouseButton.LeftButton, pos=first_card)
    QTest.qWait(200)
    assert picked[-1] == [str(ordered[0])]
    assert as_list(form.property("selected")) == []

    # Double-click keeps an existing selection and adds the clicked card to it.
    picker.open(str(game))
    root.setCurrentIndex(5)
    QTest.qWait(150)
    form.toggle(1)
    qapp.processEvents()
    QTest.mouseDClick(view, Qt.MouseButton.LeftButton, pos=first_card)
    QTest.qWait(200)
    assert picked[-1] == [str(ordered[1]), str(ordered[0])]
    assert as_list(form.property("selected")) == []

    # Cancel keeps everything unselected and adds nothing.
    picker.open(str(game))
    form.toggle(0)
    cancel.click()
    qapp.processEvents()
    assert dismissed == [True]
    assert len(picked) == 3
    assert as_list(form.property("selected")) == []

    # Hidden page must not steal Escape from chat.
    root.setCurrentIndex(0)
    QTest.qWait(100)
    view.activateWindow()
    view.setFocus()
    QTest.qWait(80)
    QTest.keyClick(view, Qt.Key_Escape)
    qapp.processEvents()
    assert dismissed == [True]

    root.setCurrentIndex(5)
    QTest.qWait(100)
    QTest.keyClick(view, Qt.Key_Escape)
    qapp.processEvents()
    assert dismissed == [True, True]

    # Only display originals: no copies, rewrites or mtime changes.
    assert {path: (digest(path), path.stat().st_mtime_ns) for path in ordered} == before
    assert sorted(p.name for p in (game / "screenshots").iterdir()) == [
        "2026-12-13_21.00.00.png", "2026-12-15_00.30.00.png", "not-a-screenshot.txt"]

    # Wider layout packs multiple columns without overflowing.
    view.resize(560, 420)
    picker.open(str(game))
    root.setCurrentIndex(5)
    QTest.qWait(150)
    assert grid.property("columnCount") >= 2
    assert grid.property("cellWidth") * grid.property("columnCount") <= grid.property("width")
    form.toggle(1)
    QTest.qWait(120)
    assert view.grab().save(str(folder / "embedded-wide.png"))


def test_empty_screenshots_page_hint_and_disabled_add(qtbot, qapp, tmp_path, request):
    game = tmp_path / "empty-game"
    (game / "screenshots").mkdir(parents=True)
    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    view.resize(300, 560)
    view.show()
    QTest.qWait(120)
    root = view.rootObject()
    form = root.findChild(QObject, "recentScreenshots")
    picker = ScreenshotPicker(form, view)
    picked, dismissed = [], []
    picker.picked.connect(lambda paths: picked.append(list(paths)))
    picker.dismissed.connect(lambda: dismissed.append(True))

    picker.open(str(game))
    root.setCurrentIndex(5)
    QTest.qWait(120)
    assert form.isVisible() and as_list(form.property("shots")) == []
    assert form.property("hint") == t('还没有截图。游戏里按 F2 截图后会自动存到 .minecraft 里(启动器会自动找到)。')
    add = form.findChild(QObject, "recentAdd")
    assert not add.property("enabled")
    form.findChild(QObject, "recentCancel").click()
    qapp.processEvents()
    assert dismissed == [True] and picked == []
