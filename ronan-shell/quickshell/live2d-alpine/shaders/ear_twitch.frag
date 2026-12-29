#version 440

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float uBend;
    float uPinX;
    float uPinY;
    float uDirX;
    float uDirY;
    float uSpan;
    float uAspect;
    float uPull;
};

layout(binding = 1) uniform sampler2D source;

void main() {
    vec2 uv = qt_TexCoord0;
    vec2 aspectScale = vec2(uAspect, 1.0);
    vec2 dir = normalize(vec2(uDirX, uDirY));

    vec2 rel = (uv - vec2(uPinX, uPinY)) * aspectScale;
    float along = dot(rel, dir);
    float u = clamp(along / max(uSpan, 0.001), 0.0, 1.0);

    // Base anchored solidly at hair tuft; nonlinear tip-weighted rotation + elastic drag bend
    float w = pow(u, 1.6);
    float angle = -(uBend + uPull) * (0.14 * w + 0.05 * u);
    float ca = cos(angle);
    float sa = sin(angle);
    vec2 rotRel = vec2(
        rel.x * ca - rel.y * sa,
        rel.x * sa + rel.y * ca
    );

    vec2 srcUv = (rotRel / aspectScale) + vec2(uPinX, uPinY);
    if (srcUv.x < 0.0 || srcUv.x > 1.0 || srcUv.y < 0.0 || srcUv.y > 1.0) {
        fragColor = vec4(0.0);
        return;
    }

    vec4 col = texture(source, srcUv);
    fragColor = col * qt_Opacity;
}

