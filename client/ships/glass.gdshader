shader_type spatial;
// Window glass. Dark from outside, clearer for people aboard, and solid far off, where the rooms are not drawn.
// Writes no depth, so flames and other glass behind it still show.
render_mode blend_mix, depth_draw_never, cull_disabled;

uniform vec4 tint : source_color;
uniform float roughness = 0.06;
uniform float solid_from = 42.0;
uniform float solid_at = 60.0;
instance uniform float clear : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	ALBEDO = tint.rgb;
	ROUGHNESS = roughness;
	SPECULAR = 0.5;
	float near_alpha = tint.a * mix(1.0, 0.25, clear);
	ALPHA = mix(near_alpha, 1.0, smoothstep(solid_from, solid_at, length(VERTEX)));
}
