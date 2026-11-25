import argparse

from core.game import Game
from scenes.title import TitleScene


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sprites", choices=("default", "cairo", "none"), default="default",
                        help="default = assets/sprites, cairo = assets/sprites_cairo, none = tanpa assets")
    args = parser.parse_args()
    game = Game(sprites=args.sprites)
    game.scenes.push(TitleScene())
    game.run()


if __name__ == "__main__":
    main()
