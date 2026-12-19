# -*- coding: utf-8 -*-
"""
背景引擎(阶段 2):主窗口壁纸 + 可读性遮罩 + 壁纸源管理。

- BackgroundWidget:主窗口内容区背景,重写 paintEvent 画壁纸(cover 缩放)+ 遮罩。
  **只用 paintEvent,不给父控件 setStyleSheet**(避免 v0.4.2「父控件 QSS 接管子控件渲染」教训)。
- 壁纸源:随包内置截图、代码生成的预设渐变、用户本地图片和旧版官方缓存。
- 遮罩:深色模式用深色遮罩、浅色模式用浅色遮罩,强度 0~80%(默认深 60 / 浅 50)。
- 决策 2:壁纸激活时,ui_tokens 把半透明面板底(panel_bg)抬高到近不透明,保证文字对比度。

**边界**:不改窗口框架(标题栏/菜单栏不动)、不改实例目录、不写用户目录(唯一例外 paths 退回)。
"""
from __future__ import annotations
from launcher_app.core.i18n import t
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap

from launcher_app.ui.ui_tokens import is_dark_mode
from launcher_app.ui.wallpaper_assets import (
    PRESETS, DEFAULT_PRESET, BUNDLED_WALLPAPER, bundled_wallpaper_path,
    preset_pixmap, blur_strength, load_wallpaper, prepare_shared_wallpaper,
)

# 遮罩默认强度(0~1):深色 0.55 / 浅色 0.65。
DEFAULT_MASK_DARK = 0.55
DEFAULT_MASK_LIGHT = 0.65

def mask_color() -> QColor:
    """当前模式的遮罩色:深色=黑、浅色=白(随主题自动换)。"""
    return QColor(0, 0, 0) if is_dark_mode() else QColor(255, 255, 255)


def _cover_scale(src: QPixmap, size) -> QPixmap | None:
    """cover 缩放:等比放大到铺满 size,再居中裁剪。失败返回 None。"""
    sw, sh = src.width(), src.height()
    tw, th = size.width(), size.height()
    if sw <= 0 or sh <= 0 or tw <= 0 or th <= 0:
        return None
    scaled = src.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                        Qt.TransformationMode.SmoothTransformation)
    return scaled.copy((scaled.width() - tw) // 2, (scaled.height() - th) // 2, tw, th)


def mask_strength(settings: dict) -> float:
    """当前遮罩强度(0~1)。未自定义时深色 0.55、浅色 0.65。"""
    v = (settings or {}).get("ui_wallpaper_mask", None)
    if v is None:
        return DEFAULT_MASK_DARK if is_dark_mode() else DEFAULT_MASK_LIGHT
    try:
        return max(0.0, min(1.0, float(v) / 100.0))
    except Exception:
        return DEFAULT_MASK_DARK if is_dark_mode() else DEFAULT_MASK_LIGHT


def input_style_qss() -> str:
    """壁纸模式下文本框/下拉框/列表的透明化 QSS(深/浅自适应)。
    文本框/下拉/列表默认走 QPalette(不透明),这里用全局 QSS 把它们统一成与面板同档的透明度,
    解决「按钮/文本框/列表是不透明硬块、画面不统一」的问题。"""
    from launcher_app.ui.ui_tokens import current_token
    bg = current_token("bg0")
    base_bg = current_token("panel_bg")
    popup_bg = current_token("bg1")
    border = current_token("panel_border")
    sel = current_token("sel_bg")
    # 下拉选项文字必须跟主题(浅色黑/深色白),否则 hover/选中项在浅底上「白底白字」看不清。
    from launcher_app.ui.ui_style import text_color as _tc
    _combo_text = _tc()
    return (
        f"QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit {{"
        f" background: {bg}; color: {_combo_text}; border: 1px solid {border}; border-radius: 10px; }}"
        f"QComboBox QAbstractItemView {{ background: {popup_bg}; selection-background-color: {sel};"
        f" selection-color: {_combo_text}; }}"
        f"QComboBox QAbstractItemView::item {{ color: {_combo_text};"
        f" padding: 5px 10px; }}"
        f"QComboBox QAbstractItemView::item:hover {{ background: {sel}; color: {_combo_text}; }}"
        f"QComboBox QAbstractItemView::item:selected {{ background: {sel}; color: {_combo_text}; }}"
        f"QListWidget, QTreeWidget, QTableWidget {{ background: {base_bg};"
        f" border: 1px solid {border}; border-radius: 10px; }}"
    )


def scroll_surface_qss() -> str:
    """Style the native scrollbar track and the QScrollArea viewport separately.

    On some Linux Qt styles the viewport/track otherwise paints an opaque black
    rectangle even when the content widget itself has a transparent stylesheet.
    """
    from launcher_app.ui.ui_tokens import current_token
    groove = current_token('bg1')
    handle = current_token('btn_border')
    hover = current_token('accent')
    return (
        'QCheckBox, QRadioButton { background: transparent; }'
        'QPlainTextEdit, QTextEdit, QListWidget, QTreeWidget, QTableWidget {'
        ' border-radius: 10px; }'
        'QScrollArea > QWidget { background: transparent; }'
        f'QScrollBar:vertical {{ background: {groove}; width: 10px; margin: 0; }}'
        f'QScrollBar:horizontal {{ background: {groove}; height: 10px; margin: 0; }}'
        f'QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{'
        f' background: {handle}; border-radius: 4px; min-height: 24px; min-width: 24px; }}'
        f'QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {{'
        f' background: {hover}; }}'
        'QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; border: none; }'
        f'QScrollBar::add-page, QScrollBar::sub-page {{ background: {groove}; }}'
        f'QAbstractScrollArea::corner {{ background: {groove}; }}'
    )
