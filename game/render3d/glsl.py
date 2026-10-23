"""GLSL for the voxel diorama renderer."""

MAX_LIGHTS = 32
MAX_OCC = 40

SHADOW_VS = """#version 330
uniform mat4 uLightVP;
uniform mat4 uModel;
in vec3 in_pos;
void main() { gl_Position = uLightVP * uModel * vec4(in_pos, 1.0); }
"""
SHADOW_FS = """#version 330
void main() {}
"""

MAIN_VS = """#version 330
uniform mat4 uVP;
uniform mat4 uModel;
uniform mat4 uLightVP;
uniform float uTime;
uniform float uWind;
in vec3 in_pos;
in vec3 in_nrm;
in vec3 in_col;
in float in_ao;
in float in_emit;
out vec3 vPos;
out vec3 vN;
out vec3 vCol;
out float vAO;
out float vEmit;
out float vWater;
out vec4 vLS;
void main() {
    float bits = floor(in_emit * 0.5) * 2.0;
    vEmit = in_emit - bits;
    float water = mod(bits, 4.0) >= 2.0 ? 1.0 : 0.0;
    float foliage = bits >= 4.0 ? 1.0 : 0.0;
    vec4 wp = uModel * vec4(in_pos, 1.0);
    // Leaves breathe in the wind; water swells a little.
    float sway = sin(uTime * 1.3 + wp.x * 0.21 + wp.z * 0.17) + 0.5 * sin(uTime * 2.9 + wp.y * 0.5);
    wp.x += foliage * sway * 0.22 * uWind;
    wp.z += foliage * sway * 0.12 * uWind;
    wp.y += water * (sin(uTime * 1.1 + wp.x * 0.35) * 0.08 + sin(uTime * 1.7 + wp.z * 0.5) * 0.05);
    vPos = wp.xyz;
    vN = normalize(mat3(uModel) * in_nrm);
    vCol = in_col;
    vAO = in_ao;
    vWater = water;
    vLS = uLightVP * wp;
    gl_Position = uVP * wp;
}
"""

MAIN_FS = """#version 330
uniform sampler2DShadow uShadow;
uniform vec3 uSunDir;      // direction TO the sun/moon
uniform vec3 uSunCol;
uniform vec3 uSkyAmb;
uniform vec3 uGroundAmb;
uniform vec4 uLP[%(N)d];  // xyz, radius
uniform vec4 uLC[%(N)d];  // rgb, intensity
uniform int uNL;
uniform vec4 uOcc[%(O)d];  // contact shadows: xyz, radius
uniform int uNOcc;
uniform float uEmitGain;
uniform float uEmitScale;
uniform vec3 uFogCol;
uniform float uMist;
uniform float uMistBase;
uniform float uTime;
uniform vec3 uEye;         // direction toward the camera
uniform vec3 uSkyTop;
uniform vec3 uSkyHorizon;
uniform float uTint;       // tint strength for hover / mood
uniform vec3 uTintCol;
uniform float uAlpha;      // < 1: screen-door dissolve (fading figures)
uniform float uRim;        // a soft rim light that lifts characters off the set
uniform vec4 uCore;        // the diorama's floor rectangle (x0, z0, x1, z1); the world beyond it softens away
uniform vec3 uHaze;        // what the surroundings fade into with distance
uniform float uHazeAmt;
uniform float uRingOn;     // 0 (portraits, tools): plain opaque output
in vec3 vPos;
in vec3 vN;
in vec3 vCol;
in float vAO;
in float vEmit;
in float vWater;
in vec4 vLS;
out vec4 frag;

float bayer(vec2 p) {
    ivec2 i = ivec2(mod(p, 4.0));
    int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
    return (float(m[i.y * 4 + i.x]) + 0.5) / 16.0;
}

float shadowAt(vec4 ls, float bias) {
    vec3 p = ls.xyz / ls.w * 0.5 + 0.5;
    if (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0 || p.z > 1.0) return 1.0;
    float s = 0.0;
    vec2 texel = 1.0 / vec2(textureSize(uShadow, 0));
    for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++)
            s += texture(uShadow, vec3(p.xy + vec2(x, y) * texel * 1.25, p.z - bias));
    return s / 9.0;
}

void main() {
    if (uAlpha < 0.999 && bayer(gl_FragCoord.xy) > uAlpha) discard;
    vec3 n = normalize(vN);
    vec3 albedo = vCol;
    if (vWater > 0.5) {
        // Ripples: perturb the normal with a few travelling waves.
        float w1 = sin(vPos.x * 0.9 + uTime * 1.6) + sin(vPos.z * 1.3 - uTime * 1.2);
        float w2 = sin((vPos.x + vPos.z) * 2.1 + uTime * 2.7);
        n = normalize(vec3(0.0, 1.0, 0.0) + vec3(w1 * 0.06 + w2 * 0.03, 0.0, w2 * 0.05 - w1 * 0.02));
    }
    // Soft contact shadows under people, so they sit on the floor in any light.
    float cs = 1.0;
    for (int i = 0; i < uNOcc; i++) {
        vec4 o = uOcc[i];
        float h = vPos.y - o.y;
        if (h > -0.6 && h < 2.5 && n.y > 0.5) {
            float d = length((vPos.xz - o.xz) * vec2(1.0, 1.15));
            cs *= 1.0 - 0.6 * (1.0 - smoothstep(o.w * 0.25, o.w, d)) * (1.0 - clamp(h / 2.5, 0.0, 1.0));
        }
    }
    // Hemispheric sky/ground ambient, darkened in crevices by baked voxel AO.
    float up = n.y * 0.5 + 0.5;
    vec3 amb = mix(uGroundAmb, uSkyAmb, up) * vAO * cs;
    // The sun (or moon), with soft PCF shadows.
    float ndl = max(dot(n, uSunDir), 0.0);
    float bias = 0.0012 + 0.0025 * (1.0 - ndl);
    float sh = ndl > 0.0 ? shadowAt(vLS, bias) : 0.0;
    vec3 light = amb + uSunCol * ndl * sh * mix(0.8, 1.0, vAO);
    vec3 spec = vec3(0.0);
    vec3 V = normalize(uEye);
    // Point lights: lamps, candles, hearths, the pot.
    vec3 glow = vec3(0.0);
    for (int i = 0; i < uNL; i++) {
        vec3 L = uLP[i].xyz - vPos;
        float d = length(L);
        float r = uLP[i].w;
        if (d < r) {
            float q = d / r;
            float att = (1.0 - q * q);
            att *= att;
            vec3 Ld = L / max(d, 1e-3);
            float nl = max(dot(n, Ld), 0.0) * 0.85 + 0.15;
            vec3 c = uLC[i].rgb * uLC[i].a;
            light += c * att * nl * mix(0.55, 1.0, vAO) * mix(1.0, cs, 0.8);
            glow += c * att * att;
            if (vWater > 0.5) {
                vec3 H = normalize(Ld + V);
                spec += c * att * pow(max(dot(n, H), 0.0), 60.0) * 3.0;
            }
        }
    }
    // Rim: a breath of sky light around silhouettes.
    float rim = pow(1.0 - max(dot(n, V), 0.0), 3.0) * uRim;
    float eg = uEmitGain * uEmitScale;
    vec3 col = albedo * light + albedo * vEmit * eg + vEmit * eg * 0.15 + rim * (uSkyAmb + uSunCol * 0.15);
    if (vWater > 0.5) {
        // Fresnel sky reflection and a sun/moon glitter path.
        float fr = 0.25 + 0.75 * pow(1.0 - max(dot(n, V), 0.0), 4.0);
        vec3 R = reflect(-V, n);
        vec3 sky = mix(uSkyHorizon, uSkyTop, clamp(R.y * 1.4, 0.0, 1.0));
        vec3 H = normalize(uSunDir + V);
        spec += uSunCol * sh * pow(max(dot(n, H), 0.0), 220.0) * 6.0;
        col = mix(col, sky, fr * 0.7) + spec;
    }
    // Exponential height fog: the valley breathes mist at dawn and night, lit by the lamps.
    float h = max(vPos.y - uMistBase, 0.0);
    float mist = uMist * exp(-h * 0.07);
    col = mix(col, uFogCol + glow * 0.25, clamp(mist, 0.0, 0.85));
    col = mix(col, uTintCol * max(light, vec3(0.4)), uTint);
    // Beyond the diorama: fade into the haze, and tell the post pass how much to blur (alpha).
    float blurw = 0.0;
    if (uRingOn > 0.5) {
        vec2 dq = max(uCore.xy - vPos.xz, vPos.xz - uCore.zw);
        float dout = length(max(dq, vec2(0.0)));
        col = mix(col, uHaze, smoothstep(24.0, 170.0, dout) * uHazeAmt);
        blurw = smoothstep(3.0, 44.0, dout);
    }
    frag = vec4(col, uRingOn > 0.5 ? blurw : 1.0);
}
""" % {"N": MAX_LIGHTS, "O": MAX_OCC}

SKY_VS = """#version 330
in vec2 in_pos;
out vec2 vUV;
void main() { vUV = in_pos * 0.5 + 0.5; gl_Position = vec4(in_pos, 0.9999, 1.0); }
"""
SKY_FS = """#version 330
uniform vec3 uTop;
uniform vec3 uHorizon;
uniform vec3 uBottom;
uniform float uStars;
uniform float uTime;
uniform vec2 uSun;      // screen-space sun (uv), for a soft glow
uniform vec3 uSunCol;
uniform float uSunVis;
in vec2 vUV;
out vec4 frag;
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
void main() {
    float y = vUV.y;
    vec3 c = y > 0.45 ? mix(uHorizon, uTop, smoothstep(0.45, 1.0, y)) : mix(uBottom, uHorizon, smoothstep(0.0, 0.45, y));
    // Stars: chunky square points that twinkle.
    vec2 g = floor(vUV * vec2(320.0, 180.0));
    float s = hash(g);
    if (s > 0.996 && y > 0.35) {
        float tw = 0.5 + 0.5 * sin(uTime * (1.0 + s * 5.0) + s * 60.0);
        c += vec3(0.9, 0.92, 1.0) * uStars * tw * 1.4;
    }
    float d = distance(vUV * vec2(1.78, 1.0), uSun * vec2(1.78, 1.0));
    c += uSunCol * uSunVis * (exp(-d * 9.0) * 0.9 + exp(-d * 2.5) * 0.25);
    frag = vec4(c, 1.0);
}
"""

# Post-processing (fullscreen triangle).
POST_VS = """#version 330
out vec2 vUV;
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    vUV = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""


# Downsample with optional soft threshold, separable blur, radial light scattering.
DOWN = """#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uSrc;
uniform vec2 uTexel;       // 1/src size
uniform float uThreshold;  // <0: no threshold
uniform float uKnee;
vec3 s(vec2 o) { return texture(uSrc, vUV + o * uTexel).rgb; }
void main() {
    vec3 a = s(vec2(-2, -2)), b = s(vec2(0, -2)), c = s(vec2(2, -2));
    vec3 d = s(vec2(-1, -1)), e = s(vec2(1, -1));
    vec3 f = s(vec2(-2, 0)), g = s(vec2(0, 0)), h = s(vec2(2, 0));
    vec3 i = s(vec2(-1, 1)), j = s(vec2(1, 1));
    vec3 k = s(vec2(-2, 2)), l = s(vec2(0, 2)), m = s(vec2(2, 2));
    vec3 col = (d + e + i + j) * 0.125 + (a + c + k + m) * 0.03125 + (b + f + h + l) * 0.0625 + g * 0.125;
    if (uThreshold >= 0.0) {
        float br = max(col.r, max(col.g, col.b));
        float soft = clamp(br - uThreshold + uKnee, 0.0, 2.0 * uKnee);
        soft = soft * soft / (4.0 * uKnee + 1e-4);
        float contrib = max(soft, br - uThreshold) / max(br, 1e-4);
        col *= contrib;
    }
    frag = vec4(col, 1.0);
}
"""

BLUR = """#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uSrc;
uniform vec2 uDir;   // texel step in uv
void main() {
    vec3 c = texture(uSrc, vUV).rgb * 0.227027;
    c += texture(uSrc, vUV + uDir * 1.3846).rgb * 0.3162162;
    c += texture(uSrc, vUV - uDir * 1.3846).rgb * 0.3162162;
    c += texture(uSrc, vUV + uDir * 3.2308).rgb * 0.0702703;
    c += texture(uSrc, vUV - uDir * 3.2308).rgb * 0.0702703;
    frag = vec4(c, 1.0);
}
"""

RAYS = """#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uSrc;
uniform vec2 uOrigin;   // uv of the light source
uniform float uDecay;
uniform float uDensity;
void main() {
    vec2 uv = vUV;
    vec2 delta = (uv - uOrigin) * (uDensity / 40.0);
    float illum = 1.0;
    vec3 acc = vec3(0.0);
    for (int i = 0; i < 40; i++) {
        uv -= delta;
        acc += texture(uSrc, uv).rgb * illum;
        illum *= uDecay;
    }
    frag = vec4(acc / 40.0, 1.0);
}
"""
