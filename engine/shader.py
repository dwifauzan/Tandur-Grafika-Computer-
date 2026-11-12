from OpenGL.GL import (
    GL_COMPILE_STATUS, GL_FRAGMENT_SHADER, GL_LINK_STATUS, GL_VERTEX_SHADER,
    glAttachShader, glCompileShader, glCreateProgram, glCreateShader, glDeleteProgram,
    glDeleteShader, glGetProgramInfoLog, glGetProgramiv, glGetShaderInfoLog, glGetShaderiv,
    glLinkProgram, glShaderSource,
)

VERTEX_SHADER = """
#version 330 core
layout (location = 0) in vec2 a_position;
layout (location = 1) in vec2 a_uv;
layout (location = 2) in vec4 a_color;

uniform vec2  u_camera;  // view-space point shown at the screen center
uniform vec2  u_screen;  // framebuffer size in pixels
uniform float u_zoom;    // view-space unit -> framebuffer pixels

out vec2 v_uv;
out vec4 v_color;

void main()
{
    v_uv = a_uv;
    v_color = a_color;
    // View space (y down) -> normalized device coordinates (y up).
    vec2 p = (a_position - u_camera) * u_zoom / (u_screen * 0.5);
    gl_Position = vec4(p.x, -p.y, 0.0, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330 core
in vec2 v_uv;
in vec4 v_color;

uniform sampler2D u_tex;
uniform vec4 u_tint;     // global multiply (day/night, fades)

out vec4 FragColor;

void main()
{
    vec4 c = texture(u_tex, v_uv) * v_color * u_tint;
    if (c.a < 0.004) discard;
    FragColor = c;
}
"""


def compile_shader(source, shader_type):
    shader = glCreateShader(shader_type)
    glShaderSource(shader, source)
    glCompileShader(shader)
    if not glGetShaderiv(shader, GL_COMPILE_STATUS):
        log = glGetShaderInfoLog(shader).decode("utf-8", errors="replace")
        glDeleteShader(shader)
        raise RuntimeError(f"Shader compilation failed:\n{log}")
    return shader


def create_program():
    vertex = compile_shader(VERTEX_SHADER, GL_VERTEX_SHADER)
    fragment = compile_shader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
    program = glCreateProgram()
    glAttachShader(program, vertex)
    glAttachShader(program, fragment)
    glLinkProgram(program)
    if not glGetProgramiv(program, GL_LINK_STATUS):
        log = glGetProgramInfoLog(program).decode("utf-8", errors="replace")
        glDeleteProgram(program)
        raise RuntimeError(f"Shader linking failed:\n{log}")
    glDeleteShader(vertex)
    glDeleteShader(fragment)
    return program
