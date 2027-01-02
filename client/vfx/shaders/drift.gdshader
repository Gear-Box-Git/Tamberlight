// Dust the wind carries past the camera: thin grains, long low streams, or gust fronts. One MultiMesh whose instances are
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
uniform float size = 1.0; // how high a stream or front stands, metres. 0 for grains
uniform vec3 lit = vec3(0.0); // light that hangs in the air of a storm
uniform vec2 slope = vec2(0.0); // how much the ground rises for each metre along x and z
uniform float sparks : hint_range(0.0, 1.0) = 0.0; // metal dust glints, and is charged

varying flat float fade;
varying flat float seed;
varying float view_z;
varying flat float glint;
varying flat float spark;

void vertex() {
	uint s = uint(INSTANCE_ID) * 5U + 17U;
	seed = hash1(s);
	vec3 born = vec3(seed, hash1(s + 1U), hash1(s + 2U)) * 2.0 - 1.0;
	vec3 p = mod(born * box + run + box, box * 2.0) - box;
	vec3 q = abs(p) / box;
	fade = smoothstep(1.0, 0.6, max(q.x, q.z));
	// It comes in gusts: what was lifted together stays together.
	float gust = smoothstep(0.34, 0.62, textureLod(noise2, born.xz * 0.23 + 0.31, 0.0).r);
	vec2 corner = VERTEX.xy;
	vec3 a = mat3(MODELVIEW_MATRIX) * wind;
	glint = 0.0;
	spark = 0.0;
	if (size > 0.0) {
		float r = size * (0.6 + 0.8 * hash1(s + 3U));
		fade *= mix(0.25, 1.0, gust);
		// These stand on the ground, at the node's own height, and trail out along the wind.
		vec3 c = (MODELVIEW_MATRIX * vec4(p.x, r * 0.55 + dot(p.xz, slope), p.z, 1.0)).xyz;
		vec3 along = normalize(a + vec3(1e-5)) * r * mix(9.0, 1.9, smoothstep(1.0, 4.0, size));
		// Seen along the wind they would be all length and no width.
		float end_on = abs(dot(normalize(along), normalize(c)));
		vec3 across = normalize(cross(c, MODELVIEW_MATRIX[1].xyz)) * r * 2.2;
		vec3 high = MODELVIEW_MATRIX[1].xyz * r;
		VERTEX = c + mix(along, across, end_on * end_on) * corner.x + high * corner.y;
	} else {
		vec3 c = (MODELVIEW_MATRIX * vec4(p, 1.0)).xyz;
		a *= 0.018;
		if (sparks > 0.0) {
			uint beat = uint(TIME * 16.0) * 977U;
			a *= 0.45;
			glint = step(0.9, hash1(s + beat)) * sparks;
			if (hash1(s + beat + 3U) < 0.008 * sparks) {
				spark = 1.0;
				a = (vec3(hash1(s + beat + 4U), hash1(s + beat + 5U), hash1(s + beat + 6U)) - 0.5) * 0.22;
			}
		}
		vec3 side = normalize(cross(a, c) + vec3(1e-6));
		float px = 2.0 * -c.z / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);
		float w = max(0.005, px * 0.8);
		fade *= clamp(0.005 / w, 0.08, 1.0) * smoothstep(1.0, 0.6, q.y) * mix(0.35, 1.0, gust);
		fade = mix(fade, 1.0, spark);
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
		// Torn into threads along the wind, thickest at the ground, and nothing at its rim.
		float n = texture(noise2, UV * vec2(0.55, 0.22) + vec2(seed * 7.1, seed * 3.7)).r;
		float fine = texture(noise2, UV * vec2(0.9, 1.6) + vec2(seed * 3.3, seed * 9.7)).r;
		float body = (1.0 - q.x * q.x) * (1.0 - q.x * q.x) * smoothstep(-1.0, 0.45, q.y) * smoothstep(1.0, 0.45, q.y);
		float d = textureLod(depth_tex, SCREEN_UV, 0.0).r;
		vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
		a *= smoothstep(0.22, 1.0, body * 0.9 + n * 0.5 + fine * 0.45 - 0.3) * mix(0.62, 0.42, smoothstep(1.0, 4.0, size));
		a *= clamp((-v.z / v.w - view_z) / (size * 0.7), 0.0, 1.0) * smoothstep(0.8 + size * 0.5, 3.0 + size * 1.5, view_z);
	} else {
		a *= (1.0 - q.x * q.x) * (1.0 - q.y * q.y) * smoothstep(0.25, 0.7, view_z) * 0.8;
	}
	EMISSION = vec3(0.35, 0.55, 1.0) * spark * 14.0 + colour.rgb * glint * 0.15 + lit * (1.0 - spark);
	ALBEDO = colour.rgb * (1.0 - spark);
	ROUGHNESS = 1.0;
	ALPHA = clamp(a, 0.0, 1.0);
}

// Light goes through a haze of grains, so the side away from the sun is not black.
void light() {
	float w = dot(NORMAL, LIGHT) * 0.5 + 0.5;
	DIFFUSE_LIGHT += LIGHT_COLOR * ATTENUATION / PI * (0.3 + 0.7 * w * w);
}
