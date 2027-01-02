// A tongue of fire that stands up from the deck and turns to the camera about its own height: a blue-white root, a
// yellow body torn by rising air, and red tips that break off. Painted over what is behind it, so it shows in a lit room.
shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

// Less than 1 with "Soften bright flashes": the tongues move slowly, so that none of them flickers.
uniform float pace = 1.0;

varying flat float seed;
varying flat float strong;

float hash(vec2 p) {
	p = fract(p * vec2(0.1031, 0.1030));
	p += dot(p, p.yx + 33.33);
	return fract((p.x + p.y) * p.x);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = smoothstep(0.0, 1.0, fract(p));
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	seed = COLOR.r * 50.0;
	strong = COLOR.g;
	vec3 c = (MODELVIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 up = (MODELVIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz; // its length is the height
	vec3 side = normalize(cross(up, c)) * length(MODEL_MATRIX[0].xyz);
	VERTEX = c + side * VERTEX.x * 0.5 + up * (VERTEX.y * 0.5 + 0.5);
}

void fragment() {
	vec2 q = vec2(UV.x * 2.0 - 1.0, 1.0 - UV.y); // up from the deck
	float t = TIME * 1.5 * pace + seed;
	// Rising air bends it, more the higher it gets.
	float sway = (noise(vec2(seed, q.y * 1.6 - t * 1.3)) - 0.5) * 1.1 * q.y;
	float curl = (noise(vec2(q.x * 2.0 + seed, q.y * 3.2 - t * 2.2)) - 0.5) * 0.55 * smoothstep(0.05, 0.6, q.y);
	vec2 p = vec2(q.x + sway + curl, q.y);
	// Long thin sheets, torn finer toward the tips.
	float n = noise(vec2(p.x * 3.4 + seed, p.y * 1.9 - t * 2.0)) * 0.5 + noise(vec2(p.x * 8.0 - seed, p.y * 3.6 - t * 3.4)) * 0.32
			+ noise(vec2(p.x * 17.0 + seed, p.y * 7.0 - t * 5.0)) * 0.18;
	// Fat just over the deck, drawn in above.
	float wide = mix(0.5, 0.72, smoothstep(0.0, 0.2, q.y)) * pow(1.0 - q.y, 0.9) + 0.02;
	float body = 1.0 - abs(p.x) / wide;
	float torn = body * 0.95 + (n - 0.5) * (1.3 + 2.4 * q.y) - q.y * 0.22;
	float a = smoothstep(0.0, 0.75, torn) * smoothstep(1.0, 0.8, q.y) * smoothstep(0.0, 0.12, q.y) * smoothstep(1.0, 0.8, abs(q.x));
	float heat = clamp(torn * 1.15 - q.y * 0.35, 0.0, 1.0);
	vec3 fire = mix(vec3(0.9, 0.09, 0.006), vec3(2.2, 0.55, 0.05), smoothstep(0.0, 0.5, heat));
	fire = mix(fire, vec3(3.4, 1.9, 0.6), smoothstep(0.45, 1.0, heat));
	// Where the gas comes off the deck it burns thin and blue.
	float root = smoothstep(0.16, 0.0, q.y);
	fire = mix(fire, vec3(0.2, 0.35, 0.9), root * 0.5);
	a *= strong;
	ALBEDO = fire * a;
	ALPHA = a * 0.5; // some of what is behind shines through
}
