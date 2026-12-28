"""Characters: anything with a body that stands on a tile and animates (player, NPCs)."""
from __future__ import annotations

from config import TILE_HEIGHT, TILE_WIDTH
from engine.iso import grid_to_world

WALK_FPS = 6.0            # four frames hold two footfalls: three steps a second
IDLE_FPS = 1.6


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
        self.pace = 1.0               # how fast the legs go: more than 1 when sprinting
        self.step_frame = None        # walk frame last seen by footstep()
        self.lift = 0.0               # art pixels above ground level (standing on high ground)

    @property
    def world_position(self):
        """World pixel position of the feet."""
        return grid_to_world(self.gx, self.gy, TILE_WIDTH, TILE_HEIGHT)

    @property
    def depth(self) -> float:
        return self.gx + self.gy

    def tick_animation(self, dt):
        self.anim_t += dt * (self.pace if self.moving else 1.0)

    def footstep(self) -> bool:
        """True on the frame a foot touches the ground, so the sound matches the legs."""
        before, self.step_frame = self.step_frame, int(self.anim_t * WALK_FPS) % 4 if self.moving else None
        lands = (0, 2) if self.facing in ("left", "right") else (1, 3)      # see draw_walker in tools/art/characters.py
        return self.step_frame != before and self.step_frame in lands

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
