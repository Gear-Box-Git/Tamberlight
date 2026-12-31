// Hot skin during entry. One box over the ship lights every hull pixel that faces the airflow,
// however many meshes the model has.
shader_type spatial;
render_mode unshaded, blend_add, cull_front, depth_test_disabled, depth_draw_never, shadows_disabled, fog_disabled;
#include "common.gdshaderinc"

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform sampler2D normal_tex : hint_normal_roughness_texture, filter_nearest;
uniform sampler3D noise3 : repeat_enable, filter_linear;
uniform vec3 half_size = vec3(12.0, 5.0, 21.0);
uniform vec3 cabin = vec3(2.6, 2.7, 19.0);
uniform vec3 heading = vec3(0.0, 0.0, -1.0); // ship axes, the way the ship moves
uniform float kelvin = 300.0;
uniform float amount : hint_range(0.0, 1.0) = 0.0;

varying flat mat3 to_local;
varying flat vec3 cam;
varying flat vec3 centre;

void vertex() {
	mat4 inv = inverse(MODEL_MATRIX);
	to_local = mat3(inv);
	cam = (inv * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
}

void fragment() {
	float d = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
	vec3 p = cam + to_local * (mat3(INV_VIEW_MATRIX) * (v.xyz / v.w));
	vec3 q = abs(p) / half_size;
	// Seen from inside the hull, the walls must not glow.
	vec3 c = abs(cam) / cabin;
	if (d <= 0.0 || max(max(q.x, q.y), q.z) > 1.0 || max(max(c.x, c.y), c.z) < 1.0) {
		discard;
	}
	vec3 n = normalize(textureLod(normal_tex, SCREEN_UV, 0.0).xyz * 2.0 - 1.0);
	n = normalize(to_local * (mat3(INV_VIEW_MATRIX) * n));
	float face = dot(n, heading);
	float front = dot(p, heading) / dot(half_size, abs(heading));
	vec3 along = p - heading * dot(p, heading) * 0.86;
	float streak = texture(noise3, along * 0.11 + heading * TIME * 0.35).r - 0.5;
	float fine = texture(noise3, along * 0.43 + heading * TIME * 0.8).r - 0.5;
	float local_k = kelvin * (0.66 + 0.30 * smoothstep(-0.2, 0.95, face) + 0.06 * front + 0.22 * streak + 0.12 * fine);
	ALBEDO = heat_ramp(local_k) * smoothstep(-0.35, 0.45, face) * amount * 0.75;
}
