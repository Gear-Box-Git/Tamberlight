// A soft grey puff that turns to the camera. The noise is cheap and moves as the puff ages.
shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

// Seconds. Each instance's matrix is not a turn and a size: its columns are [width, when it began,
// how long it lasts], the line it lies along, and its velocity. See sparks.gd.
uniform float clock = 0.0;

varying vec4 tone;

void vertex() {
	tone = COLOR;
	float age = (clock - MODEL_MATRIX[0].y) / MODEL_MATRIX[0].z;
	float left = 1.0 - age;
	vec3 c = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz + MODEL_MATRIX[2].xyz * age * MODEL_MATRIX[0].z, 1.0)).xyz;
	tone.a *= min(left, age * 8.0);
	VERTEX = c + vec3(VERTEX.xy * MODEL_MATRIX[0].x * (1.0 + 2.0 * age), 0.0);
	if (left <= 0.0) {
		VERTEX = vec3(0.0); // gone out: nothing to draw
	}
}

void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float wave = sin(q.x * 7.0 + tone.a * 9.0) * sin(q.y * 6.0 - tone.a * 7.0) + 0.5 * sin((q.x + q.y) * 13.0);
	float r = length(q) * (1.0 + 0.14 * wave);
	ALBEDO = tone.rgb;
	ALPHA = tone.a * smoothstep(1.0, 0.15, r);
}
