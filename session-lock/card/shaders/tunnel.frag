#version 440
// The dark of a tunnel around its arched mouth, soft-edged. Sizes in pixels.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec4 base;
    vec2 size;
    float radius;   // half the width of the mouth
    float softness; // half the width of the blurred edge
};

// Distance outside an arch: a semicircle over straight sides and a flat floor,
// centred on the screen.
float arch(vec2 p, float r) {
    float spring = -0.35 * r;
    if (p.y < spring)
        return length(vec2(p.x, p.y - spring)) - r;
    // Rounded floor corners, wider than the blur so no crease shows.
    float corner = 0.45 * r;
    vec2 d = vec2(abs(p.x), p.y) - vec2(r, 1.35 * r) + corner;
    return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - corner;
}

void main() {
    vec2 p = (qt_TexCoord0 - 0.5) * size;
    float alpha = smoothstep(-softness, softness, arch(p, radius));
    fragColor = vec4(base.rgb * alpha, alpha) * qt_Opacity;
}
