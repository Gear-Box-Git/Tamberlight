// A thin bright star that turns to the camera: impacts, muzzles, decoys and blasts.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

varying vec4 glow;

void vertex() {
	glow = COLOR;
	vec3 c = (MODELVIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	float px = 2.0 * max(-c.z, 0.01) / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);
	VERTEX = c + vec3(VERTEX.xy * max(length(MODEL_MATRIX[0].xyz), px * 3.0), 0.0);
}

void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float r = length(q);
	float ball = exp(-r * r * 14.0);
	float rays = exp(-abs(q.x * q.y) * 260.0) * exp(-r * 4.0) * 0.6;
	float a = (ball + rays) * smoothstep(1.0, 0.7, r);
	ALBEDO = glow.rgb * (0.5 + ball * 1.5);
	ALPHA = clamp(a * glow.a, 0.0, 1.0);
}
