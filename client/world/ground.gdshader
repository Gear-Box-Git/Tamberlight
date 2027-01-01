shader_type spatial;
// Bare ground from the terrain pieces. COLOR: rock or dune, salt, scrub, tone. CUSTOM0: position that repeats
// every 4096 m, then height above datum. Texture sizes are powers of two so they never seam.
// Pictures seen close up come from make_ground.py.
render_mode diffuse_burley, specular_schlick_ggx;

uniform sampler2D noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D loose_close : filter_linear_mipmap_anisotropic, repeat_enable; // Sand, snow or dust.
uniform sampler2D rock_close : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 planet_center = vec3(0.0, -200000.0, 0.0); // From the camera, metres.
uniform float layered = 1.0; // How plainly beds of rock show on gentle slopes.
uniform float banding = 1.0; // How much cliffs look like beds and blocks of sandstone. Ice and ash have neither.
uniform bool rubble_shown = true;
uniform vec3 sun = vec3(0.0, 1.0, 0.0); // The way to the star.
uniform vec3 sand : source_color = vec3(0.68, 0.50, 0.36);
uniform vec3 sand_red : source_color = vec3(0.60, 0.405, 0.285);
uniform vec3 rock_mid : source_color = vec3(0.66, 0.43, 0.30);
uniform vec3 rock_dark : source_color = vec3(0.45, 0.265, 0.185);
uniform vec3 rock_pale : source_color = vec3(0.80, 0.62, 0.46);
uniform vec3 salt : source_color = vec3(0.86, 0.82, 0.75);
uniform vec3 scrub : source_color = vec3(0.36, 0.34, 0.20);

// How many of its edges off a piece of ground gives way to finer ones, and how far from the middle of the moon that is
// measured. Set by crates/tl-world/src/gd.rs. The distances are those of `choose` in terrain.rs.
uniform vec2 gives_way = vec2(0.0);

varying vec4 place;
varying vec3 body_normal;
varying vec3 up;
varying vec3 body_up;
varying mat3 to_world;

void vertex() {
	place = CUSTOM0;
	// A piece comes in the shape of the coarser one before it, and slides into its own by the time the camera is nearer.
	// At the edge of the next piece, which has not split, all of it still lies as that one does, so there is no crack.
	if (CUSTOM1.w != 0.0 && gives_way.x > 0.0) {
		float from = max(abs(CUSTOM1.w) * 1000.0 * gives_way.x, 200.0);
		float fine = 0.6;
		// Under a building it may not poke through the floor for long.
		if (CUSTOM1.w < 0.0 && from < 1200.0) {
			from = 1200.0;
			fine = 0.85;
		}
		vec3 seen = normalize((MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - MAIN_CAM_INV_VIEW_MATRIX[3].xyz - planet_center);
		float was = clamp((length(seen * gives_way.y + planet_center) / from - fine) / (0.95 - fine), 0.0, 1.0);
		vec3 n = vec3(CUSTOM1.x, 1.0 - abs(CUSTOM1.x) - abs(CUSTOM1.y), CUSTOM1.y);
		n.xz -= sign(n.xz) * max(-n.y, 0.0);
		vec3 rise = transpose(mat3(MODEL_MATRIX)) * seen * CUSTOM1.z * was;
		VERTEX += rise;
		place += vec4(rise, CUSTOM1.z * was);
		NORMAL = normalize(mix(NORMAL, normalize(n), was));
	}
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
// `other` is how far the large picture gives way to one of another size, or a wall shows its marks as a grid.
vec4 close_up(sampler2D picture, vec2 at, float small, float large, float other) {
	vec4 a = texture(picture, at / 2.0) - vec4(0.5, 0.5, 0.502, 0.502);
	vec4 b = texture(picture, at.yx / 7.3 + 0.37).rgab - vec4(0.5, 0.5, 0.502, 0.502);
	vec4 c = texture(picture, at.yx / 11.9 + 0.71).rgab - vec4(0.5, 0.5, 0.502, 0.502);
	return a * small + mix(b, c, other) * large;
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

// Rubble too far off to be drawn as stones: at most one dot in each square, `wide` metres across.
// x: 1 on the dot, y: 1 in its shadow, z and w: which way its side leans. All fade to their average once a square is a few pixels.
vec4 rubble(vec2 at, float wide, vec2 away_from_sun, float seed, float share, float pixel) {
	vec2 q = at / wide;
	vec2 cell = floor(q);
	float size = dice(vec3(cell, seed));
	vec2 middle = 0.3 + 0.4 * vec2(dice(vec3(cell, seed + 1.0)), dice(vec3(cell, seed + 2.0)));
	float is_there = step(dice(vec3(cell, seed + 3.0)), share);
	float r = mix(0.07, 0.22, size * size);
	vec2 d = fract(q) - middle;
	float soft = 0.015 + pixel / wide;
	float dot_at = 1.0 - smoothstep(r - soft, r + soft, length(d * vec2(1.0, 1.0 + 0.5 * size)));
	float shade_at = 1.0 - smoothstep(r - soft, r + soft, length(d - away_from_sun * r * 0.9));
	return vec4(dot_at, shade_at * (1.0 - dot_at), d / r * dot_at) * is_there * (1.0 - smoothstep(0.12, 0.45, pixel / wide));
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
	// The same pictures at four times the size, for further off. Close by, their cracks would lie over the small ones as blurred
	// pale lines. Stronger in some places than in others, or a wall would show them as a grid.
	float large = smoothstep(7.0, 30.0, far) * (1.0 - smoothstep(60.0, 260.0, far)) * mix(0.25, 1.35, smoothstep(0.34, 0.64, near.r));
	float other = smoothstep(0.40, 0.60, texture(noise, (place.xz + place.y) / 32.0).r);

	// Level directions, the same all over a hillside.
	vec3 top = normalize(body_up);
	// East turns right round at a pole, which would draw the pictures out into rays there. Towards the poles another axis
	// takes its place, and the two meet along ragged patches.
	bool polar = abs(top.y) + (wide.r - 0.5) * 0.01 > 0.90;
	vec3 east = normalize((polar ? vec3(0.0, top.z, -top.y) : vec3(top.z, 0.0, -top.x)) + vec3(0.00001));
	vec3 north = cross(top, east);
	// The position jumps back every 4096 m. Seen along the axes no picture shows that, but along east and north all of them
	// break there, which drew a dead straight line over the land for miles. So it jumps along a ragged line of our own
	// instead, the same for every piece of ground, and what the pictures show fades out before it.
	vec3 from_jump = place.xyz - (wide.r - 0.5) * 120.0 - (near.r - 0.5) * 5.0;
	vec3 to_jump = abs(fract(from_jump / 4096.0 + 0.5) - 0.5) * 4096.0;
	float grain = max(length(dFdx(place.xyz)), length(dFdy(place.xyz)));
	float unbroken = smoothstep(0.0, 1.0, min(to_jump.x, min(to_jump.y, to_jump.z)) / max(1.5, 3.0 * grain) - 0.3);
	small *= unbroken;
	large *= unbroken;
	vec3 whole_at = place.xyz - 4096.0 * floor(from_jump / 4096.0);
	vec3 flat_at = vec3(dot(whole_at, east), dot(whole_at, north), dot(whole_at, top));
	float near_fade = 1.0 - smoothstep(150.0, 700.0, far);

	vec3 world_n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float flatness = dot(world_n, up);
	// 0 is a dune, 0.1 ordinary ground, 1 bare rock.
	float dune = clamp(1.0 - COLOR.r * 10.0, 0.0, 1.0);
	float bare = clamp((COLOR.r - 0.1) / 0.9, 0.0, 1.0);
	float rock = clamp(max(bare * smoothstep(0.985, 0.90, flatness), smoothstep(0.90, 0.72, flatness)), 0.0, 1.0);
	rock = smoothstep(0.25, 0.75, rock + (wide.r - 0.5) * 0.7 + (near.r - 0.5) * 0.4 * near_fade) * (1.0 - dune);

	// Even gentle slopes cut through the beds, and the hard ones stand out as broken bands along the hill.
	float bands_fade = 1.0 - smoothstep(3000.0, 9000.0, far);
	float bed_at = place.w + (huge.r - 0.5) * 30.0 + (wide.r - 0.5) * 7.0 + (near.r - 0.5) * 0.8 * near_fade;
	float hard = texture(noise, vec2(0.37, bed_at / 190.0)).r;
	float slope = layered * smoothstep(0.9997, 0.992, flatness) * (1.0 - COLOR.g) * (1.0 - dune);
	float band = slope * smoothstep(0.55, 0.66, hard + (wide.r - 0.3) * 0.25) * bands_fade;
	// Under each band lies what has come off it.
	float below = slope * smoothstep(0.50, 0.60, texture(noise, vec2(0.37, (bed_at + 5.0) / 190.0)).r) * bands_fade * (1.0 - band);
	// By the cloudy part of the noise. The other part is lines, and they would show as loops of sand on the rock.
	rock = max(rock, band * smoothstep(0.20, 0.45, (near.r - 0.25) * near_fade + wide.r * (1.0 - 0.5 * near_fade)) * 0.9);

	// Layers follow height, sagging a little over hundreds of metres but straight along any one wall.
	float h = place.w + (huge.r - 0.5) * 6.0 + (wide.r - 0.5) * 0.35 + (near.r - 0.5) * 0.12 * near_fade;
	vec4 thick = textureLod(noise, vec2(0.13, h / 420.0), 2.0);
	vec4 thin = texture(noise, vec2(huge.r * 0.04 + 0.61, h / 74.0));
	vec4 beds = texture(noise, vec2(huge.r * 0.06 + 0.27, h / 21.0));
	float beds_fade = 1.0 - smoothstep(900.0, 4000.0, far);
	vec3 layers = mix(rock_mid, rock_dark, smoothstep(0.48, 0.72, thick.r));
	// Where the ground lies almost level, one bed is the whole floor: its edges would draw rings like a map's.
	float steep = smoothstep(0.985, 0.88, flatness);
	layers = mix(layers, rock_pale, smoothstep(0.56, 0.74, thin.r) * 0.6 * mix(0.1, 1.0, steep));
	// Dark undercuts between beds.
	// On gentle slopes a hand's height of rock covers many metres, so the lines there are dusty and faint.
	layers *= 1.0 - 0.45 * mix(0.1, 1.0, steep) * smoothstep(0.42, 0.24, beds.r) * beds_fade;
	float lying = 1.0 - steep;
	steep = mix(0.15, 1.0, steep);
	layers = mix(layers, sand, 0.2 * lying);
	// Elsewhere it is mottled, with a few faint beds.
	vec3 mottled = mix(rock_mid, mix(rock_dark, rock_pale, smoothstep(0.3, 0.7, wide.r + 0.6 * (huge.r - 0.5))), 0.45);
	layers = mix(mottled, layers, banding);
	layers *= mix(1.0, 0.75 + 0.5 * near.r, 0.6 * near_fade);
	layers *= 0.82 + 0.36 * wide.r;

	// Big blocks and the smaller ones they are made of.
	bool faces_east = abs(dot(n, east)) > abs(dot(n, north));
	float along = (faces_east ? flat_at.y : flat_at.x) + (huge.r - 0.5) * 8.0 + (near.r - 0.5) * 1.6 * near_fade + (wide.r - 0.5) * 6.0;
	// Where a wall turns from facing one way to the other the blocks change all at once, so there are none just there.
	float turn = smoothstep(0.03, 0.2, abs(abs(dot(n, east)) - abs(dot(n, north)))) * banding * unbroken;
	float block_fade = steep * (1.0 - smoothstep(900.0, 3000.0, far)) * turn;
	float chip_fade = steep * (1.0 - smoothstep(200.0, 700.0, far)) * turn;
	// Only ever by the cloudy part of the noise (x): the other (y) is a tangle of lines, and ties cracks in knots.
	float ragged = h + (near.r - 0.5) * 0.3 * near_fade;
	vec4 big = blocks(ragged, along, 9.0);
	vec4 chip = blocks(ragged + 3.0, along + big.x * 5.0, 2.1);
	// Worn smooth in places.
	float broken = smoothstep(0.32, 0.55, wide.r + (huge.r - 0.5) * 0.5);
	chip_fade *= broken;
	layers *= 1.0 + ((big.x - 0.5) * 0.28 * block_fade + (chip.x - 0.5) * 0.22 * chip_fade);
	layers *= 1.0 - 0.5 * steep * (0.4 + 0.6 * broken) * (1.0 - smoothstep(0.05, 0.6 + far * 0.002, big.y)) * block_fade;
	layers *= 1.0 - 0.4 * steep * (1.0 - smoothstep(0.03, 0.25 + far * 0.002, chip.y)) * chip_fade;

	// A slope that holds loose stuff hides half of the beds under it. Bare, they would stripe it like a zebra.
	layers = mix(layers, mix(rock_mid, sand, 0.35) * (0.8 + 0.4 * wide.r), 0.6 * layered * smoothstep(0.50, 0.78, flatness) * smoothstep(0.995, 0.97, flatness));

	// Measured out here, or the wrong size of picture shows along the salt's edge.
	vec2 plate_x = dFdx(flat_at.xy) / 9.0;
	vec2 plate_y = dFdy(flat_at.xy) / 9.0;

	// Stone up close: from the side on walls, from above on ledges.
	vec3 stone_slope = vec3(0.0);
	float close_fade = 1.0 - smoothstep(200.0, 260.0, far);
	if (rock > 0.01 && close_fade > 0.0) {
		vec3 side_w = pow(abs(vec3(dot(n, east), dot(n, north), dot(n, top))), vec3(6.0));
		side_w /= side_w.x + side_w.y + side_w.z;
		vec4 c = vec4(0.0);
		if (side_w.x > 0.02) {
			vec4 t = close_up(rock_close, vec2(flat_at.y, place.w), small, large, other) * side_w.x;
			c += t;
			stone_slope += north * t.b + top * t.a;
		}
		if (side_w.y > 0.02) {
			vec4 t = close_up(rock_close, vec2(flat_at.x, place.w), small, large, other) * side_w.y;
			c += t;
			stone_slope += east * t.b + top * t.a;
		}
		if (side_w.z > 0.02) {
			vec4 t = close_up(rock_close, flat_at.xy, small, large, other) * side_w.z;
			c += t;
			stone_slope += east * t.b + north * t.a;
		}
		layers *= 1.0 + 1.8 * c.r;
	}
	vec4 soft = close_up(loose_close, flat_at.xy, small, large, other);
	// From above, steep snow and sand would be drawn out into streaks: there they are painted from the side too.
	vec3 soft_slope = vec3(0.0);
	float tilted = rock < 0.99 && close_fade > 0.0 ? smoothstep(0.96, 0.80, abs(dot(n, top))) : 0.0;
	if (tilted > 0.0) {
		float by_east = smoothstep(0.35, 0.65, abs(dot(n, east)) / (abs(dot(n, east)) + abs(dot(n, north)) + 0.0001));
		vec4 a = close_up(loose_close, vec2(flat_at.y, place.w), small, large, other) * by_east * tilted;
		vec4 b = close_up(loose_close, vec2(flat_at.x, place.w), small, large, other) * (1.0 - by_east) * tilted;
		soft_slope = north * a.b + east * b.b + top * (a.a + b.a);
		soft = soft * (1.0 - tilted) + vec4(a.rg + b.rg, 0.0, 0.0);
	}
	if (layered > 0.9) {
		// Oru's wind ripples come and go, or the whole moon looks like corduroy.
		float ripples = mix(0.3, 1.0, smoothstep(0.38, 0.60, wide.r));
		soft *= ripples;
		soft_slope *= ripples;
		// Salt has none: it dries into plates a stride across, pushed up where they meet.
		if (COLOR.g > 0.02) {
			vec4 plates = (textureGrad(rock_close, flat_at.xy / 9.0, plate_x, plate_y) - vec4(0.5, 0.5, 0.502, 0.502)) * unbroken * (1.0 - smoothstep(60.0, 260.0, far));
			soft = mix(soft, vec4(plates.r * 0.45, plates.g, -0.7 * plates.ba), smoothstep(0.2, 0.7, COLOR.g));
		}
	} else {
		// Bare patches in snow and ash gather in some places. Everywhere, they would repeat like a leopard's spots.
		soft.r = max(soft.r, mix(-0.03, -0.08, smoothstep(0.50, 0.66, wide.r)));
		soft.g *= 0.3; // Or they fleck the edge between snow and rock like confetti.
	}
	// Sand that has come out of a cave lies smooth, as it does inside, or the ripples would stop dead at the mouth.
	float smoothed = 1.0 - 0.9 * smoothstep(0.86, 1.0, COLOR.a);
	soft *= smoothed;
	soft_slope *= smoothed;
	// Sand lies in the low places between the stones.
	rock = clamp(rock + (0.35 - abs(rock - 0.5)) * soft.g * step(0.15, rock) * step(rock, 0.85), 0.0, 1.0);

	vec3 loose = mix(sand, sand_red, smoothstep(0.75, 0.25, COLOR.a + (huge.r - 0.5) * 0.5 + (wide.r - 0.5) * 0.4));
	// The broad noise is soft up close, where the pictures take over.
	float soften = mix(0.35, 1.0, smoothstep(6.0, 40.0, far));
	loose *= 0.90 + 0.2 * mix(0.5, near.r, near_fade * soften);
	loose *= 1.0 + 1.8 * soft.r;
	loose = mix(loose, scrub, COLOR.b * smoothstep(0.5, 0.7, near.r * 0.5 + wide.r * 0.5) * 0.45);
	// Dust gathers dark in the hollows and is blown pale off the crests.
	float relief = (huge.r - 0.5) * 0.9 + (wide.r - 0.5) * 0.7;
	loose = mix(loose, rock_mid * 0.85, 0.45 * below);
	vec3 crust = salt * (0.86 + 0.2 * mix(0.5, near.g, near_fade));
	loose = mix(loose, crust, COLOR.g);
	loose *= 1.0 + 0.55 * clamp(relief, -0.45, 0.35);

	// Salt dries into plates with dirt between them, seen from the air as a net.
	// Read outside the branch, or the wrong size of picture shows along the salt's edge.
	float finer = texture(noise, flat_at.xy / 90.0).g;
	if (COLOR.g > 0.05) {
		float seams = smoothstep(0.20, 0.03, wide.g) * (1.0 - smoothstep(1500.0, 6000.0, far));
		seams = max(seams, 0.7 * smoothstep(0.16, 0.02, finer) * (1.0 - smoothstep(400.0, 1500.0, far)));
		// Close by, bits of that net would lie about like worms, and the plates are enough.
		seams *= smoothstep(80.0, 250.0, far);
		loose = mix(loose, sand * 0.8, 0.5 * seams * COLOR.g);
	}

	vec3 color = mix(loose, layers, rock);
	vec2 dome = vec2(0.0);
	float pixel = far * 0.0012 / max(0.15, abs(dot(normalize(VIEW), NORMAL)));
	if (rubble_shown && far > 90.0 && pixel < 4.0) {
		vec2 off = vec2(dot(sun, to_world * east), dot(sun, to_world * north));
		off = -off / max(length(off), 0.001) * smoothstep(0.0, 0.3, length(off));
		float field = clamp(0.25 + 0.9 * (wide.r - 0.35) + 0.6 * below + 0.4 * bare, 0.05, 0.8) * (1.0 - 0.95 * COLOR.g) * (1.0 - dune) * smoothstep(90.0, 220.0, far);
		vec4 dots = rubble(flat_at.xy, 7.0, off, 3.0, field, pixel);
		vec4 more = rubble(flat_at.xy + 3.7, 19.0, off, 11.0, field, pixel);
		dots = more.x + more.y > dots.x + dots.y ? more : dots;
		// None lies on a cliff, where the dots would be drawn out into long streaks.
		dots *= smoothstep(0.84, 0.93, flatness);
		color = mix(color, mix(rock_mid, sand, 0.3), dots.x * 0.7);
		dome = dots.zw;
		color *= 1.0 - 0.55 * dots.y * smoothstep(-0.02, 0.10, dot(sun, up));
	}
	ALBEDO = color;
	ROUGHNESS = mix(0.95, 0.86, rock);
	SPECULAR = 0.2;

	// Bumps too small for the mesh: tilt the normal by the noise slope.
	vec2 bump = (near.ba - 0.502) * near_fade * soften * mix(0.5, 1.5, rock) + (wide.ba - 0.502) * mix(0.15, 0.9, rock);
	float ledge = steep * max(-0.95, (thin.a - 0.502) * 1.8 * (1.0 - smoothstep(2000.0, 9000.0, far)) + (beds.a - 0.502) * 3.0 * beds_fade) * rock * banding;
	vec3 side = normalize(cross(world_n, vec3(0.31, 0.2, 0.93)));
	float lean = rock * block_fade;
	vec3 face_world = normalize(cross(up, world_n) + vec3(0.0001));
	vec3 bent = normalize(world_n - side * bump.x - cross(world_n, side) * bump.y + up * (ledge + (big.w - 0.5) * 0.7 * lean * steep) + face_world * steep * (big.z * 0.9 * block_fade + chip.z * 0.5 * chip_fade) * rock);
	// Twice, because a slope of 1 is half of what the picture holds.
	bent = normalize(bent - 2.0 * (to_world * mix(east * soft.b + north * soft.a + soft_slope, stone_slope, rock)) + to_world * (east * dome.x + north * dome.y) * 0.8);
	NORMAL = normalize((VIEW_MATRIX * vec4(bent, 0.0)).xyz);
}
