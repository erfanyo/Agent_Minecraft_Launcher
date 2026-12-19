"""Initial values and translated choices for the appearance editor."""
from launcher_app.core.i18n import t
from launcher_app.ui.ui_style import COLOR_BLIND_PRESETS
from launcher_app.ui.ui_background import PRESETS, blur_strength, mask_strength


def appearance_properties(settings):
    labels = {
        "appearance": "界面与主题", "mode": "界面模式:", "modeHint": "全面:首页显示资源结构科普、更详细的状态提示;摘要:隐藏科普、精简提示。",
        "theme": "外观主题:", "motion": "界面动画", "motionHint": "淡入、标签切换等过渡效果",
        "paletteTitle": "自定义配色", "reset": "重置默认", "normal": "默认",
        "colorHint": "配色修改后立即生效；自定义文字色会按所选颜色显示。",
        "templateLabel": "配色模板(无障碍):", "apply": "应用模板", "wallpaper": "背景与遮罩",
        "source": "壁纸:", "preset": "预设:", "official": '<a href="https://www.minecraft.net/zh-hans/collectibles">官方壁纸 ↗</a>',
        "pick": "点击选择图片，或把图片拖到这里", "noFile": "未选择", "blur": "模糊强度: {v0}", "off": "（关闭）",
        "mask": "遮罩强度: {v0}%", "defaults": "恢复主题默认值", "wallHint": "遮罩让壁纸上的文字更容易看清。选择本机图片时会复制到启动器缓存，原图不会被修改。",
    }
    options = {
        "mode": [("beginner", "FULL_MORE_TIPS_GUIDES"), ("expert", "SUMMARY_CONCISE")],
        "theme": [("system", "跟随系统"), ("light", "浅色"), ("dark", "深色")],
        "sources": [("none", "关闭"), ("bundled", "内置风景"), ("preset", "预设渐变"), ("user", "本机图片")],
        "presets": [(name, name) for name in PRESETS],
        "templates": [("", "(无)")] + [(name, name) for name in COLOR_BLIND_PRESETS],
        "colors": [("accent", "强调色"), ("text", "文字色"), ("muted", "次要文字"), ("panel_bg", "背景色")],
    }
    def selected(group, key, default):
        value = settings.get(key, default)
        return value if value in dict(options[group]) else default
    source = selected("sources", "ui_wallpaper_source", "bundled")
    return {
        "labels": {key: t(text) for key, text in labels.items()},
        "choices": {group: [{"key": key, "label": t(text)} for key, text in rows] for group, rows in options.items()},
        "modeKey": selected("mode", "ui_mode", "beginner"), "themeKey": selected("theme", "ui_theme", "system"),
        "sourceKey": "preset" if settings.get("ui_wallpaper_source") == "official" else source,
        "presetKey": selected("presets", "ui_wallpaper_preset", "teal"),
        "animations": bool(settings.get("ui_animations_enabled", True)),
        "maskValue": round(mask_strength(settings) * 100), "blurValue": blur_strength(settings),
        "userPath": settings.get("ui_wallpaper_user_path", "") or "",
    }
