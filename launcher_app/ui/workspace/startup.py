from launcher_app.ui.ui_notifications import inline_notice, action_question
from launcher_app.ui.dialog_buttons import StandardButton
import os
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QLockFile, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtQuick import QQuickView
from PySide6.QtGui import QGuiApplication
import launcher_app.core.updater as updater
from launcher_app.core.i18n import t
import paths
from settings import load_settings


def application_icon() -> QIcon:
    """统一窗口/任务栏图标；源码和 PyInstaller 单文件版都从 icons/ 读取。"""
    root = getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3])
    return QIcon(os.path.join(root, "icons", "grass_block.png"))


def startup_splash() -> QQuickView:
    view = QQuickView()
    view.setFlags(Qt.SplashScreen | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
    view.setColor(Qt.transparent)
    view.setSource(QUrl.fromLocalFile(str(Path(__file__).parent / "qml" / "StartupSplash.qml")))
    if view.status() == QQuickView.Error:
        raise RuntimeError("\n".join(error.toString() for error in view.errors()))
    area = view.screen().availableGeometry()
    view.setPosition(area.x() + (area.width() - view.width()) // 2,
                     area.y() + (area.height() - view.height()) // 2)
    return view


def _open_auto_tutorial_safe(window):
    """首次启动选「新手」后自动开引导式教程;失败只记日志,不影响使用。"""
    try:
        window.open_guide_demo()
    except Exception as e:
        try:
            window._log_feedback(f"自动新手教程启动失败:{e}", "警告")
        except Exception:
            pass

def run_gui(smoke=False):
    print("正在获取版本列表(首次约几秒,请稍等)...")
    app = QGuiApplication(sys.argv)
    app.setWindowIcon(application_icon())
    from launcher_app.ui.ui_style import apply_global_dark_palette, set_theme_mode
    set_theme_mode(load_settings().get('ui_theme', 'system'))
    apply_global_dark_palette(app)   # 系统深色 → 全局深色调色板,统一对话框/菜单/标签页

    # 退出兜底:强制回收本地模型 llama-server 子进程,避免孤儿(关闭走 closeEvent.shutdown,
    # 但异常退出/多路径时可能漏;atexit + aboutToQuit 双保险,配合 local_ai._TRACKED_PROCS)。
    try:
        from launcher_app.ai.local_ai import _reap_tracked as _reap_llama
        app.aboutToQuit.connect(_reap_llama)
    except Exception:
        pass

    # Protect one launcher data directory across processes on Windows, Linux,
    # and macOS. Keep the lock object alive for the full GUI lifetime.
    _instance_lock = None
    if not smoke:
        _instance_lock = QLockFile(os.path.join(paths.CONFIG_DIR, 'launcher_app.instances.launcher.lock'))
        _instance_lock.setStaleLockTime(0)
        if not _instance_lock.tryLock(0):
            if _instance_lock.error() == QLockFile.LockError.LockFailedError:
                answer = action_question(
                    None,
                    t('启动器已在运行'),
                    t('检测到这个数据目录已有一个启动器进程。\n\n仍要再启动一个吗？多个窗口可能同时修改配置、下载或操作同一实例。'),
                    StandardButton.Yes | StandardButton.No,
                    StandardButton.Yes,
                )
                if answer != StandardButton.Yes:
                    raise SystemExit(0)
            else:
                from launcher_app.ui.confirmation import modal_choice
                modal_choice(
                    None, t('无法启动'),
                    t('无法创建单实例锁文件：{v0}\n请检查 AMCL 文件夹的写入权限后重试。').format(v0=(_instance_lock.fileName())),
                    [t('关闭')])
                raise SystemExit(1)

    splash = startup_splash()
    splash.show()
    splash.rootObject().setProperty("message", "正在读取启动器设置…")
    app.processEvents()

    # 首次启动:还没配置过游戏目录 → 弹引导界面(选路径 + 首次配置 AI + 新手/老手)
    first = not smoke and not (load_settings().get("game_dir") or "").strip()
    _auto_tutorial = False
    if first:
        splash.hide()
        from launcher_app.ui.onboarding import OnboardingDialog
        od = OnboardingDialog()
        od.exec()
        # 新手:配置完成后自动走一遍引导式新手教程(老手跳过,设置→界面可重播)
        if getattr(od, "want_tutorial", False):
            _auto_tutorial = True

        splash.show()
        splash.rootObject().setProperty("message", "正在加载启动器组件…")
        app.processEvents()

    splash.rootObject().setProperty("message", "正在加载功能模块与界面…")
    app.processEvents()
    from concurrent.futures import ThreadPoolExecutor
    from launcher_app.core.i18n import read_packs_from_dir
    bundle_dir = Path(__file__).resolve().parents[3] / "languages"
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="startup-language") as pool:
        bundled_packs = pool.submit(read_packs_from_dir, str(bundle_dir))
        from .window import MainWindow
        window = MainWindow(bundled_packs_future=bundled_packs)
    app.styleHints().colorSchemeChanged.connect(window._on_system_color_scheme_changed)
    window.setWindowIcon(application_icon())
    splash.rootObject().setProperty("message", "正在扫描已有实例…")
    app.processEvents()
    if not smoke:
        window.load_versions()  # 启动时先加载一次
    window.show()
    app.processEvents()
    splash.close()
    del splash
    # 更新脚本只有收到这个“主窗口已显示”标记才会删除旧版备份；否则自动回退。
    updater.confirm_pending_update(paths.BASE_DIR)
    _rollback_notice = updater.consume_rollback_notice(paths.BASE_DIR)
    if _rollback_notice:
        QTimer.singleShot(
            500,
            lambda message=_rollback_notice: inline_notice(
                window, t('已恢复旧版本'), message),
        )
    _startup_smoke_status = 0
    if smoke:
        from ci_smoke import _report, packaged_file_errors
        _startup_errors = packaged_file_errors()
        if _startup_errors:
            _startup_smoke_status = 1
            for _error in _startup_errors:
                _report("SMOKE FAIL: " + _error, error=True)
        else:
            app.processEvents()
            _report("SMOKE OK: packaged launcher reached its first usable window")
        QTimer.singleShot(250, app.quit)
    # 首次启动选了「新手」→ 自动走一遍引导式新手教程(用 QTimer 延迟到首帧后,保证控件就绪)
    if _auto_tutorial:
        QTimer.singleShot(400, lambda: _open_auto_tutorial_safe(window))
    _app_exit_code = app.exec()
    # Destroy the Quick scenes while the interpreter can still run their Python callbacks.
    from shiboken6 import delete, isValid
    sys.excepthook = sys.__excepthook__
    if isValid(window):
        delete(window)
    app.shutdown()
    sys.exit(_startup_smoke_status if smoke else _app_exit_code)
