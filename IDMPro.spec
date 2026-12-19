# PyInstaller spec: builds dist/IDMPro/ (one folder, fast start).
# Everything the user needs is inside: Python, PySide6 + web engine,
# Telethon, yt-dlp, cryptg, plus vendor/aria2c.exe and vendor/ffmpeg.exe
# when the build script has downloaded them.
import os
import sys

from PyInstaller.utils.hooks import collect_submodules

SPEC_DIR = os.path.abspath(SPECPATH)

datas = [
    (os.path.join(SPEC_DIR, "static"), "static"),
    (os.path.join(SPEC_DIR, "LICENSE.txt"), "."),
]
# Personal build only: if the builder created private_api.json with
# their own api_id/api_hash, bundle it so first login is QR-only.
# Never share an installer built this way (see README-APP.txt).
_private_api = os.path.join(SPEC_DIR, "private_api.json")
if os.path.exists(_private_api):
    datas.append((_private_api, "."))

binaries = []
vendor = os.path.join(SPEC_DIR, "vendor")
for name in ("aria2c.exe", "ffmpeg.exe", "aria2c", "ffmpeg"):
    path = os.path.join(vendor, name)
    if os.path.exists(path):
        binaries.append((path, "vendor"))

a = Analysis(
    [os.path.join(SPEC_DIR, "desktop_app.py")],
    pathex=[SPEC_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=[
        "app",
        "telegram_engine",
        "movie_link_downloader",
        "telegram_qr",
        "public_telegram",
        "cookie_export",
        "app_paths",
        "cryptg",
        "werkzeug",
        "flask",
        "PIL",
        # yt-dlp loads its site extractors and Telethon loads its
        # TL layer dynamically; static analysis alone can miss
        # submodules, which would only fail inside the installed
        # app. Collect every submodule of both, plus qrcode's
        # image backends.
    ] + collect_submodules("yt_dlp")
      + collect_submodules("telethon")
      + collect_submodules("qrcode"),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="IDMPro",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,          # windowed app, no black console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=(os.path.join(SPEC_DIR, "icon.ico") if sys.platform.startswith("win")
          else os.path.join(SPEC_DIR, "icon.icns")
          if os.path.exists(os.path.join(SPEC_DIR, "icon.icns"))
          else os.path.join(SPEC_DIR, "icon.png")),
    # Windows exe Properties only; other platforms reject this file.
    version=(os.path.join(SPEC_DIR, "version_info.txt")
             if sys.platform.startswith("win") else None),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="IDMPro",
)


# macOS: wrap the collected folder as a real .app bundle.
if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="IDM Pro.app",
        icon=(os.path.join(SPEC_DIR, "icon.icns")
              if os.path.exists(os.path.join(SPEC_DIR, "icon.icns"))
              else os.path.join(SPEC_DIR, "icon.png")),
        bundle_identifier="com.nyiboyz.idmpro",
        info_plist={
            "CFBundleName": "IDM Pro",
            "CFBundleDisplayName": "IDM Pro by Nyiboyz",
            "CFBundleShortVersionString": "1.0.0",
            "NSHumanReadableCopyright":
                "Copyright (c) 2026 Nyiboyz. Personal, non-commercial use only.",
            "NSHighResolutionCapable": True,
        },
    )
