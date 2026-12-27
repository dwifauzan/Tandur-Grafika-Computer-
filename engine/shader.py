"""GLSL programs.

SPRITE: every sprite, world and UI. In the world view (u_world = 1) it writes a linear HDR colour plus a small
G-buffer (height above ground, ground line, material); the UI view (u_world = 0) draws straight to the screen.

Post chain for the world (engine/renderer.py runs it), all in pseudo-3D "ground space" rebuilt from the G-buffer:
a pixel sits at (x, 2 * ground_y, height), ground y doubled because the isometric ground is drawn half as tall.
  LIGHTING  (one texel per art pixel)  ambient occlusion, soft sun shadows (screen-space ray march), volumetric fog
  BRIGHT / BLUR                        emissive bloom
  FINAL                                combine, ACES filmic tone mapping, gamma, dither
"""
from OpenGL.GL import (
    GL_COMPILE_STATUS, GL_FRAGMENT_SHADER, GL_LINK_STATUS, GL_VERTEX_SHADER,
    glAttachShader, glCompileShader, glCreateProgram, glCreateShader, glDeleteProgram,
    glDeleteShader, glGetProgramInfoLog, glGetProgramiv, glGetShaderInfoLog, glGetShaderiv,
    glLinkProgram, glShaderSource,
)

# Procedural noise shared by the world and post shaders (hashes from Dave Hoskins' "Hash without Sine").
NOISE = """
float hash12(vec2 p) { vec3 p3 = fract(vec3(p.xyx) * .1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }
vec2 hash22(vec2 p) { vec3 p3 = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); p3 += dot(p3, p3.yzx + 33.33);
                      return fract((p3.xx + p3.yz) * p3.zy); }
float hash13(vec3 p3) { p3 = fract(p3 * .1031); p3 += dot(p3, p3.zyx + 31.32); return fract((p3.x + p3.y) * p3.z); }

float vnoise(vec2 p) {                       // value noise, smooth-step interpolated
    vec2 i = floor(p), f = fract(p), u = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash12(i), hash12(i + vec2(1, 0)), u.x), mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), u.x), u.y);
}
float vnoise3(vec3 p) {
    vec3 i = floor(p), f = fract(p), u = f * f * (3.0 - 2.0 * f);
    float a = mix(mix(hash13(i), hash13(i + vec3(1, 0, 0)), u.x), mix(hash13(i + vec3(0, 1, 0)), hash13(i + vec3(1, 1, 0)), u.x), u.y);
    float b = mix(mix(hash13(i + vec3(0, 0, 1)), hash13(i + vec3(1, 0, 1)), u.x),
                  mix(hash13(i + vec3(0, 1, 1)), hash13(i + vec3(1, 1, 1)), u.x), u.y);
    return mix(a, b, u.z);
}
float fbm(vec2 p) {                          // fractal Brownian motion: 4 octaves of value noise, 0..1
    float s = 0.0, a = 0.5;
    for (int i = 0; i < 4; ++i) { s += a * vnoise(p); p = p * 2.03 + vec2(17.1, 9.7); a *= 0.5; }
    return s / 0.9375;
}
float fbm3(vec3 p) {
    float s = 0.0, a = 0.5;
    for (int i = 0; i < 4; ++i) { s += a * vnoise3(p); p = p * 2.03 + vec3(17.1, 9.7, 4.3); a *= 0.5; }
    return s / 0.9375;
}
float voronoi_edge(vec2 p, float t) {       // animated cellular noise: distance to the nearest cell border
    vec2 n = floor(p), f = fract(p);
    float d1 = 8.0, d2 = 8.0;
    for (int j = -1; j <= 1; ++j)
        for (int i = -1; i <= 1; ++i) {
            vec2 g = vec2(i, j), o = hash22(n + g);
            o = 0.5 + 0.45 * sin(t + 6.2831 * o);
            float d = length(g + o - f);
            if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) { d2 = d; }
        }
    return d2 - d1;
}
float bayer4(vec2 p) {                       // ordered dither, 0..1 (pixel-art friendly noise)
    ivec2 q = ivec2(mod(p, 4.0));
    int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
    return (float(m[q.y * 4 + q.x]) + 0.5) / 16.0;
}
"""

SPRITE_VERTEX = """
#version 330 core
layout (location = 0) in vec2 a_position;
layout (location = 1) in vec2 a_uv;
layout (location = 2) in vec4 a_color;
layout (location = 3) in vec3 a_extra;   // ground line y, terrain lift, material

uniform vec2  u_camera;  // view-space point shown at the screen center
uniform vec2  u_screen;  // framebuffer size in pixels
uniform float u_zoom;    // view-space unit -> framebuffer pixels

out vec2 v_uv;
out vec4 v_color;
out vec2 v_world;        // position in view space (world pixels in the world view), for lighting
out float v_height;      // art pixels above the ground
out float v_ground;      // ground-line y relative to the camera (keeps half floats precise far from the origin)
flat out float v_mat;

void main()
{
    v_uv = a_uv;
    v_color = a_color;
    v_world = a_position;
    v_height = a_extra.x - a_position.y + a_extra.y;
    v_ground = a_extra.x + a_extra.y - u_camera.y;
    v_mat = a_extra.z;
    // View space (y down) -> normalized device coordinates (y up).
    vec2 p = (a_position - u_camera) * u_zoom / (u_screen * 0.5);
    gl_Position = vec4(p.x, -p.y, 0.0, 1.0);
}
"""

SPRITE_FRAGMENT = """
#version 330 core
in vec2 v_uv;
in vec4 v_color;
in vec2 v_world;
in float v_height;
in float v_ground;
flat in float v_mat;

#define MAX_LIGHTS 24
#define MAT_GROUND 1
#define MAT_WATER 2
#define MAT_FOLIAGE 3
#define MAT_EMISSIVE 4
#define MAT_CROP 5
#define MAT_SOLID 6
uniform sampler2D u_tex;
uniform vec4 u_tint;                    // ambient light: time of day x season x weather (also UI fades)
uniform int  u_light_count;             // 0 in the UI view
uniform vec4 u_lights[MAX_LIGHTS];      // x, y (world px), radius (px), intensity
uniform vec3 u_light_colors[MAX_LIGHTS];
uniform float u_pixel;                  // light falloff is quantized to this many world px (pixel-art look)
uniform int   u_world;                  // 1: world view into the HDR G-buffer, 0: UI straight to the screen
uniform float u_time;
uniform vec4  u_sun;                    // linear sun colour, strength
uniform float u_sss;                    // backlit foliage (strong when the sun is low)
uniform float u_emissive;               // how far past white self-lit pixels go (feeds bloom)
uniform vec4  u_leaf;                   // season: colour green leaves turn toward (rgb), how far (a)
uniform vec3  u_ground_a, u_ground_b;   // season: tint of the two kinds of ground patches
uniform float u_snow;                   // winter: snow lying on the ground, trees and roofs (0..1)

layout (location = 0) out vec4 FragColor;
layout (location = 1) out vec4 GBuffer;  // height, ground y, material, write mask (as alpha: 1 overwrites, 0 keeps)

//NOISE

vec3 to_linear(vec3 c) { return pow(max(c, vec3(0.0)), vec3(2.2)); }

void main()
{
    vec4 tex = texture(u_tex, v_uv) * v_color;
    if (tex.a < 0.004) discard;
    if (u_world == 0) {
        FragColor = vec4(tex.rgb * u_tint.rgb, tex.a * u_tint.a);
        GBuffer = vec4(0.0);
        return;
    }
    int mat = int(v_mat + 0.5);
    vec2 p = floor(v_world / u_pixel) * u_pixel;          // snap to the art grid: no smooth gradients
    vec3 albedo = to_linear(tex.rgb);
    if (mat == MAT_GROUND || mat == MAT_FOLIAGE) {
        // Season: green pixels drift toward the season's leaf colour (keeping their brightness), more on some
        // trees than others; grass follows at a third. Petals, bark, paths and sand are not green, so stay.
        float green = clamp((tex.g - max(tex.r, tex.b)) * 4.0, 0.0, 1.0);
        float amount = u_leaf.a * (mat == MAT_GROUND ? 0.3 : 0.5 + fbm(p * 0.03 + 5.0));
        vec3 leaf = to_linear(u_leaf.rgb);
        vec3 target = leaf * dot(albedo, vec3(0.2126, 0.7152, 0.0722)) / max(dot(leaf, vec3(0.2126, 0.7152, 0.0722)), 1e-3);
        albedo = mix(albedo, target, clamp(green * amount, 0.0, 1.0));
    }
    if (mat == MAT_GROUND) {
        // Procedural noise: big soft patches of drier / lusher ground break up the tile repetition.
        float n = floor(fbm(p * vec2(0.010, 0.020)) * 5.0 + 0.5) / 5.0;
        albedo *= mix(u_ground_a, u_ground_b, n);
    }
    if (u_snow > 0.001) {
        vec3 snow = to_linear(vec3(0.93, 0.95, 0.99)) * (0.93 + 0.07 * hash12(p));     // a little sparkle
        float cover = 0.0;
        if (mat == MAT_GROUND) {
            // Snow blanket from fbm: grass and path poke through in patches as it thins.
            float n = fbm(p * vec2(0.035, 0.07) + 11.0);
            cover = floor(smoothstep(0.95 - u_snow, 1.1 - u_snow, n) * 3.0 + 0.5) / 3.0;
        } else if (mat == MAT_WATER) {
            albedo = mix(albedo, to_linear(vec3(0.72, 0.85, 0.95)), 0.5 * u_snow);   // thin ice
        } else if (mat == MAT_FOLIAGE || mat == MAT_SOLID) {
            // Snow caps: a 2-px layer on every edge that faces up (nothing drawn just above the pixel).
            vec2 ts = 1.0 / vec2(textureSize(u_tex, 0));
            float above = texture(u_tex, v_uv - vec2(0.0, ts.y)).a * texture(u_tex, v_uv - vec2(0.0, 2.0 * ts.y)).a;
            cover = above < 0.5 ? 1.0 : 0.0;
            if (mat == MAT_FOLIAGE)                                                    // clumps resting on leaves
                cover = max(cover, step(0.78 - 0.2 * u_snow, vnoise(p * 0.5)) * step(0.3, dot(tex.rgb, vec3(0.3, 0.59, 0.11))));
            cover *= smoothstep(0.2, 0.6, u_snow);
        }
        albedo = mix(albedo, snow, cover);
    }
    vec3 light = u_tint.rgb;
    if (u_light_count > 0) {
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
    vec3 color = albedo * to_linear(light);                      // lit in gamma space like before, then linear HDR
    if (mat == MAT_WATER && u_sun.a > 0.01) {
        // Caustics: two drifting layers of cellular noise, domain-warped by fbm, bright where cell borders meet.
        vec2 q = vec2(p.x, p.y * 2.0) * 0.05;
        q += (vec2(fbm(q * 0.6 + u_time * 0.05), fbm(q * 0.6 - u_time * 0.04 + 7.0)) - 0.5) * 1.5;
        float e = min(voronoi_edge(q, u_time * 0.9), voronoi_edge(q * 1.37 + 3.1, -u_time * 1.1));
        float c = 1.0 - smoothstep(0.03, 0.18, e);
        c = floor(c * 3.0 + 0.5) / 3.0;
        color += u_sun.rgb * u_sun.a * c * (0.12 + 0.35 * albedo);
    } else if ((mat == MAT_FOLIAGE || mat == MAT_CROP) && u_sss > 0.001) {
        // Subsurface scattering: sunlight leaking through thin leaves. Thin = near the silhouette edge
        // (low alpha coverage around the pixel) or a light-coloured leaf.
        vec2 ts = 1.0 / vec2(textureSize(u_tex, 0));
        float cover = 0.25 * (texture(u_tex, v_uv + vec2(2.0 * ts.x, 0.0)).a + texture(u_tex, v_uv - vec2(2.0 * ts.x, 0.0)).a
                            + texture(u_tex, v_uv + vec2(0.0, 2.0 * ts.y)).a + texture(u_tex, v_uv - vec2(0.0, 2.0 * ts.y)).a);
        float thin = clamp((1.0 - cover) * 0.8 + 0.4 * dot(tex.rgb, vec3(0.3, 0.59, 0.11)), 0.0, 1.0);
        vec3 transmit = albedo * vec3(1.3, 1.35, 0.5) + vec3(0.02, 0.03, 0.0);   // leaves pass yellow-green light
        color += transmit * u_sun.rgb * u_sss * thin;
    } else if (mat == MAT_EMISSIVE) {
        float glow = smoothstep(0.45, 0.85, max(tex.r, max(tex.g, tex.b)));
        color = mix(color, albedo * u_emissive, glow);           // self-lit: ignores the night, pushes past white
    }
    FragColor = vec4(color, tex.a * u_tint.a);
    GBuffer = vec4(max(v_height, 0.0), v_ground, float(mat), tex.a > 0.75 ? 1.0 : 0.0);
}
"""

FULLSCREEN_VERTEX = """
#version 330 core
out vec2 v_uv;
void main()
{
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);     // one triangle that covers the screen
    v_uv = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""

# Shared by LIGHTING and FINAL: art pixel <-> framebuffer pixel.
VIEW = """
uniform vec2  u_screen;   // framebuffer size
uniform float u_zoom;     // framebuffer px per art px
uniform vec2  u_cam;      // world px at the screen center
uniform vec2  u_origin;   // world px of lighting texel (0, 0)
ivec2 screen_texel(vec2 world) {
    vec2 s = (world - u_cam) * u_zoom + u_screen * 0.5;
    return ivec2(floor(vec2(s.x, u_screen.y - s.y)));
}
"""

LIGHTING_FRAGMENT = """
#version 330 core
#define MAX_LIGHTS 24
uniform sampler2D u_gbuf;
uniform vec3  u_sun_dir;    // toward the sun, ground space (x, 2y, height), normalized
uniform float u_shadow;     // 0..1 how dark full shadow gets (0 = no sun)
uniform float u_soft;       // penumbra spread (radians)
uniform float u_ao;
uniform vec4  u_fog;        // density, layer height (px), wind x, wind y
uniform vec3  u_fog_color;  // linear
uniform float u_time;
uniform int   u_light_count;
uniform vec4  u_lights[MAX_LIGHTS];
uniform vec3  u_light_colors[MAX_LIGHTS];

layout (location = 0) out vec4 Light;  // ambient occlusion, sun visibility
layout (location = 1) out vec4 Fog;    // in-scattered light (rgb), transmittance (a)

//VIEW
//NOISE

vec3 to_linear(vec3 c) { return pow(max(c, vec3(0.0)), vec3(2.2)); }

// Surface under an art pixel in ground space; .w = material (-1 = nothing drawn there).
vec4 surface(vec2 world) {
    ivec2 t = screen_texel(world);
    if (any(lessThan(t, ivec2(0))) || any(greaterThanEqual(t, ivec2(u_screen)))) return vec4(world.x, world.y * 2.0, 0.0, -1.0);
    vec4 g = texelFetch(u_gbuf, t, 0);
    if (g.a < 0.5) return vec4(world.x, world.y * 2.0, 0.0, -1.0);
    return vec4(world.x, (g.g + u_cam.y) * 2.0, g.r, g.b);
}

bool is_flat(float mat) { return mat > 0.5 && mat < 2.5; }   // ground and water lie down; the rest stands up

float ambient_occlusion(vec3 P, vec3 n, vec2 world, float jitter) {
    const int N = 12;
    const float R = 9.0;
    float occ = 0.0;
    for (int i = 0; i < N; ++i) {
        float a = (float(i) + jitter) * 2.39996;                      // golden-angle spiral
        float r = R * sqrt((float(i) + 0.5) / float(N));
        vec4 q = surface(world + vec2(cos(a), sin(a) * 0.5) * r);
        if (q.w < 0.0) continue;
        vec3 v = q.xyz - P;
        float d = length(v);
        if (d < 0.5) continue;
        occ += max(dot(v, n) / d - 0.15, 0.0) * (1.0 - smoothstep(R * 0.6, R * 1.6, d));
    }
    return clamp(1.0 - u_ao * occ / float(N) * 1.6, 0.0, 1.0);
}

// March toward the sun; a surface at the same screen spot that is just above the ray blocks it.
float sun_ray(vec3 P, bool upright, vec3 dir, float jitter) {
    const int STEPS = 16;
    const float STEP = 4.5;
    float t = STEP * (0.35 + jitter);
    for (int i = 0; i < STEPS; ++i) {
        vec3 R = P + dir * t;
        vec4 q = surface(vec2(R.x, R.y * 0.5 - R.z));
        float above = q.z - R.z;
        if (q.w >= 0.0 && above > 0.5 && above < 12.0 && !(upright && abs(q.y - P.y) < 4.0)) return 0.0;
        t += STEP;
    }
    return 1.0;
}

void main()
{
    vec2 world = u_origin + floor(gl_FragCoord.xy) + 0.5;
    vec4 s = surface(world);
    vec3 P = s.xyz;
    float jitter = bayer4(gl_FragCoord.xy);
    float ao = 1.0, sun = 1.0;
    if (s.w >= 0.0 && abs(s.w - 4.0) > 0.5) {                           // emissive pixels are never darkened
        bool upright = !is_flat(s.w);
        vec3 n = upright ? normalize(vec3(0.0, 1.0, 0.8)) : vec3(0.0, 0.0, 1.0);
        ao = ambient_occlusion(P, n, world, jitter);
        if (u_shadow > 0.01) {
            // Three rays spread around the sun direction: an area light, so the penumbra widens with distance.
            float vis = 0.0;
            for (int k = -1; k <= 1; ++k) {
                float a = float(k) * u_soft, c = cos(a), sn = sin(a);
                vec3 d = vec3(u_sun_dir.x * c - u_sun_dir.y * sn, u_sun_dir.x * sn + u_sun_dir.y * c, u_sun_dir.z);
                vis += sun_ray(P, upright, d, fract(jitter + float(k) * 0.33));
            }
            sun = 1.0 - (1.0 - vis / 3.0) * u_shadow;
        }
    }
    Light = vec4(ao, sun, 0.0, 1.0);

    // Volumetric fog: march the view ray down through a low layer of animated 3D noise, from the top of the
    // layer to the surface; the fog scatters ambient light and the warm point lights (lanterns glow in mist).
    vec3 scatter = vec3(0.0);
    float T = 1.0;
    float top = u_fog.y, h = s.w < 0.0 ? 0.0 : P.z;
    if (u_fog.x > 0.001 && s.w >= 0.0 && h < top) {                 // no fog over the unexplored void
        const int STEPS = 8;
        float dz = (top - h) / float(STEPS);
        for (int k = 0; k < STEPS; ++k) {
            float z = top - (float(k) + jitter) * dz;
            vec2 g = vec2(world.x, world.y + z);                     // ground point under this sample
            vec3 sp = vec3(g.x * 0.02, g.y * 0.04, z * 0.06) + vec3(u_fog.zw * u_time, u_time * 0.04);
            float dens = u_fog.x * smoothstep(0.25, 0.85, fbm3(sp)) * exp(-z / (top * 0.5));
            float a = dens * dz * 0.12;
            vec3 inl = u_fog_color;
            for (int i = 0; i < MAX_LIGHTS; ++i) {
                if (i >= u_light_count) break;
                vec4 L = u_lights[i];
                vec3 d = vec3(g.x - L.x, (g.y - L.y) * 2.0, z - 10.0);
                inl += to_linear(u_light_colors[i]) * L.w * 0.8 / (1.0 + dot(d, d) / (L.z * L.z * 0.08));
            }
            scatter += T * a * inl;
            T *= exp(-a);
        }
    }
    Fog = vec4(scatter, T);
}
"""

BRIGHT_FRAGMENT = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_src;
uniform float u_threshold;
out vec4 Out;
void main()
{
    vec2 ts = 1.0 / vec2(textureSize(u_src, 0));
    vec3 c = 0.25 * (texture(u_src, v_uv + ts * vec2(-1, -1)).rgb + texture(u_src, v_uv + ts * vec2(1, -1)).rgb
                   + texture(u_src, v_uv + ts * vec2(-1, 1)).rgb + texture(u_src, v_uv + ts * vec2(1, 1)).rgb);
    float lum = max(c.r, max(c.g, c.b));
    float knee = clamp((lum - u_threshold) / u_threshold, 0.0, 1.0);   // soft knee: no hard cut-off
    Out = vec4(c * knee * knee, 1.0);
}
"""

BLUR_FRAGMENT = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_src;
uniform vec2 u_dir;     // texel step (with spread)
out vec4 Out;
void main()
{
    const float W[5] = float[5](0.227027, 0.1945946, 0.1216216, 0.054054, 0.016216);
    vec3 c = texture(u_src, v_uv).rgb * W[0];
    for (int i = 1; i < 5; ++i) {
        c += texture(u_src, v_uv + u_dir * float(i)).rgb * W[i];
        c += texture(u_src, v_uv - u_dir * float(i)).rgb * W[i];
    }
    Out = vec4(c, 1.0);
}
"""

FINAL_FRAGMENT = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_scene;
uniform sampler2D u_light;
uniform sampler2D u_fog_tex;
uniform sampler2D u_bloom;
uniform float u_bloom_strength;
uniform float u_exposure;
uniform float u_filmic;   // 1 = full ACES, 0 = plain clamp; in between keeps the art's darks
out vec4 Out;

//VIEW
//NOISE

vec3 aces(vec3 x)       // ACES filmic curve (Narkowicz 2015 fit)
{
    return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}

void main()
{
    ivec2 fc = ivec2(gl_FragCoord.xy);
    vec2 world = u_cam + (vec2(gl_FragCoord.x, u_screen.y - gl_FragCoord.y) - u_screen * 0.5) / u_zoom;
    ivec2 lt = ivec2(floor(world - u_origin));                      // the art pixel this screen pixel belongs to
    vec4 L = texelFetch(u_light, lt, 0);
    vec4 F = texelFetch(u_fog_tex, lt, 0);
    vec3 c = texelFetch(u_scene, fc, 0).rgb;
    c *= L.r * L.g;
    c *= mix(vec3(1.0), vec3(0.88, 0.95, 1.12), clamp((1.0 - L.g) * 1.7, 0.0, 1.0));   // shade is lit by blue sky
    c = c * F.a + F.rgb;
    c += texture(u_bloom, v_uv).rgb * u_bloom_strength;
    c *= u_exposure;
    c = mix(pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)), pow(aces(c), vec3(1.0 / 2.2)), u_filmic);
    c += (bayer4(gl_FragCoord.xy) - 0.5) / 255.0;                    // dither away 8-bit banding in fog and bloom
    Out = vec4(c, 1.0);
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


def link(vertex_src, fragment_src):
    fragment_src = fragment_src.replace("//NOISE", NOISE).replace("//VIEW", VIEW)
    vertex = compile_shader(vertex_src, GL_VERTEX_SHADER)
    fragment = compile_shader(fragment_src, GL_FRAGMENT_SHADER)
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


def create_program():
    return link(SPRITE_VERTEX, SPRITE_FRAGMENT)


def create_post_programs():
    """name -> program for the world post chain (see module docstring)."""
    return {name: link(FULLSCREEN_VERTEX, src) for name, src in
            (("lighting", LIGHTING_FRAGMENT), ("bright", BRIGHT_FRAGMENT), ("blur", BLUR_FRAGMENT),
             ("final", FINAL_FRAGMENT))}
