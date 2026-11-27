import argparse

from core.game import Game
from scenes.title import TitleScene


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sprites", choices=("default", "cairo", "none"), default="default",
                        help="default = assets/sprites, cairo = assets/sprites_cairo, none = tanpa assets")
    parser.add_argument("--smoke-test", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    game = Game(visible=not args.smoke_test, sprites=args.sprites)
    if args.smoke_test:
        try:
            game.scenes.push(TitleScene())
            game.step()
            game.render()
            from scenes.play import PlayScene
            game.state.set("intro_done", True)
            game.scenes.replace(PlayScene())
            game.step()
            game.render()
        finally:
            game.shutdown()
    else:
        game.scenes.push(TitleScene())
        game.run()


if __name__ == "__main__":
    main()
