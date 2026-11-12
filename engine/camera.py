import math


class Camera:
    """2D camera in world pixels. (x, y) is the world point at screen center."""

    def __init__(self, x=0.0, y=0.0):
        self.x = x
        self.y = y
        self.bounds = None  # (min_x, max_x, min_y, max_y) in world pixels

    def snap_to(self, x, y):
        self.x, self.y = x, y

    def follow(self, target_x, target_y, smoothing, dt):
        # Frame-rate independent exponential smoothing.
        t = 1.0 - math.exp(-smoothing * dt)
        self.x += (target_x - self.x) * t
        self.y += (target_y - self.y) * t

    def clamp(self, view_w, view_h):
        """Keep the visible rectangle inside bounds (centered if bounds are smaller)."""
        if not self.bounds:
            return
        x0, x1, y0, y1 = self.bounds
        hw, hh = view_w / 2, view_h / 2
        self.x = (x0 + x1) / 2 if x1 - x0 <= view_w else min(max(self.x, x0 + hw), x1 - hw)
        self.y = (y0 + y1) / 2 if y1 - y0 <= view_h else min(max(self.y, y0 + hh), y1 - hh)

    @property
    def pixel_position(self):
        """Rounded to whole art pixels so pixel art does not shimmer."""
        return round(self.x), round(self.y)

    def world_to_view(self, wx, wy):
        """World point -> offset from screen center, in art pixels."""
        px, py = self.pixel_position
        return wx - px, wy - py
