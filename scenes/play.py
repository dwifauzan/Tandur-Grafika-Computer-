"""PlayScene: the farm. Walk, farm, talk, sleep, repeat."""
from __future__ import annotations

import math
import random

import glfw

from config import (
    ASSETS, CAMERA_SMOOTHING, ENERGY_COST, ENERGY_MAX, FAINT_ENERGY, INTERACT_RADIUS, MASTERY_STREAK, OBJECT_LIMITS,
    START_MAP,
    TILE_HEIGHT, TILE_WIDTH, TOOL_REACH,
)
from core.clock import DAYS_PER_SEASON
from core.debt import INSTALLMENT, Debt
from core.items import Inventory, ItemDB
from core.knowledge import Journal
from core.quests import QuestLog
from core.save import make_snapshot
from core.scene import Scene
from engine.camera import Camera
from engine.iso import grid_to_world, world_to_grid
from engine.particles import Particles
from minigames.logic import MiniResult
from entities.critter import Chicken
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
from world.chunks import ChunkWorld
from world.farm import CAN, HOE, FarmField, load_crops, preview, seed_tool, use_tool
from world.tilemap import TileMap, load_object_defs
from world.world_renderer import WorldRenderer

MOUSE_IDLE_SECONDS = 3.0     # after this long without mouse movement the cursor follows the player's facing
HINT_SECONDS = 30.0          # controls reminder fades away after this long
PARTICLE_COLORS = {"till": (0.50, 0.34, 0.20), "water": (0.52, 0.78, 0.96),
                   "plant": (0.50, 0.80, 0.40), "harvest": (1.0, 0.90, 0.40)}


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
        self.inv = Inventory(g.state, self.items)
        self.journal = Journal(ASSETS / "data" / "facts.json", g.state)
        self.debt = Debt(g.state)
        self.quests = QuestLog(ASSETS / "data" / "quests.json", g.state)
        self._want_quests = False
        self._visit = None                # season report waiting to be told by Pak Rentenir
        g.state.vars.setdefault("mini_mode", "skip")      # 'skip': mastered crops harvest instantly; 'always': always play

        self.player = Player(*self.map.spawn)
        self.npcs, self.interactables, self.critters = [], [], []
        self._rng = random.Random(11)
        self._spawn_entities(self.map.entities)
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

        self.hotbar = [
            HotbarEntry(HOE, "icon_hoe", "Cangkul", f"Gemburkan tanah di dalam kebun.\nEnergi -{ENERGY_COST['hoe']}"),
            HotbarEntry(CAN, "icon_can", "Penyiram", f"Siram tanah agar tanaman tumbuh malam ini.\nEnergi -{ENERGY_COST['can']}"),
        ]
        for cid, cdef in self.crops.items():
            days = sum(cdef.stage_days)
            extra = f"\nPanen ulang tiap {cdef.regrow_days} hari." if cdef.regrow_days else ""
            self.hotbar.append(HotbarEntry(
                seed_tool(cid), f"icon_{cdef.seed}", f"Benih {cdef.name}",
                f"Tanam di tanah yang sudah dicangkul.\nSiap panen setelah {days} malam disiram.{extra}\nEnergi -{ENERGY_COST['seed']}",
                cdef.seed))
        self.slot = 0

        self.camera = Camera()
        self.camera.bounds = None                 # the world has no edge
        self.camera.snap_to(*self.player.world_position)
        self.toasts = ToastQueue()
        self.particles = Particles()
        self.hud = Hud()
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
        if not g.state.get("intro_done"):
            g.scenes.push(VNScene("intro"))

    def _spawn_entities(self, entities):
        for e in entities:
            if e["type"] == "npc":
                npc = NPC(e)
                self.npcs.append(npc)
                self.interactables.append(Interactable(npc.id, npc.gx, npc.gy, npc.script, npc.prompt, npc, lift=50))
            elif e["type"] == "interact":
                self.interactables.append(Interactable(e["id"], e["x"], e["y"], e["script"], e.get("prompt", "Periksa")))
            elif e["type"] == "critter":
                for _ in range(e.get("count", 1)):
                    gx, gy = e["x"] + self._rng.uniform(-1, 1), e["y"] + self._rng.uniform(-1, 1)
                    if self.map.is_walkable(gx, gy):
                        self.critters.append(Chicken(gx, gy, e.get("radius", 3.0), self._rng.randint(0, 9999)))

    def _update_world(self, dt):
        g = self.game
        started, locked = self.map.update(self.player.gx, self.player.gy, dt, int(g.state.get("rings_open", 1)))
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
        return {"give_item": self._on_give_item, "sell_all": self._on_sell_all, "sleep": self._on_sleep,
                "pay_debt": self._on_pay_debt, "open_quests": self._on_open_quests}

    def on_exit(self):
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
        self.toasts.add(f"+{amount}  {self.items.name(item_id)}", f"icon_{item_id}")

    def _on_sell_all(self):
        total = self.inv.sell_all_produce()
        self.game.state.set("last_sale", total)
        if total:
            self._quest("earn", total)
        self.toasts.add(f"Terjual! +{total} keping" if total else "Belum ada hasil panen untuk dijual",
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
        st.set("chapter", int(st.get("rings_open", 1)))     # story chapter = how far the valley has opened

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
        if self.sleep:
            self._update_sleep(dt)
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

        if g.clock.update(dt):
            self._begin_sleep(forced=True)
        if not self._intro_banner_done and g.state.get("intro_done"):
            self._intro_banner_done = True
            self.banner = (self.map.name.upper(), g.clock.date_label, 0.0)
        if self.banner:
            t, s, age = self.banner
            self.banner = (t, s, age + dt) if age < 4.0 else None

        self.player.update(dt, inp, self.map)
        self._update_world(dt)
        for npc in self.npcs:
            npc.update(dt)
        for critter in self.critters:
            critter.update(dt, self.map)

        mx, my = g.mouse_ui()
        over_hud = inp.cursor_seen and self.hud.over_ui(mx, my, w, h, len(self.hotbar))
        self._update_hotbar(inp, (mx, my), (w, h))
        self._update_cursor(inp, over_hud)
        self.focus = self._nearest_interactable()
        fid = self.focus.id if self.focus else None
        if fid != self._prompt_id:
            self._prompt_id, self._prompt_t = fid, 0.0
        self._prompt_t += dt
        if self.focus and inp.pressed("interact"):
            self._interact(self.focus)
        elif not self.player.acting:
            if inp.clicked and not over_hud and self._mouse_active() and self.cursor:
                self._use_tool_at(self.cursor[:2])
            elif inp.pressed("use"):
                self._use_tool_at(self._front_tile())

        self.camera.follow(*self.player.world_position, CAMERA_SMOOTHING, dt)
        self.camera.clamp(*g.gfx.world_view_size)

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
        if inp.scroll:
            self.slot = (self.slot - inp.scroll) % n
        if inp.clicked and inp.cursor_seen:
            i = self.hud.slot_at(*mouse, *size, n)
            if i is not None:
                self.slot = i

    def _mouse_active(self):
        return self.time - self._mouse_time < MOUSE_IDLE_SECONDS

    def _update_cursor(self, inp, over_hud):
        if inp.cursor != self._last_cursor:
            self._last_cursor, self._mouse_time = inp.cursor, self.time
        tile = self._mouse_to_tile() if (self._mouse_active() and not over_hud) else self._front_tile()
        if tile is None or not self.map.in_bounds(*tile):
            self.cursor = None
            return
        tool = self.hotbar[self.slot].tool
        color = preview(self.farm, self.inv, tool, *tile)
        if math.hypot(tile[0] - self.player.gx, tile[1] - self.player.gy) > TOOL_REACH and color != "info":
            color = "bad"
        self.cursor = (tile[0], tile[1], color)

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
    def _tool_cost(self, tool, x, y) -> int:
        if self.farm.is_ripe(x, y):
            return 0                         # picking a ripe crop is free
        return ENERGY_COST.get(tool[0], 0)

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
        cost = self._tool_cost(entry.tool, x, y)
        if cost and preview(self.farm, self.inv, entry.tool, x, y) == "ok" and self.energy < cost:
            self.hud.exhausted()
            self.toasts.add("Terlalu lelah. Tidurlah dulu.", "icon_energy")
            return
        res = use_tool(self.farm, self.inv, entry.tool, x, y)
        if not res.ok:
            if res.message:
                self.toasts.add(res.message)
            return
        if res.kind in ("till", "water", "plant"):
            self._quest("action", kind=res.kind)
        wx, wy = grid_to_world(x, y, TILE_WIDTH, TILE_HEIGHT)
        self.player.face_toward(wx, wy)
        self.player.start_action(entry.icon if res.kind in ("till", "water") else None)
        self.particles.burst(wx, wy, PARTICLE_COLORS[res.kind], n=10 if res.kind != "harvest" else 18,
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
        for tx, ty in tiles:
            r = self.farm.harvest(tx, ty)
            if not r.ok:
                continue
            self.inv.add(r.item, 1, res.stars)
            got += 1
            wx, wy = grid_to_world(tx, ty, TILE_WIDTH, TILE_HEIGHT)
            self.particles.burst(wx, wy, PARTICLE_COLORS["harvest"], n=14, up=18, life=0.55)
            self.floaters.append([wx, wy - 18, "+1", f"icon_{r.item}", 0.0, theme.GOLD])
        if not got:
            return
        self._quest("harvest", got, crop=crop, stars=res.stars)
        if res.bonus:
            self.inv.add(cdef.produce, 1, res.stars)
            got += 1
        name = self.items.name(cdef.produce)
        label = f"+{got}  {name}  ({res.stars} bintang)"
        self.toasts.add(label, f"icon_{cdef.produce}")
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

    def _update_floaters(self, dt):
        for f in self.floaters:
            f[4] += dt
        self.floaters = [f for f in self.floaters if f[4] < 1.1]

    # -- interaction -----------------------------------------------------------------------------
    def _nearest_interactable(self):
        best, best_d = None, INTERACT_RADIUS
        for it in self.interactables:
            d = math.hypot(it.gx - self.player.gx, it.gy - self.player.gy)
            if d < best_d:
                best, best_d = it, d
        return best

    def _interact(self, it):
        self.player.moving = False
        self.player.face_toward(*grid_to_world(it.gx, it.gy, TILE_WIDTH, TILE_HEIGHT))
        if it.npc:
            it.npc.face_toward(*self.player.world_position)
        self._sync_debt_vars()
        self.game.scenes.push(VNScene(it.script))

    # -- sleeping / day cycle ----------------------------------------------------------------------
    def _begin_sleep(self, forced):
        if not self.sleep:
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
                self._start_visit()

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
        entities = [self.player, *self.npcs, *self.critters]
        self.world.draw(gfx, self.camera, self.time, entities, g.clock.tint(), self.cursor, self.particles)

        gfx.view_ui()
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

    def _world_to_ui(self, gfx, wx, wy):
        dx, dy = self.camera.world_to_view(wx, wy)
        z = gfx.world_zoom / gfx.ui_zoom
        ui_w, ui_h = gfx.ui_size
        return ui_w / 2 + dx * z, ui_h / 2 + dy * z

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
        w = font.measure(it.prompt, theme.UI) + 36 + 36 + 22
        h = 57
        x, y = sx - w / 2, sy - 74 + bob
        theme.panel(batch, x, y, w, h, a, kind="paper")
        tail = atlas["ui_tail"]
        batch.quad(tail, sx - tail.w * 1.5, y + h - 6, tail.w * 3, tail.h * 3, (1, 1, 1, a))
        nine(batch, "ui_keycap", x + 16, y + 10, 36, 36, (1, 1, 1, a))
        theme.ink(font, batch, "E", x + 16 + 18 - font.measure("E", theme.UI) / 2, y + 15, theme.UI, theme.INK, a)
        theme.ink(font, batch, it.prompt, x + 62, y + 16, theme.UI, theme.INK, a)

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
