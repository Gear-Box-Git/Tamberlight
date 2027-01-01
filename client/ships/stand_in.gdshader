shader_type spatial;
// A plain picture of a room for its mirrors while the ship moves: bright above, dark below, and a lamp along the ceiling.
// Only reflection probes see it.
render_mode unshaded, cull_front, shadows_disabled, fog_disabled;

uniform float lit = 1.0;
varying vec3 at;

void vertex() {
	at = VERTEX * 2.0;  // the box is one metre, so -1 to 1
}

void fragment() {
	float up = at.y * 0.5 + 0.5;
	vec3 wall = mix(vec3(0.05, 0.05, 0.055), vec3(0.30, 0.29, 0.27), smoothstep(0.0, 0.75, up));
	float lamp = smoothstep(0.96, 0.99, at.y) * smoothstep(0.24, 0.16, abs(at.x)) * smoothstep(0.85, 0.75, abs(at.z));
	ALBEDO = (wall + lamp * 3.0) * lit;
}
