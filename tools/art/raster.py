"""Pixel-art scanline rules: which pixel rows a filled polygon / ellipse covers.

Cairo does the painting (Canvas fills each span with ctx.rectangle + ctx.fill).
This module only decides the spans, using the classic integer pixel-art rules the
art was designed with (scanline polygon fill and a midpoint ellipse), so that
every sprite comes out pixel-identical to the original artwork.

Each function returns a list of spans (x_start, y, x_end), both ends inclusive.
"""
from __future__ import annotations

import math

import numpy as np

f32 = np.float32


def _round_up(f) -> int:
    return int(math.floor(f + f32(0.5))) if f >= 0 else -int(math.floor(abs(f) + f32(0.5)))


def _round_down(f) -> int:
    return int(math.ceil(f - f32(0.5))) if f >= 0 else -int(math.ceil(abs(f) - f32(0.5)))


def _roundf(f) -> int:
    """C roundf: halves round away from zero."""
    return int(math.floor(abs(f) + 0.5)) * (1 if f >= 0 else -1)


class _Edge:
    __slots__ = ("x0", "y0", "xmin", "xmax", "ymin", "ymax", "dx")

    def __init__(self, x0, y0, x1, y1):
        self.xmin, self.xmax = min(x0, x1), max(x0, x1)
        self.ymin, self.ymax = min(y0, y1), max(y0, y1)
        self.dx = f32(0.0) if y0 == y1 else f32(x1 - x0) / f32(y1 - y0)
        self.x0, self.y0 = x0, y0

    def x_at(self, y):
        return f32(f32(y - self.y0) * self.dx) + f32(self.x0)


def polygon_spans(pts, height: int):
    """Scanline fill of an integer polygon (pixel centres on integer coordinates)."""
    count = len(pts)
    edges: list[_Edge] = []
    i = 0
    for i in range(count - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        if y0 == y1 and i != 0 and y0 == pts[i - 1][1]:      # merge runs of horizontal edges
            last, px = edges[-1], pts[i - 1][0]
            if x1 > x0 > px:
                last.xmax = x1
                continue
            if x1 < x0 < px:
                last.xmin = x1
                continue
        edges.append(_Edge(x0, y0, x1, y1))
    if count and pts[-1] != pts[0]:
        edges.append(_Edge(*pts[-1], *pts[0]))
    if not edges:
        return []

    spans = []
    ymin, ymax = height - 1, 0
    table = []
    for e in edges:
        ymin, ymax = min(ymin, e.ymin), max(ymax, e.ymax)
        if e.ymin == e.ymax:
            spans.append((e.xmin, e.ymin, e.xmax))            # horizontal edge: draw it whole
            continue
        table.append(e)
    ymin, ymax = max(ymin, 0), min(ymax, height)

    for y in range(ymin, ymax + 1):
        xx = []
        for i, cur in enumerate(table):
            if not (cur.ymin <= y <= cur.ymax):
                continue
            xx.append(cur.x_at(y))
            if y == cur.ymax and y < ymax:
                xx.append(xx[-1])                               # keep vertices consistent
            elif (y == cur.ymin or y == cur.ymax) and cur.dx != 0:
                for other in table[:i]:                         # connect discontiguous corners
                    if (y != other.ymin and y != other.ymax) or other.dx == 0:
                        continue
                    if _roundf(xx[-1]) != _roundf(other.x_at(y)):
                        continue
                    off = -1 if y == cur.ymax else 1
                    adj = cur.x_at(y + off)
                    if other.ymin <= y + off <= other.ymax:
                        adj_other = other.x_at(y + off)
                        if xx[-1] > adj + 1 and xx[-1] > adj_other + 1:
                            xx[-1] = f32(_roundf(max(adj, adj_other)) + 1)
                        elif xx[-1] < adj - 1 and xx[-1] < adj_other - 1:
                            xx[-1] = f32(_roundf(min(adj, adj_other)) - 1)
                        break
        xx.sort()
        for k in range(1, len(xx), 2):
            spans.append((_round_up(xx[k - 1]), y, _round_down(xx[k])))
    return spans


class _Quarter:
    """Walks one quarter of an ellipse on a doubled integer grid (midpoint style)."""

    def __init__(self, a: int, b: int):
        self.finished = a < 0 or b < 0
        if not self.finished:
            self.cx, self.cy, self.ex, self.ey = a, b % 2, a % 2, b
            self.a2, self.b2 = a * a, b * b
            self.a2b2 = self.a2 * self.b2

    def _delta(self, x, y):
        return abs(self.a2 * y * y + self.b2 * x * x - self.a2b2)

    def next(self):
        if self.finished:
            return None
        ret = (self.cx, self.cy)
        if (self.cx, self.cy) == (self.ex, self.ey):
            self.finished = True
        else:
            nx, ny = self.cx, self.cy + 2
            nd = self._delta(nx, ny)
            if nx > 1:
                d = self._delta(self.cx - 2, self.cy + 2)
                if nd > d:
                    nx, ny, nd = self.cx - 2, self.cy + 2, d
                d = self._delta(self.cx - 2, self.cy)
                if nd > d:
                    nx, ny = self.cx - 2, self.cy
            self.cx, self.cy = nx, ny
        return ret


def ellipse_spans(x0: int, y0: int, x1: int, y1: int):
    """Rows of a filled ellipse inside the inclusive pixel box (x0, y0)-(x1, y1)."""
    a, b = x1 - x0, y1 - y0
    if a < 0 or b < 0:
        return []
    w = a + b                                   # filled = ring as thick as the whole ellipse
    outer = _Quarter(a, b)
    first = outer.next() if w >= 1 else None
    if first is None:
        return []
    pr, py = first
    inner = _Quarter(a - 2 * (w - 1), b - 2 * (w - 1))
    leftmost = a % 2
    pl = leftmost
    spans = []
    finished = False
    while not finished:
        y, l, r = py, pl, pr
        while True:
            nxt = outer.next()
            if nxt is None or nxt[1] > y:
                break
        if nxt is None:
            finished = True
        else:
            pr, py = nxt
        while True:
            pt = inner.next()
            if pt is None or pt[1] > y:
                break
            l = pt[0]
        pl = leftmost if pt is None else pt[0]
        rows = []
        if (l > 0 or l < r) and y > 0:
            rows.append((2 if l == 0 else l, y, r))
        if y > 0:
            rows.append((-r, y, -l))
        if l > 0 or l < r:
            rows.append((2 if l == 0 else l, -y, r))
        rows.append((-r, -y, -l))
        for X0, Y, X1 in rows:
            spans.append((x0 + (X0 + a) // 2, y0 + (Y + b) // 2, x0 + (X1 + a) // 2))
    return spans
