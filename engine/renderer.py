import math

from OpenGL.GL import (
    GL_BLEND, GL_CLAMP_TO_EDGE, GL_COLOR, GL_COLOR_ATTACHMENT0, GL_COLOR_ATTACHMENT1, GL_COLOR_BUFFER_BIT,
    GL_FLOAT, GL_FRAMEBUFFER, GL_FRAMEBUFFER_COMPLETE, GL_LINEAR, GL_NEAREST, GL_ONE_MINUS_SRC_ALPHA, GL_RGBA,
    GL_RGBA16F, GL_SRC_ALPHA, GL_TEXTURE0, GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_TEXTURE_MIN_FILTER,
    GL_TEXTURE_WRAP_S, GL_TEXTURE_WRAP_T, GL_TRIANGLES,
    glActiveTexture, glBindFramebuffer, glBindTexture, glBindVertexArray, glBlendFunc, glCheckFramebufferStatus,
    glClear, glClearBufferfv, glClearColor, glDeleteFramebuffers, glDeleteProgram, glDeleteTextures,
    glDeleteVertexArrays, glDisable, glDrawArrays, glDrawBuffers, glEnable, glFramebufferTexture2D,
    glGenFramebuffers, glGenTextures, glGenVertexArrays, glGetUniformLocation, glTexImage2D, glTexParameteri,
    glUniform1f, glUniform1i, glUniform2f, glUniform3f, glUniform3fv, glUniform4f, glUniform4fv, glUseProgram,
    glViewport,
)

from config import UI_VIRTUAL_HEIGHT, WORLD_VIEW_HEIGHT
from engine.batch import SpriteBatch
from engine.shader import create_post_programs, create_program

MAX_LIGHTS = 24             # must match the shader


def _linear(c):
    return tuple(max(v, 0.0) ** 2.2 for v in c)


class _Target:
    """A framebuffer with one or more RGBA16F colour textures."""

    def __init__(self, w, h, count=1, filters=None):
        self.w, self.h = w, h
        self.fbo = glGenFramebuffers(1)
        self.textures = []
        glBindFramebuffer(GL_FRAMEBUFFER, self.fbo)
        for i in range(count):
            tex = glGenTextures(1)
            glBindTexture(GL_TEXTURE_2D, tex)
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA16F, w, h, 0, GL_RGBA, GL_FLOAT, None)
            f = (filters or [GL_NEAREST] * count)[i]
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, f)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, f)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
            glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0 + i, GL_TEXTURE_2D, tex, 0)
            self.textures.append(tex)
        self.buffers = [GL_COLOR_ATTACHMENT0 + i for i in range(count)]
        glDrawBuffers(count, self.buffers)
        if glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE:
            raise RuntimeError("Post-processing framebuffer is incomplete")
        glBindTexture(GL_TEXTURE_2D, 0)
        glBindFramebuffer(GL_FRAMEBUFFER, 0)

    def bind(self):
        glBindFramebuffer(GL_FRAMEBUFFER, self.fbo)
        glViewport(0, 0, self.w, self.h)

    def destroy(self):
        glDeleteTextures(len(self.textures), self.textures)
        glDeleteFramebuffers(1, [self.fbo])


class Renderer:
    """Owns the shaders, the sprite batch, and the two view modes (world / UI).

    The world view draws into an HDR scene + G-buffer; the first UI view (or end_frame) after it runs the post
    chain (engine/shader.py) onto the screen, so the UI itself is never shadowed, fogged or tone mapped.
    """

    def __init__(self):
        self.program = None
        self.atlas = None
        self.batch = None
        self.width = 1
        self.height = 1
        self.zoom_step = 0          # the player's zoom: whole steps in (+) or out (-) from the normal size
        self.clear_color = (0.09, 0.14, 0.17, 1.0)
        # Lighting environment for the world, set by the scene each frame (see Atmosphere.environment).
        self.env = {"sun_dir": (0.0, 0.0, 1.0), "sun_color": (1.0, 1.0, 1.0), "sun": 0.0, "shadow": 0.0, "soft": 0.08,
                    "sss": 0.0, "fog": (0.0, 28.0, 0.0, 0.0), "fog_color": (0.8, 0.85, 0.9), "time": 0.0,
                    "leaf": (0.5, 0.8, 0.4, 0.0), "ground": ((0.88, 0.93, 1.03), (1.08, 1.05, 0.90)), "snow": 0.0}
        self.ao_strength = 0.75
        self.exposure = 1.0
        self.filmic = 0.5           # ACES blended with a plain curve: softer contrast, art's darks kept
        self.bloom_strength = 0.5
        self.bloom_threshold = 1.1
        self.emissive = 3.0

    def initialize(self, atlas):
        self.program = create_program()
        self.post = create_post_programs()
        self.atlas = atlas
        self.batch = SpriteBatch(atlas)
        self._uloc = {}
        self._loc = {n: glGetUniformLocation(self.program, n)
                     for n in ("u_camera", "u_screen", "u_zoom", "u_tint", "u_tex", "u_light_count", "u_lights",
                               "u_light_colors", "u_pixel", "u_world", "u_time", "u_sun", "u_sss", "u_emissive", "u_leaf", "u_ground_a",
                               "u_ground_b", "u_snow")}
        self.lights = []          # [(x, y, radius, intensity, (r, g, b))] in world pixels, set by the scene
        self._empty_vao = glGenVertexArrays(1)
        self._targets = None
        self._world_open = False
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    # -- sizing --------------------------------------------------------------
    def resize(self, width, height):
        self.width = max(width, 1)
        self.height = max(height, 1)
        glViewport(0, 0, self.width, self.height)
        self._drop_targets()

    @property
    def world_zoom(self) -> int:
        """Whole numbers only, so pixel art stays crisp; from half to twice the normal size."""
        base = max(1, self.height // WORLD_VIEW_HEIGHT)
        return min(max(base + self.zoom_step, (base + 1) // 2), base * 2)

    def set_zoom_step(self, step) -> int:
        """Returns the step actually used after limiting it to the allowed range."""
        before, self.zoom_step = self.world_zoom, step
        self.zoom_step = self.world_zoom - max(1, self.height // WORLD_VIEW_HEIGHT)
        if self.world_zoom != before:
            self._drop_targets()            # the light buffers have one texel per art pixel
        return self.zoom_step

    @property
    def world_view_size(self):
        z = self.world_zoom
        return self.width / z, self.height / z

    @property
    def ui_zoom(self) -> float:
        return self.height / UI_VIRTUAL_HEIGHT

    @property
    def ui_size(self):
        return self.width / self.ui_zoom, float(UI_VIRTUAL_HEIGHT)

    def _ensure_targets(self):
        if self._targets:
            return self._targets
        z = self.world_zoom
        lw, lh = math.ceil(self.width / z) + 2, math.ceil(self.height / z) + 2      # one texel per art pixel
        bw, bh = max(lw // 2, 1), max(lh // 2, 1)
        self._targets = {
            "scene": _Target(self.width, self.height, 2, [GL_LINEAR, GL_NEAREST]),  # colour, G-buffer
            "light": _Target(lw, lh, 2),                                             # AO + sun, fog
            "bloom_a": _Target(bw, bh, 1, [GL_LINEAR]),
            "bloom_b": _Target(bw, bh, 1, [GL_LINEAR]),
        }
        return self._targets

    def _drop_targets(self):
        if self._targets:
            for t in self._targets.values():
                t.destroy()
        self._targets = None

    # -- frame ---------------------------------------------------------------
    def begin_frame(self):
        glBindFramebuffer(GL_FRAMEBUFFER, 0)
        glViewport(0, 0, self.width, self.height)
        glClearColor(*self.clear_color)
        glClear(GL_COLOR_BUFFER_BIT)
        self._world_open = False
        self._use_sprites()
        glUniform2f(self._loc["u_screen"], self.width, self.height)
        self.batch.clear()

    def _use_sprites(self):
        glUseProgram(self.program)
        glActiveTexture(GL_TEXTURE0)
        self.atlas.bind()
        glUniform1i(self._loc["u_tex"], 0)

    def _set_view(self, cx, cy, zoom, tint, lights=(), world=False):
        self.batch.flush()  # anything queued belongs to the previous view
        glUniform2f(self._loc["u_camera"], cx, cy)
        glUniform1f(self._loc["u_zoom"], zoom)
        glUniform4f(self._loc["u_tint"], *tint)
        glUniform1i(self._loc["u_world"], 1 if world else 0)
        self._upload_lights(self._loc, lights)

    def _upload_lights(self, loc, lights):
        """Point lights for the fragment shader (see engine/shader.py). Only the nearest MAX_LIGHTS count."""
        lights = list(lights)[:MAX_LIGHTS]
        glUniform1i(loc["u_light_count"], len(lights))
        if "u_pixel" in loc:
            glUniform1f(loc["u_pixel"], 1.0)
        if lights:
            glUniform4fv(loc["u_lights"], len(lights), [v for l in lights for v in l[:4]])
            glUniform3fv(loc["u_light_colors"], len(lights), [v for l in lights for v in l[4]])

    def view_world(self, camera, tint=(1.0, 1.0, 1.0, 1.0)):
        vw, vh = self.world_view_size
        camera.clamp(vw, vh)
        cx, cy = camera.pixel_position
        vw, vh = vw / 2 + 120, vh / 2 + 120
        near = [l for l in self.lights if abs(l[0] - cx) < vw + l[2] and abs(l[1] - cy) < vh + l[2]]
        near.sort(key=lambda l: abs(l[0] - cx) + abs(l[1] - cy))
        if not self._world_open:
            self._open_world(cx, cy, near, tint)
        self._set_view(cx, cy, self.world_zoom, tint, near, world=True)
        return cx, cy

    def _open_world(self, cx, cy, lights, tint):
        self.batch.flush()
        scene = self._ensure_targets()["scene"]
        glActiveTexture(GL_TEXTURE0)
        self.atlas.bind()                      # creating targets unbinds unit 0
        scene.bind()
        glClearBufferfv(GL_COLOR, 0, (*_linear(self.clear_color[:3]), 1.0))
        glClearBufferfv(GL_COLOR, 1, (0.0, 0.0, 0.0, 0.0))
        self._world_open = True
        self._frame = {"cam": (cx, cy), "lights": lights[:MAX_LIGHTS], "tint": tint}
        e = self.env
        glUniform1f(self._loc["u_time"], e["time"])
        glUniform4f(self._loc["u_sun"], *_linear(e["sun_color"]), e["sun"])
        glUniform1f(self._loc["u_sss"], e["sss"])
        glUniform1f(self._loc["u_emissive"], self.emissive)
        glUniform4f(self._loc["u_leaf"], *e["leaf"])
        glUniform3f(self._loc["u_ground_a"], *e["ground"][0])
        glUniform3f(self._loc["u_ground_b"], *e["ground"][1])
        glUniform1f(self._loc["u_snow"], e["snow"])

    def view_ui(self, tint=(1.0, 1.0, 1.0, 1.0)):
        if self._world_open:
            self._resolve_world()
        w, h = self.ui_size
        self._set_view(w / 2, h / 2, self.ui_zoom, tint)

    def draw_mesh(self, mesh):
        self.batch.flush()
        mesh.draw()

    def end_frame(self):
        self.batch.flush()
        if self._world_open:
            self._resolve_world()
        glUseProgram(0)

    # -- post-processing -------------------------------------------------------
    def _u(self, prog, name):
        key = (prog, name)
        if key not in self._uloc:
            self._uloc[key] = glGetUniformLocation(prog, name)
        return self._uloc[key]

    def _pass(self, name, target, textures, **uniforms):
        """Draw one fullscreen triangle with program `name` into `target` (None = screen)."""
        prog = self.post[name]
        glUseProgram(prog)
        if target:
            target.bind()
        else:
            glBindFramebuffer(GL_FRAMEBUFFER, 0)
            glViewport(0, 0, self.width, self.height)
        for unit, (uname, tex) in enumerate(textures.items()):
            glActiveTexture(GL_TEXTURE0 + unit)
            glBindTexture(GL_TEXTURE_2D, tex)
            glUniform1i(self._u(prog, uname), unit)
        for uname, v in uniforms.items():
            loc = self._u(prog, uname)
            if isinstance(v, int):
                glUniform1i(loc, v)
            elif isinstance(v, float):
                glUniform1f(loc, v)
            else:
                (glUniform2f, glUniform3f, glUniform4f)[len(v) - 2](loc, *v)
        glBindVertexArray(self._empty_vao)
        glDrawArrays(GL_TRIANGLES, 0, 3)
        glBindVertexArray(0)

    def _resolve_world(self):
        """Scene + G-buffer -> AO, shadows, fog, bloom, ACES -> screen."""
        self.batch.flush()
        self._world_open = False
        t = self._targets
        f, e = self._frame, self.env
        cx, cy = f["cam"]
        light = t["light"]
        origin = (math.floor(cx - light.w / 2), math.floor(cy - light.h / 2))
        view = {"u_screen": (float(self.width), float(self.height)), "u_zoom": float(self.world_zoom),
                "u_cam": (float(cx), float(cy)), "u_origin": (float(origin[0]), float(origin[1]))}
        glDisable(GL_BLEND)
        scene_color, gbuf = t["scene"].textures
        fog_color = _linear(tuple(e["fog_color"][i] * f["tint"][i] for i in range(3)))
        prog = self.post["lighting"]
        glUseProgram(prog)
        self._upload_lights({n: self._u(prog, n) for n in ("u_light_count", "u_lights", "u_light_colors")},
                            f["lights"])
        self._pass("lighting", light, {"u_gbuf": gbuf}, **view,
                   u_sun_dir=tuple(e["sun_dir"]), u_shadow=float(e["shadow"]), u_soft=float(e["soft"]),
                   u_ao=float(self.ao_strength), u_fog=tuple(e["fog"]), u_fog_color=fog_color,
                   u_time=float(e["time"]))
        a, b = t["bloom_a"], t["bloom_b"]
        self._pass("bright", a, {"u_src": scene_color}, u_threshold=float(self.bloom_threshold))
        for spread in (1.0, 2.5):
            self._pass("blur", b, {"u_src": a.textures[0]}, u_dir=(spread / a.w, 0.0))
            self._pass("blur", a, {"u_src": b.textures[0]}, u_dir=(0.0, spread / a.h))
        ao_fog = light.textures
        self._pass("final", None, {"u_scene": scene_color, "u_light": ao_fog[0],
                                   "u_fog_tex": ao_fog[1], "u_bloom": a.textures[0]}, **view,
                   u_bloom_strength=float(self.bloom_strength), u_exposure=float(self.exposure), u_filmic=float(self.filmic))
        glEnable(GL_BLEND)
        self._use_sprites()
        glUniform2f(self._loc["u_screen"], self.width, self.height)

    def destroy(self):
        if self.batch:
            self.batch.destroy()
        self._drop_targets()
        if self.program:
            glDeleteProgram(self.program)
            for p in self.post.values():
                glDeleteProgram(p)
            glDeleteVertexArrays(1, [self._empty_vao])
