#version 440
// Keeps only the light parts of the desktop, in their own colors.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float threshold;
};
layout(binding = 1) uniform sampler2D source;

void main() {
    vec3 c = texture(source, qt_TexCoord0).rgb;
    float luma = dot(c, vec3(0.2126, 0.7152, 0.0722));
    // Saturated lights count too, though their luminance is low.
    float level = max(luma, max(c.r, max(c.g, c.b)) * 0.75);
    fragColor = vec4(c * smoothstep(threshold, threshold + 0.35, level), 1.0) * qt_Opacity;
}
