import os

from PySide6.QtGui import QColor, QImage
from PySide6.QtCore import QObject, Qt, QUrl

from launcher_app.ui.instance_manager import InstanceManagerDialog


def test_gallery_follows_instance_and_launch_directory(qtbot, tmp_path, monkeypatch, request):
    from launcher_app.ui import screenshot_gallery
    settings = {"version_isolation": True}
    monkeypatch.setattr(screenshot_gallery, "load_settings", lambda: settings)
    for folder, name in [(tmp_path / "versions" / "first", "first #1"), (tmp_path, "shared")]:
        target = folder / "screenshots"
        target.mkdir(parents=True)
        image = QImage(64, 48, QImage.Format_RGB32)
        image.fill(QColor("green"))
        assert image.save(str(target / (name + ".png")))
    from launcher_app.core.i18n import t
    window = InstanceManagerDialog()
    request.addfinalizer(window.deleteLater)
    window.resize(860, 560)
    window.show()
    def open_gallery(identity):
        window.set_instance({"id": identity}, str(tmp_path))
        assert window.shell.switch_by_label(t("游戏截图"))
        gallery = window.shell.stack.currentWidget()
        qtbot.waitUntil(lambda: gallery.rootObject().property("visible"))
        return gallery
    first = open_gallery("first")
    root = first.rootObject()
    assert QUrl(root.property("currentUrl")).toLocalFile().endswith("first #1.png")
    preview = root.findChild(QObject, "screenshotPreview")
    qtbot.waitUntil(lambda: preview.property("ready"))
    first_file = tmp_path / "versions" / "first" / "screenshots" / "first #1.png"
    os.utime(first_file, (1000, 1000))
    assert image.save(str(first_file.with_name("second shot.png")))
    root.refreshRequested.emit()
    assert QUrl(root.property("currentUrl")).toLocalFile().endswith("first #1.png")
    def thumbnail(item):
        if item.objectName() == "screenshotThumbnail0":
            return item
        return next((match for child in item.childItems() if (match := thumbnail(child))), None)
    qtbot.waitUntil(lambda: thumbnail(root) is not None)
    tile = thumbnail(root)
    qtbot.mouseClick(window.surface, Qt.LeftButton,
                     pos=tile.mapToScene(tile.boundingRect().center()).toPoint())
    assert QUrl(root.property("currentUrl")).toLocalFile().endswith("second shot.png")
    second = open_gallery("second")
    root = second.rootObject()
    assert not root.property("currentUrl")
    assert not (tmp_path / "versions" / "second" / "screenshots").exists()
    settings["version_isolation"] = False
    root.refreshRequested.emit()
    assert root.property("shared")
    assert QUrl(root.property("currentUrl")).toLocalFile().endswith("shared.png")
