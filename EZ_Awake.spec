# -*- mode: python ; coding: utf-8 -*-
# EZAwake cross-platform PyInstaller spec
# Build:  pyinstaller EZ_Awake.spec --clean
# Output: dist/EZAwake.exe  (Windows)
#         dist/EZAwake.app  (macOS)
#         dist/EZAwake      (Linux)

import sys

IS_WIN   = sys.platform == 'win32'
IS_MAC   = sys.platform == 'darwin'
IS_LINUX = sys.platform.startswith('linux')

# Platform-specific pystray backend
_pystray = (
    ['pystray._win32']         if IS_WIN  else
    ['pystray._darwin']        if IS_MAC  else
    ['pystray._xorg', 'pystray._gtk']
)

_hidden = [
    'PIL._tkinter_finder',
    'PIL.Image',
    'PIL.ImageDraw',
    'pkg_resources',
] + _pystray

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['_bootlocale'],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='EZAwake',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=IS_MAC,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

if IS_MAC:
    app = BUNDLE(
        exe,
        name='EZAwake.app',
        icon=None,
        bundle_identifier='com.ezawake.app',
        info_plist={
            'CFBundleName': 'EZ Awake',
            'CFBundleDisplayName': 'EZ Awake',
            'CFBundleShortVersionString': '1.0.0',
            'CFBundleVersion': '1.0.0',
            'NSHighResolutionCapable': True,
            'NSRequiresAquaSystemAppearance': False,
            'LSUIElement': False,
        },
    )
