shader_type spatial;
// A bolt of lightning: a strip that always faces the camera, with a hot core and a soft glow. See storm_bolt.gd.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled, skip_vertex_transform;

#include "atmosphere.gdshaderinc"

uniform float light = 1.0;
uniform float wide = 11.0; // metres to the edge of the glow

varying vec3 shine;

void vertex() {
	vec3 at = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 along = mat3(MODELVIEW_MATRIX) * NORMAL;
	float pixel = -at.z * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	float half_width = max(wide, pixel * 2.2);
	VERTEX = at + normalize(cross(along, at) + vec3(1e-6)) * UV.x * half_width;
	vec3 through;
	vec3 way = mat3(INV_VIEW_MATRIX) * at;
	atmo_scatter(normalize(way), length(way), 6, through);
	shine = vec3(0.80, 0.84, 1.0) * through * light * UV.y;
}

void fragment() {
	float x = abs(UV.x);
	float bright = 9.0 * smoothstep(0.34, 0.05, x) + 0.55 * pow(1.0 - x, 3.0);
	ALBEDO = shine * bright;
}
