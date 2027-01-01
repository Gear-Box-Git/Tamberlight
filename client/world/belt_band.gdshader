shader_type spatial;
// The whole belt from afar: light added up through the ring behind everything solid.
// Lengths are thousands of km. `band_*` are in the ring's own axes, +Y along its pole and +X at the
// station; the rest is in the scene's.
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;

uniform vec3 color : source_color = vec3(0.40, 0.36, 0.325);
uniform vec3 sun_direction = vec3(0.0, 1.0, 0.0);
uniform vec3 sun_color = vec3(3.0, 2.88, 2.7);
uniform mat3 band_basis = mat3(1.0);
uniform vec3 band_camera = vec3(0.0, 40.0, 0.0);
uniform float radius = 33.0;
uniform float half_width = 2.0;
uniform float half_thickness = 0.15;
uniform float thickness = 1.0; // Share of light stopped per 1,000 km in the middle.
uniform float densest = 0.42; // It never covers more than this, however long the view through it.
uniform float strength = 1.0;
uniform vec3 hider_position[4];
uniform float hider_radius[4];
uniform vec3 ondra_pole = vec3(0.0, 1.0, 0.0);

float hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float noise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = p - i;
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void vertex() {
	// Just in front of nothing at all, so anything solid covers it.
	POSITION = vec4(VERTEX.xy, 1.0e-9, 1.0);
}

float crowd(vec3 p) {
	float depth = 1.0 - length(vec2((length(p.xz) - radius) / half_width, p.y / half_thickness));
	if (depth <= 0.0) {
		return 0.0;
	}
	float round = abs(atan(p.z, p.x));
	float rich = smoothstep(0.0, 1.0, depth) * mix(1.0, 0.4, smoothstep(0.0, 0.61, round));
	return mix(0.08, 1.0, rich) * smoothstep(0.0, 0.08, depth) * (0.2 + 1.0 * noise(p * vec3(1.1, 5.0, 1.1)) + 0.6 * noise(p * vec3(4.3, 9.0, 4.3)));
}

void fragment() {
	vec4 ahead = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, 1.0, 1.0);
	vec3 look = normalize(mat3(INV_VIEW_MATRIX) * (ahead.xyz / ahead.w));
	vec3 d = band_basis * look;
	vec3 o = band_camera;
	// Where the ray is inside the slab that holds the ring.
	float slope = abs(d.y) < 1e-6 ? 1e-6 : d.y;
	float a = (-half_thickness - o.y) / slope;
	float b = (half_thickness - o.y) / slope;
	float from = max(min(a, b), 0.0);
	float to = min(max(a, b), 80.0);
	// And inside the outer rim.
	float dd = max(dot(d.xz, d.xz), 1e-9);
	float along = -dot(o.xz, d.xz) / dd;
	float rim = radius + half_width;
	float half_chord = (rim * rim - dot(o.xz + d.xz * along, o.xz + d.xz * along)) / dd;
	if (half_chord <= 0.0) {
		discard;
	}
	from = max(from, along - sqrt(half_chord));
	to = min(to, along + sqrt(half_chord));
	for (int i = 0; i < 4; i++) {
		float m = dot(hider_position[i], look);
		float off = length(hider_position[i] - look * m);
		if (m > 0.0 && off < hider_radius[i]) {
			to = min(to, m);
		}
	}
	// Ondra's own rings, taken as solid.
	float ring = dot(hider_position[0], ondra_pole) / dot(look, ondra_pole);
	float across = length(look * ring - hider_position[0]);
	if (ring > 0.0 && across > 2.75 && across < 4.6) {
		to = min(to, ring);
	}
	if (to <= from || strength <= 0.0) {
		discard;
	}
	// The empty middle of the ring splits the ray in two; steps are spent only on the ring itself.
	float hole = radius - half_width;
	float inner = (hole * hole - dot(o.xz + d.xz * along, o.xz + d.xz * along)) / dd;
	float gap_from = inner > 0.0 ? clamp(along - sqrt(inner), from, to) : to;
	float gap_to = inner > 0.0 ? clamp(along + sqrt(inner), from, to) : to;
	float total = (gap_from - from) + (to - gap_to);
	const int STEPS = 20;
	float each = total / float(STEPS);
	float wobble = fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))));
	float depth = 0.0;
	for (int i = 0; i < STEPS; i++) {
		float t = from + (float(i) + wobble) * each;
		if (t > gap_from) {
			t += gap_to - gap_from;
		}
		// Rocks nearer than this are drawn one by one.
		depth += crowd(o + d * t) * smoothstep(0.1, 4.0, t);
	}
	depth *= each * thickness;
	// From outside, the ring is thousands of km deep, and would be one flat grey bar with hard edges.
	depth *= mix(1.0, 0.3, smoothstep(0.5, 4.0, from));
	// Glints: a few rocks in every patch of sky are large enough to stand out.
	vec3 cell = look * 900.0;
	float px = length(fwidth(cell));
	float glint = step(0.93, hash(floor(cell))) * (1.0 - smoothstep(0.7, 1.6, px));
	float grain = 1.0 + (hash(floor(cell * 0.5)) - 0.5) * 0.35 + glint * 2.5;
	float facing = acos(clamp(dot(-look, sun_direction), -1.0, 1.0));
	float phase = (sin(facing) + (PI - facing) * cos(facing)) / PI;
	// Fine dust also glows a little when the sun is behind it.
	phase += 0.10 * pow(max(dot(look, sun_direction), 0.0), 8.0);
	ALBEDO = color * sun_color * phase * 0.667 * grain;
	ALPHA = densest * (1.0 - exp(-depth / densest)) * strength;
}
