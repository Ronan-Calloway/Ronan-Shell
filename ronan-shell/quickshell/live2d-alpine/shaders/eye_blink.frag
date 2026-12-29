#version 440

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float uBlinkLeft;
    float uBlinkRight;
};

// eye_lid_map.png:
//   R = v ∈ [0, 1] (top of original dark upper lash -> bottom of closed lash)
//   G = 1.0 (Left eye), ~0.5 (Right eye), 0.0 (outside)
//   B = colH / 440.0
//   A = smooth full-socket alpha strictly below eyebrows * (1 - red_bang_guard)
layout(binding = 1) uniform sampler2D source;
layout(binding = 2) uniform sampler2D closedTex;

void main() {
    vec4 m = texture(source, qt_TexCoord0);
    float aSock = m.a;
    if (aSock < 0.005 || m.g < 0.25) {
        fragColor = vec4(0.0);
        return;
    }

    bool isLeft = m.g > 0.75;
    float bAmt = isLeft ? clamp(uBlinkLeft, 0.0, 1.0) : clamp(uBlinkRight, 0.0, 1.0);
    if (bAmt < 0.005) {
        fragColor = vec4(0.0);
        return;
    }

    // Crisp direct artist-plate blink (zero distorted half-lid, zero double lash)
    vec3 blinkCol = texture(closedTex, qt_TexCoord0).rgb;
    float outA = smoothstep(0.0, 0.42, bAmt) * aSock * qt_Opacity;
    fragColor = vec4(blinkCol * outA, outA);
}
