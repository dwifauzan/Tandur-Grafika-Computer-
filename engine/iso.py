"""Isometric projection helpers.

Grid space : (gx, gy), tile centers at integer coordinates.
World space: art pixels, y grows downward. The camera and renderer work here.
"""


def grid_to_world(gx, gy, tile_w, tile_h):
    return (gx - gy) * tile_w / 2.0, (gx + gy) * tile_h / 2.0


def world_to_grid(wx, wy, tile_w, tile_h):
    """Inverse of grid_to_world. The projection is linear, so it also converts deltas."""
    return wx / tile_w + wy / tile_h, wy / tile_h - wx / tile_w
