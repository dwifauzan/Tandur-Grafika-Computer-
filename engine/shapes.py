"""Tiny helpers that turn shapes into colored triangle vertices.

Each vertex is (x, y, r, g, b) in world pixels.
"""


def triangle(a, b, c, color):
    return [(*a, *color), (*b, *color), (*c, *color)]


def quad(p1, p2, p3, p4, color):
    return triangle(p1, p2, p3, color) + triangle(p1, p3, p4, color)


def rect(cx, cy, w, h, color):
    hw, hh = w / 2.0, h / 2.0
    return quad((cx - hw, cy - hh), (cx + hw, cy - hh),
                (cx + hw, cy + hh), (cx - hw, cy + hh), color)


def diamond(cx, cy, w, h, color):
    hw, hh = w / 2.0, h / 2.0
    return quad((cx, cy - hh), (cx + hw, cy), (cx, cy + hh), (cx - hw, cy), color)
