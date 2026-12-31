"""Exercise the same Quick editor used by global settings and instance overrides."""
import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtTest import QTest
from launcher_app.ui.jvm_options_editor import editor

pytestmark = pytest.mark.ui


def click(widget, name):
    # Expanding changes the window's fixed height. Let the resize settle before
    # mapping a control to scene coordinates, otherwise high-DPI runs such as
    # macOS at 150% can click against a stale geometry.
    previous_height = None
    for _ in range(50):
        QTest.qWait(20)
        height = widget.height()
        if height == previous_height:
            break
        previous_height = height
    control = widget.rootObject().findChild(QObject, name)
    QTest.mouseClick(widget, Qt.LeftButton, pos=control.mapToScene(control.boundingRect().center()).toPoint())


def test_advanced_switch_only_folds_and_preserves_args(qtbot, request):
    widget = editor("-XX:+UseG1GC")
    request.addfinalizer(widget.deleteLater)
    widget.resize(450, widget.height())
    widget.show()
    root = widget.rootObject()
    assert not widget.isChecked() and widget.values() == "-XX:+UseG1GC"
    click(widget, "jvmAdvanced")
    assert widget.isChecked()
    root.setProperty("jvmArguments", '-Dname="My Pack"')
    click(widget, "jvmAdvanced")
    assert not widget.isChecked() and widget.values() == '-Dname="My Pack"'
    widget.close()


def test_instance_inheritance_preserves_custom_text(qtbot, request):
    widget = editor(None, instance=True)
    request.addfinalizer(widget.deleteLater)
    widget.resize(450, widget.height())
    widget.show()
    widget.setChecked(True)
    qtbot.waitUntil(lambda: widget.height() > 100)
    root = widget.rootObject()
    assert widget.values() is None
    assert not root.findChild(QObject, "jvmArguments").property("enabled")
    click(widget, "jvmInherit")
    root.setProperty("jvmArguments", "-XX:+UseZGC")
    assert widget.values() == "-XX:+UseZGC"
    click(widget, "jvmInherit")
    assert widget.values() is None
    click(widget, "jvmInherit")
    assert widget.values() == "-XX:+UseZGC"
    widget.close()


def test_keyboard_and_validation_when_collapsed(qtbot, request):
    widget = editor("-Xmx8G")
    request.addfinalizer(widget.deleteLater)
    widget.show()
    widget.rootObject().findChild(QObject, "jvmAdvanced").forceActiveFocus()
    QTest.keyClick(widget, Qt.Key_Space)
    assert widget.isChecked()
    widget.setChecked(False)
    with pytest.raises(ValueError):
        widget.values()
