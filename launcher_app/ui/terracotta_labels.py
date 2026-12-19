from launcher_app.core.i18n import t


def labels():
    messages = {
        "title": "Terracotta · 跨启动器大厅编号",
        "info": "房主先在游戏中开放局域网，再创建大厅。访客输入大厅编号，连接成功后会把本机地址加入当前实例的多人游戏列表。陶瓦自带 EasyTier 核心，无需在 EasyTier 页面另建网络。",
        "credit": 'Terracotta © burningtnt · AGPL-3.0-or-later · <a href="https://github.com/burningtnt/Terracotta">项目主页 / 查看源码</a>',
        "nodes": "公共节点：", "nodeHint": "房主与访客请选同一组节点；备用节点会补充到陶瓦原有节点中。连接中更改需退出大厅后重新连接。",
        "hall": "大厅信息", "instance": "实例：", "noInstance": "未检测到已启动实例",
        "instanceHint": "自动检测已启动的本地实例。访客地址写入所选实例；多开时请只对目标实例开放局域网，陶瓦自动扫描端口。",
        "port": "局域网端口：正在检测…", "nickname": "大厅昵称：", "nicknameHint": "大厅昵称（给其他联机成员看）",
        "idle": "尚未加入大厅", "program": "选择 Terracotta 官方程序", "choose": "选择程序", "download": "下载联机组件",
        "invitation": "访客输入房主分享的大厅编号", "code": "大厅编号", "copyCode": "复制大厅编号",
        "host": "创建大厅", "join": "加入大厅", "confirmJoin": "确认加入", "leave": "退出大厅", "disband": "解散大厅",
        "back": "返回", "retry": "重试连接房主", "confirmHint": "暂未检测到目标实例的局域网端口；这不代表游戏未启动。",
        "confirmHelp": "请先进入世界。Minecraft 26：世界选项 → 局域网 → 开；旧版：Esc → 对局域网开放。已经开放时可继续，由陶瓦扫描动态端口。多开时建议只对目标实例开放。",
        "proceed": "继续创建大厅", "copyAddress": "复制地址", "favorites": "房间收藏", "selectBookmark": "选择收藏房间",
        "reopen": "重开收藏房间", "joinFavorite": "加入收藏房间", "save": "收藏当前房间", "rename": "修改备注",
        "remove": "移除收藏", "remark": "本地备注名称：", "ok": "确定",
        "bookmarkHint": "收藏含房间凭证，仅保存在本机；备注不改变房间码，也不代表房间永久在线。",
        "members": "大厅成员 · 尚未连接", "log": "查看陶瓦日志",
    }
    return {key: t(value) for key, value in messages.items()} | {
        "nodeNames": [t(value) for value in ("美国 + 上海（备用节点）", "美国", "上海", "仅陶瓦原有节点")]
    }
