shader_type sky;
// Far bodies, ray-traced. Positions and radii are camera-relative in units of 1,000 km.
// Set the same atmo_* values here as on the haze quad: they light the ambient cubemap and
// redden bodies low in the air (the quad itself can only dim them grey).
#include "atmosphere.gdshaderinc"

uniform vec3 sun_direction = vec3(0.0, 1.0, 0.0);
uniform vec3 sun_color = vec3(3.0, 2.88, 2.7);
// True angular radius of the star from here, in radians: asin(radius / distance). The glare has its own size.
uniform float sun_angular_radius = 0.00875;
uniform float sun_disc_gain = 60.0;
uniform float sun_glow = 1.0;

uniform vec3 ondra_position = vec3(0.0, 6.0, -15.0);
uniform float ondra_radius = 2.0;
uniform vec3 ondra_pole = vec3(0.0, 1.0, 0.0);
uniform float ondra_spin = 0.0;
uniform vec3 ondra_light : source_color = vec3(0.788, 0.698, 0.584);
uniform vec3 ondra_dark : source_color = vec3(0.541, 0.396, 0.278);
uniform float ring_inner = 2.6;
uniform float ring_outer = 4.6;
uniform vec3 ring_color : source_color = vec3(0.741, 0.710, 0.659);
uniform float ring_opacity : hint_range(0.0, 2.0) = 1.0;

uniform int moon_count : hint_range(0, 3) = 0;
uniform vec3 moon_position[3];
uniform float moon_radius[3];
uniform vec3 moon_color[3];

uniform int cloud_octaves : hint_range(3, 7) = 5;
uniform float star_brightness = 0.22;
// Light of the whole starry sky on the ground, so that night is dark but never blind.
uniform vec3 starlight = vec3(0.0);

float hash1(float n) {
	return fract(sin(n * 127.1) * 43758.5453);
}

float hash3(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float noise1(float x) {
	float i = floor(x);
	float f = x - i;
	f = f * f * (3.0 - 2.0 * f);
	return mix(hash1(i), hash1(i + 1.0), f);
}

float noise3(vec3 p) {
	vec3 i = floor(p);
	vec3 f = p - i;
	f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(
		mix(mix(hash3(i), hash3(i + vec3(1, 0, 0)), f.x), mix(hash3(i + vec3(0, 1, 0)), hash3(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(hash3(i + vec3(0, 0, 1)), hash3(i + vec3(1, 0, 1)), f.x), mix(hash3(i + vec3(0, 1, 1)), hash3(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

// Rotated octaves hide the value-noise grid; octaves finer than `w` (per unit p) fade to the mean.
// A part of an octave counts for that part, so detail can come in without a step.
float fbm(vec3 p, float octaves, float w) {
	const mat3 rot = mat3(vec3(0.0, 0.8, 0.6), vec3(-0.8, 0.36, -0.48), vec3(-0.6, -0.48, 0.64));
	float a = 0.5;
	float s = 0.0;
	float all = 0.0;
	for (float i = 0.0; i < octaves; i += 1.0) {
		float keep = clamp(1.5 - w, 0.0, 1.0);
		float part = a * min(octaves - i, 1.0);
		all += part;
		s += part * (keep > 0.0 ? mix(0.5, noise3(p), keep) : 0.5);
		p = rot * p * 2.03 + 17.3;
		w *= 2.03;
		a *= 0.5;
	}
	return s / all;
}

// Value noise with its slope: x is the value, yzw the gradient. One read.
vec4 noised(vec3 p) {
	vec3 i = floor(p);
	vec3 f = p - i;
	vec3 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	vec3 du = 30.0 * f * f * (f * (f - 2.0) + 1.0);
	float a = hash3(i);
	float b = hash3(i + vec3(1, 0, 0));
	float c = hash3(i + vec3(0, 1, 0));
	float d = hash3(i + vec3(1, 1, 0));
	float e = hash3(i + vec3(0, 0, 1));
	float g = hash3(i + vec3(1, 0, 1));
	float h = hash3(i + vec3(0, 1, 1));
	float k = hash3(i + vec3(1, 1, 1));
	float k1 = b - a;
	float k2 = c - a;
	float k3 = e - a;
	float k4 = a - b - c + d;
	float k5 = a - c - e + h;
	float k6 = a - b - e + g;
	float k7 = -a + b + c - d + e - g - h + k;
	return vec4(a + k1 * u.x + k2 * u.y + k3 * u.z + k4 * u.x * u.y + k5 * u.y * u.z + k6 * u.z * u.x + k7 * u.x * u.y * u.z,
		du * (vec3(k1, k2, k3) + vec3(k4, k5, k6) * u.yzx + vec3(k6, k4, k5) * u.zxy + k7 * u.yzx * u.zxy));
}

// Stirs p along the sphere by a curl of noise, which winds eddies without smearing them. `size` is the
// noise cells per unit of p; eddies finer than the pixel footprint `w` fade out without a read.
vec3 stir(vec3 p, float size, float amount, float w, out float value) {
	float keep = clamp(1.6 - 1.4 * w * size, 0.0, 1.0);
	value = 0.5;
	if (keep <= 0.0) {
		return p;
	}
	vec3 stretch = vec3(size, size * 1.7, size);
	vec4 n = noised(p * stretch + size);
	value = mix(0.5, n.x, keep);
	return normalize(p + cross(p, n.yzw * stretch) * (amount * keep / (size * size)));
}

// Her belts and zones from south to north, by the y of the northern edge: how far from the light
// colour to the dark, a tint, and how roughly the winds shear there.
const int BANDS = 19;
const float BAND_TOP[19] = {-0.80, -0.69, -0.64, -0.55, -0.46, -0.425, -0.31, -0.215, -0.095, 0.075, 0.185, 0.235, 0.275, 0.405, 0.47, 0.585, 0.665, 0.775, 1.5};
const vec4 BAND_LOOK[19] = {
	vec4(0.50, 0.88, 0.95, 1.01), // dusky south
	vec4(0.12, 0.96, 0.99, 1.02),
	vec4(0.70, 0.99, 0.95, 0.90),
	vec4(0.05, 1.04, 1.03, 0.98),
	vec4(0.45, 0.86, 0.94, 1.03), // cool belt
	vec4(0.10, 1.02, 1.02, 1.00),
	vec4(0.42, 1.05, 0.98, 0.84), // ochre
	vec4(-0.10, 1.05, 1.05, 1.03),
	vec4(0.92, 1.01, 0.94, 0.90), // south equatorial belt, rust
	vec4(-0.12, 1.09, 1.07, 1.00), // equator, cream
	vec4(0.82, 1.02, 0.94, 0.88), // north equatorial belt
	vec4(0.35, 1.03, 0.97, 0.90),
	vec4(0.75, 1.02, 0.92, 0.86),
	vec4(0.00, 0.98, 1.01, 1.05), // pale grey zone
	vec4(0.60, 1.05, 0.96, 0.82),
	vec4(0.10, 1.03, 1.02, 0.97),
	vec4(0.55, 0.88, 0.93, 1.00),
	vec4(0.18, 0.95, 0.98, 1.01),
	vec4(0.55, 0.84, 0.91, 1.01) // dusky north
};
const float BAND_SHEAR[19] = {0.5, 0.4, 0.7, 0.3, 0.8, 0.4, 0.6, 0.35, 1.0, 0.45, 1.0, 0.7, 0.9, 0.25, 0.7, 0.35, 0.8, 0.5, 0.6};

// Ovals: y, longitude, half length, half height.
const vec4 STORMS[5] = {vec4(-0.265, 1.85, 0.135, 0.062), vec4(0.33, 2.7, 0.07, 0.036), vec4(-0.505, 1.25, 0.05, 0.03),
	vec4(-0.505, 4.4, 0.036, 0.022), vec4(0.52, 5.5, 0.055, 0.026)};
const vec3 STORM_LOOK[5] = {vec3(0.88, 0.61, 0.47), vec3(1.09, 1.08, 1.04), vec3(1.08, 1.08, 1.06), vec3(1.07, 1.07, 1.06), vec3(0.80, 0.68, 0.58)};

// n: body-frame normal, y along the pole. w: pixel footprint on the unit sphere.
// flow: where the winds have carried this point from, for finer detail on top.
vec3 ondra_surface(vec3 n, float w, bool cheap, out vec3 flow) {
	flow = n;
	if (cheap) {
		return mix(ondra_light, ondra_dark, 0.36);
	}
	// Finer swirls on the way down to her.
	float near = smoothstep(0.0016, 0.0006, w);

	// How rough the winds are here.
	float rough = BAND_SHEAR[0];
	for (int i = 1; i < BANDS; i++) {
		rough = mix(rough, BAND_SHEAR[i], smoothstep(BAND_TOP[i - 1] - 0.035, BAND_TOP[i - 1] + 0.035, n.y));
	}

	// Storms turn the air about them, and churn it in their wake.
	vec3 p = n;
	float oval = 0.0;
	float collar = 0.0;
	vec3 oval_look = vec3(1.0);
	vec2 oval_at = vec2(0.0);
	for (int i = 0; i < 5; i++) {
		vec4 s = STORMS[i];
		float ring = sqrt(1.0 - s.x * s.x);
		vec3 c = vec3(cos(s.y) * ring, s.x, sin(s.y) * ring);
		if (dot(n, c) < 0.75) {
			continue;
		}
		vec3 east = vec3(-c.z, 0.0, c.x) / ring;
		vec2 at = vec2(dot(n - c, east) / s.z, dot(n - c, cross(east, c)) / s.w);
		float d2 = dot(at, at);
		float down = -at.x * sign(s.x + 0.1);
		float wake = exp(-at.y * at.y * 0.35) * smoothstep(0.7, 1.8, down) * (1.0 - smoothstep(2.0, 7.0, down));
		rough += 1.5 * wake + 0.5 * exp(-d2 * 0.4);
		// A turn about the middle, strongest just inside the rim.
		float turn = 1.3 * exp(-d2 * 1.1) * sign(-s.x);
		p = p * cos(turn) + cross(c, p) * sin(turn) + c * dot(c, p) * (1.0 - cos(turn));
		if (d2 < 4.0) {
			float soft = max(0.13, 2.0 * w / s.w);
			float inside = 1.0 - smoothstep(1.0 - soft, 1.0 + soft, sqrt(d2));
			oval = inside;
			oval_look = STORM_LOOK[i];
			oval_at = at;
			collar = exp(-pow((sqrt(d2) - 1.35) / 0.28, 2.0));
		}
	}

	// Three sizes of eddy, each carried round by the one before.
	float big;
	float mid;
	float small;
	float unused;
	vec3 a = stir(p, 5.5, 0.05 + 0.07 * rough, w, big);
	vec3 b = stir(a, 15.0, 0.08 + 0.26 * rough, w, mid);
	vec3 e = stir(b, 41.0, 0.12 + 0.34 * rough, w, small);
	if (near > 0.0) {
		e = stir(e, 120.0, 0.45 * near, w, unused);
	}
	flow = e;
	// Grain, which also frays the edges of the bands.
	float speck_keep = clamp(1.5 - w * 95.0, 0.0, 1.0);
	float speck = speck_keep > 0.0 ? (noise3(e * vec3(70.0, 105.0, 70.0)) - 0.5) * speck_keep : 0.0;
	float l = e.y + (big - 0.5) * 0.014 + speck * 0.006;

	float soft = max(0.0045, w * 1.1);
	vec4 band = BAND_LOOK[0];
	for (int i = 1; i < BANDS; i++) {
		band = mix(band, BAND_LOOK[i], smoothstep(BAND_TOP[i - 1] - soft, BAND_TOP[i - 1] + soft, l));
	}
	// Broad patches, so no band is one colour all the way round.
	float patches = fbm(b * vec3(7.0, 12.0, 7.0), 3.0, w * 12.0) - 0.5;
	// A few faint lanes within the wide bands.
	float lanes = noise1(l * 31.0 + 5.3) - 0.5;
	lanes *= clamp(1.6 - w * 45.0, 0.0, 1.0);
	vec3 col = mix(ondra_light, ondra_dark, clamp(band.x + patches * 0.55 + lanes * 0.34, -0.2, 1.0)) * band.yzw;

	// Churned cloud: bright heads and dark gaps, most where the winds shear.
	float churn = (small - 0.5) * 0.9 + (mid - 0.5) * 0.5 + speck * 1.4;
	col *= 1.0 + churn * (0.10 + 0.17 * rough);

	// Dark blue-grey festoons trail from the equator's edges, leaning with the wind.
	float h = min(l + 0.095, 0.075 - l);
	if (h > -0.012 && h < 0.07) {
		float lean = h * (l > -0.01 ? 4.0 : -3.0) + (mid - 0.5) * 0.2;
		vec2 xz = vec2(cos(lean) * e.x - sin(lean) * e.z, sin(lean) * e.x + cos(lean) * e.z);
		float plume = noise3(vec3(xz * 14.0, l > -0.01 ? 3.0 : 9.0));
		float reach = smoothstep(-0.012, 0.004, h) * (1.0 - smoothstep(0.014, 0.07, h));
		float there = smoothstep(0.55, 0.72, plume + churn * 0.18) * reach;
		col = mix(col, ondra_dark * vec3(0.68, 0.77, 0.90), there * (l > -0.01 ? 0.85 : 0.55) * clamp(1.8 - w * 60.0, 0.4, 1.0));
	}

	if (oval > 0.0 || collar > 0.0) {
		// A pale hollow round it, which the belt cannot cross.
		col = mix(col, ondra_light * vec3(1.07, 1.06, 1.04), collar * 0.55);
		float r = length(oval_at);
		// Wound lanes inside, paler or darker toward the eye.
		float wound = noise1(r * 5.0 + churn * 2.5) - 0.5;
		vec3 inner = ondra_light * oval_look * (1.0 + wound * 0.16 + churn * 0.3 - 0.27 * exp(-pow((r - 0.84) / 0.15, 2.0)));
		col = mix(col, inner, oval * 0.94);
	}

	// Up close the wide bands alone look empty.
	float close = smoothstep(0.0012, 0.0002, w);
	if (close > 0.0) {
		col *= 1.0 + 0.32 * close * (fbm(e * vec3(190.0, 260.0, 190.0), 4.0, w * 260.0) - 0.5) * 2.0;
	}

	// Toward the poles the bands sink under a dim, bluish haze, mottled with small storms.
	float polar = smoothstep(0.66, 0.95, abs(n.y) + (big - 0.5) * 0.12);
	if (polar > 0.0) {
		vec3 haze = mix(ondra_light, ondra_dark, 0.48) * vec3(0.84, 0.90, 0.99);
		haze *= 1.0 + (mid - 0.5) * 0.34 + (small - 0.5) * 0.24 + patches * 0.35 + lanes * 0.12;
		col = mix(col, haze, polar * 0.76);
	}
	return col;
}

// Optical depth of the rings at radius r, blurred to a footprint of w.
float ring_depth(float r, float w) {
	float u = (r - ring_inner) / (ring_outer - ring_inner);
	float e = w / (ring_outer - ring_inner);
	float inside = clamp(u / max(e, 0.004) + 0.5, 0.0, 1.0) * clamp((1.0 - u) / max(e, 0.004) + 0.5, 0.0, 1.0);
	if (inside <= 0.0) {
		return 0.0;
	}
	float d = 0.25 + 1.0 * noise1(u * 9.0 + 2.3);
	float f = 38.0;
	float a = 0.75;
	for (int i = 0; i < 4; i++) {
		d += a * (noise1(u * f + 5.1 * float(i)) - 0.5) * clamp(1.4 - e * f, 0.0, 1.0);
		f *= 2.7;
		a *= 0.75;
	}
	d = max(d, 0.04) * mix(0.18, 1.0, smoothstep(0.0, 0.24, u));
	float g = max(e, 0.003);
	float gap = smoothstep(0.655 - g, 0.655 + g, u) * (1.0 - smoothstep(0.71 - g, 0.71 + g, u));
	float gap2 = smoothstep(0.925 - g, 0.925 + g, u) * (1.0 - smoothstep(0.933 - g, 0.933 + g, u));
	d *= (1.0 - 0.97 * gap) * (1.0 - 0.8 * gap2 * clamp(1.4 - e * 90.0, 0.0, 1.0));
	return d * inside * ring_opacity;
}

// Half the thickness of the sheet of ice, in 1,000 km.
const float RING_HALF = 0.0004;

// Ringlets too fine for ring_depth, down to some 60 m. A factor round 1; each size fades with the pixel.
float ring_fine(float r, float w) {
	float d = 1.0;
	float f = 1000.0;
	for (int i = 0; i < 4; i++) {
		float keep = clamp(1.5 - w * f, 0.0, 1.0);
		if (keep <= 0.0) {
			break;
		}
		float x = r * f;
		float c = floor(x);
		float t = smoothstep(0.0, 1.0, x - c);
		float n = mix(hash3(vec3(c, float(i) * 7.0, 3.0)), hash3(vec3(c + 1.0, float(i) * 7.0, 3.0)), t);
		// Mostly soft lanes, now and then a clean gap.
		d *= 1.0 + keep * ((n - 0.5) * 0.9 - 0.75 * smoothstep(0.80, 0.90, n));
		f *= 2.6;
	}
	return d;
}

// Loose blocks of ice: one to a cell at most, round, anywhere in it. x: how much of the pixel it covers, y: its light.
vec2 ice_block(vec2 p, float w, float seed) {
	vec2 c = floor(p);
	// Most are small, a few are not.
	float size = 0.015 + 0.16 * pow(hash3(vec3(c, seed)), 7.0);
	vec2 o = p - c - size - (1.0 - 2.0 * size) * vec2(hash3(vec3(c, seed + 20.0)), hash3(vec3(c, seed + 40.0)));
	// Lumps, not discs.
	float turn = 6.28 * hash3(vec3(c, seed + 60.0));
	float round_it = atan(o.y, o.x);
	float r = length(o) * (1.0 + 0.22 * sin(2.0 * round_it + turn) + 0.13 * sin(5.0 * round_it - turn * 3.0));
	float soft = max(w, size * 0.3);
	return vec2(clamp((size - r) / soft + 0.5, 0.0, 1.0) * min(1.0, 2.5 * size / soft), 0.85 + 0.75 * clamp(o.x / size, -1.0, 1.0));
}

// Clumps in the sheet, drawn out along the orbit, and loose ice close by. `at` lies in the ring plane, r
// from her middle. wr and wa: pixel across the ringlets and at its longest. x: a factor round 1 on the
// depth, y: on the light, z: the depth without the blocks, which are lit from all round.
vec3 ring_grains(vec2 at, float r, float wr, float wa, float blocks) {
	float d = 1.0;
	float f = 70.0;
	float w = max(wr, wa * 0.2);
	for (int i = 0; i < 3; i++) {
		float keep = clamp(1.5 - w * f, 0.0, 1.0);
		if (keep <= 0.0) {
			break;
		}
		// Round the circle and not by angle, so there is no seam.
		float n = noise3(vec3(at / r * f * 0.6, r * f + 31.0 * float(i)));
		d *= 1.0 + keep * (0.22 + 0.3 * float(i)) * (2.0 * n - 1.0);
		f *= 6.0;
	}
	float light = 1.0;
	float thin = d;
	// A few blocks of fifty metres, and many of ten.
	f = 6000.0;
	for (int i = 0; i < 2; i++) {
		float keep = blocks * clamp(1.5 - wa * f * 2.5, 0.0, 1.0);
		if (keep <= 0.0) {
			break;
		}
		vec2 one = ice_block(vec2(0.8 * at.x - 0.6 * at.y, 0.6 * at.x + 0.8 * at.y) * f, wa * f, float(i) * 9.0 + 3.0);
		// The dust between them thins out as they come clear; the mean stays.
		d *= mix(1.0, 0.80 + 6.0 * one.x, keep);
		light *= 1.0 + keep * one.x * (one.y - 0.7);
		at = at.yx;
		f *= 4.3;
	}
	return vec3(d, light, thin);
}

// Ondra's air. Heights are over the cloud tops, in 1,000 km: a thin violet haze reaches high, tan
// haze lies on the clouds, and below the tops it thickens without end.
const float AIR_HIGH = 0.6;      // nothing of it is seen from above here
const float TAN_SCALE = 0.030;
const float TAN_DEPTH = 0.17;
const float VIOLET_SCALE = 0.075;
const float VIOLET_DEPTH = 0.11;
const float DEEP_SCALE = 0.060;
const float DECK_NEAR = 0.040;   // below this the deck opens into layers
const float LAYER_GAP = 0.016;
const vec3 VIOLET = vec3(0.225, 0.200, 0.275);

// Light scattered toward the eye, with a bright lobe round the star.
float air_phase(float cs) {
	return 0.72 + 0.10 * 0.4375 / pow(1.5625 - 1.5 * cs, 1.5);
}

// Day and dusk at a place whose sun stands at `s` (sine of its height).
vec3 air_day(float s) {
	return smoothstep(-0.16, 0.30, s) * mix(vec3(1.0, 0.70, 0.52), vec3(1.0, 0.985, 0.95), smoothstep(-0.05, 0.40, s));
}

// How deep the two hazes are along a ray. `hit` is how far off the deck is, or below zero.
vec2 ondra_haze(float h, float r, float mu, float hit, float ndv) {
	vec2 scale = vec2(TAN_SCALE, VIOLET_SCALE);
	vec2 most = vec2(TAN_DEPTH, VIOLET_DEPTH);
	vec2 tau;
	if (hit >= 0.0) {
		// Thinned over the face of her, to keep her colours; twice as much at the limb, where it has to
		// meet the ray that just misses.
		tau = most / scale * hit * vec2(atmo_mean_density(h / scale.x, 0.0), atmo_mean_density(h / scale.y, 0.0)) * mix(0.6, 2.0, pow(1.0 - ndv, 5.0));
	} else {
		tau = most * vec2(atmo_chapman(r / scale.x, h / scale.x, mu), atmo_chapman(r / scale.y, h / scale.y, mu));
	}
	return tau * (1.0 - smoothstep(0.2, AIR_HIGH, h));
}

// Her colour at a height between the poles, without the weather.
vec3 ondra_band(float y) {
	vec4 band = BAND_LOOK[0];
	for (int i = 1; i < BANDS; i++) {
		band = mix(band, BAND_LOOK[i], smoothstep(BAND_TOP[i - 1] - 0.03, BAND_TOP[i - 1] + 0.03, y));
	}
	return mix(ondra_light, ondra_dark, clamp(band.x, 0.0, 1.0)) * band.yzw;
}

// The view from within the clouds. h: height over the tops, below zero inside. up, d and to_sun are in her
// own frame, as is the camera's place. `behind` is what shines in from space.
vec3 in_clouds(vec3 d, vec3 up, vec3 to_sun, float r, float h, vec3 behind, float px, bool cheap) {
	float mu = dot(d, up);
	float deep = max(-h, 0.0);
	float cs = dot(d, to_sun);
	vec3 day = air_day(dot(up, to_sun)) * sun_color + 0.008;
	vec3 tint = mix(ondra_band(up.y), vec3(0.60, 0.52, 0.43), 0.45);
	float lit = 0.03 + 0.97 * exp(-deep / 0.075);
	// The light loses its direction, and its blue, on the way down.
	float spread = exp(-deep / 0.05);
	tint = mix(tint * tint * 1.5, tint, 0.25 + 0.75 * spread);
	float glow = mix(0.9, air_phase(cs), 0.15 + 0.85 * spread);
	float above = mix(0.26, 1.06, smoothstep(-0.62, 0.45, mu));
	vec3 fog = tint * day * lit * glow * above;

	float thick = TAN_DEPTH / TAN_SCALE * (h > 0.0 ? exp(-h / TAN_SCALE) : exp(deep / DEEP_SCALE));
	float clear = 1.0; // of cloud
	float gone = 1.0;  // what the haze leaves, as far as the last layer
	vec3 sum = vec3(0.0);
	if (!cheap && abs(mu) > 0.004) {
		// The two nearest layers of cloud that way. Each fades out as the camera comes to it while the
		// next but one fades in, so that none is ever met as a wall.
		float y = h / LAYER_GAP;
		float way = mu > 0.0 ? 1.0 : -1.0;
		float level = mu > 0.0 ? floor(y) + 1.0 : ceil(y) - 1.0;
		float off = abs(level - y);
		float b = r * abs(mu);
		for (int i = 0; i < 2; i++) {
			float here = i == 0 ? smoothstep(0.0, 1.0, off) : 1.0 - smoothstep(0.0, 1.0, off);
			float rise = (off + float(i)) * LAYER_GAP;
			float c = rise * (2.0 * r + way * rise);
			float disc = b * b + way * c;
			// Only wisps over the tops.
			here *= level > 1.5 ? 0.0 : (level > 0.5 ? 0.30 : 1.0);
			if (disc > 0.0 && here > 0.0) {
				float t = c / (b + sqrt(disc));
				float seen = exp(-min(thick * t, 40.0));
				if (seen > 0.01) {
					vec3 at = (up * r + d * t) * vec3(38.0, 66.0, 38.0) + level * 13.7;
					float w = px * t * 50.0 / max(abs(mu), 0.03);
					float keep = clamp(1.5 - w, 0.0, 1.0);
					vec4 big = noised(at);
					// The big shapes bend the small ones, which makes them curl.
					float n = mix(0.5, big.x, keep) * 0.55 + 0.45 * fbm(at * 2.7 + big.yzw * 0.35, 4.0, w * 2.7);
					float body = smoothstep(0.30, 0.72, n);
					float side = clamp(dot(big.yzw, to_sun - up * dot(up, to_sun)) * -0.22, -0.32, 0.32) * keep;
					float under = 0.03 + 0.97 * exp(min(level, 0.0) * LAYER_GAP / 0.075);
					// From below the thick parts are dark, from above they are the bright tops.
					float shade = mu > 0.0 ? mix(1.25, 0.40, body) : mix(0.22, 1.38, body);
					vec3 cloud = tint * day * under * shade * (1.0 + side) * mix(0.9, glow, mu > 0.0 ? 1.0 - 0.6 * body : 0.3);
					float solid = here * mix(0.12, 0.93, body);
					sum += clear * ((gone - seen) * fog + seen * solid * cloud);
					clear *= 1.0 - solid;
					gone = seen;
				}
			}
			level += way;
		}
	}
	// What is left of space: nothing below the horizon, less and less above it.
	float a = max(h, 0.0);
	float left = TAN_DEPTH * atmo_chapman((r - h + a) / TAN_SCALE, a / TAN_SCALE, max(mu, 0.0))
		+ VIOLET_DEPTH * atmo_chapman((r - h + a) / VIOLET_SCALE, a / VIOLET_SCALE, max(mu, 0.0))
		+ TAN_DEPTH / TAN_SCALE * DEEP_SCALE * (exp(min(deep / DEEP_SCALE, 9.0)) - 1.0) / max(mu, 0.03);
	float open = exp(-min(left, 40.0)) * smoothstep(-0.03, 0.05, mu);
	// The disc itself blurs into a glow in cloud.
	behind = mix(min(behind, vec3(5.0)), behind, exp(-deep / 0.012));
	return sum + clear * (max(gone - open, 0.0) * fog + open * behind);
}

vec3 stars(vec3 d, float px) {
	vec3 a = abs(d);
	float m = max(a.x, max(a.y, a.z));
	vec3 fid = step(vec3(m), a);
	vec2 uv = (fid.x > 0.5 ? d.yz : (fid.y > 0.5 ? d.xz : d.xy)) / m;
	float face = dot(fid * sign(d), vec3(1.0, 2.0, 3.0)) + 4.0;
	vec2 g = uv * 42.0;
	vec2 c = floor(g);
	float h = hash3(vec3(c, face * 7.0));
	if (h > 0.34) {
		return vec3(0.0);
	}
	vec2 o = 0.2 + 0.6 * vec2(hash3(vec3(c, face + 20.0)), hash3(vec3(c, face + 40.0)));
	float r = length(g - c - o) / 42.0;
	// Many faint ones, a few bright, from bluish to orange.
	float mag = 2.8 * pow(hash3(vec3(c, face + 60.0)), 14.0) + 0.09;
	vec3 tint = mix(vec3(0.72, 0.84, 1.0), vec3(1.0, 0.80, 0.58), hash3(vec3(c, face + 80.0)));
	// The same light over more pixels at low resolution, so stars do not twinkle when turning.
	float size = max(px * 0.9, 0.0002) * (1.0 + 0.35 * min(mag, 1.5));
	return mix(vec3(1.0), tint, 0.7) * mag * exp(-r * r / (size * size));
}

void sky() {
	vec3 d = normalize(EYEDIR);
	bool cheap = AT_CUBEMAP_PASS;
	float px = max(length(fwidth(EYEDIR)) * 0.7, 1e-6);
	vec3 col = vec3(0.0);

	// Ondra's place against this ray
	float oc_t = dot(ondra_position, d);
	vec3 perp = d * oc_t - ondra_position;
	float q = length(perp);
	float depth_in = sqrt(max(ondra_radius * ondra_radius - q * q, 0.0));
	float ndv = depth_in / ondra_radius;
	float away = length(ondra_position);
	float high = away - ondra_radius; // of the camera, over her cloud tops
	bool hits = high > 0.0 && oc_t > 0.0 && q < ondra_radius;
	vec2 haze = vec2(0.0);
	vec3 haze_day = vec3(0.0);
	float drown = 0.0;
	if (high < AIR_HIGH) {
		vec3 low = hits ? perp - d * depth_in : d * max(oc_t, 0.0) - ondra_position;
		haze_day = air_day(dot(normalize(low), sun_direction));
		haze = ondra_haze(max(high, 0.0), ondra_radius + max(high, 0.0), -oc_t / away, hits ? oc_t - depth_in : -1.0, ndv);
		drown = (1.0 - exp(-haze.x - haze.y)) * haze_day.x + (high < 0.0 ? 1.0 - exp(high / 0.03) : 0.0);
	}

	// How bright the air of a moon is this way, by day.
	float air = cheap ? 0.0 : dot(1.0 - atmo_transmittance_to_space(d), vec3(0.333)) * smoothstep(-0.2, 0.05, dot(sun_direction, normalize(-atmo_planet_center)));
	// Things lit by nothing but a planet or the rings show faintly, and by day no more than that.
	float faint = smoothstep(0.02, 0.35, air);

	if (!cheap) {
		// Chord length is precise for tiny angles where acos is not.
		float sa = length(d - sun_direction);
		float star = 2.0 * sin(0.5 * clamp(sun_angular_radius, 0.0, 1.57));
		float glare = 0.05 / (0.05 + max(sa - star - 0.01, 0.0));
		float near_ondra = smoothstep(1.2, 3.5, q / ondra_radius + (oc_t < 0.0 ? 9.0 : 0.0));
		// A bright sky drowns them.
		col += stars(d, px) * exp(-25.0 * (air + drown)) * star_brightness * (1.0 - 0.8 * glare) * (0.15 + 0.85 * near_ondra);
		// Never less than a pixel or so, however far.
		float seen = max(star, px * 1.3);
		float disc = clamp((seen - sa) / px + 0.5, 0.0, 1.0);
		// The eye narrows as the star fills the view, so its face is not one white sheet.
		float big = smoothstep(0.02, 0.22, star);
		vec3 face = vec3(1.0);
		if (big > 0.0 && disc > 0.0) {
			float m = sqrt(max(1.0 - sa * sa / (seen * seen), 0.0));
			vec3 n = normalize(d - sun_direction * (dot(d, sun_direction) - star * m));
			float cells = fbm((n + 0.5 * n.yzx - 0.5 * n.zxy) * 30.0, 4.0, px / star * 37.0) + 0.5 * fbm((n - 0.5 * n.yzx + 0.5 * n.zxy) * 5.0, 2.0, 0.0);
			face = mix(vec3(1.0), pow(vec3(0.30 + 0.70 * m), vec3(0.7, 1.0, 1.5)) * (0.25 + 1.0 * cells), big);
		}
		// Glare starts at the edge of the disc and hardly grows with it.
		float k = 1.0 + max(sa - star, 0.0) / (0.0045 * clamp(sqrt(star / 0.00875), 0.7, 2.0));
		float glow = sun_glow * (0.5 * exp(-k * 0.55) + 0.02 / (1.0 + 0.05 * k * k)) * smoothstep(60.0, 10.0, k);
		col += sun_color * (face * (disc * sun_disc_gain * mix(1.0, 0.018, big)) + glow);
	}

	// The rings are a sheet with a little thickness. A ray meets the part of it on its own side of the
	// camera, in the middle of that part, so flying through the sheet changes nothing at once.
	float dp = dot(d, ondra_pole);
	float side = -dot(ondra_position, ondra_pole) * (dp > 0.0 ? -1.0 : 1.0); // height of the camera, toward where the ray comes from
	float slope = max(abs(dp), 1e-5);
	float edge_in = min(side, RING_HALF);
	float ring_t = (side - 0.5 * (edge_in - RING_HALF)) / slope;
	float ring_part = clamp((edge_in + RING_HALF) / (2.0 * RING_HALF), 0.0, 1.0);
	vec3 rp = d * ring_t - ondra_position;
	float rr = length(rp);
	// Pixel on the sheet: long away from the eye, short across.
	float rw = px * ring_t * (1.0 + abs(dot(rp, d - ondra_pole * dp)) / (max(rr, 1e-4) * slope));
	rw = min(rw, 0.1);
	vec3 ring_col = vec3(0.0);
	float ring_a = 0.0;
	float sp = dot(sun_direction, ondra_pole);
	bool on_sheet = ring_part > 0.0 && ring_t < 1e4 && rr > ring_inner - rw - 0.02 && rr < ring_outer + rw + 0.02;
	float tau = 0.0;
	float ice = 1.0;
	float veil = 0.0; // depth of the sheet as light leaks through it
	if (on_sheet) {
		tau = ring_depth(rr, rw);
		veil = tau;
		if (!cheap && rw < 0.03) {
			// Up close it breaks up into ringlets and grains.
			vec3 ax = normalize(abs(ondra_pole.y) < 0.9 ? cross(ondra_pole, vec3(0, 1, 0)) : cross(ondra_pole, vec3(1, 0, 0)));
			vec2 at = vec2(dot(rp, ax), dot(rp, cross(ax, ondra_pole)));
			float fine = ring_fine(rr, rw);
			// Within a hundred metres numbers are too coarse to draw a block.
			vec3 grains = ring_grains(at, rr, rw, px * ring_t / slope, smoothstep(0.00005, 0.00018, ring_t));
			veil = min(tau * fine * grains.z, 6.0);
			tau = min(tau * fine * grains.x, 6.0);
			ice = clamp(0.7 + 0.3 * grains.z, 0.6, 1.35) * grains.y * mix(1.0, fine, 0.35);
		}
		ring_a = 1.0 - exp(-tau * ring_part * 1.6 / max(slope, 0.2));
	}
	// Seen from its own level the sheet is thinner than a pixel, and rays slip past. Then it is a line.
	float line = 0.0;
	float dh2 = max(1.0 - dp * dp, 1e-6);
	float across = oc_t + side * (dp > 0.0 ? -1.0 : 1.0) * dp; // along the plane, to the point nearest her axis
	vec3 flat_o = ondra_position - ondra_pole * dot(ondra_position, ondra_pole);
	float cam2 = dot(flat_o, flat_o);
	float out2 = across * across - dh2 * (cam2 - ring_outer * ring_outer);
	float in2 = across * across - dh2 * (cam2 - ring_inner * ring_inner);
	if (ring_opacity > 0.0 && slope < 0.05 && out2 > 0.0 && (cam2 > ring_outer * ring_outer ? across > 0.0 : cam2 < ring_inner * ring_inner)) {
		bool outside = cam2 > ring_outer * ring_outer;
		float ta = outside ? (across - sqrt(out2)) / dh2 : (across + sqrt(max(in2, 0.0))) / dh2;
		float tb = (across + sqrt(out2)) / dh2;
		float ha = side - slope * ta;
		float hb = side - slope * tb;
		float tm = ha * hb < 0.0 ? side / slope : (abs(ha) < abs(hb) ? ta : tb);
		float miss = ha * hb < 0.0 ? 0.0 : min(abs(ha), abs(hb));
		float wide = px * tm;
		float cover = clamp((max(RING_HALF, 0.75 * wide) - miss) / wide + 0.5, 0.0, 1.0);
		// Only while the whole sheet is but a few pixels from front to back.
		line = cover * (1.0 - smoothstep(2.0, 7.0, abs(side) * (tb - ta) / (tb * wide))) * mix(0.9, 1.0, clamp(RING_HALF / wide, 0.0, 1.0));
		if (line > ring_a) {
			ring_t = tm;
			rp = d * tm - ondra_position;
			rr = length(rp);
			rw = 0.05;
			veil = 1.0;
		}
	}
	if (ring_a > 0.0 || line > 0.0) {
		float along = dot(rp, sun_direction);
		float off = length(rp - sun_direction * along);
		// Her shadow has a soft edge, and the part in it still has her own light.
		float soft = 0.09 + rw;
		float shade = along < 0.0 ? smoothstep(ondra_radius - soft, ondra_radius + soft, off) : 1.0;
		float shine = mix(0.045, 0.13, faint) * (0.6 + 0.8 * (1.0 - smoothstep(ring_inner, ring_outer, rr)));
		shade = mix(shine, 1.0, shade);
		// Lit face reflects; from the far side only light leaking through the thin lanes is seen.
		float same_side = smoothstep(-0.02, 0.02, sp * -dp);
		float grain = (0.72 + 0.28 * noise1(rr * 23.0)) * ice;
		float forward = 0.6 * pow(max(dot(d, sun_direction), 0.0), 6.0);
		float lit = mix(0.55 * exp(-veil * 1.3) + forward * exp(-veil), 0.62, max(same_side, line)) * smoothstep(0.0, 0.12, abs(sp));
		ring_col = ring_color * sun_color * (grain * lit * shade * (1.0 + 0.5 * line) + 0.004);
		ring_a = max(ring_a, line);
	}

	vec3 body_col[3];
	float body_a[3];
	for (int i = 0; i < 3; i++) {
		body_a[i] = 0.0;
		if (i >= moon_count) {
			continue;
		}
		float tc = dot(moon_position[i], d);
		float R = moon_radius[i];
		// Closest-approach vector, not b*b - c: smooth for a 200 km moon at 16,000 km.
		vec3 perp = d * tc - moon_position[i];
		float q = length(perp);
		float w = px * max(tc, 1e-6);
		if (tc <= 0.0 || q > R + w) {
			continue;
		}
		body_a[i] = clamp((R - q) / w + 0.5, 0.0, 1.0) * min(1.0, R / w);
		vec3 n = normalize(perp - d * sqrt(max(R * R - q * q, 0.0)));
		float nz = cheap ? 0.5 : 0.65 * fbm(n * 2.6 + float(i) * 9.0, float(cloud_octaves), w / R * 2.6) + 0.35 * fbm(n * 11.0, 3.0, w / R * 11.0);
		float ndl = dot(n, sun_direction) + (nz - 0.5) * 0.12;
		body_col[i] = moon_color[i] * (0.45 + 1.1 * nz) * sun_color * smoothstep(-0.02, 1.0, ndl) * 1.02;
		if (tc > oc_t) {
			col = mix(col, body_col[i], body_a[i]);
			body_a[i] = 0.0;
		}
	}

	// Ondra
	float w = px * max(oc_t, 1e-6);
	bool ring_front = ring_t < oc_t - depth_in;
	if (!ring_front) {
		col = mix(col, ring_col, ring_a);
	}
	vec3 ax = vec3(1.0, 0.0, 0.0);
	vec3 az = vec3(0.0, 0.0, 1.0);
	bool near_body = high > 0.0 && oc_t > 0.0 && q < ondra_radius + w * 6.0 + 0.03;
	if (near_body || high < DECK_NEAR) {
		// Her own axes, turned with her day.
		vec3 x0 = normalize(abs(ondra_pole.y) < 0.9 ? cross(ondra_pole, vec3(0, 1, 0)) : cross(ondra_pole, vec3(1, 0, 0)));
		vec3 z0 = cross(x0, ondra_pole);
		float cs = cos(ondra_spin);
		float sn = sin(ondra_spin);
		ax = cs * x0 + sn * z0;
		az = cs * z0 - sn * x0;
	}
	if (near_body) {
		vec3 n = (perp - d * depth_in) / max(ondra_radius, q);
		vec3 b = vec3(dot(n, ax), dot(n, ondra_pole), dot(n, az));
		float ndl = dot(n, sun_direction);
		vec3 sun_lit = vec3(smoothstep(-0.10, 0.22, ndl) * mix(max(ndl, 0.0), 1.0, 0.12)) * vec3(1.0, 0.985, 0.96);
		// Ring shadow
		float ts = -dot(n, ondra_pole) * ondra_radius / (abs(sp) < 1e-4 ? 1e-4 : sp);
		if (ts > 0.0) {
			float rs = length(n * ondra_radius + sun_direction * ts);
			sun_lit *= mix(1.0, exp(-ring_depth(rs, 0.03 + w)), 0.45);
		}
		// To where the ray meets her, which is much nearer than her middle when flying low.
		float reach = px * max(oc_t - depth_in, 1e-4);
		float foot = reach / ondra_radius / max(ndv, 0.15);
		vec3 flow;
		vec3 surf = ondra_surface(b, foot, cheap, flow);
		// Low over the deck the cloud tops stand up, lit from the star's side.
		float relief = cheap ? 0.0 : smoothstep(0.0006, 0.0001, foot);
		if (relief > 0.0 && ndl > -0.1) {
			vec3 to_sun = vec3(dot(sun_direction, ax), dot(sun_direction, ondra_pole), dot(sun_direction, az)) - b * ndl;
			vec4 heap = vec4(0.0);
			float f = 120.0;
			float a = 0.55;
			for (int i = 0; i < 3; i++) {
				float keep = clamp(1.5 - foot * f * 1.5, 0.0, 1.0);
				if (keep > 0.0) {
					vec4 one = noised(flow * vec3(f, f * 1.5, f) + heap.yzw * 0.5);
					heap += a * keep * vec4(one.x - 0.5, one.yzw);
				}
				f *= 3.7;
				a *= 0.62;
			}
			surf *= 1.0 + relief * clamp(0.55 * heap.x - 0.26 * dot(heap.yzw, to_sun), -0.5, 0.5);
		}
		// The limb sinks into her high haze.
		surf = mix(surf, vec3(0.62, 0.55, 0.47), 0.6 * pow(1.0 - ndv, 3.5));
		// At night she has the light of her rings, a little more at the limb.
		float night = mix(0.0022, 0.034, faint) + mix(0.010, 0.05, faint) * pow(1.0 - ndv, 4.0);
		vec3 oc = surf * sun_color * (sun_lit * (0.72 + 0.28 * ndv) + night);
		float soft = max(w, ondra_radius * 0.004);
		col = mix(col, oc, clamp((ondra_radius - q) / soft + 0.5, 0.0, 1.0));
		// Thin haze shell outside the hard edge
		float shell = max(q - ondra_radius, 0.0) / 0.006;
		col += smoothstep(-0.5, 0.5, (q - ondra_radius) / soft) * exp(-shell) * 0.10 * sun_color * ondra_light * (0.05 + 0.95 * smoothstep(-0.2, 0.3, ndl)) * smoothstep(0.1, AIR_HIGH, high);
	}
	if (ring_front) {
		col = mix(col, ring_col, ring_a);
	}
	for (int i = 0; i < 3; i++) {
		if (body_a[i] > 0.0) {
			float hide = ring_t > 0.0 && ring_t < dot(moon_position[i], d) ? 1.0 - ring_a : 1.0;
			col = mix(col, body_col[i], body_a[i] * hide);
		}
	}

	// Her air, and below it her clouds, which the camera can fly into.
	if (high < AIR_HIGH) {
		// Smoothing dims the rim of a disc this much brighter than a bright sky.
		col = min(col, vec3(mix(200.0, 9.0, clamp(drown * 4.0, 0.0, 1.0))));
		vec3 space = col;
		if (high > 0.0) {
			vec3 light = sun_color * (haze_day * air_phase(dot(d, sun_direction)) + 0.004);
			vec2 dim = exp(-haze);
			col = col * dim.x * dim.y + light * (VIOLET * (1.0 - dim.y) * dim.x + vec3(0.50, 0.42, 0.33) * (1.0 - dim.x));
		}
		if (high < DECK_NEAR) {
			vec3 up = -ondra_position / away;
			mat3 own = transpose(mat3(ax, ondra_pole, az));
			vec3 deck = in_clouds(own * d, own * up, own * sun_direction, away, high, space, px, cheap);
			col = mix(deck, col, smoothstep(0.0, DECK_NEAR, high));
		}
	}

	if (cheap) {
		// The haze quad is not in the ambient cubemap, so add the air (and ground bounce) here.
		vec3 tr;
		vec3 air = atmo_scatter(d, -1.0, 6, tr);
		col = col * tr + air;
		col += starlight * smoothstep(-0.1, 0.4, dot(d, normalize(-atmo_planet_center)));
	} else if (atmo_camera_altitude < atmo_top_altitude) {
		vec3 tr = atmo_transmittance_to_space(d);
		col *= min(tr / max(dot(tr, vec3(0.2126, 0.7152, 0.0722)), 1e-6), vec3(3.0));
	}
	COLOR = col;
}
