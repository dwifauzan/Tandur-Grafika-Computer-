"""Build a standalone desktop game with PyInstaller on the current operating system.

Install requirements-build.txt, then run: python tools/build.py
"""
from __future__ import annotations

import platform
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


def branding(folder: Path) -> None:
    """Icon and installer pictures, enlarged from the game's own sprites (build/tandur.ico, build/wizard*.bmp)."""
    sprites = ROOT / "assets" / "sprites"

    def sprite(name, scale):
        image = Image.open(sprites / f"{name}.png").convert("RGBA")
        return image.resize((image.width * scale, image.height * scale), Image.NEAREST)

    folder.mkdir(exist_ok=True)
    sizes = [sprite("app_icon", scale) for scale in (8, 4, 2, 1)]
    sizes.append(sizes[0].resize((48, 48), Image.BOX))               # 48 is no whole multiple of the 32 px art
    sizes.append(sprite("icon_turnip", 1))                          # the scene is unreadable at 16 px
    sizes[0].save(folder / "tandur.ico", sizes=[image.size for image in sizes], append_images=sizes[1:])

    sky = Image.open(sprites / "bg_dawn.png").convert("RGBA")
    scale = -(-628 // sky.height)                                   # tall enough for the 328x628 side picture
    side = sky.resize((sky.width * scale, sky.height * scale), Image.NEAREST)
    left, top = (side.width - 328) // 2, side.height - 628
    side = side.crop((left, top, left + 328, top + 628))
    farmer = sprite("player_show", 7)
    side.alpha_composite(farmer, ((328 - farmer.width) // 2, 612 - farmer.height))
    turnip = sprite("icon_turnip", 7)
    side.alpha_composite(turnip, ((328 - turnip.width) // 2, 612 - farmer.height - 92))
    side.convert("RGB").save(folder / "wizard.bmp")

    small = Image.new("RGBA", (116, 116), "white")
    small.alpha_composite(sprite("app_icon", 3), (10, 10))
    small.convert("RGB").save(folder / "wizard_small.bmp")


def version_resource(version: str) -> str:
    """What Windows shows under Properties > Details, so Tandur.exe is not an anonymous file."""
    numbers = tuple(int(n) for n in version.split(".")) + (0,)
    texts = {"CompanyName": "dwifauzan", "FileDescription": "Tandur", "FileVersion": version, "InternalName": "Tandur",
             "OriginalFilename": "Tandur.exe", "ProductName": "Tandur", "ProductVersion": version}
    strings = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in texts.items())
    return (f"VSVersionInfo(ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}), kids=["
            f"StringFileInfo([StringTable('040904B0', [{strings}])]), "
            f"VarFileInfo([VarStruct('Translation', [1033, 1200])])])")


def main() -> None:
    build = ROOT / "build"
    branding(build)
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
               "--name", "Tandur", "--distpath", str(DIST), "--workpath", str(build),
               "--specpath", str(build), "--icon", str(build / "tandur.ico"),
               "--noupx",                        # packed executables often trigger false antivirus alarms
               "--add-data", f"{ROOT / 'assets'}:assets",
               "--collect-binaries", "glfw"]
    if sys.platform == "darwin":
        command += ["--osx-bundle-identifier", "com.dwifauzan.tandur"]
    if sys.platform == "linux":
        command += ["--hidden-import", "OpenGL.platform.egl"]     # PyOpenGL picks it at run time on Wayland
    version = "0.1.0"
    if os.environ.get("GITHUB_REF_TYPE") == "tag":            # a release: the game compares this with the newest one
        version = os.environ["GITHUB_REF_NAME"].removeprefix("v")
        (build / "version.txt").write_text(version, encoding="utf-8")
        command += ["--add-data", f"{build / 'version.txt'}:."]
    if sys.platform == "win32":
        (build / "version_info.txt").write_text(version_resource(version), encoding="utf-8")
        command += ["--version-file", str(build / "version_info.txt")]
    env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(build / "pyinstaller-cache"))
    subprocess.run([*command, str(ROOT / "main.py")], cwd=ROOT, env=env, check=True)

    if sys.platform == "darwin":
        app = DIST / "Tandur.app"
        assert (app / "Contents" / "MacOS" / "Tandur").exists(), "missing game executable"
        with tempfile.TemporaryDirectory(prefix="tandur-dmg-") as directory:
            stage = Path(directory)
            shutil.copytree(app, stage / app.name, symlinks=True)
            (stage / "Applications").symlink_to("/Applications")
            (stage / "Install.txt").write_text(
                "TANDUR\n\nDrag Tandur.app onto Applications to install.\n"
                "If macOS blocks the first launch, open System Settings > Privacy & Security > Open Anyway.\n"
                "This local build has not been notarized by Apple.\n", encoding="utf-8")
            dmg = DIST / f"Tandur-macOS-{platform.machine()}.dmg"
            subprocess.run(["hdiutil", "create", "-volname", "Tandur", "-srcfolder", str(stage),
                            "-ov", "-format", "UDZO", str(dmg)], check=True)
        print(f"Installer: {dmg}")
    elif sys.platform == "win32":
        assert (DIST / "Tandur" / "Tandur.exe").exists(), "missing game executable"
        archive = shutil.make_archive(str(DIST / f"Tandur-Windows-{platform.machine()}"), "zip", DIST, "Tandur")
        print(f"Portable game: {archive}")
    else:
        assert (DIST / "Tandur" / "Tandur").exists(), "missing game executable"
        archive = shutil.make_archive(str(DIST / f"Tandur-Linux-{platform.machine()}"), "gztar", DIST, "Tandur")
        print(f"Portable game: {archive}")


if __name__ == "__main__":
    main()
