# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

import PySide6
import importlib.util
from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata

# Optional system-webview host; never collect QtWebEngine/CEF as a fallback.
WEB_DATA, WEB_BINARIES, WEB_IMPORTS = [], [], []
if importlib.util.find_spec('webview'):
    WEB_DATA, WEB_BINARIES, WEB_IMPORTS = collect_all('webview')
    WEB_IMPORTS = [name for name in WEB_IMPORTS
                   if name not in ('webview.platforms.qt', 'webview.platforms.cef')]

# ci_smoke 通过模块名逐个导入；PyInstaller 无法从字符串推断这些依赖。
# 显式保留也能覆盖插件/平台代码按需加载但主窗口启动路径未直接 import 的模块。
SMOKE_IMPORTS = [
    'paths', 'settings',
    'os_platform.system', 'os_platform.openpath', 'os_platform.temperature', 'os_platform.notify',
    'launcher_app.instances.game_command', 'launcher_app.ui.lan_tools', 'launcher_app.ui.instance_manager', 'launcher_app.ui.version_home', 'launcher_app.ui.online_center',
    'launcher_app.ai.assistant_ui', 'launcher_app.ai.local_ai', 'ci_smoke', 'tools.fetch_llamacpp',
]

# PySide6 的 QtCore 依赖同目录中的 MSVC/Qt 运行库；显式补齐运行库。
# 成品仍必须通过 build_release.ps1 的真实启动检查后才能发布。
PYSIDE6_DIR = Path(PySide6.__file__).parent
MSVC_RUNTIME_NAMES = (
    'msvcp140.dll',
    'msvcp140_1.dll',
    'msvcp140_2.dll',
    'msvcp140_codecvt_ids.dll',
    'vcruntime140.dll',
    'vcruntime140_1.dll',
)
PYSIDE6_BINARIES = [
    (str(PYSIDE6_DIR / name), 'PySide6')
    for name in MSVC_RUNTIME_NAMES
]
# External Java distributions expect the VC runtime from the operating system.
# Keep a collision-free copy for clean Windows VMs instead of exposing all Qt DLLs.
EXTERNAL_RUNTIME_BINARIES = [
    (str(PYSIDE6_DIR / name), 'external-runtime')
    for name in ('vcruntime140.dll', 'vcruntime140_1.dll')
]
a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=PYSIDE6_BINARIES + EXTERNAL_RUNTIME_BINARIES + WEB_BINARIES,
    datas=[
        ('onboarding-images/newbie.png', 'onboarding-images'),
        ('onboarding-images/veteran.png', 'onboarding-images'),
        ('docs/siliconflow-tutorial.md', 'docs'),
        ('docs-assets/siliconflow/*.png', 'docs-assets/siliconflow'),
        ("launcher_app/ui/workspace/qml/*.qml", "launcher_app/ui/workspace/qml"),
        ('bridge-mod/dist/*.jar', 'bridge-mod'),
        ('launcher_app/ui/skin_studio/er_fan_yo.png', 'launcher_app/ui/skin_studio'),
        ('icons/*.svg', 'icons'),
        ('icons/grass_block.png', 'icons'),
        ('icons/server_cabinet_dark.png', 'icons'),
        ('icons/server_cabinet_light.png', 'icons'),
        ('assets/-7878592509531134518.png', 'assets'),
        ('LICENSE', '.'),
        ('THIRD_PARTY.md', '.'),
        ('THIRD_PARTY_NOTICES.md', '.'),
        (str(PYSIDE6_DIR / 'resources' / 'icudtl.dat'), 'PySide6/resources'),
    ] + [(f'languages/{lang}.json', 'languages') for lang in ('en', 'ja', 'ko', 'fr', 'es', 'ru', 'ar')] + WEB_DATA + copy_metadata("Pillow"),
    hiddenimports=WEB_IMPORTS + SMOKE_IMPORTS + collect_submodules('launcher_app.features'),
    hookspath=[str(Path(SPECPATH) / 'tools' / 'pyinstaller_hooks')],
    hooksconfig={},
    runtime_hooks=['tools/pyi_runtime_clean_dll_path.py'],
    excludes=['webview.platforms.qt', 'webview.platforms.cef', 'PySide6.QtWebEngineCore',
              'PySide6.QtWebEngineWidgets', 'PySide6.QtWebEngineQuick', 'cefpython3'],
    noarchive=False,
    optimize=0,
)

# Qt 6 uses Windows' ICU forwarding DLLs. A developer PATH may also contain an
# unrelated ICU build (for example Poppler's versioned ICU). PyInstaller can
# mistake that build for Qt's dependency and place it beside the executable,
# where it shadows the compatible Windows component and breaks QtCore import.
_FOREIGN_ICU = {'icuuc.dll', 'icudt78.dll'}
a.binaries = type(a.binaries)(
    item for item in a.binaries if item[0].lower() not in _FOREIGN_ICU
)
import sys
sys.path.insert(0, str(Path(SPECPATH) / 'tools'))
from bundle_credentials import inject_credentials
inject_credentials(a, SPECPATH)
# A fresh PYZ prevents incremental builds from reusing an old/rotated key.
from PyInstaller.config import CONF
from uuid import uuid4
pyz = PYZ(a.pure, name=str(Path(CONF['workpath']) / ('PYZ-' + uuid4().hex + '.pyz')))

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AgentMinecraftLauncher',
    icon='icons/grass_block.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,   # 关闭 UPX:压缩壳特征易触发 SmartScreen/杀软误报(2026-08-26 改)
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
