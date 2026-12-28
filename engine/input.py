"""Action-based keyboard/mouse input. Gameplay asks for actions, never raw keys."""
import glfw

BINDINGS = {
    "left":     (glfw.KEY_A, glfw.KEY_LEFT),
    "right":    (glfw.KEY_D, glfw.KEY_RIGHT),
    "up":       (glfw.KEY_W, glfw.KEY_UP),
    "down":     (glfw.KEY_S, glfw.KEY_DOWN),
    "run":      (glfw.KEY_LEFT_SHIFT, glfw.KEY_RIGHT_SHIFT),
    "interact": (glfw.KEY_E,),
    "confirm":  (glfw.KEY_SPACE, glfw.KEY_ENTER, glfw.KEY_KP_ENTER, glfw.KEY_E),
    "gift":     (glfw.KEY_F,),
    "use":      (glfw.KEY_SPACE, glfw.KEY_J),
    "cancel":   (glfw.KEY_ESCAPE,),
    "inventory": (glfw.KEY_G, glfw.KEY_TAB, glfw.KEY_I),
    "journal":  (glfw.KEY_C,),
    "save":     (glfw.KEY_F5,),
    "quests":   (glfw.KEY_Q,),
    "zoom_in":  (glfw.KEY_EQUAL, glfw.KEY_KP_ADD),          # the "+" key, with or without Shift
    "zoom_out": (glfw.KEY_MINUS, glfw.KEY_KP_SUBTRACT),
    "skip":     (glfw.KEY_LEFT_CONTROL, glfw.KEY_RIGHT_CONTROL),
    "debug":    (glfw.KEY_F3,),
}


class Input:
    def __init__(self, bindings=None):
        self.bindings = dict(bindings or BINDINGS)
        self._held = set()
        self._pressed = set()
        self._clicked = False
        self._scroll = 0.0
        self._mouse_held = False
        self.cursor_seen = False   # becomes True once the mouse has moved over the window
        self.cursor = (0.0, 0.0)   # window coordinates

    def attach(self, window):
        glfw.set_key_callback(window, self._on_key)
        glfw.set_mouse_button_callback(window, self._on_mouse)
        glfw.set_cursor_pos_callback(window, self._on_cursor)
        glfw.set_window_focus_callback(window, self._on_focus)
        glfw.set_scroll_callback(window, self._on_scroll)

    def _on_key(self, _w, key, _scancode, action, _mods):
        if action == glfw.PRESS:
            self._held.add(key)
            self._pressed.add(key)
        elif action == glfw.RELEASE:
            self._held.discard(key)

    def _on_mouse(self, _w, button, action, _mods):
        if button == glfw.MOUSE_BUTTON_LEFT:
            self._mouse_held = action == glfw.PRESS
            if action == glfw.PRESS:
                self._clicked = True

    def _on_cursor(self, _w, x, y):
        self.cursor = (x, y)
        self.cursor_seen = True

    def _on_scroll(self, _w, _dx, dy):
        self._scroll += dy         # touchpads send many small fractions of a notch

    def _on_focus(self, _w, focused):
        if not focused:
            self._held.clear()

    def held(self, action) -> bool:
        return any(k in self._held for k in self.bindings[action])

    def pressed(self, action) -> bool:
        """True once per physical key press (cleared after each fixed update step)."""
        return any(k in self._pressed for k in self.bindings[action])

    @property
    def clicked(self) -> bool:
        return self._clicked

    @property
    def mouse_down(self) -> bool:
        return self._mouse_held

    @property
    def scroll(self) -> int:
        """Whole wheel notches since the last update step (positive = up)."""
        return int(self._scroll)

    def digit_pressed(self) -> int:
        """1..9 if a number key was pressed this step, else 0."""
        for n in range(1, 10):
            if (glfw.KEY_0 + n) in self._pressed:
                return n
        return 0

    def end_step(self):
        """Call after every update step so one key press triggers only one step."""
        self._pressed.clear()
        self._clicked = False
        self._scroll -= int(self._scroll)
