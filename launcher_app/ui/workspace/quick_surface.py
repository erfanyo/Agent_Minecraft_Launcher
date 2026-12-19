"""Load local Qt Quick components with the launcher's active palette."""
from PySide6.QtCore import Qt, QUrl, QRectF
from PySide6.QtGui import QGuiApplication
from PySide6.QtGui import QColor, QPainterPath, QRegion
from PySide6.QtQml import QQmlEngine
from PySide6.QtQuickWidgets import QQuickWidget

from .quick_theme import QML_DIR, register_surface, refresh_surfaces, theme


_WALLPAPER_SURFACES = {
    "AccountCard.qml", "InstanceLibrary.qml", "Resources.qml", "ResourceResults.qml", "ResourceOrdering.qml",
    "ResourceConstraints.qml", "ResourceSearch.qml", "ResourceFileFilters.qml", "ResourceFileChoice.qml",
    "ServerWorkspace.qml", "InstanceDownload.qml", "ResourceBookmarks.qml", "ResourceStore.qml",
    "AiTools.qml", "AiChatHistory.qml", "AiInputArea.qml", "AiArchive.qml",
    "ResourceDescription.qml", "ResourceNotice.qml", "SettingsCenter.qml", "ServerDetails.qml",
    "OnlineCenter.qml", "InstanceDetails.qml", "ResourceCenter.qml", "VersionHome.qml",
    "WorkspaceShell.qml",
}


class QuickSurface(QQuickWidget):
    def __init__(self, component, properties, parent=None):
        app = QGuiApplication.instance()
        engine = getattr(app, "_workspace_engine", None)
        if engine is None:
            engine = app._workspace_engine = QQmlEngine(app)
        super().__init__(engine, parent)
        radii = {"AccountCard.qml": 12, "StatusBall.qml": 23, "StatusBubble.qml": 9, "StorageSelector.qml": 9, "ResourceResults.qml": 10, "InstanceLibrary.qml": 12, "Sessions.qml": 12, "Resources.qml": 14,
                 "Overview.qml": 14, "OnlineRecommendation.qml": 14, "OnlineCatalogue.qml": 14, "EasyTier.qml": 14, "Terracotta.qml": 14, "SelectionCard.qml": 12,
                 "HomeAction.qml": 12 if properties.get("primary") else 9}
        self._corner_radius = radii.get(component, 12 if properties.get("vertical") else 0)
        self.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        surface_format = self.format()
        surface_format.setAlphaBufferSize(8)
        self.setFormat(surface_format)
        self.setClearColor(QColor(Qt.GlobalColor.transparent))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setInitialProperties({"colors": theme(), **properties})
        self.setSource(QUrl.fromLocalFile(str(QML_DIR / component)))
        if self.status() == QQuickWidget.Status.Error:
            raise RuntimeError("\n".join(error.toString() for error in self.errors()))
        if component in _WALLPAPER_SURFACES or (component == "Navigation.qml" and properties.get("vertical")):
            from .panel_wallpaper import PanelWallpaper
            self._wallpaper_layer = PanelWallpaper(self)
        register_surface(self)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        radius = getattr(self, "_corner_radius", 0)
        if radius:
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()), radius, radius)
            self.setMask(QRegion(path.toFillPolygon().toPolygon()))
