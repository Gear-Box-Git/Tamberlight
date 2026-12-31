// A faint cold edge around a ship the scanner has found, laid over its own paint. Fades out near by,
// where lamps and engines show her well enough.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled, fog_disabled;

void fragment() {
	float rim = pow(1.0 - abs(dot(normalize(NORMAL), normalize(VIEW))), 2.0);
	float far = smoothstep(40.0, 250.0, -VERTEX.z);
	ALBEDO = vec3(0.35, 0.42, 0.5) * (0.45 + 1.6 * rim) * far;
}
