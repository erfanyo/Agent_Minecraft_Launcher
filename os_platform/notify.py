# -*- coding: utf-8 -*-
"""系统通知接口（保留 API，不再依赖 QtWidgets 托盘图标）。

旧实现用 QSystemTrayIcon.showMessage，但 QSystemTrayIcon 属于 QtWidgets，
会把整个 Qt Widgets 栈拉进 QGuiApplication 启动路径。当前启动器内没有生产
调用方，因此保留 notify() 接口并安全降级为 False，避免无意义地加载托盘。
"""
from __future__ import annotations


def notify(title: str, message: str, timeout_ms: int = 4000) -> bool:
    """发一条系统级通知（当前平台后端已停用，返回 False）。

    调用方本来就必须接受 False（无托盘/无 Qt 环境时静默降级）。
    """
    return False
