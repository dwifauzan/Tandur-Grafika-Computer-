"""Fishing rod, bobber, and three distinct catches for the valley waters."""
from .common import Canvas, SpriteSink, hexc, outline


def generate(sink: SpriteSink) -> None:
    for name, wood, reel in (("icon_rod", "#a9794a", "#d7bb76"), ("icon_rod_2", "#5f8fb8", "#dcebf5"),
                             ("icon_rod_3", "#e0a52e", "#ffe48a")):
        c = Canvas(16, 16)
        c.line((3, 14), (10, 2), hexc(wood), 2)
        c.line((10, 2), (13, 1), hexc("#e8d9b0"))
        c.rect(2, 12, 4, 15, hexc("#4a3022"))
        c.disc(6, 10, 2, hexc(reel))
        c.px(6, 10, hexc("#6a5035"))
        outline(c, hexc("#2a1c14"))
        sink.save(name, c, (0, 0), crop=False)

    c = Canvas(24, 26)
    c.line((3, 23), (19, 2), hexc("#a9794a"), 2)
    c.line((19, 2), (21, 1), hexc("#e8d9b0"))
    c.rect(2, 21, 4, 25, hexc("#4a3022"))
    c.disc(7, 18, 2, hexc("#d7bb76"))
    c.px(7, 18, hexc("#6a5035"))
    outline(c, hexc("#2a1c14"))
    sink.save("rod_cast", c, (3, 23), crop=False)

    c = Canvas(8, 8)
    c.ellipse(2, 2, 5, 6, hexc("#f1ecef"))
    c.rect(2, 2, 5, 3, hexc("#d9453a"))
    c.px(3, 1, hexc("#e8d9b0"))
    outline(c, hexc("#2a1c14"))
    sink.save("bobber", c, (4, 6), crop=False)

    # Nila: slim turquoise fish with a tall dorsal fin.
    c = Canvas(16, 16)
    c.poly([(2, 8), (0, 5), (0, 11)], hexc("#378799"))
    c.ellipse(2, 5, 13, 10, hexc("#4ca9ae"))
    c.poly([(5, 5), (8, 2), (11, 5)], hexc("#72d0c3"))
    c.line((4, 8), (11, 8), hexc("#b3e4c7"))
    c.px(11, 6, hexc("#172b32"))
    outline(c, hexc("#214954"))
    sink.save("fish_nila", c, (8, 8))
    sink.save("icon_fish_nila", c, (0, 0), crop=False)

    # Mas: round gold body, forked red-orange tail.
    c = Canvas(16, 16)
    c.poly([(3, 8), (0, 4), (0, 12)], hexc("#d96d2b"))
    c.ellipse(3, 3, 13, 12, hexc("#f0a637"))
    c.ellipse(6, 4, 11, 8, hexc("#ffd56d"))
    c.poly([(6, 4), (8, 1), (10, 4)], hexc("#d96d2b"))
    c.px(11, 6, hexc("#39271e"))
    outline(c, hexc("#76432a"))
    sink.save("fish_mas", c, (8, 8))
    sink.save("icon_fish_mas", c, (0, 0), crop=False)

    # Lele: long dark catfish, flat head and visible whiskers.
    c = Canvas(16, 16)
    c.poly([(3, 8), (0, 5), (1, 11)], hexc("#48465b"))
    c.poly([(2, 7), (6, 5), (12, 5), (15, 7), (15, 9), (11, 11), (5, 10)], hexc("#615e77"))
    c.line((5, 9), (13, 9), hexc("#9c91a1"))
    c.line((14, 8), (15, 5), hexc("#b9a9a9"))
    c.line((14, 9), (15, 12), hexc("#b9a9a9"))
    c.px(12, 6, hexc("#ebcf91"))
    outline(c, hexc("#292a3c"))
    sink.save("fish_lele", c, (8, 8))
    sink.save("icon_fish_lele", c, (0, 0), crop=False)
