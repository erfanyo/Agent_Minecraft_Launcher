"""First launch choices, directory checks and optional AI setup."""
import json
import os
from pathlib import Path

from PySide6.QtCore import QObject, QSize, QUrl

import paths
from settings import load_settings, save_settings
from launcher_app.ai.quick_settings import ConnectionForm, properties
from launcher_app.core.i18n import t
from launcher_app.core.path_validation import PathAssessment, _inside, assess_game_path
from launcher_app.ui.workspace.quick_dialog import QuickDialog

ROOT = Path(__file__).resolve().parents[2]


class OnboardingDialog(QuickDialog):
    def __init__(self, parent=None):
        self.settings = load_settings()
        self.want_tutorial = False
        self._confirmed_path = None
        guide_path = ROOT / "docs" / "siliconflow-tutorial.md"
        try:
            guide = guide_path.read_text(encoding="utf-8")
        except OSError:
            guide = t("教程加载失败，可查看 docs/siliconflow-tutorial.md")
        labels = {key: t(value) for key, value in {
            "welcome": "欢迎!先确认一下你对 Minecraft 熟悉程度", "welcomeHint": "接下来先选好游戏目录。AI 助手是可选增强，想用时再配置即可。",
            "newbie": "新手", "newbieHint": "第一次用 / 想熟悉一下（推荐，自动进教程）",
            "veteran": "老手", "veteranHint": "我懂 Minecraft，自己摸索就行",
            "path": "第一步 · 选择游戏文件位置", "pathHint": "可以选择新目录，也可以选择已有的 .minecraft 来读取实例。",
            "browse": "浏览…", "defaultDir": "用默认位置", "back": "上一步", "next": "下一步", "finish": "完成",
            "ai": "可选 · 连接 AI 助手", "skipHint": "可以直接完成，以后在设置里配置。",
            "localHint": "本地模型适合基础问答和简单指令。复杂推理和多步任务可以选择云端模型。",
            "guide": "教程 · 免费拿硅基流动(SiliconFlow) API 密钥", "keep": "仍然使用", "change": "返回修改",
        }.items()}
        super().__init__(parent, "Onboarding.qml", t("欢迎使用 Agent Minecraft Launcher"), (920, 680), {
            "labels": labels, "connection": properties(self.settings), "guide": guide,
            "guideBase": QUrl.fromLocalFile(str(guide_path)), "directory": self.settings.get("game_dir") or paths.DEFAULT_GAME_DIR,
            "defaultDirectory": paths.DEFAULT_GAME_DIR,
            "images": [QUrl.fromLocalFile(str(ROOT / "onboarding-images" / name)) for name in ("newbie.png", "veteran.png")],
        })
        self.setMinimumSize(QSize(520, 420))
        self.ai_form = ConnectionForm(self, self.settings, self.content.findChild(QObject, "connectionForm"))
        self.content.directoryChanged.connect(self._check_path)
        self.content.advance.connect(self._advance)
        self.content.chooseFolder.connect(lambda url: self.content.setProperty("directory", url.toLocalFile()))
        self._check_path()

    def _check_path(self):
        self._confirmed_path = None
        self.content.setProperty("awaitingConfirmation", False)
        path = self.content.property("directory").strip()
        assessment = assess_game_path(path)
        lines = list(assessment.errors) + list(assessment.warnings)
        if path and not assessment.errors:
            versions = Path(path) / "versions"
            try:
                if versions.is_dir():
                    names = sorted(p.name for p in versions.iterdir() if not p.name.startswith(".") and p.is_dir())
                    lines.append(t("检测到 {v0} 个实例").format(v0=len(names)) + "  " + "、".join(names[:5]))
                elif not Path(path).exists():
                    lines.append(t("该目录还不存在，确认后启动器会自动创建它。"))
                else:
                    lines.append(t("这是一个文件夹，启动器会把它作为游戏目录使用。"))
            except OSError as error:
                lines.append(str(error))
        self.content.setProperty("browseFrom", QUrl.fromLocalFile(os.path.abspath(path or paths.DEFAULT_GAME_DIR)))
        self.content.setProperty("pathInfo", "\n".join(lines))

    def _advance(self, confirm=False):
        step = self.content.property("step")
        if step == 0:
            self.content.setProperty("step", 1)
            return
        path = self.content.property("directory").strip()
        assessment = assess_game_path(path)
        normalized = os.path.normcase(os.path.abspath(path))
        if assessment.errors:
            self.content.setProperty("step", 1)
            self._check_path()
            return
        if assessment.warnings and self._confirmed_path != normalized:
            if not (confirm and self.content.property("awaitingConfirmation")):
                self.content.setProperty("step", 1)
                self.content.setProperty("awaitingConfirmation", True)
                return
            self._confirmed_path = normalized
            self.content.setProperty("awaitingConfirmation", False)
        if step == 1:
            self.content.setProperty("step", 2)
            return
        self.settings["game_dir"] = path
        if self.content.property("aiEdited"):
            self.settings.update(self.ai_form.values())
        from settings import CONFIG_PATH
        try:
            with open(CONFIG_PATH, encoding="utf-8") as stream:
                saved_memory = json.load(stream).get("memory_gb")
        except (OSError, ValueError, AttributeError):
            saved_memory = None
        if saved_memory is None:
            self.settings["memory_gb"] = 0
        save_settings(self.settings)
        paths.set_game_dir(path)
        self.want_tutorial = self.content.property("newbie")
        self.close()
