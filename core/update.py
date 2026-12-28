"""Update the packaged game from inside the game: find a newer GitHub release, download it, install it.

Only packaged builds carry version.txt (written by tools/build.py for tagged releases), so a game run from source
never contacts GitHub. Windows installs in place and restarts; elsewhere the button opens the download page.
"""
from __future__ import annotations

import hashlib
import json
import platform
import re
import ssl
import subprocess
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path
from urllib.request import Request, urlopen

from config import ROOT

REPO = "dwifauzan/Tandur-Grafika-Computer-"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
DOWNLOAD_PAGE = f"https://github.com/{REPO}/releases/latest"
INSTALLER = "Tandur-Setup-Windows-x64.exe"
VERSION_FILE = ROOT / "version.txt"


def parse_version(text):
    """'v0.4.1' -> (0, 4, 1), or None for anything else."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", str(text).strip())
    return tuple(map(int, m.groups())) if m else None


def _open(url):
    context = ssl.create_default_context()
    if sys.platform == "darwin":                        # a packaged Python does not find the macOS certificates itself
        context.load_verify_locations("/etc/ssl/cert.pem")
    return urlopen(Request(url, headers={"User-Agent": "Tandur"}), timeout=15, context=context)


class Updater:
    """state: idle | available | downloading | ready | failed. Network work runs in a background thread."""

    def __init__(self, version=None):
        if version is None and VERSION_FILE.exists():
            version = VERSION_FILE.read_text(encoding="utf-8").strip()
        self.version = version
        self.state = "idle"
        self.latest = ""             # tag of the newer release, e.g. "v0.4.0"
        self.progress = 0.0
        self.asset = None
        self.file = None
        self._checked = False

    def check(self):
        """Look once per session. Being offline is normal, so a failed check is silent."""
        if parse_version(self.version) and not self._checked:
            self._checked = True
            threading.Thread(target=self._check, daemon=True).start()

    def _check(self):
        try:
            with _open(LATEST) as reply:
                release = json.load(reply)
            found = parse_version(release["tag_name"])
            name = f"Tandur-macOS-{platform.machine()}.dmg" if sys.platform == "darwin" else INSTALLER
            asset = next((a for a in release["assets"] if a["name"] == name), None)     # a Mac installer may come later
            if found and found > parse_version(self.version) and asset:
                self.latest, self.asset = release["tag_name"], asset
                self.state = "available"
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"Update check skipped: {exc}")

    def start(self):
        """The player asked for the update."""
        if sys.platform != "win32":
            webbrowser.open(DOWNLOAD_PAGE)
        elif self.state in ("available", "failed"):
            self.state, self.progress = "downloading", 0.0
            threading.Thread(target=self._download, daemon=True).start()

    def _download(self):
        try:
            target = Path(tempfile.mkdtemp(prefix="tandur-update-")) / INSTALLER
            digest = hashlib.sha256()
            with _open(self.asset["browser_download_url"]) as reply, open(target, "wb") as out:
                while chunk := reply.read(1 << 16):
                    out.write(chunk)
                    digest.update(chunk)
                    self.progress = min(1.0, out.tell() / self.asset["size"])
            if f"sha256:{digest.hexdigest()}" != self.asset["digest"]:       # damaged or tampered: never run it
                target.unlink()
                raise ValueError("checksum mismatch")
            self.file = target
            self.state = "ready"
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"Update failed: {exc}")
            self.state = "failed"

    def install(self):
        """Run the installer silently; installer.iss starts the new version again because of /relaunch=1."""
        try:
            subprocess.Popen([str(self.file), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/relaunch=1"])
            return True
        except OSError as exc:                                # e.g. blocked by an antivirus or company policy
            print(f"Update failed: {exc}")
            self.state = "failed"
            return False
