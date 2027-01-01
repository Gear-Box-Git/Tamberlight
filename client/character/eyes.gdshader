shader_type spatial;
// An eye: the iris lies a little way behind a clear, wet cornea, so it shifts as you look from the side,
// and every lamp shows as a small sharp spot. The picture covers 31.4 mm.

uniform sampler2D picture : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float iris = 0.191; // its radius in the picture
uniform vec3 iris_colour : source_color = vec3(0.5); // with recolour at 1, for a player's own choice: see PersonLook
uniform float recolour = 0.0;
uniform float iris_light = 0.11; // how bright the picture's own iris is
uniform float depth = 0.0021; // metres from the cornea to the iris, at the middle

varying vec3 dish; // the iris's own normal

void fragment() {
	vec2 off = UV - 0.5;
	float r = length(off) / iris;
	// The directions of the picture's axes over the surface, in metres for the whole picture.
	vec3 px = dFdx(VERTEX), py = dFdy(VERTEX);
	vec2 ux = dFdx(UV), uy = dFdy(UV);
	float det = ux.x * uy.y - uy.x * ux.y;
	vec2 uv = UV;
	vec3 mid = NORMAL;
	if (abs(det) > 1e-12) {
		vec3 t = (px * uy.y - py * ux.y) / det;
		vec3 b = (py * ux.x - px * uy.x) / det;
		float in_front = 1.0 - smoothstep(0.0, 1.0, r);
		vec3 across = VIEW - NORMAL * dot(VIEW, NORMAL);
		vec3 to = -across / max(dot(VIEW, NORMAL), 0.45) / 1.34 * depth * in_front;
		uv += vec2(dot(to, t) / dot(t, t), dot(to, b) / dot(b, b));
		// The iris is a shallow dish: its far side from a lamp catches the light.
		mid = normalize(NORMAL - 0.55 * (normalize(t) * off.x + normalize(b) * off.y) / iris * (1.0 - smoothstep(0.9, 1.1, r)));
	}
	ALBEDO = texture(picture, uv).rgb;
	float within = 1.0 - smoothstep(0.88, 1.06, length(uv - 0.5) / iris);
	ALBEDO = mix(ALBEDO, iris_colour * dot(ALBEDO, vec3(0.3, 0.6, 0.1)) / iris_light, within * recolour);
	LIGHT_VERTEX = VERTEX;
	ROUGHNESS = 0.08;
	SPECULAR = 0.12; // the sky only: lids and brows hide most of it, and light() adds the lamps
	METALLIC = 0.0;
	AO = 0.75;
	AO_LIGHT_AFFECT = 0.0;
	dish = mid;
}

void light() {
	// Light spreads inside the white of an eye, so its shaded side is never hard.
	float lit = max((dot(dish, LIGHT) + 0.25) / 1.25, 0.0);
	DIFFUSE_LIGHT += lit * ATTENUATION * LIGHT_COLOR / PI;
	vec3 h = normalize(LIGHT + VIEW);
	float nh = clamp(dot(NORMAL, h), 0.0, 1.0);
	// A lamp-sized spot with a soft halo.
	float spot = smoothstep(0.9930, 0.9965, nh) * 2.2 + pow(nh, 300.0) * 0.5;
	SPECULAR_LIGHT += spot * ATTENUATION * LIGHT_COLOR * step(0.0, dot(NORMAL, LIGHT)) / PI;
}
