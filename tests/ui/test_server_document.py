import pytest
from PySide6.QtQuick import QQuickView
from PySide6.QtWidgets import QWidget

from launcher_app.servers.server_center import MinecraftEulaDialog, ServerDocumentDialog

pytestmark = pytest.mark.ui


@pytest.fixture
def host(qtbot):
    widget = QWidget()
    qtbot.addWidget(widget)
    return widget


def test_plain_server_document_closes_without_agreement(host):
    dialog = ServerDocumentDialog('服务端审核报告', '报告正文', host, intro='只读说明')
    assert isinstance(dialog, QQuickView)
    assert dialog.form is dialog.content
    assert not dialog.form.property('agreement')
    dialog.show()
    dialog.form.dismiss.emit()
    assert dialog.result() == 0
    assert not dialog.isVisible()


def test_eula_source_opens_only_supplied_official_url(host, monkeypatch):
    opened = []
    monkeypatch.setattr('PySide6.QtGui.QDesktopServices.openUrl', lambda url: opened.append(url.toString()))
    dialog = MinecraftEulaDialog({'text': 'Official terms', 'url': 'https://www.minecraft.net/eula'}, host)
    dialog.form.openSource.emit()
    assert opened == ['https://www.minecraft.net/eula']
    dialog.reject()


def test_short_eula_still_requires_explicit_acceptance(host, qtbot):
    dialog = MinecraftEulaDialog({'text': 'Short readable terms', 'url': 'https://www.minecraft.net/eula'}, host)
    dialog.show()
    qtbot.waitUntil(lambda: dialog.form.property('reachedEnd'))
    assert dialog.result() == 0 and dialog.isVisible()
    dialog.form.confirmed.emit()
    assert dialog.result() == 1
    assert not dialog.isVisible()
