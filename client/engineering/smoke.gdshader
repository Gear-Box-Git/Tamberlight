// Smoke and scorching laid over a whole unit: it comes out of the machine, so it is thickest round the edges of the front and
// licks upwards. Everything is in the unit's own space.
shader_type spatial;
render_mode blend_mix, depth_draw_never, shadows_disabled, specular_disabled;

uniform float amount = 0.5; // 0 none to 1 black
uniform vec3 soot : source_color = vec3(0.022, 0.019, 0.017);

varying vec3 local;
varying vec3 facing;

float hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float noise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = smoothstep(0.0, 1.0, fract(p));
	return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
			mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void vertex() {
	local = VERTEX;
	facing = NORMAL;
}

void fragment() {
	// Stretched upwards, as smoke runs.
	vec3 p = local * vec3(1.0, 0.45, 1.0);
	float cloud = noise(p * 14.0 + 3.0) * 0.55 + noise(p * 37.0) * 0.33 + noise(local.yzx * 95.0) * 0.12;
	float edge = max(smoothstep(0.05, 0.21, abs(local.x)), smoothstep(-0.02, 0.17, local.y)) * 0.28;
	float thick = smoothstep(0.0, 0.42, cloud + edge + amount - 1.02);
	ALBEDO = soot;
	ROUGHNESS = 1.0;
	ALPHA = thick * mix(0.80, 0.94, amount);
}
