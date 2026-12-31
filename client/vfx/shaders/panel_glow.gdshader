// Overlay for heat panels at work: fins and tubes that glow a dull red to orange.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled;
#include "common.gdshaderinc"

uniform sampler3D noise3 : repeat_enable, filter_linear;
uniform float heat : hint_range(0.0, 1.0) = 0.0;
uniform vec3 across = vec3(0.0, 0.0, 1.0); // axis the tubes are spaced along
uniform vec3 low = vec3(0.0);
uniform vec3 size = vec3(1.0);
uniform vec3 inner = vec3(0.0);            // out of the side that glows, or 0 for all sides
uniform vec2 deep = vec2(0.0);             // where the panel begins and ends along it

varying vec3 pos;
varying vec3 out_of;

void vertex() {
	pos = VERTEX;
	out_of = NORMAL;
}

void fragment() {
	vec3 f = clamp((pos - low) / max(size, vec3(0.001)), 0.0, 1.0);
	vec3 e = mix(min(f, 1.0 - f) * size, vec3(1.0), step(size, vec3(0.25)));
	float rim = smoothstep(0.0, 0.18, min(min(e.x, e.y), e.z));
	float n = texture(noise3, pos * 0.17).r - 0.5;
	float glows = 1.0;
	float fin = 0.0;
	if (dot(inner, inner) > 0.5) {
		float face = dot(normalize(out_of), inner);
		// Fins stand out of the panel. Their sides glow with them, but the panel's own edges do not.
		float thick = deep.y - deep.x;
		float up = clamp((dot(pos, inner) - deep.x) / max(thick, 0.001), 0.0, 1.0);
		float finned = smoothstep(0.05, 0.08, thick) * (1.0 - smoothstep(0.3, 0.6, thick));
		fin = finned * smoothstep(0.55, 0.85, up);
		glows = max(smoothstep(0.25, 0.6, face), fin * rim * step(-0.5, face));
		fin = mix(0.35 * cos(dot(pos, across) * TAU / 0.28), fin * 2.0 - 1.0, finned);
	}
	float k = mix(780.0, 1290.0, heat) + fin * 110.0 + n * 160.0 - (1.0 - rim) * 260.0;
	ALBEDO = heat_ramp(k) * smoothstep(0.0, 0.15, heat) * glows;
}
