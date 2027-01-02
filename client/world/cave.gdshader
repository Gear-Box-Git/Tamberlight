shader_type spatial;
// Cave walls. COLOR: daylight, strength of lampstone, metres across its seam (0.5 is the middle), floor.
// VERTEX is in the cave's own level frame, so layers and the water line are flat.
render_mode diffuse_lambert, specular_schlick_ggx;

uniform sampler2D noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D stone : filter_linear_mipmap_anisotropic, repeat_enable; // Made by make_stone.py.
uniform sampler2D trodden : filter_linear_mipmap_anisotropic, repeat_enable; // Made by make_trodden.py.
uniform int kind = 0; // Sandstone, ice, flooded, lava, mine.
uniform vec3 mid : source_color;
uniform vec3 dark : source_color;
uniform vec3 pale : source_color;
uniform vec3 ground : source_color;
uniform float water_level = -10000.0;

varying vec3 place;
varying vec3 own_normal;
varying vec3 eye;
varying float day;
varying float glow;
varying float mirror;
varying float sag;

void vertex() {
	place = VERTEX;
	own_normal = NORMAL;
	eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
	// How far the beds dip here: only the slow part of the noise, or their edges turn to teeth.
	vec3 w = abs(NORMAL);
	w /= w.x + w.y + w.z;
	sag = textureLod(noise, VERTEX.zy / 31.0, 5.0).r * w.x + textureLod(noise, VERTEX.xz / 31.0, 5.0).r * w.y + textureLod(noise, VERTEX.xy / 31.0, 5.0).r * w.z;
}

vec4 around(vec3 p, vec3 w, float size) {
	return texture(noise, p.zy / size) * w.x + texture(noise, p.xz / size) * w.y + texture(noise, p.xy / size) * w.z;
}

// The same for broken stone, and into `slope` which way its faces lean.
vec4 stone_around(vec3 p, vec3 w, float size, out vec3 slope) {
	vec4 a = texture(stone, p.zy / size);
	vec4 b = texture(stone, p.xz / size + 0.37);
	vec4 c = texture(stone, p.xy / size + 0.71);
	slope = vec3(0.0, a.a, a.b) * w.x + vec3(b.b, 0.0, b.a) * w.y + vec3(c.b, c.a, 0.0) * w.z - vec3(0.502) * (1.0 - w);
	return a * w.x + b * w.y + c * w.z;
}

// The same, and which way the noise slopes there, in the cave's own axes, so that bumps are lit from the right side.
vec4 around_bumps(vec3 p, vec3 w, float size, out vec3 uphill) {
	vec4 x = texture(noise, p.zy / size);
	vec4 y = texture(noise, p.xz / size);
	vec4 z = texture(noise, p.xy / size);
	const float level = 0.502;
	uphill = vec3(0.0, x.a - level, x.b - level) * w.x + vec3(y.b - level, 0.0, y.a - level) * w.y + vec3(z.b - level, z.a - level, 0.0) * w.z;
	return x * w.x + y * w.y + z * w.z;
}

float line_of(float v, float wide) {
	return smoothstep(wide, 0.0, abs(v - 0.5));
}

void fragment() {
	vec3 n = normalize(own_normal);
	vec3 w = pow(abs(n), vec3(4.0));
	w /= w.x + w.y + w.z;
	float far = length(VERTEX);
	vec4 wide = around(place, w, 23.0);
	vec3 near_up;
	vec3 grit_up;
	vec4 near = around_bumps(place, w, 4.0, near_up);
	vec4 grit = around_bumps(place, w, 0.9, grit_up);
	float grit_fade = 1.0 - smoothstep(6.0, 25.0, far);
	float floor_part = smoothstep(0.72, 0.93, COLOR.a + (near.r - 0.5) * 0.15);
	// At a mouth the floor is as smooth and plain as the sand outside, or the two would meet in a line.
	float sill = floor_part * smoothstep(0.55, 0.95, COLOR.r);
	near.r = mix(near.r, 0.5, sill);
	grit.r = mix(grit.r, 0.5, sill);
	float bump = 1.0;
	vec3 paint;
	float rough = 0.9;
	float shine = 0.25;
	glow = 0.0;
	vec3 lean = vec3(0.0);
	float crack = 0.0;

	if (kind == 1) {
		// Clear blue ice: dark where it is deep, white where it is broken.
		float deep = smoothstep(0.3, 0.7, wide.r * 0.6 + near.r * 0.4);
		paint = mix(mid, dark, deep);
		float cracks = max(line_of(wide.g, 0.012), line_of(near.g, 0.02) * 0.6 * smoothstep(0.45, 0.6, wide.r) * (1.0 - smoothstep(2.0, 9.0, far)));
		vec4 layers = texture(noise, vec2(wide.r * 0.1, place.y / 9.0));
		paint = mix(paint, pale, clamp(cracks * 0.55 + smoothstep(0.6, 0.8, layers.r) * 0.25, 0.0, 1.0));
		float frost = floor_part * smoothstep(0.25, 0.6, near.r + 0.15);
		paint = mix(paint, ground, frost);
		rough = mix(0.16 + 0.25 * near.r + cracks * 0.3, 0.85, frost);
		shine = 0.4;
		glow = 1.0 - frost;
		bump = mix(0.45, 0.9, frost);
	} else if (kind == 3) {
		// Old lava: grey-brown glaze with level flow lines, dusty underfoot.
		vec4 flow = texture(noise, vec2(wide.r * 0.08 + 0.3, place.y / 3.1));
		paint = mix(mid, dark, smoothstep(0.35, 0.65, flow.r * 0.6 + wide.r * 0.4));
		paint = mix(paint, pale, smoothstep(0.62, 0.8, near.r) * 0.35);
		paint *= 1.1 + 0.4 * mix(0.5, grit.r, grit_fade);
		paint = mix(paint, ground * (0.7 + 0.5 * near.r), floor_part * 0.85);
		rough = mix(0.62, 0.95, floor_part);
		bump = 1.2;
	} else if (kind == 4) {
		// Hale's own pale grey stone, freshly broken: flat faces with sharp edges, cracks, dark stains, thin pale beds, and trodden dust underfoot.
		vec3 v = pow(abs(n), vec3(9.0)); // one side at a time, so that faces stay flat
		v /= v.x + v.y + v.z;
		vec3 big_slope;
		vec3 small_slope;
		vec3 turned = place.zxy * vec3(1.0, 1.0, -1.0);
		vec4 big = stone_around(place, v, 4.7, big_slope);
		vec4 small = stone_around(turned, v.zxy, 1.3, small_slope);
		small_slope = vec3(small_slope.y, -small_slope.z, small_slope.x);
		lean = big_slope * 1.7 * (1.0 - smoothstep(40.0, 120.0, far)) + small_slope * 1.1 * grit_fade;
		lean *= mix(1.0, 0.22, floor_part);
		crack = smoothstep(0.25, 0.8, max(big.g, small.g * 0.7 * grit_fade)) * (1.0 - floor_part);
		vec4 beds = texture(noise, vec2(wide.r * 0.05 + 0.4, (place.y + big.r * 0.3) / 7.0));
		paint = mix(mid, dark, smoothstep(0.35, 0.75, wide.r) * 0.6);
		paint = mix(paint, pale, smoothstep(0.45, 0.8, beds.r) * 0.5 + smoothstep(0.5, 1.0, big.r) * 0.25);
		paint *= 0.72 + 0.35 * big.r + 0.2 * mix(0.5, small.r, grit_fade);
		paint = mix(paint, ground * (0.78 + 0.4 * near.r) * (1.0 + (grit.r - 0.5) * 0.35 * grit_fade), floor_part);
		paint *= 1.0 - 0.7 * crack;
		rough = 0.94;
		shine = 0.2;
	} else {
		// Bands of sandstone, sagging a little from place to place.
		float h = place.y + (sag - 0.5) * 3.0 + (near.r - 0.5) * 0.10;
		// Under a level roof one bed is all there is, and its edges would draw rings like a map's.
		float steep = smoothstep(0.97, 0.75, abs(n.y));
		vec4 thick = texture(noise, vec2(0.31, h / 27.0));
		vec4 thin = texture(noise, vec2(wide.r * 0.03 + 0.6, h / 6.5));
		vec4 fine = texture(noise, vec2(near.r * 0.02 + 0.2, h / 1.4));
		paint = mix(mid, dark, smoothstep(0.42, 0.66, thick.r));
		paint = mix(paint, pale, smoothstep(0.52, 0.74, thin.r) * 0.65 * steep);
		paint *= 0.72 + 0.5 * fine.r * mix(1.0, 0.8, grit.r);
		paint *= 0.86 + 0.28 * near.r;
		vec3 sand = ground * (0.82 + 0.3 * near.r) * (1.0 + (grit.r - 0.5) * 0.3 * grit_fade);
		paint = mix(paint, sand, floor_part);
		if (kind == 2) {
			// Wet and dark, darker up to an old water line.
			float line = water_level + 0.55 + (wide.r - 0.5) * 0.5;
			float soaked = smoothstep(line + 0.35, line - 0.05, place.y);
			// Dry at a mouth, where its sand lies against the sand outside.
			paint *= mix(mix(0.62, 0.40, soaked), 1.0, smoothstep(0.35, 0.9, COLOR.r));
			paint = mix(paint, pale * 0.7, line_of(clamp((place.y - line) * 0.9 + 0.5, 0.0, 1.0), 0.12) * 0.35);
			rough = mix(0.55 + 0.25 * near.r, 0.33, soaked);
			shine = 0.45;
		}
	}

	// Grit and chips underfoot. The noise alone is a smear at the height of a person's eyes.
	float tread = floor_part * (1.0 - 0.85 * sill) * (1.0 - smoothstep(9.0, 30.0, far));
	// Turned and moved a little from place to place, so that the same chips are not seen twice.
	// Only by the slow part of the noise, or the chips are drawn out into curls.
	vec4 under = texture(trodden, place.xz / 1.3 + textureLod(noise, place.xz / 37.0, 6.0).rg * 1.5);
	// Frost covers the chips in ice.
	float chips = under.g * (kind == 1 ? 0.0 : 1.0);
	paint *= 1.0 + (under.r - 0.5) * (kind == 1 ? 0.5 : 1.5) * tread;
	paint = mix(paint, mix(mid, pale, 0.3) * (0.45 + under.r), chips * tread * 0.55);

	// Lampstone: an amber band with ragged edges, brightest in the middle.
	float across = abs(COLOR.b - 0.5) * 2.0 + (near.r - 0.5) * 0.12 + (grit.r - 0.5) * 0.08;
	float width = (kind == 4 ? 0.3 : 0.15) * smoothstep(0.05, 0.7, COLOR.g);
	float seam = smoothstep(width, width * 0.55, across) * smoothstep(0.02, 0.15, COLOR.g);
	float heart = seam * smoothstep(0.35, 0.65, grit.r * 0.6 + near.g * 0.4);
	// How its broken faces are read: worked out here, since only rock with a seam reads them.
	vec3 step_x = dFdx(place);
	vec3 step_y = dFdy(place);
	EMISSION = vec3(0.0);
	if (kind == 4) {
		// Ore: rust-stained stone with veins and flecks of dull metal in it.
		float stain = smoothstep(width * 3.0 + 0.02, width, across) * smoothstep(0.02, 0.2, COLOR.g);
		float vein = smoothstep(0.1, 0.5, crack) * stain;
		float metal = clamp(max(vein, heart), 0.0, 1.0);
		paint = mix(paint, paint * vec3(0.78, 0.6, 0.45), stain * 0.8);
		paint = mix(paint, vec3(0.62, 0.45, 0.22), metal);
		METALLIC = metal * 0.85;
		rough = mix(rough, 0.38, metal);
		shine = mix(shine, 0.5, metal);
	} else {
		// Lampstone is a crust of crystals, thick along the middle and scattered far out to both sides. As one band it looked like a stripe of paint.
		EMISSION = vec3(0.0);
		if (COLOR.g > 0.02) {
			vec3 one = step(w.yzx, w) * step(w.zxy, w); // the side it is read from
			vec2 at = (one.x > 0.5 ? place.zy : (one.y > 0.5 ? place.xz : place.xy)) / 0.8;
			vec2 at_x = (one.x > 0.5 ? step_x.zy : (one.y > 0.5 ? step_x.xz : step_x.xy)) / 0.8;
			vec2 at_y = (one.x > 0.5 ? step_y.zy : (one.y > 0.5 ? step_y.xz : step_y.xy)) / 0.8;
			vec4 face = textureGrad(stone, at, at_x, at_y);
			vec4 small = textureGrad(stone, at.yx * 2.3 + 0.4, at_x.yx * 2.3, at_y.yx * 2.3);
			float aside = abs(COLOR.b - 0.5) * 2.0;
			float held = smoothstep(0.02, 0.5, COLOR.g);
			float thick = held * (exp(-aside * aside * 30.0) * 0.45 + exp(-aside * aside * 2.6) * smoothstep(1.0, 0.75, aside) * 0.62) * (0.6 + 0.8 * smoothstep(0.35, 0.65, near.r));
			float crystal = smoothstep(0.0, 0.16, max(face.r, small.r * 0.92) - 1.02 + 0.75 * min(thick, 1.0));
			float light = 0.25 + 0.75 * smoothstep(0.35, 0.95, small.r * face.r * 1.6);
			paint = mix(paint, mix(vec3(0.22, 0.075, 0.012), vec3(0.80, 0.40, 0.09), light), crystal);
			rough = mix(rough, 0.22, crystal);
			shine = mix(shine, 0.5, crystal);
			glow = mix(glow, 0.0, crystal);
			// The rock between the crystals is lit by them.
			EMISSION = vec3(1.0, 0.40, 0.06) * (1.5 * crystal * light * light * light + 0.16 * thick * (0.25 + paint.r));
			vec2 faces = (face.ba - 0.502) * 1.6 + (small.ab - 0.502);
			lean = (one.x > 0.5 ? vec3(0.0, faces.y, faces.x) : (one.y > 0.5 ? vec3(faces.x, 0.0, faces.y) : vec3(faces.x, faces.y, 0.0))) * crystal;
		}
	}

	// Light is lost on the way through water, both to the wall and back.
	float above = eye.y - water_level;
	float below = place.y - water_level;
	float wet = above > 0.0 && below > 0.0 ? 0.0 : (above < 0.0 && below < 0.0 ? 1.0 : max(-above, -below) / (abs(above) + abs(below)));
	vec3 left = exp(-vec3(0.34, 0.13, 0.11) * 1.1 * wet * far);
	ALBEDO = paint * left;
	EMISSION *= left;
	ROUGHNESS = mix(rough, 0.9, step(below, 0.0));
	mirror = mix(shine, 0.05, step(below, 0.0));
	SPECULAR = mirror;
	day = COLOR.r;
	AO = day * day;
	AO_LIGHT_AFFECT = 0.0;

	bump *= 1.0 - 0.85 * sill;
	vec3 uphill = near_up * bump * mix(1.0, 0.45, floor_part) * (1.0 - smoothstep(40.0, 120.0, far)) + grit_up * 0.6 * bump * mix(1.0, 0.5, floor_part) * grit_fade;
	uphill = kind == 4 ? lean : uphill + lean;
	uphill += vec3(under.b - 0.502, 0.0, under.a - 0.502) * (kind == 1 ? 0.5 : 1.3) * tread;
	vec3 bent = normalize(n - (uphill - n * dot(uphill, n)));
	// Bumps finer than a pixel blur the shine. Left sharp, wet walls and ice sparkle as the eye moves.
	vec3 across_x = dFdx(bent);
	vec3 across_y = dFdy(bent);
	float blur = min(0.5 * (dot(across_x, across_x) + dot(across_y, across_y)), 0.2);
	ROUGHNESS = pow(min(pow(ROUGHNESS, 4.0) + blur, 1.0), 0.25);
	NORMAL = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(bent, 0.0)).xyz);
}

void light() {
	float toward = dot(NORMAL, LIGHT);
	// The sun's shadow map is coarse this close, so it only counts near a mouth.
	float reach = ATTENUATION * (LIGHT_IS_DIRECTIONAL ? smoothstep(0.03, 0.25, day) : 1.0);
	// A lamp held near a wall would burn it out to white, so strong light is squeezed, as eyes do.
	vec3 lit = LIGHT_COLOR * reach;
	if (!LIGHT_IS_DIRECTIONAL) {
		float most = max(lit.r * ALBEDO.r, max(lit.g * ALBEDO.g, lit.b * ALBEDO.b));
		lit *= 1.45 / (1.0 + most / 7.0);
		// Pale stone a step from a lamp went white even so: past what the eye sees as bright, only a little more gets through.
		most *= 1.45 / (1.0 + most / 7.0);
		lit *= most > 1.2 ? (1.2 + (most - 1.2) / (1.0 + (most - 1.2) / 1.2)) / most : 1.0;
	}
	// Ice passes some light round corners and back out bluer.
	float soft = clamp((toward + 0.45) / 1.45, 0.0, 1.0);
	vec3 diffuse = mix(vec3(max(toward, 0.0)), soft * vec3(0.62, 0.95, 1.12), glow * 0.75);
	DIFFUSE_LIGHT += diffuse * lit / PI;
	if (toward > 0.0) {
		vec3 h = normalize(LIGHT + VIEW);
		float a = ROUGHNESS * ROUGHNESS;
		float nh = max(dot(NORMAL, h), 0.0);
		float d = nh * nh * (a * a - 1.0) + 1.0;
		float f0 = 0.16 * mirror * mirror;
		float f = f0 + (1.0 - f0) * pow(1.0 - max(dot(LIGHT, h), 0.0), 5.0);
		float v = 0.25 / max(mix(1.0, max(dot(NORMAL, VIEW), 0.0), 0.5) * mix(1.0, toward, 0.5), 0.05);
		SPECULAR_LIGHT += min(a * a / (PI * d * d) * f * v * toward, 3.0) * lit;
	}
}
