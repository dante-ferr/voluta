#version 440
// Light added to the desktop: premultiplied color with zero alpha, so the
// compositor adds it to whatever is underneath and dark areas stay dark.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float strength;
};
layout(binding = 1) uniform sampler2D core;
layout(binding = 2) uniform sampler2D halo;
layout(binding = 3) uniform sampler2D spill;
layout(binding = 4) uniform sampler2D desktop;

void main() {
    vec3 seen = texture(desktop, qt_TexCoord0).rgb;
    vec3 light = texture(core, qt_TexCoord0).rgb * 2.2
               + texture(halo, qt_TexCoord0).rgb * 3.2
               + texture(spill, qt_TexCoord0).rgb * 5.0
               // Eyes still wide open: everything is overexposed by its own color.
               + seen * 0.7;
    fragColor = vec4(min(light * strength, vec3(1.0)), 0.0) * qt_Opacity;
}
