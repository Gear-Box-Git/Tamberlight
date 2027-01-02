// One surface shader for every gun, tool and piece of armour.
// Texture follows the object, so models need no unwrapping. See art/gear/kit.py for what
// the vertex colours hold: R edge wear, G ambient shade, B one random value per piece.
uniform sampler2D detail : repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 base : source_color = vec3(0.5);
uniform vec3 bare : source_color = vec3(0.5);
uniform float metallic = 0.0;
uniform float roughness = 0.5;
uniform float bare_metallic = 1.0;
// Texture repeats per metre, and how strongly each channel shows.
uniform float scale = 8.0;
uniform float bump = 1.0;
uniform float tone = 0.3;
uniform float gloss_change = 0.3;
// 0 new to 1 worn out, and 0 clean to 1 caked.
uniform float wear : hint_range(0.0, 1.0) = 0.3;
uniform float dirt : hint_range(0.0, 1.0) = 0.05;
uniform vec3 dust : source_color = vec3(0.55, 0.43, 0.32);
uniform vec3 glow : source_color = vec3(0.0);
uniform float glow_energy = 0.0;

varying vec3 local;
varying vec3 facing;

#ifdef HOSE
// A hose is fixed at both ends and swings in between. Metres, in the space of its node.
uniform vec3 end_in;
uniform vec3 end_out;
uniform vec3 swing; // in between
const int WAY = 8; // as hose_swing.gd
uniform vec3 way[WAY]; // the line of the hose on the right, from end to end
uniform vec3 push_right[WAY]; // how far each of those gives way
uniform vec3 push_left[WAY];
#endif

#ifdef NUMBER
// Up to three figures, painted flat on whatever faces `side`, as through a stencil.
uniform sampler2D digits : filter_linear_mipmap, repeat_disable;
uniform ivec3 figures;
uniform int count = 0;
uniform vec3 spot; // the middle, in the space of the node
uniform vec3 side; // the way it faces
uniform vec3 up = vec3(0.0, 1.0, 0.0); // and its upper edge, for a patch
uniform float tall = 0.1; // metres
uniform vec3 ink : source_color;
// An earned paint scheme: 1 slanted stripes, 2 a stripe from front to back, 3 two rings round the forearm.
uniform int pattern = 0;
uniform vec3 stripe : source_color;
// An earned patch, sewn or stuck on where a number would go.
uniform sampler2D patch : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float patch_wide = 0.0;
#endif

void vertex() {
	local = VERTEX;
	facing = NORMAL;
#ifdef HOSE
	vec3 at = vec3(abs(VERTEX.x), VERTEX.yz);
	int near = 0;
	float along = 0.0;
	float best = 1e9;
	for (int i = 0; i < WAY - 1; i++) {
		vec3 run = way[i + 1] - way[i];
		float t = clamp(dot(at - way[i], run) / dot(run, run), 0.0, 1.0);
		float off = distance(at, way[i] + run * t);
		if (off < best) {
			best = off;
			near = i;
			along = t;
		}
	}
	vec3 a = VERTEX.x > 0.0 ? push_right[max(near - 1, 0)] : push_left[max(near - 1, 0)];
	vec3 b = VERTEX.x > 0.0 ? push_right[near] : push_left[near];
	vec3 c = VERTEX.x > 0.0 ? push_right[near + 1] : push_left[near + 1];
	vec3 d = VERTEX.x > 0.0 ? push_right[min(near + 2, WAY - 1)] : push_left[min(near + 2, WAY - 1)];
	// A curve through them, so that it has no corners.
	vec3 push = b + 0.5 * along * (c - a + along * (2.0 * a - 5.0 * b + 4.0 * c - d + along * (3.0 * (b - c) + d - a)));
	VERTEX += push + swing * smoothstep(0.02, 0.24, min(distance(at, end_in), distance(at, end_out)));
#endif
}

float speck(vec3 at) {
	at = fract(at * 0.1031);
	at += dot(at, at.zyx + 31.32);
	return fract((at.x + at.y) * at.z);
}

// Soft blotches, one to a unit, from 0 to 1.
float blotch(vec3 at) {
	vec3 i = floor(at);
	vec3 f = smoothstep(0.0, 1.0, at - i);
	vec2 o = vec2(0.0, 1.0);
	return mix(mix(mix(speck(i), speck(i + o.yxx), f.x), mix(speck(i + o.xyx), speck(i + o.yyx), f.x), f.y),
			mix(mix(speck(i + o.xxy), speck(i + o.yxy), f.x), mix(speck(i + o.xyy), speck(i + o.yyy), f.x), f.y), f.z);
}

void fragment() {
	vec3 w = pow(abs(facing), vec3(6.0));
	w /= w.x + w.y + w.z;
	// Along Z (the barrel) is always the first axis, so wood grain runs the length of a gun.
	vec3 p = local * scale + COLOR.b * 7.0;
	vec4 tx = texture(detail, p.zy);
	vec4 ty = texture(detail, p.zx);
	vec4 tz = texture(detail, p.xy);
	vec4 t = tx * w.x + ty * w.y + tz * w.z;
	vec3 slope = vec3(0.0, tx.g - 0.5, tx.r - 0.5) * w.x
			+ vec3(ty.g - 0.5, 0.0, ty.r - 0.5) * w.y
			+ vec3(tz.r - 0.5, tz.g - 0.5, 0.0) * w.z;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * MODEL_MATRIX * vec4(slope * bump * 2.0, 0.0)).xyz);

	float light = (t.b - 0.5) * 2.0;
	float rough = (t.a - 0.5) * 2.0;
	vec3 colour = base * (1.0 + light * tone) * (0.94 + 0.12 * COLOR.b);
	float rubbed = COLOR.r * (0.55 + wear * 0.75) + light * 0.35 - 0.15 + wear * 0.1;
	// Well used paint goes on the flats too, in scuffs as big as a hand with ragged edges.
	if (wear > 0.35) {
		float wide = blotch(local * 14.0 + COLOR.b * 31.0) * 0.6 + blotch(local * 47.0) * 0.28 + blotch(local * 150.0) * 0.12;
		rubbed += (wear - 0.35) * (0.1 + smoothstep(0.50, 0.72, wide) * 1.1);
	}
	float worn = smoothstep(0.55, 0.75, rubbed) * step(0.01, wear);
	colour = mix(colour, bare * (1.0 + light * 0.3), worn);
#ifdef NUMBER
	if (pattern > 0) {
		float edge = 0.0;
		if (pattern == 1) {
			float way = dot(local, vec3(0.0, 0.82, 0.57)) / 0.062;
			edge = (abs(fract(way) - 0.5) - 0.25) * 0.062;
		} else if (pattern == 2) {
			edge = 0.028 - abs(local.x);
		} else {
			edge = 0.011 - min(abs(-local.y - 0.085), abs(-local.y - 0.125));
		}
		float soft = max(length(fwidth(local)), 0.0002) * 0.5;
		colour = mix(colour, stripe * (1.0 + light * tone), smoothstep(-soft, soft, edge) * (1.0 - worn));
	}
	vec3 across = cross(vec3(0.0, 1.0, 0.0), side);
	float u = dot(local - spot, across) / (tall * 0.6) + float(count) * 0.5;
	float v = 0.5 - (local.y - spot.y) / tall;
	int nth = int(floor(u));
	if (nth >= 0 && nth < count && v > 0.0 && v < 1.0 && dot(facing, side) > 0.3) {
		vec2 at = vec2((float(figures[nth]) + fract(u)) * 0.1, v);
		float drawn = textureGrad(digits, at, vec2(dFdx(u) * 0.1, dFdx(v)), vec2(dFdy(u) * 0.1, dFdy(v))).r;
		// Paint chips off with the rest.
		colour = mix(colour, ink, smoothstep(0.35, 0.65, drawn) * (1.0 - worn));
	}
	float sewn = 0.0;
	if (patch_wide > 0.0 && dot(facing, side) > 0.3) {
		vec2 at = vec2(dot(local - spot, normalize(across)), -dot(local - spot, up)) / patch_wide + 0.5;
		vec4 c = textureGrad(patch, at, dFdx(at), dFdy(at));
		sewn = c.a * step(max(abs(at.x - 0.5), abs(at.y - 0.5)), 0.5) * step(abs(dot(local - spot, side)), 0.018);
		colour = mix(colour, c.rgb, sewn);
	}
#endif
	float settled = clamp((1.0 - COLOR.g) * 1.6 + max(0.0, facing.y) * 0.25 + light * 0.3, 0.0, 1.0);
	float dusty = clamp(settled * dirt * 1.8, 0.0, 0.92);

	ALBEDO = mix(colour, dust, dusty) * mix(0.55, 1.0, COLOR.g);
	METALLIC = mix(metallic, bare_metallic, worn) * (1.0 - dusty);
	ROUGHNESS = clamp(mix(roughness + rough * gloss_change, 0.95, dusty) + (1.0 - COLOR.g) * 0.15, 0.04, 1.0);
#ifdef NUMBER
	METALLIC *= 1.0 - sewn;
	ROUGHNESS = mix(ROUGHNESS, 0.85, sewn);
#endif
	AO = COLOR.g;
	AO_LIGHT_AFFECT = 0.35;
	EMISSION = glow * glow_energy;
}
