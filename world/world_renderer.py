"""Draws a ChunkWorld: one baked ground mesh per revealed chunk, a rising-in animation for new chunks,
and per-frame depth-sorted sprites (raised terrain, objects, crops, characters).

Height: ground-level tiles are baked. Raised tiles (hills, terraces, the stream on top of a waterfall) are
drawn every frame as depth-sorted blocks, so a character behind a cliff is hidden by it and one standing on
top is drawn over it.
"""
from __future__ import annotations

import math

from config import TILE_HEIGHT, TILE_WIDTH
from engine.batch import MAT_CROP, MAT_EMISSIVE, MAT_FOLIAGE, MAT_SOLID, MAT_GROUND, MAT_WATER
from engine.iso import grid_to_world
from ui.anim import clamp01, ease_out_back, ease_out_cubic
from world.chunks import CHUNK, LEVEL_PX

GRASS_VARIANTS, PATH_VARIANTS, SAND_VARIANTS, FARM_VARIANTS, WATER_FRAMES = 4, 3, 2, 2, 4
RISE_PIXELS = 44            # new ground starts this far below its place and slides up
OBJECT_RISE = 70
TILE_SPAN, TILE_TIME = 0.75, 0.55     # sweep bottom -> top takes TILE_SPAN; each tile then takes TILE_TIME
OBJECT_LAG, OBJECT_TIME = 0.4, 0.5
CHUNK_PAD_X, CHUNK_PAD_TOP, CHUNK_PAD_BOTTOM = 40, 120, 140
FOLIAGE = {"tree", "bush", "flower", "tuft", "reed"}     # lit with subsurface scattering


def _hash(x, y):
    return (x * 73856093) ^ (y * 19349663)


def _occludes_player(depth, player_depth, region, wx, wy, px, py, shear):
    return (depth > player_depth
            and wx - region.ax + min(0, shear) <= px <= wx + region.w - region.ax + max(0, shear)
            and wy - region.ay <= py <= wy + region.h - region.ay)


GROUND_KIND = {"g": "grass", "d": "path", "s": "sand", "w": "water", "f": "farmland", "b": "planks",
               "c": "stone", "p": "paddy"}


class WorldRenderer:
    def __init__(self, gfx, atlas, world, farm=None):
        self.atlas = atlas
        self.world = world
        self.farm = farm
        self.dry = False            # drought: waterfalls stop and the high stream bed cracks
        self.lanterns_lit = False
        self.foam = []              # world points at the foot of running waterfalls (for spray particles)
        self.wind = 1.0             # 1 calm .. 2.6 windy day: scales how far plants lean
        self.night = 0.0            # 0 day .. 1 night: lamp posts switch to their lit sprite

    def _sway(self, amount, x, y, t):
        """Wind as a travelling wave: neighbours lean slightly out of phase, like a gust crossing a field."""
        phase = x * 0.37 + y * 0.23
        return amount * self.wind * (0.7 * math.sin(t * 1.3 + phase) + 0.3 * math.sin(t * 2.9 + phase * 1.7))

    def _object_sprite(self, d, t, x, y):
        if d.frames > 1:
            return f"{d.sprite}_{int(t * d.fps * (self.wind if d.sprite == 'windmill' else 1.0) + (x * 3 + y)) % d.frames}"
        if d.sprite == "lantern_off" and self.lanterns_lit:
            return "lantern_on"
        if d.lit and self.night > 0.25:
            return d.lit
        return d.sprite

    # -- sprites ------------------------------------------------------------------------------
    @staticmethod
    def _tile_sprite(kind, x, y):
        h = _hash(x, y) & 0x7FFFFFFF
        if kind == "grass":
            v = h % 23                               # mostly plain grass, now and then a flowery patch
            return f"tile_grass_{v if v < 6 else v % GRASS_VARIANTS}"
        if kind == "stone":
            return f"tile_stone_{h % 2}"
        if kind == "paddy":
            return f"tile_paddy_{h % 2}"
        if kind == "path":
            return f"tile_path_{h % PATH_VARIANTS}"
        if kind == "sand":
            return f"tile_sand_{h % SAND_VARIANTS}"
        if kind == "farmland":
            return f"tile_farmland_{h % FARM_VARIANTS}"
        if kind == "planks":
            return "tile_planks"
        return None

    # -- baking -------------------------------------------------------------------------------
    def _bake(self, ch, batch):
        """Static ground-level tiles (+ dirt skirt on the two front edges that face unexplored space)."""
        atlas = self.atlas
        batch.clear()
        ch.water = []
        ox, oy = ch.cx * CHUNK, ch.cy * CHUNK
        for depth in range(2 * CHUNK - 1):
            for ly in range(CHUNK):
                lx = depth - ly
                if not 0 <= lx < CHUNK or ch.height[ly][lx]:
                    continue
                x, y = ox + lx, oy + ly
                kind = GROUND_KIND[ch.ground[ly][lx]]
                wx, wy = grid_to_world(x, y, TILE_WIDTH, TILE_HEIGHT)
                if kind == "water":
                    ch.water.append((wx, wy, _hash(x, y) & 3))
                    batch.sprite(atlas["tile_water_0"], wx, wy, flat=True, mat=MAT_WATER)
                    continue
                batch.sprite(atlas[self._tile_sprite(kind, x, y)], wx, wy, flat=True, mat=MAT_GROUND)
        south_open = not self._settled(ch.cx, ch.cy + 1)
        east_open = not self._settled(ch.cx + 1, ch.cy)
        if south_open:
            for lx in range(CHUNK):
                batch.sprite(atlas["cliff_l"], *grid_to_world(ox + lx, oy + CHUNK - 1, TILE_WIDTH, TILE_HEIGHT))
        if east_open:
            for ly in range(CHUNK):
                batch.sprite(atlas["cliff_r"], *grid_to_world(ox + CHUNK - 1, oy + ly, TILE_WIDTH, TILE_HEIGHT))
        if ch.mesh:
            ch.mesh.destroy()
        ch.mesh = batch.freeze()
        ch.dirty = False

    def _settled(self, cx, cy):
        c = self.world.chunks.get((cx, cy))
        return c is not None and c.state == "revealed"

    # -- raised terrain ---------------------------------------------------------------------------
    def _blocks(self, ch):
        """Per raised tile: (x, y, lx, ly, h, kind, drop_l, drop_r, face_l, face_r). Cached per chunk."""
        cached = getattr(ch, "_blocks", None)
        if cached is not None:
            return cached
        out = []
        ox, oy = ch.cx * CHUNK, ch.cy * CHUNK

        def level(lx, ly):
            return ch.height[ly][lx] if 0 <= lx < CHUNK and 0 <= ly < CHUNK else 0

        def ground(lx, ly):
            return ch.ground[ly][lx] if 0 <= lx < CHUNK and 0 <= ly < CHUNK else "g"

        for ly in range(CHUNK):
            for lx in range(CHUNK):
                h = ch.height[ly][lx]
                if not h:
                    continue
                kind = GROUND_KIND[ch.ground[ly][lx]]
                faces = []
                for side, (nx, ny) in (("l", (lx, ly + 1)), ("r", (lx + 1, ly))):
                    drop = max(0, h - level(nx, ny))
                    face = "wall"
                    if drop and kind == "water" and ground(nx, ny) in "wb":
                        face = "fall"
                    elif drop and ch.ramps.get((lx, ly)) == ((0, 1) if side == "l" else (1, 0)):
                        face = "stairs"
                    faces.append((drop, face))
                out.append((ox + lx, oy + ly, lx, ly, h, kind, faces[0][0], faces[1][0], faces[0][1], faces[1][1]))
        ch._blocks = out
        return out

    def _draw_block(self, batch, blk, frame, alpha, rise):
        atlas = self.atlas
        x, y, _lx, _ly, h, kind, drop_l, drop_r, face_l, face_r = blk
        wx, wy = grid_to_world(x, y, TILE_WIDTH, TILE_HEIGHT)
        top = wy - h * LEVEL_PX + rise
        col = (1, 1, 1, alpha)
        for side, drop, face in (("l", drop_l, face_l), ("r", drop_r, face_r)):
            for j in range(drop):
                if face == "fall" and not self.dry:
                    name = f"fall_{side}_{(frame + j) % 4}"
                elif face == "stairs" and j == 0:
                    name = f"stairs_{side}"
                else:
                    name = f"wall_{side}"
                batch.sprite(atlas[name], wx, top + j * LEVEL_PX, color=col, lift=wy + rise - (top + j * LEVEL_PX))
        mat = MAT_GROUND
        if kind == "water":
            name = "tile_dry" if self.dry else f"tile_water_{(frame + (_hash(x, y) & 3)) % WATER_FRAMES}"
            mat = MAT_GROUND if self.dry else MAT_WATER
        else:
            name = self._tile_sprite(kind, x, y)
        lit = 1.0 + 0.05 * h                                 # higher ground catches more sun
        batch.sprite(atlas[name], wx, top, color=(lit, lit, lit * 0.97, alpha), lift=h * LEVEL_PX, flat=True, mat=mat)

    # -- reveal animation ---------------------------------------------------------------------
    @staticmethod
    def _tile_progress(ch, lx, ly):
        delay = (2 * CHUNK - 2 - (lx + ly)) / (2 * CHUNK - 2) * TILE_SPAN      # bottom of the screen first
        return clamp01((ch.t - delay) / TILE_TIME)

    def _draw_revealing(self, ch, batch):
        atlas = self.atlas
        ox, oy = ch.cx * CHUNK, ch.cy * CHUNK
        for depth in range(2 * CHUNK - 1):
            for ly in range(CHUNK):
                lx = depth - ly
                if not 0 <= lx < CHUNK or ch.height[ly][lx]:
                    continue
                p = self._tile_progress(ch, lx, ly)
                if p <= 0:
                    continue
                x, y = ox + lx, oy + ly
                kind = GROUND_KIND[ch.ground[ly][lx]]
                wx, wy = grid_to_world(x, y, TILE_WIDTH, TILE_HEIGHT)
                name = "tile_water_0" if kind == "water" else self._tile_sprite(kind, x, y)
                batch.sprite(atlas[name], wx, wy + (1 - ease_out_cubic(p)) * RISE_PIXELS, color=(1, 1, 1, clamp01(p * 2.2)),
                             flat=True, mat=MAT_WATER if kind == "water" else MAT_GROUND)

    # -- per frame ----------------------------------------------------------------------------
    def draw(self, gfx, camera, t, entities, tint=(1, 1, 1, 1), cursor=None, particles=None, atmosphere=None, player=None):
        """entities: objects with .depth and .draw(batch, atlas).
        cursor: (x, y, 'ok'|'bad'|'info', other tiles the tool also covers) tile highlight, or None."""
        cx, cy = gfx.view_world(camera, tint)
        vw, vh = gfx.world_view_size
        left, right = cx - vw / 2, cx + vw / 2
        top, bottom = cy - vh / 2, cy + vh / 2
        batch, atlas, world = gfx.batch, self.atlas, self.world
        if player:
            player_x, player_y = player.world_position
            player_y -= player.lift + atlas[player.frame_name()].ay / 2

        chunks = []
        for ch in world.chunks.values():
            if not ch.visible:
                continue
            xs = [grid_to_world(ch.cx * CHUNK + a, ch.cy * CHUNK + b, TILE_WIDTH, TILE_HEIGHT)
                  for a, b in ((0, 0), (CHUNK, 0), (0, CHUNK), (CHUNK, CHUNK))]
            if (max(p[0] for p in xs) + CHUNK_PAD_X < left or min(p[0] for p in xs) - CHUNK_PAD_X > right
                    or max(p[1] for p in xs) + CHUNK_PAD_BOTTOM < top or min(p[1] for p in xs) - CHUNK_PAD_TOP > bottom):
                continue
            chunks.append(ch)
        chunks.sort(key=lambda c: (c.cx + c.cy, c.cx))

        frame = int(t * 2.0)
        fall_frame = int(t * 7.0)
        items = []          # (depth, order, kind, payload...)   order: 0 terrain block, 1 object/crop, 2 character
        self.foam = []
        for ch in chunks:
            settled = ch.state == "revealed"
            if settled:
                if ch.dirty or ch.mesh is None:
                    self._bake(ch, batch)
                gfx.draw_mesh(ch.mesh)
                river_dry = self.dry and ch.biome in ("falls", "pond")      # the drought empties rivers and ponds
                for wx, wy, phase in ch.water:
                    if left - 16 < wx < right + 16 and top - 16 < wy < bottom + 16:
                        dry = river_dry and phase != 0
                        name = "tile_dry" if dry else f"tile_water_{(frame + phase) % WATER_FRAMES}"
                        batch.sprite(atlas[name], wx, wy, flat=True, mat=MAT_GROUND if dry else MAT_WATER)
            else:
                self._draw_revealing(ch, batch)
            if ch.raised:
                for blk in self._blocks(ch):
                    alpha, rise = 1.0, 0.0
                    if not settled:
                        p = self._tile_progress(ch, blk[2], blk[3])
                        if p <= 0:
                            continue
                        alpha, rise = clamp01(p * 2.2), (1 - ease_out_cubic(p)) * RISE_PIXELS
                    items.append((blk[0] + blk[1], 0, "b", blk, alpha, rise))
                    if settled and not self.dry and "fall" in (blk[8], blk[9]):
                        wx, wy = grid_to_world(blk[0], blk[1], TILE_WIDTH, TILE_HEIGHT)
                        side = -8 if blk[8] == "fall" else 8
                        drop = blk[6] if blk[8] == "fall" else blk[7]
                        self.foam.append((wx + side, wy + 4 - (blk[4] - drop) * LEVEL_PX))
            for o in ch.objects:
                wx, wy = o.world_position
                wy -= o.lift
                d = o.definition
                name = self._object_sprite(d, t, o.x, o.y)
                if settled:
                    if left - 60 < wx < right + 60 and top < wy < bottom + 130:
                        if d.category == "water":                       # lily pads and boats bob on the surface
                            wy += round(math.sin(t * 1.6 + o.x * 1.3 + o.y) * 0.8)
                        shear = self._sway(d.sway, o.x, o.y, t) if d.sway else 0.0
                        alpha = (0.35 if player and d.blocking and
                                 _occludes_player(o.depth, player.depth, atlas[name], wx, wy, player_x, player_y, shear)
                                 else 1.0)
                        mat = (MAT_FOLIAGE if d.category in FOLIAGE else
                               MAT_EMISSIVE if name in (d.lit, "lantern_on") else
                               0 if d.category == "water" else MAT_SOLID)          # solid: gets snow caps
                        items.append((o.depth, 1, "s", name, wx, wy, alpha, shear, 1.0, o.lift, mat))
                    continue
                ox_, oy_ = o.center
                lx, ly = int(round(ox_)) - ch.cx * CHUNK, int(round(oy_)) - ch.cy * CHUNK
                delay = (2 * CHUNK - 2 - (lx + ly)) / (2 * CHUNK - 2) * TILE_SPAN + OBJECT_LAG
                p = clamp01((ch.t - delay) / OBJECT_TIME)
                if p > 0:
                    items.append((o.depth, 1, "s", name, wx, wy + (1 - ease_out_back(p)) * OBJECT_RISE, clamp01(p * 2.0), 0.0, 1.0,
                                  o.lift, 0))

        if self.farm:
            for (x, y), plot in self.farm.plots.items():
                wx, wy = grid_to_world(x, y, TILE_WIDTH, TILE_HEIGHT)
                if not (left - 32 < wx < right + 32 and top - 36 < wy < bottom + 32):
                    continue
                batch.sprite(atlas["tile_tilled_wet" if plot.watered else "tile_tilled"], wx, wy, flat=True)
                if plot.crop:
                    items.append((x + y, 1, "s", f"crop_{plot.crop}_{plot.stage}", wx, wy, 1.0,
                                  self._sway(0.7, x, y, t) if plot.stage else 0.0,
                                  2.0 if plot.giant and plot.stage >= 2 else 1.0, 0.0, MAT_CROP))

        for e in entities:
            depth = e.depth
            tx, ty = round(e.gx), round(e.gy)
            if world.height_at(tx, ty):
                depth = max(depth, tx + ty)          # never behind the block you are standing on
            items.append((depth, 2, "e", e))
        items.sort(key=lambda it: (it[0], it[1]))
        cursor_block = None
        if cursor:
            ch_lift = world.height_at(cursor[0], cursor[1]) * LEVEL_PX
            wx, wy = grid_to_world(cursor[0], cursor[1], TILE_WIDTH, TILE_HEIGHT)
            if ch_lift:
                cursor_block = (cursor[0] + cursor[1], wx, wy - ch_lift)
            else:
                for tx, ty in [cursor[:2], *cursor[3]]:
                    batch.sprite(atlas[f"cursor_{cursor[2]}"], *grid_to_world(tx, ty, TILE_WIDTH, TILE_HEIGHT), flat=True)
        roof_snow = clamp01((gfx.env.get("snow", 0.0) - 0.2) / 0.3)      # winter: roofs fully white from snow 0.5
        for it in items:
            kind = it[2]
            if kind == "e":
                it[3].draw(batch, atlas)
            elif kind == "s":
                batch.sprite(atlas[it[3]], it[4], it[5], color=(1, 1, 1, it[6]), shear=it[7], scale=it[8], lift=it[9], mat=it[10])
                if roof_snow and f"{it[3]}_snow" in atlas:
                    batch.sprite(atlas[f"{it[3]}_snow"], it[4], it[5], color=(1, 1, 1, it[6] * roof_snow), shear=it[7],
                                 scale=it[8], lift=it[9], mat=MAT_SOLID)
            else:
                self._draw_block(batch, it[3], fall_frame, it[4], it[5])
                if cursor_block and it[0] == cursor_block[0] and (it[3][0], it[3][1]) == (cursor[0], cursor[1]):
                    batch.sprite(atlas[f"cursor_{cursor[2]}"], cursor_block[1], cursor_block[2], lift=ch_lift, flat=True)
        if particles:
            particles.draw(batch)
        if atmosphere:
            atmosphere.draw_world(gfx, camera, tint, (left, right, top, bottom))
