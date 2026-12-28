"""Presents for the villagers: each one belongs to somebody's work or past (assets/data/items.json)."""
from .common import Canvas, SpriteSink, hexc, outline


def generate(sink: SpriteSink) -> None:
    def save(name, c):
        outline(c, hexc("#2a1c14"))
        sink.save(f"icon_gift_{name}", c, (0, 0), crop=False)

    # Jasmine tea: a cup on a saucer with a white flower.
    c = Canvas(16, 16)
    c.rect(3, 6, 10, 11, hexc("#8fcfb0"))
    c.rect(3, 6, 10, 7, hexc("#c98a3a"))
    c.rect(11, 7, 12, 9, hexc("#8fcfb0"))
    c.rect(2, 12, 12, 13, hexc("#e8f2e4"))
    c.disc(6, 3, 1, hexc("#fff8e8"))
    c.px(6, 3, hexc("#f5c453"))
    save("tea", c)

    # Coffee: a tied sack with two beans on it.
    c = Canvas(16, 16)
    c.ellipse(2, 5, 13, 14, hexc("#b98a52"))
    c.rect(5, 2, 10, 4, hexc("#d3a869"))
    c.rect(5, 5, 10, 5, hexc("#c24a2a"))
    c.ellipse(4, 8, 7, 11, hexc("#4a2a1a"))
    c.ellipse(8, 9, 11, 12, hexc("#4a2a1a"))
    c.line((5, 9), (6, 10), hexc("#8a5a3a"))
    c.line((9, 10), (10, 11), hexc("#8a5a3a"))
    save("coffee", c)

    # Forest honey: a golden jar with a cloth lid.
    c = Canvas(16, 16)
    c.rect(3, 5, 12, 14, hexc("#f0a637"))
    c.rect(4, 6, 5, 12, hexc("#ffd98a"))
    c.rect(2, 2, 13, 4, hexc("#d9453a"))
    c.rect(4, 2, 5, 4, hexc("#fff1df"))
    c.rect(9, 2, 10, 4, hexc("#fff1df"))
    c.rect(7, 8, 11, 11, hexc("#fff1df"))
    save("honey", c)

    # Silver hook with a red feather.
    c = Canvas(16, 16)
    c.line((8, 2), (8, 11), hexc("#dcebf5"), 2)
    c.line((8, 12), (5, 13), hexc("#dcebf5"), 2)
    c.line((4, 12), (3, 9), hexc("#b4c8d8"), 2)
    c.poly([(9, 3), (13, 5), (13, 9), (9, 7)], hexc("#d9453a"))
    c.line((9, 4), (12, 7), hexc("#f5a08a"))
    save("hook", c)

    # Notebook with a ribbon.
    c = Canvas(16, 16)
    c.rect(3, 2, 12, 13, hexc("#7a4b2a"))
    c.rect(5, 2, 12, 12, hexc("#a9693a"))
    c.rect(6, 4, 11, 7, hexc("#f5e6bf"))
    c.rect(9, 9, 10, 14, hexc("#d9453a"))
    save("book", c)

    # Goat bell on a red strap.
    c = Canvas(16, 16)
    c.rect(5, 1, 10, 3, hexc("#c24a2a"))
    c.rect(6, 4, 9, 5, hexc("#c98a2e"))
    c.rect(5, 6, 10, 9, hexc("#e8b23e"))
    c.rect(4, 10, 11, 11, hexc("#c98a2e"))
    c.rect(6, 6, 6, 9, hexc("#ffe48a"))
    c.rect(7, 12, 8, 13, hexc("#7a4b2a"))
    save("bell", c)

    # Knotted fishing net with two floats.
    c = Canvas(16, 16)
    c.poly([(2, 4), (13, 4), (10, 13), (5, 13)], hexc("#5c7f78"))
    for i in range(4):
        c.line((3 + 3 * i, 4), (5 + 2 * i, 13), hexc("#d8c89a"))
    for y in (6, 9, 12):
        c.line((3 + (y - 4) // 3, y), (12 - (y - 4) // 3, y), hexc("#d8c89a"))
    c.disc(3, 3, 1, hexc("#e8883a"))
    c.disc(12, 3, 1, hexc("#e8883a"))
    save("net", c)

    # A sheaf of golden rice.
    c = Canvas(16, 16)
    for bend in (-1, 1):                                       # two heavy ears bow to each side
        c.line((8, 13), (8 + 3 * bend, 3), hexc("#8fae4a"))
        c.line((8, 13), (8 + bend, 2), hexc("#8fae4a"))
        for i, (x, y) in enumerate(((3, 3), (4, 4), (5, 5), (5, 7), (6, 8), (1, 2), (2, 4), (2, 6))):
            c.rect(8 + bend * x, y, 8 + bend * x, y + 1, hexc("#ffe07a" if i % 2 else "#e8a92e"))
    c.rect(6, 10, 10, 11, hexc("#c24a2a"))
    save("rice", c)

    # Iron ore: a dark rock with rusty and shiny specks.
    c = Canvas(16, 16)
    c.poly([(2, 12), (3, 6), (7, 3), (12, 4), (14, 9), (12, 13), (4, 13)], hexc("#565a68"))
    c.poly([(4, 7), (7, 4), (10, 5), (7, 8)], hexc("#868ca0"))
    for x, y, col in ((9, 8, "#c8683a"), (10, 9, "#c8683a"), (5, 10, "#c8683a"), (11, 6, "#e8f0ff"), (7, 11, "#e8f0ff")):
        c.rect(x, y, x + 1, y, hexc(col))
    save("ore", c)

    # Small lantern with a warm flame.
    c = Canvas(16, 16)
    c.line((6, 2), (9, 2), hexc("#8a6a4a"))
    c.rect(4, 4, 11, 5, hexc("#6a4a32"))
    c.rect(5, 6, 10, 11, hexc("#ffd36a"))
    c.rect(7, 7, 8, 10, hexc("#fff6dc"))
    c.rect(4, 12, 11, 13, hexc("#6a4a32"))
    save("lantern", c)

    # Woven bamboo basket.
    c = Canvas(16, 16)
    c.line((3, 6), (6, 2), hexc("#8fae4a"))
    c.line((6, 2), (9, 2), hexc("#8fae4a"))
    c.line((9, 2), (12, 6), hexc("#8fae4a"))
    c.poly([(2, 7), (13, 7), (11, 13), (4, 13)], hexc("#c9a85a"))
    for y in (8, 10, 12):
        for x in range(4 + y % 4 // 2, 12, 3):
            c.rect(x, y, x + 1, y, hexc("#8a6a32"))
    c.rect(2, 6, 13, 7, hexc("#e0c47a"))
    save("basket", c)
