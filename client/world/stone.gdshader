shader_type spatial;
// Loose stones: the same rock as in cliffs, with the ground's dust lying on and against them.
render_mode diffuse_burley, specular_schlick_ggx;

uniform sampler2D rock_close : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 stone : source_color = vec3(0.64, 0.47, 0.35);
uniform vec3 dust : source_color = vec3(0.68, 0.50, 0.36);

// As in terrain.rs: how high a loose stone of size 1 reaches, and no such stone stands higher than a knee.
const float TOP = 0.98;
const float KNEE = 0.6;

varying vec3 at;
varying vec3 facing;
varying float tone;
varying float size;
varying float high; // Metres over the ground.
varying mat3 to_world;

// 0 to 1 and the same for every stone of one size. Smooth, so that rounding never makes it jump.
float luck(float s, float k) {
	return 0.5 + 0.5 * sin(s * (1700.0 + 531.0 * k) + k * 2.0);
}

void vertex() {
	size = length(MODEL_MATRIX[0].xyz);
	tone = luck(size, 0.0);
	to_world = mat3(normalize(MODEL_MATRIX[0].xyz), normalize(MODEL_MATRIX[1].xyz), normalize(MODEL_MATRIX[2].xyz));
	high = VERTEX.y * size;
	// Loose stones are black in COLOR. The big boulders are solid and keep the shape people meet.
	if (COLOR.r < 0.5) {
		// Each lies on another of its sides.
		float a = luck(size, 1.0) * 6.28;
		float b = luck(size, 2.0) * 6.28;
		mat3 roll = mat3(vec3(1.0, 0.0, 0.0), vec3(0.0, cos(a), sin(a)), vec3(0.0, -sin(a), cos(a)))
				* mat3(vec3(cos(b), sin(b), 0.0), vec3(-sin(b), cos(b), 0.0), vec3(0.0, 0.0, 1.0));
		vec3 p = roll * VERTEX;
		vec3 n = roll * NORMAL;
		// The ground is this far up a wide one. Press it flat instead of burying it, or only a round cap shows.
		float ground = max(size * TOP - KNEE, 0.0) / size;
		float press = min(1.0, (TOP - ground) / (TOP - 0.1));
		vec3 wide = vec3(mix(0.75, 1.25, luck(size, 3.0)), 0.8 * press, mix(0.7, 1.05, luck(size, 4.0)));
		float lean = (luck(size, 5.0) - 0.5) * 0.5;
		float lift = TOP - (TOP - 0.16) * press;
		p = p * wide;
		p.x += lean * p.y;
		p.y += lift;
		n = n / wide;
		n.y -= lean * n.x;
		VERTEX = p;
		NORMAL = normalize(n);
		high = (p.y - ground) * size;
	}
	at = VERTEX;
	facing = NORMAL;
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
	float foot = min(0.16 + 0.06 * size, 0.3 * size);
	float lying = clamp(smoothstep(0.55, 0.95, n.y + 1.2 * bright) * 0.4 + smoothstep(foot, -0.2 * foot, high + bright * foot), 0.0, 1.0);
	ALBEDO = mix(stone * (0.7 + 0.6 * tone) * (1.0 + 1.9 * bright), dust, lying);
	// Far stones cast no shadow, so the dark along their foot stands in for it.
	ALBEDO *= mix(1.0, 0.35 + 0.65 * smoothstep(0.0, 0.45 * min(size, 0.8), high), smoothstep(50.0, 110.0, length(VERTEX)));
	ROUGHNESS = 0.92;
	SPECULAR = 0.2;
	NORMAL = normalize((VIEW_MATRIX * vec4(to_world * normalize(n - 2.4 * slope * (1.0 - lying)), 0.0)).xyz);
}
