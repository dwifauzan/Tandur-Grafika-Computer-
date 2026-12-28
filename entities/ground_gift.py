"""A present lying in the grass, waiting to be picked up."""
import math

from config import TILE_HEIGHT, TILE_WIDTH
from engine.iso import grid_to_world


class GroundGift:
    def __init__(self, key, item, gx, gy):
        self.key, self.item = key, item          # key: where it was found, for GameState "foraged"
        self.gx, self.gy = gx, gy
        self.t = (gx * 7 + gy * 13) % 10

    @property
    def depth(self) -> float:
        return self.gx + self.gy

    def draw(self, batch, atlas):
        wx, wy = grid_to_world(self.gx, self.gy, TILE_WIDTH, TILE_HEIGHT)
        bob = round(math.sin(self.t * 3) * 1.5)
        batch.quad(atlas[f"icon_{self.item}"], round(wx) - 8, round(wy) - 15 + bob, 16, 16)
        twinkle = self.t * 1.3 % 1                 # a spark circling it, so it catches the eye
        a = math.sin(math.pi * twinkle)
        batch.quad(atlas.white, round(wx + 11 * math.cos(self.t * 2)), round(wy - 8 + 7 * math.sin(self.t * 2)), 2, 2,
                   (1.0, 0.95, 0.60, a))
