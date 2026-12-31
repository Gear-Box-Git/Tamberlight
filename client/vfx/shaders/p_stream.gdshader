// Lines carried past the ship by the airflow, in ship axes.
// wrap on: haze and dust fill a box round the ship. wrap off: sparks leave the hull.
shader_type particles;
#include "common.gdshaderinc"

uniform vec3 flow = vec3(0.0, 0.0, 100.0); // m/s in ship axes
uniform vec3 box = vec3(18.0, 12.0, 50.0); // half size, or hull half axes for sparks
uniform bool wrap = true;
uniform float line_length = 3.0;
uniform float line_width = 1.0;

vec3 seeded(uint s) {
	return vec3(hash1(s), hash1(s + 1U), hash1(s + 2U)) * 2.0 - 1.0;
}

void align(inout mat4 t, vec3 v, float len) {
	vec3 y = normalize(v + vec3(1e-4, 0.0, 0.0));
	vec3 x = normalize(cross(y, abs(y.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0)));
	t[0].xyz = x;
	t[1].xyz = y * len;
	t[2].xyz = cross(x, y);
}

void start() {
	uint s = NUMBER * 11U + RANDOM_SEED;
	vec3 r = seeded(s);
	TRANSFORM = mat4(1.0);
	CUSTOM = vec4(hash1(s + 4U), 0.0, hash1(s + 5U), 0.0);
	COLOR = vec4(1.0);
	if (wrap) {
		TRANSFORM[3].xyz = r * box;
		VELOCITY = flow;
	} else {
		vec3 up = -normalize(flow);
		vec3 e = normalize(r + vec3(1e-3));
		vec3 n = normalize(e / box);
		// Shed from the rim, where the flow leaves the hull.
		e = normalize(e - normalize(up * box) * dot(e, normalize(up * box)) * 0.75);
		TRANSFORM[3].xyz = e * box * 0.98;
		VELOCITY = flow * (0.35 + 0.65 * CUSTOM.x) + (n + seeded(s + 7U) * 0.5) * 5.0;
		CUSTOM.w = 0.4 + 0.6 * CUSTOM.z;
	}
	align(TRANSFORM, VELOCITY, 0.1);
}

void process() {
	CUSTOM.y = min(CUSTOM.y + DELTA / LIFETIME, 1.0);
	if (wrap) {
		VELOCITY = flow;
		vec3 p = TRANSFORM[3].xyz;
		p = mod(p + box, box * 2.0) - box;
		TRANSFORM[3].xyz = p;
		vec3 q = abs(p) / box;
		float edge = smoothstep(1.0, 0.6, max(max(q.x, q.y), q.z));
		float ends = smoothstep(0.0, 0.1, CUSTOM.y) * smoothstep(1.0, 0.9, CUSTOM.y);
		CUSTOM.w = edge * ends * (0.35 + 0.65 * CUSTOM.z);
		align(TRANSFORM, VELOCITY, line_length * (0.6 + 0.8 * CUSTOM.x));
	} else {
		VELOCITY += seeded(NUMBER + uint(TIME * 20.0)) * 60.0 * DELTA;
		align(TRANSFORM, VELOCITY, line_length * (0.4 + 0.9 * CUSTOM.x) * (1.0 - 0.5 * CUSTOM.y));
	}
}
