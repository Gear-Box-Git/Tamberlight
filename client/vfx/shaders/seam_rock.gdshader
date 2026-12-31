shader_type spatial;
// Rock with ore in it. Heat shows in the cracks first, and spreads into the stone between them.

uniform sampler2D stone : filter_linear_mipmap, repeat_enable;
uniform sampler2D noise : filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(0.62, 0.5, 0.42);
uniform vec3 glow : source_color = vec3(1.0, 0.4, 0.1);
uniform float heat : hint_range(0, 1) = 0.0;

varying vec3 at;
varying vec3 way;

void vertex() {
	at = VERTEX;
	way = NORMAL;
}

vec3 three(sampler2D t, float size) {
	vec3 w = pow(abs(way), vec3(4.0));
	w /= w.x + w.y + w.z;
	return texture(t, at.zy * size).rgb * w.x + texture(t, at.xz * size).rgb * w.y + texture(t, at.xy * size).rgb * w.z;
}

void fragment() {
	float n = three(noise, 0.55).r;
	float crack = 1.0 - smoothstep(0.0, 0.035 + 0.05 * heat, abs(n - 0.5));
	float fine = three(noise, 1.7).r;
	vec3 base = pow(three(stone, 0.8), vec3(2.2)) * tint;
	ALBEDO = base * mix(1.0, 0.35, crack) * (0.7 + 0.6 * fine);
	ROUGHNESS = 0.95;
	// The middle, where the tool points, is hottest.
	float near = 1.0 - smoothstep(0.1, 0.75, length(at.xy));
	float h = smoothstep(0.05, 0.9, heat);
	EMISSION = glow * h * (crack * (1.0 + 1.4 * near) + near * h * (0.10 + 0.30 * fine));
}
