"""The single visual theme for every screen: warm farmhouse wood for the HUD, parchment for
dialogue and notes, golden accents, one pixel font in four sizes.

UI code should draw panels and text through this module instead of inventing colours.
"""
from __future__ import annotations

from ui.nine import SCALE, nine

# --- type scale (the font atlas is baked at exactly these sizes) -----------------
SMALL, UI, BODY, TITLE = 16, 24, 32, 56

# --- palette (r, g, b) 0..1 ----------------------------------------------------------
OUTLINE = (0.11, 0.06, 0.03)       # darkest wood: text outlines, borders
WOOD = (0.29, 0.18, 0.11)
WOOD_HI = (0.43, 0.28, 0.17)
GOLD = (0.98, 0.78, 0.33)          # accent
CREAM = (1.00, 0.95, 0.82)         # primary text on wood
DIM = (0.80, 0.70, 0.54)           # secondary text on wood
INK = (0.24, 0.14, 0.08)           # text on parchment
INK_DIM = (0.45, 0.32, 0.20)
LEAF = (0.52, 0.80, 0.38)
BERRY = (0.90, 0.38, 0.32)
SKY = (0.55, 0.78, 0.92)


def rgba(color, a=1.0):
    return (color[0], color[1], color[2], a)


def panel(batch, x, y, w, h, alpha=1.0, kind="wood", shadow=True, tint=None, **_ignored):
    """Textured panel ('wood' or 'paper'). Returns the real size drawn (multiple of the art scale)."""
    color = (*(tint or (1, 1, 1)), alpha)
    sprite = {"wood": "ui_wood", "paper": "ui_paper"}[kind]
    if shadow:
        nine(batch, sprite, x + 3, y + 7, w, h, (0, 0, 0, 0.28 * alpha))
    return nine(batch, sprite, x, y, w, h, color)


def slot(batch, x, y, size, selected=False, alpha=1.0):
    nine(batch, "ui_slot_sel" if selected else "ui_slot", x, y, size, size, (1, 1, 1, alpha))


def button(batch, x, y, w, h, state="normal", alpha=1.0):
    name = {"normal": "ui_btn", "hover": "ui_btn_hover", "down": "ui_btn_down"}[state]
    nine(batch, name, x, y, w, h, (1, 1, 1, alpha))


def frame(batch, x, y, w, h, color=GOLD, alpha=1.0, t=3):
    """Hollow rectangle drawn just outside (x, y, w, h): the 'selected' highlight."""
    c = rgba(color, alpha)
    batch.rect(x - t, y - t, w + 2 * t, t, c)
    batch.rect(x - t, y + h, w + 2 * t, t, c)
    batch.rect(x - t, y, t, h, c)
    batch.rect(x + w, y, t, h, c)


def text(font, batch, s, x, y, size=UI, color=CREAM, alpha=1.0, outline=True):
    """Text with a dark outline + drop shadow (reads as 'printed' on any background)."""
    if outline:
        o = 2 if size >= UI else 1
        dark = rgba(OUTLINE, alpha)
        for dx, dy in ((-o, 0), (o, 0), (0, -o), (0, o), (o, o)):
            font.draw(batch, s, x + dx, y + dy, size, dark)
    font.draw(batch, s, x, y, size, rgba(color, alpha))


def text_centered(font, batch, s, cx, y, size=UI, color=CREAM, alpha=1.0, outline=True):
    text(font, batch, s, cx - font.measure(s, size) / 2, y, size, color, alpha, outline)


def ink(font, batch, s, x, y, size=BODY, color=INK, alpha=1.0):
    """Plain dark text for parchment (no outline)."""
    font.draw(batch, s, x, y, size, rgba(color, alpha))


__all__ = ["SCALE"]
