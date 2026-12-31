// A short bright line along each instance's Y axis, turned to the camera. Rounds, beams, sparks.
// Instance colour carries brightness above 1; it never gets thinner than a pixel, so that rounds
// show from the same distance on every screen and at every graphics level.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

uniform float min_pixels = 1.4;

varying vec4 glow;

void vertex() {
	glow = COLOR;
	vec3 c = (MODELVIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 a = (MODELVIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	vec3 at = c + a * VERTEX.y;
	vec3 side = normalize(cross(a, at) + vec3(1e-6));
	float px = 2.0 * max(-at.z, 0.01) / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);
	float w = max(length(MODEL_MATRIX[0].xyz), px * min_pixels);
	VERTEX = at + side * VERTEX.x * w;
}

void fragment() {
	vec2 q = abs(UV * 2.0 - 1.0);
	float core = exp(-q.x * q.x * 9.0);
	ALBEDO = glow.rgb * (0.35 + core);
	ALPHA = (1.0 - q.x * q.x) * smoothstep(1.0, 0.55, q.y) * glow.a;
}
