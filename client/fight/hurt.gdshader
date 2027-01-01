shader_type canvas_item;
// What the player sees while hurt: a blurred picture, red edges, and darkness closing in.
uniform sampler2D screen : hint_screen_texture, repeat_disable, filter_linear_mipmap;
uniform float blur : hint_range(0.0, 1.0) = 0.0;
uniform float red : hint_range(0.0, 1.5) = 0.0;
uniform float dark : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	float side = length((UV - 0.5) * vec2(2.0, 1.8));
	float edge = smoothstep(0.35, 1.35, side);
	// Worst at the sides, so that whoever is hurt can still aim, if badly.
	vec3 seen = textureLod(screen, SCREEN_UV, blur * mix(1.4, 4.5, smoothstep(0.1, 0.8, side))).rgb;
	float grey = dot(seen, vec3(0.3, 0.59, 0.11));
	seen = mix(seen, vec3(grey), dark * 0.7);
	seen = mix(seen, vec3(0.30, 0.02, 0.01), clamp(edge * red, 0.0, 0.85));
	seen *= 1.0 - dark * mix(0.55, 1.0, edge);
	if (dark > 0.99) {
		seen *= 0.12;
	}
	COLOR = vec4(seen, 1.0);
}
