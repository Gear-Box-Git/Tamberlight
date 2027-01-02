shader_type spatial;
// Belt rock, for copies of the shared forms and for the pieces of large rocks alike.
// COLOR: dust, fresh rock, tone, ore. INSTANCE_CUSTOM on copies: angle, turn rate, radius, ore.
// No sky light: in the belt a shadow is nearly black, and the sky's own light assumes ground below.
render_mode ambient_light_disabled;

uniform sampler2D noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 rock_mid : source_color = vec3(0.42, 0.38, 0.34);
uniform vec3 rock_dark : source_color = vec3(0.29, 0.262, 0.24);
uniform vec3 fresh : source_color = vec3(0.51, 0.465, 0.42);
uniform vec3 dust : source_color = vec3(0.47, 0.425, 0.38);
uniform vec3 ore : source_color = vec3(0.47, 0.36, 0.28);
uniform float smallest = 0.0032; // Radius over distance. Smaller rocks are points.
// How much of the shape of the coarser piece before it a piece still has: see `Settling` in terrain.rs.
instance uniform float still = 0.0;
uniform float since = 0.0; // Seconds since the angles were worked out.

varying vec3 place;
varying vec3 rock_normal;
varying float ore_here;
varying vec3 smooth_normal;
varying mat3 to_view; // From the rock's own axes.

void vertex() {
	bool copy = INSTANCE_CUSTOM.z > 0.0;
	if (!copy && still > 0.0) {
		VERTEX += CUSTOM0.xyz * still;
		NORMAL = normalize(mix(NORMAL, normalize(CUSTOM1.xyz * 2.0 - 1.0), still));
		COLOR = mix(COLOR, CUSTOM2, still);
	}
	place = VERTEX;
	rock_normal = NORMAL;
	ore_here = COLOR.a;
	to_view = mat3(MODELVIEW_MATRIX);
	if (copy) {
		place *= INSTANCE_CUSTOM.z;
		ore_here = INSTANCE_CUSTOM.w;
		float a = INSTANCE_CUSTOM.x + INSTANCE_CUSTOM.y * since;
		mat3 spin = mat3(vec3(cos(a), 0.0, -sin(a)), vec3(0.0, 1.0, 0.0), vec3(sin(a), 0.0, cos(a)));
		VERTEX = spin * VERTEX;
		NORMAL = spin * NORMAL;
		to_view = to_view * spin;
		if (INSTANCE_CUSTOM.z < smallest * length(MODEL_MATRIX[3].xyz - CAMERA_POSITION_WORLD)) {
			VERTEX = vec3(0.0);
		}
		// Keeps two copies of one form from showing the same marks.
		place += MODEL_MATRIX[0].xyz * 370.0 / INSTANCE_CUSTOM.z;
	}
}

// Noise from three sides, weighted by facing, so nothing stretches. Also which way it slopes, in the rock's own axes, so that bumps are lit from the right side.
vec4 around_bumps(vec3 p, vec3 w, float size, out vec3 uphill) {
	vec4 x = texture(noise, p.zy / size);
	vec4 y = texture(noise, p.xz / size);
	vec4 z = texture(noise, p.xy / size);
	const float level = 0.502;
	uphill = vec3(0.0, x.a - level, x.b - level) * w.x + vec3(y.b - level, 0.0, y.a - level) * w.y + vec3(z.b - level, z.a - level, 0.0) * w.z;
	return x * w.x + y * w.y + z * w.z;
}

void fragment() {
	vec3 w = pow(abs(normalize(rock_normal)), vec3(4.0));
	w /= w.x + w.y + w.z;
	float far = length(VERTEX);
	// Each layer fades out before it turns to shimmer or shows that it repeats.
	vec4 level = vec4(0.5, 0.35, 0.502, 0.502);
	vec3 fade = smoothstep(vec3(6000.0, 700.0, 60.0), vec3(30000.0, 3500.0, 350.0), vec3(far));
	vec3 wide_up;
	vec3 mid_up;
	vec3 grit_up;
	vec4 wide = mix(around_bumps(place, w, 512.0, wide_up), level, fade.x);
	vec4 mid = mix(around_bumps(place, w, 48.0, mid_up), level, fade.y);
	vec4 grit = mix(around_bumps(place, w, 5.0, grit_up), level, fade.z);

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
	// For small rocks and boots on large ones.
	vec3 fine_up = vec3(0.0);
	float close = 1.0 - smoothstep(12.0, 40.0, far);
	if (close > 0.0) {
		vec4 fine = around_bumps(place, w, 0.8, fine_up);
		c *= 1.0 + (fine.r - 0.5) * 0.7 * close;
	}
	ALBEDO = c;

	vec3 n = normalize(NORMAL);
	smooth_normal = n;
	vec3 uphill = wide_up * 0.35 * (1.0 - fade.x) + mid_up * 0.5 * (1.0 - fade.y) + grit_up * 0.5 * (1.0 - fade.z) + fine_up * 0.45 * close;
	// A copy is a form of radius 1, made larger.
	uphill = to_view * uphill / length(to_view[1]) * (1.0 - 0.5 * COLOR.r);
	NORMAL = normalize(n - (uphill - n * dot(uphill, n)));
	// A trace of light from Ondra and her rings, so that a rock's dark side is not a hole with no stars in it.
	EMISSION = c * vec3(1.0, 0.93, 0.85) * 0.3 * (0.25 + 0.75 * max(dot(NORMAL, VIEW), 0.0));
}

void light() {
	// Dusty rock scatters more evenly than a matt wall. The second term softens the shadow map's
	// noise where the sun only grazes the mesh.
	float n = max(dot(NORMAL, LIGHT), 0.0);
	float v = max(dot(NORMAL, VIEW), 0.05);
	float dusty = mix(n, n / (n + v), 0.35) * smoothstep(0.0, 0.25, dot(smooth_normal, LIGHT));
	DIFFUSE_LIGHT += dusty * ATTENUATION * LIGHT_COLOR / PI;
}
