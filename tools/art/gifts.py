"""Presents earned from quests and given to the villagers."""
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
