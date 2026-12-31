// Breath on the inside of a helmet visor. Put it on a full-screen ColorRect.
shader_type canvas_item;

uniform sampler2D screen_tex : hint_screen_texture, repeat_disable, filter_linear_mipmap;
uniform sampler2D noise2 : repeat_enable, filter_linear_mipmap;
uniform float fog : hint_range(0.0, 1.0) = 0.0;
uniform vec4 tint : source_color = vec4(0.93, 0.93, 0.92, 1.0);

void fragment() {
	vec2 p = (UV - vec2(0.5, 1.02)) * vec2(1.0, 1.35);
	float n = texture(noise2, UV * vec2(1.6, 0.9)).r;
	float fine = texture(noise2, UV * vec2(9.0, 5.0)).r;
	// Grows up from the mouth and shrinks back to it.
	float reach = mix(0.10, 0.78, fog);
	float a = smoothstep(reach, reach * 0.25, length(p) + (n - 0.5) * 0.22);
	a *= smoothstep(0.0, 0.25, fog) * (0.82 + 0.3 * (fine - 0.5));
	vec3 blur = textureLod(screen_tex, SCREEN_UV, 3.2 * a).rgb;
	float lum = dot(blur, vec3(0.3, 0.6, 0.1));
	COLOR = vec4(mix(blur, tint.rgb * (0.22 + 0.85 * lum), a * 0.6), smoothstep(0.0, 0.12, a));
}
