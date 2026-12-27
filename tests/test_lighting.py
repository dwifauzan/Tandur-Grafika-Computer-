import math

from world.atmosphere import Atmosphere


def _env(minutes, weather="clear"):
    a = Atmosphere(atlas=None)
    a.weather = weather
    a.update(0.0, minutes)
    return a.environment()


def test_sun_path_casts_shadows_toward_viewer_and_fades_at_night():
    for m in (7 * 60, 12 * 60, 17 * 60):
        e = _env(m)
        assert math.isclose(math.hypot(*e["sun_dir"]), 1.0, rel_tol=1e-6)
        assert e["sun_dir"][1] < 0 and e["sun_dir"][2] > 0     # sun behind the valley, above the ground
        assert e["shadow"] > 0.3
    assert _env(7 * 60)["sun_dir"][0] < 0 < _env(17 * 60)["sun_dir"][0]   # it crosses the sky
    assert _env(23 * 60)["shadow"] == 0.0


def test_low_sun_glows_through_leaves_more_than_noon_and_fog_weather_is_foggier():
    assert _env(17 * 60 + 30)["sss"] > _env(12 * 60)["sss"]
    assert _env(8 * 60, "fog")["fog"][0] > 3 * _env(12 * 60)["fog"][0]
    assert _env(12 * 60, "rain")["shadow"] < _env(12 * 60)["shadow"]


def test_each_season_has_its_own_look():
    looks = {}
    for season in ("Semi", "Panas", "Gugur", "Dingin"):
        a = Atmosphere(atlas=None)
        a.season = season
        a.update(0.0, 12 * 60)
        looks[season] = a.environment()
    assert max(looks, key=lambda s: looks[s]["leaf"][3]) == "Gugur"           # autumn leaves turn the most
    assert looks["Dingin"]["snow"] > 0 and all(looks[s]["snow"] == 0 for s in ("Semi", "Panas", "Gugur"))
    assert looks["Panas"]["sun_dir"][2] > looks["Semi"]["sun_dir"][2] > looks["Dingin"]["sun_dir"][2]
