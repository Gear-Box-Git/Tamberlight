// Overlay for radiator panels at work: tubes under a dull red to orange skin.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled;
#include "common.gdshaderinc"

uniform sampler3D noise3 : repeat_enable, filter_linear;
uniform float heat : hint_range(0.0, 1.0) = 0.0;
uniform vec3 across = vec3(0.0, 0.0, 1.0); // axis the tubes are spaced along
uniform vec3 low = vec3(0.0);
uniform vec3 size = vec3(1.0);

varying vec3 pos;

void vertex() {
	pos = VERTEX;
}

void fragment() {
	float tube = pow(0.5 + 0.5 * cos(dot(pos, across) * TAU / 0.28), 2.0);
	vec3 f = clamp((pos - low) / max(size, vec3(0.001)), 0.0, 1.0);
	vec3 e = mix(min(f, 1.0 - f) * size, vec3(1.0), step(size, vec3(0.25)));
	float rim = smoothstep(0.0, 0.35, min(min(e.x, e.y), e.z));
	float n = texture(noise3, pos * 0.17).r - 0.5;
	float k = mix(780.0, 1265.0, heat) + (tube - 0.5) * 170.0 + n * 420.0 - (1.0 - rim) * 220.0;
	ALBEDO = heat_ramp(k) * smoothstep(0.0, 0.15, heat) * 0.85;
}
