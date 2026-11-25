"""TANDUR - generator aset dengan PyCairo (versi essentials).

    python tools/cairo_assets.py          # tulis PNG ke assets/sprites_cairo/
    python main.py --sprites none         # game TANPA assets (semua sprite = kotak magenta)
    python main.py --sprites cairo        # game dengan assets hasil file ini

Ide besarnya: Cairo adalah library grafis VEKTOR 2D. Kita tidak menaruh piksel satu per satu,
tapi mendeskripsikan BENTUK lalu menyuruh Cairo mewarnainya:

    1. SURFACE  = kanvas tempat menggambar (di sini: gambar RGBA di memori -> disimpan ke PNG)
    2. CONTEXT  = "pena" (ctx). Semua perintah gambar lewat ctx.
    3. PATH     = bentuk: move_to / line_to / curve_to / arc / rectangle / close_path
    4. SOURCE   = cat: set_source_rgb(a) untuk warna polos, atau Gradient (Linear / Radial)
    5. FILL / STROKE = isi bentuk dengan cat / gambar garis tepinya
    6. TRANSFORM = translate / scale / rotate / Matrix -> geser, perbesar, putar, miringkan bentuk
    7. SAVE / RESTORE = simpan & kembalikan keadaan pena (warna, transform) sebelum/sesudah gambar

Game hanya butuh nama file PNG + titik anchor (titik "kaki" sprite) di meta.json.
Sprite yang tidak dibuat di sini otomatis tampil sebagai kotak placeholder di game.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import cairo

OUT = Path(__file__).resolve().parent.parent / "assets" / "sprites_cairo"
META: dict[str, dict] = {}


# ============================================================================
# 1. DASAR: kanvas, warna, simpan
# ============================================================================

def canvas(w: int, h: int):
    """Buat SURFACE (kanvas RGBA transparan) dan CONTEXT (pena) untuknya."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surface)
    # Game ini pixel art: matikan anti-aliasing supaya tepi bentuk tajam, tidak buram.
    ctx.set_antialias(cairo.ANTIALIAS_NONE)
    return surface, ctx


def save(name: str, surface: cairo.ImageSurface, anchor=(0, 0)) -> None:
    """Simpan kanvas ke PNG dan catat anchor-nya untuk meta.json."""
    surface.write_to_png(str(OUT / f"{name}.png"))
    META[name] = {"anchor": list(anchor)}


def hex_rgb(code: str):
    """'#5d9c45' -> (0.36, 0.61, 0.27). Cairo memakai warna 0..1, bukan 0..255."""
    code = code.lstrip("#")
    return tuple(int(code[i:i + 2], 16) / 255 for i in (0, 2, 4))


def color(ctx, code: str, alpha: float = 1.0) -> None:
    """SOURCE warna polos."""
    ctx.set_source_rgba(*hex_rgb(code), alpha)


def ellipse(ctx, cx, cy, rx, ry) -> None:
    """Cairo hanya punya arc() (lingkaran). Elips = lingkaran yang di-SCALE."""
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()            # restore transform SEBELUM fill, supaya bentuknya tetap gepeng


def polygon(ctx, points) -> None:
    """PATH dari daftar titik: move_to titik pertama, line_to sisanya, lalu tutup."""
    ctx.move_to(*points[0])
    for p in points[1:]:
        ctx.line_to(*p)
    ctx.close_path()


# ============================================================================
# 2. TILE TANAH: belah ketupat isometrik 32x16
# ============================================================================

TW, TH = 32, 16
DIAMOND = [(-0.5, TH / 2), (TW / 2, -0.5), (TW + 0.5, TH / 2), (TW / 2, TH + 0.5)]


def tile(name: str, top: str, bottom: str, dots: list[str], seed: int, n_dots: int = 14) -> None:
    surface, ctx = canvas(TW, TH)
    polygon(ctx, DIAMOND)
    ctx.clip()                                   # semua gambar berikutnya hanya muncul di dalam belah ketupat

    # LinearGradient: warna berubah halus dari atas (terang) ke bawah (gelap).
    grad = cairo.LinearGradient(0, 0, 0, TH)
    grad.add_color_stop_rgb(0, *hex_rgb(top))
    grad.add_color_stop_rgb(1, *hex_rgb(bottom))
    ctx.set_source(grad)
    ctx.paint()                                  # paint = isi seluruh area yang di-clip

    # Bintik-bintik kecil (rumput / kerikil) supaya tile tidak polos.
    rng = random.Random(f"{name}{seed}")         # seed tetap -> hasil selalu sama tiap generate
    for _ in range(n_dots):
        color(ctx, rng.choice(dots))
        ctx.rectangle(rng.randrange(TW), rng.randrange(TH), 1, rng.choice((1, 2)))
        ctx.fill()
    save(name, surface, (16, 8))


def tiles() -> None:
    for v in range(6):
        tile(f"tile_grass_{v}", "#6fae52", "#558f3e", ["#86c465", "#3f7a33", "#477f36"], v)
    for v in range(3):
        tile(f"tile_path_{v}", "#d0b27f", "#b0915f", ["#e2d3b4", "#8d7149"], v, 8)
    for v in range(2):
        tile(f"tile_sand_{v}", "#eee0ad", "#d6c48a", ["#f8efc9", "#c9b67a"], v, 8)
        tile(f"tile_stone_{v}", "#a7a9a0", "#85877f", ["#c3c5bb", "#6d6f68"], v, 10)
        tile(f"tile_farmland_{v}", "#9c7650", "#7f5c3b", ["#6c4b2f", "#b48d64"], v, 10)
        tile(f"tile_paddy_{v}", "#6d9e7c", "#4f7f63", ["#8fc29b", "#3d6a52"], v, 10)
    tile("tile_tilled", "#7c5634", "#5e3f25", ["#4b311c", "#94704a"], 0, 16)
    tile("tile_tilled_wet", "#5a3c24", "#3f2917", ["#2f1e10", "#6f5038"], 0, 16)
    tile("tile_dry", "#c9a76b", "#a8864e", ["#8f6f3e", "#ddc08a"], 0, 10)
    tile("tile_planks", "#b07d4a", "#8a5c33", ["#6e4626"], 0, 10)

    # Air beranimasi: 4 frame, kilau putih bergeser sedikit tiap frame.
    for f in range(4):
        surface, ctx = canvas(TW, TH)
        polygon(ctx, DIAMOND)
        ctx.clip()
        grad = cairo.LinearGradient(0, 0, TW, TH)
        grad.add_color_stop_rgb(0, *hex_rgb("#5fb2d9"))
        grad.add_color_stop_rgb(1, *hex_rgb("#3a83b8"))
        ctx.set_source(grad)
        ctx.paint()
        color(ctx, "#d8f1ff", 0.8)
        for x, y in ((8, 6), (18, 10), (22, 4)):
            ctx.rectangle((x + f * 2) % TW, y, 3, 1)
            ctx.fill()
        save(f"tile_water_{f}", surface, (16, 8))

    # Tebing pulau: sisi kiri & kanan di bawah belah ketupat (anchor sama dengan tile).
    for side, pts, top, bot in (
        ("l", [(0, 8), (16, 16), (16, 28), (0, 20)], "#8a6a46", "#5b4430"),
        ("r", [(16, 16), (32, 8), (32, 20), (16, 28)], "#755a3b", "#4a3826"),
    ):
        surface, ctx = canvas(32, 28)
        polygon(ctx, pts)
        grad = cairo.LinearGradient(0, 8, 0, 28)
        grad.add_color_stop_rgb(0, *hex_rgb(top))
        grad.add_color_stop_rgb(1, *hex_rgb(bot))
        ctx.set_source(grad)
        ctx.fill()
        save(f"cliff_{side}", surface, (16, 8))


# ============================================================================
# 3. KARAKTER: 3 arah x (2 frame diam + 4 frame jalan), pemain & NPC
# ============================================================================

# Palet warna tiap karakter: (kulit, rambut, baju, celana, topi atau None).
# Bentuknya sama semua, cukup ganti warna -> jadi karakter berbeda.
PEOPLE = {
    "player":   ("#f0c193", "#3b2a1e", "#3f7fbf", "#5b4636", "#e8c35e"),
    "wira":     ("#d9a77a", "#d8d8d8", "#7a8f4a", "#4a3a2c", "#e8c35e"),
    "sari":     ("#f0c193", "#2a1a12", "#d0607a", "#4a3a5c", None),
    "sekar":    ("#f0c193", "#5a3a22", "#e8a33a", "#6a4a32", None),
    "bayu":     ("#c98e62", "#1e1410", "#4f9a3a", "#3a3a4a", None),
    "darto":    ("#d9a77a", "#3b2a1e", "#8a5a33", "#3a2a1e", "#b58a4a"),
    "joko":     ("#c98e62", "#1e1410", "#e0402e", "#2f3f5f", None),
    "lastri":   ("#f0c193", "#6a3a22", "#7a5ab0", "#4a3a2c", None),
    "mira":     ("#f5cfa5", "#c07a3a", "#5bb0c0", "#3a4a5a", None),
    "rentenir": ("#e0b088", "#111111", "#2a2a2a", "#1a1a1a", None),
}


def person(direction: str, walking: bool, frame: int, palette):
    """Satu frame karakter 17x32. Anchor (8, 30) = titik kaki."""
    SKIN, HAIR, SHIRT, PANTS, HAT = palette
    surface, ctx = canvas(17, 32)
    cx = 8.5

    # Ayunan kaki saat jalan: sin() memberi gerak bolak-balik yang mulus.
    swing = round(math.sin(frame * math.pi / 2) * 2) if walking else 0
    bob = 1 if (not walking and frame == 1) or (walking and frame % 2 == 1) else 0   # badan naik-turun

    color(ctx, "#000000", 0.25)                           # bayangan
    ellipse(ctx, cx, 30, 6, 2)
    ctx.fill()

    ctx.translate(0, bob)                                 # semua gambar di bawah ini ikut turun 'bob' piksel

    color(ctx, PANTS)                                     # kaki
    if direction == "side":
        ctx.rectangle(6 + swing, 22, 3, 7)
        ctx.rectangle(8 - swing, 22, 3, 7)
    else:
        ctx.rectangle(5, 22 - max(swing, 0), 3, 7)
        ctx.rectangle(9, 22 - max(-swing, 0), 3, 7)
    ctx.fill()

    color(ctx, SHIRT)                                     # badan
    ctx.rectangle(4, 14, 9, 9)
    ctx.fill()
    color(ctx, SKIN)                                      # tangan
    if direction == "side":
        ctx.rectangle(7 - swing, 16, 3, 6)
    else:
        ctx.rectangle(2, 15, 2, 6)
        ctx.rectangle(13, 15, 2, 6)
    ctx.fill()

    color(ctx, SKIN)                                      # kepala = lingkaran
    ctx.arc(cx, 9, 5, 0, 2 * math.pi)
    ctx.fill()
    color(ctx, HAIR)                                      # rambut
    if direction == "up":
        ctx.arc(cx, 9, 5, 0, 2 * math.pi)                 # dari belakang: rambut menutup semua
    else:
        ctx.arc(cx, 9, 5, math.pi, 2 * math.pi)           # setengah lingkaran atas
    ctx.fill()

    color(ctx, "#1a1a1a")                                 # mata
    if direction == "down":
        ctx.rectangle(6, 10, 1, 2)
        ctx.rectangle(10, 10, 1, 2)
    elif direction == "side":
        ctx.rectangle(11, 10, 1, 2)                       # menghadap kanan (game membalik untuk kiri)
    ctx.fill()

    if HAT:                                               # topi caping: elips + kerucut
        color(ctx, HAT)
        ellipse(ctx, cx, 5, 7.5, 2)
        ctx.fill()
        polygon(ctx, [(cx - 4, 5), (cx, 0), (cx + 4, 5)])
        ctx.fill()
    return surface


def characters() -> None:
    for who, palette in PEOPLE.items():
        for d in ("down", "side", "up"):
            for f in range(2):
                save(f"{who}_{d}_idle_{f}", person(d, False, f, palette), (8, 30))
            for f in range(4):
                save(f"{who}_{d}_walk_{f}", person(d, True, f, palette), (8, 30))


# ============================================================================
# 4. OBJEK DUNIA: pohon & rumah
# ============================================================================

def tree_oak() -> None:
    surface, ctx = canvas(46, 62)
    color(ctx, "#000000", 0.25)
    ellipse(ctx, 23, 56, 14, 4)
    ctx.fill()

    color(ctx, "#6b4528")                                 # batang
    ctx.rectangle(20, 34, 6, 22)
    ctx.fill()

    # Daun: beberapa lingkaran dengan RadialGradient (terang di tengah-atas, gelap di tepi) = kesan 3D.
    for x, y, r in ((14, 26, 11), (32, 26, 11), (23, 16, 14), (23, 30, 12)):
        grad = cairo.RadialGradient(x - r / 3, y - r / 3, 1, x, y, r)
        grad.add_color_stop_rgb(0, *hex_rgb("#8fcf5f"))
        grad.add_color_stop_rgb(1, *hex_rgb("#3d7a33"))
        ctx.set_source(grad)
        ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.fill()
    save("tree_oak", surface, (23, 56))


def house() -> None:
    """Rumah isometrik: dinding = persegi panjang biasa yang DIMIRINGKAN dengan cairo.Matrix."""
    surface, ctx = canvas(86, 87)
    ax, ay = 43, 64                                       # anchor = titik tengah lantai

    color(ctx, "#000000", 0.25)
    ellipse(ctx, ax, ay + 2, 36, 17)
    ctx.fill()

    W, H = 30, 26                                         # lebar sisi & tinggi dinding
    walls = (
        # Matrix(xx, yx, xy, yy, x0, y0): sumbu-x lokal miring 0.5 ke bawah (kiri) / ke atas (kanan)
        (cairo.Matrix(1, 0.5, 0, 1, ax - W, ay - H), "#e9d3a8", "window"),   # dinding kiri
        (cairo.Matrix(1, -0.5, 0, 1, ax, ay + 15 - H), "#cdb284", "door"),   # dinding kanan (lebih gelap)
    )
    for matrix, wall_color, detail in walls:
        ctx.save()
        ctx.transform(matrix)                             # mulai sekarang (u, v) lokal -> layar isometrik
        color(ctx, wall_color)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()
        if detail == "window":
            color(ctx, "#6b4528")
            ctx.rectangle(8, 7, 12, 10)
            ctx.fill()
            color(ctx, "#9fd3ef")
            ctx.rectangle(9, 8, 10, 8)
            ctx.fill()
        else:
            color(ctx, "#7a4a2a")
            ctx.rectangle(10, 9, 9, 17)
            ctx.fill()
            color(ctx, "#e8c35e")
            ctx.rectangle(16, 17, 1, 2)
            ctx.fill()
        ctx.restore()

    # Atap limas: 2 segitiga dengan warna beda supaya terlihat ada cahaya dari kiri.
    left, front, right, apex = (ax - W - 4, ay - H), (ax, ay - H + 17), (ax + W + 4, ay - H), (ax, 8)
    color(ctx, "#c4553b")
    polygon(ctx, [left, front, apex])
    ctx.fill()
    color(ctx, "#9c3f2c")
    polygon(ctx, [front, right, apex])
    ctx.fill()
    color(ctx, "#5e2318")                                 # STROKE: garis tepi atap
    ctx.set_line_width(1)
    polygon(ctx, [left, front, right, apex])
    ctx.stroke()
    save("house", surface, (ax, ay))


# ============================================================================
# 5. TANAMAN: 3 jenis x 4 tahap tumbuh
# ============================================================================

CROPS = {"carrot": "#f08a24", "tomato": "#e0402e", "turnip": "#efe6f0"}


def leaf(ctx, x0, y0, x1, y1, bend) -> None:
    """Daun = dua kurva Bezier (curve_to) dari pangkal ke ujung dan kembali."""
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    ctx.move_to(x0, y0)
    ctx.curve_to(mx - bend, my, mx - bend, my, x1, y1)
    ctx.curve_to(mx + bend, my, mx + bend, my, x0, y0)
    ctx.close_path()


def crops() -> None:
    for name, fruit in CROPS.items():
        for stage in range(4):
            surface, ctx = canvas(16, 22)
            bx, by = 8, 19                                # pangkal batang = anchor
            color(ctx, "#5e3f25")                         # gundukan tanah
            ellipse(ctx, bx, by, 5, 2)
            ctx.fill()

            height = (3, 7, 11, 13)[stage]
            color(ctx, "#4f9a3a")
            for dx in ((0,), (-3, 3), (-4, 0, 4), (-4, 0, 4))[stage]:
                leaf(ctx, bx, by, bx + dx, by - height, 1.5 + stage * 0.5)
                ctx.fill()

            if stage == 3:                                # siap panen: buahnya muncul
                color(ctx, fruit)
                if name == "tomato":
                    for x, y in ((5, 9), (11, 11), (8, 5)):
                        ctx.arc(x, y, 2.5, 0, 2 * math.pi)
                        ctx.fill()
                else:
                    ctx.arc(bx, by - 2, 3.5, 0, 2 * math.pi)
                    ctx.fill()
            save(f"crop_{name}_{stage}", surface, (bx, by))


# ============================================================================
# 6. IKON UI 16x16
# ============================================================================

def icons() -> None:
    def icon(name, draw):
        surface, ctx = canvas(16, 16)
        draw(ctx)
        save(name, surface)

    def coin(ctx):
        grad = cairo.RadialGradient(6, 5, 1, 8, 8, 7)
        grad.add_color_stop_rgb(0, *hex_rgb("#fff3a0"))
        grad.add_color_stop_rgb(1, *hex_rgb("#d39a1d"))
        ctx.set_source(grad)
        ctx.arc(8, 8, 7, 0, 2 * math.pi)
        ctx.fill_preserve()                               # fill tapi PATH-nya disimpan untuk stroke
        color(ctx, "#8a5a0c")
        ctx.set_line_width(1)
        ctx.stroke()

    def energy(ctx):                                      # petir
        color(ctx, "#ffd23a")
        polygon(ctx, [(9, 1), (3, 9), (8, 9), (6, 15), (13, 6), (8, 6)])
        ctx.fill()

    def hoe(ctx):                                         # cangkul: gagang = garis tebal
        color(ctx, "#8a5a33")
        ctx.set_line_width(2)
        ctx.move_to(3, 14)
        ctx.line_to(12, 4)
        ctx.stroke()
        color(ctx, "#a9b0b5")
        polygon(ctx, [(9, 2), (15, 4), (13, 8)])
        ctx.fill()

    def can(ctx):                                         # gembor
        color(ctx, "#4c8fc2")
        ctx.rectangle(3, 6, 8, 8)
        ctx.fill()
        ctx.set_line_width(2)
        ctx.move_to(11, 9)
        ctx.line_to(15, 5)
        ctx.stroke()
        ctx.arc(7, 6, 3, math.pi, 2 * math.pi)            # pegangan
        ctx.stroke()

    icon("icon_coin", coin)
    icon("icon_energy", energy)
    icon("icon_hoe", hoe)
    icon("icon_can", can)

    for name, fruit in CROPS.items():
        def produce(ctx, fruit=fruit):
            color(ctx, "#4f9a3a")
            leaf(ctx, 8, 6, 8, 1, 2)
            ctx.fill()
            color(ctx, fruit)
            ctx.arc(8, 10, 5, 0, 2 * math.pi)
            ctx.fill()

        def seed_bag(ctx, fruit=fruit):
            color(ctx, "#d9b98a")                         # kantong
            polygon(ctx, [(4, 4), (12, 4), (14, 15), (2, 15)])
            ctx.fill()
            color(ctx, fruit)                             # label warna tanaman
            ctx.arc(8, 10, 3, 0, 2 * math.pi)
            ctx.fill()

        icon(f"icon_{name}", produce)
        icon(f"icon_{name}_seed", seed_bag)

    # Kursor panah: fill putih + stroke hitam pada PATH yang sama.
    surface, ctx = canvas(12, 14)
    polygon(ctx, [(1, 1), (1, 12), (4, 9), (7, 13), (9, 12), (6, 8), (10, 8)])
    color(ctx, "#ffffff")
    ctx.fill_preserve()
    color(ctx, "#000000")
    ctx.set_line_width(1)
    ctx.stroke()
    save("ui_cursor", surface)


def rounded_rect(ctx, x, y, w, h, r) -> None:
    """Persegi sudut bulat: 4 garis lurus disambung 4 seperempat lingkaran (arc)."""
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def panels() -> None:
    """Panel UI kecil. Game memperbesarnya dengan teknik 9-slice (sudut tetap, tengah melar)."""
    def panel(name, size, border, fill, edge, light):
        surface, ctx = canvas(size, size)
        rounded_rect(ctx, 0.5, 0.5, size - 1, size - 1, 3)
        color(ctx, fill)
        ctx.fill_preserve()
        color(ctx, edge)
        ctx.set_line_width(2)
        ctx.stroke()
        color(ctx, light)                                 # garis terang di dalam = kesan timbul
        ctx.set_line_width(1)
        rounded_rect(ctx, border - 2.5, border - 2.5, size - 2 * border + 5, size - 2 * border + 5, 1)
        ctx.stroke()
        save(name, surface)

    panel("ui_wood", 20, 6, "#8a5a33", "#4a2e18", "#a8754a")
    panel("ui_paper", 20, 6, "#f3e3bf", "#8a6a44", "#fff5dc")
    panel("ui_btn", 20, 6, "#a8754a", "#4a2e18", "#c8945f")
    panel("ui_btn_hover", 20, 6, "#c08a55", "#4a2e18", "#e6b77d")
    panel("ui_btn_down", 20, 6, "#7a4e2c", "#3a2312", "#8a5a33")
    panel("ui_slot", 14, 3, "#5e3c22", "#3a2312", "#7a5232")
    panel("ui_slot_sel", 14, 3, "#7a5232", "#ffd23a", "#ffe98a")
    panel("ui_barframe", 12, 4, "#2a1a10", "#4a2e18", "#6b4528")


def decor() -> None:
    """Dekorasi kecil di rumput."""
    surface, ctx = canvas(9, 6)                           # rumput liar: 3 helai garis
    color(ctx, "#3f7a33")
    ctx.set_line_width(1)
    for x0, x1 in ((4.5, 1.5), (4.5, 4.5), (4.5, 7.5)):
        ctx.move_to(x0, 6)
        ctx.line_to(x1, 0)
    ctx.stroke()
    save("grass_tuft", surface, (4, 5))

    for v in range(2):                                    # rumput tinggi
        surface, ctx = canvas(17, 9)
        color(ctx, ("#4f8f3d", "#5e9c48")[v])
        for i in range(6):
            leaf(ctx, 2 + i * 2.6, 9, 1 + i * 3 + v, 0, 1)
            ctx.fill()
        save(f"tall_grass_{v}", surface, (8, 8))

    for name, petal in (("red", "#e0402e"), ("yellow", "#f5d03a"), ("white", "#f8f4ec"), ("blue", "#5b8fe0")):
        surface, ctx = canvas(14, 10)                     # bunga: 5 kelopak berputar (rotate)
        color(ctx, "#3f7a33")
        ctx.rectangle(6, 5, 1, 5)
        ctx.fill()
        ctx.translate(6.5, 4.5)
        color(ctx, petal)
        for _ in range(5):
            ctx.arc(0, -2.5, 1.8, 0, 2 * math.pi)
            ctx.fill()
            ctx.rotate(2 * math.pi / 5)                   # putar 72 derajat untuk kelopak berikutnya
        color(ctx, "#f0a020")
        ctx.arc(0, 0, 1.2, 0, 2 * math.pi)
        ctx.fill()
        save(f"flower_{name}", surface, (6, 6))

    surface, ctx = canvas(18, 18)                         # batu
    grad = cairo.RadialGradient(6, 6, 1, 9, 10, 9)
    grad.add_color_stop_rgb(0, *hex_rgb("#c9cbc2"))
    grad.add_color_stop_rgb(1, *hex_rgb("#6d6f68"))
    ctx.set_source(grad)
    ellipse(ctx, 9, 10, 8, 6)
    ctx.fill()
    save("rock", surface, (9, 14))

    surface, ctx = canvas(28, 21)                         # semak
    for x, y, r in ((8, 13, 6), (20, 13, 6), (14, 9, 7)):
        grad = cairo.RadialGradient(x - 2, y - 2, 1, x, y, r)
        grad.add_color_stop_rgb(0, *hex_rgb("#7cbf55"))
        grad.add_color_stop_rgb(1, *hex_rgb("#3d7a33"))
        ctx.set_source(grad)
        ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.fill()
    save("bush", surface, (14, 17))


# ============================================================================
# 7. LATAR JUDUL 320x180: gradien langit + matahari + bukit Bezier
# ============================================================================

def background() -> None:
    surface, ctx = canvas(320, 180)
    ctx.set_antialias(cairo.ANTIALIAS_DEFAULT)           # latar besar boleh halus

    sky = cairo.LinearGradient(0, 0, 0, 180)
    for stop, code in ((0, "#3b4f8f"), (0.55, "#f2a66b"), (1, "#ffe3a3")):
        sky.add_color_stop_rgb(stop, *hex_rgb(code))
    ctx.set_source(sky)
    ctx.paint()

    sun = cairo.RadialGradient(230, 110, 4, 230, 110, 60)  # matahari + cahaya pendar
    sun.add_color_stop_rgba(0, 1, 0.97, 0.8, 1)
    sun.add_color_stop_rgba(0.25, 1, 0.85, 0.5, 0.9)
    sun.add_color_stop_rgba(1, 1, 0.7, 0.4, 0)
    ctx.set_source(sun)
    ctx.paint()

    for y, code in ((120, "#6a8f5a"), (140, "#4f7a45"), (158, "#3b6235")):   # 3 lapis bukit
        ctx.move_to(0, y)
        ctx.curve_to(80, y - 30, 160, y + 20, 320, y - 15)
        ctx.line_to(320, 180)
        ctx.line_to(0, 180)
        ctx.close_path()
        color(ctx, code)
        ctx.fill()
    save("bg_dawn", surface)


# ============================================================================

def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for step in (tiles, characters, tree_oak, house, crops, icons, panels, decor, background):
        step()
    (OUT / "meta.json").write_text(json.dumps(META, indent=1, sort_keys=True), encoding="utf-8")
    print(f"PyCairo {cairo.version}: {len(META)} sprite ditulis ke {OUT}")


if __name__ == "__main__":
    main()
