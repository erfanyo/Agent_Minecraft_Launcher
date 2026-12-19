"""Qt Quick assistant controls and presentation helpers."""
import os
import time

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtGui import QImage

from launcher_app.core.i18n import t
from launcher_app.ui.ui_style import warning_color


def estimate_tokens(text: str) -> int:
    """近似估算 token 数:中文≈1字/token,英文≈4字符/token,再算消息开销。
    只用于上下文占用环的显示,不追求精确(不引入分词库)。"""
    if not text:
        return 4
    cjk = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
    other = len(text) - cjk
    return max(1, cjk + other // 4) + 4


# 已知会"看图"(多模态)的模型名关键词。命中才认为支持多模态,否则默认不显示图片功能。
_VISION_MODEL_HINTS = (
    "vision", "vl", "vl-", "4o", "gpt-4", "gpt-4o", "o1", "gemini", "claude-3", "claude-4",
    "llava", "qwen-vl", "qwen2.5-vl", "qwen2-vl", "glm-4v", "internvl", "intern-vl",
    "minicpm-v", "pixtral", "moondream", "cogvlm", "yi-vl", "step-1v", "deepseek-vl",
)


def model_supports_vision(provider: str | None, model: str | None) -> bool | None:
    """粗判某模型是否支持看图(多模态)。

    返回:
    - True  : 支持看图(命中已知视觉模型或 provider 预设 openrouter)→ 显示图片相关按钮;
    - False : 明确不支持看图(内置本地模型、DeepSeek 官方 chat/reasoner)→ 隐藏;
    - None  : 无法判断(本地/自定义/未知模型)→ 交由用户手动开关 ai_multimodal 决定。

    依据:先看 provider 预设(local_builtin 不支持 / openrouter 默认支持),再看模型名关键词
    (含 vision/vl 等,或 gpt-4o/gemini/claude 等已知视觉系列)。
    """
    name = (model or "").strip().lower()
    if provider == "local_builtin":
        return False          # 内置本地模型(目前 xLAM/Qwen3.5)不支持图片
    if provider == "openrouter":
        return True           # OpenRouter 聚合多模型,默认按支持看图处理(用户可取消勾选覆盖)
    if provider == "deepseek" and "vl" not in name and "vision" not in name:
        return False          # DeepSeek 官方 chat/reasoner 不支持图片
    if not name:
        return None
    for hint in _VISION_MODEL_HINTS:
        if hint in name:
            return True
    return None               # 未知模型:保守,交给手动开关


def collect_screenshots(game_dir: str, limit: int = 30) -> list:
    """收集最近的游戏截图(按修改时间新→旧,最多 limit 张)。
    截图位置:未版本隔离 → <game_dir>/screenshots;隔离 → <game_dir>/versions/<id>/screenshots。"""
    dirs = [os.path.join(game_dir, "screenshots")]
    versions_dir = os.path.join(game_dir, "versions")
    if os.path.isdir(versions_dir):
        try:
            for name in os.listdir(versions_dir):
                dirs.append(os.path.join(versions_dir, name, "screenshots"))
        except OSError:
            pass
    rows = []
    for d in dirs:
        if not os.path.isdir(d):
            continue
        try:
            files = os.listdir(d)
        except OSError:
            continue
        for f in files:
            if f.lower().endswith((".png", ".jpg", ".jpeg")):
                p = os.path.join(d, f)
                try:
                    rows.append((os.path.getmtime(p), p))
                except OSError:
                    continue
    rows.sort(reverse=True)
    return [p for _m, p in rows[:limit]]


def recent_screenshot_entries(game_dir: str, limit: int = 30):
    """整理最近截图:QML 只拿显示字段,路径留在 Python 控制层按序号回查。"""
    rows, paths = [], []
    for path in collect_screenshots(game_dir, limit=limit):
        try:
            modified = os.path.getmtime(path)
        except OSError:
            continue
        rows.append({"url": QUrl.fromLocalFile(path).toString(),
                     "name": os.path.basename(path),
                     "date": time.strftime("%m-%d %H:%M", time.localtime(modified))})
        paths.append(path)
    return rows, paths


def screenshot_hint(count: int) -> str:
    return (t('共找到最近 {v0} 张截图:双击添加,或选中多张点[添加]').format(v0=count) if count
            else t('还没有截图。游戏里按 F2 截图后会自动存到 .minecraft 里(启动器会自动找到)。'))


def screenshot_labels() -> dict:
    return {"title": t("最近截图"), "add": t("添加选中"), "cancel": t("取消")}


class ScreenshotPicker(QObject):
    """嵌入式最近截图页:管理行数据、多选与回传所选路径。"""

    picked = Signal(list)
    dismissed = Signal()

    def __init__(self, form, parent=None):
        super().__init__(parent)
        self.form = form
        self.paths = []
        self.form.accepted.connect(self._accept)
        self.form.dismissed.connect(self._dismiss)

    def open(self, game_dir):
        rows, paths = recent_screenshot_entries(game_dir)
        self.paths = paths
        self.form.setProperty("shots", rows)
        self.form.setProperty("hint", screenshot_hint(len(rows)))
        self.form.reset()

    def close(self):
        """程序化取消(例如进入 AI 模式前收起选择页),不添加图片。"""
        self.form.reset()
        self.dismissed.emit()

    def selected_indexes(self) -> list:
        value = self.form.property("selected")
        if value is None:
            return []
        if hasattr(value, "toVariant"):
            value = value.toVariant()
        try:
            return [int(index) for index in value]
        except (TypeError, ValueError):
            return []

    def _accept(self):
        chosen = [self.paths[index] for index in self.selected_indexes()
                  if 0 <= index < len(self.paths)]
        self.form.reset()
        self.picked.emit(chosen)

    def _dismiss(self):
        self.form.reset()
        self.dismissed.emit()


# ---------------- 纯 UI 类 ----------------
def assistant_text_dialog(parent, title, prompt, initial="", *, editable=True, confirm_only=False, extra_label="", extra_action=None):
    from launcher_app.ui.workspace.quick_dialog import QuickDialog
    dialog = QuickDialog(parent, "AiTextDialog.qml", title, (560, 220) if editable else (650, 500), {
        "extraLabel": extra_label, "prompt": prompt, "initialText": initial, "editable": editable, "confirmOnly": confirm_only,
        "acceptText": t("确定") if editable or confirm_only else t("关闭"), "cancelText": t("取消"),
    })
    if extra_action is not None:
        dialog.content.extraRequested.connect(extra_action)
    try:
        dialog.exec()
        return dialog.content.property("value"), dialog.content.property("accepted")
    finally:
        dialog.deleteLater()


EFFORT_LEVELS = ("none", "minimal", "low", "medium", "high", "xhigh")
EFFORT_LABELS = {
    "none": "无", "minimal": "极轻", "low": "轻",
    "medium": "均衡", "high": "深", "xhigh": "极深",
}


def composer_labels():
    labels = {"preferences": t("偏好/权限"), "model": t("模型"), "send": "↑", "test": "🛠",
              "image": "📷", "recent": "🖼", "warning": warning_color(),
              "stopTip": t("停止任务"), "sendTip": t("发送(Enter)"), "testTip": t("自测工具调用:让模型调用一个工具,看它支不支持"),
              "imageTip": t("添加图片(也支持 Ctrl+V 粘贴截图)"), "recentTip": t("最近截图:从 .minecraft 里选游戏内 F2 截图"),
              "preferencesTip": t("回答方式 / 操作确认 / 文件权限"), "modelTip": t("选择模型 / 调思考程度(内置模型=模拟悟程度)"),
              "manageModels": t("配置模型…")}
    labels.update({key: t(value) for key, value in
                   {"copy":"复制","cut":"剪切","paste":"粘贴","remove":"删除","undo":"撤销","redo":"重做","all":"全选"}.items()})
    labels.update(extra=t("选项不够？可以补充说明"), cancel=t("取消"), ok=t("确定"),
                  applySkin=t("应用 AI 最新绘图"), skinTip=t("皮肤画板"))
    return labels


class _ChatInput(QObject):
    """Multiline Qt Quick composer shared by the dock and the focus workspace."""
    returnPressed = Signal()
    sendClicked = Signal()
    stopClicked = Signal()
    questionSubmitted = Signal(list)
    questionCanceled = Signal()
    applySkin = Signal()
    testClicked = Signal()
    imageClicked = Signal()
    recentClicked = Signal()
    preferencesClicked = Signal()
    modelEffortClicked = Signal()
    modelSettingsClicked = Signal()
    imagePasted = Signal(QImage)

    def __init__(self, view, root=None):
        super().__init__(view)
        self.view = view
        root = root if root is not None else view.rootObject()
        self.area = root.findChild(QObject, "inputArea")
        self.area.setVisible(True)
        self.form = root.findChild(QObject, "composer")
        self.question = root.findChild(QObject, "question")
        self.question.submit.connect(lambda values: self.questionSubmitted.emit(values.toVariant()))
        self.question.cancel.connect(self.questionCanceled)
        root.findChild(QObject, "skinTools").action.connect(lambda _: self.applySkin.emit())
        signals = {"enter": self.returnPressed, "send": self.sendClicked, "stop": self.stopClicked, "test": self.testClicked,
                   "image": self.imageClicked, "recent": self.recentClicked,
                   "preferences": self.preferencesClicked, "model": self.modelEffortClicked}
        self.form.action.connect(lambda key: signals[key].emit())
        self.form.manageModels.connect(self.modelSettingsClicked)
        self.form.pasteRequested.connect(self.paste)

    def show_question(self, question, options):
        self.area.setProperty("asking", True)
        self.view.setFocus()
        self.question.start(question or t("你想要哪个？"), [str(o) for o in options or []])

    def hide_question(self):
        self.area.setProperty("asking", False)
        if self.view.hasFocus():
            self.form.focusInput()

    def paste(self):
        image = QGuiApplication.clipboard().image()
        if not image.isNull():
            if self.vision_enabled():
                self.imagePasted.emit(image)
        else:
            self.form.pasteText()

    def set_usage(self, used, limit):
        self.form.setProperty("limit", max(1, limit))
        self.form.setProperty("used", max(0, used))

    def set_has_model(self, on):
        self.form.setProperty("hasModel", bool(on))
        self._refresh_placeholder()

    def model_selected(self):
        return self.form.property("hasModel")

    def set_vision_enabled(self, on):
        self.form.setProperty("vision", bool(on))
        self._refresh_placeholder()

    def vision_enabled(self):
        return self.form.property("vision")

    def _refresh_placeholder(self):
        if not self.model_selected():
            hint = t("请先在设置 → AI 助手里选择模型")
        elif self.vision_enabled():
            hint = t("问 AI 任何问题…(Enter 发送, Shift+Enter 换行;Ctrl+V 可粘贴图片)")
        else:
            hint = t("问 AI 任何问题…(Enter 发送, Shift+Enter 换行)")
        self.setPlaceholderText(hint)

    def setPlaceholderText(self, text):
        self.form.setProperty("hint", text)

    def setText(self, text):
        self.form.setProperty("draft", text)

    def clear(self):
        self.setText("")

    def text(self):
        return self.form.property("draft")

    def setFocus(self, *args):
        self.view.setFocus(*args)
        self._focus_draft()

    def _focus_draft(self, attempt=0):
        if not self.view.isVisible() or (attempt and not self.view.hasFocus()):
            return
        draft = self.form.findChild(QObject, "draft")
        window = self.view.quickWindow()
        active = window.activeFocusItem() if window is not None else None
        # A user may have chosen another Quick control during a native transition.
        if draft.property("activeFocus") or (attempt and active is not None):
            return
        self.form.focusInput()
        if draft.property("activeFocus"):
            return
        active = window.activeFocusItem() if window is not None else None
        if active is None and attempt < 5:
            # Reparenting can deliver QWidget focus several events before the
            # Quick scene is ready. Retry briefly, never indefinitely.
            QTimer.singleShot(40, self, lambda: self._focus_draft(attempt + 1))
