#version 440

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float uTime;
    float uGust;
    float uPinX;
    float uPinY;
    float uDirX;
    float uDirY;
    float uSpan;
    float uAmp;
    float uAspect;
};

layout(binding = 1) uniform sampler2D source;

void main() {
    vec2 uv = qt_TexCoord0;
    vec2 aspectScale = vec2(uAspect, 1.0);
    vec2 dir = normalize(vec2(uDirX, uDirY));
    vec2 perp = vec2(-dir.y, dir.x);

    // Distance along scarf from pinned shoulder/back base toward free tip (0..1)
    vec2 rel = (uv - vec2(uPinX, uPinY)) * aspectScale;
    float along = dot(rel, dir);
    float u = clamp(along / max(uSpan, 0.001), 0.0, 1.0);

    // Quadratic pin weight: base locked solid (u=0 -> w=0), free tip bends naturally
    float w = u * u;
    float wSoft = smoothstep(0.0, 0.16, u) * mix(0.35, 1.0, u);

    // Multi-frequency traveling wind wave with phase delay (no uniform water-wave look)
    float breezeBase = 0.22 + 0.78 * uGust;
    float wave1 = sin(uTime * 2.15 - u * 3.80) * 0.65;
    float wave2 = sin(uTime * 3.75 - u * 6.40 + 1.1) * 0.35;
    float wave = (wave1 + wave2) * breezeBase;

    // Gentle gravity sag when wind settles
    float sag = (1.0 - uGust) * 0.22 * w;

    float disp = (wave * uAmp * w) + (sag * uAmp * 0.55);

    // Subtle arc-length pullback along dir so cloth does not stretch like rubber
    float pullback = (disp * disp) * 2.2 * wSoft;

    vec2 displacedRel = rel - perp * disp + dir * pullback;
    vec2 srcUv = (displacedRel / aspectScale) + vec2(uPinX, uPinY);

    if (srcUv.x < 0.0 || srcUv.x > 1.0 || srcUv.y < 0.0 || srcUv.y > 1.0) {
        fragColor = vec4(0.0);
        return;
    }

    vec4 col = texture(source, srcUv);
    fragColor = col * qt_Opacity;
}

