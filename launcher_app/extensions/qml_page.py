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
