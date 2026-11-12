from ui import theme
from ui.anim import Spring, clamp01


class ToastQueue:
    """Item/info notices stacked bottom-left: a wooden plate with an icon that springs in from the edge."""

    def __init__(self, ttl=3.4, max_visible=4):
        self.ttl = ttl
        self.max_visible = max_visible
        self._items = []   # dicts: text, icon, age, slide (Spring), bump (Spring)

    def add(self, text, icon=None):
        if self._items and self._items[-1]["text"] == text and self._items[-1]["age"] < 1.5:
            last = self._items[-1]
            last["age"] = 0.5
            last["bump"].kick(120)
            return
        slide = Spring(-1.0, 260, 17)
        slide.target = 0.0
        self._items.append({"text": text, "icon": icon, "age": 0.0, "slide": slide, "bump": Spring(0.0, 400, 14)})
        del self._items[:-self.max_visible]

    def update(self, dt):
        for item in self._items:
            item["age"] += dt
            item["slide"].update(dt)
            item["bump"].update(dt)
        self._items = [i for i in self._items if i["age"] < self.ttl]

    def draw(self, batch, font, atlas, ui_h, base_y=None):
        y = (base_y if base_y is not None else ui_h - 150)
        for item in reversed(self._items):
            age = item["age"]
            fade = clamp01(min(age / 0.12, (self.ttl - age) / 0.45))
            icon = atlas[item["icon"]] if item["icon"] else None
            tw = font.measure(item["text"], theme.UI)
            w = tw + 44 + (icon.w * 2 + 10 if icon else 0)
            h = 56
            x = 18 + item["slide"].value * (w + 30)
            yy = y - h - item["bump"].value * 0.15
            theme.panel(batch, x, yy, w, h, fade, shadow=False)
            tx = x + 22
            if icon:
                batch.quad(icon, x + 20, yy + 12, icon.w * 2, icon.h * 2, (1, 1, 1, fade))
                tx += icon.w * 2 + 10
            theme.text(font, batch, item["text"], tx, yy + 15, theme.UI, theme.CREAM, fade)
            y -= h + 8
