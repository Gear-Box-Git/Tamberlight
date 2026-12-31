shader_type spatial;
// Bare ground from the terrain pieces. COLOR: rock, salt, scrub, tone. CUSTOM0: position that repeats
// every 4096 m, then height above datum. Texture sizes are powers of two so they never seam.
render_mode diffuse_burley, specular_schlick_ggx;

uniform sampler2D noise : filter_linear_mipmap_anisotropic, repeat_enable;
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

void vertex() {
	place = CUSTOM0;
	body_normal = NORMAL;
	up = normalize((MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - CAMERA_POSITION_WORLD - planet_center);
}

// Weighted by facing, so nothing stretches on cliffs.
vec4 around(vec3 p, vec3 w, float size) {
	vec4 c = vec4(0.0);
	if (w.x > 0.01) c += texture(noise, p.zy / size) * w.x;
	if (w.y > 0.01) c += texture(noise, p.xz / size) * w.y;
	if (w.z > 0.01) c += texture(noise, p.xy / size) * w.z;
	return c;
}

float dice(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

// Cliffs break into blocks: beds a few metres thick, cut by upright cracks that do not line up from
// one bed to the next. Gives a value per block, how close the nearest crack is, and which way it leans.
vec4 blocks(float h, float along, float tall) {
	float bed = floor(h / tall);
	float wide = tall * (1.4 + 1.8 * dice(vec3(bed, 7.0, 1.0)));
	float s = along / wide + 13.0 * dice(vec3(bed, 3.0, 5.0));
	float n = floor(s);
	vec2 f = vec2(fract(s), fract(h / tall));
	vec2 edge = min(f, 1.0 - f) * vec2(wide, tall);
	float id = dice(vec3(bed, n, 2.0));
	return vec4(id, min(edge.x, edge.y), dice(vec3(n, bed, 9.0)) - 0.5, f.y);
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
	vec4 grit = around(place.xyz, w, 2.0);
	float grit_fade = 1.0 - smoothstep(15.0, 60.0, far);
	float near_fade = 1.0 - smoothstep(150.0, 700.0, far);

	vec3 world_n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float flatness = dot(world_n, up);
	float rock = clamp(max(COLOR.r * smoothstep(0.985, 0.90, flatness), smoothstep(0.90, 0.72, flatness)), 0.0, 1.0);
	rock = smoothstep(0.25, 0.75, rock + (wide.r - 0.5) * 0.7 + (near.r - 0.5) * 0.4 * near_fade);

	// Layers follow height, sagging a little from place to place.
	float h = place.w + (huge.r - 0.5) * 9.0 + (wide.r - 0.5) * 1.2 + (near.r - 0.5) * 0.25 * near_fade;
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
	vec3 face = normalize(vec3(-n.z, 0.0, n.x) + vec3(0.0001));
	float along = dot(place.xyz, face) + (wide.r - 0.5) * 14.0;
	float block_fade = 1.0 - smoothstep(900.0, 3000.0, far);
	float chip_fade = 1.0 - smoothstep(200.0, 700.0, far);
	vec4 big = blocks(h, along, 11.0);
	vec4 chip = blocks(h + 3.0, along + big.x * 5.0, 2.7);
	layers *= 1.0 + ((big.x - 0.5) * 0.6 * block_fade + (chip.x - 0.5) * 0.35 * chip_fade);
	layers *= 1.0 - 0.55 * (1.0 - smoothstep(0.1, 0.9 + far * 0.002, big.y)) * block_fade;
	layers *= 1.0 - 0.4 * (1.0 - smoothstep(0.03, 0.25 + far * 0.002, chip.y)) * chip_fade;

	vec3 loose = mix(sand, sand_red, smoothstep(0.75, 0.25, COLOR.a + (huge.r - 0.5) * 0.5 + (wide.r - 0.5) * 0.4));
	loose *= 0.90 + 0.2 * mix(0.5, near.r, near_fade);
	loose *= 1.0 + (grit.r - 0.5) * 0.35 * grit_fade;
	loose = mix(loose, scrub, COLOR.b * smoothstep(0.5, 0.7, near.r * 0.5 + wide.r * 0.5) * 0.45);
	vec3 crust = salt * (0.86 + 0.2 * mix(0.5, near.g, near_fade));
	loose = mix(loose, crust, COLOR.g);

	ALBEDO = mix(loose, layers, rock);
	ROUGHNESS = mix(0.95, 0.86, rock);
	SPECULAR = 0.2;

	// Bumps too small for the mesh: tilt the normal by the noise slope.
	vec2 bump = (near.ba - 0.502) * near_fade * mix(0.5, 1.5, rock) + (grit.ba - 0.502) * grit_fade * 0.6 + (wide.ba - 0.502) * mix(0.15, 0.9, rock);
	float ledge = ((thin.a - 0.502) * 1.8 * (1.0 - smoothstep(2000.0, 9000.0, far)) + (beds.a - 0.502) * 3.0 * beds_fade) * rock;
	vec3 side = normalize(cross(world_n, vec3(0.31, 0.2, 0.93)));
	float lean = rock * block_fade;
	vec3 face_world = normalize(cross(up, world_n) + vec3(0.0001));
	vec3 bent = normalize(world_n - side * bump.x - cross(world_n, side) * bump.y + up * (ledge + (big.w - 0.5) * 0.7 * lean) + face_world * (big.z * 0.9 * block_fade + chip.z * 0.5 * chip_fade) * rock);
	NORMAL = normalize((VIEW_MATRIX * vec4(bent, 0.0)).xyz);
}
