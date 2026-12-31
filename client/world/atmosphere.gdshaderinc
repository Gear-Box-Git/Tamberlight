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
uniform vec3 atmo_storm_albedo = vec3(1.0, 0.79, 0.66);
uniform float atmo_dust_g : hint_range(0.0, 0.95) = 0.66;
uniform float atmo_dust_amount : hint_range(0.0, 1.0) = 0.0;
uniform float atmo_storm_gain = 40.0;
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

	float hd = atmo_dust_scale_height * 0.001;
	float ha = atmo_scale_height * 0.001;
	vec3 sig_d = atmo_dust_sigma();
	vec3 alb_d = mix(atmo_dust_albedo, atmo_storm_albedo, smoothstep(0.0, 0.8, atmo_dust_amount));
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
	for (int i = 0; i < steps; i++) {
		float s1 = s0 + ds * float(i + 1);
		float sm = s1 - 0.5 * ds;
		float tn = i == steps - 1 ? t1 : tp + s1 * abs(s1);
		float tm = tp + sm * abs(sm);
		float q = tn * (tn - 2.0 * tc);
		float hn = h0 + q / (sqrt(max(r0 * r0 + q, 0.0)) + r0);
		q = tm * (tm - 2.0 * tc);
		float rm = sqrt(max(r0 * r0 + q, 0.0));
		float hm = max(h0 + q / (rm + r0), -2.0);
		float mus = (r0 * mus0 + tm * cs) / rm;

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
