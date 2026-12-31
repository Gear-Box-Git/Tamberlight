// Dust thrown out along the ground, then slowing and rolling up. Positions are in the ground anchor's axes.
shader_type particles;
#include "common.gdshaderinc"

uniform vec3 source;
uniform float ring = 10.0;
uniform float push = 20.0;
uniform float size = 8.0;
uniform vec3 wind = vec3(0.0);

void start() {
	uint s = NUMBER * 7U + RANDOM_SEED;
	float ang = hash1(s) * TAU;
	vec3 d = vec3(cos(ang), 0.0, sin(ang));
	float k = hash1(s + 1U);
	TRANSFORM = mat4(1.0);
	TRANSFORM[3].xyz = source + d * ring * (0.75 + 0.5 * hash1(s + 2U)) + vec3(0.0, 0.5, 0.0);
	VELOCITY = d * push * (0.45 + 0.75 * k) + vec3(0.0, 0.4 + 1.4 * hash1(s + 3U), 0.0);
	CUSTOM = vec4(hash1(s + 4U) * TAU, 0.0, hash1(s + 5U), 0.55 + 0.75 * hash1(s + 6U));
	// Red keeps the height of the ground it rose from.
	COLOR = vec4(source.y, 1.0, 1.0, 1.0);
}

void process() {
	CUSTOM.y = min(CUSTOM.y + DELTA / LIFETIME, 1.0);
	float age = CUSTOM.y;
	VELOCITY = mix(wind, VELOCITY, exp(-1.25 * DELTA));
	vec3 p = TRANSFORM[3].xyz * 0.16;
	vec3 swirl = vec3(sin(p.z * 1.7 + TIME * 0.7), sin(p.x * 1.3 + p.z * 0.9 + TIME), sin(p.x * 1.9 - TIME * 0.6));
	VELOCITY += (swirl * 1.7 + vec3(0.0, 1.9 * (1.0 - age), 0.0)) * DELTA;
	CUSTOM.x += (CUSTOM.z - 0.5) * 0.9 * DELTA;
	float s = size * CUSTOM.w * mix(0.22, 1.0, 1.0 - (1.0 - age) * (1.0 - age));
	TRANSFORM[0].xyz = vec3(s, 0.0, 0.0);
	TRANSFORM[1].xyz = vec3(0.0, s, 0.0);
	TRANSFORM[2].xyz = vec3(0.0, 0.0, s);
	TRANSFORM[3].y = max(TRANSFORM[3].y, COLOR.r + s * 0.22);
}
