"""SpriteBatch: collects textured quads and draws them in one call.

Vertex layout: x, y, u, v, r, g, b, a  (8 floats). Quads are two triangles (6 vertices).
"""
from __future__ import annotations

import ctypes

import numpy as np
from OpenGL.GL import (
    GL_ARRAY_BUFFER, GL_DYNAMIC_DRAW, GL_FLOAT, GL_FALSE, GL_STATIC_DRAW, GL_TRIANGLES,
    glBindBuffer, glBindVertexArray, glBufferData, glBufferSubData, glDeleteBuffers,
    glDeleteVertexArrays, glDrawArrays, glEnableVertexAttribArray, glGenBuffers,
    glGenVertexArrays, glVertexAttribPointer,
)

FLOATS = 8
STRIDE = FLOATS * 4
WHITE = (1.0, 1.0, 1.0, 1.0)


def _setup_attribs():
    glEnableVertexAttribArray(0)
    glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, STRIDE, ctypes.c_void_p(0))
    glEnableVertexAttribArray(1)
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, STRIDE, ctypes.c_void_p(8))
    glEnableVertexAttribArray(2)
    glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, STRIDE, ctypes.c_void_p(16))


class StaticMesh:
    """Immutable GPU copy of a batch (used for the ground)."""

    def __init__(self, vertices: np.ndarray):
        self.count = len(vertices)
        self.vao = glGenVertexArrays(1)
        self.vbo = glGenBuffers(1)
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferData(GL_ARRAY_BUFFER, vertices.nbytes, vertices, GL_STATIC_DRAW)
        _setup_attribs()
        glBindVertexArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)

    def draw(self) -> None:
        if self.count:
            glBindVertexArray(self.vao)
            glDrawArrays(GL_TRIANGLES, 0, self.count)
            glBindVertexArray(0)

    def destroy(self) -> None:
        glDeleteBuffers(1, [self.vbo])
        glDeleteVertexArrays(1, [self.vao])


class SpriteBatch:
    def __init__(self, atlas, capacity_quads: int = 8192):
        self.atlas = atlas
        self.capacity = capacity_quads * 6
        self.data = np.zeros((self.capacity, FLOATS), dtype=np.float32)
        self.n = 0
        self.vao = glGenVertexArrays(1)
        self.vbo = glGenBuffers(1)
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferData(GL_ARRAY_BUFFER, self.data.nbytes, None, GL_DYNAMIC_DRAW)
        _setup_attribs()
        glBindVertexArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)

    # -- drawing primitives --------------------------------------------------
    def quad(self, region, x, y, w=None, h=None, color=WHITE, flip_x=False, shear=0.0) -> None:
        """Draw `region` with its top-left at (x, y). w/h default to the sprite size.
        `shear` slides the top edge sideways (wind sway): a per-vertex transform, the bottom stays rooted."""
        if self.n + 6 > self.capacity:
            self.flush()
        w = region.w if w is None else w
        h = region.h if h is None else h
        u0, u1 = (region.u1, region.u0) if flip_x else (region.u0, region.u1)
        v0, v1 = region.v0, region.v1
        x1, y1 = x + w, y + h
        r, g, b, a = color
        self.data[self.n:self.n + 6] = (
            (x + shear, y, u0, v0, r, g, b, a), (x1 + shear, y, u1, v0, r, g, b, a), (x1, y1, u1, v1, r, g, b, a),
            (x + shear, y, u0, v0, r, g, b, a), (x1, y1, u1, v1, r, g, b, a), (x, y1, u0, v1, r, g, b, a),
        )
        self.n += 6

    def sprite(self, region, wx, wy, color=WHITE, flip_x=False, scale=1.0, shear=0.0) -> None:
        """Draw `region` so its anchor lands on (wx, wy)."""
        ax = (region.w - region.ax) if flip_x else region.ax
        self.quad(region, wx - ax * scale, wy - region.ay * scale,
                  region.w * scale, region.h * scale, color, flip_x, shear)

    def rect(self, x, y, w, h, color) -> None:
        self.quad(self.atlas.white, x, y, w, h, color)

    # -- lifecycle -----------------------------------------------------------
    def flush(self) -> None:
        if self.n == 0:
            return
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferSubData(GL_ARRAY_BUFFER, 0, self.n * STRIDE, self.data[:self.n])
        glDrawArrays(GL_TRIANGLES, 0, self.n)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glBindVertexArray(0)
        self.n = 0

    def clear(self) -> None:
        self.n = 0

    def freeze(self) -> StaticMesh:
        """Turn everything queued so far into a static mesh and reset the batch."""
        mesh = StaticMesh(self.data[:self.n].copy())
        self.n = 0
        return mesh

    def destroy(self) -> None:
        glDeleteBuffers(1, [self.vbo])
        glDeleteVertexArrays(1, [self.vao])
