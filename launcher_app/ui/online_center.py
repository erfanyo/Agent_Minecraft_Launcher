# -*- coding: utf-8 -*-
"""
联机方案中心(灵感 #2):按场景给玩家推荐联机方案,附官网链接一键打开。
- 现有:按场景分 tab 展示方案卡片 + 跳转官网(不内置任何第三方客户端)。
- 新增:
  A) 「帮我推荐」T/F 向导:一次一题(是/否),按决策树推荐方案,附「打开官网 / 查看教程」;
     若命中 EasyTier 且后端(ler_tools)就绪 → 显示「一键生成房间并分享」(回显 房间钥匙 + 虚拟 IP);
     命中需正版(Essential / Mojang Realms)→ 明确提示「需要正版账号」。
  B) 「教程与资料」tab:整合各方案的人类可读教程(非 CLI 方案为重点),标注「来源:联机方案调研」。
- 一切仍以浏览器/官网 + (后端)下载为准,不内置第三方客户端二进制。
"""
import random
import string

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices

from launcher_app.core.i18n import t
from launcher_app.ui.quick_center import PageHandle, QuickCenterShell, ScenePage
from launcher_app.ui.workspace.quick_theme import QML_DIR, theme


def _open_url(url: str):
    QDesktopServices.openUrl(QUrl(url))


def _open_lan_bridge_settings(owner):
    """Open the built-in online pages or their normal settings entry."""
    root = owner.window() if hasattr(owner, "window") else owner
    if not hasattr(root, "online_center"):
        root = root.parentWidget() or root
    online = getattr(root, "online_center", None)
    if online is not None and online.shell.switch_by_label("EasyTier 设置"):
        root.open_online_center()
        return
    settings_center = getattr(root, "settings_center", None)
    if settings_center is None:
        return
    if settings_center.shell.switch_by_label("联机设置"):
        root.open_settings()
        return
    root.open_settings()
    from launcher_app.ui.ui_notifications import inline_warning
    inline_warning(root, t('联机'), t('联机功能尚未正确加载，请重启启动器后重试。'))


# --------------------------------------------------------------------------
# 现有方案卡片(按场景 tab)
# --------------------------------------------------------------------------
SCHEMES = [
    ("虚拟局域网(朋友联机首选)", [
        ("EasyTier",
         "开源免费,基于 WireGuard 的 P2P 组网,国内网络可用性好;\n朋友们装上后加入同一个网络名,就像在同一 WiFi 下联机。",
         "https://github.com/EasyTier/EasyTier"),
        ("ZeroTier",
         "跨平台虚拟局域网,免费支持 25 台设备;适合天南海北的朋友远程一起玩。",
         "https://www.zerotier.com"),
        ("Radmin VPN（仅支持 Windows）",
         "安装即用,创建一个网络后朋友加入,即可像局域网一样联机,延迟低(纯 GUI,无命令行)。",
         "https://www.radmin-vpn.com"),
        ("蒲公英(Oray)",
         "国内真 VPN,跨平台(Win/Mac/Linux/Android/iOS);注册账号建网络,各端装客户端加入即组网,国内网络友好。",
         "https://pgy.oray.com"),
        ("Tailscale",
         "基于 WireGuard 的私有组网,设备多、管理方便,稳定性好。",
         "https://tailscale.com"),
    ]),
    ("内网穿透(开服但没有公网 IP)", [
        ("SakuraFrp(樱花穿透)",
         "国内最常用的内网穿透,免费节点够用,支持 Minecraft 端口转发;\n适合把家里的服务器穿到公网给全网朋友玩。",
         "https://www.natfrp.com"),
        ("frp",
         "开源自建内网穿透,需要一台有公网 IP 的小服务器做中转。",
         "https://github.com/fatedier/frp"),
    ]),
    ("联机 Mod(不想折腾网络时)", [
        ("Essential",
         "免费联机 Mod,内置好友系统;朋友们都装上后,直接在游戏里邀请进世界,无需端口映射。\n👉 到「我的版本 → 一键配置」选 Essential。",
         "https://essential.gg"),
        ("e4mc",
         "局域网一键联机 Mod:开服方装后进世界按个键即开放局域网,好友多人列表直接进。\n👉 到「我的版本 → 一键配置」选 e4mc。",
         "https://modrinth.com/mod/e4mc"),
    ]),
    ("官方方案", [
        ("Minecraft Realms",
         "Mojang 官方租赁服,无需端口映射、无需公网 IP,适合不想折腾网络的玩家。",
         "https://www.minecraft.net/realms"),
        ("官方联机渠道",
         "MC26 起 Mojang 提供的官方联机方式,关注启动器内对应的入口。",
         "https://www.minecraft.net"),
    ]),
]


# --------------------------------------------------------------------------
# 推荐决策树元数据
# --------------------------------------------------------------------------
SCHEME_META = {
    "EasyTier": {
        "name": "EasyTier",
        "desc": "开源免费的虚拟局域网(LGPL-3.0,基于 WireGuard 的 P2P 组网),免账号、免中心服、跨平台;\n"
                "朋友们装上后用同一「房间名 + 密钥」加入,就像在同一个 WiFi 下联机。",
        "url": "https://github.com/EasyTier/EasyTier",
        "needs_genuine": False, "easytier": True,
    },
    "ZeroTier": {
        "name": "ZeroTier",
        "desc": "跨平台虚拟局域网:网络所有者注册账号建网络,把 16 位网络 ID 发给好友加入(好友无需账号)。",
        "url": "https://www.zerotier.com",
        "needs_genuine": False, "easytier": False,
    },
    "Radmin VPN": {
        "name": "Radmin VPN（仅支持 Windows）",
        "desc": "Windows 专用,安装即用;创建网络后朋友加入即可像局域网一样联机,延迟低。",
        "url": "https://www.radmin-vpn.com",
        "needs_genuine": False, "easytier": False,
    },
    "frp": {
        "name": "frp(内网穿透)",
        "desc": "开源端口映射(Apache-2.0);需要一台有公网 IP 的服务器(如 VPS)跑服务端 frps;\n"
                "把家里的服务器穿到公网,朋友用「公网IP:端口」直连。",
        "url": "https://github.com/fatedier/frp",
        "needs_genuine": False, "easytier": False,
    },
    "playit.gg": {
        "name": "playit.gg",
        "desc": "托管端口映射:免公网 IP、免自建服务器,走它家免费中继即可把本地游戏端口开放给全网;需联网。",
        "url": "https://playit.gg",
        "needs_genuine": False, "easytier": False,
    },
    "Essential": {
        "name": "Essential(联机 Mod)",
        "desc": "免费联机 Mod(需 Fabric/Forge),内置好友系统;朋友们都装上后在游戏里直接邀请进世界,\n无需端口映射。\n👉 到「我的版本 → 一键配置」选 Essential,启动器会自动按你的版本装好。",
        "url": "https://essential.gg",
        "needs_genuine": True, "easytier": False,
    },
    "e4mc": {
        "name": "e4mc(局域网一键联机 Mod)",
        "desc": "开服方装这个 Mod 后,进世界按一个键就能把服务器开放到局域网(无需手动对局域网开放);\n好友在游戏多人列表直接看到就能进。\n👉 到「我的版本 → 一键配置」选 e4mc,启动器会自动按你的版本装好。",
        "url": "https://modrinth.com/mod/e4mc",
        "needs_genuine": False, "easytier": False,
    },
    "Mojang Realms": {
        "name": "Minecraft Realms(官方)",
        "desc": "Mojang 官方租赁服:无需端口映射、无需公网 IP,适合不想折腾网络的玩家;需订阅。\n👉 到「我的版本 → 一键配置」看看有没有支持的方案。",
        "url": "https://www.minecraft.net/realms",
        "needs_genuine": True, "easytier": False,
    },
}


def recommend(q1: bool, q2: bool, q3: bool, q4: bool) -> str:
    """依据 4 个「是/否」答案推荐方案(参考 `同步-联机方案调研.md` 决策树 §5)。
    q1=需要跨平台; q2=想最省事(不注册账号/不自建服务器); q3=有正版账号; q4=想开服给不在同一网络/全网的朋友。"""
    if q4:  # 想开服给全网/不在同一网络 → 需要把服务器暴露到公网(端口映射/托管)
        if q3:
            return "Mojang Realms"        # 有正版 + 不想自己开服 → 官方托管(需正版+订阅)
        return "playit.gg" if q2 else "frp"   # 省事→托管中继;否则→自建 frp(需公网 VPS)
    if q2:   # 朋友同网络,想最省事、无账号/无中心服 → EasyTier(推荐主路径)
        return "EasyTier"
    if q3:   # 有正版 + 想游戏内联机 → Essential(联机 Mod,需正版)
        return "Essential"
    return "ZeroTier" if q1 else "Radmin VPN"   # 同网、无正版:跨平台→ZeroTier;仅 Windows→Radmin


# --------------------------------------------------------------------------
# 教程与资料(来源:同步-联机方案调研.md)
# --------------------------------------------------------------------------
TUTORIALS = [
    {
        "name": "EasyTier", "scheme": "EasyTier", "cat": "虚拟局域网 · 推荐主路径",
        "text": "开源免费(LGPL-3.0)、去中心化,免账号、免中心服,跨平台(Win/macOS/Linux/手机/OpenWrt)。\n"
                "安装:Windows 可用 `winget install EasyTier.EasyTier`,或直接下载官方 Release 二进制(解压即用,跨平台);\n"
                "后端也可自动下载/安装。\n"
                "方法:朋友们各自安装 easytier-core,用同一「--network-name 房间名 + --network-secret 密钥」加入,即组成同一虚拟网;\n"
                "用 --no-tun 可免管理员、免装虚拟网卡驱动。\n"
                "要点:MC 的「局域网广播/自动发现」默认不会穿过虚拟网,所以可靠做法是——host 把本机虚拟 IP 发给朋友,\n"
                "朋友在 MC 里「直接连接(Direct Connect)」到 host 的虚拟 IP。",
        "url": "https://easytier.cn/",
    },
    {
        "name": "Essential(联机 Mod)", "scheme": "Essential", "cat": "联机 Mod · ⚠️需正版",
        "text": "免费的联机 Mod,内置好友系统。\n"
                "⚠️ 必须使用购买了 Minecraft 的微软(正版)账号登录;盗版/离线账号不能用。\n"
                "方法:把 jar 放进 mods(配合 Fabric/Forge),用正版账号登录,在游戏内邀请好友进世界——无需端口映射。",
        "url": "https://essential.gg/wiki/account-manager",
    },
    {
        "name": "Minecraft 官方(LAN / Realms)", "scheme": "Mojang Realms", "cat": "官方方案 · ⚠️需正版",
        "text": "标准多人:进世界 → 「对局域网开放(Open to LAN)」 → 得到 IP:端口;朋友用「加入服务器」填「主机IP:端口」。\n"
                "注意:若想让不在同一网络的朋友连入,host 需把该端口映射到公网(UPnP / 路由器端口映射 / Natter / frp / playit)。\n"
                "Realms:Mojang 官方托管服(订阅),不需要自设端口、无端口映射,但同样需正版账号。",
        "url": "https://www.minecraft.net/realms",
    },
    {
        "name": "ZeroTier", "scheme": "ZeroTier", "cat": "虚拟局域网(需账号)",
        "text": "跨平台虚拟局域网;网络所有者注册账号建网络,拿 16 位网络 ID。\n"
                "好友装客户端后 join 同一网络 ID 即入网(好友无需账号);虚拟 IP 由控制器分配。需管理员装服务/虚拟网卡。\n"
                "MC 里让好友「直接连接」到 host 的虚拟 IP。",
        "url": "https://www.zerotier.com",
    },
    {
        "name": "Tailscale", "cat": "虚拟局域网(需账号)",
        "text": "基于 WireGuard 的私有组网;需注册账号(官方协调服,免费版有设备数限制)。\n"
                "好友也要装客户端并加入同一 tailnet;虚拟 IP 为 100.x 段。\n"
                "可用 --authkey 无人值守自动上线;MC 里「直接连接」到 100.x 虚拟 IP。",
        "url": "https://tailscale.com",
    },
    {
        "name": "frp", "scheme": "frp", "cat": "内网穿透(需公网服务器)",
        "text": "开源端口映射(Apache-2.0);需一台有公网 IP 的服务器(如 VPS)跑服务端 frps。\n"
                "客户端 frpc 用配置文件(frpc.toml)定义 type=tcp 的转发(localPort=MC端口, remotePort=公网端口)。\n"
                "把「VPS公网IP:remotePort」发给朋友;安全建议:只开 MC 游戏端口、设 token。",
        "url": "https://github.com/fatedier/frp",
    },
    {
        "name": "Natter", "cat": "NAT 打洞(免公网IP/免服务器)",
        "text": "开源(NAT 打洞,需家用路由为 full-cone NAT);Python:natter.py -p <端口>。\n"
                "成功后打印公网 tcp://<IP>:<端口> 直接发给朋友;-e <脚本> 可回调自动化。免公网 IP、免自建服务器。",
        "url": "https://github.com/MikeWang000000/Natter",
    },
    {
        "name": "playit.gg / SakuraFrp", "scheme": "playit.gg", "cat": "托管内网穿透(免公网IP)",
        "text": "playit.gg:托管中继,免公网 IP,Agent CLI + secret;免费额度,闭源。\n"
                "SakuraFrp(樱花):国内友好,launcher/frpc + 账号 token;免费额度,闭源。\n"
                "两者都把公网域名/IP:端口发给朋友即可。",
        "url": "https://playit.gg",
    },
    {
        "name": "Radmin VPN", "scheme": "Radmin VPN", "cat": "虚拟局域网(仅 Windows)",
        "text": "Windows 专用;安装即用,创建一个网络后朋友加入即可像局域网一样联机,延迟低。\n"
                "⚠️ 纯 GUI、无真正 CLI,故**没有「自动安装/配置」按钮**,请按官网/教程手动安装。\n"
                "需账号;不开源。",
        "url": "https://www.radmin-vpn.com",
    },
    {
        "name": "蒲公英 (Oray)", "cat": "虚拟局域网(国内友好)",
        "text": "Oray 旗下国内真 VPN,跨平台(Win/Mac/Linux/Android/iOS),与 EasyTier 一样国内网络友好。\n"
                "方法:注册账号创建网络(选网段/虚拟 IP),各端装客户端后登录并加入同一网络即组网;\n"
                "创网者把网络 ID/成员账号发给朋友加入即可。",
        "url": "https://pgy.oray.com",
    },
]

_TUTORIAL_NOTE = "\n—— 通用要点:所有「虚拟局域网」方案会给 host 和好友各分配一个虚拟 IP;\n" \
                 "MC 的局域网自动发现不会穿过虚拟网,请让好友在 MC 里「直接连接」到 host 的虚拟 IP。\n" \
                 "来源:联机方案调研。"


# --------------------------------------------------------------------------
# EasyTier 后端接入(工程 t24 提供 lan_tools.py;未就绪时优雅降级)
# --------------------------------------------------------------------------
def _lan_tools():
    """取本体联机服务能力:优先用 lan_bridge 登记的工具,
    其次按旧约定 import lan_tools(工程预留)。都不可用返回 None(优雅降级)。"""
    # 1) 本体联机功能登记的工具。
    try:
        import launcher_app.extensions.plugin_manager as plugin_manager
        if "lan_bridge__lan_status" in plugin_manager.TOOLS:
            class _PluginAdapter:
                def __init__(self):
                    self.tool = plugin_manager.TOOLS.get("lan_bridge__lan_status")
                    self.setup = plugin_manager.TOOLS.get("lan_bridge__lan_setup")

                def easytier_status(self):
                    _d, _p, h = self.tool
                    s = h({"kind": "easytier"})
                    return {"installed": s.startswith("✅")}

                def setup_easytier(self, name, secret):
                    _d, _p, h = self.setup
                    out = h({"room_name": name, "secret": secret})
                    ok = out.startswith("房间已生成")
                    return {"ok": ok, "room_key": "", "virtual_ip": "", "error": "" if ok else out}
            return _PluginAdapter()
    except Exception:
        pass
    # 2) 旧约定 lan_tools(后端未就绪时返回 None)
    try:
        import launcher_app.ui.lan_tools as lan_tools
        return lan_tools
    except Exception:
        return None


def _random_room_name() -> str:
    return "AMCL-" + "".join(random.choices(string.ascii_lowercase, k=5))


def _random_secret() -> str:
    return "".join(random.choices(string.ascii_letters + string.digits, k=10))


# --------------------------------------------------------------------------
# A) 「帮我推荐」向导
# --------------------------------------------------------------------------
def recommendation_labels():
    return {key: t(message) for key, message in {
        "yes": "YES", "no": "NO", "back": "BACK", "restart": "RESTART",
        "website": "OPEN_WEBSITE", "tutorial": "VIEW_TUTORIAL",
        "genuine": "NEEDS_GENUINE_MS_ACCOUNT", "configure": "配置联机",
        "key": "ROOM_KEY_NAME_SECRET", "ip": "VIRTUAL_IP",
    }.items()}


class RecommendController(QObject):
    """一次只问一题(是/否)的推荐向导控制器,可绑定共享场景根对象。"""

    QUESTIONS = [
        ("① 需要跨平台吗?",
         "朋友用的是 Windows / Mac / Linux / 手机等不同系统吗?",
         t("YES"), t("NO")),
        ("② 想最省事、不想注册账号/不想自己开服务器吗?",
         "少折腾:最好不用注册账号、不用自己租服务器/开服?",
         t("YES"), t("NO")),
        ("③ 你有正版 Minecraft 账号吗?",
         "已经购买正版(微软账号)了吗?盗版/离线账号不能用于官方联机、Essential 等。",
         t("YES"), t("NO")),
        ("④ 想开服给「不在同一网络/全网」的朋友吗?",
         "不只是同 WiFi/局域网,想开放给更远、更多朋友?",
         t("YES"), t("NO")),
    ]

    def __init__(self, on_view_tutorial, scene, configure_callback=None, parent=None):
        super().__init__(parent if parent is not None else scene)
        self.on_view_tutorial = on_view_tutorial
        self._page = scene
        self._answers = []
        self._scheme = ""
        self._page.answerRequested.connect(self._answer)
        self._page.backRequested.connect(self._back_question)
        self._page.restartRequested.connect(self._restart)
        self._page.websiteRequested.connect(self._open_recommended_site)
        self._page.tutorialRequested.connect(self._view_tutorial)
        self._page.generateRequested.connect(self._easytier_gen)
        if configure_callback is not None:
            self._page.configureRequested.connect(configure_callback)
        self._show_question()

    def rootObject(self):
        return self._page

    def _show_question(self):
        title, hint, *_ = self.QUESTIONS[len(self._answers)]
        self._page.setProperty("heading", title)
        self._page.setProperty("hint", hint)
        self._page.setProperty("canGoBack", bool(self._answers))
        self._page.setProperty("resultMode", False)

    def _answer(self, value):
        if self._scheme:
            return
        self._answers.append(value)
        if len(self._answers) < len(self.QUESTIONS):
            self._show_question()
            return
        self._scheme = recommend(*self._answers)
        meta = SCHEME_META[self._scheme]
        self._page.setProperty("heading", t("RECOMMENDED") + " " + meta["name"])
        self._page.setProperty("hint", meta["desc"])
        self._page.setProperty("genuine", bool(meta.get("needs_genuine")))
        self._page.setProperty("easyTier", bool(meta.get("easytier")))
        if meta.get("easytier"):
            self._refresh_easytier()
        self._page.setProperty("resultMode", True)

    def _back_question(self):
        if self._answers and not self._scheme:
            self._answers.pop()
            self._show_question()

    def _restart(self):
        self._answers.clear()
        self._scheme = ""
        self._page.setProperty("roomKey", "")
        self._page.setProperty("virtualIp", "")
        self._show_question()

    # ---- EasyTier 后端交互 ----
    def _refresh_easytier(self):
        lt = _lan_tools()
        if lt is None:
            self._page.setProperty("setupStatus", t("AUTO_SETUP_NOT_READY_BACKEND_UNAVAILABLE_OPEN_THE_WEBSITE_TO_DOWNLOAD_OR_FOLLOW_THE_TUTORIAL"))
            self._page.setProperty("generateLabel", "")
            return
        try:
            st = lt.easytier_status()
        except Exception:
            st = {}
        if st.get("installed"):
            self._page.setProperty("setupStatus", t("EASYTIER_READY_GENERATE_A_ROOM"))
            self._page.setProperty("generateLabel", t("GENERATE_ROOM_SHARE"))
        else:
            self._page.setProperty("setupStatus", t("AUTO_SETUP_NEEDS_INTERNET_CLICK_TO_DOWNLOAD_INSTALL_FIRST_OR_INSTALL_MANUALLY"))
            self._page.setProperty("generateLabel", t("DOWNLOAD_INSTALL_GENERATE_ROOM"))

    def _easytier_gen(self):
        lt = _lan_tools()
        if lt is None:
            self._page.setProperty("setupStatus", t("BACKEND_NOT_READY_OPEN_THE_WEBSITE_OR_INSTALL_MANUALLY"))
            return
        name = _random_room_name()
        secret = _random_secret()
        try:
            res = lt.setup_easytier(name, secret)
        except Exception as e:
            res = {"ok": False, "error": str(e)}
        if res and res.get("ok"):
            key = res.get("room_key") or f"{name} / {secret}"
            vip = res.get("virtual_ip") or ""
            self._page.setProperty("roomKey", key)
            self._page.setProperty("virtualIp", vip)
            self._page.setProperty("setupStatus", t("ROOM_CREATED_SEND_THE_ROOM_KEY_VIRTUAL_IP_TO_YOUR_FRIENDS"))
        else:
            err = (res or {}).get("error") or ""
            self._page.setProperty("setupStatus", t("自动配置失败:需联网,首次使用请点击下载;或手动按教程装。" if not err
                                     else f"自动配置失败:{err}",
                                     "Auto-setup failed: needs internet / manual install."))
            self._page.setProperty("roomKey", "")
            self._page.setProperty("virtualIp", "")

    # ---- 结果页按钮 ----
    def _open_recommended_site(self):
        meta = SCHEME_META.get(getattr(self, "_scheme", ""))
        if meta:
            QDesktopServices.openUrl(QUrl(meta["url"]))

    def _view_tutorial(self):
        name = getattr(self, "_scheme", "")
        if self.on_view_tutorial:
            self.on_view_tutorial(name)


def _bind_catalogue(page, entries, configure_callback):
    root = page.rootObject()
    root.openRequested.connect(lambda index: _open_url(entries[index]["url"]))
    if configure_callback is not None:
        root.configureRequested.connect(configure_callback)
    return page


def build_tutorials_tab(create_page=None, configure_callback=None):
    entries = [dict(item, name=f"{item['name']}  ({item['cat']})",
                    text=item["text"].replace("**", "").replace("`", "")) for item in TUTORIALS]
    properties = dict(tutorials=True, linkLabel=t("OPEN_OFFICIAL_TUTORIAL"),
                      footer=_TUTORIAL_NOTE.strip(),
                      heading=t('—— 教程与资料 ——\n非 CLI 方案(需正版 / 官方)为重点;各方案要点见下。'))
    if create_page is None:
        from launcher_app.ui.workspace.quick_window import QuickWindow
        page = QuickWindow("OnlineCatalogue.qml", {"entries": entries, **properties})
        return _bind_catalogue(page, entries, configure_callback)
    return _bind_catalogue(create_page("OnlineCatalogue.qml", {"entries": entries, **properties}),
                           entries, configure_callback)


# --------------------------------------------------------------------------
# 联机方案中心对话框
# --------------------------------------------------------------------------
class OnlineCenterController:
    """Shared OnlineCenter behavior bound to an existing OnlineCenter.qml root."""

    @property
    def connected(self):
        return bool(self._connected_pages)

    def _dialog_parent(self):
        return getattr(self, "host", self)

    def window(self):
        host = getattr(self, "host", None)
        if host is not None and host is not self and hasattr(host, "window"):
            return host.window()
        return self._root.window()

    def isVisible(self):
        return bool(self._root.property("visible"))

    # ---------- 共享场景页面 ----------
    def reveal(self):
        """Reveal the current online page without rebuilding the shared Quick scene."""
        self._root.reveal()

    def _create_page(self, component: str, properties: dict):
        from PySide6.QtCore import QUrl
        url = QUrl.fromLocalFile(str(QML_DIR / component)).toString()
        item = self._root.createPage(url, {"colors": theme(), **properties})
        if item is None:
            raise RuntimeError(f"联机页加载失败: {component}")
        return PageHandle(item)

    def _attach_room_status(self, page, owner):
        if owner is None or not hasattr(owner, "roomStatus"):
            return
        try:
            owner.monitor_background = True
        except Exception:
            pass
        owner.roomStatus.connect(lambda active, problem, p=page: self._room_status(p, active, problem))

    def _build_home(self):
        card = self._create_page("Overview.qml", {
            "heading": t("联机方案中心"),
            "body": t('怎么选:\n· 和朋友联机,但大家**不在同一个 WiFi**(分布全国)→ «虚拟局域网»(EasyTier 等),**不用在同一个物理 WiFi/路由器下**;\n· 大家**在同一个 WiFi/路由器下**(比如同屋、同寝室)→ «传统局域网» 直连即可,**不用虚拟组网**;\n· 想开服给全网朋友 → «内网穿透» 把服务器穿到公网;\n· 不想折腾网络 → «联机 Mod» 或 «官方方案»;\n· 拿不准?点下面「开始推荐」,答是/否一步步选。').replace("**", ""),
            "actions": [t("START_RECOMMEND_YES_NO")],
        })
        card.rootObject().chosen.connect(lambda _: self.shell.switch_by_label(t("RECOMMEND")))
        return card

    def _build_recommend(self):
        page = self._create_page("OnlineRecommendation.qml", {"labels": recommendation_labels()})
        controller = RecommendController(
            self._view_tutorial, page.rootObject(),
            configure_callback=lambda: _open_lan_bridge_settings(self._dialog_parent()),
            parent=self._dialog_parent())
        page._controller = controller
        self.recommend_wizard = controller
        return controller

    def _build_tab(self, title: str, items: list):
        entries = [dict(name=name, text=desc, url=url) for name, desc, url in items]
        page = self._create_page("OnlineCatalogue.qml", {
            "entries": entries, "heading": title, "linkLabel": t("OPEN_WEBSITE"),
            "configureLabel": t('配置 CLI 桥接'),
        })
        return _bind_catalogue(
            page, entries, lambda: _open_lan_bridge_settings(self._dialog_parent()))

    def _build_tutorials(self):
        return build_tutorials_tab(
            self._create_page, lambda: _open_lan_bridge_settings(self._dialog_parent()))

    def _build_plugin_page(self, builder):
        from launcher_app.extensions.qml_page import QmlPage
        descriptor = getattr(builder, "__self__", None)
        if isinstance(descriptor, QmlPage):
            item = self._root.createInlinePage(descriptor.source)
            if item is None:
                raise RuntimeError("联机插件页加载失败")
            if descriptor.setup:
                descriptor.setup(item)
            page = PageHandle(item)
            self._attach_room_status(page, item)
            return page
        built = builder()
        if isinstance(built, ScenePage):
            page, controller = built.create(self._create_page, self)
            if controller is not None:
                page._controller = controller
                self._attach_room_status(page, controller)
            return page
        raise TypeError("2.0 联机插件页必须是 QmlPage 或 ScenePage，不再支持 QWidget 页面")

    # ---------- 原生 QWidget 覆盖层(旧插件页) ----------
    def _position_legacy(self):
        pass

    def _show_legacy(self, handle):
        pass

    def _hide_legacy(self):
        pass

    def _on_page_shown(self, row, handle):
        pass

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_legacy_host"):
            self._position_legacy()

    def _room_status(self, page, active, problem):
        previous = self.connected
        was_active = page in self._connected_pages
        if active:
            self._connected_pages.add(page)
        else:
            self._connected_pages.discard(page)
        if previous != self.connected:
            self.connectionChanged.emit()
        if was_active and problem:
            self.disconnected.emit(problem)

    def _view_tutorial(self, scheme_name: str = ""):
        if not self.shell.switch_by_label(t("TUTORIALS")):
            return
        for index, item in enumerate(TUTORIALS):
            if item.get("scheme") == scheme_name and scheme_name:
                page = self.shell.stack.currentWidget().rootObject()
                if page is not None:
                    page.setProperty("recommendedIndex", index)
                    page.revealEntry(index)
                break


class _NoLegacyHost:
    def isVisible(self):
        return False

    def hide(self):
        pass

    def show(self):
        pass

    def position(self, *args, **kwargs):
        pass


def _bind_online_center(controller, root, host, surface):
    """Bind an online controller to an existing OnlineCenter.qml root."""
    controller.host = host
    controller._root = root
    controller.surface = surface if surface is not None else host
    controller._connected_pages = set()
    controller._legacy_host = _NoLegacyHost()
    controller.shell = QuickCenterShell(root, controller.surface, host=host)
    controller.shell.on_show = controller._on_page_shown
    controller.recommend_wizard = None

    from launcher_app.extensions.plugin_manager import CENTER_PAGES
    pages = list(CENTER_PAGES.get('online', []))
    primary_pages = [page for page in pages if page[0] == 'lan_bridge' and
                     (page[1] in ('terracotta', 'easytier') or
                      (page[1] == 'settings' and 'easytier' in page[2].lower()))]
    for plugin_id, page_id, label, builder in primary_pages:
        controller.shell.add_section(
            label, lambda b=builder: controller._build_plugin_page(b), lazy=True)
    others = 'other_online'
    idx = controller.shell.add_section_group(others, t('其他'))
    controller.shell.menu.set_entry_hint(idx, t('这里还有能进一步优化联机性能的方案。'))

    def add(label, builder):
        return controller.shell.add_grouped_section(others, label, builder, lazy=True)

    home = add(t("HOME"), controller._build_home)
    add(t("RECOMMEND"), controller._build_recommend)
    for title, items in SCHEMES:
        add(title.split("(")[0].strip(),
            lambda ti=title, ii=items: controller._build_tab(ti, ii))
    add(t("TUTORIALS"), controller._build_tutorials)
    for page in pages:
        if page in primary_pages:
            continue
        plugin_id, page_id, label, builder = page
        title = label if label not in controller.shell.menu.items() else f'{label} ({plugin_id})'
        add(title, lambda b=builder: controller._build_plugin_page(b))
    controller.shell.switch_to(0 if primary_pages else home)
    controller._position_legacy()


class OnlineCenterScene(OnlineCenterController, QObject):
    connectionChanged = Signal()
    disconnected = Signal(str)

    def __init__(self, host, root, surface=None):
        super().__init__(host)
        _bind_online_center(self, root, host, surface)




def __getattr__(name):
    # Legacy QQuickWidget online wrappers; production uses OnlineCenterScene.
    if name not in ("RecommendWizard", "OnlineCenter"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_window import QuickWindow

    class RecommendWizard(QuickWindow):
        """独立包装;共享场景使用 RecommendController。"""

        def __init__(self, on_view_tutorial, parent=None):
            super().__init__("OnlineRecommendation.qml", {"labels": recommendation_labels()}, parent)
            page = super().rootObject()
            self._page = page
            self.controller = RecommendController(
                on_view_tutorial, page,
                configure_callback=lambda: _open_lan_bridge_settings(self), parent=self)

        def rootObject(self):
            return self.controller.rootObject()

        def __getattr__(self, name):
            controller = self.__dict__.get("controller")
            if controller is None:
                raise AttributeError(name)
            return getattr(controller, name)


    # --------------------------------------------------------------------------
    # B) 「教程与资料」tab
    # --------------------------------------------------------------------------

    class OnlineCenter(OnlineCenterController, QuickWindow):
        """联机方案中心(左菜单 + 右侧方案页);页面共用单一 Quick 场景。"""

        connectionChanged = Signal()
        disconnected = Signal(str)

        def __init__(self, parent=None):
            super().__init__("OnlineCenter.qml", {"entries": [], "active": -1}, parent)
            _bind_online_center(self, self.rootObject(), self, self)
    globals()["RecommendWizard"] = RecommendWizard
    globals()["OnlineCenter"] = OnlineCenter
    return globals()[name]
