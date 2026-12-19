"""Skin editing page opened from the player identity card."""
import base64
import threading
from PySide6.QtCore import QObject, Qt, Signal, QTimer
from PySide6.QtGui import QImageReader
from launcher_app.core.accounts import microsoft_accounts
from .scene_config import scene_config
from . import presets
from launcher_app.core.i18n import t
from settings import load_settings
from .canvas import Canvas, Overview
from .screen_picker import ScreenPicker
from .regions import regions, PART_NAMES
from .preview import Preview
from .layout import normalize
from . import chat, service

class SkinStudioController:
    """Skin studio behavior shared by the standalone surface and a hosted scene."""

    def hideEvent(self, event):
        super().hideEvent(event)
        for view in (self.preview, self.model_canvas, self.comparison):
            view.timer.stop()

    def showEvent(self, event):
        super().showEvent(event)
        for view in (self.preview, self.model_canvas, self.comparison):
            view.set_pose(view.pose)

    def refresh_accounts(self):
        settings = load_settings()
        current = (settings.get("ms_credentials") or {}).get("uuid", "").replace("-", "").lower()
        accounts = [{"name": a.get("username") or a["uuid"], "uid": a["uuid"],
                     "current": a["uuid"].replace("-", "").lower() == current}
                    for a in microsoft_accounts(settings)]
        self.import_button.setProperty("accounts", accounts)

    def set_status(self, message):
        self.rootObject().setProperty("statusText", message)
        return message

    def replay_guide(self):
        self.guide.setVisible(True)
        self.guide.restart()

    def dismiss_guide(self):
        from settings import update_settings
        self.guide.setVisible(False)
        def remember(settings):
            notices = settings.setdefault("dismissed_notices", [])
            if "skin_studio_guide" not in notices:
                notices.append("skin_studio_guide")
        notices = update_settings(remember)["dismissed_notices"]
        for owner in (self.launcher, getattr(self.launcher, "settings_center", None)):
            if isinstance(getattr(owner, "settings", None), dict):
                owner.settings["dismissed_notices"] = list(notices)

    def edited(self):
        key="slim" if self.canvas.slim else "classic"
        self.tools.setProperty("arm", key)
        if self.preview.reference is None:
            self.preview.slim=self.canvas.slim
        self.preview.update()
        self.comparison.update()
        self.model_canvas.slim=self.canvas.slim
        self.model_canvas.update()
        self.tools.setProperty("canUndo", bool(self.canvas.history))
        self.tools.setProperty("canRedo", bool(self.canvas.future))

    def set_model(self,key):
        self.tools.setProperty("arm", key)
        if self.canvas.slim!=(key=="slim"):
            self.canvas.replace(self.canvas.image,key=="slim")

    def choose_pose(self,key):
        self.preview_options.setProperty("pose", key)
        pose=("stand","walk","wave").index(key)
        for view in (self.model_canvas,self.preview,self.comparison):
            view.set_pose(pose)

    def choose_view_mode(self,key):
        self.preview_options.setProperty("viewMode", key)
        self.set_view_mode(key=="views")

    def set_paint_mode(self,key):
        self.tools.setProperty("paintMode", key)
        painting=key=="model"
        self.update_visibility()
        self.preview_options.setProperty("modelPainting", painting)
        self.set_view_mode(painting or self.preview_options.property("viewMode")=="views")
        self.set_status(t("左键绘制，右键旋转，滚轮缩放。") if painting else
                            t("点击模型选择部位，拖动缩略图移动视口。"))

    def set_layer(self,enabled):
        self.preview_options.setProperty("outer", enabled)
        self.model_canvas.outer=enabled
        self.model_canvas.update()
        self.comparison.outer=enabled
        self.preview.outer=enabled
        self.filter_regions()
        self.preview.update()
        self.comparison.update()

    def set_color(self,color):
        self.canvas.color=color
        self.palette_panel.setProperty("selectedColor", color)
        if color.hsvHueF() >= 0:
            self.palette_panel.setProperty("selectedHue", color.hsvHueF())
        self.select_tool("brush")

    def choose_color(self):
        self.palette_panel.setVisible(not self.palette_panel.isVisible())

    def select_tool(self,key):
        self.canvas.tool=key
        self.tools.setProperty("tool", key)

    def toggle_grid(self,enabled):
        self.canvas.grid=enabled
        for view in (self.canvas,self.preview,self.comparison,self.model_canvas):
            view.update()

    def set_atlas_zoom(self, value):
        self.region_options.setProperty("atlasZoom", value)
        self.canvas.set_zoom(value / 100)

    def set_preview_zoom(self,value):
        self.region_options.setProperty("previewZoom", value)
        for view in (self.preview,self.comparison):
            view.zoom=value/100
            view.update()

    def set_part(self, display, index, enabled):
        parts = self.visible_parts if display else self.edit_parts
        if enabled:
            parts.add(index)
        else:
            parts.discard(index)
        self.sync_parts(display)

    def toggle_column(self, display):
        parts = self.visible_parts if display else self.edit_parts
        if len(parts) == len(PART_NAMES):
            parts.clear()
        else:
            parts.update(range(len(PART_NAMES)))
        self.sync_parts(display)

    def sync_parts(self, display):
        parts = self.visible_parts if display else self.edit_parts
        self.region_options.setProperty("shown" if display else "editable",
                                        [i in parts for i in range(len(PART_NAMES))])
        if display:
            self.update_visibility()
        else:
            self.filter_regions()

    def update_visibility(self):
        visible = self.visible_parts
        for view in (self.preview,self.comparison,self.model_canvas):
            view.visible_parts=visible
            view.update()
        # Preview visibility must never prevent painting the independent flat atlas.
        self.canvas.visible_parts=visible if self.tools.property("paintMode")=="model" else set(range(6))
        self.canvas.rebuild_mask()
        self.canvas.update()

    def filter_regions(self):
        self.update_visibility()
        self.canvas.select(r.number for r in regions(self.canvas.slim)
                           if r.part in self.edit_parts and r.layer==int(self.preview.outer))

    def select_face(self,number):
        part=regions(self.canvas.slim)[number-1].part
        self.edit_parts = {part}
        self.sync_parts(False)
        bounds=self.canvas.mask_region.boundingRect()
        factor=next(f for f in (8,4,2,1) if 64//f>=max(bounds.width(),bounds.height()))
        self.set_atlas_zoom(100*factor)
        self.canvas.center_view(bounds.center())

    def toggle_guides(self,checked):
        self.model_canvas.update()
        self.canvas.guides=checked
        self.preview.update()
        self.comparison.update()
        self.canvas.update()

    def show_numbers(self,show):
        self.model_canvas.update()
        self.canvas.numbered=show
        self.canvas.update()
        self.preview.update()
        self.comparison.update()

    def identify(self):
        self.show_numbers(True)
        self.label_timer.start()

    def set_view_mode(self,index):
        self.comparison.three_views=bool(index)
        self.preview.three_views=bool(index)
        self.preview.update()
        self.comparison.update()

    def select_source(self,index):
        self.preview_options.setProperty("sourceIndex", index)
        compared=index==2 and self.player_skin is not None
        if compared:
            self.comparison.reference,self.comparison.slim=self.player_skin
            self.comparison.caption=self.preview_options.property("playerName")
            self.comparison.update()
        self.preview.caption=t('我的皮肤') if compared else ''
        if index==1 and self.player_skin:
            self.preview.reference,self.preview.slim=self.player_skin
        else:
            self.preview.reference=None
            self.preview.slim=self.canvas.slim
        self.preview.reset_camera()
        self.preview.update()
        self.comparison.update()

    def clear_preview(self):
        self.select_source(0)

    def copy_reference(self):
        if self.player_skin:
            img,slim=self.player_skin
            self.canvas.replace(img,slim)
            self.clear_preview()

    def open_png(self, path):
        if path:
            try:
                reader=QImageReader(path,b'png')
                if (reader.size().width(),reader.size().height()) not in ((64,64),(64,32)):
                    raise ValueError('请选择 64×64 或 64×32 的皮肤 PNG')
                self.canvas.replace(normalize(reader.read()))
                self.clear_preview()
            except ValueError as e:
                self.set_status(str(e))

    def references(self, urls):
        files = [url.toLocalFile() for url in urls]
        for path in files[:3-len(self.refs)]:
            reader=QImageReader(path)
            size=reader.size()
            if size.isValid() and size.width()*size.height()<=24000000:
                reader.setAutoTransform(True)
                reader.setScaledSize(size.scaled(256,256,Qt.KeepAspectRatio))
                img=reader.read()
                if not img.isNull():
                    self.refs.append(img)
        urls = ["data:image/png;base64," + base64.b64encode(service.png_bytes(img)).decode("ascii") for img in self.refs]
        self.rootObject().setProperty("thumbnails", urls)
        self.set_status(t('参考图')+f' {len(self.refs)}/3')

    def clear_references(self):
        self.refs.clear()
        self.rootObject().setProperty("thumbnails", [])


    def run_job(self,kind,button,fn):
        button.setEnabled(False)
        self.set_status(t('正在处理…'))
        def worker():
            try:
                result,error=fn(),''
            except Exception as e:
                result,error=None,str(e)
            self.completed.emit(kind,result,error)
        threading.Thread(target=worker,daemon=True).start()

    def find_player(self, name):
        self.run_job('lookup', self.lookup, lambda: (name, service.lookup(name)))

    def finished_job(self,kind,result,error):
        {'lookup': self.lookup, 'import': self.import_button, 'upload': self.publish}[kind].setEnabled(True)
        if error:
            self.set_status(error)
        elif kind == 'import':
            self.canvas.replace(*result)
            self.clear_preview()
            self.set_status(t('已导入皮肤，可撤销。'))
        elif kind=='lookup':
            name,self.player_skin=result
            self.preview_options.setProperty("playerName", name)
            self.select_source(1)


            self.set_status(t('正在预览玩家皮肤，点「复制到画布」可继续编辑。'))
        else:
            self.set_status(t('已上传到正版账号'))

    def chat_prompt(self,question):
        return chat.prompt(question,self.canvas,self.refs)

    def apply_ai(self):
        text=self.launcher.ai_dock.latest_reply()
        try:
            result=chat.apply_reply(self.canvas.image,text)
            from PySide6.QtGui import QPainter
            merged=self.canvas.image.copy()
            painter=QPainter(merged)
            painter.setClipRegion(self.canvas.paint_region)
            painter.setCompositionMode(QPainter.CompositionMode_Source)
            painter.drawImage(0,0,result)
            painter.end()
            self.canvas.replace(merged)
            self.clear_preview()
            return self.set_status(t('已应用 AI 绘图，可撤销。'))
        except (ValueError,TypeError,KeyError):
            return self.set_status(t('最新回复中没有有效的像素绘图。'))

    def save_skin(self, url, upload):
        path = url.toLocalFile()
        if not path:
            return
        from PySide6.QtCore import QSaveFile,QIODevice
        f=QSaveFile(path)
        if not f.open(QIODevice.WriteOnly) or not self.canvas.image.save(f,'PNG') or not f.commit():
            self.set_status(t('无法保存 PNG，请选择其他位置。'))
            return
        self.set_status(path)
        if not upload:
            return
        settings=load_settings()
        cred=settings.get('ms_credentials') or {}
        if settings.get('login_method')!='microsoft' or not cred.get('access_token'):
            self.set_status(t('PNG 已保存。请切换到已登录的正版账号后上传。'))
            return
        name=cred.get('username','Minecraft')
        self.pending_upload = (cred['access_token'], service.png_bytes(self.canvas.image), self.canvas.slim)
        self.file_dialogs.confirmUpload(t("将这张皮肤应用到 {name}？").format(name=name))

    def finish_upload_confirmation(self, confirmed):
        pending, self.pending_upload = self.pending_upload, None
        if confirmed and pending:
            self.run_job("upload", self.publish, lambda: service.upload(*pending))


def _bind_skin_studio(controller, root, host, launcher):
    """Bind the skin studio controller to an existing SkinStudio.qml root."""
    controller.launcher = launcher
    controller.host = host
    controller._root = root
    controller.refs=[]
    controller.player_skin=None
    controller.canvas=Canvas()
    controller.preview=Preview(controller.canvas)
    controller.preview.faceClicked.connect(controller.select_face)
    controller.model_canvas=Preview(controller.canvas)
    controller.model_canvas.editable=True
    controller.model_canvas.setCursor(Qt.CrossCursor)
    controller.canvas.viewChanged.connect(controller.model_canvas.update)
    controller.comparison=Preview(controller.canvas)
    controller.comparison.faceClicked.connect(controller.select_face)
    controller.completed.connect(controller.finished_job)
    item = lambda name: root.findChild(QObject, name)
    controller.tools = item("tools")
    controller.preview_options = item("options")
    controller.region_options = item("regions")
    controller.palette_panel = item("palette")
    controller.guide = item("guide")
    controller.import_button = item("import")
    controller.file_dialogs = item("skinFileDialogs")
    controller.lookup = item("lookup")
    controller.publish = item("publish")
    controller.overview = Overview(controller.canvas)
    for surface, slot in ((controller.canvas, "atlasSlot"), (controller.model_canvas, "modelSlot"),
                          (controller.preview, "previewSlot"), (controller.comparison, "comparisonSlot"),
                          (controller.overview, "overviewSlot")):
        surface.mount(item(slot))
    actions = {"back": controller.backRequested.emit, "atlas": lambda: controller.set_paint_mode("atlas"),
               "model": lambda: controller.set_paint_mode("model"), "brush": lambda: controller.select_tool("brush"),
               "erase": lambda: controller.select_tool("erase"), "classic": lambda: controller.set_model("classic"),
               "slim": lambda: controller.set_model("slim"), "undo": controller.canvas.undo, "redo": controller.canvas.redo}
    controller.tools.action.connect(lambda key: actions[key]())
    controller.tools.mirrorChangedByUser.connect(lambda enabled: setattr(controller.canvas, "mirrored", enabled))
    controller.guide.dismissed.connect(controller.dismiss_guide)
    controller.palette_panel.picked.connect(controller.set_color)
    controller.screen_picker = ScreenPicker(host, controller.rootObject())
    controller.screen_picker.picked.connect(controller.set_color)
    controller.screen_picker.notice.connect(lambda message: root.setProperty("notice", message))
    root.desktopColor.connect(controller.set_color)
    controller.set_color(controller.canvas.color)
    controller.edit_parts = set(range(len(PART_NAMES)))
    controller.visible_parts = controller.edit_parts.copy()
    controller.region_options.partChosen.connect(controller.set_part)
    controller.region_options.columnChosen.connect(controller.toggle_column)
    controller.region_options.gridChosen.connect(controller.toggle_grid)
    controller.region_options.guidesChosen.connect(controller.toggle_guides)
    controller.region_options.identifyRequested.connect(controller.identify)
    controller.region_options.atlasZoomChosen.connect(controller.set_atlas_zoom)
    controller.region_options.previewZoomChosen.connect(controller.set_preview_zoom)
    controller.label_timer=QTimer(host,singleShot=True,interval=4000)
    controller.label_timer.timeout.connect(lambda:controller.show_numbers(False))
    for view in (controller.preview,controller.comparison):
        view.zoomChanged.connect(lambda factor:controller.set_preview_zoom(round(100*factor)))
    controller.preview_options.playerChosen.connect(controller.find_player)
    controller.preview_options.sourceChosen.connect(controller.select_source)
    controller.preview_options.viewChosen.connect(controller.choose_view_mode)
    controller.preview_options.poseChosen.connect(controller.choose_pose)
    controller.preview_options.layerChosen.connect(controller.set_layer)
    controller.import_button.opening.connect(controller.refresh_accounts)
    controller.import_button.fileChosen.connect(lambda url: controller.open_png(url.toLocalFile()))
    controller.import_button.accountChosen.connect(lambda uid: controller.run_job("import", controller.import_button, lambda: service.profile_skin(uid)))
    controller.import_button.presetChosen.connect(lambda name, slim: controller.run_job("import", controller.import_button, lambda: presets.load(name, slim)))
    controller.file_dialogs.referencesChosen.connect(controller.references)
    controller.file_dialogs.saveChosen.connect(controller.save_skin)
    controller.file_dialogs.uploadDecision.connect(controller.finish_upload_confirmation)
    controller.pending_upload = None
    page_actions = {"back": controller.backRequested.emit,
                    "undo": controller.canvas.undo, "redo": controller.canvas.redo,
                    "swatch": controller.choose_color, "dropper": lambda: controller.select_tool("brush" if controller.canvas.tool == "pick" else "pick"),
                    "screen": controller.screen_picker.begin, "lookup": controller.preview_options.askPlayer,
                    "copy": controller.copy_reference, "backPreview": controller.clear_preview,
                    "references": controller.file_dialogs.pickReferences, "clearRefs": controller.clear_references,
                    "replay": controller.replay_guide, "exportPng": lambda: controller.file_dialogs.saveSkin(False),
                    "publish": lambda: controller.file_dialogs.saveSkin(True)}
    root.action.connect(lambda key: page_actions[key]())
    controller.canvas.picked.connect(controller.set_color)
    controller.canvas.changed.connect(controller.edited)
    controller.filter_regions()


class SkinStudioScene(SkinStudioController, QObject):
    backRequested=Signal()
    completed=Signal(str,object,str)
    def __init__(self, host, root, launcher):
        super().__init__(host)
        _bind_skin_studio(self, root, host, launcher)

    def rootObject(self):
        return self._root


def __getattr__(name):
    if name != 'SkinStudio':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class SkinStudio(SkinStudioController, QuickSurface):
        backRequested=Signal()
        completed=Signal(str,object,str)
        def __init__(self,launcher):
            super().__init__("SkinStudio.qml", {"config": scene_config()})
            self.setWindowTitle(t('皮肤画板'))
            self.resize(1060,660)
            self.launcher=launcher
            _bind_skin_studio(self, self.rootObject(), self.launcher, launcher)
    globals()['SkinStudio'] = SkinStudio
    return SkinStudio
