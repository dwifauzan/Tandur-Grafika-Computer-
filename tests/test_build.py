"""Icon and installer pictures made by tools/build.py (PyInstaller itself is not run)."""
from PIL import Image

from config import ASSETS
from tools.build import branding


def test_branding_draws_every_icon_size_and_installer_picture(tmp_path):
    branding(tmp_path)
    icon = Image.open(tmp_path / "tandur.ico")
    assert icon.info["sizes"] == {(n, n) for n in (16, 32, 48, 64, 128, 256)}
    for size, name in ((16, "icon_turnip"), (32, "app_icon")):       # drawn for that size, not shrunk from 256
        art = Image.open(ASSETS / "sprites" / f"{name}.png").convert("RGBA")
        assert icon.ico.getimage((size, size)).convert("RGBA").tobytes() == art.tobytes()
    assert Image.open(tmp_path / "wizard.bmp").size == (328, 628)
    assert Image.open(tmp_path / "wizard_small.bmp").size == (116, 116)
