// Thin line along each particle's Y axis, always turned to the camera. Sparks and speed streaks.
// Particle custom data: y age 0-1 (sparks cool with age), w brightness.
shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform;
#include "common.gdshaderinc"
#include "rooms.gdshaderinc"

uniform float width = 0.03;
uniform float min_pixels = 0.9;
uniform vec4 colour : source_color = vec4(1.0);
uniform float hot_kelvin = 0.0; // above zero: glows and cools from this temperature
uniform float gain = 1.0;
uniform float use_custom_w = 1.0;

varying flat float age;
varying flat float bright;

void vertex() {
	age = INSTANCE_CUSTOM.y;
	bright = mix(1.0, INSTANCE_CUSTOM.w, use_custom_w);
	vec3 c = (MODELVIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 a = (MODELVIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	vec3 side = normalize(cross(a, c) + vec3(1e-6));
	float px = 2.0 * -c.z / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);
	float w = max(width, px * min_pixels);
	bright *= clamp(width / w, 0.12, 1.0);
	VERTEX = c + a * VERTEX.y + side * VERTEX.x * w;
}

void fragment() {
	if (in_a_room((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz)) {
		discard;
	}
	vec2 q = abs(UV * 2.0 - 1.0);
	float a = (1.0 - q.x * q.x) * smoothstep(1.0, 0.2, q.y);
	if (hot_kelvin > 0.0) {
		ALBEDO = heat_ramp(hot_kelvin * (1.0 - 0.42 * age)) * gain;
		a *= smoothstep(1.0, 0.7, age);
	} else {
		ALBEDO = colour.rgb * gain;
	}
	ALPHA = clamp(a * bright * colour.a, 0.0, 1.0) * COLOR.a * through_haze(length(VERTEX));
}
