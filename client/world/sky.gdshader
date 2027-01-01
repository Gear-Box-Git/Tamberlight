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

// n: body-frame normal, y along the pole. w: pixel footprint on the unit sphere.
vec3 ondra_surface(vec3 n, float w, bool cheap) {
	float lat = n.y;
	if (cheap) {
		return mix(ondra_light, ondra_dark, 0.45);
	}
	// Finer swirls on the way down to her.
	float more = 3.0 * smoothstep(0.0016, 0.0006, w);
	// Squeezing x and z against y draws the turbulence out along the winds.
	float swirl = fbm(vec3(n.xz * 3.5, lat * 9.0).xzy, float(cloud_octaves - 1) + more, w * 9.0) - 0.5;
	vec3 q = vec3(n.x * 5.0, lat * 34.0 + swirl * 9.0, n.z * 5.0);
	float streak = fbm(q, float(cloud_octaves) + more, w * 34.0) - 0.5;
	float l = lat + swirl * 0.085 + streak * 0.055;
	float broad = noise1(l * 7.0 + 3.7) * 0.62 + noise1(l * 17.0 + 11.0) * 0.38;
	float fine = mix(0.5, noise1(l * 85.0 + streak * 3.0), clamp(1.5 - w * 85.0, 0.0, 1.0));
	float d = smoothstep(0.22, 0.82, broad + streak * 0.55 + (fine - 0.5) * 0.16);
	vec3 c = mix(ondra_light, ondra_dark, d * 0.62);
	// Thin cloud edges drawn out along the winds, sharp on one side as they shear past each other.
	vec3 e = vec3(n.x * 2.4, lat * 74.0 + swirl * 5.0, n.z * 2.4);
	float edges = fbm(e, float(cloud_octaves - 1) + more, w * 74.0) + streak * 0.22;
	float sharp = max(0.02, w * 9.0);
	float sheets = smoothstep(0.47 - sharp, 0.47 + sharp, edges) * (1.0 - smoothstep(0.47, 0.72, edges));
	c *= 1.07 - 0.25 * sheets;
	// Up close the wide bands alone look empty.
	c *= 1.0 + 0.9 * (fbm(q * 9.0 + swirl * 20.0, 5.0, w * 306.0) - 0.5) * smoothstep(0.0012, 0.0002, w);
	c *= 0.93 + 0.34 * streak + 0.1 * (fine - 0.5);
	return mix(c, c * vec3(0.86, 0.87, 0.90), smoothstep(0.72, 1.0, abs(lat)));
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
		surf = mix(surf, vec3(0.62, 0.55, 0.47), 0.45 * pow(1.0 - ndv, 4.0));
		vec3 oc = surf * sun_color * (sun_lit * (0.72 + 0.28 * ndv) + 0.0006);
		col = mix(col, oc, clamp((ondra_radius - q) / w + 0.5, 0.0, 1.0));
		// Thin haze shell outside the hard edge
		float shell = max(q - ondra_radius, 0.0) / 0.006;
		col += step(ondra_radius, q) * exp(-shell) * 0.10 * sun_color * ondra_light * smoothstep(-0.2, 0.3, ndl);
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
