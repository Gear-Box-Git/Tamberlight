shader_type canvas_item;
// The set round the gear fades into the screen behind it, darker towards its edges.
uniform vec2 fade = vec2(0.05, 0.08);
uniform float shade : hint_range(0.0, 1.0) = 0.6;

void fragment() {
	vec4 c = texture(TEXTURE, UV);
	vec2 in_from = smoothstep(vec2(0.0), fade, UV) * smoothstep(vec2(0.0), fade, 1.0 - UV);
	float out_from = smoothstep(0.35, 0.72, length((UV - vec2(0.5)) * vec2(1.0, 0.9)));
	COLOR = vec4(c.rgb * (1.0 - shade * out_from), c.a * in_from.x * in_from.y);
}
