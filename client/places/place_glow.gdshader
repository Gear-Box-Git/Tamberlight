shader_type spatial;
// The lights of a place seen from far off, one square each: see place_glow.gd. A light is drawn as large as it looks, but
// never sharper than about a pixel, and what it gives in all stays the same. So nothing shows when it takes over,
// and nothing flickers or goes out however far away it is.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled, skip_vertex_transform;

#include "res://world/atmosphere.gdshaderinc"

uniform float from = 240.0;  // metres: the lamps themselves begin to fade
uniform float to = 400.0;    // and are gone
uniform float haze = 0.6;    // part of the light that the air round a crowd of them gives
uniform float on_planet = 0.0; // 1 with a planet below, so that the atmo_ values mean something
uniform float soft = 0.6;    // blur, pixels

varying vec2 spot;           // metres from the middle
varying flat vec2 half_size;
varying flat float blur_x;
varying flat float blur_y;
varying flat vec3 light;

void vertex() {
	float crowded = step(3.5, UV2.y);
	float kind = UV2.y - 4.0 * crowded;
	vec3 middle = (VIEW_MATRIX * MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float dist = length(middle);
	mat3 turn = mat3(VIEW_MATRIX) * mat3(MODEL_MATRIX);
	vec3 half_box = CUSTOM0.rgb;
	// half the width and height it covers on the screen
	vec2 h = abs(turn[0].xy) * half_box.x + abs(turn[1].xy) * half_box.y + abs(turn[2].xy) * half_box.z;
	float scale = length(turn[1]);
	// From the air a town is seen by the light it throws about, not by its windows, and eyes get used to the dark.
	float high = smoothstep(2000.0, 12000.0, dist) * on_planet;
	float seen = UV2.x * scale * scale * 0.25;
	if (kind == 1.0) {
		seen = UV2.x * scale * scale * max(dot(normalize(turn * NORMAL), -middle / dist), 0.3 * high);
	}
	float pixel = -middle.z * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	float least = pixel * soft;
	float air = step(1.5, kind);
	float large = max(h.x, h.y);
	// A row of windows lights a round patch of air, not a stripe.
	vec2 blur = mix(vec2(least), max(max(h, vec2(large * 0.6)), vec2(least * 2.0)), air);
	h *= 1.0 - air;
	float t = clamp((dist - from) / (to - from), 0.0, 1.0);
	float on = t * t * (3.0 - 2.0 * t); // the same as Godot's distance fade
	// Dust between here and there
	float up = max(atmo_camera_altitude * 0.001, 0.0);
	vec3 out_from_planet = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - CAMERA_POSITION_WORLD - atmo_planet_center;
	float there = max((length(out_from_planet) - atmo_ground_radius) * 0.001, 0.0);
	float dusty = atmo_dust_scale_height * 0.001;
	vec3 through = exp(-atmo_dust_sigma() * atmo_dust_path(dist * 0.001, atmo_low(up)) * atmo_mean_density(up / dusty, there / dusty));
	// Eyes only get used to the dark at night, and only a town on the ground lights the air.
	float ground = (1.0 - smoothstep(10.0, 20.0, there)) * on_planet;
	float night = (1.0 - smoothstep(-0.12, 0.08, dot(normalize(out_from_planet), atmo_sun_direction))) * ground;
	light = CUSTOM1.rgb * on * seen * through * mix(1.0, clamp(pow(dist / 2500.0, 0.8), 1.0, 25.0), night);
	// By night most lit windows are the faint ones of window_dusk, which have no point here. The others stand for them.
	light *= mix(1.0, 2.8, night * step(0.5, kind));
	// The air glows only where there is some, and only round something far enough off to be seen as a whole.
	// From space the patches of air stand for all of it: single windows are too faint to add up.
	float space = smoothstep(15000.0, 40000.0, dist) * ground;
	light *= mix(1.0, mix(clamp(atmo_dust_sigma().g / 0.06, 0.0, 1.0) * smoothstep(4.0, 12.0, dist / large), 1.0, space), air);
	// spread over a box, or over a soft patch of air
	light *= air > 0.5 ? mix(haze * ground, 1.0, space) * mix(1.0, pow(max(dist / 20000.0, 1.0), 1.3), night) : 1.0 - space * crowded;
	light /= air > 0.5 ? 6.2832 * blur.x * blur.y : max(4.0 * h.x * h.y, 1e-6);
	half_size = h;
	blur_x = blur.x;
	blur_y = blur.y;
	vec2 reach = h + 2.6 * blur;
	spot = UV * reach;
	// a little nearer than the wall it is in, or its edge would sink into that
	// and far off in front of the ground, which is drawn too roughly there to have the canyon a town is in
	// From nearby only just, or the lamps in a room would come out through its roof.
	float lift = max(reach.x, reach.y) * 1.5 + 0.2;
	float sunk = kind == 1.0 ? 1.0 - abs(dot(normalize(turn * NORMAL), middle / dist)) : 0.0;
	lift = mix(mix(0.12, lift, sunk), lift, max(air, smoothstep(400.0, 1500.0, dist)));
	lift = min(lift + 0.03 * high * dist, dist * 0.5);
	VERTEX = middle * (1.0 - lift / dist) + vec3(spot * (1.0 - lift / dist), 0.0);
	if (on * seen <= 0.0 || (air > 0.5 && ground <= 0.0) || middle.z > 0.0) {
		VERTEX = vec3(0.0, 0.0, 1.0); // nothing to draw
	}
}

// How much of a strip from -h to h is seen through a blur of b.
float strip(float x, float h, float b) {
	float k = 1.7 / b;
	return 1.0 / (1.0 + exp(-k * (x + h))) - 1.0 / (1.0 + exp(-k * (x - h)));
}

void fragment() {
	float shape;
	if (half_size.x + half_size.y <= 0.0) {
		vec2 q = spot / vec2(blur_x, blur_y);
		shape = max(exp(-0.5 * dot(q, q)) - 0.034, 0.0);      // nothing left at the edge of the square
	} else {
		shape = strip(spot.x, half_size.x, blur_x) * strip(spot.y, half_size.y, blur_y);
	}
	ALBEDO = light * shape;
}
