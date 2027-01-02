// A thin bright star that turns to the camera: impacts, muzzles, decoys and blasts.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

// Seconds. Each instance's matrix is not a turn and a size: its columns are [width, when it began,
// how long it lasts], the line it lies along, and its velocity. See sparks.gd.
uniform float clock = 0.0;
// Of the way to the camera, per metre: a dust storm hides what is far.
uniform float haze = 0.0;
// 1 with "Soften bright flashes": each swells and fades.
uniform float soft = 0.0;

varying vec4 glow;

void vertex() {
	glow = COLOR;
	float age = (clock - MODEL_MATRIX[0].y) / MODEL_MATRIX[0].z;
	float left = 1.0 - age;
	vec3 c = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz + MODEL_MATRIX[2].xyz * age * MODEL_MATRIX[0].z, 1.0)).xyz;
	glow.a = left * left;
	if (soft > 0.5) {
		float swell = sin(PI * clamp(age, 0.0, 1.0));
		glow.a = swell * swell;
	}
	float px = 2.0 * max(-c.z, 0.01) / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);
	VERTEX = c + vec3(VERTEX.xy * max(MODEL_MATRIX[0].x * (1.0 + age * 0.7), px * 3.0), 0.0);
	if (left <= 0.0) {
		VERTEX = vec3(0.0); // gone out: nothing to draw
	}
}

void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float r = length(q);
	float ball = exp(-r * r * 14.0);
	float rays = exp(-abs(q.x * q.y) * 260.0) * exp(-r * 4.0) * 0.6;
	float a = (ball + rays) * smoothstep(1.0, 0.7, r);
	ALBEDO = glow.rgb * (0.5 + ball * 1.5);
	ALPHA = clamp(a * glow.a, 0.0, 1.0) * exp(-haze * length(VERTEX));
}
