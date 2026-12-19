"""Credits and translated content for the launcher's About page."""
from launcher_app.core.i18n import t
from launcher_app.core.updater import VERSION


COMPONENTS = [
    ("Qt for Python / PySide6", "随程序运行", "LGPL-3.0 / GPL-3.0 / 商业许可",
     "构建启动器的桌面界面。", "https://doc.qt.io/qtforpython-6/",
     "https://doc.qt.io/qtforpython-6/licenses.html"),
    ("Requests", "随程序运行", "Apache-2.0",
     "处理版本清单、资源、登录和模型下载等网络请求。", "https://github.com/psf/requests",
     "https://github.com/psf/requests/blob/main/LICENSE"),
    ("psutil", "随程序运行", "BSD-3-Clause",
     "检测可用内存并记录游戏进程的资源占用。", "https://github.com/giampaolo/psutil",
     "https://github.com/giampaolo/psutil/blob/master/LICENSE"),
    ("cryptography", "可选功能", "Apache-2.0 或 BSD",
     "用于验证第三方插件的 Ed25519 签名。", "https://github.com/pyca/cryptography",
     "https://github.com/pyca/cryptography/blob/main/LICENSE"),
    ("pywebview", "可选界面", "BSD-3-Clause",
     "使用系统 WebView 承载网页界面，不随程序打包 Chromium。", "https://github.com/r0x0r/pywebview",
     "https://github.com/r0x0r/pywebview/blob/master/LICENSE"),
    ("llama.cpp", "本地 AI 运行时", "MIT",
     "在本机运行可选的小型语言模型。", "https://github.com/ggml-org/llama.cpp",
     "https://github.com/ggml-org/llama.cpp/blob/master/LICENSE"),
    ("Qwen3.5-0.8B", "按需下载模型", "Apache-2.0",
     "为本地 AI 提供基础模型；只在用户选择本地模型时下载。", "https://huggingface.co/Qwen/Qwen3.5-0.8B",
     "https://huggingface.co/Qwen/Qwen3.5-0.8B/blob/main/LICENSE"),
    ("EasyTier", "启用联机插件后自动准备", "LGPL-3.0",
     "为虚拟局域网联机提供底层组网能力。它是独立项目；启动房间由用户操作触发。",
     "https://github.com/EasyTier/EasyTier",
     "https://github.com/EasyTier/EasyTier/blob/main/LICENSE"),
    ("Terracotta / 陶瓦联机", "启用联机插件后自动准备", "AGPL-3.0-or-later（含独立程序集成例外）",
     "感谢 burningtnt 开发陶瓦联机，为跨启动器 Minecraft 房间码联机提供能力。AMCL 下载原版程序并通过其进程间接口连接。",
     "https://github.com/burningtnt/Terracotta",
     "https://github.com/burningtnt/Terracotta/blob/master/LICENSE"),
    ("PyInstaller", "仅用于构建", "GPL-2.0-or-later（含启动器例外）",
     "把开发版本构建为可分发的 Windows 程序。", "https://pyinstaller.org/",
     "https://pyinstaller.org/en/stable/license.html"),
]


def software_info_properties():
    cards = [{"name": t(name), "meta": f"{t(role)} · {t(license_name)}",
              "body": t(body), "projectUrl": project, "licenseUrl": license_url}
             for name, role, license_name, body, project, license_url in COMPONENTS]
    return {"cards": cards, "labels": {
        "version": t("当前版本：{v0}").format(v0=VERSION),
        "description": t("Minecraft 实例、资源、联机与 AI 辅助管理工具。"),
        "productLinks": t('<a href="https://github.com/erfanyo/Agent_Minecraft_Launcher">源代码</a>　·　<a href="https://github.com/erfanyo/Agent_Minecraft_Launcher/blob/main/LICENSE">GPL-3.0-only 许可证</a>'),
        "thanks": t("鸣谢"), "project": t("项目主页"), "license": t("许可证"),
        "thanksHint": t("感谢这些项目为启动器的界面、下载、诊断、AI 和联机功能提供基础能力。"),
        "services": t("服务与社区"),
        "serviceLinks": t('资源搜索与兼容版本查找使用 <a href="https://modrinth.com">Modrinth</a>；Minecraft 文件的国内镜像加速由 <a href="https://bmclapidoc.bangbang93.com">BMCLAPI</a> 提供。这些是独立的外部服务，是否使用由下载策略和用户操作决定。'),
    }}


def software_info_page():
    from launcher_app.ui.workspace.quick_surface import QuickSurface
    return QuickSurface("SoftwareInfo.qml", software_info_properties())
