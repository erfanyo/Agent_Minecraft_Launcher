from itertools import product
from unittest.mock import Mock

from launcher_app.ui import online_center as online


def test_recommendation_routes(qtbot, monkeypatch, request):
    monkeypatch.setattr(online, "_lan_tools", lambda: None)
    center = online.OnlineCenter()
    request.addfinalizer(center.deleteLater)
    assert center.shell.switch_by_label(online.t("RECOMMEND"))
    wizard = center.recommend_wizard
    assert wizard is not None
    page = wizard.rootObject()
    for answers in product((False, True), repeat=4):
        page.answerRequested.emit(True)
        page.backRequested.emit()
        assert not page.property("canGoBack")
        for answer in answers:
            page.answerRequested.emit(answer)
        meta = online.SCHEME_META[online.recommend(*answers)]
        assert page.property("resultMode")
        assert meta["name"] in page.property("heading")
        assert page.property("genuine") == bool(meta.get("needs_genuine"))
        assert page.property("easyTier") == bool(meta.get("easytier"))
        if meta.get("easytier"):
            assert page.property("setupStatus")
            assert not page.property("generateLabel")
        page.restartRequested.emit()
        assert not page.property("resultMode")
    for answer in (False, True, False, False):
        page.answerRequested.emit(answer)
    page.tutorialRequested.emit()
    assert center.shell.stack.currentWidget() is not wizard


def test_easytier_result_clears_old_room(qtbot, monkeypatch, request):
    backend = Mock()
    backend.easytier_status.return_value = {"installed": True}
    backend.setup_easytier.side_effect = [
        {"ok": True, "room_key": "test-room", "virtual_ip": "10.0.0.1"},
        {"ok": False, "error": "test failure"},
    ]
    monkeypatch.setattr(online, "_lan_tools", lambda: backend)
    wizard = online.RecommendWizard(None)
    request.addfinalizer(wizard.deleteLater)
    page = wizard.rootObject()
    for answer in (False, True, False, False):
        page.answerRequested.emit(answer)
    assert page.property("generateLabel")
    page.generateRequested.emit()
    assert page.property("roomKey") == "test-room"
    assert page.property("virtualIp") == "10.0.0.1"
    page.generateRequested.emit()
    assert not page.property("roomKey")
    assert not page.property("virtualIp")

def test_catalogue_links_and_recommended_tutorial(qtbot, monkeypatch, request):
    opened = []
    monkeypatch.setattr(online, "_open_url", opened.append)
    center = online.OnlineCenter()
    request.addfinalizer(center.deleteLater)
    for title, schemes in online.SCHEMES:
        assert center.shell.switch_by_label(title.split("(")[0].strip())
        page = center.shell.stack.currentWidget().rootObject()
        for index, (_, _, url) in enumerate(schemes):
            page.openRequested.emit(index)
            assert opened[-1] == url

    for scheme in {online.recommend(*answers) for answers in product((False, True), repeat=4)}:
        center._view_tutorial(scheme)
        page = center.shell.stack.currentWidget().rootObject()
        index = page.property("recommendedIndex")
        assert index >= 0
        tutorial = online.TUTORIALS[index]
        assert tutorial["scheme"] == scheme
        page.openRequested.emit(index)
        assert opened[-1] == tutorial["url"]
