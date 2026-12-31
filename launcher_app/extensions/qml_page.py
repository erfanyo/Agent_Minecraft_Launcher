"""Declarative pages registered by external launcher plugins.

The descriptor is consumed directly by the shared QML scene host.  Loading
through QQuickWidget was a legacy test-only path and has been removed, so
plugin pages can no longer create a separate QWidget-backed Quick surface.
"""
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class QmlPage:
    source: str
    setup: Callable | None = None


class QmlPageBuilder:
    """Callable wrapper kept for the legacy builder-slot API.

    Shared scene hosts unwrap ``__self__`` and mount ``QmlPage.source`` as a
    QML Item.  Calling this wrapper directly is no longer supported because
    it would create a separate QWidget-backed Quick surface.
    """

    def __init__(self, page: QmlPage):
        self.__self__ = page

    def __call__(self, *args, **kwargs):
        raise RuntimeError("QmlPage must be mounted in the shared QML scene")


@dataclass(frozen=True)
class LegacyWidgetPage:
    """老第三方 QWidget 插件的独立窗口补丁描述符。

    全 QML 迁移后共享场景不再嵌入 QWidget；旧插件的 QWidget 工厂由宿主在
    独立顶层窗口中打开，保留其可用性而不污染 QML 场景。
    """
    build_fn: Callable


class LegacyWidgetPageBuilder:
    """包装 LegacyWidgetPage，供主标签页机制识别并在独立窗口打开。"""

    def __init__(self, page: LegacyWidgetPage):
        self.__self__ = page

    def __call__(self, *args, **kwargs):
        return self.__self__.build_fn()
