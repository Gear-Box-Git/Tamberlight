// A short bright line along each instance's Y axis, turned to the camera. Rounds, beams, sparks.
// Instance colour carries brightness above 1; it never gets thinner than a pixel, so that rounds
// show from the same distance on every screen and at every graphics level.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

// Seconds. Each instance's matrix is not a turn and a size: its columns are [width, when it began,
// how long it lasts], the line it lies along, and its velocity. See sparks.gd.
uniform float clock = 0.0;
// Of the way to the camera, per metre: a dust storm hides what is far.
uniform float haze = 0.0;
uniform float min_pixels = 1.4;
// 1 with "Soften bright flashes": beams, which stand still, swell and fade. What flies is left as it is.
uniform float soft = 0.0;

varying vec4 glow;

void vertex() {
	glow = COLOR;
	float age = (clock - MODEL_MATRIX[0].y) / MODEL_MATRIX[0].z;
	float left = 1.0 - age;
	vec3 c = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz + MODEL_MATRIX[2].xyz * age * MODEL_MATRIX[0].z, 1.0)).xyz;
	glow.a = clamp(left * 3.0, 0.0, 1.0);
	if (soft > 0.5 && dot(MODEL_MATRIX[2].xyz, MODEL_MATRIX[2].xyz) == 0.0) {
		float swell = sin(PI * clamp(age, 0.0, 1.0));
		glow.a = swell * swell;
	}
	vec3 a = mat3(VIEW_MATRIX) * MODEL_MATRIX[1].xyz;
	vec3 at = c + a * VERTEX.y;
	vec3 side = normalize(cross(a, at) + vec3(1e-6));
	float px = 2.0 * max(-at.z, 0.01) / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);
	float w = max(MODEL_MATRIX[0].x, px * min_pixels);
	VERTEX = at + side * VERTEX.x * w;
	if (left <= 0.0) {
		VERTEX = vec3(0.0); // gone out: nothing to draw
	}
}

void fragment() {
	vec2 q = abs(UV * 2.0 - 1.0);
	float core = exp(-q.x * q.x * 9.0);
	ALBEDO = glow.rgb * (0.35 + core);
	ALPHA = (1.0 - q.x * q.x) * smoothstep(1.0, 0.55, q.y) * glow.a * exp(-haze * length(VERTEX));
}
