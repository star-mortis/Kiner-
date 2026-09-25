# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_submodules


hiddenimports = (
    collect_submodules("google.generativeai")
    + collect_submodules("google.ai.generativelanguage")
)

a = Analysis(
    ["run.py"],
    pathex=["."],
    binaries=[],
    datas=[
        ("kiner/ui/web", "kiner/ui/web"),
        ("share/.env.example", "."),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Kiner",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)

app = BUNDLE(
    exe,
    name="Kiner.app",
    icon=None,
    bundle_identifier="com.starmortis.kiner",
    info_plist={
        "CFBundleDisplayName": "Kiner",
        "CFBundleName": "Kiner",
        "NSHighResolutionCapable": True,
    },
)
