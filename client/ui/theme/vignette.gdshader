shader_type canvas_item;
// Darkens the corners, where the HUD text sits, and leaves the middle alone.
uniform float strength : hint_range(0.0, 1.0) = 0.55;

void fragment() {
	vec2 p = abs(UV - 0.5) * 2.0;
	float corner = smoothstep(0.45, 1.0, p.x) * smoothstep(0.1, 0.95, p.y);
	float edge = smoothstep(0.9, 1.6, length(p));
	COLOR = vec4(vec3(0.02, 0.025, 0.03), strength * max(corner, edge));
}
