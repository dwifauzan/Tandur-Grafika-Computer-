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
out vec2 v_world;        // position in view space (world pixels in the world view), for lighting

void main()
{
    v_uv = a_uv;
    v_color = a_color;
    v_world = a_position;
    // View space (y down) -> normalized device coordinates (y up).
    vec2 p = (a_position - u_camera) * u_zoom / (u_screen * 0.5);
    gl_Position = vec4(p.x, -p.y, 0.0, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330 core
in vec2 v_uv;
in vec4 v_color;
in vec2 v_world;

#define MAX_LIGHTS 24
uniform sampler2D u_tex;
uniform vec4 u_tint;                    // ambient light: time of day x season x weather (also UI fades)
uniform int  u_light_count;             // 0 in the UI view
uniform vec4 u_lights[MAX_LIGHTS];      // x, y (world px), radius (px), intensity
uniform vec3 u_light_colors[MAX_LIGHTS];
uniform float u_pixel;                  // light falloff is quantized to this many world px (pixel-art look)

out vec4 FragColor;

void main()
{
    vec4 tex = texture(u_tex, v_uv) * v_color;
    if (tex.a < 0.004) discard;
    vec3 light = u_tint.rgb;
    if (u_light_count > 0) {
        vec2 p = floor(v_world / u_pixel) * u_pixel;          // snap to the art grid: no smooth gradients
        vec3 add = vec3(0.0);
        for (int i = 0; i < MAX_LIGHTS; ++i) {
            if (i >= u_light_count) break;
            vec4 L = u_lights[i];
            vec2 d = (p - L.xy) * vec2(1.0, 2.0);                // isometric: light pools are flat ellipses
            float f = clamp(1.0 - length(d) / L.z, 0.0, 1.0);
            f = f * f;                                           // quadratic falloff
            f = floor(f * 6.0 + 0.5) / 6.0;                      // banded, like hand-shaded pixel art
            add += u_light_colors[i] * L.w * f;
        }
        light = min(light + add, vec3(1.35));                   // lights can push a little past daylight
    }
    FragColor = vec4(tex.rgb * light, tex.a * u_tint.a);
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
