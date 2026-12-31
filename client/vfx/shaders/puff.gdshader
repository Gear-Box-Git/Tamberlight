// Soft lit puff for dust and steam. Particle custom data: x turn (radians), y age 0-1, z random 0-1.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, specular_disabled;
#include "common.gdshaderinc"
#include "rooms.gdshaderinc"

uniform sampler2D noise2 : repeat_enable, filter_linear_mipmap;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform vec4 colour : source_color = vec4(0.66, 0.44, 0.31, 1.0);
uniform float density : hint_range(0.0, 1.0) = 0.5;
uniform float soft = 1.5; // metres of fade against solid things
uniform float fade_in = 0.12;
uniform float forward = 0.5; // extra light when looking towards the sun

varying flat vec3 rnd; // age, random, turn
varying flat float strength; // what age and haze leave of it
varying float view_z;

void vertex() {
	rnd = vec3(INSTANCE_CUSTOM.y, INSTANCE_CUSTOM.z, INSTANCE_CUSTOM.x);
	vec3 c = (MODELVIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	float s = length(MODEL_MATRIX[0].xyz);
	float cs = cos(rnd.z);
	float sn = sin(rnd.z);
	VERTEX = c + vec3(mat2(vec2(cs, sn), vec2(-sn, cs)) * VERTEX.xy * s, 0.0);
	NORMAL = vec3(0.0, 0.0, 1.0);
	view_z = -VERTEX.z;
	strength = smoothstep(0.0, fade_in, rnd.x) * pow(max(1.0 - rnd.x, 0.0), 1.3) * density * through_haze(-c.z);
	// The oldest are the largest, and too thin to see: they would be painted for nothing.
	if (strength < 0.006) {
		VERTEX = vec3(0.0);
	}
}

void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float r2 = dot(q, q);
	if (r2 >= 1.0 || in_a_room((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz)) {
		discard;
	}
	vec2 nuv = UV * 0.42 + vec2(rnd.y * 7.13, rnd.y * 3.71);
	float drift = rnd.x * 0.10;
	float n = texture(noise2, nuv + vec2(drift, 0.0)).r * 0.62 + texture(noise2, nuv * 2.7 - vec2(0.0, drift)).r * 0.38;
	float body = (1.0 - r2);
	float a = smoothstep(0.30, 0.95, body * 0.75 + n * 0.75 - 0.22 - rnd.x * 0.12) * smoothstep(0.0, 0.35, body);
	a *= strength;
	if (a < 0.002) {
		discard;
	}
	float d = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
	a *= clamp((-v.z / v.w - view_z) / soft, 0.0, 1.0) * smoothstep(0.3, 0.3 + soft, view_z);
	float cs = cos(rnd.z);
	float sn = sin(rnd.z);
	vec2 b = mat2(vec2(cs, sn), vec2(-sn, cs)) * vec2(q.x, -q.y);
	NORMAL = normalize(vec3(b + (n - 0.5) * 1.2, sqrt(1.0 - r2) + 0.35));
	ALBEDO = colour.rgb * (0.80 + 0.35 * n);
	ROUGHNESS = 1.0;
	ALPHA = clamp(a, 0.0, 1.0) * colour.a * COLOR.a;
}

void light() {
	float w = dot(NORMAL, LIGHT) * 0.5 + 0.5;
	float g = pow(clamp(dot(-LIGHT, VIEW), 0.0, 1.0), 6.0) * forward;
	DIFFUSE_LIGHT += LIGHT_COLOR * ATTENUATION / PI * (w * w + g);
}
