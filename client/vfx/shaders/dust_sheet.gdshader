// Thin fast sheet of dust racing outward over the ground from under a ship.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, shadows_disabled, specular_disabled;
#include "common.gdshaderinc"
#include "rooms.gdshaderinc"

uniform sampler2D noise2 : repeat_enable, filter_linear_mipmap;
uniform vec4 colour : source_color = vec4(0.66, 0.44, 0.31, 1.0);
uniform float amount : hint_range(0.0, 1.0) = 0.0;
uniform float ring = 0.25; // where the jet meets the ground, as a part of the disc radius
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform float flow = 0.0; // distance the sheet has run, advanced by the client

varying vec2 pos;
varying vec3 world;
varying flat vec3 up;

void vertex() {
	pos = VERTEX.xz;
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	up = normalize(MODEL_MATRIX[1].xyz);
}

void fragment() {
	float r = length(pos);
	vec2 dir = pos / max(r, 1e-4);
	// Stretch noise along the radius without a seam: sample two copies that travel outward and cross-fade.
	float n = 0.0;
	for (int i = 0; i < 2; i++) {
		float ph = fract(flow + float(i) * 0.5);
		float pull = r - ph * 0.45;
		vec2 uv = dir * (1.4 + float(i) * 0.37) + dir * pull * 0.55 + float(i) * 0.43;
		float fine = texture(noise2, uv * 1.9).r;
		n += (texture(noise2, uv).r * 0.55 + fine * 0.45) * (1.0 - abs(ph * 2.0 - 1.0));
	}
	float shape = smoothstep(ring * 0.25, ring, r) * pow(clamp(1.0 - r, 0.0, 1.0), 1.7);
	float a = smoothstep(0.36, 0.72, n + shape * 0.22) * shape * 2.0;
	NORMAL = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(dir.x * 0.12, 1.0, dir.y * 0.12, 0.0)).xyz);
	ALBEDO = colour.rgb * (0.85 + 0.3 * n);
	ROUGHNESS = 1.0;
	// It needs ground under it: none hangs in the air past the edge of a pad or over a hollow.
	float d = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
	float gap = dot(world - (INV_VIEW_MATRIX * vec4(v.xyz / v.w, 1.0)).xyz, up);
	// Where the ground rises through it, it thins out. Against the sky there is none.
	a *= smoothstep(3.0, 1.0, gap) * smoothstep(0.0, 0.3, gap) * float(d > 0.0 && !in_a_room(world));
	ALPHA = clamp(a * amount, 0.0, 0.85) * through_haze(length(VERTEX));
}
