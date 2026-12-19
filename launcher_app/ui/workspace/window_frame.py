import sys
from PySide6.QtCore import Qt, QTimer, QEvent, QRectF, QPoint
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter, QPainterPath, QRegion
from settings import load_settings, save_settings


class WindowFrame:
    def nativeEvent(self, eventType, message):
        """Windows:WM_NCHITTEST → 无边框窗口四边/四角均可拉拽缩放;并补齐任务栏最小化样式。"""
        if sys.platform == "win32" and eventType == b"windows_generic_MSG":
            import ctypes
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == 0x0084:   # WM_NCHITTEST
                if not (self.isMaximized() or self.isFullScreen()):
                    lparam = int(msg.lParam)
                    sx = ctypes.c_short(lparam & 0xFFFF).value
                    sy = ctypes.c_short((lparam >> 16) & 0xFFFF).value
                    from launcher_app.ui.win_frameless import hit_test
                    hit = hit_test(int(self.winId()), sx, sy)
                    if hit != 1:
                        return True, hit
        return super().nativeEvent(eventType, message)

    def _setup_resize_handles(self):
        # Qt Quick owns resize hit areas; keep only the shared flags.
        self._resize_handles = {}
        self._resize_guard = False
        self._position_resize_handles()

    def _position_resize_handles(self):
        if not hasattr(self, "_resize_handles"):
            return
        shell = getattr(self, "workspace_shell", None)
        if shell is not None:
            shell.set_resize_enabled(
                sys.platform != "win32"
                and not (self.isMaximized() or self.isFullScreen()))

    def mouseMoveEvent(self, e):
        # Only the dedicated 6px handles use resize cursors. Global-position
        # hit testing here misclassifies empty content on Linux/Wayland.
        super().mouseMoveEvent(e)

    def showEvent(self, ev):
        super().showEvent(ev)
        self._update_window_shape()
        self._position_resize_handles()
        if sys.platform == "win32" and getattr(self, "_win_patched", False) is False:
            try:
                from launcher_app.ui.win_frameless import apply_win_styles
                apply_win_styles(int(self.winId()))
                self._win_patched = True
            except Exception:
                pass
        # 布局落定后再重算一次共享壁纸(此时中央区/dock 尺寸已正确)
        if getattr(self, "_wallpaper_source", None) is not None:
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self._recompute_wallpaper)
        # 「检测到 mod → 问要不要装插件」放在窗口真正显示之后:一来不挡启动,
        # 二来窗口还没露脸就弹模态框很奇怪(未显示的窗口不提示,见该方法)。
        if (not getattr(self, "_plugin_prompt_scheduled", False)
                and hasattr(self, "maybe_prompt_plugin_for_mods")):
            self._plugin_prompt_scheduled = True
            from PySide6.QtCore import QTimer
            QTimer.singleShot(1200, self.maybe_prompt_plugin_for_mods)

    # ---- 窗口几何:记住大小与位置 ----
    def _restore_window_geometry(self):
        """启动时恢复上次的窗口大小/位置;没有记录或记录不可见则用默认尺寸。

        最大化/最小化不写入记录(见 window_geometry.capture),所以这里恢复的
        始终是一个普通状态的尺寸,用户在标题栏还能自己最大化。
        """
        import launcher_app.ui.window_geometry as wg
        try:
            target = wg.restore_target(self.settings.get(wg.SETTINGS_KEY),
                                       QGuiApplication.screens(),
                                       QGuiApplication.primaryScreen())
        except Exception:
            # 任何异常都退回默认尺寸,绝不让「记不住尺寸」变成「打不开窗口」
            target = {'x': 60, 'y': 60, 'w': wg.DEFAULT_SIZE[0],
                      'h': wg.DEFAULT_SIZE[1]}
        self.setGeometry(target['x'], target['y'], target['w'], target['h'])

    def _save_window_geometry(self):
        """关闭时保存几何;最大化/全屏时不覆盖已有记录。"""
        try:
            import launcher_app.ui.window_geometry as wg
            geom = wg.capture(self)
            if geom is None:
                return
            data = load_settings()
            data[wg.SETTINGS_KEY] = geom
            save_settings(data)
        except Exception:
            pass      # 记不住尺寸不该影响关窗

    def reset_window_geometry(self):
        """「恢复默认尺寸」:回到默认大小并居中(标题栏按钮调用)。"""
        import launcher_app.ui.window_geometry as wg
        target = wg.default_geometry(QGuiApplication.screens(),
                                     QGuiApplication.primaryScreen())
        if self.isMaximized() or self.isFullScreen():
            self.showNormal()
        self.setGeometry(target['x'], target['y'], target['w'], target['h'])
        # 立刻落盘,用户不必再关一次窗口才生效
        self._save_window_geometry()
        self.statusBar().showMessage('窗口已恢复默认尺寸', 3000)

    def _follow_chat_window(self):
        header = getattr(getattr(self, "ai_dock", None), "_dock_header", None)
        snap = getattr(header, "snap", None)
        if snap is not None and getattr(snap, "side", None):
            QTimer.singleShot(0, self, header.snap.follow)

    def moveEvent(self, event):
        super().moveEvent(event)
        self._follow_chat_window()
        sync_wallpaper = getattr(self, "_sync_ai_wallpaper", None)
        if callable(sync_wallpaper):
            sync_wallpaper()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._follow_chat_window()
        # QMainWindow 先收到尺寸事件，中央区和 dock 随后才完成布局。
        # 在布局落定后一起重算 mask，否则右侧仍被旧宽度裁掉。
        QTimer.singleShot(0, self, self._refresh_central_geometry)
        self._position_resize_handles()

    def eventFilter(self, watched, event):
        central = getattr(self, '_background', None)
        dock = getattr(self, 'ai_dock', None)
        resized = event.type() == QEvent.Type.Resize
        moved_while_docked = (watched is dock and event.type() == QEvent.Type.Move
                              and not dock.isFloating())
        focus_sidebar = getattr(self, 'ai_focus_sidebar', None)
        if (watched is central or watched is dock or watched is focus_sidebar) and (resized or moved_while_docked):
            # Dock 拖宽/浮出只改变子控件，不一定触发主窗口 resizeEvent。
            # 两者的输入 mask 必须在新几何下同步，否则旧宽度外无法交互。
            QTimer.singleShot(0, self, self._refresh_central_geometry)
        return super().eventFilter(watched, event)

    def _refresh_central_geometry(self):
        if not hasattr(self, '_background'):
            return
        self._update_window_shape()
        self._place_download_ball()
        if getattr(self, '_wallpaper_source', None) is not None:
            self._recompute_wallpaper()

    def paintEvent(self, event):
        # Window masks are not guaranteed to clip visible pixels on every
        # compositor. Clear corners, then paint an antialiased background.
        if not getattr(self, "isWidgetType", lambda: False)():
            return
        super().paintEvent(event)
        if sys.platform.startswith(('linux', 'win')):
            from launcher_app.ui.ui_style import current_color
            painter = QPainter(self)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            base = QColor(current_color('bg1'))
            translucent = self.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            painter.fillRect(self.rect(), Qt.GlobalColor.transparent if translucent else base)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if self.isMaximized() or self.isFullScreen():
                painter.fillRect(self.rect(), QColor(current_color('bg1')))
            else:
                path = QPainterPath()
                path.addRoundedRect(QRectF(self.rect()), 14, 14)
                painter.fillPath(path, QColor(current_color('bg1')))
            painter.end()

    def _update_window_shape(self):
        """Clip frameless Windows/Linux corners without changing resize edges."""
        if not sys.platform.startswith(('linux', 'win')):
            return
        if self.isMaximized() or self.isFullScreen():
            self.clearMask()
            self._mask_outer_children(None)
            return
        width, height, radius = self.width(), self.height(), 14
        if width < 2 * radius or height < 2 * radius:
            return
        region = QRegion(0, radius, width, height - 2 * radius)
        region |= QRegion(radius, 0, width - 2 * radius, height)
        for x in (0, width - 2 * radius):
            for y in (0, height - 2 * radius):
                region |= QRegion(x, y, 2 * radius, 2 * radius,
                                  QRegion.RegionType.Ellipse)
        self.setMask(region)
        self._mask_outer_children(region)

    def _mask_outer_children(self, outer_region):
        """Clip child backgrounds too; the root mask may not clip their pixels."""
        children = (self.menuWidget(), self.centralWidget(),
                    getattr(self, 'ai_dock', None), self.statusBar())
        for child in children:
            if child is None:
                continue
            if not getattr(child, "isWidgetType", lambda: False)():
                continue
            if child is getattr(self, 'ai_dock', None) and (child.isFloating() or child.parentWidget() is not self):
                continue
            if (callable(getattr(child, "isFloating", None))
                    and callable(getattr(child, "parentWidget", None))
                    and (child.isFloating() or child.parentWidget() is not self)):
                continue
            if outer_region is None:
                child.clearMask()
                continue
            pos = child.mapTo(self, QPoint(0, 0))
            clipped = outer_region.translated(-pos.x(), -pos.y()) & QRegion(child.rect())
            if clipped == QRegion(child.rect()):
                child.clearMask()
            else:
                child.setMask(clipped)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self._update_window_shape()
            self._position_resize_handles()
