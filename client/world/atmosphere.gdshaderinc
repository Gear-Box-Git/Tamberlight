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
// How many times thicker than the everyday haze the worst of a storm is.
uniform float atmo_storm_gain = 60.0;
// The nearest storm: from the camera to its middle on the ground, in metres. No radius, no storm, and then
// atmo_dust_amount holds everywhere. See storm_at in crates/tl-world/src/weather.rs.
uniform vec3 atmo_storm_at = vec3(0.0);
uniform float atmo_storm_radius = 0.0;
uniform float atmo_storm_top = 9000.0;
uniform float atmo_storm_dust = 1.0;
// Over the ground, the way it moves; and metres from its middle to its edge in 32 directions, from there round.
uniform vec3 atmo_storm_ahead = vec3(1.0, 0.0, 0.0);
uniform float atmo_storm_rim[32];
// How far its wind has carried its lobes round (cosine and sine) and up (share of the noise, which repeats).
uniform vec2 atmo_storm_turn = vec2(1.0, 0.0);
uniform float atmo_storm_rise = 0.0;
// Red is broad and smooth, green is heaps like those of a cloud. See make_noise.py.
uniform sampler3D atmo_storm_noise : repeat_enable, filter_linear;
// How little daylight is left deep inside.
uniform float atmo_storm_gloom = 0.055;
// Gusts close by: how far the wind has carried them past the camera, in kilometres.
uniform vec3 atmo_gust_run = vec3(0.0);
// Lightning: from the camera to it in metres, and how bright it is now.
uniform vec4 atmo_flash = vec4(0.0);
uniform vec3 atmo_ambient = vec3(0.0060, 0.0053, 0.0045);
uniform vec3 atmo_space_tint = vec3(0.95, 0.80, 0.63);
// Clear air round a camera low down: how much of the dust is missing right at the camera.
uniform float atmo_near_clear : hint_range(0.0, 0.95) = 0.92;
// How far below datum the stand-in ground lies, so it never shows through a canyon.
uniform float atmo_stand_in_depth = 3000.0;
uniform vec3 atmo_ground_albedo = vec3(0.39, 0.165, 0.078);

// What a storm's own stuff adds to the dust that always hangs, for each kilometre, where it is so thick, 0 to 1. It counts
// three times over, so that a storm is thin at its edge and closes in fast. The same as VfxRoot.haze_between.
float atmo_storm_load(float dust) {
	return (atmo_storm_gain - 1.0) * dust * dust * dust;
}

vec3 atmo_dust_sigma() {
	return atmo_dust_extinction * (1.0 + atmo_storm_load(atmo_dust_amount));
}

// The most steps taken through a storm. They are as long as the way to its surface allows, and the same at every graphics
// level, so that none sees further into one. The few that are needed inside it end as soon as nothing more shows.
const int ATMO_STORM_STEPS = 34;

// A storm's sizes are all shares of its height. Oru's, at nine kilometres, has 1.
float atmo_storm_size() {
	return atmo_storm_top / 9000.0;
}

// Kilometres to the nearest outside of the storm, or less than none outside. q is measured from its middle on the
// ground: ahead, up and aside. The edge is the server's own (storm_at in crates/tl-world/src/weather.rs), so what is
// drawn and what hides are in one place. It stands up as a wall that leans out over its own foot.
float atmo_storm_inside(vec3 q, bool fine) {
	float size = atmo_storm_size();
	float round_it = atan(q.z, q.x) * (16.0 / PI) + 32.0;
	int i = int(round_it);
	float f = fract(round_it);
	float edge = mix(atmo_storm_rim[i & 31], atmo_storm_rim[(i + 1) & 31], f * f * (3.0 - 2.0 * f)) * 0.001;
	vec3 n = vec3(q.x * atmo_storm_turn.x + q.z * atmo_storm_turn.y, q.y * 1.3, q.z * atmo_storm_turn.x - q.x * atmo_storm_turn.y) / (27.0 * size);
	n.y -= atmo_storm_rise;
	vec2 big = textureLod(atmo_storm_noise, n, 0.0).rg;
	float lobes = 2.8 * (big.r - 0.5) + 3.0 * (big.g - 0.5);
	if (fine) {
		lobes += 1.2 * (textureLod(atmo_storm_noise, n * 5.0 + 0.37, 0.0).g - 0.5);
	}
	float tall = 0.0008 * atmo_storm_top;
	float side = 0.85 * edge - length(q.xz) + size * (2.4 * smoothstep(0.0, 0.35, q.y / tall) - 1.7);
	float over = tall - q.y;
	float soft = 3.0 * size;
	float k = clamp(0.5 + 0.5 * (over - side) / soft, 0.0, 1.0);
	return mix(over, side, k) - soft * k * (1.0 - k) + lobes * size;
}

// How thick the storm is, 0 to 1, that many kilometres inside it.
float atmo_storm_thick(float inside) {
	return smoothstep(0.0, 0.9 * atmo_storm_size(), inside);
}

// A storm carries its load far higher than the everyday haze lies. Kilometres.
float atmo_storm_height() {
	return 0.00055 * atmo_storm_top;
}

// Gusts: how much thicker or thinner the air is here than the storm is as a whole. About 1 in the middle.
float atmo_gust(vec3 p) {
	vec3 n = (p + atmo_gust_run) / 0.9;
	float g = textureLod(atmo_storm_noise, n, 0.0).g + 0.5 * textureLod(atmo_storm_noise, n * 3.0 + 0.2, 0.0).r;
	return clamp(1.0 + 2.6 * (g - 0.75), 0.3, 2.2);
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
	float hs = atmo_storm_height();
	return exp(-atmo_dust_extinction * hd * atmo_chapman(r / hd, h / hd, mu)
			- atmo_dust_extinction * atmo_storm_load(atmo_dust_amount) * hs * atmo_chapman(r / hs, h / hs, mu)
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

	// With a storm in the way, most steps go into it, closest together where the eye meets it, or its walls
	// would show as slices.
	vec2 storm = atmo_storm_span(dir, tc, p2, R, t0, t1);
	bool stormy = storm.y > storm.x;
	float size = atmo_storm_size();
	vec3 storm_eye;
	vec3 storm_dir;
	vec3 storm_sun;
	if (stormy) {
		vec3 over = normalize(atmo_storm_at - atmo_planet_center);
		mat3 axes = mat3(atmo_storm_ahead, over, cross(over, atmo_storm_ahead));
		storm_eye = -atmo_storm_at * 0.001 * axes;
		storm_dir = dir * axes;
		storm_sun = atmo_sun_direction * axes;
	}
	int part = stormy ? 0 : 3; // on the way to the storm, in it, behind it; or there is none
	int several = stormy ? max(steps / 2, 4) : steps;
	int done = 0; // of this part
	float inside = -1e9; // how deep in the storm the last step ended
	float thick = 0.0; // and how much it holds there
	vec3 front = vec3(0.0); // light of the clear air before it
	float past_it = 1.0; // what its own stuff lets through
	float met = h0; // how high up the eye meets it

	float hd = atmo_dust_scale_height * 0.001;
	float ha = atmo_scale_height * 0.001;
	float mus0 = dot(up, atmo_sun_direction);
	float cs = dot(dir, atmo_sun_direction);
	float g = atmo_dust_g;
	// Phases are times pi, so atmo_sun_color matches a DirectionalLight3D's colour * energy.
	float ph_d = 0.7 * 0.27 * (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * cs, 1.5) + 0.3 * 0.27;
	float ph_a = 0.1875 * (1.0 + cs * cs);

	// Looked up at three distances at every graphics level, whatever the steps.
	bool gusty = atmo_dust_amount > 0.05;
	vec3 gusts = gusty ? vec3(atmo_gust(dir * 0.05), atmo_gust(dir * 0.17), atmo_gust(dir * 0.5)) : vec3(1.0);

	float low = atmo_low(h0);
	vec3 sum = vec3(0.0);
	float t = t0;
	float h = h0 + t * (t - 2.0 * tc) / (sqrt(max(r0 * r0 + t * (t - 2.0 * tc), 0.0)) + r0);
	vec3 sun_end = vec3(0.0);
	for (int i = 0; i < ATMO_STORM_STEPS + 2 * several; i++) {
		float tn;
		float tm;
		vec3 q_at;
		bool within = part == 1;
		done++;
		if (part == 3) {
			float s1 = s0 + ds * float(done);
			float sm = s1 - 0.5 * ds;
			tn = done == steps ? t1 : tp + s1 * abs(s1);
			tm = tp + sm * abs(sm);
		} else if (within) {
			// Longer and longer along a ray that only grazes it, or there would be none left for what lies behind.
			float far = inside < 0.0 ? max(-0.55 * inside, size * (0.09 + 0.03 * float(done))) : size * (0.1 + 0.05 * float(max(done - 16, 0))) + 0.5 * inside;
			if (atmo_dust_amount > 0.0) {
				far = min(far, 0.05 + 0.5 * t);
			}
			tn = done == ATMO_STORM_STEPS ? storm.y : min(t + far, storm.y);
			float was = inside;
			float up_q = tn * (tn - 2.0 * tc);
			q_at = vec3(storm_eye.x + storm_dir.x * tn, h0 + up_q / (sqrt(max(r0 * r0 + up_q, 0.0)) + r0), storm_eye.z + storm_dir.z * tn);
			inside = atmo_storm_inside(q_at, true);
			if (was < 0.0 && inside > 0.0) {
				// Stop right at its face and go on from there, or the steps would show as rings like those on a map.
				float back = inside / (inside - was);
				tn = mix(tn, t, back);
				q_at = mix(q_at, vec3(storm_eye.x + storm_dir.x * t, h, storm_eye.z + storm_dir.z * t), back);
				inside = 0.0;
				if (past_it > 0.9) {
					met = q_at.y;
				}
			}
			tm = 0.5 * (t + tn);
		} else {
			float x = float(done) / float(several);
			tn = part == 0 ? mix(t0, storm.x, x) : mix(storm.y, t1, x * x);
			tm = 0.5 * (t + tn);
		}
		float q = tn * (tn - 2.0 * tc);
		float hn = h0 + q / (sqrt(max(r0 * r0 + q, 0.0)) + r0);
		q = tm * (tm - 2.0 * tc);
		float rm = sqrt(max(r0 * r0 + q, 0.0));
		float hm = max(h0 + q / (rm + r0), -2.0);
		float mus = (r0 * mus0 + tm * cs) / rm;

		float load = atmo_storm_load(atmo_dust_amount);
		if (atmo_storm_radius > 0.0) {
			// Close to the camera the server's own amount counts.
			float here = exp(-t / (2.5 * size));
			load *= here;
			if (within) {
				float now = atmo_storm_load(atmo_storm_dust * atmo_storm_thick(inside));
				load += 0.5 * (thick + now) * (1.0 - here);
				thick = now;
			}
		}
		float dt = tn - t;
		float dust_dt = atmo_dust_path(tn, low) - atmo_dust_path(t, low);
		vec3 tau_h = atmo_dust_extinction * dust_dt * atmo_mean_density(max(h, -2.0) / hd, max(hn, -2.0) / hd);
		vec3 tau_a = atmo_air_scattering * dt * atmo_mean_density(max(h, -2.0) / ha, max(hn, -2.0) / ha);
		vec3 sun_d = atmo_dust_extinction * hd * atmo_chapman(rm / hd, hm / hd, mus);
		vec3 sun_a = atmo_air_scattering * ha * atmo_chapman(rm / ha, hm / ha, mus);
		float night = atmo_planet_shadow(hm, rm, mus, 3.0);
		float day = smoothstep(-0.30, 0.35, mus);
		// Part of the dust-scattered light carries on forward, so direct light sees less extinction.
		vec3 direct = exp(-0.8 * sun_d - sun_a) * night;
		vec3 multi = 0.45 * exp(-0.075 * sun_d - 0.5 * sun_a) * day;
		vec3 tau = tau_h + tau_a;
		vec3 clear = tau_h * atmo_dust_albedo * (ph_d * direct + multi) + tau_a * (ph_a * direct + 0.6 * multi);
		clear = clear * atmo_sun_color + tau * atmo_ambient;
		vec3 blown = vec3(0.0);
		if (load > 0.0) {
			float hs = atmo_storm_height();
			vec3 tau_s = atmo_dust_extinction * load * dt * atmo_mean_density(max(h, -2.0) / hs, max(hn, -2.0) / hs);
			if (gusty && tm < 1.2) {
				tau_s *= mix(mix(gusts.x, gusts.y, clamp(tm / 0.15, 0.0, 1.0)), gusts.z, clamp((tm - 0.15) / 0.4, 0.0, 1.0)) * (1.0 - smoothstep(0.5, 1.2, tm)) + smoothstep(0.5, 1.2, tm);
			}
			// Its own shade: what lies towards the Sun, close by and further in. A little gets through all the same.
			float deep = smoothstep(0.0, 5.0 * size, inside);
			float shade = 1.0;
			if (within) {
				shade = 0.6 * atmo_storm_thick(atmo_storm_inside(q_at + storm_sun * 0.7 * size, false))
						+ 0.8 * atmo_storm_thick(atmo_storm_inside(q_at + storm_sun * 2.3 * size, false)) + 3.0 * deep;
			}
			float height = clamp(hm / (0.0008 * atmo_storm_top), 0.0, 1.0);
			float lit = exp(-1.5 * shade) * mix(0.35, 1.0, smoothstep(0.0, 0.5, height));
			// The open sky lights the outside of it, most of all high up, and hardly the foot under its lean.
			float sky = mix(0.02, 0.15, height) * exp(-max(inside, 0.0) / (1.3 * size));
			vec3 glow = vec3(max(sky, atmo_storm_gloom)) + 0.08 * lit;
			blown = tau_s * atmo_storm_albedo * (atmo_sun_color * ((0.5 * ph_d + 0.13) * direct * lit + glow * exp(-0.5 * sun_a) * day + atmo_ambient * 5.0));
			if (atmo_flash.w > 0.0) {
				float off = length(dir * tm - atmo_flash.xyz * 0.001) / (2.4 * size);
				blown += tau_s * vec3(0.62, 0.66, 1.0) * atmo_flash.w / pow(1.0 + off * off, 2.0);
			}
			tau += tau_s;
			past_it *= exp(-tau_s.g);
			direct *= exp(-1.5 * min(load, 1.0));
		}
		vec3 seg = exp(-tau);
		vec3 part_seen = transmittance * (1.0 - seg) / max(tau, vec3(1e-7));
		sum += (clear + blown) * part_seen;
		front += clear * part_seen * past_it;
		transmittance *= seg;
		t = tn;
		h = hn;
		sun_end = direct * max(mus, 0.0) + 0.5 * multi;
		if (transmittance.r < 0.002 || part > 1 && done == several) {
			break;
		}
		if (part == 0 && done == several || within && t >= storm.y) {
			part++;
			done = 0;
			if (part == 1) {
				inside = atmo_storm_inside(vec3(storm_eye.x + storm_dir.x * tn, hn, storm_eye.z + storm_dir.z * tn), true);
				thick = atmo_storm_load(atmo_storm_dust * atmo_storm_thick(inside));
			}
		}
	}
	// Art direction: a storm takes the light from the air before it, so that its wall stands dark over the land and is
	// seen coming from far off. Nothing but the brightness of that air changes, not how far anyone sees.
	// Darkest along its foot, and the land just before it goes along, or that would end in a pale line.
	float foot = 1.0 - smoothstep(0.0, 0.0004 * atmo_storm_top, met);
	float taken = 1.0 - past_it;
	if (stormy && storm.y >= t1 - 0.001) {
		taken = max(taken, smoothstep(-5.0, 0.0, inside));
	}
	sum -= front * mix(0.45, 0.70, foot) * taken;
	// Art direction: the haze reads greyer from the ground and tanner from orbit.
	sum *= mix(vec3(1.0), atmo_space_tint, smoothstep(0.1, 0.8, h0 / (top - R)));
	if (ground) {
		// Stand-in ground wherever no mesh is drawn, so the sky never shows through the planet.
		sum += transmittance * atmo_ground_albedo * (sun_end * atmo_sun_color + atmo_ambient);
		transmittance = vec3(0.0);
	}
	return sum;
}
