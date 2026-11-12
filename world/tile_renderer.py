"""Turns a TileMap into drawable vertices (world pixels)."""
from config import TILE_WIDTH, TILE_HEIGHT
from engine.iso import grid_to_world
from engine.shapes import diamond, rect

# Palette chosen for a calm, readable pixel-art garden.
PALETTE = {
    "grass_a": (0.28, 0.53, 0.31),
    "grass_b": (0.32, 0.59, 0.34),
    "grass_c": (0.25, 0.48, 0.28),
    "soil":    (0.48, 0.31, 0.19),
    "soil_hi": (0.58, 0.39, 0.23),
    "stone":   (0.55, 0.57, 0.49),
    "fleck":   (0.42, 0.68, 0.39),
}


def _tile_color(kind, x, y):
    if kind == "soil":
        return PALETTE["soil"] if (x + y) % 2 else PALETTE["soil_hi"]
    if kind == "stone":
        return PALETTE["stone"]
    if (x * 7 + y * 3) % 11 == 0:
        return PALETTE["grass_c"]
    return PALETTE["grass_a"] if (x + y) % 2 == 0 else PALETTE["grass_b"]


def build_ground_vertices(tilemap):
    vertices = []
    # Increasing x+y gives back-to-front painter order.
    for depth in range(tilemap.width + tilemap.height - 1):
        for y in range(tilemap.height):
            x = depth - y
            if not tilemap.in_bounds(x, y):
                continue

            kind = tilemap.kind_at(x, y)
            cx, cy = grid_to_world(x, y, TILE_WIDTH, TILE_HEIGHT)
            vertices += diamond(cx, cy, TILE_WIDTH, TILE_HEIGHT, _tile_color(kind, x, y))

            # Sparse flecks keep the pixel-art feel.
            if kind == "grass" and (x * 5 + y * 9) % 7 == 0:
                fx = cx + ((x * 13 + y * 3) % 17) - 8
                fy = cy + ((x * 7 + y * 11) % 7) - 3
                vertices += rect(fx, fy, 3, 3, PALETTE["fleck"])
    return vertices
