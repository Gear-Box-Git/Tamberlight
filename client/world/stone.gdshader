shader_type spatial;
// Loose stones: the same rock as in cliffs, with the ground's dust lying on and against them.
render_mode diffuse_burley, specular_schlick_ggx;

uniform sampler2D rock_close : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 stone : source_color = vec3(0.64, 0.47, 0.35);
uniform vec3 dust : source_color = vec3(0.68, 0.50, 0.36);

varying vec3 at;
varying vec3 facing;
varying float tone;
varying float size;
varying mat3 to_world;

void vertex() {
	at = VERTEX;
	facing = NORMAL;
	// Another part of the picture and another shade for each size of stone.
	size = length(MODEL_MATRIX[0].xyz);
	tone = fract(size * 977.0);
	to_world = mat3(normalize(MODEL_MATRIX[0].xyz), normalize(MODEL_MATRIX[1].xyz), normalize(MODEL_MATRIX[2].xyz));
}

void fragment() {
	vec3 n = normalize(facing);
	vec3 w = pow(abs(n), vec3(6.0));
	w /= w.x + w.y + w.z;
	vec3 p = at * max(0.22, 0.5 * size) + tone * 7.0;
	vec4 level = vec4(0.5, 0.5, 0.502, 0.502);
	vec4 x = texture(rock_close, p.zy) - level;
	vec4 y = texture(rock_close, p.xz) - level;
	vec4 z = texture(rock_close, p.xy) - level;
	vec3 slope = w.x * vec3(0.0, x.a, x.b) + w.y * vec3(y.b, 0.0, y.a) + w.z * vec3(z.b, z.a, 0.0);
	float bright = x.r * w.x + y.r * w.y + z.r * w.z;
	float lying = clamp(smoothstep(0.55, 0.95, n.y + 1.2 * bright) * 0.45 + smoothstep(0.30, -0.05, at.y), 0.0, 1.0);
	ALBEDO = mix(stone * (0.75 + 0.5 * tone) * (1.0 + 1.5 * bright), dust, lying);
	// Far stones cast no shadow, so the dark along their foot stands in for it.
	ALBEDO *= mix(1.0, 0.35 + 0.65 * smoothstep(0.0, 0.45, at.y), smoothstep(50.0, 110.0, length(VERTEX)));
	ROUGHNESS = 0.92;
	SPECULAR = 0.2;
	NORMAL = normalize((VIEW_MATRIX * vec4(to_world * normalize(n - 2.4 * slope * (1.0 - lying)), 0.0)).xyz);
}
