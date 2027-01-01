"""The in-game updater: version checks, verified downloads, and the title-screen button (no real network)."""
import hashlib
import io
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

from core import update
from core.update import INSTALLER, Updater, parse_version
from scenes.title import TitleScene

DATA = b"new installer" * 9000


def _release(tag="v0.4.0", digest=None, name=INSTALLER):
    return {"tag_name": tag, "assets": [{"name": name, "size": len(DATA), "browser_download_url": "https://x/setup",
                                         "digest": digest or "sha256:" + hashlib.sha256(DATA).hexdigest()}]}


@pytest.fixture
def web(monkeypatch, tmp_path):
    pages = {update.LATEST: json.dumps(_release()).encode(), "https://x/setup": DATA}
    monkeypatch.setattr(update, "_open", lambda url: io.BytesIO(pages[url]))
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(update.tempfile, "mkdtemp", lambda prefix: str(tmp_path))
    return pages


def test_versions_compare_as_numbers():
    assert parse_version("v0.10.0") > parse_version("0.9.9")
    assert parse_version("dev") is None and parse_version(None) is None


def test_offers_only_newer_releases_that_have_an_installer(web):
    for current, release, state in (("0.3.0", _release(), "available"), ("0.4.0", _release(), "idle"),
                                    ("0.5.0", _release(), "idle"), ("0.3.0", _release(name="other.zip"), "idle"),
                                    ("0.3.0", {"message": "rate limited"}, "idle")):
        web[update.LATEST] = json.dumps(release).encode()
        up = Updater(current)
        up._check()
        assert up.state == state, (current, release)


def test_mac_players_wait_until_their_own_installer_is_published(web, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(update.platform, "machine", lambda: "arm64")
    for name, state in ((INSTALLER, "idle"), ("Tandur-macOS-x86_64.dmg", "idle"), ("Tandur-macOS-arm64.dmg", "available")):
        web[update.LATEST] = json.dumps(_release(name=name)).encode()
        up = Updater("0.3.0")
        up._check()
        assert up.state == state, name


def test_source_checkout_never_contacts_github(monkeypatch):
    monkeypatch.setattr(update.threading, "Thread", lambda **kw: pytest.fail("must not start"))
    up = Updater()
    up.check()
    assert up.version is None and up.state == "idle"


def test_download_is_verified_before_it_can_run(web, tmp_path):
    up = Updater("0.3.0")
    up._check()
    up._download()
    assert up.state == "ready" and up.file.read_bytes() == DATA and up.progress == 1.0

    web[update.LATEST] = json.dumps(_release(digest="sha256:" + "0" * 64)).encode()
    bad = Updater("0.3.0")
    bad._check()
    bad._download()
    assert bad.state == "failed" and bad.file is None and not (tmp_path / INSTALLER).exists()


@pytest.fixture
def mac(web, monkeypatch, tmp_path):
    """An installed Tandur.app, and a fake hdiutil that 'mounts' a newer one."""
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(update.platform, "machine", lambda: "arm64")
    web[update.LATEST] = json.dumps(_release(name="Tandur-macOS-arm64.dmg")).encode()
    app = tmp_path / "Applications" / "Tandur.app"
    game = app / "Contents" / "MacOS" / "Tandur"
    game.parent.mkdir(parents=True)
    game.write_text("old")
    monkeypatch.setattr(sys, "executable", str(game))

    def hdiutil(command, **kw):
        if command[1] == "attach":
            new = tmp_path / "dmg" / "Tandur.app" / "Contents" / "MacOS" / "Tandur"
            new.parent.mkdir(parents=True)
            new.write_text("new")
    monkeypatch.setattr(subprocess, "run", hdiutil)
    up = Updater("0.3.0")
    up._check()
    return SimpleNamespace(up=up, app=app, game=game)


def test_mac_app_is_replaced_in_place_and_reopened(mac, monkeypatch):
    started = []
    monkeypatch.setattr(subprocess, "Popen", started.append)
    mac.up._download()
    assert mac.up.state == "ready" and mac.game.read_text() == "new"
    assert [p.name for p in mac.app.parent.iterdir()] == ["Tandur.app"]                 # nothing left behind
    assert mac.up.install() and started == [["open", "-n", str(mac.app)]]


def test_mac_keeps_the_old_app_when_replacing_fails_then_offers_the_download_page(mac, monkeypatch):
    rename = update.Path.rename

    def refuse(self, target):
        if self.name == ".Tandur-new.app":
            raise PermissionError("not allowed")
        return rename(self, target)
    opened = []
    monkeypatch.setattr(update.Path, "rename", refuse)
    monkeypatch.setattr(update.webbrowser, "open", opened.append)
    mac.up._download()
    assert mac.up.state == "failed" and mac.game.read_text() == "old"
    mac.up.start()
    assert opened == [update.DOWNLOAD_PAGE]


def test_mac_app_opened_from_the_disk_image_goes_to_the_download_page(mac, monkeypatch):
    opened = []
    monkeypatch.setattr(update.os, "access", lambda path, mode: False)
    monkeypatch.setattr(update.webbrowser, "open", opened.append)
    mac.up.start()
    assert opened == [update.DOWNLOAD_PAGE] and mac.up.state == "available"


def test_title_button_appears_blocks_play_while_downloading_then_installs(monkeypatch):
    monkeypatch.setattr(subprocess, "Popen", lambda args: started.append(args))
    started, quits = [], []
    title = TitleScene()
    up = Updater("0.3.0")
    title.game = SimpleNamespace(saves=SimpleNamespace(info=lambda: None), updates=up, quit=lambda: quits.append(1))
    title.on_enter()
    assert title._offer_update() is False and title.actions == ["new", "quit"]
    up.state, up.latest = "available", "v0.4.0"
    assert title._offer_update() is False
    assert title.actions == ["new", "update", "quit"] and title.menu.labels == ["Mulai Bertani", "Perbarui ke v0.4.0", "Keluar"]
    up.state, up.progress = "downloading", 0.42
    assert title._offer_update() is True and title.menu.labels[1] == "Mengunduh... 42%"
    up.state, up.file = "ready", "setup.exe"
    title._offer_update()
    assert quits == [1] and started[0][0] == "setup.exe" and "/relaunch=1" in started[0]
