from config import PLAYER_RUN_MULT, PLAYER_WALK_SPEED, TILE_HEIGHT, TILE_WIDTH
from engine.iso import world_to_grid
from entities.character import Character
from ui.anim import ease_out_back

RADIUS = 0.22          # collision half-size in tiles
ACTION_TIME = 0.36     # seconds a tool swing takes (the player cannot walk meanwhile)
SHOW_TIME = 1.8        # seconds a fresh catch is held up for you to admire

# Where the tool is held relative to the feet, per facing (art px), plus mirroring.
_HAND = {"right": (8, -13, False), "left": (-8, -13, True), "down": (5, -9, False), "up": (-5, -15, True)}


class Player(Character):
    def __init__(self, gx, gy):
        super().__init__("player", gx, gy)
        self.action_t = 0.0
        self.action_icon = None
        self.sitting = False
        self.show_t = 0.0
        self.show_item = None

    def frame_name(self) -> str:
        return "player_sit" if self.sitting else "player_show" if self.show_t > 0 else super().frame_name()

    @property
    def acting(self) -> bool:
        return self.action_t > 0.0 or self.show_t > 0.0

    def show_off(self, sprite):
        """Turn to the camera and lift `sprite` overhead."""
        self.show_t, self.show_item = SHOW_TIME, sprite
        self.action_icon = None
        self.facing = "down"
        self.moving = False

    def start_action(self, icon=None):
        """Begin a tool swing. icon is a sprite name like 'icon_hoe' (None = bare hands)."""
        self.action_t = ACTION_TIME
        self.action_icon = icon
        self.moving = False

    def _can_stand(self, gx, gy, tilemap) -> bool:
        here, there = (round(self.gx), round(self.gy)), (round(gx), round(gy))
        if not tilemap.passable(here, there):                 # cliffs: up or down only by stairs
            return False
        for ox in (-RADIUS, RADIUS):
            for oy in (-RADIUS, RADIUS):
                if not tilemap.is_walkable(gx + ox, gy + oy):
                    return False
                if not tilemap.passable(there, (round(gx + ox), round(gy + oy))):
                    return False
        return True

    def update(self, dt, inp, tilemap, frozen=False):
        """inp is the Input service. Screen directions: right/down positive."""
        self.tick_animation(dt)
        self.action_t = max(0.0, self.action_t - dt)
        self.show_t = max(0.0, self.show_t - dt)
        self.moving = False
        if frozen or self.acting:
            return
        move_x = int(inp.held("right")) - int(inp.held("left"))
        move_y = int(inp.held("down")) - int(inp.held("up"))
        if move_x == 0 and move_y == 0:
            return

        # Normalize so diagonals are not faster, then convert pixels -> grid.
        length = (move_x * move_x + move_y * move_y) ** 0.5
        self.pace = PLAYER_RUN_MULT if inp.held("run") else 1.0
        speed = PLAYER_WALK_SPEED * self.pace
        dx = move_x / length * speed * dt
        dy = move_y / length * speed * dt
        dgx, dgy = world_to_grid(dx, dy, TILE_WIDTH, TILE_HEIGHT)

        # Move per axis so the player slides along blocked tiles.
        if self._can_stand(self.gx + dgx, self.gy, tilemap):
            self.gx += dgx
            self.moving = True
        if self._can_stand(self.gx, self.gy + dgy, tilemap):
            self.gy += dgy
            self.moving = True

        if move_x != 0:
            self.facing = "right" if move_x > 0 else "left"
        else:
            self.facing = "down" if move_y > 0 else "up"

    def front_world_point(self):
        """World pixel one step in front of the feet (used for keyboard tool targeting)."""
        wx, wy = self.world_position
        dx, dy = {"right": (22, 0), "left": (-22, 0), "down": (0, 14), "up": (0, -14)}[self.facing]
        return wx + dx, wy + dy

    def draw(self, batch, atlas):
        wx, wy = self.world_position
        wy -= self.lift
        region = atlas[self.frame_name()]
        flip = self.facing == "left"
        behind = self.acting and self.action_icon and self.facing == "up"
        if behind:
            self._draw_tool(batch, atlas, wx, wy)
        batch.sprite(region, round(wx), round(wy), flip_x=flip)
        if self.acting and self.action_icon and not behind:
            self._draw_tool(batch, atlas, wx, wy)
        if self.show_t > 0:
            pop = ease_out_back((SHOW_TIME - self.show_t) / 0.35)
            batch.sprite(atlas[self.show_item], round(wx), round(wy - 26 - 10 * pop), scale=1.5 * pop)

    def _draw_tool(self, batch, atlas, wx, wy):
        hx, hy, flip = _HAND[self.facing]
        p = 1.0 - self.action_t / ACTION_TIME            # 0 -> 1 across the swing
        swing = -6 + 12 * p if p < 0.6 else 4             # raise, then strike down
        batch.quad(atlas[self.action_icon], round(wx + hx - 8), round(wy + hy + swing - 8), flip_x=flip)
