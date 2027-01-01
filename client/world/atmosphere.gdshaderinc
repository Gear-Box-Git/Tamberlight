// Single scattering round a planet, plus a cheap isotropic term for multiple scattering.
// Uniforms are in metres; the maths below runs in kilometres.
// Altitude always comes from atmo_camera_altitude + small terms, never length(big) - radius.

uniform vec3 atmo_planet_center = vec3(0.0, -200002.0, 0.0);
uniform float atmo_camera_altitude = 2.0;
uniform float atmo_ground_radius = 200000.0;
uniform float atmo_top_altitude = 90000.0;
uniform float atmo_scale_height = 8000.0;
uniform float atmo_dust_scale_height = 2000.0;
uniform vec3 atmo_sun_direction = vec3(0.0, 1.0, 0.0);
uniform vec3 atmo_sun_color = vec3(3.0, 2.88, 2.7);
uniform vec3 atmo_air_scattering = vec3(0.0032, 0.0029, 0.0026);
uniform vec3 atmo_dust_extinction = vec3(0.104, 0.122, 0.152);
uniform vec3 atmo_dust_albedo = vec3(0.98, 0.85, 0.735);
uniform vec3 atmo_storm_albedo = vec3(1.0, 0.75, 0.57);
uniform float atmo_dust_g : hint_range(0.0, 0.95) = 0.66;
uniform float atmo_dust_amount : hint_range(0.0, 1.0) = 0.0;
uniform float atmo_storm_gain = 40.0;
// The nearest storm: from the camera to its middle on the ground, in metres. No radius, no storm, and then
// atmo_dust_amount holds everywhere. See storm_at in crates/tl-world/src/weather.rs.
uniform vec3 atmo_storm_at = vec3(0.0);
uniform float atmo_storm_radius = 0.0;
uniform float atmo_storm_top = 9000.0;
uniform float atmo_storm_dust = 1.0;
uniform vec3 atmo_ambient = vec3(0.0060, 0.0053, 0.0045);
uniform vec3 atmo_space_tint = vec3(0.95, 0.80, 0.63);
// Clear air round a camera low down: how much of the dust is missing right at the camera.
uniform float atmo_near_clear : hint_range(0.0, 0.95) = 0.92;
// How far below datum the stand-in ground lies, so it never shows through a canyon.
uniform float atmo_stand_in_depth = 3000.0;
uniform vec3 atmo_ground_albedo = vec3(0.39, 0.165, 0.078);

vec3 atmo_dust_sigma() {
	return atmo_dust_extinction * pow(atmo_storm_gain, atmo_dust_amount);
}

float atmo_hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float atmo_noise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(mix(atmo_hash(i), atmo_hash(i + vec3(1, 0, 0)), f.x), mix(atmo_hash(i + vec3(0, 1, 0)), atmo_hash(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(atmo_hash(i + vec3(0, 0, 1)), atmo_hash(i + vec3(1, 0, 1)), f.x), mix(atmo_hash(i + vec3(0, 1, 1)), atmo_hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

// How much dust, 0 to 1, hangs t km along dir and h km up. The storm is where the server has it, with an edge
// that billows in its own way, so close to the camera the server's own amount counts.
float atmo_dust_at(vec3 dir, float t, float h) {
	if (atmo_storm_radius <= 0.0) {
		return atmo_dust_amount;
	}
	vec3 from_mid = dir * t - atmo_storm_at * 0.001;
	vec3 up = normalize(atmo_storm_at - atmo_planet_center);
	float away = length(from_mid - up * dot(from_mid, up)) / (atmo_storm_radius * 0.001);
	float dust = 0.0;
	if (away < 1.25) {
		float billow = atmo_noise(from_mid * 0.16) + 0.5 * atmo_noise(from_mid * 0.45) - 0.75;
		dust = atmo_storm_dust * (1.0 - smoothstep(0.7, 1.0, away - 0.3 * billow))
			* (1.0 - smoothstep(0.5, 1.0, h / (atmo_storm_top * 0.001) - 0.5 * billow));
	}
	return mix(dust, atmo_dust_amount, exp(-t / 2.5));
}

// Path length to space in scale heights, times ground density.
// x = r/H, a = altitude/H, mu = cos(zenith angle). Schueler-style Chapman approximation.
float atmo_chapman(float x, float a, float mu) {
	float c = sqrt(1.5708 * x);
	float up = exp(-a) * c / (c * abs(mu) + 1.0);
	if (mu >= 0.0) {
		return up;
	}
	float s = sqrt(max(1.0 - mu * mu, 0.0));
	float a0 = a - x * mu * mu / (1.0 + s); // altitude of the lowest point of the path
	return max(2.0 * sqrt(1.5708 * x * s) * exp(min(-a0, 12.0)) - up, 0.0);
}

// Kilometres of dusty air met over the first t kilometres. Art direction: near things keep their
// dark shadows, at 3 km there is as much haze as in even air, and far off it thickens more slowly,
// so that hills still show on the horizon. The same at every graphics level.
float atmo_dust_path(float t, float low) {
	float far = max(t - 4.0, 0.0);
	return t - low * (atmo_near_clear * t * exp(-t / 1.2) + 0.6 * far * far / (far + 3.0));
}

// Storms have to hide things, and from high up the clear air round the camera would show as a hole.
float atmo_low(float h0) {
	return (1.0 - atmo_dust_amount) * (1.0 - smoothstep(3.0, 15.0, h0));
}

// Whether the haze over this many metres is too faint to see, even towards the sun. Most of a room is.
bool atmo_unseen(float dist) {
	float t = dist * 0.001;
	if (atmo_storm_radius > 0.0 && t > 2.0 && length(atmo_storm_at) < dist + 1.3 * atmo_storm_radius) {
		return false;
	}
	vec3 most = atmo_dust_sigma() * atmo_dust_path(t, atmo_low(atmo_camera_altitude * 0.001)) + atmo_air_scattering * t;
	return max(most.r, max(most.g, most.b)) < 0.0005;
}

// Mean of exp(-h) over a segment whose height runs linearly from a to b.
float atmo_mean_density(float a, float b) {
	float d = b - a;
	return abs(d) < 0.01 ? exp(-a) * (1.0 - 0.5 * d) : (exp(-a) - exp(-b)) / d;
}

// 1 in sunlight, 0 in the planet's shadow. h, r in km.
float atmo_planet_shadow(float h, float r, float mu, float soft_km) {
	if (mu >= 0.0) {
		return 1.0;
	}
	float s = sqrt(max(1.0 - mu * mu, 0.0));
	return smoothstep(-soft_km, 0.0, h - min(h, 0.0) - r * mu * mu / (1.0 + s));
}

// Transmittance from the camera to space along dir (no ground test).
vec3 atmo_transmittance_to_space(vec3 dir) {
	float h = max(atmo_camera_altitude * 0.001, -2.0);
	float r = atmo_ground_radius * 0.001 + h;
	float mu = dot(dir, normalize(-atmo_planet_center));
	float hd = atmo_dust_scale_height * 0.001;
	float ha = atmo_scale_height * 0.001;
	return exp(-atmo_dust_sigma() * hd * atmo_chapman(r / hd, h / hd, mu)
			- atmo_air_scattering * ha * atmo_chapman(r / ha, h / ha, mu));
}

// Where along dir, from t0 to t1, the nearest storm may be: an upright round box with room for its billows.
// The second is not above the first if it is out of the way. tc and p2 as in atmo_scatter.
vec2 atmo_storm_span(vec3 dir, float tc, float p2, float ground, float t0, float t1) {
	if (atmo_storm_radius <= 0.0) {
		return vec2(0.0);
	}
	vec3 up = normalize(atmo_storm_at - atmo_planet_center);
	vec3 from_mid = -atmo_storm_at * 0.001;
	from_mid -= up * dot(from_mid, up);
	vec3 along = dir - up * dot(dir, up);
	float a = max(dot(along, along), 1e-6);
	float b = dot(along, from_mid);
	float wide = 1.25 * atmo_storm_radius * 0.001;
	float in_reach = b * b - a * (dot(from_mid, from_mid) - wide * wide);
	float high = ground + 1.3 * atmo_storm_top * 0.001;
	float under = high * high - p2;
	if (in_reach <= 0.0 || under <= 0.0) {
		return vec2(0.0);
	}
	in_reach = sqrt(in_reach);
	under = sqrt(under);
	return vec2(max(t0, max((-b - in_reach) / a, tc - under)), min(t1, min((in_reach - b) / a, tc + under)));
}

// Light scattered toward the camera between it and `dist` metres along unit vector dir.
// dist < 0 means nothing was drawn there: the ray runs to space or to a plain ground sphere.
vec3 atmo_scatter(vec3 dir, float dist, int steps, out vec3 transmittance) {
	transmittance = vec3(1.0);
	float R = atmo_ground_radius * 0.001;
	float h0 = atmo_camera_altitude * 0.001;
	float r0 = R + h0;
	float top = R + atmo_top_altitude * 0.001;
	vec3 up = normalize(-atmo_planet_center);
	float mu = dot(dir, up);
	float tc = -r0 * mu;
	vec3 perp = up * r0 + dir * tc;
	float p2 = dot(perp, perp);
	float disc = top * top - p2;
	if (disc <= 0.0) {
		return vec3(0.0);
	}
	float half_chord = sqrt(disc);
	float t0 = max(tc - half_chord, 0.0);
	float t1 = tc + half_chord;
	bool ground = false;
	if (dist >= 0.0) {
		t1 = min(t1, dist * 0.001);
	} else {
		float rg = R + min(h0 - 0.0005, -0.001 * atmo_stand_in_depth);
		float gd = rg * rg - p2;
		if (mu < 0.0 && gd > 0.0) {
			t1 = max(tc - sqrt(gd), 0.0);
			ground = true;
		}
	}
	if (t1 <= t0) {
		return vec3(0.0);
	}

	// Steps grow with the square of the distance from the lowest point, where the air is thickest.
	float tp = clamp(tc, t0, t1);
	float s0 = -sqrt(tp - t0);
	float ds = (sqrt(t1 - tp) - s0) / float(steps);

	// With a storm in the way, most steps go into it, closest together where the eye enters, or its walls
	// would show as slices.
	vec2 storm = atmo_storm_span(dir, tc, p2, R, t0, t1);
	bool stormy = storm.y > storm.x;
	int before = stormy ? max(steps / 2, 4) : 0;
	int count = stormy ? before + steps + before : steps;

	float hd = atmo_dust_scale_height * 0.001;
	float ha = atmo_scale_height * 0.001;
	float mus0 = dot(up, atmo_sun_direction);
	float cs = dot(dir, atmo_sun_direction);
	float g = atmo_dust_g;
	// Phases are times pi, so atmo_sun_color matches a DirectionalLight3D's colour * energy.
	float ph_d = 0.7 * 0.27 * (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * cs, 1.5) + 0.3 * 0.27;
	float ph_a = 0.1875 * (1.0 + cs * cs);

	float low = atmo_low(h0);
	vec3 sum = vec3(0.0);
	float t = t0;
	float h = h0 + t * (t - 2.0 * tc) / (sqrt(max(r0 * r0 + t * (t - 2.0 * tc), 0.0)) + r0);
	vec3 sun_end = vec3(0.0);
	for (int i = 0; i < count; i++) {
		float tn;
		float tm;
		if (!stormy) {
			float s1 = s0 + ds * float(i + 1);
			float sm = s1 - 0.5 * ds;
			tn = i == steps - 1 ? t1 : tp + s1 * abs(s1);
			tm = tp + sm * abs(sm);
		} else if (i < before) {
			tn = mix(t0, storm.x, float(i + 1) / float(before));
			tm = 0.5 * (t + tn);
		} else if (i < before + steps) {
			float x = float(i - before + 1) / float(steps);
			tn = mix(storm.x, storm.y, x * x);
			tm = 0.5 * (t + tn);
		} else {
			float x = float(i - before - steps + 1) / float(before);
			tn = mix(storm.y, t1, x * x);
			tm = 0.5 * (t + tn);
		}
		float q = tn * (tn - 2.0 * tc);
		float hn = h0 + q / (sqrt(max(r0 * r0 + q, 0.0)) + r0);
		q = tm * (tm - 2.0 * tc);
		float rm = sqrt(max(r0 * r0 + q, 0.0));
		float hm = max(h0 + q / (rm + r0), -2.0);
		float mus = (r0 * mus0 + tm * cs) / rm;

		float dust = atmo_dust_at(dir, tm, hm);
		vec3 sig_d = atmo_dust_extinction * pow(atmo_storm_gain, dust);
		vec3 alb_d = mix(atmo_dust_albedo, atmo_storm_albedo, smoothstep(0.0, 0.8, dust));
		float dt = tn - t;
		float dust_dt = atmo_dust_path(tn, low) - atmo_dust_path(t, low);
		vec3 tau_d = sig_d * dust_dt * atmo_mean_density(max(h, -2.0) / hd, max(hn, -2.0) / hd);
		vec3 tau_a = atmo_air_scattering * dt * atmo_mean_density(max(h, -2.0) / ha, max(hn, -2.0) / ha);
		vec3 tau = tau_d + tau_a;

		vec3 sun_d = sig_d * hd * atmo_chapman(rm / hd, hm / hd, mus);
		vec3 sun_a = atmo_air_scattering * ha * atmo_chapman(rm / ha, hm / ha, mus);
		// Part of the dust-scattered light carries on forward, so direct light sees less extinction.
		vec3 direct = exp(-0.8 * sun_d - sun_a) * atmo_planet_shadow(hm, rm, mus, 3.0);
		vec3 multi = 0.45 * exp(-0.075 * sun_d - 0.5 * sun_a) * smoothstep(-0.30, 0.35, mus);

		vec3 src = tau_d * alb_d * (ph_d * direct + multi) + tau_a * (ph_a * direct + 0.6 * multi);
		src = src * atmo_sun_color + tau * atmo_ambient;
		vec3 seg = exp(-tau);
		sum += transmittance * src * (1.0 - seg) / max(tau, vec3(1e-7));
		transmittance *= seg;
		t = tn;
		h = hn;
		sun_end = direct * max(mus, 0.0) + 0.5 * multi;
		if (transmittance.r < 0.002) {
			break;
		}
	}
	// Art direction: the haze reads greyer from the ground and tanner from orbit.
	sum *= mix(vec3(1.0), atmo_space_tint, smoothstep(0.1, 0.8, h0 / (top - R)));
	if (ground) {
		// Stand-in ground wherever no mesh is drawn, so the sky never shows through the planet.
		sum += transmittance * atmo_ground_albedo * (sun_end * atmo_sun_color + atmo_ambient);
		transmittance = vec3(0.0);
	}
	return sum;
}
