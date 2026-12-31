shader_type spatial;
// Bare ground from the terrain pieces. COLOR: rock, salt, scrub, tone. CUSTOM0: position that repeats
// every 4096 m, then height above datum. Texture sizes are powers of two so they never seam.
// Pictures seen close up come from make_ground.py.
render_mode diffuse_burley, specular_schlick_ggx;

uniform sampler2D noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D loose_close : filter_linear_mipmap_anisotropic, repeat_enable; // Sand, snow or dust.
uniform sampler2D rock_close : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 planet_center = vec3(0.0, -200000.0, 0.0); // From the camera, metres.
uniform vec3 sand : source_color = vec3(0.68, 0.50, 0.36);
uniform vec3 sand_red : source_color = vec3(0.60, 0.405, 0.285);
uniform vec3 rock_mid : source_color = vec3(0.66, 0.43, 0.30);
uniform vec3 rock_dark : source_color = vec3(0.45, 0.265, 0.185);
uniform vec3 rock_pale : source_color = vec3(0.80, 0.62, 0.46);
uniform vec3 salt : source_color = vec3(0.86, 0.82, 0.75);
uniform vec3 scrub : source_color = vec3(0.36, 0.34, 0.20);

varying vec4 place;
varying vec3 body_normal;
varying vec3 up;
varying vec3 body_up;
varying mat3 to_world;

void vertex() {
	place = CUSTOM0;
	body_normal = NORMAL;
	up = normalize((MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - CAMERA_POSITION_WORLD - planet_center);
	to_world = mat3(MODEL_MATRIX);
	body_up = transpose(to_world) * up;
}

// Weighted by facing, so nothing stretches on cliffs.
vec4 around(vec3 p, vec3 w, float size) {
	vec4 c = vec4(0.0);
	if (w.x > 0.01) c += texture(noise, p.zy / size) * w.x;
	if (w.y > 0.01) c += texture(noise, p.xz / size) * w.y;
	if (w.z > 0.01) c += texture(noise, p.xy / size) * w.z;
	return c;
}

// A picture of the ground: brightness, height, and slope along its x and y. Up close at its own size of
// 2 m, and four times that further off and across, so that the repeat does not show.
vec4 close_up(sampler2D picture, vec2 at, float small, float large) {
	vec4 a = texture(picture, at / 2.0) - vec4(0.5, 0.5, 0.502, 0.502);
	vec4 b = texture(picture, at.yx / 8.0 + 0.37).rgab - vec4(0.5, 0.5, 0.502, 0.502);
	return a * small + b * large;
}

float dice(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

// Cliffs break into blocks: beds of very different thickness, some of them cut by upright cracks that
// do not line up from one bed to the next. Gives a value per block, how close the nearest crack is,
// which way it leans, and how far up its bed this is.
vec4 blocks(float h, float along, float tall) {
	// Every third line between beds is missing, so they come in several thicknesses.
	float line = floor(h / tall);
	float under = dice(vec3(line, 1.0, 4.0)) < 0.35 ? line - 1.0 : line;
	float over = dice(vec3(line + 1.0, 1.0, 4.0)) < 0.35 ? line + 2.0 : line + 1.0;
	float bed = under;
	float wide = tall * (1.2 + 5.0 * pow(dice(vec3(bed, 7.0, 1.0)), 2.0));
	float s = along / wide + 13.0 * dice(vec3(bed, 3.0, 5.0));
	float n = floor(s);
	// Cracks sit unevenly along the bed.
	float left = n + 0.7 * dice(vec3(bed, n, 6.0));
	float right = n + 1.0 + 0.7 * dice(vec3(bed, n + 1.0, 6.0));
	if (s < left) {
		right = left;
		n -= 1.0;
		left = n + 0.7 * dice(vec3(bed, n, 6.0));
	}
	float id = dice(vec3(bed, n, 2.0));
	float side = min(s - left, right - s) * wide + (dice(vec3(bed, 5.0, 8.0)) < 0.4 ? 9.0 : 0.0);
	float level = min(h - under * tall, over * tall - h);
	return vec4(id, min(side, level), dice(vec3(n, bed, 9.0)) - 0.5, clamp((h - under * tall) / ((over - under) * tall), 0.0, 1.0));
}

void fragment() {
	vec3 n = normalize(body_normal);
	vec3 w = pow(abs(n), vec3(4.0));
	w /= w.x + w.y + w.z;
	float far = length(VERTEX);

	// Repeats show from high up, so big shapes there come from the mesh colours alone.
	vec4 level = vec4(0.5, 0.35, 0.502, 0.502);
	vec4 huge = mix(around(place.xyz, w, 2048.0), level, smoothstep(12000.0, 50000.0, far));
	vec4 wide = mix(around(place.xyz, w, 256.0), level, smoothstep(2500.0, 12000.0, far));
	vec4 near = around(place.xyz, w, 16.0);
	float small = 1.0 - 0.9 * smoothstep(10.0, 45.0, far);
	float large = mix(0.3, 1.0, smoothstep(8.0, 30.0, far)) * (1.0 - smoothstep(60.0, 260.0, far));

	// Level directions, the same all over a hillside.
	vec3 top = normalize(body_up);
	vec3 east = normalize(vec3(top.z, 0.0, -top.x) + vec3(0.00001));
	vec3 north = cross(top, east);
	vec3 flat_at = vec3(dot(place.xyz, east), dot(place.xyz, north), dot(place.xyz, top));
	float near_fade = 1.0 - smoothstep(150.0, 700.0, far);

	vec3 world_n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float flatness = dot(world_n, up);
	float rock = clamp(max(COLOR.r * smoothstep(0.985, 0.90, flatness), smoothstep(0.90, 0.72, flatness)), 0.0, 1.0);
	rock = smoothstep(0.25, 0.75, rock + (wide.r - 0.5) * 0.7 + (near.r - 0.5) * 0.4 * near_fade);

	// Layers follow height, sagging a little over hundreds of metres but straight along any one wall.
	float h = place.w + (huge.r - 0.5) * 6.0 + (wide.r - 0.5) * 0.35 + (near.r - 0.5) * 0.12 * near_fade;
	vec4 thick = textureLod(noise, vec2(0.13, h / 420.0), 2.0);
	vec4 thin = texture(noise, vec2(huge.r * 0.04 + 0.61, h / 74.0));
	vec4 beds = texture(noise, vec2(huge.r * 0.06 + 0.27, h / 21.0));
	float beds_fade = 1.0 - smoothstep(900.0, 4000.0, far);
	vec3 layers = mix(rock_mid, rock_dark, smoothstep(0.48, 0.72, thick.r));
	layers = mix(layers, rock_pale, smoothstep(0.56, 0.74, thin.r) * 0.6);
	// Dark undercuts between beds.
	layers *= 1.0 - 0.45 * smoothstep(0.42, 0.24, beds.r) * beds_fade;
	layers *= mix(1.0, 0.68 + 0.5 * near.g, 0.6 * near_fade);
	layers *= 0.82 + 0.36 * wide.r;

	// Big blocks and the smaller ones they are made of.
	bool faces_east = abs(dot(n, east)) > abs(dot(n, north));
	float along = (faces_east ? flat_at.y : flat_at.x) + (huge.r - 0.5) * 8.0 + (near.r - 0.5) * 1.6 * near_fade + (wide.r - 0.5) * 6.0;
	float block_fade = 1.0 - smoothstep(900.0, 3000.0, far);
	float chip_fade = 1.0 - smoothstep(200.0, 700.0, far);
	float ragged = h + (near.g - 0.35) * 0.5 * near_fade;
	vec4 big = blocks(ragged, along, 9.0);
	vec4 chip = blocks(ragged + 3.0, along + big.x * 5.0, 2.1);
	// Worn smooth in places.
	float broken = smoothstep(0.35, 0.6, wide.g + (huge.g - 0.35) * 0.5);
	chip_fade *= broken;
	layers *= 1.0 + ((big.x - 0.5) * 0.28 * block_fade + (chip.x - 0.5) * 0.22 * chip_fade);
	layers *= 1.0 - 0.5 * (0.4 + 0.6 * broken) * (1.0 - smoothstep(0.05, 0.6 + far * 0.002, big.y)) * block_fade;
	layers *= 1.0 - 0.4 * (1.0 - smoothstep(0.03, 0.25 + far * 0.002, chip.y)) * chip_fade;

	// Stone up close: from the side on walls, from above on ledges.
	vec3 stone_slope = vec3(0.0);
	float close_fade = 1.0 - smoothstep(200.0, 260.0, far);
	if (rock > 0.01 && close_fade > 0.0) {
		vec3 side_w = pow(abs(vec3(dot(n, east), dot(n, north), dot(n, top))), vec3(6.0));
		side_w /= side_w.x + side_w.y + side_w.z;
		vec4 c = vec4(0.0);
		if (side_w.x > 0.02) {
			vec4 t = close_up(rock_close, vec2(flat_at.y, place.w), small, large) * side_w.x;
			c += t;
			stone_slope += north * t.b + top * t.a;
		}
		if (side_w.y > 0.02) {
			vec4 t = close_up(rock_close, vec2(flat_at.x, place.w), small, large) * side_w.y;
			c += t;
			stone_slope += east * t.b + top * t.a;
		}
		if (side_w.z > 0.02) {
			vec4 t = close_up(rock_close, flat_at.xy, small, large) * side_w.z;
			c += t;
			stone_slope += east * t.b + north * t.a;
		}
		layers *= 1.0 + 1.8 * c.r;
	}
	vec4 soft = close_up(loose_close, flat_at.xy, small, large);
	// Sand lies in the low places between the stones.
	rock = clamp(rock + (0.35 - abs(rock - 0.5)) * soft.g * step(0.15, rock) * step(rock, 0.85), 0.0, 1.0);

	vec3 loose = mix(sand, sand_red, smoothstep(0.75, 0.25, COLOR.a + (huge.r - 0.5) * 0.5 + (wide.r - 0.5) * 0.4));
	// The broad noise is soft up close, where the pictures take over.
	float soften = mix(0.35, 1.0, smoothstep(6.0, 40.0, far));
	loose *= 0.90 + 0.2 * mix(0.5, near.r, near_fade * soften);
	loose *= 1.0 + 1.8 * soft.r;
	loose = mix(loose, scrub, COLOR.b * smoothstep(0.5, 0.7, near.r * 0.5 + wide.r * 0.5) * 0.45);
	vec3 crust = salt * (0.86 + 0.2 * mix(0.5, near.g, near_fade));
	loose = mix(loose, crust, COLOR.g);

	ALBEDO = mix(loose, layers, rock);
	ROUGHNESS = mix(0.95, 0.86, rock);
	SPECULAR = 0.2;

	// Bumps too small for the mesh: tilt the normal by the noise slope.
	vec2 bump = (near.ba - 0.502) * near_fade * soften * mix(0.5, 1.5, rock) + (wide.ba - 0.502) * mix(0.15, 0.9, rock);
	float ledge = ((thin.a - 0.502) * 1.8 * (1.0 - smoothstep(2000.0, 9000.0, far)) + (beds.a - 0.502) * 3.0 * beds_fade) * rock;
	vec3 side = normalize(cross(world_n, vec3(0.31, 0.2, 0.93)));
	float lean = rock * block_fade;
	vec3 face_world = normalize(cross(up, world_n) + vec3(0.0001));
	vec3 bent = normalize(world_n - side * bump.x - cross(world_n, side) * bump.y + up * (ledge + (big.w - 0.5) * 0.7 * lean) + face_world * (big.z * 0.9 * block_fade + chip.z * 0.5 * chip_fade) * rock);
	// Twice, because a slope of 1 is half of what the picture holds.
	bent = normalize(bent - 2.0 * (to_world * mix(east * soft.b + north * soft.a, stone_slope, rock)));
	NORMAL = normalize((VIEW_MATRIX * vec4(bent, 0.0)).xyz);
}
