import os,json
import pytest
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication,QWidget
from PySide6.QtGui import QImage
from PySide6.QtCore import Qt,QPoint,QRect
from PySide6.QtTest import QTest
from launcher_app.ui.skin_studio import chat,service
from launcher_app.ui.skin_studio.layout import template,mirror,normalize
from launcher_app.ui.skin_studio.studio import SkinStudio

def snapshot(item):
    host = next(w for w in QApplication.topLevelWindows() if isinstance(w, SkinStudio) and w.quickWindow() == item.window())
    item.update()
    QApplication.processEvents()
    rect = item.mapRectToScene(item.boundingRect()).toAlignedRect()
    dpr = host.devicePixelRatio()
    if dpr == 1:
        return host.grabFramebuffer().copy(rect)
    # The framebuffer is in physical pixels on high-DPI runs; give the
    # offscreen renderer a moment to paint property changes and normalize the
    # crop back to logical pixels for the existing point assertions.
    QTest.qWait(30)
    physical = QRect(round(rect.x() * dpr), round(rect.y() * dpr),
                     round(rect.width() * dpr), round(rect.height() * dpr))
    return host.grabFramebuffer().copy(physical).scaled(
        rect.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def mouse_on(item, method, *args, pos):
    window = item.window()
    return method(window, *args, pos=item.mapToScene(pos).toPoint())

def preview_control(studio, key):
    from PySide6.QtCore import QObject
    return studio.preview_options.findChild(QObject, key)


def tool_button(studio, key):
    from PySide6.QtCore import QObject
    return studio.tools.findChild(QObject, key)


def track_window(qtbot, window):
    """Register a QWindow with pytest-qt's close/deleteLater teardown."""
    from pytestqt.qtbot import _add_widget
    _add_widget(qtbot._request.node, window)
    return window


def test_mirrored_limbs_and_legacy_skin():
    original=template()
    for slim in (True,False):
        for y in range(64):
            for x in range(64):
                assert mirror(*mirror(x,y,slim),slim)==(x,y)
    left=mirror(44,20)
    assert left!=(44,20)
    assert normalize(original.copy(0,0,64,32)).pixel(*left)==original.pixel(44,20)

def test_paint_history_and_text_model():
    app=QApplication.instance() or QApplication([])
    owner=QWidget()
    studio=SkinStudio(owner)
    studio.show()
    app.processEvents()
    canvas=studio.canvas
    original=canvas.image.copy()
    area=canvas.area()
    pos=area.topLeft()+QPoint(9,10)*(area.width()/64)
    mouse_on(canvas, QTest.mouseClick,Qt.LeftButton,pos=pos)
    assert canvas.image!=original
    canvas.undo()
    assert canvas.image==original
    canvas.redo()
    assert canvas.image!=original
    new=chat.apply_reply(canvas.image,json.dumps({"rects":[[8,8,2,1,"#ff00ff"]]}))
    assert new.pixelColor(8,8).name()=="#ff00ff"
    assert QImage.fromData(service.png_bytes(new),"PNG")==new
    frame=snapshot(studio.preview)
    studio.preview.yaw+=1
    assert snapshot(studio.preview)!=frame
    studio.close()

def test_player_reference_copy_and_upload_request(monkeypatch):
    from unittest.mock import Mock
    app = QApplication.instance() or QApplication([])
    owner = QWidget()
    studio = SkinStudio(owner)
    original = studio.canvas.image.copy()
    reference = chat.apply_reply(original, '{"rects":[[8,8,8,8,"#345678"]]}')
    studio.finished_job("lookup", ("Sample", (reference, True)), "")
    assert studio.canvas.image == original
    assert studio.preview.reference == reference
    studio.copy_reference()
    assert studio.canvas.image == reference and studio.canvas.slim
    studio.canvas.undo()
    assert studio.canvas.image == original

    assert not studio.canvas.slim and studio.tools.property("arm") == "classic"

    post = Mock(return_value=Mock(status_code=200))
    monkeypatch.setattr(service.requests, "post", post)
    data = service.png_bytes(reference)
    service.upload("test-credential", data, True)
    assert post.call_args.args == ("https://api.minecraftservices.com/minecraft/profile/skins",)
    fields = post.call_args.kwargs
    assert fields["data"]["variant"] == "slim"
    assert fields["files"]["file"] == ("skin.png", data, "image/png")
    assert fields["allow_redirects"] is False


def test_rejected_ai_patch_is_atomic():
    original = template()
    before = original.copy()
    with pytest.raises(ValueError):
        chat.apply_reply(original, '{"rects":[[8,8,1,1,"#123456"],[63,63,3,1,"transparent"]]}')
    assert before == original

def test_front_camera_face_selection_zoom_and_mirror_lock():
    from PySide6.QtGui import QColor
    from launcher_app.ui.skin_studio.regions import regions
    app = QApplication.instance() or QApplication([])
    owner = QWidget()
    studio = SkinStudio(owner)
    studio.show()
    app.processEvents()
    canvas, preview = studio.canvas, studio.preview
    region = next(r for r in regions(False) if (r.part,r.layer,r.face)==(0,0,'front'))
    back = next(r for r in regions(False) if (r.part,r.layer,r.face)==(0,0,'back'))
    import math
    color_test=canvas.image.copy()
    for r,color in ((region,QColor('red')),(back,QColor('blue'))):
        for x in range(r.rect.left(),r.rect.right()+1):
            for y in range(r.rect.top(),r.rect.bottom()+1):
                color_test.setPixelColor(x,y,color)
    canvas.replace(color_test)
    front_frame=snapshot(preview)
    polygon = next(poly for poly,n in preview.hit_faces if n==region.number)
    point = polygon.boundingRect().center().toPoint()
    assert front_frame.pixelColor(point).red()>200
    preview.yaw=math.pi
    assert snapshot(preview).pixelColor(point).blue()>200
    preview.yaw=0
    snapshot(preview)
    mouse_on(preview, QTest.mouseClick, Qt.LeftButton, pos=point)
    assert canvas.selected=={r.number for r in regions(False) if r.part==0 and r.layer==0}
    assert canvas.viewport.contains(region.rect)
    assert canvas.viewport.width()==32
    canvas.mirrored=True
    before=canvas.image.copy()
    canvas.stroke(QPoint(20,27))
    assert canvas.image==before
    canvas.stroke(region.rect.center())
    assert canvas.image!=before
    preview_control(studio, "views").clicked.emit()
    snapshot(preview)
    assert {region.number,back.number}.issubset(n for _,n in preview.hit_faces)
    studio.identify()
    assert canvas.numbered
    studio.label_timer.timeout.emit()
    assert not canvas.numbered
    studio.finished_job('lookup',('Sample',(before,True)),'')
    preview_control(studio, "source").activated.emit(2)
    assert studio.comparison.isVisible() and studio.preview.reference is None
    studio.clear_preview()
    preview_control(studio, "source").activated.emit(1)
    assert studio.preview.reference==before
    studio.close()

def test_palette_rotation_and_overview_pan():
    from PySide6.QtGui import QColor
    app=QApplication.instance() or QApplication([])
    owner=QWidget()
    studio=SkinStudio(owner)
    studio.show()
    app.processEvents()
    assert studio.palette_panel.isVisible()
    from PySide6.QtCore import QObject
    hex_input = studio.palette_panel.findChild(QObject, "hexInput")
    hex_input.setProperty("text", "#aabbcc")
    hex_input.editingFinished.emit()
    assert studio.canvas.color==QColor('#aabbcc')
    studio.rootObject().action.emit("swatch")
    assert not studio.palette_panel.isVisible()
    studio.rootObject().action.emit("swatch")
    assert studio.palette_panel.isVisible()
    preview=studio.preview
    yaw,pitch=preview.yaw,preview.pitch
    center=preview.boundingRect().center().toPoint()
    mouse_on(preview, QTest.mousePress,Qt.LeftButton,pos=center)
    mouse_on(preview, QTest.mouseMove,pos=center+QPoint(15,10))
    mouse_on(preview, QTest.mouseRelease,Qt.LeftButton,pos=center+QPoint(15,10))
    assert preview.yaw>yaw and preview.pitch>pitch
    studio.region_options.atlasZoomChosen.emit(800)
    overview=studio.overview
    studio.rootObject().setProperty("contentY", max(0, overview.mapToScene(QPoint(0, 100)).y() - studio.height() + 8))
    mouse_on(overview, QTest.mouseClick,Qt.LeftButton,pos=QPoint(99,99))
    assert studio.canvas.viewport.right()==studio.canvas.viewport.bottom()==64
    assert studio.canvas.viewport.width()==8
    studio.close()

def test_3d_brush_writes_projected_texel_in_active_layer_and_undoes():
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QWheelEvent
    from launcher_app.ui.skin_studio.regions import regions
    app=QApplication.instance() or QApplication([])
    owner=QWidget()
    studio=SkinStudio(owner)
    studio.show()
    tool_button(studio, "model").clicked.emit()
    app.processEvents()
    editor=studio.model_canvas
    canvas=studio.canvas
    assert editor.isVisible() and studio.preview.three_views
    assert canvas.parentItem().parentItem().objectName() == "secondary"
    editor.yaw=editor.pitch=0
    studio.set_color(QColor('#ff34ba'))
    original=canvas.image.copy()
    for outer in (False,True):
        studio.preview_options.layerChosen.emit(outer)
        snapshot(editor)
        r=next(r for r in regions(False) if (r.part,r.layer,r.face)==(0,int(outer),'front'))
        polygon=next(poly for poly,n in editor.hit_faces if n==r.number)
        point=(polygon[0]+(polygon[1]-polygon[0])*0.3+(polygon[3]-polygon[0])*0.7).toPoint()
        target=r.rect.topLeft()+QPoint(2,5)
        mouse_on(editor, QTest.mouseClick,Qt.LeftButton,pos=point)
        assert canvas.image.pixelColor(target)==canvas.color
        assert len(canvas.history)==1
        canvas.undo()
        assert canvas.image==original
        studio.region_options.partChosen.emit(False, 0, False)
        mouse_on(editor, QTest.mouseClick,Qt.LeftButton,pos=point)
        assert canvas.image==original
        studio.region_options.partChosen.emit(False, 0, True)
    studio.region_options.partChosen.emit(True, 0, False)
    snapshot(editor)
    assert all(regions(False)[n-1].part!=0 for _,n in editor.hit_faces)
    before_yaw=editor.yaw
    center=editor.boundingRect().center().toPoint()
    mouse_on(editor, QTest.mousePress,Qt.RightButton,pos=center)
    mouse_on(editor, QTest.mouseMove,pos=center+QPoint(20,10))
    mouse_on(editor, QTest.mouseRelease,Qt.RightButton,pos=center+QPoint(20,10))
    assert editor.yaw>before_yaw and canvas.image==original
    event=QWheelEvent(QPointF(center),QPointF(editor.mapToGlobal(center)),QPoint(),QPoint(0,120),
                      Qt.NoButton,Qt.NoModifier,Qt.ScrollUpdate,False)
    app.sendEvent(editor,event)
    assert editor.zoom>1
    tool_button(studio, "atlas").clicked.emit()
    assert canvas.parentItem().parentItem().objectName() == "primary" and not editor.isVisible()
    studio.close()

def test_model_tools_share_mirror_seam_and_history_with_atlas():
    from PySide6.QtGui import QColor
    from launcher_app.ui.skin_studio.regions import regions
    app=QApplication.instance() or QApplication([])
    owner=QWidget()
    studio=SkinStudio(owner)
    studio.show()
    tool_button(studio, "model").clicked.emit()
    app.processEvents()
    editor,canvas=studio.model_canvas,studio.canvas
    editor.yaw=-0.5
    studio.preview_options.layerChosen.emit(True)
    studio.set_color(QColor('#9b12fa'))
    canvas.mirrored=True
    snapshot(editor)
    head=[r for r in regions(False) if r.part==0 and r.layer==1]
    endpoints=[]
    for name in ('front','side2'):
        region=next(r for r in head if r.face==name)
        poly=next(shape for shape,n in editor.hit_faces if n==region.number)
        endpoints.append((poly[0]+(poly[1]-poly[0])*0.32+(poly[3]-poly[0])*0.4).toPoint())
    original=canvas.image.copy()
    mouse_on(editor, QTest.mousePress,Qt.LeftButton,pos=endpoints[0])
    mouse_on(editor, QTest.mouseMove,pos=endpoints[1])
    mouse_on(editor, QTest.mouseRelease,Qt.LeftButton,pos=endpoints[1])
    delta=[(x,y) for y in range(64) for x in range(64) if canvas.image.pixel(x,y)!=original.pixel(x,y)]
    assert len(delta)==4
    assert all(mirror(x,y) in delta for x,y in delta)
    assert len(canvas.history)==1
    tool_button(studio, "erase").clicked.emit()
    mouse_on(editor, QTest.mouseClick,Qt.LeftButton,pos=endpoints[0])
    assert len(canvas.history)==2
    canvas.undo()
    studio.rootObject().action.emit("dropper")
    mouse_on(editor, QTest.mouseClick,Qt.LeftButton,pos=endpoints[0])
    assert canvas.color==QColor('#9b12fa') and len(canvas.history)==1
    canvas.undo()
    assert canvas.image==original
    studio.close()

def test_skin_view_sliders_grid_and_dedicated_tools():
    from PySide6.QtGui import QColor
    app=QApplication.instance() or QApplication([])
    owner=QWidget()
    studio=SkinStudio(owner)
    studio.show()
    app.processEvents()
    studio.region_options.previewZoomChosen.emit(173)
    assert studio.preview.zoom==1.73 and studio.comparison.zoom==1.73
    studio.region_options.partChosen.emit(True, 0, False)
    assert 0 not in studio.preview.visible_parts and 0 in studio.canvas.visible_parts
    studio.toggle_column(1)
    assert studio.preview.visible_parts==set(range(6))
    studio.toggle_column(1)
    assert not studio.preview.visible_parts
    assert studio.canvas.visible_parts==set(range(6))
    studio.region_options.atlasZoomChosen.emit(217)
    assert abs(studio.canvas.viewport.width()-64/2.17)<0.0001
    before=snapshot(studio.canvas)
    studio.toggle_grid(True)
    assert before!=snapshot(studio.canvas)
    tool_button(studio, 'erase').clicked.emit()
    assert studio.canvas.tool=='erase' and tool_button(studio, 'erase').property("selected")
    studio.rootObject().action.emit("dropper")
    assert studio.canvas.tool=='pick' and studio.tools.property("tool") == "pick"
    studio.set_color(QColor('#abc123'))
    assert studio.canvas.tool=='brush' and tool_button(studio, 'brush').property("selected")
    studio.close()

@pytest.mark.parametrize("animate", [False, True])
def test_embedded_page_restores_workspace_and_ball_context(qtbot, monkeypatch, animate):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from PySide6.QtCore import QObject
    from PySide6.QtWidgets import QPushButton
    from launcher_app.ui.skin_studio import page as skin_page
    from launcher_app.ui.skin_studio.scene_config import scene_config
    from launcher_app.ui.workspace.scene_tabs import ShellPageHost
    from launcher_app.ui.workspace.workspace_shell import WorkspaceShell

    monkeypatch.setattr(skin_page, "is_animations_enabled", lambda: animate)
    # offscreen 下 grabWindow 截图不可靠；截图只驱动 reveal 状态机，与断言无关。
    monkeypatch.setattr(skin_page.SkinPageScene, "_capture_reveal_shot",
                        lambda self: "file:///fake-reveal.png")

    # 生产形态：皮肤工作室是共享 WorkspaceShell 场景里的一页（SkinPageScene），
    # 不再是 QStackedWidget 里的 QWidget（panels.py: open_skin_editor）。
    window = WorkspaceShell()
    track_window(qtbot, window)
    window.resize(800, 600)
    window.main_tabs = ShellPageHost(window)
    window.create_page("DetailsEmpty.qml", {}, name="home")
    home = QObject()
    window.main_tabs.add_scene_page(home, "home", "我的实例")
    nav_root = QObject()
    nav_root.setProperty("navigationVisible", True)
    window.main_tabs.navigation = SimpleNamespace(rootObject=lambda: nav_root)
    window.ai_dock = Mock()
    window.dl_indicator = QPushButton()
    qtbot.addWidget(window.dl_indicator)
    window.dl_indicator.show()
    origin = QPushButton()
    qtbot.addWidget(origin)
    window.show()
    QTest.qWait(200)

    skin_root = window.create_page("SkinStudio.qml", {"config": scene_config()}, name="skin")
    page = skin_page.SkinPageScene(window, skin_root, window)
    window.main_tabs.add_scene_page(page, "skin", "", nav=False)
    size = window.size()
    reveal_active = lambda: bool(window.rootObject().property("skinRevealActive"))

    page.enter(origin)
    assert not nav_root.property("navigationVisible")
    assert window.main_tabs.currentWidget() is page
    window.ai_dock.set_skin_editor.assert_called_with(page)
    assert window.dl_indicator.isVisible() and reveal_active() == animate
    qtbot.waitUntil(lambda: not reveal_active())
    tool_button(page, "model").clicked.emit()
    tool_button(page, "back").clicked.emit()
    qtbot.waitUntil(lambda: not reveal_active())
    assert nav_root.property("navigationVisible")
    assert window.main_tabs.currentWidget() is home and window.size() == size
    window.ai_dock.set_skin_editor.assert_called_with(None)
    page.enter(origin)
    assert page.tools.property("paintMode") == "model"
    qtbot.waitUntil(lambda: not reveal_active())


def test_open_skin_editor_grabs_shot_before_attaching_studio(qtbot, monkeypatch):
    """Windows RHI deadlocks grabWindow() when a freshly mounted SkinStudio's
    QQuickPaintedItems have not rendered yet; grab the reveal shot beforehand."""
    from types import SimpleNamespace
    from unittest.mock import Mock
    from PySide6.QtCore import QObject
    from PySide6.QtWidgets import QPushButton
    from launcher_app.ui.skin_studio import page as skin_page
    from launcher_app.ui.workspace.panels import WorkspacePanels
    from launcher_app.ui.workspace.scene_tabs import ShellPageHost
    from launcher_app.ui.workspace.workspace_shell import WorkspaceShell

    monkeypatch.setattr("launcher_app.ui.ui_anim.is_animations_enabled", lambda: True)
    monkeypatch.setattr(skin_page, "is_animations_enabled", lambda: True)
    grab_mounted_states = []

    def fake_capture(launcher):
        grab_mounted_states.append("skin" in launcher.pages)
        return "file:///pre-mounted-shot.png", ""

    monkeypatch.setattr(skin_page, "_capture_window_shot", fake_capture)

    window = WorkspaceShell()
    track_window(qtbot, window)
    window.workspace_shell = window
    window.resize(800, 600)
    window.main_tabs = ShellPageHost(window)
    window.create_page("DetailsEmpty.qml", {}, name="home")
    home = QObject()
    window.main_tabs.add_scene_page(home, "home", "我的实例")
    nav_root = QObject()
    window.main_tabs.navigation = SimpleNamespace(rootObject=lambda: nav_root)
    window.ai_dock = Mock()
    window.dl_indicator = QPushButton()
    qtbot.addWidget(window.dl_indicator)
    window.show()
    origin = QPushButton()
    qtbot.addWidget(origin)

    WorkspacePanels.open_skin_editor(window, origin)
    assert grab_mounted_states and grab_mounted_states[0] is False
    assert window.main_tabs.currentWidget() is window.skin_page
    qtbot.waitUntil(lambda: not window.rootObject().property("skinRevealActive"))

    def forbidden_regrab():
        raise AssertionError("enter() re-grabbed despite supplied shot")

    monkeypatch.setattr(window.skin_page, "_capture_reveal_shot", forbidden_regrab)
    WorkspacePanels.open_skin_editor(window, origin)
    assert window.main_tabs.currentWidget() is window.skin_page
    qtbot.waitUntil(lambda: not window.rootObject().property("skinRevealActive"))


def test_skin_choice_controls_and_long_player_id(qtbot, request):
    owner=QWidget()
    qtbot.addWidget(owner)
    studio=SkinStudio(owner)
    request.addfinalizer(lambda: (studio.close(), studio.deleteLater(), QApplication.processEvents()))
    studio.show()
    name='W'*16
    studio.finished_job('lookup',(name,(studio.canvas.image.copy(),True)),'')
    assert preview_control(studio, "source").property("currentText")==name
    assert preview_control(studio, "source").width()>=studio.fontMetrics().horizontalAdvance(name)+32
    for pose,expected in [('walk',1),('wave',2),('stand',0)]:
        preview_control(studio, pose).clicked.emit()
        assert all(v.pose==expected for v in (studio.preview,studio.model_canvas,studio.comparison))
        assert sum(preview_control(studio, key).property("checked") for key in ("stand", "walk", "wave"))==1
    tool_button(studio, "slim").clicked.emit()
    assert studio.canvas.slim
    studio.canvas.undo()
    assert tool_button(studio, "classic").property("selected")
    preview_control(studio, "views").clicked.emit()
    tool_button(studio, "model").clicked.emit()
    tool_button(studio, "atlas").clicked.emit()
    assert studio.preview.three_views and studio.preview_options.property("viewMode")=="views"
    for key in ("atlas","model"):
        button=tool_button(studio, key)
        assert button.property("glyph") and button.property("text") and button.property("iconOnly")

def test_skin_import_sources_and_undo(monkeypatch, tmp_path):
    from PySide6.QtCore import QUrl
    from launcher_app.ui.skin_studio import studio as import_menu
    app = QApplication.instance() or QApplication([])
    owner = QWidget()
    editor = SkinStudio(owner)
    button = editor.import_button
    accounts = [{"username": "Player1", "uuid": "1"*32}, {"username": "Player2", "uuid": "2"*32}]
    monkeypatch.setattr(import_menu, "load_settings", lambda: {
        "microsoft_accounts": accounts, "ms_credentials": accounts[1]})
    skin = editor.canvas.image.copy()
    skin.setPixelColor(9, 10, Qt.red)
    calls = []
    def profile(uid):
        calls.append(uid)
        return skin, True
    monkeypatch.setattr(service, "profile_skin", profile)
    def complete(kind, button, job):
        editor.finished_job(kind, job(), "")
    monkeypatch.setattr(editor, "run_job", complete)
    editor.refresh_accounts()
    root = button
    actions = root.property("accounts")
    assert [a["name"] for a in actions] == ["Player1", "Player2"]
    assert actions[1]["current"]
    before = editor.canvas.image.copy()
    root.accountChosen.emit(actions[0]["uid"])
    assert calls == ["1"*32] and editor.canvas.image == skin and editor.canvas.slim
    editor.canvas.undo()
    assert editor.canvas.image == before and not editor.canvas.slim
    monkeypatch.setattr(import_menu, "load_settings", lambda: {})
    editor.refresh_accounts()
    assert root.property("accounts") == []
    path = tmp_path / "skin.png"
    assert skin.save(str(path))
    root.fileChosen.emit(QUrl.fromLocalFile(str(path)))
    assert editor.canvas.image == skin
    editor.canvas.undo()
    assert editor.canvas.image == before
    monkeypatch.setattr(import_menu.presets, "load", lambda name, slim: (skin, slim))
    root.presetChosen.emit("Steve", True)
    assert editor.canvas.image == skin and editor.canvas.slim
    editor.canvas.undo()
    assert editor.canvas.image == before and not editor.canvas.slim
    owner.close()

def test_quick_toolbar_pointer_and_keyboard(qtbot, request):
    studio = SkinStudio(QWidget())
    request.addfinalizer(lambda: (studio.close(), studio.deleteLater(), QApplication.processEvents()))
    studio.show()
    qtbot.waitUntil(lambda: studio.isVisible())
    # offscreen 下 QTest 输入不投递到 QQuickView，改信号驱动：clicked → bar.action(key)
    tool_button(studio, "erase").clicked.emit()
    assert studio.canvas.tool == "erase"
    tool_button(studio, "brush").clicked.emit()
    assert studio.canvas.tool == "brush"

def test_quick_preview_source_keyboard_and_model_mode(qtbot, request):
    studio = SkinStudio(QWidget())
    request.addfinalizer(lambda: (studio.close(), studio.deleteLater(), QApplication.processEvents()))
    studio.show()
    studio.finished_job("lookup", ("WWWWWWWWWWWWWWWW", (studio.canvas.image.copy(), True)), "")
    source = preview_control(studio, "source")
    studio.setFocus()
    source.forceActiveFocus()
    QTest.keyClick(studio, Qt.Key_Down)
    assert source.property("currentIndex") == 2
    assert studio.comparison.isVisible()
    studio.set_paint_mode("model")
    assert not preview_control(studio, "views").isVisible()
    assert studio.preview.three_views
    studio.set_paint_mode("atlas")
    assert preview_control(studio, "views").isVisible()
    assert not studio.preview.three_views
    assert studio.comparison.isVisible()


def test_region_switch_pointer_and_preview_zoom_sync(qtbot, request):
    from PySide6.QtCore import QObject

    studio = SkinStudio(QWidget())
    request.addfinalizer(lambda: (studio.close(), studio.deleteLater(), QApplication.processEvents()))
    studio.show()
    panel = studio

    def items(root):
        yield root
        for child in root.childItems():
            yield from items(child)

    head = next(item for item in items(studio.region_options) if item.objectName() == "showPart0")
    studio.region_options.partChosen.emit(True, 0, False)
    assert not head.property("checked")
    assert 0 not in studio.preview.visible_parts and 0 in studio.edit_parts
    studio.region_options.columnChosen.emit(True)
    assert head.property("checked")

    slider = studio.region_options.findChild(QObject, "previewSlider")
    studio.preview.zoomChanged.emit(1.47)
    assert slider.property("value") == 147 and studio.comparison.zoom == 1.47
    slider.setProperty("value", slider.property("value") + 1)
    slider.moved.emit()
    assert studio.preview.zoom == studio.comparison.zoom == 1.48


def test_quick_guide_first_visit_finish_skip_and_replay(qtbot, monkeypatch, request):
    from PySide6.QtCore import QObject
    from launcher_app.ui.skin_studio import studio as studio_module
    import settings

    from launcher_app.ui.skin_studio import scene_config
    saved = {}
    monkeypatch.setattr(scene_config, "load_settings", lambda: saved.copy())
    monkeypatch.setattr(studio_module, "load_settings", lambda: saved.copy())

    def update_settings(change):
        change(saved)
        return saved

    monkeypatch.setattr(settings, "update_settings", update_settings)
    editor = SkinStudio(QWidget())
    request.addfinalizer(lambda: (editor.close(), editor.deleteLater(), QApplication.processEvents()))
    editor.show()
    assert editor.guide.isVisible()
    root = editor.guide
    previous = root.findChild(QObject, "previous")
    assert not previous.isEnabled()
    editor.replay_guide()
    QTest.keyClick(editor, Qt.Key_Return)
    assert root.property("step") == 1
    previous.clicked.emit()
    assert root.property("step") == 0
    for _ in range(4):
        QTest.keyClick(editor, Qt.Key_Return)
    assert not editor.guide.isVisible()
    assert saved["dismissed_notices"] == ["skin_studio_guide"]

    reopened = SkinStudio(QWidget())
    request.addfinalizer(lambda: (reopened.close(), reopened.deleteLater(), QApplication.processEvents()))
    reopened.show()
    assert not reopened.guide.isVisible()
    reopened.replay_guide()
    assert reopened.guide.isVisible() and reopened.guide.property("step") == 0
    reopened.guide.findChild(QObject, "skip").clicked.emit()
    assert not reopened.guide.isVisible() and saved["dismissed_notices"] == ["skin_studio_guide"]


def test_reference_and_export_dialog_decisions(qtbot, tmp_path, monkeypatch, request):
    from PySide6.QtCore import QObject, QUrl
    from launcher_app.ui.skin_studio import studio as studio_module

    studio = SkinStudio(QWidget())
    request.addfinalizer(lambda: (studio.close(), studio.deleteLater(), QApplication.processEvents()))
    dialogs = studio.file_dialogs
    path = tmp_path / "skin.png"
    url = QUrl.fromLocalFile(str(path))
    save = dialogs.findChild(QObject, "saveDialog")
    save.setProperty("selectedFile", url)
    save.rejected.emit()
    assert not path.exists()
    save.accepted.emit()
    assert QImage(str(path)).pixelColor(9, 10) == studio.canvas.image.pixelColor(9, 10)
    dialogs.referencesChosen.emit([url] * 4)
    assert len(studio.refs) == 3

    monkeypatch.setattr(studio_module, "load_settings", lambda: {
        "login_method": "microsoft", "ms_credentials": {"username": "Example", "access_token": "test"}})
    calls = []
    monkeypatch.setattr(service, "upload", lambda *args: calls.append(args))
    monkeypatch.setattr(studio, "run_job", lambda kind, button, job: job())
    save.setProperty("upload", True)
    save.accepted.emit()
    confirmation = dialogs.findChild(QObject, "uploadDialog")
    confirmation.rejected.emit()
    assert path.exists() and not calls and studio.pending_upload is None
    save.accepted.emit()
    confirmation.accepted.emit()
    assert len(calls) == 1 and calls[0][1] == path.read_bytes()


def test_quick_player_prompt_cancel_blank_and_preview(qtbot, monkeypatch, request):
    editor = SkinStudio(QWidget())
    request.addfinalizer(lambda: (editor.close(), editor.deleteLater(), QApplication.processEvents()))
    editor.show()
    dialog = preview_control(editor, "playerDialog")
    field = preview_control(editor, "playerNameInput")
    names = []
    original = editor.canvas.image.copy()
    reference = original.copy()
    reference.setPixelColor(9, 10, Qt.red)

    def lookup(name):
        names.append(name)
        return reference, True

    monkeypatch.setattr(service, "lookup", lookup)
    editor.lookup.clicked.emit()
    field.setProperty("text", "Cancelled")
    dialog.reject()
    editor.lookup.clicked.emit()
    assert field.property("text") == ""
    field.setProperty("text", "  ")
    dialog.accept()
    assert not names
    editor.lookup.clicked.emit()
    field.setProperty("text", "  Sample  ")
    field.accepted.emit()
    qtbot.waitUntil(lambda: editor.preview.reference is not None)
    assert names == ["Sample"]
    assert editor.preview.reference == reference and editor.canvas.image == original
    assert editor.lookup.isEnabled()


def test_quick_page_ai_edit_status_and_shared_undo(qtbot, request):
    from unittest.mock import Mock
    from PySide6.QtQuickWidgets import QQuickWidget

    owner = QWidget()
    owner.ai_dock = Mock()
    editor = SkinStudio(owner)
    request.addfinalizer(lambda: (editor.close(), editor.deleteLater(), QApplication.processEvents()))
    editor.show()
    assert editor.findChildren(QQuickWidget) == []
    before = editor.canvas.image.copy()
    owner.ai_dock.latest_reply.return_value = '{"rects":[[9,10,1,1,"#12abcd"]]}'
    assert editor.apply_ai() == editor.rootObject().property("statusText")
    assert editor.canvas.image.pixelColor(9, 10).name() == "#12abcd"
    editor.canvas.undo()
    assert editor.canvas.image == before
    owner.ai_dock.latest_reply.return_value = "invalid"
    assert editor.apply_ai() == editor.rootObject().property("statusText")
    assert editor.canvas.image == before


@pytest.mark.parametrize("scale", [1, 1.25, 1.5, 2])
def test_posed_model_center_and_visible_brush_pixel_at_texture_scale(qtbot, scale, request):
    from PySide6.QtCore import QPointF, QRectF
    from PySide6.QtGui import QColor, QPainter

    editor = SkinStudio(QWidget())
    request.addfinalizer(lambda: (editor.close(), editor.deleteLater(), QApplication.processEvents()))
    model = editor.model_canvas
    model.setWidth(300)
    model.setHeight(220)
    model.visible_parts = {0, 1, 2}
    model.yaw, model.pitch = 0.49, -0.23
    model.pose, model.frame = 2, 0.9
    editor.canvas.guides = False

    def render():
        image = QImage(700, 500, QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        painter.translate(12, 8)
        painter.scale(scale, scale)
        model.draw(painter)
        painter.end()
        return image

    before = render()
    bounds = QRectF()
    for face, _ in model.hit_faces:
        bounds = bounds.united(face.boundingRect())
    assert (bounds.center() - model.boundingRect().center()).manhattanLength() < 0.01
    head = next(face for face, number in model.hit_faces if number == 1)
    pos = head[0] + (head[1]-head[0]) * (3.5/8) + (head[3]-head[0]) * (4.5/8)
    sample = (QPointF(12, 8) + pos * scale).toPoint()
    assert before.pixelColor(sample).alpha() == 255
    editor.set_color(QColor("#ff00ff"))
    model.paint_at(pos)
    painted = render().pixelColor(sample)
    assert painted != before.pixelColor(sample)
    assert painted.red() > 200 and painted.green() == 0 and painted.blue() > 200
