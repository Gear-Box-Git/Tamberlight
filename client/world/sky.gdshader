shader_type sky;
// Far bodies, ray-traced. Positions and radii are camera-relative in units of 1,000 km.
// Set the same atmo_* values here as on the haze quad: they light the ambient cubemap and
// redden bodies low in the air (the quad itself can only dim them grey).
#include "atmosphere.gdshaderinc"

uniform vec3 sun_direction = vec3(0.0, 1.0, 0.0);
uniform vec3 sun_color = vec3(3.0, 2.88, 2.7);
uniform float sun_angular_radius = 0.0045;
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
vec3 ondra_surface(vec3 n, float w, bool cheap) {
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

	// Chord length is precise for tiny angles where acos is not.
	float sa = length(d - sun_direction);
	float oc_t = dot(ondra_position, d);
	if (!cheap) {
		float glare = 0.05 / (0.05 + max(sa - 0.02, 0.0)) ;
		float near_ondra = smoothstep(1.2, 3.5, length(d * oc_t - ondra_position) / ondra_radius + (oc_t < 0.0 ? 9.0 : 0.0));
		// A bright sky drowns them.
		float air = dot(1.0 - atmo_transmittance_to_space(d), vec3(0.333)) * smoothstep(-0.2, 0.05, dot(sun_direction, normalize(-atmo_planet_center)));
		col += stars(d, px) * exp(-25.0 * air) * star_brightness * (1.0 - 0.8 * glare) * (0.15 + 0.85 * near_ondra);
		float disc = clamp((sun_angular_radius - sa) / px + 0.5, 0.0, 1.0);
		float k = sa / sun_angular_radius;
		col += sun_color * (disc * sun_disc_gain + sun_glow * (0.5 * exp(-k * 0.55) + 0.02 / (1.0 + 0.05 * k * k)) * smoothstep(60.0, 10.0, k));
	}

	// Ring plane
	float dp = dot(d, ondra_pole);
	float ring_t = dot(ondra_position, ondra_pole) / (abs(dp) < 1e-5 ? 1e-5 : dp);
	vec3 rp = d * ring_t - ondra_position;
	float rr = length(rp);
	float rw = min(fwidth(rr), 0.1); // blows up where the ring plane meets infinity
	vec3 ring_col = vec3(0.0);
	float ring_a = 0.0;
	float sp = dot(sun_direction, ondra_pole);
	if (ring_t > 0.0 && ring_t < 1e4 && rr > ring_inner - rw - 0.02 && rr < ring_outer + rw + 0.02) {
		float tau = ring_depth(rr, rw);
		ring_a = 1.0 - exp(-tau * 1.6 / max(abs(dp), 0.25));
		float along = dot(rp, sun_direction);
		float off = length(rp - sun_direction * along);
		float soft = 0.02 + rw;
		float shade = along < 0.0 ? smoothstep(ondra_radius - soft, ondra_radius + soft, off) : 1.0;
		// Lit face reflects; from the far side only light leaking through the thin lanes is seen.
		float same_side = smoothstep(-0.02, 0.02, sp * -dp * sign(ring_t));
		float grain = 0.72 + 0.28 * noise1(rr * 23.0);
		float forward = 0.6 * pow(max(dot(d, sun_direction), 0.0), 6.0);
		float lit = mix(0.55 * exp(-tau * 1.3) + forward * exp(-tau), 0.62, same_side) * smoothstep(0.0, 0.12, abs(sp));
		ring_col = ring_color * sun_color * (grain * lit * shade + 0.004);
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
	vec3 perp = d * oc_t - ondra_position;
	float q = length(perp);
	float w = px * max(oc_t, 1e-6);
	float depth_in = sqrt(max(ondra_radius * ondra_radius - q * q, 0.0));
	bool ring_front = ring_t < oc_t - depth_in;
	if (!ring_front) {
		col = mix(col, ring_col, ring_a);
	}
	if (oc_t > 0.0 && q < ondra_radius + w * 6.0 + 0.03) {
		vec3 n = (perp - d * depth_in) / max(ondra_radius, q);
		vec3 ax = normalize(abs(ondra_pole.y) < 0.9 ? cross(ondra_pole, vec3(0, 1, 0)) : cross(ondra_pole, vec3(1, 0, 0)));
		vec3 az = cross(ax, ondra_pole);
		vec3 b = vec3(dot(n, ax), dot(n, ondra_pole), dot(n, az));
		float cs = cos(ondra_spin);
		float sn = sin(ondra_spin);
		b.xz = vec2(cs * b.x + sn * b.z, cs * b.z - sn * b.x);
		float ndv = depth_in / ondra_radius;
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
		vec3 surf = ondra_surface(b, reach / ondra_radius / max(ndv, 0.15), cheap);
		// The limb sinks into her high haze.
		surf = mix(surf, vec3(0.62, 0.55, 0.47), 0.6 * pow(1.0 - ndv, 3.5));
		vec3 oc = surf * sun_color * (sun_lit * (0.72 + 0.28 * ndv) + 0.0006);
		float soft = max(w, ondra_radius * 0.004);
		col = mix(col, oc, clamp((ondra_radius - q) / soft + 0.5, 0.0, 1.0));
		// Thin haze shell outside the hard edge
		float shell = max(q - ondra_radius, 0.0) / 0.006;
		col += smoothstep(-0.5, 0.5, (q - ondra_radius) / soft) * exp(-shell) * 0.10 * sun_color * ondra_light * smoothstep(-0.2, 0.3, ndl);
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
