shader_type spatial;
// Full-screen haze: 2x2 QuadMesh, big extra_cull_margin, render_priority -128 (before glass and particles).
// Grey alpha instead of reading the screen: no screen copy, and transparents still sort normally.
render_mode unshaded, blend_premul_alpha, depth_test_disabled, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;

#include "atmosphere.gdshaderinc"

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
uniform int view_steps : hint_range(4, 16) = 12;

void vertex() {
	POSITION = vec4(VERTEX.xy, 1.0, 1.0);
}

float ign(vec2 p) {
	return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));
}

void fragment() {
	float depth = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, 1.0, 1.0);
	vec3 ray = v.xyz / -v.z; // view ray with z = -1 for perspective cameras
	float len = length(ray);
	vec3 dir = mat3(INV_VIEW_MATRIX) * (ray / len);
	// Reverse Z: 0 is the cleared far plane.
	float z = 1.0 / max(depth * INV_PROJECTION_MATRIX[2][3] + INV_PROJECTION_MATRIX[3][3], 1e-12);
	if (depth > 0.0 && atmo_unseen(z * len)) {
		discard;
	}
	vec3 trans;
	vec3 light = atmo_scatter(dir, depth <= 0.0 ? -1.0 : z * len, view_steps, trans);
	float n = ign(FRAGCOORD.xy) + ign(FRAGCOORD.yx + 37.0) - 1.0;
	light *= 1.0 + 0.012 * n; // about one 8-bit step after tonemapping
	ALBEDO = light;
	ALPHA = 1.0 - dot(trans, vec3(0.2126, 0.7152, 0.0722));
}
