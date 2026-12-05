# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller onedir bundle for the API-only UwUchat desktop client."""

import ctypes.util
import os

from PyInstaller.building.datastruct import TOC
from PyInstaller.utils.hooks import (
    collect_submodules,
    copy_metadata,
)

# SPECPATH is the directory holding this file, provided by PyInstaller.
SRC = os.path.join(SPECPATH, "..", "src", "uwuchat_companion")

# SONAMEs PyInstaller's analysis misses that minimal targets lack.
# Resolved from the build image so the bundle stays self-contained.
EXTRA_SYSTEM_LIBS = (
    "icudata",
    "unistring",
    "wayland-client",
    "wayland-server",
    "wayland-egl",
    "wayland-cursor",
    "xkbfile",
)
LIB_DIRS = (
    "/usr/lib/x86_64-linux-gnu",
    "/lib/x86_64-linux-gnu",
    "/usr/lib",
)


def _system_lib(name):
    found = ctypes.util.find_library(name)
    if not found:
        raise SystemExit(f"build image lacks lib{name}")
    for directory in LIB_DIRS:
        candidate = os.path.join(directory, found)
        if os.path.isfile(candidate):
            return (candidate, ".")
    raise SystemExit(f"cannot locate {found} in the build image")


if os.name == "posix":
    extra_binaries = [_system_lib(name) for name in EXTRA_SYSTEM_LIBS]
else:
    # Windows resolves Qt's runtime from the app directory; the
    # compiler toolchain there must not leak extra system libraries.
    extra_binaries = []

# Low-level system libraries that must resolve to the host copy.
# Vendoring these (notably libstdc++ and libX11) breaks Mesa GLX on
# targets newer than the build image, aborting WebEngine rendering.
SYSTEM_LIB_EXCLUDES = frozenset(
    {
        "libbsd.so.0",
        "libexpat.so.1",
        "libffi.so.8",
        "libfreetype.so.6",
        "libgcc_s.so.1",
        "libgio-2.0.so.0",
        "libglib-2.0.so.0",
        "libgmodule-2.0.so.0",
        "libgobject-2.0.so.0",
        "libmd.so.0",
        "libpcre2-8.so.0",
        "libpng16.so.16",
        "libstdc++.so.6",
        "libuuid.so.1",
        "libX11.so.6",
        "libX11-xcb.so.1",
        "libXau.so.6",
        "libXcomposite.so.1",
        "libXdamage.so.1",
        "libXdmcp.so.6",
        "libXext.so.6",
        "libXfixes.so.3",
        "libXi.so.6",
        "libXrandr.so.2",
        "libXrender.so.1",
        "libXtst.so.6",
        "libz.so.1",
    }
)

datas = [
    (os.path.join(SRC, "transcript"), "uwuchat_companion/transcript"),
    (os.path.join(SRC, "uwuchat-ghost.png"), "uwuchat_companion"),
    (os.path.join(SRC, "uwuchat-icon.svg"), "uwuchat_companion"),
    (
        os.path.join(SRC, "TRANSCRIPT_THIRD_PARTY_NOTICES.txt"),
        "uwuchat_companion",
    ),
]
datas += copy_metadata("keyring")
datas += copy_metadata("uwuchat-api-client")
datas += copy_metadata("uwuchat-desktop-companion")

hiddenimports = collect_submodules("keyring.backends")

a = Analysis(
    [os.path.join(SRC, "__main__.py")],
    pathex=[],
    binaries=extra_binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
if os.name == "posix":
    a.binaries = TOC(
        entry for entry in a.binaries if entry[0] not in SYSTEM_LIB_EXCLUDES
    )
pyz = PYZ(a.pure)
# build_setup.py stamps these on Windows; empty elsewhere.
win_icon = os.environ.get("UWUCHAT_WIN_ICON") or None
win_version = os.environ.get("UWUCHAT_WIN_VERSION") or None
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="uwuchat",
    icon=win_icon,
    version=win_version,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="uwuchat",
)
