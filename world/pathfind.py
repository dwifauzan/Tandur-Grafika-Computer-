"""Breadth-first path search on the tile grid, for villagers walking to where their day takes them."""
from __future__ import annotations

from collections import deque

from world.tilemap import NOT_WALKABLE_GROUND


def free(world, x, y) -> bool:
    """Walkable ground with nothing built on it (people standing there do not count)."""
    kind = world.kind_at(x, y)
    return kind is not None and kind not in NOT_WALKABLE_GROUND and (x, y) not in world.blockers


def find_path(world, start, goal, margin=14, max_nodes=6000):
    """Tiles from start (exclusive) to goal (inclusive), 4-connected, or None if there is no way."""
    start, goal = (int(start[0]), int(start[1])), (int(goal[0]), int(goal[1]))
    if start == goal:
        return []
    if not free(world, *goal):
        return None
    x0, x1 = min(start[0], goal[0]) - margin, max(start[0], goal[0]) + margin
    y0, y1 = min(start[1], goal[1]) - margin, max(start[1], goal[1]) + margin
    came = {start: None}
    todo = deque([start])
    while todo and len(came) < max_nodes:
        cur = todo.popleft()
        if cur == goal:
            path = []
            while cur != start:
                path.append(cur)
                cur = came[cur]
            return path[::-1]
        cx, cy = cur
        for nxt in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if nxt in came or not (x0 <= nxt[0] <= x1 and y0 <= nxt[1] <= y1):
                continue
            if free(world, *nxt) and world.passable(cur, nxt):
                came[nxt] = cur
                todo.append(nxt)
    return None
