// A soft grey puff that turns to the camera. The noise is cheap and moves as the puff ages.
shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

varying vec4 tone;

void vertex() {
	tone = COLOR;
	vec3 c = (MODELVIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	VERTEX = c + vec3(VERTEX.xy * length(MODEL_MATRIX[0].xyz), 0.0);
}

void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float wave = sin(q.x * 7.0 + tone.a * 9.0) * sin(q.y * 6.0 - tone.a * 7.0) + 0.5 * sin((q.x + q.y) * 13.0);
	float r = length(q) * (1.0 + 0.14 * wave);
	ALBEDO = tone.rgb;
	ALPHA = tone.a * smoothstep(1.0, 0.15, r);
}
