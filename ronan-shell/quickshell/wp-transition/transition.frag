#version 440

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float progress;
    float effectType;
    float aspect;
    vec2 focal;
    vec4 accentColor;
};

layout(binding = 1) uniform sampler2D oldTex;
layout(binding = 2) uniform sampler2D newTex;

void main() {
    vec2 uv = qt_TexCoord0;
    float p = clamp(progress, 0.0, 1.0);

    if (p <= 0.0001) {
        fragColor = texture(oldTex, uv) * qt_Opacity;
        return;
    }
    if (p >= 0.9999) {
        fragColor = texture(newTex, uv) * qt_Opacity;
        return;
    }

    vec4 col = vec4(0.0);

    if (effectType < 0.5) {
        // 0: Radial reveal with glowing accent halo ring
        vec2 d = (uv - focal) * vec2(aspect, 1.0);
        float dist = length(d);

        float mx = max(focal.x, 1.0 - focal.x) * aspect;
        float my = max(focal.y, 1.0 - focal.y);
        float maxR = length(vec2(mx, my));
        float feather = max(0.16, 0.18 * min(aspect, 1.0));
        float rOuter = p * (maxR + feather);
        float rInner = max(0.0, rOuter - feather);

        float m = 1.0 - smoothstep(rInner, rOuter, dist);
        vec4 cOld = texture(oldTex, uv);
        vec4 cNew = texture(newTex, uv);
        col = mix(cOld, cNew, m);

        float ringCenter = 0.5 * (rInner + rOuter);
        float ringDist = abs(dist - ringCenter) / (feather * 0.65);
        float ring = max(0.0, 1.0 - ringDist);
        ring = ring * ring * 0.30 * (1.0 - p * 0.65);
        col.rgb += accentColor.rgb * ring;

    } else if (effectType < 1.5) {
        // 1: Diagonal wipe with luminous accent laser sheen
        vec2 dir = normalize(vec2(0.88 * aspect, 0.48));
        float proj = dot(uv * vec2(aspect, 1.0), dir);
        float span = abs(aspect * dir.x) + abs(dir.y);
        float feather = max(0.18, span * 0.16);
        float pos = -feather + p * (span + 2.0 * feather);

        float m = 1.0 - smoothstep(pos - feather * 0.5, pos + feather * 0.5, proj);
        vec4 cOld = texture(oldTex, uv);
        vec4 cNew = texture(newTex, uv);
        col = mix(cOld, cNew, m);

        float sheenDist = abs(proj - pos) / (feather * 0.60);
        float sheen = max(0.0, 1.0 - sheenDist);
        sheen = sheen * sheen * 0.28 * (1.0 - p * 0.50);
        col.rgb += accentColor.rgb * sheen;

    } else if (effectType < 2.5) {
        // 2: Center-out symmetrical curtain bloom + gentle zoom on old
        float sOld = 1.0 + 0.028 * p;
        vec2 uvOld = (uv - 0.5) / sOld + 0.5;
        vec4 cOld = texture(oldTex, uvOld);
        vec4 cNew = texture(newTex, uv);

        float distX = abs(uv.x - 0.5);
        float feather = 0.16;
        float reach = p * (0.5 + feather);
        float m = 1.0 - smoothstep(max(0.0, reach - feather), reach, distX);
        col = mix(cOld, cNew, m);

        float edgeDist = abs(distX - max(0.0, reach - feather * 0.5)) / (feather * 0.55);
        float glow = max(0.0, 1.0 - edgeDist);
        glow = glow * glow * 0.22 * (1.0 - p * 0.60);
        col.rgb += accentColor.rgb * glow;

    } else {
        // 3: Smooth cinematic zoom crossfade
        float sNew = 1.045 - 0.045 * p;
        vec2 uvNew = (uv - 0.5) / sNew + 0.5;
        vec4 cOld = texture(oldTex, uv);
        vec4 cNew = texture(newTex, uvNew);
        col = mix(cOld, cNew, p);
    }

    fragColor = vec4(col.rgb, 1.0) * qt_Opacity;
}

