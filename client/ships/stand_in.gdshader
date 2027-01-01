shader_type spatial;
// A plain picture of a room for its mirrors while the ship moves: panelled walls with a rail and a skirting, a door at
// each end, a tiled floor and a lamp along the ceiling. Without these a mirror reads as a blank board.
// Only reflection probes see it, and they are coarse: no line here is thinner than a few centimetres.
render_mode unshaded, cull_front, shadows_disabled, fog_disabled;

uniform float lit = 1.0;
varying vec3 at;
varying vec3 size;

void vertex() {
	at = VERTEX * 2.0;  // the box is one metre, so -1 to 1
	size = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz), length(MODEL_MATRIX[2].xyz));
}

// 1 on lines a pitch apart.
float seam(float metres, float pitch, float width) {
	return 1.0 - smoothstep(width * 0.5, width, abs(fract(metres / pitch + 0.5) - 0.5) * pitch);
}

void fragment() {
	vec3 m = at * size * 0.5;                  // metres from the middle
	float high = m.y + size.y * 0.5;           // and above the floor
	vec3 side = abs(at);
	vec3 paint;
	if (side.y > max(side.x, side.z)) {
		float lines = max(seam(m.x, 0.8, 0.05), seam(m.z, 0.8, 0.05));
		if (at.y < 0.0) {
			float pool = 1.0 - smoothstep(0.1, 0.9, side.x);
			paint = vec3(0.10, 0.10, 0.105) * (0.7 + 0.8 * pool) * (1.0 - 0.5 * lines);
		} else {
			float lamp = smoothstep(0.24, 0.16, side.x) * smoothstep(0.85, 0.75, side.z);
			paint = vec3(0.34, 0.33, 0.31) * (1.0 - 0.3 * lines) + lamp * 3.0;
		}
	} else {
		bool end = side.z > side.x;            // the ends of a room have the doors
		float along = end ? m.x : m.z;
		float panel = floor(along / 1.2 + 0.5);
		float tone = 0.88 + 0.24 * fract(sin(panel * 12.9898 + (at.x + at.z > 0.0 ? 3.1 : 0.0)) * 43.5453);
		paint = mix(vec3(0.16, 0.155, 0.15), vec3(0.34, 0.33, 0.305), smoothstep(0.0, 2.2, high)) * tone;
		paint *= 1.0 - 0.5 * seam(along - 0.6, 1.2, 0.05);
		paint *= high < 0.9 ? 0.6 : 1.0;       // darker below the rail
		paint = mix(paint, vec3(0.05), smoothstep(0.06, 0.03, abs(high - 0.9)));
		paint = mix(paint, vec3(0.03), smoothstep(0.16, 0.12, high));
		if (end) {
			float frame = max(abs(m.x) - 0.45, high - 2.0);
			paint = frame < 0.0 ? vec3(0.09, 0.09, 0.095) : mix(vec3(0.42, 0.40, 0.36), paint, smoothstep(0.06, 0.10, frame));
		}
	}
	ALBEDO = paint * lit;
}
