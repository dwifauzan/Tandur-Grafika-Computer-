from OpenGL.GL import (
    GL_BLEND, GL_COLOR_BUFFER_BIT, GL_ONE_MINUS_SRC_ALPHA, GL_SRC_ALPHA,
    glBlendFunc, glClear, glClearColor, glDeleteProgram, glEnable, glGetUniformLocation,
    glUniform1f, glUniform1i, glUniform2f, glUniform4f, glUseProgram, glViewport,
)

from config import UI_VIRTUAL_HEIGHT, WORLD_VIEW_HEIGHT
from engine.batch import SpriteBatch
from engine.shader import create_program


class Renderer:
    """Owns the shader, the sprite batch, and the two view modes (world / UI)."""

    def __init__(self):
        self.program = None
        self.atlas = None
        self.batch = None
        self.width = 1
        self.height = 1
        self.clear_color = (0.09, 0.14, 0.17, 1.0)

    def initialize(self, atlas):
        self.program = create_program()
        self.atlas = atlas
        self.batch = SpriteBatch(atlas)
        self._loc = {n: glGetUniformLocation(self.program, n)
                     for n in ("u_camera", "u_screen", "u_zoom", "u_tint", "u_tex")}
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    # -- sizing --------------------------------------------------------------
    def resize(self, width, height):
        self.width = max(width, 1)
        self.height = max(height, 1)
        glViewport(0, 0, self.width, self.height)

    @property
    def world_zoom(self) -> int:
        return max(1, self.height // WORLD_VIEW_HEIGHT)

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

    # -- frame ---------------------------------------------------------------
    def begin_frame(self):
        glClearColor(*self.clear_color)
        glClear(GL_COLOR_BUFFER_BIT)
        glUseProgram(self.program)
        self.atlas.bind()
        glUniform1i(self._loc["u_tex"], 0)
        glUniform2f(self._loc["u_screen"], self.width, self.height)
        self.batch.clear()

    def _set_view(self, cx, cy, zoom, tint):
        self.batch.flush()  # anything queued belongs to the previous view
        glUniform2f(self._loc["u_camera"], cx, cy)
        glUniform1f(self._loc["u_zoom"], zoom)
        glUniform4f(self._loc["u_tint"], *tint)

    def view_world(self, camera, tint=(1.0, 1.0, 1.0, 1.0)):
        vw, vh = self.world_view_size
        camera.clamp(vw, vh)
        cx, cy = camera.pixel_position
        self._set_view(cx, cy, self.world_zoom, tint)
        return cx, cy

    def view_ui(self, tint=(1.0, 1.0, 1.0, 1.0)):
        w, h = self.ui_size
        self._set_view(w / 2, h / 2, self.ui_zoom, tint)

    def draw_mesh(self, mesh):
        self.batch.flush()
        mesh.draw()

    def end_frame(self):
        self.batch.flush()
        glUseProgram(0)

    def destroy(self):
        if self.batch:
            self.batch.destroy()
        if self.program:
            glDeleteProgram(self.program)
