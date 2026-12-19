# AMCL 2.0 插件规范

适用版本：AMCL 2.0.0-alpha 及以后。
插件 API 版本：`PLUGIN_API_VERSION = 2`。

本规范取代 1.x 的 QWidget 页面插件写法。**外部插件不再提供 QWidget 页面回退**：页面只能是 QML，返回值必须是 `api.qml_page(...)` 的描述对象，不能是 QWidget 工厂。2.0.0-alpha 过渡期仍接受 `PLUGIN_API_VERSION = 1` 且只使用 QML 页面的旧插件；注册 QWidget 页面会被拒绝。

## 1. 文件与元数据

插件放在启动器数据目录的 `plugins/<插件 id>.py`。当前装载以文件名（去掉 `.py`）作为插件 id；`PLUGIN_ID` 应与文件名一致，便于代码和审计阅读。

推荐声明：

```python
PLUGIN_ID = "my_plugin"
PLUGIN_NAME = "我的插件"
PLUGIN_DESCRIPTION = "用一句话说明它做什么。"
PLUGIN_VERSION = "1.0.0"
PLUGIN_API_VERSION = 2
PLUGIN_DEFAULT_ENABLED = False
WATCH_MODS = ("example_mod",)
```

- `PLUGIN_VERSION` 使用语义化版本。
- 新插件必须声明 `PLUGIN_API_VERSION = 2`。
- `PLUGIN_DEFAULT_ENABLED = False` 表示默认关闭，用户启用并重启后生效。
- `WATCH_MODS` 只用于“检测到对应 Mod 后提示安装插件”的发现机制，不会静默启用插件。
- 插件必须在模块顶层提供 `register(api)`；AI 工具、技能、页面都在这里登记。

## 2. QML 页面是唯一 UI 形式

外部插件可注册的页面统一使用：

```python
api.qml_page(source: str, setup=None)
```

- `source` 是完整的 QML 源码字符串，根对象必须是 `Item` 或其子类（或 Control）。
- `setup(root)` 在页面第一次构建时调用；页面重建时会重新调用。
- 实例详情分区使用 `setup(root, ctx)`。
- 插件不得把 `QWidget`、`QVBoxLayout`、`QQuickWidget` 等宿主实现交给启动器；也不要依赖页面被哪一层 QWidget 托管。
- 页面里不要 import 启动器的内部 Python 模块。需要与插件逻辑交互时，用 QML 信号 + `setup(root)` 里的 Python 回调。
- 页面的颜色/布局使用 QML 常用控件即可；启动器负责把 QML 页面放入共享界面（主标签、设置页、实例分区、联机中心）。插件不得假设页面被某个 QWidget/QQuickWidget 包装；宿主内部实现变化不要求改插件页源码。

示例：

```python
PAGE = '''
import QtQuick
import QtQuick.Controls.Basic
Rectangle {
    id: page
    property string greeting: ""
    signal saveRequested(string value)
    Column {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 12
        Text { text: page.greeting; font.pixelSize: 20 }
        Button { text: "保存"; onClicked: page.saveRequested("已保存") }
    }
}
'''

def register(api):
    def setup(root):
        root.setProperty("greeting", str(api.get_config("greeting", "你好")))
        root.saveRequested.connect(lambda value: api.set_config("greeting", value))
    api.register_main_tab("示例", api.qml_page(PAGE, setup))
```

页面 UI 的详细约定（中心侧栏、实例分区、网页窗口）见 [`plugin-ui-api.md`](plugin-ui-api.md)。

## 3. 可注册的页面位置

| 方法 | 位置 | 说明 |
|---|---|---|
| `register_main_tab(label, page)` | 顶部主导航 | 与“下载新资源/联机/设置”同级；标题唯一 |
| `register_settings_page(page)` | 设置左菜单 | 按插件名单独一行 |
| `register_instance_section(label, page, watch_mods=())` | 实例详情左侧分区 | `setup(root, ctx)`；可只在装某 Mod 时显示 |
| `register_center_page("online", page_id, label, page)` | 联机中心侧栏 | 当前只支持 `online`；页面 ID/标题唯一 |

这里的 `page` 都必须是 `api.qml_page(...)` 的结果。向这些方法传 QWidget 或 QWidget 工厂会注册失败，且插件注册会整体回滚。

### 实例分区上下文 `ctx`

`setup(root, ctx)` 收到的 `ctx` 是允许插件读取的全部实例信息：

- `ctx.instance_id`：实例 id
- `ctx.instance_dir`：实例目录
- `ctx.game_dir`：游戏目录
- `ctx.has_mod(*keys) -> bool`：实例 mods 中是否有文件名包含任一关键字
- `ctx.open_dir(path)`：用系统文件管理器打开目录
- `ctx.status(text)`：在启动器状态提示中显示一句话

## 4. AI 工具与技能

### AI 工具

```python
api.register_tool(
    name="lookup",
    description="查询某个游戏数据。",
    parameters={"type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"]},
    handler=lambda args: "...",
    write=False,
    confirm=False,
)
```

- `name` 只能包含字母、数字和下划线，运行时会加 `<插件 id>__` 前缀。
- `parameters` 必须是 `type: "object"` 的 JSON Schema。
- `handler(args_dict) -> str` 应快速返回文本；耗时任务自己放后台并把进度/结果返回给 AI。
- `write=True` 表示会修改用户数据；`confirm=True` 由启动器按统一确认策略处理。
- 不要在 handler 里读取用户无关的密钥或文件。

### 技能

```python
from launcher_app.extensions.skill_manager import Skill

class MySkill(Skill):
    id = "my_skill"
    name = "我的技能"
    description = "技能说明"
    category = "运行辅助"
    default_enabled = True

    def ai_hint(self):
        return "只在需要时注入给 AI 的说明。"

api.register_skill(MySkill)
```

技能可以挂游戏生命周期钩子（`on_game_start` / `on_game_log` / `on_game_stop`）并提供 `ai_hint()`。不要把密钥、隐私数据写进 `ai_hint()`。

共享场景里的 QML 页面现在支持对带 `text`/`title`/`label`/`name` 的可视项做通用文字图钉；插件级的自定义图钉 provider 仍只支持 QWidget 目标，**2.0 的外部 QML 页面不提供 `bind_ai_context`**，不要依赖它。需要把状态交给 AI 时优先通过工具或技能。

## 5. 配置、数据目录与语言包

### 插件配置

```python
value = api.get_config("greeting", "你好")
api.set_config("greeting", "早上好")
```

配置键会自动加上插件 id 前缀；不要直接修改启动器核心设置。

### 插件数据目录

```python
data_dir = api.data_dir()                 # <AMCL>/plugins_data/<插件 id>/
cache_file = api.data_path("cache.json")  # 该目录内的相对路径
```

`data_path` 拒绝逃逸目录的路径。插件只应读写自己的数据目录；不要把临时文件写进启动器安装目录。

### 语言包

```python
api.register_language_pack("my_pack", "我的语言包", {"原文本": "替换文本"}, lang="zh")
```

语言包只覆盖界面文本，不要用它伪装权限或行为。

## 6. 网页窗口

`api.open_web_window(title, html, handlers=..., width=..., height=..., on_error=...)` 提供独立的系统 WebView 窗口，适合原理图预览等富网页交互。

- `html` 必须是内联 HTML，CSS/JS 内联；默认禁止网络、`iframe`、表单提交和 `file:` URL。
- `window.amcl.call(name, payload)` 返回 `Promise<{ok, result|error}>`；参数/返回值必须可 JSON 序列化，单条上限 8 MiB。
- 回调在 GUI 线程执行，必须短小；重计算放后台任务，不要让回调长时间阻塞。
- 窗口不提供任意 Python 执行、任意文件读取或自动保存；文件选择/保存确认由插件自己实现。
- 网页窗口依赖可选 `pywebview`，缺失时提示安装；不回退到 QtWebEngine。

## 7. 加载、信任与失败处理

- 第三方插件需要用户在设置中开启 `third_party_plugins_enabled`。
- 插件默认是用户本地信任代码；签名插件显示官方信任标记，未签名/验签失败会在元数据中标记。分享码不是可信认证。
- 插件注册是同步的。任一注册点抛错（包括页面不是 `api.qml_page`）会回滚本次已经登记的注册项，并写入装载报告。
- 插件错误不会拖垮启动器启动；设置 → 插件页可查看装载报告。
- 不要静默启用插件、不要静默安装插件；Mod 发现提示只问一次并记住拒绝。
- 插件不要绕过插件 API 去调用启动器内部窗口/控件实现。

## 8. 从 1.x 迁移

| 1.x 写法 | 2.0 写法 |
|---|---|
| `register_*` 返回 `QWidget` 工厂 | `api.qml_page(source, setup)` |
| 在 `build_fn` 里创建 Qt Widgets | 页面 QML + `setup(root)` 绑定属性/信号 |
| `bind_ai_context(widget, ...)` | 外部 QML 页暂不支持；改用工具/技能 |
| `PLUGIN_API_VERSION = 1` | 新插件写 `2` |

2.0.0-alpha 仍可加载只含 QML 页面、声明 API 1 的旧插件作为过渡；旧 QWidget 页面不会回退、不会自动转换。

## 9. 版本与发布

- 插件版本使用 `X.Y.Z`；API 版本使用整数 `PLUGIN_API_VERSION`，与插件自身版本独立。
- 新增不兼容的注册点/参数时提升 `PLUGIN_API_VERSION`；启动器装载时会检查兼容性。
- 插件包/分享码格式见 [`plugin-share-codes.md`](plugin-share-codes.md)。
- 2.0.0-alpha 是 QML 插件规范的过渡版本：旧的 QWidget 页面插件应在升级前迁移；启动器不为它们提供回退路径。
