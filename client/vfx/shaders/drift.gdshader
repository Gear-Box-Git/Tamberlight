// Dust the wind carries past the camera: thin grains, or soft low drifts. One MultiMesh whose instances are
// placed here from their number, in a box that goes with the camera. Nothing jumps when the world is moved.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, specular_disabled;
#include "common.gdshaderinc"
#include "rooms.gdshaderinc"

uniform sampler2D noise2 : repeat_enable, filter_linear_mipmap;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform vec4 colour : source_color = vec4(0.66, 0.44, 0.31, 1.0);
uniform vec3 box = vec3(12.0, 5.0, 12.0); // half size, y up
uniform vec3 run; // metres the wind has gone past the camera, in the node's axes, kept within the box
uniform vec3 wind = vec3(1.0, 0.0, 0.0);
uniform float amount : hint_range(0.0, 1.0) = 0.0;
uniform float size = 1.0; // of a drift, metres. 0 for grains

varying flat float fade;
varying flat float seed;
varying float view_z;

void vertex() {
	uint s = uint(INSTANCE_ID) * 5U + 17U;
	seed = hash1(s);
	vec3 p = mod((vec3(seed, hash1(s + 1U), hash1(s + 2U)) * 2.0 - 1.0) * box + run + box, box * 2.0) - box;
	vec3 q = abs(p) / box;
	fade = smoothstep(1.0, 0.6, max(q.x, q.z));
	vec2 corner = VERTEX.xy;
	if (size > 0.0) {
		float r = size * (0.6 + 0.8 * hash1(s + 3U));
		p.y = r * (0.1 + 0.3 * hash1(s + 4U)); // these stand on the ground, at the node's own height
		vec3 c = (MODELVIEW_MATRIX * vec4(p, 1.0)).xyz;
		VERTEX = c + vec3(corner * vec2(1.7, 0.7) * r, 0.0);
	} else {
		vec3 c = (MODELVIEW_MATRIX * vec4(p, 1.0)).xyz;
		vec3 a = mat3(MODELVIEW_MATRIX) * wind * 0.012;
		vec3 side = normalize(cross(a, c) + vec3(1e-6));
		float px = 2.0 * -c.z / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);
		float w = max(0.004, px * 0.8);
		fade *= clamp(0.004 / w, 0.05, 1.0) * smoothstep(1.0, 0.6, q.y);
		VERTEX = c + a * corner.y + side * corner.x * w;
	}
	NORMAL = (VIEW_MATRIX * vec4(MODEL_NORMAL_MATRIX * vec3(0.0, 1.0, 0.0), 0.0)).xyz;
	view_z = -VERTEX.z;
}

void fragment() {
	if (in_a_room((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz)) {
		discard;
	}
	vec2 q = UV * 2.0 - 1.0;
	float a = fade * amount;
	if (size > 0.0) {
		float r2 = dot(q, q);
		float n = texture(noise2, UV * vec2(0.5, 0.25) + vec2(seed * 7.1, seed * 3.7)).r;
		float d = textureLod(depth_tex, SCREEN_UV, 0.0).r;
		vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
		a *= smoothstep(0.35, 1.0, max(1.0 - r2, 0.0) * 0.8 + n * 0.8 - 0.25) * 0.7;
		a *= clamp((-v.z / v.w - view_z) / (size * 0.7), 0.0, 1.0) * smoothstep(0.8, 3.0, view_z);
	} else {
		a *= (1.0 - q.x * q.x) * (1.0 - q.y * q.y) * smoothstep(0.25, 0.7, view_z) * 0.7;
	}
	ALBEDO = colour.rgb;
	ROUGHNESS = 1.0;
	ALPHA = clamp(a, 0.0, 1.0);
}

// Light goes through a haze of grains, so the side away from the sun is not black.
void light() {
	float w = dot(NORMAL, LIGHT) * 0.5 + 0.5;
	DIFFUSE_LIGHT += LIGHT_COLOR * ATTENUATION / PI * (0.3 + 0.7 * w * w);
}
