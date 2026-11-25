"""Texture atlas: packs sprite PNGs and baked font glyphs into one GL texture.

One texture for everything means one draw call per pass and no texture switching.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from OpenGL.GL import (
    GL_CLAMP_TO_EDGE, GL_NEAREST, GL_RGBA, GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER,
    GL_TEXTURE_MIN_FILTER, GL_TEXTURE_WRAP_S, GL_TEXTURE_WRAP_T, GL_UNSIGNED_BYTE,
    glBindTexture, glDeleteTextures, glGenTextures, glPixelStorei, glTexImage2D,
    glTexParameteri, GL_UNPACK_ALIGNMENT,
)


@dataclass(frozen=True)
class Region:
    name: str
    x: int
    y: int
    w: int
    h: int
    u0: float
    v0: float
    u1: float
    v1: float
    ax: int = 0   # anchor (e.g. feet) inside the sprite, in pixels
    ay: int = 0


def _placeholder() -> Image.Image:
    """16x16 magenta/black checker shown in place of any sprite that has no PNG."""
    img = Image.new("RGBA", (16, 16), (255, 0, 255, 255))
    for y in range(16):
        for x in range(16):
            if (x // 4 + y // 4) % 2:
                img.putpixel((x, y), (20, 0, 20, 255))
    return img


class AtlasBuilder:
    def __init__(self, pad: int = 1):
        self.pad = pad
        self.images: dict[str, Image.Image] = {}
        self.anchors: dict[str, tuple[int, int]] = {}

    def add(self, name: str, image: Image.Image, anchor=(0, 0)) -> None:
        self.images[name] = image.convert("RGBA")
        self.anchors[name] = (int(anchor[0]), int(anchor[1]))

    def add_directory(self, directory: Path) -> None:
        meta_path = directory / "meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        for path in sorted(directory.glob("*.png")):
            anchor = meta.get(path.stem, {}).get("anchor", (0, 0))
            self.add(path.stem, Image.open(path), anchor)

    def build(self) -> "Atlas":
        self.add("white", Image.new("RGBA", (2, 2), (255, 255, 255, 255)))
        self.add("missing", _placeholder(), (8, 14))
        order = sorted(self.images, key=lambda n: (-self.images[n].height, n))
        for size in (1024, 2048, 4096):
            placed = self._pack(order, size)
            if placed is not None:
                break
        else:
            raise RuntimeError("Atlas does not fit in 4096x4096")

        sheet = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        regions = {}
        for name, (x, y) in placed.items():
            img = self.images[name]
            sheet.paste(img, (x, y))
            ax, ay = self.anchors[name]
            regions[name] = Region(name, x, y, img.width, img.height,
                                   x / size, y / size, (x + img.width) / size, (y + img.height) / size, ax, ay)
        return Atlas(sheet, regions)

    def _pack(self, order, size):
        x = y = row_h = 0
        placed = {}
        for name in order:
            w, h = self.images[name].size
            if x + w + self.pad > size:
                x, y, row_h = 0, y + row_h + self.pad, 0
            if y + h + self.pad > size:
                return None
            placed[name] = (x, y)
            x += w + self.pad
            row_h = max(row_h, h)
        return placed


class Atlas:
    def __init__(self, sheet: Image.Image, regions: dict[str, Region]):
        self.size = sheet.size
        self.regions = regions
        self.texture = glGenTextures(1)
        data = np.asarray(sheet, dtype=np.uint8)
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
        glBindTexture(GL_TEXTURE_2D, self.texture)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, sheet.width, sheet.height, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glBindTexture(GL_TEXTURE_2D, 0)
        self.white = regions["white"]
        self.missing: set[str] = set()

    def __getitem__(self, name: str) -> Region:
        region = self.regions.get(name)
        if region is None:
            # No PNG for this sprite (e.g. running with --sprites none): draw the checker instead of crashing.
            if name not in self.missing:
                self.missing.add(name)
                print(f"[atlas] sprite '{name}' missing -> placeholder")
            region = self.regions["missing"]
        return region

    def __contains__(self, name: str) -> bool:
        return name in self.regions

    def bind(self) -> None:
        glBindTexture(GL_TEXTURE_2D, self.texture)

    def destroy(self) -> None:
        glDeleteTextures([self.texture])
