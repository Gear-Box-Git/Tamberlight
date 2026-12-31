// Glowing gas ahead of the hull and the tail it leaves. One ray-marched box.
shader_type spatial;
render_mode unshaded, blend_add, cull_front, depth_test_disabled, depth_draw_never, shadows_disabled, fog_disabled;
#include "common.gdshaderinc"
#include "rooms.gdshaderinc"

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform sampler3D noise3 : repeat_enable, filter_linear;
uniform mat3 box_to_ship;
uniform vec3 box_offset; // box centre in ship axes
uniform vec3 hull = vec3(5.0, 3.6, 20.5); // half axes of the ellipsoid that stands in for the hull
uniform vec3 heading = vec3(0.0, 0.0, -1.0);
uniform float kelvin = 300.0;
uniform float amount : hint_range(0.0, 1.0) = 0.0;
uniform float tail = 30.0;
uniform int steps = 40;

varying flat vec3 cam;
varying vec3 dir;
varying vec3 wpos;

void vertex() {
	cam = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
	dir = VERTEX - cam;
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 inv = 1.0 / (abs(dir) + 1e-6) * mix(vec3(-1.0), vec3(1.0), step(vec3(0.0), dir));
	vec3 lo = min((vec3(-0.5) - cam) * inv, (vec3(0.5) - cam) * inv);
	float t0 = clamp(max(max(lo.x, lo.y), lo.z), 0.0, 1.0);
	float len = length(wpos - CAMERA_POSITION_WORLD);
	t0 = max(t0, leave_rooms(CAMERA_POSITION_WORLD, (wpos - CAMERA_POSITION_WORLD) / len) / len);
	float t1 = min(1.0, scene_distance(depth_tex, SCREEN_UV, INV_PROJECTION_MATRIX) / len);
	if (t1 <= t0) {
		discard;
	}
	vec3 o = box_to_ship * cam + box_offset;
	vec3 d = box_to_ship * dir / len; // per metre
	float s = t0 * len;
	float s_end = t1 * len;
	float even = (s_end - s) / float(steps);
	s += even * dither(FRAGCOORD.xy);
	vec3 u = normalize(heading / hull);
	float to_m = 1.0 / length(heading / hull);
	vec3 sum = vec3(0.0);
	for (int i = 0; i < steps && s < s_end; i++) {
		vec3 p = o + d * s;
		vec3 e = p / hull;
		float back = -dot(e, u);
		float back_m = max(back, 0.0) * to_m;
		vec3 side = e + u * back;
		float k = back < 0.0 ? length(e) : length(side);
		float grow = 1.0 + 0.004 * back_m;
		float dist = (k - grow) * k / max(length((back < 0.0 ? e : side) / hull), 1e-3);
		vec3 along = p - heading * dot(p, heading) * 0.90;
		float n = texture(noise3, along * 0.075 + heading * TIME * 0.55).r;
		float n2 = texture(noise3, along * 0.21 + heading * TIME * 1.1).r;
		float gas;
		if (back < 0.0) {
			// Stand-off layer: strongest where the hull meets the air head on.
			float w = clamp(-back / max(k, 1e-3), 0.0, 1.0);
			gas = exp(-abs(dist - 0.35) / 0.55) * (0.12 + 0.88 * w) * 0.42 * step(-0.6, dist);
		} else {
			float thick = 0.55 + 0.05 * back_m;
			float rag = smoothstep(0.42, 0.80, n * 0.65 + n2 * 0.35 + 0.06);
			gas = exp(-abs(dist + 0.15 * thick) / thick) * exp(-back_m / tail * 2.6) * rag * 0.30;
			// Grow out of the layer in front, or their join shows as a line across the sky.
			gas = mix(exp(-abs(dist - 0.35) / 0.55) * 0.05 * step(-0.6, dist), gas, smoothstep(0.0, 6.0, back_m));
		}
		float cool = back_m / tail * 420.0 + abs(dist) * 60.0;
		sum += heat_ramp(kelvin + 60.0 - cool) * gas * even;
		s += even;
	}
	// The tail is thin gas and stays redder than the skin.
	ALBEDO = min(sum * amount * 0.34, vec3(4.0)) * through_haze(t0 * len);
}
