"""PlayScene: the farm. Walk, farm, talk, sleep, repeat."""
from __future__ import annotations

import math
import random

import glfw

from config import (
    ASSETS, BEST_FRIEND_GOLD, CAMERA_SMOOTHING, ENERGY_COST, ENERGY_MAX, FAINT_ENERGY, GIFT_REGROW_DAYS,
    HEARTS_MAX, INTERACT_RADIUS, MASTERY_STREAK, OBJECT_LIMITS, START_MAP, TILE_HEIGHT, TILE_WIDTH, TOOL_LEVEL_MAX,
    TOOL_REACH, TOOL_UPGRADE_COST,
)
from core.clock import DAYS_PER_SEASON
from core.debt import INSTALLMENT, Debt
from core.items import Inventory, ItemDB
from core.knowledge import Journal
from core.quests import QuestLog
from core.save import make_snapshot
from core.scene import Scene
from core.story import ACTS, DROUGHT_PRICE_BONUS, DROUGHT_WATER_COST, KEMARAU, LENTERA, Story
from core.storyline import Storyline
from engine.camera import Camera
from engine.iso import grid_to_world, world_to_grid
from engine.particles import Particles
from minigames.logic import MiniResult
from entities.critter import AIRBORNE, FLOATING, Chicken, Ctx, make as make_critter
from entities.ground_gift import GroundGift
from entities.npc import NPC, Interactable
from entities.player import Player
from scenes.minigame import MinigameScene
from scenes.quests import QuestScene, fmt
from ui import theme
from ui.anim import clamp01, ease_out_back, ease_out_cubic
from ui.hud import HotbarEntry, Hud
from ui.nine import nine
from ui.toast import ToastQueue
from ui.tracker import draw_tracker
from vn.scene import VNScene
from world.chunks import ChunkWorld, gift_spots
from world.farm import CAN, HOE, FarmField, load_crops, preview, seed_tool, use_tool
from world.tilemap import TileMap, load_object_defs
from world.atmosphere import WEATHER_NAMES, Atmosphere
from world.world_renderer import WorldRenderer

MOUSE_IDLE_SECONDS = 3.0     # after this long without mouse movement the cursor follows the player's facing
HINT_SECONDS = 30.0          # controls reminder fades away after this long
WARM = (1.0, 0.72, 0.38)
COOL = (0.62, 0.86, 1.0)
LIGHT_SOURCES = {          # object sprite -> list of (dx, dy, radius, intensity, color) relative to its anchor
    "house": [(-14, -18, 64, 0.85, WARM), (12, -10, 52, 0.7, WARM)],
    "house_blue": [(-14, -18, 64, 0.85, WARM), (12, -10, 52, 0.7, WARM)],
    "house_green": [(-14, -18, 64, 0.85, WARM), (12, -10, 52, 0.7, WARM)],
    "stall": [(0, -16, 56, 0.75, WARM)],
    "windmill": [(0, -20, 46, 0.55, WARM)],
    "lantern_off": [(0, -28, 74, 0.95, (1.0, 0.84, 0.46))],
    "well": [(0, -8, 30, 0.35, COOL)],
    "lamp_post": [(7, -36, 72, 0.95, (1.0, 0.84, 0.50))],
    "campfire": [(0, -8, 84, 1.0, (1.0, 0.62, 0.30))],
    "shrine": [(0, -19, 38, 0.6, (1.0, 0.84, 0.46))],
    "barn": [(-12, -12, 50, 0.6, WARM)],
    "hut": [(0, -14, 44, 0.5, WARM)],
}
CHIMNEYS = {"house": (-8, -60), "house_blue": (-8, -60), "house_green": (-8, -60)}   # where the smoke comes out
LOOSE_CHICKENS = ((15, 21), (12, 13), (29, 13))                                    # story event: where they ran to
COOP_PRICE_BONUS = 0.10           # revenue share chosen in the epilogue (s_coop_darto.vn)
SHARE_PRICE_BONUS = 0.10          # Pak Darto's "friend price" if you shared the well in the drought
PARTICLE_COLORS = {"till": (0.50, 0.34, 0.20), "water": (0.52, 0.78, 0.96),
                   "plant": (0.50, 0.80, 0.40), "harvest": (1.0, 0.90, 0.40)}
FISH = ("fish_nila", "fish_mas", "fish_lele")
BITE_WINDOW = 2.5                 # seconds to react to a bite with the basic rod
STEP_SURFACE = {"stone": "stone", "planks": "wood"}      # ground kind -> footstep sound; anything else is soft
HEAR_STEPS = 6.0                  # tiles: villagers further away than this walk silently
TOOL_NAMES = {"hoe": "Cangkul", "can": "Penyiram", "rod": "Pancing"}
TOOL_RANKS = {1: "", 2: " Baja", 3: " Emas"}


class PlayScene(Scene):
    def on_enter(self):
        g = self.game
        defs = load_object_defs(ASSETS / "data" / "objects.json")
        self.items = ItemDB(ASSETS / "data" / "items.json")
        self.crops = load_crops(ASSETS / "data" / "crops.json")
        anchor = TileMap.load(START_MAP, defs, OBJECT_LIMITS)
        g.state.vars.setdefault("world_seed", 20240)
        g.state.vars.setdefault("rings_open", 1)
        self.map = ChunkWorld(int(g.state.get("world_seed")), defs, anchor)
        self.farm = FarmField(self.map, self.crops)
        self.world = WorldRenderer(g.gfx, g.atlas, self.map, self.farm)
        g.state.vars.setdefault("gold", 150)
        g.state.vars.setdefault("energy", ENERGY_MAX)
        if not g.state.get("energy_capacity_v2"):
            g.state.set("energy", min(ENERGY_MAX, int(g.state.get("energy")) * 2))
            g.state.set("energy_capacity_v2", True)
        self.inv = Inventory(g.state, self.items)
        self.journal = Journal(ASSETS / "data" / "facts.json", g.state)
        self.debt = Debt(g.state)
        self.quests = QuestLog(ASSETS / "data" / "quests.json", g.state)
        self.story = Story(g.state)
        self.storyline = Storyline(ASSETS / "data" / "story.json", g.state)
        self._ctx = Ctx()
        self._emitters = []               # (wx, wy, 'smoke'|'fire') chimneys and camp fires
        self._smoke_t = 0.0
        self._at_fired = None
        self._cutscenes = []              # callables that push a VN once the player is back in control
        self._light_key = None
        self._static_lights = []
        self.cinematic = False            # sitting: hide the HUD
        self._want_quests = False
        self._visit = None                # season report waiting to be told by Pak Rentenir
        g.state.vars.setdefault("mini_mode", "skip")      # 'skip': mastered crops harvest instantly; 'always': always play
        g.state.vars.setdefault("music_volume", 0.6)
        g.gfx.set_zoom_step(int(g.state.get("zoom", 0)))

        self.player = Player(*self.map.spawn)
        self.npcs, self.interactables, self.critters, self.ground_gifts = [], [], [], []
        self._rng = random.Random(11)
        self._step_variant = 0
        self._spawn_entities([e for e in self.map.entities if e.get("min_act", 0) <= self.story.act])
        self.map.dynamic_blockers = {(round(n.gx), round(n.gy)) for n in self.npcs}
        data, g.pending_load = g.pending_load, None
        if data:                                                  # continue a saved game
            self.farm.load_dict(data["farm"])
            self.map.load_dict(data["world"])
            for ch in self.map.chunks.values():
                if ch.visible and not ch.anchor:
                    self._spawn_entities(ch.entities)
            px, py = data["player"]
            if self.map.is_walkable(px, py):
                self.player.gx, self.player.gy = float(px), float(py)

        self._place_gifts(self.map.chunks.values())
        self._build_hotbar()
        self.slot = 0
        self.fishing = None            # tile, elapsed time, bite time, seconds to react

        self.camera = Camera()
        self.camera.bounds = None                 # the world has no edge
        self.camera.snap_to(*self.player.world_position)
        self.toasts = ToastQueue()
        self.particles = Particles()
        self.hud = Hud()
        self.atmo = Atmosphere(g.atlas, int(g.state.get("world_seed")))
        self.hud.coin.shown = self.hud.coin.target = self.inv.gold
        self.hud.energy_trail = self.hud.energy_last = self.energy / ENERGY_MAX
        self.time = 0.0
        self._fog_toast = -99.0
        self.focus = None
        self.cursor = None            # (x, y, 'ok'|'bad'|'info') or None
        self._last_cursor = g.input.cursor
        self._mouse_time = -99.0
        self.banner = None            # (title, subtitle, age)
        self._intro_banner_done = False
        self.sleep = None             # None or {"phase", "t", "forced", "report"}
        self.floaters = []            # world-space popups: [wx, wy, text, icon, age, color]
        self._prompt_id = None
        self._prompt_t = 0.0

        for name, handler in self._handlers().items():
            g.events.on(name, handler)
        self._gifts_for_old_saves()
        self._start_day(first=True)
        g.music.play(g.state.get("music_volume"))
        beat = self.storyline.current
        if beat and beat.get("spawn") == "chickens":              # a save made in the middle of the chase
            self._spawn_loose(3 - int(g.state.get("chickens_caught", 0)))
        if not g.state.get("intro_done"):
            g.scenes.push(VNScene("intro"))

    def _spawn_entities(self, entities):
        for e in entities:
            if e["type"] == "npc":
                npc = NPC(e)
                self.npcs.append(npc)
                npc.snap(self.game.clock.minutes)
                self.interactables.append(Interactable(npc.id, npc.gx, npc.gy, npc.script, npc.prompt, npc, lift=50, owner=npc))
            elif e["type"] == "interact":
                self.interactables.append(Interactable(e["id"], e["x"], e["y"], e["script"], e.get("prompt", "Periksa")))
            elif e["type"] == "critter":
                kind = e.get("kind", "chicken")
                for _ in range(e.get("count", 1)):
                    for _try in range(10):
                        gx, gy = e["x"] + self._rng.uniform(-1, 1), e["y"] + self._rng.uniform(-1, 1)
                        tile = (round(gx), round(gy))
                        if kind in FLOATING:
                            ok = self.map.kind_at(*tile) == "water" and not self.map.height_at(*tile)
                        elif kind in AIRBORNE:
                            ok = True
                        else:
                            ok = self.map.is_walkable(gx, gy) and not self.map.height_at(*tile)
                        if ok:
                            self._add_critter(make_critter(kind, gx, gy, e.get("radius", 3.0), self._rng.randint(0, 9999)))
                            break

    def _add_critter(self, c):
        self.critters.append(c)
        if c.pettable:                                            # cats, dogs and escaped chickens answer to E
            script = "@catch" if getattr(c, "loose", False) else "@pet"
            self.interactables.append(Interactable(f"critter_{id(c)}", c.gx, c.gy, script, c.pettable, lift=24, owner=c))

    def _spawn_loose(self, n):
        for x, y in LOOSE_CHICKENS[:max(0, n)]:
            self._add_critter(Chicken(x, y, 2.0, self._rng.randint(0, 9999), loose=True))

    def _place_gifts(self, chunks):
        """Presents lying around in these chunks, except those picked up in the last few days."""
        gifts = [i for i in self.items.items.values() if i.kind == "gift"]
        foraged, there = self.game.state.vars.setdefault("foraged", {}), {g.key for g in self.ground_gifts}
        for ch in chunks:
            for item, x, y in gift_spots(self.map, ch, gifts) if ch.visible else ():
                key = f"{ch.cx},{ch.cy},{item}"
                if key in there or self.game.clock.day - foraged.get(key, -GIFT_REGROW_DAYS) < GIFT_REGROW_DAYS:
                    continue
                gift = GroundGift(key, item, x, y)
                self.ground_gifts.append(gift)
                self.interactables.append(Interactable(f"gift_{key}", x, y, "@gift", f"Ambil {self.items.name(item)}",
                                                       lift=20, owner=gift))

    def _pick_up_gift(self, it):
        gift = it.owner
        self.ground_gifts.remove(gift)
        self.interactables.remove(it)
        self.focus = None
        self.game.state.get("foraged")[gift.key] = self.game.clock.day
        self.inv.add(gift.item)
        self.game.sfx.play("harvest")
        self.toasts.add(f"Menemukan {self.items.name(gift.item)}! Siapa yang menyukainya?", f"icon_{gift.item}")
        wx, wy = grid_to_world(gift.gx, gift.gy, TILE_WIDTH, TILE_HEIGHT)
        self.particles.burst(wx, wy - 8, PARTICLE_COLORS["harvest"], n=14, up=18, life=0.55)
        self.floaters.append([wx, wy - 18, "+1", f"icon_{gift.item}", 0.0, theme.GOLD])

    def _update_world(self, dt):
        g = self.game
        started, locked = self.map.update(self.player.gx, self.player.gy, dt, int(g.state.get("rings_open", 1)))
        self._place_gifts(started)
        for ch in started:
            self._spawn_entities(ch.entities)
            first = f"seen_{ch.biome}"
            if not g.state.get(first):
                g.state.set(first, True)
                self.toasts.add(f"Wilayah baru: {ch.name}", "icon_coin" if ch.biome == "fields" else None)
            g.events.emit("region_revealed", ch.cx, ch.cy, ch.biome)
            self._quest("discover", biome=ch.biome)
        if locked and self.time - self._fog_toast > 12.0:
            self._fog_toast = self.time
            self.toasts.add("Kabut tebal menghalangi jalan. Selesaikan misi di papan desa.")

    def _handlers(self):
        return {"give_item": self._on_give_item, "sell_all": self._on_sell_all,
                "sell_fish": self._on_sell_fish, "sleep": self._on_sleep,
                "pay_debt": self._on_pay_debt, "open_quests": self._on_open_quests, "memory": self._on_memory,
                "take_produce": self._on_take_produce, "upgrade_tool": self._on_upgrade_tool,
                "give_gift": self._on_give_gift}

    # -- the main story (core/storyline.py) ---------------------------------------------------------
    def _update_story(self, new_day=False):
        sl = self.storyline
        started = sl.begin(new_day)
        if started:
            self.toasts.add(f"Tujuan baru: {started['text']}", "ui_star")
            if started.get("spawn") == "chickens":
                self.game.state.set("chickens_caught", 0)
                self._spawn_loose(3)
            if started.get("intro"):
                self._cutscenes.append(lambda s=started["intro"]: self.game.scenes.push(VNScene(s)))
        cur = sl.current
        if cur is None:
            return
        at = cur.get("at")
        if at and self._at_fired != cur["id"]:
            if math.hypot(self.player.gx - at["tile"][0], self.player.gy - at["tile"][1]) <= at.get("r", 2.5):
                self._at_fired = cur["id"]
                self._sync_debt_vars()
                self._cutscenes.append(lambda s=at["script"]: self.game.scenes.push(VNScene(s)))
                return
        done = sl.finish_if_done(lambda q: self.quests.status(q) == "done")
        if done:
            st, r = self.game.state, done.get("reward", {})
            self.toasts.add("Kisah berlanjut...", "ui_star")
            self.game.sfx.play("quest")
            if r.get("gold"):
                st.add("gold", r["gold"])
                self.toasts.add(f"+{fmt(r['gold'])} keping", "icon_coin")
            for item, n in r.get("items", {}).items():
                self.inv.add(item, n)
                self.toasts.add(f"+{n}  {self.items.name(item)}", f"icon_{item}")
            if done.get("outro"):
                self._cutscenes.append(lambda s=done["outro"]: self.game.scenes.push(VNScene(s)))
            self._update_story()                         # the next beat may begin right away

    def _beat_talked(self, beat):
        if beat.get("done", {}).get("talk"):
            self.storyline.talked(beat["id"])

    def _story_target(self):
        """World position the compass points at: (wx, wy, lift) or None."""
        t = self.storyline.target()
        loose = [c for c in self.critters if getattr(c, "loose", False)]
        if loose:                                                  # the chase: point at the nearest runaway
            c = min(loose, key=lambda c: math.hypot(c.gx - self.player.gx, c.gy - self.player.gy))
            wx, wy = grid_to_world(c.gx, c.gy, TILE_WIDTH, TILE_HEIGHT)
            return wx, wy, 22
        if not t:
            return None
        if t[0] == "npc":
            npc = next((n for n in self.npcs if n.id == t[1]), None)
            return (*npc.world_position, 46) if npc else None
        tile = t[-1]
        if t[0] == "script":                                       # the nearest matching thing already discovered
            best = None
            for it in self.interactables:
                if it.script != t[1] or (t[1] == "@sit" and not self.map.height_at(round(it.gx), round(it.gy))):
                    continue
                d = math.hypot(it.gx - self.player.gx, it.gy - self.player.gy)
                if best is None or d < best[0]:
                    best = (d, (it.gx, it.gy))
            if best:
                tile = best[1]
        wx, wy = grid_to_world(tile[0], tile[1], TILE_WIDTH, TILE_HEIGHT)
        return wx, wy, 30 + self.map.lift_at(tile[0], tile[1])

    def _on_take_produce(self, amount=5):
        """Hand over `amount` harvested items of any kind (cheapest first). Sets gave_ok for the script."""
        amount = int(amount)
        kinds = sorted(self.items.produce(), key=lambda i: i.sell)
        ok = sum(self.inv.count(i.id) for i in kinds) >= amount
        if ok:
            left = amount
            for i in kinds:
                take = min(left, self.inv.count(i.id))
                if take:
                    self.inv.remove(i.id, take)
                    left -= take
            self.toasts.add(f"Kau menyerahkan {amount} hasil panen")
        self.game.state.set("gave_ok", ok)

    def _ambient(self, dt):
        """Chimney smoke at meal times, sparks over camp fires."""
        self._smoke_t -= dt
        if self._smoke_t > 0:
            return
        self._smoke_t = 0.3
        m = self.game.clock.minutes
        cooking = 360 <= m < 570 or 1020 <= m < 1320
        px, py = self.player.world_position
        view_w, view_h = self.game.gfx.world_view_size
        for wx, wy, kind in self._emitters:
            if abs(wx - px) > view_w / 2 + 100 or abs(wy - py) > view_h / 2 + 80:
                continue
            if kind == "fire":
                self.particles.puff(wx + self._rng.uniform(-2, 2), wy - 8, life=1.6)
                self.particles.burst(wx, wy - 4, (1.0, 0.72, 0.30), n=1, speed=10, life=0.7, up=34, size=1)
            elif cooking:
                self.particles.puff(wx + self._rng.uniform(-1, 1), wy)

    # -- story, weather, light ------------------------------------------------------------------
    def _start_day(self, first=False):
        """Weather and world look for today. Rain waters every plot for you."""
        g = self.game
        weather = self.atmo.set_day(int(g.state.get("world_seed")), g.clock.day, g.clock.season, self.story.act)
        self.world.dry = self.story.drought
        self.world.lanterns_lit = self.story.act >= LENTERA
        self.hud.weather = WEATHER_NAMES[weather]
        if self.atmo.raining and self.farm.plots:
            for plot in self.farm.plots.values():
                plot.watered = True
            if not first:
                self.toasts.add("Hujan turun. Seluruh kebunmu tersiram.")

    def _check_act(self, new_day=False):
        clock, before = self.game.clock, self.story.act
        act = self.story.advance(clock.day, lambda q: self.quests.status(q) == "done", new_day)
        if act is None:
            return
        self._spawn_entities([e for e in self.map.entities if before < e.get("min_act", 0) <= act])      # Sekar comes home
        self.world.dry = self.story.drought
        self.world.lanterns_lit = act >= LENTERA
        self.atmo.set_day(int(self.game.state.get("world_seed")), clock.day, clock.season, act)
        self.hud.weather = WEATHER_NAMES[self.atmo.weather]
        head, name = ACTS[act]
        self._cutscenes.append(lambda a=act, h=head, n=name: self._play_act(a, h, n))
        self._process_quests(self.quests.notify("noop"))

    def _play_act(self, act, head, name):
        self.banner = (head.upper(), name, 0.0)
        self.game.scenes.push(VNScene(f"act_{act}"))

    def _on_memory(self, name):
        if self.story.remember(str(name)):
            n = int(self.game.state.get("memories", 0))
            self.toasts.add(f"Kenangan Sekar ditemukan ({n}/5)")
            self._quest("memory")

    def _lights(self):
        """World-space point lights for tonight (uploaded to the fragment shader)."""
        key = (len(self.map.chunks), sum(1 for c in self.map.chunks.values() if c.visible), self.world.lanterns_lit)
        if key != self._light_key:
            self._light_key = key
            out = []
            self._emitters = []
            for ch in self.map.chunks.values():
                if not ch.visible:
                    continue
                for o in ch.objects:
                    sprite = o.definition.sprite
                    if sprite in CHIMNEYS or sprite == "campfire":
                        ex, ey = o.world_position
                        cx, cy = CHIMNEYS.get(sprite, (0, -6))
                        self._emitters.append((ex + cx, ey - o.lift + cy, "fire" if sprite == "campfire" else "smoke"))
                    src = LIGHT_SOURCES.get(sprite)
                    if not src or (o.definition.sprite == "lantern_off" and not self.world.lanterns_lit):
                        continue
                    wx, wy = o.world_position
                    for dx, dy, r, i, col in src:
                        out.append((wx + dx, wy - o.lift + dy, r, i, col))
            self._static_lights = out
        n = self.atmo.night
        if n <= 0.01:
            self.atmo.lights = []
            return []
        t = self.time
        lights = [(x, y, r, i * n * (0.93 + 0.07 * math.sin(t * 4.3 + x * 0.1)), c) for x, y, r, i, c in self._static_lights]
        self.atmo.lights = [(x, y, r / 64.0) for x, y, r, _i, _c in lights]
        px, py = self.player.world_position
        lights.insert(0, (px, py - 10 - self.player.lift, 58, 0.55 * n, (1.0, 0.86, 0.6)))     # your own lantern
        return lights

    def on_exit(self):
        self.game.music.stop()
        for name, handler in self._handlers().items():
            self.game.events.off(name, handler)

    # -- energy --------------------------------------------------------------------------------
    @property
    def energy(self) -> int:
        return int(self.game.state.get("energy", ENERGY_MAX))

    @energy.setter
    def energy(self, value):
        self.game.state.set("energy", max(0, min(ENERGY_MAX, int(value))))

    # -- events from VN scripts ---------------------------------------------------------------
    def _on_give_item(self, item_id, amount=1):
        self.inv.add(item_id, amount)
        self.game.sfx.play("harvest")
        self.toasts.add(f"+{amount}  {self.items.name(item_id)}", f"icon_{item_id}")

    def _can_gift(self, it) -> bool:
        return bool(it and it.npc and self.game.state.get(f"heart_{it.npc.id}", 0) < HEARTS_MAX
                    and any(i.kind == "gift" and self.inv.count(i.id) for i in self.items.items.values()))

    def _on_give_gift(self, item_id):
        """Hand a present to the villager in gift_to. Sets gift_loved and gift_best for the script."""
        st = self.game.state
        npc = st.get("gift_to")
        if not self.inv.remove(item_id):
            return
        loved = npc == self.items[item_id].loved_by
        hearts = min(HEARTS_MAX, st.get(f"heart_{npc}", 0) + (2 if loved else 1))
        st.set(f"heart_{npc}", hearts)
        st.set("gift_loved", loved)
        st.set("gift_best", hearts == HEARTS_MAX)
        self.game.sfx.play("pet")
        self.toasts.add(f"Kedekatan dengan {self.game.vn.characters[npc].name}: {hearts}/{HEARTS_MAX}", "ui_heart")
        if hearts == HEARTS_MAX:
            st.add("gold", BEST_FRIEND_GOLD)
            self.toasts.add(f"Sahabat! Hadiah balasan +{BEST_FRIEND_GOLD} keping", "icon_coin")

    def _gifts_for_old_saves(self):
        """Quests gave no presents before friendship existed: hand over those of the quests already done."""
        if self.game.state.get("quest_gifts"):
            return
        self.game.state.set("quest_gifts", True)
        got = 0
        for q in self.quests.done():
            for item, n in q.reward.get("items", {}).items():
                if self.items[item].kind == "gift":
                    self.inv.add(item, n)
                    got += n
        if got:
            self.toasts.add(f"+{got} kado dari misi lamamu. Berikan ke warga dengan F!", "ui_heart")

    def _on_sell_all(self):
        base = total = self.inv.sell_all_produce()
        if base and self.story.drought:                        # scarcity raises prices
            bonus = round(base * DROUGHT_PRICE_BONUS)
            self.game.state.add("gold", bonus)
            total += bonus
            self.toasts.add(f"Kemarau: harga naik, +{bonus} keping")
        if base and self.game.state.get("shared_water"):       # a choice made at the village meeting
            bonus = round(base * SHARE_PRICE_BONUS)
            self.game.state.add("gold", bonus)
            total += bonus
            self.toasts.add(f"Harga sahabat: +{bonus} keping")
        if base and self.game.state.get("coop_share"):
            bonus = round(base * COOP_PRICE_BONUS)
            self.game.state.add("gold", bonus)
            total += bonus
            self.toasts.add(f"Bagi hasil koperasi: +{bonus} keping")
        self.game.state.set("last_sale", total)
        if total:
            self._quest("earn", total, kind="produce")
            self.game.sfx.play("coin")
        self.toasts.add(f"Terjual! +{total} keping" if total else "Belum ada hasil panen untuk dijual",
                        "icon_coin" if total else None)

    def _on_sell_fish(self):
        total = self.inv.sell_all_fish()
        self.game.state.set("last_fish_sale", total)
        if total:
            self._quest("earn", total, kind="fish")
            self.game.sfx.play("coin")
        self.toasts.add(f"Ikan terjual! +{total} keping" if total else "Belum ada ikan untuk dijual",
                        "icon_coin" if total else None)

    def _on_open_quests(self):
        self._want_quests = True                  # opened once the dialog has closed (see update)

    def _on_pay_debt(self, mode="min"):
        """mode: min (the installment), big (1000), max (everything you have)."""
        d, st = self.debt, self.game.state
        want = {"min": INSTALLMENT, "big": 1000}.get(str(mode), d.remaining)
        want = min(want, d.remaining)
        ok = d.remaining > 0 and (self.inv.gold >= want if str(mode) != "max" else self.inv.gold > 0)
        paid = d.pay(want) if ok else 0
        st.set("pay_ok", bool(paid))
        st.set("pay_amount", fmt(paid))
        if paid:
            self.game.sfx.play("coin")
            self.toasts.add(f"Utang dibayar {fmt(paid)} keping", "icon_coin")
        self._sync_debt_vars()
        self._process_quests(self.quests.recheck())

    def _sync_debt_vars(self):
        """Numbers for the dialogue scripts ({t_debt} etc.)."""
        st, d = self.game.state, self.debt
        st.set("t_debt", fmt(d.remaining))
        st.set("t_min", fmt(d.minimum))
        st.set("t_left", fmt(d.season_left))
        st.set("t_rate", round(d.rate * 100))
        st.set("t_days", d.days_until_visit(self.game.clock.day))
        st.set("t_gold", fmt(self.inv.gold))
        st.set("chapter", int(st.get("rings_open", 1)))     # how far the valley has opened
        st.set("t_drought", self.story.drought_days_left(self.game.clock.day))
        for kind in TOOL_NAMES:
            st.set(f"t_{kind}_price", fmt(TOOL_UPGRADE_COST.get(self._tool_level(kind) + 1, 0)))

    def _on_sleep(self):
        self._begin_sleep(forced=False)

    # -- update ----------------------------------------------------------------------------------
    def update(self, dt):
        g, inp = self.game, self.game.input
        self.time += dt
        self.particles.update(dt)
        self.toasts.update(dt)
        self._update_floaters(dt)
        w, h = g.gfx.ui_size
        self.hud.update(dt, self.inv.gold, self.energy / ENERGY_MAX, self.slot, len(self.hotbar))
        self.atmo.update(dt, g.clock.minutes)
        if self.sleep:
            self._update_sleep(dt)
            return
        if self._cutscenes:
            self._cutscenes.pop(0)()
            return
        if inp.pressed("cancel"):
            self._open_pause()
            return
        if self._want_quests or inp.pressed("quests"):
            self._want_quests = False
            self._sync_debt_vars()
            g.scenes.push(QuestScene(self))
            return
        if inp.pressed("journal"):
            from scenes.journal import JournalScene
            g.scenes.push(JournalScene(self))
            return
        if inp.pressed("save"):
            self.save_game()
        if inp.pressed("inventory"):
            from scenes.pause import InventoryScene
            g.scenes.push(InventoryScene(self))
            return

        zoom = inp.scroll + int(inp.pressed("zoom_in")) - int(inp.pressed("zoom_out"))
        if zoom:
            g.state.set("zoom", g.gfx.set_zoom_step(g.gfx.zoom_step + zoom))

        if g.clock.update(dt):
            self._begin_sleep(forced=True)
        if not self._intro_banner_done and g.state.get("intro_done"):
            self._intro_banner_done = True
            self.banner = (self.map.name.upper(), g.clock.date_label, 0.0)
        if self.banner:
            t, s, age = self.banner
            self.banner = (t, s, age + dt) if age < 4.0 else None

        self.player.update(dt, inp, self.map, frozen=bool(self.fishing))
        self.player.lift = self.map.lift_at(self.player.gx, self.player.gy)
        self._update_world(dt)
        here = self.map.chunk_at(round(self.player.gx), round(self.player.gy))
        biome = here.biome if here else "home"
        self.atmo.fireflies = 1.0 if biome in ("forest", "falls", "pond") else 0.35
        for fx, fy in self.world.foam[:6]:
            if self._rng.random() < 0.18:
                self.particles.burst(fx + self._rng.uniform(-6, 6), fy, (0.86, 0.95, 1.0), n=2, speed=14, life=0.5, up=20)
        minutes = g.clock.minutes
        for npc in self.npcs:
            npc.update(dt, self.map, minutes, self.player)
        self._footsteps()
        me = (round(self.player.gx), round(self.player.gy))
        self.map.dynamic_blockers = {(round(n.gx), round(n.gy)) for n in self.npcs} - {me}
        ctx = self._ctx
        ctx.px, ctx.py, ctx.night, ctx.raining = self.player.gx, self.player.gy, self.atmo.night, self.atmo.raining
        ctx.running = self.player.moving and inp.held("run")
        for gift in self.ground_gifts:
            gift.t += dt
        for critter in self.critters:
            critter.update(dt, self.map, ctx)
        for it in self.interactables:
            if it.owner is not None:
                it.gx, it.gy = it.owner.gx, it.owner.gy
        self.world.wind = 2.6 if self.atmo.weather == "wind" else 1.7 if self.atmo.raining else 1.0
        self.world.night = self.atmo.night
        self._ambient(dt)
        self._update_story()

        mx, my = g.mouse_ui()
        over_hud = inp.cursor_seen and self.hud.over_ui(mx, my, w, h, len(self.hotbar))
        self._update_hotbar(inp, (mx, my), (w, h))
        self._update_cursor(inp, over_hud)
        self.focus = self._nearest_interactable()
        fid = self.focus.id if self.focus else None
        if fid != self._prompt_id:
            self._prompt_id, self._prompt_t = fid, 0.0
        self._prompt_t += dt
        if self.fishing:
            self._update_fishing(dt, inp, over_hud)
        elif inp.pressed("gift") and self._can_gift(self.focus):
            self._offer_gift(self.focus.npc)
        elif self.focus and inp.pressed("interact"):
            self._interact(self.focus)
        elif not self.player.acting:
            if inp.clicked and not over_hud and self._mouse_active() and self.cursor:
                self._use_tool_at(self.cursor[:2])
            elif inp.pressed("use"):
                self._use_tool_at(self._front_tile())

        self.camera.follow(*self.player.world_position, CAMERA_SMOOTHING, dt)
        self.camera.clamp(*g.gfx.world_view_size)

    def _footsteps(self):
        """You and every villager nearby. Sprinting has its own, heavier steps."""
        for c in (self.player, *self.npcs):
            if not c.footstep():
                continue
            near = 1.0 - math.hypot(c.gx - self.player.gx, c.gy - self.player.gy) / HEAR_STEPS
            if near <= 0:
                continue
            surface = STEP_SURFACE.get(self.map.kind_at(round(c.gx), round(c.gy)), "soft")
            gait = "run" if c.pace > 1 else "walk"
            self._step_variant = (self._step_variant + self._rng.randint(1, 3)) % 4         # never the same one twice in a row
            volume = near * self._rng.uniform(0.75, 1.0) * (1.0 if c is self.player else 0.5)
            self.game.sfx.play(f"step_{surface}_{gait}_{self._step_variant}", volume)

    def _open_pause(self):
        from scenes.pause import PauseScene
        scene = PauseScene()
        scene.play = self
        self.game.scenes.push(scene)

    # -- hotbar / cursor -----------------------------------------------------------------------
    def _update_hotbar(self, inp, mouse, size):
        n = len(self.hotbar)
        digit = inp.digit_pressed()
        if 1 <= digit <= n:
            self.slot = digit - 1
        if inp.clicked and inp.cursor_seen:
            i = self.hud.slot_at(*mouse, *size, n)
            if i is not None:
                self.slot = i

    def _mouse_active(self):
        return self.time - self._mouse_time < MOUSE_IDLE_SECONDS

    def _update_cursor(self, inp, over_hud):
        if inp.cursor != self._last_cursor or (inp.clicked and inp.cursor_seen):     # a click with a still mouse counts too
            self._last_cursor, self._mouse_time = inp.cursor, self.time
        tile = self._mouse_to_tile() if (self._mouse_active() and not over_hud) else self._front_tile()
        if tile is None or not self.map.in_bounds(*tile):
            self.cursor = None
            return
        tool = self.hotbar[self.slot].tool
        targets = self._tool_targets(tool, *tile)
        color = ("ok" if self._fishable(*tile) else "bad") if tool[0] == "rod" else \
            "ok" if targets else preview(self.farm, self.inv, tool, *tile)
        if math.hypot(tile[0] - self.player.gx, tile[1] - self.player.gy) > TOOL_REACH and color != "info":
            color = "bad"
        self.cursor = (tile[0], tile[1], color, [t for t in targets if t != tile])

    def _mouse_to_tile(self):
        g, gfx = self.game, self.game.gfx
        win_w, win_h = glfw.get_window_size(g.window)
        cx, cy = g.input.cursor
        fx, fy = cx * gfx.width / max(win_w, 1), cy * gfx.height / max(win_h, 1)
        z = gfx.world_zoom
        camx, camy = self.camera.pixel_position
        wx, wy = camx + (fx - gfx.width / 2) / z, camy + (fy - gfx.height / 2) / z
        gx, gy = world_to_grid(wx, wy, TILE_WIDTH, TILE_HEIGHT)
        return round(gx), round(gy)

    def _front_tile(self):
        gx, gy = world_to_grid(*self.player.front_world_point(), TILE_WIDTH, TILE_HEIGHT)
        return round(gx), round(gy)

    # -- farming ---------------------------------------------------------------------------------
    def _tool_level(self, kind) -> int:
        return int(self.game.state.get(f"{kind}_level", 1))

    def _tool_targets(self, tool, x, y):
        """Tiles one use of this tool would change: an upgraded hoe or can covers 2x2, then 3x3 tiles."""
        n = self._tool_level(tool[0]) if tool in (HOE, CAN) else 1
        lo = -((n - 1) // 2)
        area = [(x + i, y + j) for j in range(lo, lo + n) for i in range(lo, lo + n)]
        return [t for t in area if tool[0] != "rod" and not self.farm.is_ripe(*t)
                and preview(self.farm, self.inv, tool, *t) == "ok"]

    def _build_hotbar(self):
        def tool(key, kind, desc, perks):
            level = self._tool_level(kind)
            perk = f"\n{perks[level]}" if level > 1 else ""
            return HotbarEntry(key, f"icon_{kind}" + (f"_{level}" if level > 1 else ""), TOOL_NAMES[kind] + TOOL_RANKS[level],
                               f"{desc}{perk}\nEnergi -{ENERGY_COST[kind]}")

        area = {2: "Sekali pakai untuk 2x2 petak.", 3: "Sekali pakai untuk 3x3 petak."}
        self.hotbar = [tool(HOE, "hoe", "Gemburkan tanah di dalam kebun.", area),
                       tool(CAN, "can", "Siram tanah agar tanaman tumbuh malam ini.", area)]
        for cid, cdef in self.crops.items():
            days = sum(cdef.stage_days)
            extra = f"\nPanen ulang tiap {cdef.regrow_days} hari." if cdef.regrow_days else ""
            self.hotbar.append(HotbarEntry(
                seed_tool(cid), f"icon_{cdef.seed}", f"Benih {cdef.name}",
                f"Tanam di tanah yang sudah dicangkul.\nSiap panen setelah {days} malam disiram.{extra}\nEnergi -{ENERGY_COST['seed']}",
                cdef.seed))
        self.hotbar.append(tool(("rod", None), "rod", "Lempar ke air, tunggu ikan menggigit, lalu tekan Spasi / klik.",
                                {2: "Ikan lebih cepat menggigit.", 3: "Ikan sangat cepat menggigit."}))

    def _on_upgrade_tool(self, kind):
        """Pak Bara forges the next level. Sets upgrade_ok for the script."""
        level = self._tool_level(kind) + 1
        ok = level <= TOOL_LEVEL_MAX and self.inv.gold >= TOOL_UPGRADE_COST[level]
        if ok:
            self.game.state.add("gold", -TOOL_UPGRADE_COST[level])
            self.game.state.set(f"{kind}_level", level)
            self._build_hotbar()
            self._sync_debt_vars()
            self.game.sfx.play("forge")
            self.toasts.add(f"{TOOL_NAMES[kind]}{TOOL_RANKS[level]} siap dipakai!", f"icon_{kind}_{level}")
        self.game.state.set("upgrade_ok", ok)

    def _tool_cost(self, tool, x, y) -> int:
        if self.farm.is_ripe(x, y):
            return 0                         # picking a ripe crop is free
        extra = DROUGHT_WATER_COST if tool[0] == "can" and self.story.drought else 0
        if extra and self.game.state.get("shared_water"):
            extra += 1                           # the well is shared: your own ration is smaller
        return ENERGY_COST.get(tool[0], 0) + extra

    def _fishable(self, x, y):
        ch = self.map.chunk_at(x, y)
        return (self.map.kind_at(x, y) == "water" and
                not (self.world.dry and ch and ch.biome in ("falls", "pond")))

    def _update_fishing(self, dt, inp, over_hud):
        cast = self.fishing
        cast[1] += dt
        if self.hotbar[self.slot].tool[0] != "rod":
            self.fishing = None
            return
        if cast[1] - dt < cast[2] <= cast[1]:
            self.game.sfx.play("bite")
            self.toasts.add("Ikan menggigit! Tekan Spasi atau klik sekarang!", "icon_rod")
        if inp.pressed("use") or (inp.clicked and not over_hud):
            if cast[2] <= cast[1] <= cast[2] + cast[3]:
                fish = self._rng.choice(FISH)
                self.inv.add(fish)
                self.game.sfx.play("catch")
                self.toasts.add(f"Dapat {self.items.name(fish)}!", f"icon_{fish}")
                wx, wy = grid_to_world(*cast[0], TILE_WIDTH, TILE_HEIGHT)
                self.particles.burst(wx, wy - self.map.lift_at(*cast[0]), (0.70, 0.88, 1.0), n=12, speed=24, life=0.6)
                self.player.show_off(fish)
                px, py = self.player.world_position
                self.particles.burst(px, py - self.player.lift - 36, PARTICLE_COLORS["harvest"], n=20, speed=34, life=0.9, up=22)
            else:
                self.game.sfx.play("miss")
                self.toasts.add("Ikan lepas. Coba lagi.")
            self.fishing = None
        elif cast[1] > cast[2] + cast[3]:
            self.fishing = None
            self.game.sfx.play("miss")
            self.toasts.add("Ikan lepas. Coba lagi.")

    def _use_tool_at(self, tile):
        x, y = tile
        if not self.map.in_bounds(x, y):
            return
        if math.hypot(x - self.player.gx, y - self.player.gy) > TOOL_REACH:
            self.toasts.add("Terlalu jauh untuk dijangkau")
            return
        if self.farm.is_ripe(x, y):
            self._begin_harvest(x, y)
            return
        entry = self.hotbar[self.slot]
        if entry.tool[0] == "rod":
            if not self._fishable(x, y):
                self.toasts.add("Lempar pancing ke air.")
                return
            if self.energy < ENERGY_COST["rod"]:
                self.hud.exhausted()
                self.game.sfx.play("miss")
                self.toasts.add("Terlalu lelah. Tidurlah dulu.", "icon_energy")
                return
            wx, wy = grid_to_world(x, y, TILE_WIDTH, TILE_HEIGHT)
            self.player.face_toward(wx, wy)
            self.player.moving = False
            self.energy -= ENERGY_COST["rod"]
            level = self._tool_level("rod")                       # a better rod: quicker bites, more time to react
            self.fishing = [(x, y), 0.0, self._rng.uniform(1.5, 3.0) / level, BITE_WINDOW + level - 1]
            self.game.sfx.play("cast")
            self.toasts.add("Menunggu ikan... Tekan Spasi / klik saat menggigit.", "icon_rod")
            return
        cost = self._tool_cost(entry.tool, x, y)
        targets = self._tool_targets(entry.tool, x, y)
        if cost and targets and self.energy < cost:
            self.hud.exhausted()
            self.game.sfx.play("miss")
            self.toasts.add("Terlalu lelah. Tidurlah dulu.", "icon_energy")
            return
        results = [use_tool(self.farm, self.inv, entry.tool, *t) for t in targets or [(x, y)]]
        res = results[0]
        if not res.ok:
            if res.message:
                self.toasts.add(res.message)
            return
        if res.kind in ("till", "water", "plant"):
            self._quest("action", len(results), kind=res.kind)
            self.game.sfx.play(res.kind)
        wx, wy = grid_to_world(x, y, TILE_WIDTH, TILE_HEIGHT)
        self.player.face_toward(wx, wy)
        self.player.start_action(entry.icon if res.kind in ("till", "water") else None)
        for t in targets:
            self.particles.burst(*grid_to_world(*t, TILE_WIDTH, TILE_HEIGHT), PARTICLE_COLORS[res.kind], n=10,
                                 up=18 if res.kind != "water" else 6, life=0.55)
        if cost:
            self.energy -= cost

    # -- harvesting (minigame) ------------------------------------------------------------------
    def _begin_harvest(self, x, y):
        g, inp = self.game, self.game.input
        crop = self.farm.plots[(x, y)].crop
        block = None if inp.held("run") else self.farm.find_block(x, y)      # hold Shift: just this one plant
        tiles = block or [(x, y)]
        mastered = (g.state.get(f"mastery_{crop}", 0) >= MASTERY_STREAK and g.state.get("mini_mode", "skip") == "skip"
                    and not inp.held("skip"))                                  # hold Ctrl: play it anyway
        if mastered:
            self._finish_harvest(tiles, crop, MiniResult(3, "", [], bonus=bool(block)), instant=True)
            return
        g.scenes.push(MinigameScene(self, crop, tiles, bool(block), lambda r: self._finish_harvest(tiles, crop, r)))

    def _finish_harvest(self, tiles, crop, res, instant=False):
        g = self.game
        cdef = self.crops[crop]
        got = 0
        giant_got = False
        for tx, ty in tiles:
            r = self.farm.harvest(tx, ty)
            if not r.ok:
                continue
            self.inv.add(r.item, 1, res.stars, giant=r.giant)
            got += 1
            giant_got |= r.giant
            wx, wy = grid_to_world(tx, ty, TILE_WIDTH, TILE_HEIGHT)
            self.particles.burst(wx, wy, PARTICLE_COLORS["harvest"], n=14, up=18, life=0.55)
            self.floaters.append([wx, wy - 18, "2x" if r.giant else "+1", f"icon_{r.item}", 0.0, theme.GOLD])
        if not got:
            return
        g.sfx.play("harvest")
        self._quest("harvest", got, crop=crop, stars=res.stars)
        if res.bonus:
            self.inv.add(cdef.produce, 1, res.stars)
            got += 1
        name = self.items.name(cdef.produce)
        label = f"+{got}  {name}  ({res.stars} bintang)"
        self.toasts.add(label, f"icon_{cdef.produce}")
        if giant_got:
            self.toasts.add("Panen raksasa! Harga jual 2x.", f"icon_{cdef.produce}")
        if res.bonus:
            self.toasts.add("Bonus panen blok!", "icon_coin")
        self.player.start_action(None)
        if not instant:
            key = f"mastery_{crop}"
            streak = g.state.get(key, 0)
            g.state.set(key, streak + 1 if res.stars == 3 else 0)
            if res.stars == 3 and streak + 1 == MASTERY_STREAK:
                self.toasts.add(f"Ahli panen {name}! Berikutnya otomatis.", "icon_" + cdef.produce)
        else:
            self.toasts.add("Ahli: panen otomatis (tahan Ctrl untuk main)", None)

    # -- quests ---------------------------------------------------------------------------------
    def _quest(self, event, amount=1, **kw):
        self._process_quests(self.quests.notify(event, amount, **kw))

    def _process_quests(self, result):
        completed, started = result
        st = self.game.state
        for q in completed:
            r = q.reward
            self.toasts.add(f"Misi selesai: {q.title}", "icon_coin")
            self.game.sfx.play("quest")
            if r.get("gold"):
                st.add("gold", r["gold"])
                self.toasts.add(f"+{fmt(r['gold'])} keping")
            for item, n in r.get("items", {}).items():
                self.inv.add(item, n)
                self.toasts.add(f"+{n}  {self.items.name(item)}", f"icon_{item}")
            if r.get("rings", 0) > int(st.get("rings_open", 1)):
                st.set("rings_open", r["rings"])
                self.toasts.add("Kabut menipis. Wilayah baru bisa dijelajahi!")
            if q.lesson:
                st.set("last_lesson", [q.title, q.lesson])
        for q in started:
            self.toasts.add(f"Misi baru: {q.title}")
        if completed:
            self._check_act()

    def _update_floaters(self, dt):
        for f in self.floaters:
            f[4] += dt
        self.floaters = [f for f in self.floaters if f[4] < 1.1]

    # -- interaction -----------------------------------------------------------------------------
    def _nearest_interactable(self):
        best, best_d = None, INTERACT_RADIUS
        level = self.map.height_at(round(self.player.gx), round(self.player.gy))
        for it in self.interactables:
            if self.map.height_at(round(it.gx), round(it.gy)) != level:
                continue                     # no talking through a cliff
            if it.owner is not None and getattr(it.owner, "hidden", False):
                continue
            d = math.hypot(it.gx - self.player.gx, it.gy - self.player.gy)
            if it.script == "@pet":
                d += 0.9                     # people and things come before the cat that walked in between
            if d < best_d:
                best, best_d = it, d
        return best

    def _offer_gift(self, npc):
        self.player.moving = False
        self.player.face_toward(*npc.world_position)
        npc.face_toward(*self.player.world_position)
        self.game.state.set("gift_to", npc.id)
        self.game.scenes.push(VNScene("gift", label=npc.id))

    def _interact(self, it):
        self.player.moving = False
        self.player.face_toward(*grid_to_world(it.gx, it.gy, TILE_WIDTH, TILE_HEIGHT))
        if it.npc:
            it.npc.face_toward(*self.player.world_position)
        self._sync_debt_vars()
        if it.script == "@sit":
            from scenes.sit import SitScene
            if self.map.height_at(round(it.gx), round(it.gy)):       # only a hilltop bench counts as "the view"
                self._quest("sit")
            self.game.scenes.push(SitScene(self, it))
            return
        if it.script == "@pet":
            it.owner.pet()
            self.game.sfx.play("pet")
            wx, wy = grid_to_world(it.gx, it.gy, TILE_WIDTH, TILE_HEIGHT)
            self.particles.burst(wx, wy - 12, (1.0, 0.55, 0.65), n=8, speed=16, life=0.7, up=26)
            self.toasts.add("Si Belang mengibaskan ekor. Dia mau ikut!" if it.owner.kind == "dog" else "Jahe mendengkur senang.")
            return
        if it.script == "@gift":
            self._pick_up_gift(it)
            return
        if it.script == "@catch":
            self.critters.remove(it.owner)
            self.interactables.remove(it)
            n = self.game.state.add("chickens_caught", 1)
            self.game.sfx.play("pet")
            wx, wy = grid_to_world(it.gx, it.gy, TILE_WIDTH, TILE_HEIGHT)
            self.particles.burst(wx, wy - 6, (1.0, 1.0, 1.0), n=14, speed=30, life=0.6, up=26)
            self.toasts.add(f"Ayam tertangkap! ({min(n, 3)}/3)")
            self.focus = None
            return
        if it.npc:
            script = self.storyline.talk_script(it.npc.id)
            if script:                                   # the story has something to say through this person
                beat = self.storyline.current
                self.game.scenes.push(VNScene(script, on_finish=lambda b=beat: self._beat_talked(b)))
                return
        self.game.scenes.push(VNScene(it.script))

    # -- sleeping / day cycle ----------------------------------------------------------------------
    def _begin_sleep(self, forced):
        if not self.sleep:
            self.fishing = None
            self.game.sfx.play("sleep")
            self.sleep = {"phase": "out", "t": 0.0, "forced": forced, "report": ""}

    def _update_sleep(self, dt):
        s = self.sleep
        s["t"] += dt
        if s["phase"] == "out" and s["t"] >= 0.9:
            self._end_day(s)
            s["phase"], s["t"] = "hold", 0.0
        elif s["phase"] == "hold" and s["t"] >= 2.6:
            s["phase"], s["t"] = "in", 0.0
        elif s["phase"] == "in" and s["t"] >= 0.9:
            self.sleep = None
            self.banner = (f"HARI {self.game.clock.day_of_season}", self.game.clock.full_label, 0.0)
            if self._visit:
                self._cutscenes.append(self._start_visit)

    def _end_day(self, s):
        grown = self.farm.end_day()
        self.game.clock.next_day()
        self.energy = FAINT_ENERGY if s["forced"] else ENERGY_MAX
        self.player.gx, self.player.gy = float(self.map.spawn[0]), float(self.map.spawn[1])
        self.player.facing = "down"
        self.camera.snap_to(*self.player.world_position)
        clock = self.game.clock
        if clock.day > 1 and (clock.day - 1) % DAYS_PER_SEASON == 0:      # a new season begins
            self._visit = self.debt.new_season()
            if self._visit and self._visit.get("missed"):
                self.game.state.add("debt_missed_total", 1)
        self._check_act(new_day=True)
        self._start_day()
        for npc in self.npcs:
            npc.snap(self.game.clock.minutes)
        self._place_gifts(self.map.chunks.values())
        self._update_story(new_day=True)             # event days begin when you wake up
        self.save_game(auto=True)
        s["report"] = (f"{grown} tanaman tumbuh semalam." if grown else
                       "Tanamanmu tidak tumbuh. Ingat menyiramnya sebelum tidur." if self.farm.plots_with_crops() else "")

    def _start_visit(self):
        v, st = self._visit, self.game.state
        self._visit = None
        self._sync_debt_vars()
        st.set("col_missed", v["missed"])
        st.set("col_grace", v.get("grace", False))
        st.set("t_interest", fmt(v["interest"]))
        st.set("t_fee", fmt(v["fee"]))
        st.set("t_short", fmt(v["shortfall"]))
        self.game.scenes.push(VNScene("penagih"))

    def save_game(self, auto=False) -> bool:
        try:
            self.game.saves.save(make_snapshot(self.game, self))
        except OSError:
            self.toasts.add("Gagal menyimpan permainan")
            return False
        self.toasts.add("Tersimpan otomatis" if auto else "Permainan tersimpan")
        return True

    # -- draw --------------------------------------------------------------------------------------
    def draw(self, gfx):
        g = self.game
        entities = [self.player, *self.npcs, *self.critters, *self.ground_gifts]
        gfx.lights = self._lights()
        gfx.env = self.atmo.environment()
        self.world.draw(gfx, self.camera, self.time, entities, self.atmo.tint(g.clock.tint()), self.cursor,
                        self.particles, self.atmo, player=self.player)
        if self.fishing:
            self._draw_fishing(gfx)
        gfx.lights = []

        gfx.view_ui()
        self.atmo.draw_screen(gfx)
        if self.cinematic:
            return
        batch, font = gfx.batch, g.font
        ui_w, ui_h = gfx.ui_size
        active = g.scenes.top is self and not self.sleep
        counts = {e.item: self.inv.count(e.item) for e in self.hotbar if e.item}
        mouse = g.mouse_ui() if g.input.cursor_seen else (-999, -999)
        hint = clamp01((HINT_SECONDS - self.time) / 3.0) * clamp01(self.time / 1.0)
        self.hud.draw(gfx, font, g.atlas, clock=g.clock, energy=self.energy, energy_max=ENERGY_MAX, hotbar=self.hotbar,
                      selected=self.slot, counts=counts, mouse=mouse, hint_alpha=hint * (1.0 if active else 0.0))
        if active:
            draw_tracker(gfx, font, g.atlas, self, g.clock.minutes)
            if self.fishing:
                waiting = self.fishing[1] < self.fishing[2]
                theme.text_centered(font, batch, "Menunggu ikan..." if waiting else "Ikan menggigit! Spasi / klik!",
                                    ui_w / 2, ui_h / 2 + 65, theme.UI, theme.CREAM if waiting else theme.GOLD)
            self._draw_marker(gfx)
        if active and self.focus:
            self._draw_prompt(gfx, self.focus)
        self._draw_floaters(gfx)
        self.toasts.draw(batch, font, g.atlas, ui_h, ui_h - (150 if hint > 0.01 else 24))
        if active:
            self._draw_banner(batch, font, ui_w, ui_h)
        if active and g.input.cursor_seen:
            self.hud.tooltip(gfx, font, self.hotbar, counts, mouse, self.energy, ENERGY_MAX)
        if self.sleep:
            self._draw_sleep(batch, font, ui_w, ui_h)

    def _draw_fishing(self, gfx):
        batch, atlas = gfx.batch, self.game.atlas
        wx, wy = self.player.world_position
        wy -= self.player.lift
        bx, by = grid_to_world(*self.fishing[0], TILE_WIDTH, TILE_HEIGHT)
        by -= self.map.lift_at(*self.fishing[0])
        left = bx < wx
        hand_x, hand_y = wx + (-5 if left else 5), wy - 12
        tip_x, tip_y = hand_x + (-18 if left else 18), hand_y - 22
        bob_y = by - 3 + math.sin(self.time * 5) * (2 if self.fishing[1] >= self.fishing[2] else 1)
        top, bottom = ((tip_x, tip_y), (bx, bob_y)) if tip_y < bob_y else ((bx, bob_y), (tip_x, tip_y))
        batch.quad(atlas.white, bottom[0], top[1], 1, max(1, bottom[1] - top[1]), (0.94, 0.93, 0.83, 0.75),
                   shear=top[0] - bottom[0])
        batch.sprite(atlas["rod_cast"], round(hand_x), round(hand_y), flip_x=left)
        batch.sprite(atlas["bobber"], round(bx), round(bob_y))

    def _world_to_ui(self, gfx, wx, wy):
        dx, dy = self.camera.world_to_view(wx, wy)
        z = gfx.world_zoom / gfx.ui_zoom
        ui_w, ui_h = gfx.ui_size
        return ui_w / 2 + dx * z, ui_h / 2 + dy * z

    def _draw_marker(self, gfx):
        """The story compass: a bobbing '!' over the target, or an arrow on the screen edge pointing to it."""
        tgt = self._story_target()
        if not tgt:
            return
        batch, font, atlas = gfx.batch, self.game.font, self.game.atlas
        ui_w, ui_h = gfx.ui_size
        sx, sy = self._world_to_ui(gfx, tgt[0], tgt[1] - tgt[2])
        if 60 < sx < ui_w - 60 and 96 < sy < ui_h - 140:
            mark = atlas["ui_marker"]
            bob = abs(math.sin(self.time * 3.2)) * 10
            batch.quad(mark, sx - mark.w * 1.5, sy - mark.h * 3 - bob, mark.w * 3, mark.h * 3)
            return
        cx, cy = ui_w / 2, ui_h / 2
        dx, dy = sx - cx, sy - cy
        k = min((cx - 70) / max(abs(dx), 1e-3), (cy - 150) / max(abs(dy), 1e-3))
        ex, ey = cx + dx * k, cy + dy * k
        idx = round(math.degrees(math.atan2(dy, dx)) / 45.0) % 8
        arrow = atlas[f"ui_arrow_{idx}"]
        pulse = 3.0 + 0.25 * math.sin(self.time * 5)
        batch.quad(arrow, ex - arrow.w * pulse / 2, ey - arrow.h * pulse / 2, arrow.w * pulse, arrow.h * pulse)
        px, py = self.player.world_position
        steps = int(math.hypot(tgt[0] - px, (tgt[1] - py) * 2) / 16)
        theme.text_centered(font, batch, f"{steps} langkah", ex, ey + 34, theme.SMALL, theme.GOLD)

    def _draw_floaters(self, gfx):
        batch, font, atlas = gfx.batch, self.game.font, self.game.atlas
        for wx, wy, text, icon, age, color in self.floaters:
            sx, sy = self._world_to_ui(gfx, wx, wy)
            rise = ease_out_cubic(age / 0.9) * 46
            a = clamp01((1.1 - age) / 0.4)
            pop = ease_out_back(age / 0.2)
            region = atlas[icon]
            sz = 32 * min(1.2, max(0.2, pop))
            batch.quad(region, sx - sz - 2, sy - rise - sz / 2, sz, sz, (1, 1, 1, a))
            theme.text(font, batch, text, sx + 2, sy - rise - 12, theme.UI, color, a)

    def _draw_prompt(self, gfx, it):
        batch, font, atlas = gfx.batch, self.game.font, self.game.atlas
        wx, wy = grid_to_world(it.gx, it.gy, TILE_WIDTH, TILE_HEIGHT)
        sx, sy = self._world_to_ui(gfx, wx, wy - it.lift)
        pop = ease_out_back(self._prompt_t / 0.28)
        a = clamp01(self._prompt_t / 0.12)
        bob = math.sin(self.time * 4) * 3 + (1 - pop) * 22
        keys = [("E", it.prompt)] + ([("F", "Beri kado")] if self._can_gift(it) else [])
        w = sum(font.measure(label, theme.UI) + 72 for _key, label in keys) + 22
        h = 57
        x, y = sx - w / 2, sy - 74 + bob
        theme.panel(batch, x, y, w, h, a, kind="paper")
        tail = atlas["ui_tail"]
        batch.quad(tail, sx - tail.w * 1.5, y + h - 6, tail.w * 3, tail.h * 3, (1, 1, 1, a))
        for key, label in keys:
            nine(batch, "ui_keycap", x + 16, y + 10, 36, 36, (1, 1, 1, a))
            theme.ink(font, batch, key, x + 16 + 18 - font.measure(key, theme.UI) / 2, y + 15, theme.UI, theme.INK, a)
            theme.ink(font, batch, label, x + 62, y + 16, theme.UI, theme.INK, a)
            x += font.measure(label, theme.UI) + 72

    def _draw_banner(self, batch, font, ui_w, ui_h):
        if not self.banner:
            return
        title, subtitle, age = self.banner
        drop = ease_out_back(age / 0.7) if age < 3.2 else 1 - ease_out_cubic((age - 3.2) / 0.8)
        w = max(font.measure(title, theme.BODY), font.measure(subtitle, theme.UI)) + 120
        x, y = (ui_w - w) / 2, -130 + drop * 150
        theme.panel(batch, x, y, w, 120, 1.0)
        theme.text_centered(font, batch, title, ui_w / 2, y + 26, theme.BODY, theme.CREAM)
        batch.rect(ui_w / 2 - 60, y + 68, 120, 3, (*theme.GOLD, 1))
        theme.text_centered(font, batch, subtitle, ui_w / 2, y + 78, theme.SMALL + 4, theme.GOLD)

    def _draw_sleep(self, batch, font, ui_w, ui_h):
        s = self.sleep
        if s["phase"] == "out":
            a = min(1.0, s["t"] / 0.9)
        elif s["phase"] == "hold":
            a = 1.0
        else:
            a = max(0.0, 1.0 - s["t"] / 0.9)
        batch.rect(0, 0, ui_w, ui_h, (0.03, 0.03, 0.07, a))
        if s["phase"] == "hold":
            clock = self.game.clock
            fade = min(1.0, s["t"] / 0.5, (2.6 - s["t"]) / 0.5)
            head = "Kau tertidur karena kelelahan..." if s["forced"] else "Selamat pagi."
            theme.text_centered(font, batch, head, ui_w / 2, ui_h * 0.34, theme.UI, theme.DIM, fade)
            theme.text_centered(font, batch, f"HARI {clock.day_of_season}", ui_w / 2, ui_h * 0.42, theme.TITLE, theme.CREAM, fade)
            theme.text_centered(font, batch, clock.full_label, ui_w / 2, ui_h * 0.42 + 72, theme.UI, theme.GOLD, fade)
            if s["report"]:
                theme.text_centered(font, batch, s["report"], ui_w / 2, ui_h * 0.68, theme.UI, theme.LEAF, fade)
