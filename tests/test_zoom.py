"""Zooming with the mouse wheel, a touchpad, or the + and - keys."""
import glfw

from engine.input import Input
from engine.renderer import Renderer
from world.atmosphere import WRAP_H, WRAP_W, repeats


def _renderer(height):
    r = Renderer()
    r.width, r.height, r._targets = height * 16 // 9, height, None
    return r


def test_zoom_stays_between_half_and_double_and_whole_numbers():
    for height, low, normal, high in ((720, 1, 2, 4), (1080, 2, 3, 6), (1440, 2, 4, 8), (300, 1, 1, 2)):
        r = _renderer(height)
        assert r.world_zoom == normal
        r.set_zoom_step(-99)
        assert r.world_zoom == low
        r.set_zoom_step(r.zoom_step + 1)                  # the limit does not swallow the next step back
        assert r.world_zoom == low + 1
        r.set_zoom_step(99)
        assert r.world_zoom == high


def test_light_buffers_are_rebuilt_only_when_the_zoom_changes():
    r = _renderer(720)
    dropped = []
    r._drop_targets = lambda: dropped.append(r.world_zoom)
    for step in (1, 1, 2, 3):
        r.set_zoom_step(step)
    assert dropped == [3, 4]


def test_touchpad_fractions_add_up_to_one_notch():
    inp, notches = Input(), 0
    for _ in range(12):
        inp._on_scroll(None, 0, 0.25)
        notches += inp.scroll
        inp.end_step()
    assert notches == 3
    inp._on_scroll(None, 0, -1.0)
    assert inp.scroll == -1


def test_plus_and_minus_keys():
    inp = Input()
    for key, action in ((glfw.KEY_EQUAL, "zoom_in"), (glfw.KEY_KP_ADD, "zoom_in"),
                        (glfw.KEY_MINUS, "zoom_out"), (glfw.KEY_KP_SUBTRACT, "zoom_out")):
        inp._on_key(None, key, 0, glfw.PRESS, 0)
        assert inp.pressed(action)
        inp.end_step()


def test_clouds_cover_the_whole_view_when_zoomed_out():
    bounds = (-900, 900, -500, 500)
    spots = list(repeats(100, 50, bounds, 0))
    assert len(spots) == len(set(spots)) >= 4
    assert all((x - 100) % WRAP_W == 0 and (y - 50) % WRAP_H == 0 for x, y in spots)
