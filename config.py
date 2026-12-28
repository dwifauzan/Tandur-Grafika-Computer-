"""Configuration for TANDUR."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
WINDOW_TITLE = "TANDUR - Where the Seasons Begin"

# Isometric tile size in *art pixels*. The world is drawn at an integer zoom
# (framebuffer height // WORLD_VIEW_HEIGHT) so pixel art stays crisp.
TILE_WIDTH = 32
TILE_HEIGHT = 16
WORLD_VIEW_HEIGHT = 360

# UI is laid out in a virtual 720px-tall space and scaled to the window.
UI_VIRTUAL_HEIGHT = 720

# Game loop: logic runs at a fixed rate, independent of render FPS.
FIXED_DT = 1.0 / 60.0

PLAYER_WALK_SPEED = 56.0     # art pixels per second
PLAYER_RUN_MULT = 1.7
CAMERA_SMOOTHING = 7.0
INTERACT_RADIUS = 1.9        # in tiles
TOOL_REACH = 2.8             # how far (tiles) the player can reach with a tool
ENERGY_MAX = 200             # stamina; each tool use costs some, sleeping refills
ENERGY_COST = {"hoe": 3, "can": 2, "seed": 1, "rod": 3}
FAINT_ENERGY = 120           # energy you wake up with after collapsing at midnight
TOOL_UPGRADE_COST = {2: 350, 3: 900}   # keping to reach that level at Pak Bara's forge (hoe, can, rod)
TOOL_LEVEL_MAX = max(TOOL_UPGRADE_COST)
HEARTS_MAX = 5               # friendship with a villager; their own present is worth 2 hearts, any other 1
GIFT_REGROW_DAYS = 5         # a present picked up in the wild can be found there again after this many days
BEST_FRIEND_GOLD = 150       # keping a villager gives you once, when the last heart fills
MASTERY_STREAK = 3           # consecutive 3-star harvests that make a crop 'mastered'
DAY_REAL_SECONDS = 240.0     # one in-game day (06:00-24:00) lasts this many real seconds

# Hard caps on decorative objects per category (enforced when a map loads).
# This keeps the map curated instead of cluttered; raise deliberately.
OBJECT_LIMITS = {
    "tree": 110,
    "bush": 20,
    "rock": 16,
    "flower": 70,
    "tuft": 90,
    "reed": 26,
    "water": 14,
    "decor": 80,
    "building": 12,
}

START_MAP = ASSETS / "maps" / "farm.json"
FPS_TITLE = True
