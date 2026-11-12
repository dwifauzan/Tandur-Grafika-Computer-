"""Dev tool: render a few scenes off-screen and save screenshots, to eyeball the game.

    python tools/snap.py OUT_DIR
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.game import Game  # noqa: E402
from scenes.play import PlayScene  # noqa: E402
from scenes.title import TitleScene  # noqa: E402
from vn.scene import VNScene  # noqa: E402


def frames(game, n):
    for _ in range(n):
        game.step()
    game.render()


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    game = Game(visible=False)
    try:
        game.scenes.push(TitleScene())
        frames(game, 120)
        game.screenshot(out / "1_title.png")

        game.scenes.replace(PlayScene())          # intro cutscene starts on top
        frames(game, 60)
        for _ in range(8):                        # let the typewriter finish
            game.step()
        frames(game, 200)
        game.screenshot(out / "2_intro.png")

        game.state.set("intro_done", True)
        game.scenes.pop()                         # drop the intro overlay
        play = game.scenes.top
        frames(game, 90)
        game.screenshot(out / "3_farm.png")

        # Walk next to Wira and open his dialogue with a portrait on stage.
        play.player.gx, play.player.gy = 8.0, 8.0
        frames(game, 30)
        game.screenshot(out / "4_prompt.png")
        game.scenes.push(VNScene("wira_talk"))
        frames(game, 200)
        game.screenshot(out / "5_wira.png")
        game.step()
        game.scenes.top.rt.advance(); game.scenes.top.rt.advance(); game.scenes.top.rt.advance()
        frames(game, 120)
        game.screenshot(out / "6_menu.png")
        print("saved to", out)
    finally:
        game.shutdown()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
