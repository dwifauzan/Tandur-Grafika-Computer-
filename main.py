from core.game import Game
from scenes.title import TitleScene


def main():
    game = Game()
    game.scenes.push(TitleScene())
    game.run()


if __name__ == "__main__":
    main()
