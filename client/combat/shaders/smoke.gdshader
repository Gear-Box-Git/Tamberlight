// A soft grey puff that turns to the camera. The noise is cheap and moves as the puff ages.
shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

// Seconds. Each instance's matrix is not a turn and a size: its columns are [width, when it began,
// how long it lasts], the line it lies along, and its velocity. See sparks.gd.
uniform float clock = 0.0;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
const float TURN = 1.2;

varying vec4 tone;
varying flat float birth;
varying flat float old;

void vertex() {
	tone = COLOR;
	float age = (clock - MODEL_MATRIX[0].y) / MODEL_MATRIX[0].z;
	float left = 1.0 - age;
	birth = fract(MODEL_MATRIX[0].y * 7.31 + MODEL_MATRIX[3].x * 1.7) * 9.0;
	old = age;
	vec3 c = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz + MODEL_MATRIX[2].xyz * age * MODEL_MATRIX[0].z, 1.0)).xyz;
	tone.a *= min(left, age * 8.0);
	VERTEX = c + vec3(VERTEX.xy * MODEL_MATRIX[0].x * (1.0 + 2.0 * age), 0.0);
	if (left <= 0.0) {
		VERTEX = vec3(0.0); // gone out: nothing to draw
	}
}

float hash(vec2 p) {
	p = fract(p * vec2(0.1031, 0.1030));
	p += dot(p, p.yx + 33.33);
	return fract((p.x + p.y) * p.x);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = smoothstep(0.0, 1.0, fract(p));
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float body = 1.0 - dot(q, q); // nothing is left at the edge of the square, or the square would show
	if (body <= 0.0) {
		discard;
	}
	// Lumps that turn over as it ages, different in every puff.
	vec2 p = q * 1.7 + vec2(birth * 3.7, birth * 1.9 - TURN * old);
	float n = noise(p) * 0.65 + noise(p * 2.7 + 5.1) * 0.35;
	float d = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
	float soft = clamp((-v.z / v.w + VERTEX.z) / 0.35, 0.0, 1.0); // no straight line where it meets a wall
	ALBEDO = tone.rgb * (0.8 + 0.5 * n);
	ALPHA = tone.a * smoothstep(0.0, 0.9, body * (0.45 + 1.1 * n)) * soft * smoothstep(0.15, 0.9, -VERTEX.z);
}
