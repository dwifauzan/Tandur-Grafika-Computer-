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

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


def main() -> None:
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
               "--name", "Tandur", "--distpath", str(DIST), "--workpath", str(ROOT / "build"),
               "--specpath", str(ROOT / "build"), "--add-data", f"{ROOT / 'assets'}:assets",
               "--collect-binaries", "glfw"]
    if sys.platform == "darwin":
        command += ["--osx-bundle-identifier", "com.dwifauzan.tandur"]
    if os.environ.get("GITHUB_REF_TYPE") == "tag":            # a release: the game compares this with the newest one
        version = ROOT / "build" / "version.txt"
        version.parent.mkdir(exist_ok=True)
        version.write_text(os.environ["GITHUB_REF_NAME"].removeprefix("v"), encoding="utf-8")
        command += ["--add-data", f"{version}:."]
    env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(ROOT / "build" / "pyinstaller-cache"))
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
