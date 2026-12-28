"""Characters: anything with a body that stands on a tile and animates (player, NPCs)."""
from __future__ import annotations

from config import TILE_HEIGHT, TILE_WIDTH
from engine.iso import grid_to_world

WALK_FPS = 9.0
IDLE_FPS = 1.6
STEP_SECONDS = 0.34     # between footfalls at walking pace


class Character:
    """Position lives in grid space (tile centers at integers). Sprites are named
    <sprite_id>_<down|up|side>_<idle|walk>_<n>; 'left' mirrors the 'side' frames."""

    def __init__(self, sprite_id, gx, gy, facing="down"):
        self.sprite_id = sprite_id
        self.gx = float(gx)
        self.gy = float(gy)
        self.facing = facing          # down | up | left | right
        self.moving = False
        self.anim_t = 0.0
        self.step_t = 0.0             # seconds until the next footfall
        self.foot = 0
        self.lift = 0.0               # art pixels above ground level (standing on high ground)

    @property
    def world_position(self):
        """World pixel position of the feet."""
        return grid_to_world(self.gx, self.gy, TILE_WIDTH, TILE_HEIGHT)

    @property
    def depth(self) -> float:
        return self.gx + self.gy

    def tick_animation(self, dt):
        self.anim_t += dt

    def footstep(self, dt) -> bool:
        """True each time a foot lands (self.foot: 0 or 1). Pass a larger dt for a faster pace."""
        if not self.moving:
            self.step_t = 0.0
            return False
        self.step_t -= dt
        if self.step_t > 0:
            return False
        self.step_t += STEP_SECONDS
        self.foot = 1 - self.foot
        return True

    def face_toward(self, wx, wy):
        """Turn toward a world-space point."""
        fx, fy = self.world_position
        dx, dy = wx - fx, wy - fy
        if abs(dx) * 0.6 >= abs(dy):
            self.facing = "right" if dx > 0 else "left"
        else:
            self.facing = "down" if dy > 0 else "up"

    def frame_name(self) -> str:
        direction = "side" if self.facing in ("left", "right") else self.facing
        if self.moving:
            return f"{self.sprite_id}_{direction}_walk_{int(self.anim_t * WALK_FPS) % 4}"
        return f"{self.sprite_id}_{direction}_idle_{int(self.anim_t * IDLE_FPS) % 2}"

    def draw(self, batch, atlas):
        wx, wy = self.world_position
        batch.sprite(atlas[self.frame_name()], round(wx), round(wy - self.lift), flip_x=self.facing == "left",
                     lift=self.lift)
