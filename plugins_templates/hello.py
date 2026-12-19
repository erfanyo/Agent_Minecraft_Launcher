# -*- coding: utf-8 -*-
"""
示例插件（2.0 规范）：演示 AI 工具、QML 页面、插件配置和技能。
放在 plugins/ 下即被扫描装载；设置 → 插件 可启禁。

新插件页面只能是 QML，不再接受返回 QWidget 的工厂。
"""
# 可选：插件元数据（供设置 → 插件页面展示；不提供也有默认）
PLUGIN_ID = "hello"
PLUGIN_NAME = "示例"
PLUGIN_DESCRIPTION = "演示注册一个 AI 工具 + QML 页面 + 插件配置 + 一个技能。"
PLUGIN_VERSION = "0.3.0"
PLUGIN_API_VERSION = 2
PLUGIN_DEFAULT_ENABLED = False

MAIN_QML = '''
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: page
    color: "#f4f6f8"
    property string greeting: ""
    signal openWebRequested()

    Column {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 12

        Text {
            text: page.greeting
            font.pixelSize: 20
        }
        Text {
            width: page.width - 48
            wrapMode: Text.Wrap
            color: "#666666"
            text: "这是插件注册的 QML 页面。页面不创建 QWidget，也不依赖启动器内部对象。"
        }
        Button {
            text: "打开独立网页窗口示例"
            onClicked: page.openWebRequested()
        }
    }
}
'''

SETTINGS_QML = '''
import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: page
    color: "#f4f6f8"
    property string greeting: "你好"
    property string savedText: ""
    signal saveRequested(string value)

    Column {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 10

        Text {
            text: "示例插件设置"
            font.pixelSize: 18
        }
        Text {
            width: page.width - 48
            wrapMode: Text.Wrap
            color: "#666666"
            text: "插件配置通过 api.get_config / api.set_config 保存，不依赖核心设置结构。"
        }
        TextField {
            id: input
            width: Math.min(page.width - 48, 320)
            text: page.greeting
            placeholderText: "打招呼文案"
        }
        Button {
            text: "保存"
            onClicked: page.saveRequested(input.text.trim() || "你好")
        }
        Text {
            text: page.savedText
            color: "#666666"
        }
    }
}
'''


def register(api):
    def hello_action(args: dict):
        name = (args or {}).get("name", "玩家")
        greeting = str(api.get_config("greeting", "你好") or "你好").strip()
        return f"{greeting},{name}!这是「{api.plugin_id}」插件提供的 AI 工具。"

    api.register_tool(
        name="hello",
        description="示例工具：向用户打招呼。",
        parameters={"type": "object",
                    "properties": {"name": {"type": "string", "description": "称呼"}},
                    "required": []},
        handler=hello_action,
    )

    def setup_main(root):
        root.setProperty("greeting", str(api.get_config("greeting", "你好") or "你好"))
        if hasattr(api, "open_web_window"):
            def open_demo():
                api.open_web_window('插件网页窗口示例', '''
                    <style>body{font:16px system-ui;padding:32px;color-scheme:light dark}
                    button{padding:10px 18px}pre{white-space:pre-wrap}</style>
                    <h1>这是插件自己的窗口</h1>
                    <p>使用系统网页组件，不随启动器打包 Chromium。</p>
                    <button id="run" disabled>向插件打个招呼</button><pre id="result"></pre>
                    <script>addEventListener('pywebviewready',()=>{
                      const b=document.getElementById('run'); b.disabled=false;
                      b.onclick=async()=>{const r=await window.amcl.call('hello',{name:'玩家'});
                        document.getElementById('result').textContent=r.ok?r.result:r.error;};
                    });</script>''', handlers={'hello': hello_action})
            root.openWebRequested.connect(open_demo)

    # 主标签页：与 下载新资源/联机/设置 平级
    api.register_main_tab("示例标签", api.qml_page(MAIN_QML, setup_main))
    # 联机中心侧栏页
    if hasattr(api, "register_center_page"):
        api.register_center_page("online", "demo", "插件界面示例",
                                 api.qml_page(MAIN_QML, setup_main))

    # 独立设置页：在设置左菜单单开一行（按插件名）
    def setup_settings(root):
        root.setProperty("greeting", str(api.get_config("greeting", "你好") or "你好"))
        def save(value):
            api.set_config("greeting", value)
            root.setProperty("greeting", value)
            root.setProperty("savedText", "已保存；下次 AI 调用“hello”会使用这句文案。")
        root.saveRequested.connect(save)

    api.register_settings_page(api.qml_page(SETTINGS_QML, setup_settings))

    # 技能（Skill 子类，与内置技能同接口：可挂游戏生命周期钩子 + ai_hint）
    from launcher_app.extensions.skill_manager import Skill

    class HelloSkill(Skill):
        id = "hello_skill"
        name = "示例技能"
        description = "插件注册的示例技能。"
        category = "运行辅助"
        default_enabled = True

        def ai_hint(self):
            return ("【示例技能】插件加载成功。此技能可加游戏生命周期钩子"
                    "(on_game_start/on_game_log/on_game_stop)与 ai_hint。")

    api.register_skill(HelloSkill)
