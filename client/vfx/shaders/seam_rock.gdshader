shader_type spatial;
// Broken rock with metal in it, in veins and flecks. Heat shows in the metal and the cracks first, and
// spreads into the stone between them.

uniform sampler2D ore : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ore_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ore_r : filter_linear_mipmap_anisotropic, repeat_enable; // green how rough, blue how metallic
uniform sampler2D noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 tint : source_color = vec3(1.0);
uniform vec3 glow : source_color = vec3(1.0, 0.4, 0.1);
uniform float heat : hint_range(0, 1) = 0.0;
uniform bool spent = false; // worked out: the metal is gone

const float SIZE = 0.7; // textures in a metre

varying vec3 at;
varying vec3 way;

void vertex() {
	at = VERTEX;
	way = NORMAL;
}

vec3 three(sampler2D t, float size, vec3 w) {
	return texture(t, at.zy * size).rgb * w.x + texture(t, at.xz * size).rgb * w.y + texture(t, at.xy * size).rgb * w.z;
}

void fragment() {
	vec3 w = pow(abs(way), vec3(12.0));
	w /= w.x + w.y + w.z;
	vec3 skin = three(ore_r, SIZE, w);
	float metal = spent ? 0.0 : skin.b;
	vec3 base = pow(three(ore, SIZE, w), vec3(2.2)) * tint;
	// A hole is left where each bit of metal was.
	ALBEDO = spent ? base * (1.0 - 0.7 * skin.b) : base * (1.0 + 0.8 * metal);
	METALLIC = metal;
	ROUGHNESS = skin.g;

	vec2 x = texture(ore_n, at.zy * SIZE).xy * 2.0 - 1.0;
	vec2 y = texture(ore_n, at.xz * SIZE).xy * 2.0 - 1.0;
	vec2 z = texture(ore_n, at.xy * SIZE).xy * 2.0 - 1.0;
	vec3 bent = way + vec3(0.0, x.y, x.x) * w.x + vec3(y.x, 0.0, y.y) * w.y + vec3(z.x, z.y, 0.0) * w.z;
	NORMAL = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(normalize(bent), 0.0)).xyz);

	float crack = 1.0 - smoothstep(0.0, 0.035 + 0.05 * heat, abs(three(noise, 0.55, w).r - 0.5));
	float fine = three(noise, 1.7, w).r;
	// The middle, where the tool points, is hottest.
	float near = 1.0 - smoothstep(0.1, 0.75, length(at.xy));
	float h = smoothstep(0.05, 0.9, heat);
	float first = max(crack, metal);
	EMISSION = glow * h * (first * (1.0 + 1.4 * near) + near * h * (0.10 + 0.30 * fine));
}
