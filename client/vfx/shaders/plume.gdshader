// All rocket exhaust of one ship: a ray-marched volume per nozzle, one MultiMesh draw.
// The mesh is a box, xy -1..1 and z 0..1, with +Z pointing the way the gas goes.
// INSTANCE_CUSTOM: x power, y half width and z length (both in nozzle radii), w 0 main or lift, 1 thruster puff.
shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_front, depth_test_disabled, depth_draw_never, shadows_disabled, fog_disabled;
#include "common.gdshaderinc"
#include "rooms.gdshaderinc"

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform sampler3D noise3 : repeat_enable, filter_linear;
uniform float air : hint_range(0.0, 1.0) = 0.0;
uniform int steps = 24;
uniform float gain = 1.0;
uniform float flutter = 0.05; // how far a flame flickers; 0 with "Soften bright flashes"
uniform float inside = 1.2; // how far up the bell the box of a main or lift flame begins, in nozzle radii

varying flat vec4 inst;
varying flat vec3 cam;
varying flat float seed;
varying vec3 dir;
varying vec3 wpos;

void vertex() {
	inst = INSTANCE_CUSTOM;
	seed = float(INSTANCE_ID) * 0.37;
	cam = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
	dir = VERTEX - cam;
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

// p in nozzle radii, z along the flow, l plume length.
vec3 vacuum_gas(vec3 p, float l) {
	float r = length(p.xy);
	float f = p.z / l;
	float end = smoothstep(1.0, 0.35, f);
	float n = texture(noise3, vec3(p.xy * 0.16, p.z * 0.035 - TIME * 2.3 + seed)).r;
	// A tight white-hot core, about a third of the nozzle wide, that hardly spreads.
	float rc = 0.27 + 0.010 * p.z;
	float core = exp(-r * r / (rc * rc) * 1.5) * exp(-f * 3.4) * end;
	// Round it a thin blue-violet skin. Faint enough that whatever is behind still shows.
	float rh = 0.62 + 0.052 * p.z;
	float q = r / rh;
	float halo = exp(-q * q * 2.0) * exp(-f * 2.6) * end * (0.7 + 0.6 * n);
	return mix(vec3(1.0, 0.97, 0.99), vec3(0.66, 0.66, 1.0), smoothstep(0.1, 0.6, f)) * core * 3.2
			+ mix(vec3(0.46, 0.46, 0.90), vec3(0.27, 0.22, 0.66), clamp(q, 0.0, 1.0)) * halo * 0.20;
}

vec3 air_gas(vec3 p, float l) {
	float f = p.z / l;
	float n = texture(noise3, vec3(p.xy * 0.20, p.z * 0.07 - TIME * 3.1 + seed)).r - 0.5;
	float n2 = texture(noise3, vec3(p.xy * 0.45, p.z * 0.16 - TIME * 4.7 + seed)).r - 0.5;
	float r = length(p.xy) * (1.0 + (n * 0.9 + n2 * 0.5) * smoothstep(0.05, 0.7, f));
	float rs = mix(0.92, 1.15, smoothstep(0.0, 0.5, f)) * mix(1.0, 0.45, smoothstep(0.55, 1.0, f));
	float end = smoothstep(1.0, 0.3, f);
	float sheath = exp(-pow(r / rs, 2.0) * 2.2) * end * end;
	// Standing shocks: bright knots at a fixed spacing that die away downstream.
	float cell = 2.5;
	float ph = fract(p.z / cell + 0.15);
	float knot_r = 0.16 + 0.62 * abs(ph - 0.5) * 2.0;
	float knot = exp(-pow(r / knot_r, 2.0) * 2.0) * exp(-pow((ph - 0.5) * 3.6, 2.0)) * exp(-p.z * 0.26);
	float core = exp(-r * r / 0.30) * exp(-f * 5.0);
	vec3 warm = mix(vec3(1.0, 0.55, 0.24), vec3(0.62, 0.20, 0.06), smoothstep(0.0, 0.6, f + r * 0.15));
	return warm * sheath * 0.24 + vec3(1.0, 0.78, 0.52) * (core * 0.30 + knot * 1.15 * end) * end;
}

vec3 puff_gas(vec3 p, float l) {
	float r = length(p.xy);
	float f = p.z / l;
	float rh = 0.7 + 0.24 * p.z;
	float n = texture(noise3, vec3(p.xy * 0.2, p.z * 0.12 - TIME * 5.0 + seed)).r;
	return vec3(0.90, 0.94, 1.0) * exp(-r * r / (rh * rh) * 2.0) / rh * exp(-f * 3.2) * smoothstep(1.0, 0.5, f) * (0.55 + 0.9 * n) * 0.6;
}

void fragment() {
	if (inst.x < 0.002) {
		discard;
	}
	vec3 inv = 1.0 / (abs(dir) + 1e-6) * mix(vec3(-1.0), vec3(1.0), step(vec3(0.0), dir));
	vec3 a = (vec3(-1.0, -1.0, 0.0) - cam) * inv;
	vec3 b = (vec3(1.0) - cam) * inv;
	vec3 lo = min(a, b);
	float t0 = clamp(max(max(lo.x, lo.y), lo.z), 0.0, 1.0);
	float len = length(wpos - CAMERA_POSITION_WORLD);
	t0 = max(t0, leave_rooms(CAMERA_POSITION_WORLD, (wpos - CAMERA_POSITION_WORLD) / len) / len);
	float t1 = min(1.0, scene_distance(depth_tex, SCREEN_UV, INV_PROJECTION_MATRIX) / len);
	if (t1 <= t0) {
		discard;
	}
	vec3 scale = vec3(inst.y, inst.y, inst.z);
	vec3 o = cam * scale;
	vec3 d = dir * scale;
	float dt = (t1 - t0) / float(steps);
	float ds = length(d) * dt;
	float t = t0 + dt * dither(FRAGCOORD.xy);
	vec3 sum = vec3(0.0);
	for (int i = 0; i < steps; i++) {
		vec3 p = o + d * t;
		vec3 c;
		if (inst.w > 0.5) {
			c = puff_gas(p, inst.z);
		} else {
			// It comes out of the throat, or the flame would start in the air with a flat end.
			float z = p.z - inside;
			vec3 q = vec3(p.xy, max(z, 0.0));
			float l = inst.z - inside;
			c = mix(vacuum_gas(q, l), air_gas(q, l), air) * smoothstep(-inside, 0.0, z);
		}
		// Keep the box edge from ever showing.
		c *= smoothstep(1.0, 0.7, max(abs(p.x), abs(p.y)) / inst.y);
		sum += c * ds;
		t += dt;
	}
	float flicker = 0.95 + flutter * sin(TIME * 47.0 + seed * 40.0) * sin(TIME * 31.0 + seed * 17.0);
	vec3 glow = min(sum * inst.x * gain * flicker, vec3(6.0));
	float clear = through_haze(t0 * len);
	ALBEDO = glow * clear;
	// The bright core hides some of the sky behind it. The thin gas round it hides nothing, or it would be a
	// black edge by day.
	float bright = dot(glow, vec3(0.3, 0.5, 0.2));
	ALPHA = 0.5 * (1.0 - exp(-0.6 * max(bright - 1.2, 0.0))) * air * (1.0 - step(0.5, inst.w)) * clear;
}
