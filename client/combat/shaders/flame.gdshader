// A tongue of fire that stands up from the deck and turns to the camera about its own height.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

// Less than 1 with "Soften bright flashes": the tongues move slowly, so that none of them flickers.
uniform float pace = 1.0;

varying float seed;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = smoothstep(0.0, 1.0, fract(p));
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	seed = COLOR.r * 50.0;
	vec3 c = (MODELVIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 up = (MODELVIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz; // its length is the height
	vec3 side = normalize(cross(up, c)) * length(MODEL_MATRIX[0].xyz);
	VERTEX = c + side * VERTEX.x * 0.5 + up * (VERTEX.y * 0.5 + 0.5);
}

void fragment() {
	vec2 q = vec2(UV.x * 2.0 - 1.0, 1.0 - UV.y); // up from the deck
	float t = TIME * 1.7 * pace + seed;
	float n = noise(vec2(q.x * 2.2 + seed, q.y * 2.6 - t * 1.6)) * 0.65 + noise(vec2(q.x * 5.0 - seed, q.y * 5.5 - t * 3.0)) * 0.35;
	float lean = (noise(vec2(seed, t * 0.8)) - 0.5) * q.y * 0.9;
	float wide = mix(0.75, 0.05, pow(q.y, 0.8));
	float body = 1.0 - abs(q.x + lean) / wide;
	float a = smoothstep(0.0, 0.7, body + (n - 0.62) * (0.5 + q.y * 2.2)) * smoothstep(1.0, 0.7, q.y) * smoothstep(0.0, 0.08, q.y);
	float heat = clamp(a * 1.25 - q.y * 0.55, 0.0, 1.0);
	ALBEDO = mix(vec3(1.5, 0.22, 0.02), vec3(2.4, 1.1, 0.25), heat);
	ALPHA = a * 0.85;
}
