shader_type spatial;
// Belt rock, for copies of the shared forms and for the pieces of large rocks alike.
// COLOR: dust, fresh rock, tone, ore. INSTANCE_CUSTOM on copies: angle, turn rate, radius, ore.
// No sky light: in the belt a shadow is black but for a trace, and the sky's own light assumes ground below.
render_mode ambient_light_disabled;

uniform sampler2D noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 rock_mid : source_color = vec3(0.42, 0.38, 0.34);
uniform vec3 rock_dark : source_color = vec3(0.29, 0.262, 0.24);
uniform vec3 fresh : source_color = vec3(0.51, 0.465, 0.42);
uniform vec3 dust : source_color = vec3(0.47, 0.425, 0.38);
uniform vec3 ore : source_color = vec3(0.47, 0.36, 0.28);
uniform float smallest = 0.0032; // Radius over distance. Smaller rocks are points.
uniform float since = 0.0; // Seconds since the angles were worked out.

varying vec3 place;
varying vec3 rock_normal;
varying float ore_here;
varying vec3 smooth_normal;

void vertex() {
	bool copy = INSTANCE_CUSTOM.z > 0.0;
	place = VERTEX;
	rock_normal = NORMAL;
	ore_here = COLOR.a;
	if (copy) {
		place *= INSTANCE_CUSTOM.z;
		ore_here = INSTANCE_CUSTOM.w;
		float a = INSTANCE_CUSTOM.x + INSTANCE_CUSTOM.y * since;
		mat3 spin = mat3(vec3(cos(a), 0.0, -sin(a)), vec3(0.0, 1.0, 0.0), vec3(sin(a), 0.0, cos(a)));
		VERTEX = spin * VERTEX;
		NORMAL = spin * NORMAL;
		if (INSTANCE_CUSTOM.z < smallest * length(MODEL_MATRIX[3].xyz - CAMERA_POSITION_WORLD)) {
			VERTEX = vec3(0.0);
		}
		// Keeps two copies of one form from showing the same marks.
		place += MODEL_MATRIX[0].xyz * 370.0 / INSTANCE_CUSTOM.z;
	}
}

// Weighted by facing, so nothing stretches.
vec4 around(vec3 p, vec3 w, float size) {
	return texture(noise, p.zy / size) * w.x + texture(noise, p.xz / size) * w.y + texture(noise, p.xy / size) * w.z;
}

void fragment() {
	vec3 w = pow(abs(normalize(rock_normal)), vec3(4.0));
	w /= w.x + w.y + w.z;
	float far = length(VERTEX);
	// Each layer fades out before it turns to shimmer or shows that it repeats.
	vec4 level = vec4(0.5, 0.35, 0.502, 0.502);
	vec4 wide = mix(around(place, w, 512.0), level, smoothstep(6000.0, 30000.0, far));
	vec4 mid = mix(around(place, w, 48.0), level, smoothstep(700.0, 3500.0, far));
	vec4 grit = mix(around(place, w, 5.0), level, smoothstep(60.0, 350.0, far));

	float blotch = clamp(COLOR.b + (wide.r - 0.5) * 0.6 + (mid.r - 0.5) * 0.4, 0.0, 1.0);
	vec3 c = mix(rock_dark, rock_mid, smoothstep(0.2, 0.8, blotch));
	c = mix(c, fresh, clamp(COLOR.g * 0.55 + smoothstep(0.62, 0.8, mid.r) * 0.2, 0.0, 1.0));
	c = mix(c, dust, smoothstep(0.25, 0.8, COLOR.r + (wide.r - 0.5) * 0.6) * 0.7);
	// Good ore shows as rusty veins on bare rock. Never bright: a scanner finds it, not the eye.
	float vein = 1.0 - smoothstep(0.0, 0.05, abs(wide.r * 0.55 + mid.r * 0.45 - 0.5));
	// Too fine to see from afar, where only a tint is left.
	vein = mix(vein, 0.15, smoothstep(700.0, 3500.0, far));
	float vein_here = vein * smoothstep(0.5, 1.1, ore_here) * (1.0 - COLOR.r);
	c = mix(c, ore, vein_here * 0.4);
	c *= 0.8 + 0.4 * mid.r;
	c *= 1.0 + (grit.r - 0.5) * 0.6;
	ALBEDO = c;
	EMISSION = c * 0.0025;

	vec3 n = normalize(NORMAL);
	smooth_normal = n;
	vec3 side = normalize(cross(n, vec3(0.31, 0.2, 0.93)));
	vec2 bump = (wide.ba - 0.502) * 0.35 + (mid.ba - 0.502) * 0.5 + (grit.ba - 0.502) * 0.5;
	bump *= 1.0 - 0.5 * COLOR.r;
	NORMAL = normalize(n - side * bump.x - cross(n, side) * bump.y);
}

void light() {
	// Dusty rock scatters more evenly than a matt wall. The second term softens the shadow map's
	// noise where the sun only grazes the mesh.
	float n = max(dot(NORMAL, LIGHT), 0.0);
	float v = max(dot(NORMAL, VIEW), 0.05);
	float dusty = mix(n, n / (n + v), 0.35) * smoothstep(0.0, 0.14, dot(smooth_normal, LIGHT));
	DIFFUSE_LIGHT += dusty * ATTENUATION * LIGHT_COLOR / PI;
}
