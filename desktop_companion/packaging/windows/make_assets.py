"""Render Windows installer assets: app icon and version resource.

Runs on any interpreter with Pillow installed; the setup driver
runs it with the build venv's Python:

    python packaging/windows/make_assets.py
"""

from __future__ import annotations

import argparse
import tomllib
from pathlib import Path

ICON_SIZES = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def main(argv: list[str] | None = None) -> int:
    """Write uwuchat.ico and version_info.txt into the assets dir."""
    args = _arguments(argv)
    windows = Path(__file__).resolve().parent
    version = args.version or _package_version(windows)
    assets = _resolve(args.assets_dir, windows / ".build" / "assets")
    make_icon(windows, assets)
    write_version_info(assets, version)
    return 0


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets-dir", default=None)
    parser.add_argument("--version", default=None)
    return parser.parse_args(argv)


def _package_version(windows: Path) -> str:
    pyproject = windows.parent.parent / "pyproject.toml"
    return tomllib.loads(pyproject.read_text())["project"]["version"]


def _resolve(value: str | None, default: Path) -> Path:
    return Path(value).expanduser().resolve() if value else default


def make_icon(windows: Path, assets: Path) -> Path:
    """Render the app .ico from the packaged ghost artwork."""
    from PIL import Image

    assets.mkdir(parents=True, exist_ok=True)
    source = windows.parent.parent / "src" / "uwuchat_companion" / "uwuchat-ghost.png"
    icon = assets / "uwuchat.ico"
    with Image.open(source) as image:
        image.save(icon, sizes=ICON_SIZES)
    print(f"icon: {icon}")
    return icon


def write_version_info(assets: Path, version: str) -> Path:
    """Write the PyInstaller version resource for this release."""
    assets.mkdir(parents=True, exist_ok=True)
    numbers = _version_tuple(version)
    path = assets / "version_info.txt"
    path.write_text(_version_template(version, numbers))
    print(f"version info: {path}")
    return path


def _version_tuple(version: str) -> tuple[int, int, int, int]:
    parts = [int(part) for part in version.split(".")]
    if len(parts) > 4 or any(part < 0 for part in parts):
        raise SystemExit(f"version is not MS style: {version}")
    padded = parts + [0] * (4 - len(parts))
    return (padded[0], padded[1], padded[2], padded[3])


def _version_template(version: str, numbers: tuple[int, int, int, int]) -> str:
    major, minor, patch, build = numbers
    return f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({major}, {minor}, {patch}, {build}),
    prodvers=({major}, {minor}, {patch}, {build}),
    mask=0x3F,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0),
  ),
  kids=[
    StringFileInfo(
      [
        StringTable(
          '040904B0',
          [
            StringStruct('CompanyName', 'Capsize LLC'),
            StringStruct('FileDescription',
                         'UwUchat desktop companion'),
            StringStruct('FileVersion', '{version}'),
            StringStruct('ProductName', 'UwUchat'),
            StringStruct('ProductVersion', '{version}'),
          ],
        ),
      ],
    ),
    VarFileInfo([VarStruct('Translation', [1033, 1200])]),
  ],
)
"""


if __name__ == "__main__":
    raise SystemExit(main())
