import ctypes
import numpy as np
from OpenGL.GL import *

FLOATS_PER_VERTEX = 5  # x, y, r, g, b


class Mesh:
    """A GPU buffer of colored triangles.

    static  mesh: uploaded once (the ground).
    dynamic mesh: re-uploaded often (player, moving things).
    """

    def __init__(self, dynamic=False):
        self.usage = GL_DYNAMIC_DRAW if dynamic else GL_STATIC_DRAW
        self.vertex_count = 0
        self.vao = glGenVertexArrays(1)
        self.vbo = glGenBuffers(1)

        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        stride = FLOATS_PER_VERTEX * 4
        glEnableVertexAttribArray(0)
        glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(0))
        glEnableVertexAttribArray(1)
        glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(8))
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glBindVertexArray(0)

    def set_vertices(self, vertices):
        data = np.ascontiguousarray(vertices, dtype=np.float32)
        self.vertex_count = len(data)
        if self.vertex_count == 0:
            return
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferData(GL_ARRAY_BUFFER, data.nbytes, data, self.usage)
        glBindBuffer(GL_ARRAY_BUFFER, 0)

    def draw(self):
        if self.vertex_count == 0:
            return
        glBindVertexArray(self.vao)
        glDrawArrays(GL_TRIANGLES, 0, self.vertex_count)
        glBindVertexArray(0)

    def destroy(self):
        glDeleteBuffers(1, [self.vbo])
        glDeleteVertexArrays(1, [self.vao])
