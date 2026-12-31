import os
import json
import hashlib
import zipfile
import shutil

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
ZIP_PATH = os.path.join(OUT_DIR, "NaamloosSMP-AnimatedChat-26.4.3.zip")

PACK_MCMETA = {
    "pack": {
        "pack_format": 64,
        "supported_formats": {"min_inclusive": 34, "max_inclusive": 150},
        "min_format": 34,
        "max_format": 150,
        "description": "Naamloos SMP 26.4.3 - Live 60FPS Animated Chat Colors"
    }
}

TEXT_VSH = """#version 330
#extension GL_ARB_separate_shader_objects : require

#ifdef AFFECTED_BY_FOG_AND_LIGHT
#include <minecraft:fog.glsl>
#include <minecraft:sample_lightmap.glsl>
#endif

#include <minecraft:dynamictransforms.glsl>
#include <minecraft:projection.glsl>

layout(location = 0) in vec3 Position;
layout(location = 1) in vec4 Color;
layout(location = 2) in vec2 UV0;
#ifdef AFFECTED_BY_FOG_AND_LIGHT
layout(location = 3) in ivec2 UV2;
#endif

#ifdef AFFECTED_BY_FOG_AND_LIGHT
uniform sampler2D Sampler2;
layout(location = 0) out float sphericalVertexDistance;
layout(location = 1) out float cylindricalVertexDistance;
#endif

layout(location = 2) out vec4 vertexColor;
layout(location = 3) out vec2 texCoord0;
layout(location = 4) out vec4 rawColor;
layout(location = 5) out vec2 screenPos;

void main() {
    gl_Position = ProjMat * ModelViewMat * vec4(Position, 1.0);

#ifdef AFFECTED_BY_FOG_AND_LIGHT
    sphericalVertexDistance = fog_spherical_distance(Position);
    cylindricalVertexDistance = fog_cylindrical_distance(Position);
    vertexColor = Color * sample_lightmap(Sampler2, UV2);
#else
    vertexColor = Color;
#endif
    texCoord0 = UV0;
    rawColor = Color;
    screenPos = gl_Position.xy / max(gl_Position.w, 0.0001);
}
"""

TEXT_FSH = """#version 330
#extension GL_ARB_separate_shader_objects : require

#ifdef AFFECTED_BY_FOG_AND_LIGHT
#include <minecraft:fog.glsl>
#endif

#include <minecraft:globals.glsl>
#include <minecraft:dynamictransforms.glsl>
#include <minecraft:oit.glsl>

uniform sampler2D Sampler0;

#ifdef AFFECTED_BY_FOG_AND_LIGHT
layout(location = 0) in float sphericalVertexDistance;
layout(location = 1) in float cylindricalVertexDistance;
#endif

layout(location = 2) in vec4 vertexColor;
layout(location = 3) in vec2 texCoord0;
layout(location = 4) in vec4 rawColor;
layout(location = 5) in vec2 screenPos;

#ifndef OIT_ALPHA_ONLY
layout(location = 0) out vec4 fragColor;
#endif

// Custom palette glyphs carry an RGB565 value in the low 16 bits.
// The FD prefix is reserved by NaamloosCore for this protocol.
bool isCustomMarker(vec3 c) {
    float r = 253.0 / 255.0;
    return abs(c.r - r) < 0.0015 || abs(c.r - r * 0.25) < 0.0015;
}

vec3 decodeCustom(vec3 c) {
    if (c.r < 0.5) c *= 4.0;
    ivec2 bytes = ivec2(floor(clamp(c.gb, 0.0, 1.0) * 255.0 + 0.5));
    int bits = (bytes.x << 8) | bytes.y;
    return vec3(float((bits >> 11) & 31) / 31.0,
                float((bits >> 5) & 63) / 63.0,
                float(bits & 31) / 31.0);
}

bool isMarker(vec3 c, vec3 target) {
    // Exact byte tolerance ONLY so normal menu/system yellows never match!
    if (all(lessThan(abs(c - target), vec3(0.003)))) return true;
    return all(lessThan(abs(c - target * 0.25), vec3(0.002)));
}

vec3 hsv2rgb(vec3 c) {
    vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
    vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
    return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}

vec3 grad3(float t, vec3 a, vec3 b, vec3 c) {
    float p = fract(t) * 3.0;
    if (p < 1.0) return mix(a, b, smoothstep(0.0, 1.0, p));
    if (p < 2.0) return mix(b, c, smoothstep(0.0, 1.0, p - 1.0));
    return mix(c, a, smoothstep(0.0, 1.0, p - 2.0));
}

vec4 calculateFinalColor(vec4 color) {
    #ifdef AFFECTED_BY_FOG_AND_LIGHT
    color = apply_fog(color, sphericalVertexDistance, cylindricalVertexDistance, FogEnvironmentalStart, FogEnvironmentalEnd, FogRenderDistanceStart, FogRenderDistanceEnd, FogColor);
    #endif

    #ifdef OIT_ACCUMULATE
    color = sampleColorForAccumulation(color);
    #endif

    return color;
}

void main() {
    #ifdef IS_GRAYSCALE
    vec4 texColor = texture(Sampler0, texCoord0).rrrr;
    #else
    vec4 texColor = texture(Sampler0, texCoord0);
    #endif

    vec3 rc = rawColor.rgb;
    float time = GameTime * 1050.0;
    float wave = screenPos.x * 5.2 - time;
    bool shadow = (rc.r + rc.g + rc.b) < 0.85;
    float mult = shadow ? 0.25 : 1.0;

    vec3 vc = vertexColor.rgb;
    if (isCustomMarker(rc)) {
        // Strong traveling wave + bright liquid-light sheen crest across custom gradients
        float w = 0.5 + 0.5 * sin(screenPos.x * 16.0 - time * 1.15);
        float sheen = pow(w, 3.0) * 0.42;
        vec3 base = decodeCustom(rc);
        vc = clamp(mix(base * 0.52, base * 1.15, w) + vec3(sheen), 0.0, 1.0) * mult;
    } else if (isMarker(rc, vec3(254.0/255.0, 254.0/255.0, 1.0/255.0))) {
        vc = grad3(wave * 0.45, vec3(0.0, 0.94, 1.0), vec3(0.06, 0.80, 0.56), vec3(0.66, 0.34, 0.98)) * mult;
    } else if (isMarker(rc, vec3(254.0/255.0, 254.0/255.0, 2.0/255.0))) {
        vc = grad3(wave * 0.48, vec3(1.0, 0.72, 0.16), vec3(1.0, 0.40, 0.12), vec3(0.95, 0.25, 0.35)) * mult;
    } else if (isMarker(rc, vec3(254.0/255.0, 254.0/255.0, 3.0/255.0))) {
        vc = grad3(wave * 0.54, vec3(0.0, 0.94, 1.0), vec3(0.24, 0.52, 0.98), vec3(1.0, 0.20, 0.60)) * mult;
    } else if (isMarker(rc, vec3(254.0/255.0, 254.0/255.0, 4.0/255.0))) {
        vc = grad3(wave * 0.45, vec3(0.42, 0.44, 0.98), vec3(0.78, 0.50, 1.0), vec3(0.90, 0.93, 1.0)) * mult;
    } else if (isMarker(rc, vec3(254.0/255.0, 254.0/255.0, 5.0/255.0))) {
        vc = hsv2rgb(vec3(fract(wave * 0.50), 0.78, 1.0)) * mult;
    } else if (isMarker(rc, vec3(254.0/255.0, 254.0/255.0, 6.0/255.0))) {
        vc = grad3(wave * 0.50, vec3(0.35, 0.40, 0.96), vec3(0.96, 0.50, 1.0), vec3(0.55, 0.75, 1.0)) * mult;
    } else if (isMarker(rc, vec3(254.0/255.0, 254.0/255.0, 7.0/255.0))) {
        vc = grad3(wave * 0.48, vec3(0.49, 0.23, 0.93), vec3(0.93, 0.28, 0.60), vec3(0.40, 0.91, 0.98)) * mult;
    }

    vec4 color = texColor * vec4(vc, vertexColor.a) * ColorModulator;

    if (color.a < 0.1) {
        discard;
    }

    #ifdef OIT_ALPHA_ONLY
    executeAlphaOnlyPhase(gl_FragCoord.z, color.a);
    #else
    fragColor = calculateFinalColor(color);
    #endif
}
"""

def write_entry(zf, name, content):
    entry = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    entry.compress_type = zipfile.ZIP_DEFLATED
    zf.writestr(entry, content)

with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
    write_entry(zf, "pack.mcmeta", json.dumps(PACK_MCMETA, indent=2) + "\n")
    write_entry(zf, "assets/minecraft/shaders/core/text.vsh", TEXT_VSH)
    write_entry(zf, "assets/minecraft/shaders/core/text.fsh", TEXT_FSH)

sha1 = hashlib.sha1(open(ZIP_PATH, "rb").read()).hexdigest()
size = os.path.getsize(ZIP_PATH)
print(f"BUILT 26.4.3 PACK: {ZIP_PATH} ({size} bytes)")
print(f"SHA1: {sha1}")

