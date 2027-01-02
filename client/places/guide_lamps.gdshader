shader_type spatial;
// The light of the lamps that lead ships in: see guide_lamps.gd. Each is one square that faces the eye, never smaller
// than a few pixels, so the rows can be made out from kilometres away. Dust dims it like any other light.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled, skip_vertex_transform;

#include "res://world/atmosphere.gdshaderinc"

uniform float seconds = 0.0;
uniform float lit = 1.0;      // part of the row that is lit, from its first lamp to its last
uniform float size = 0.45;     // metres, of the bright middle
uniform float least = 2.4;    // pixels, the same
uniform float strength = 6.0;
uniform float every = 9.0;    // pairs from one run of light to the next
uniform float beat = 1.3;     // seconds for it to get there

const float HALO = 7.0;       // the square is this many times the middle

varying vec2 spot;
varying flat vec3 light;

void vertex() {
	vec3 middle = (VIEW_MATRIX * MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	float dist = length(middle);
	float pixel = -middle.z * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	float r = max(size, pixel * least);
	// A short bright run, and never quite dark, so that the way is there between two of them.
	float behind = fract(seconds / beat - INSTANCE_CUSTOM.x / every);
	float run = mix(0.55, 0.3 + 1.4 * exp(-5.0 * behind), INSTANCE_CUSTOM.z);
	float on = clamp((lit * 1.1 - INSTANCE_CUSTOM.y) * 12.0, 0.0, 1.0);
	// Dust between here and there
	float up = max(atmo_camera_altitude * 0.001, 0.0);
	// From far off all of them fall on one spot, and together would hide the port.
	on *= mix(1.0, 0.3, smoothstep(1200.0, 4000.0, dist));
	vec3 from_planet = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz - CAMERA_POSITION_WORLD - atmo_planet_center;
	float there = max((length(from_planet) - atmo_ground_radius) * 0.001, 0.0);
	float dusty = max(atmo_dust_scale_height * 0.001, 0.001);
	vec3 through = exp(-atmo_dust_sigma() * atmo_dust_path(dist * 0.001, atmo_low(up)) * atmo_mean_density(up / dusty, there / dusty));
	// Farther than anyone needs them they go out softly, and right before the eye they do not blind.
	float seen = (1.0 - smoothstep(25000.0, 40000.0, dist)) * smoothstep(1.0, 12.0, dist);
	light = COLOR.rgb * strength * run * on * through * seen;
	spot = (UV * 2.0 - 1.0) * HALO;
	VERTEX = middle * (1.0 - min(0.4, dist * 0.3) / dist) + vec3(spot * r, 0.0);
	if (on * seen <= 0.0 || middle.z > 0.0) {
		VERTEX = vec3(0.0, 0.0, 1.0); // nothing to draw
	}
}

void fragment() {
	float d = dot(spot, spot);
	float edge = 1.0 - smoothstep(0.6, 1.0, sqrt(d) / HALO);
	float core = exp(-1.2 * d);
	float heart = exp(-6.0 * d); // white only in the very middle
	ALBEDO = light * (core + 0.12 / (1.0 + d) * edge) + vec3(light.g * heart * 0.4);
}
