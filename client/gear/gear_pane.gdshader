// The coated glass of a sight that is looked through: clear in the middle, bluer and shinier at a slant.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec3 base : source_color = vec3(0.6, 0.75, 0.9);
uniform float roughness = 0.05;

void fragment() {
	float slant = 1.0 - abs(dot(normalize(NORMAL), normalize(VIEW)));
	ALBEDO = base;
	ROUGHNESS = roughness;
	ALPHA = mix(0.05, 0.55, pow(slant, 3.0));
}
