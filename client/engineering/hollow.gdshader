// The inside of an empty bay, drawn on the flat piece that fills its opening. Every pixel looks through that piece into a box
// behind it and shows what it meets there: painted walls, two rails for the unit to ride on, and the plate it plugs into.
// The fitting behind stays solid and whole. Everything is worked out in the mouth's own space, so any uniform scale is fine.
shader_type spatial;
render_mode cull_back;

uniform vec2 opening = vec2(0.470, 0.350); // metres, and how deep
uniform float deep = 0.40;
uniform vec3 paint : source_color = vec3(0.30, 0.32, 0.32);
uniform vec3 rail : source_color = vec3(0.55, 0.56, 0.57);
uniform vec3 plate : source_color = vec3(0.10, 0.10, 0.105);
uniform vec3 contact : source_color = vec3(0.72, 0.50, 0.24);
// How much of a unit, in metres, is still behind the opening. It fills the box, so next to nothing is seen past it.
instance uniform float filled = 0.0;

varying vec3 at;
varying vec3 hit;      // where the pixel's line of sight ends, in the mouth's space
varying vec3 half_box; // the two halves of the opening, and the depth
varying vec3 to_local_x;
varying vec3 to_local_y;
varying vec3 to_local_z;

void vertex() {
	at = VERTEX;
	half_box = vec3(opening * 0.5, deep);
	// From view space to the mouth's own, without its scale.
	mat3 turn = mat3(normalize(MODELVIEW_MATRIX[0].xyz), normalize(MODELVIEW_MATRIX[1].xyz), normalize(MODELVIEW_MATRIX[2].xyz));
	to_local_x = turn[0];
	to_local_y = turn[1];
	to_local_z = turn[2];
}

// Where a line enters a box: the distance, or a huge one, and the side it meets.
float box(vec3 from, vec3 way, vec3 lo, vec3 hi, inout vec3 side) {
	vec3 a = (lo - from) / way;
	vec3 b = (hi - from) / way;
	vec3 near = min(a, b);
	vec3 far = max(a, b);
	float n = max(max(near.x, near.y), near.z);
	float f = min(min(far.x, far.y), far.z);
	if (n > f || n < 0.0) {
		return 1e6;
	}
	side = -sign(way) * step(vec3(n - 1e-6), near);
	return n;
}

float rough_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = smoothstep(0.0, 1.0, fract(p));
	vec4 h = fract(sin(vec4(dot(i, vec2(127.1, 311.7)), dot(i + vec2(1, 0), vec2(127.1, 311.7)), dot(i + vec2(0, 1), vec2(127.1, 311.7)), dot(i + vec2(1, 1), vec2(127.1, 311.7)))) * 43758.5);
	return mix(mix(h.x, h.y, f.x), mix(h.z, h.w, f.x), f.y);
}

// 1 inside a shape whose edge is at 0, softened over one pixel.
float inside(float edge, float soft) {
	return smoothstep(soft, -soft, edge);
}

void fragment() {
	vec3 look = normalize(-VIEW);
	vec3 way = vec3(dot(look, to_local_x), dot(look, to_local_y), dot(look, to_local_z));
	way += vec3(equal(way, vec3(0.0))) * 1e-5;
	vec3 from = at;
	// The walls: where the line leaves the box.
	vec3 wall = (vec3(sign(way.xy) * half_box.xy, -half_box.z) - vec3(from.xy, 0.0)) / way;
	from.z = 0.0;
	float far = min(min(wall.x, wall.y), wall.z);
	vec3 side = -sign(way) * step(wall, vec3(far));
	int what = 0;
	// Two rails on the side walls, and the plate at the back with its guide pins.
	for (int s = -1; s <= 1; s += 2) {
		float x = float(s) * half_box.x;
		vec3 met;
		float d = box(from, way, vec3(min(x, x - float(s) * 0.020), -0.128, -half_box.z), vec3(max(x, x - float(s) * 0.020), -0.114, -0.012), met);
		if (d < far) {
			far = d;
			side = met;
			what = 1;
		}
		d = box(from, way, vec3(float(s) * 0.135 - 0.024, -0.034, -half_box.z), vec3(float(s) * 0.135 + 0.024, 0.014, -half_box.z + 0.032), met);
		if (d < far) {
			far = d;
			side = met;
			what = 3;
		}
	}
	vec3 met;
	float d = box(from, way, vec3(-0.185, -0.085, -half_box.z), vec3(0.185, 0.065, -half_box.z + 0.014), met);
	if (d < far) {
		far = d;
		side = met;
		what = 2;
	}
	d = box(from, way, vec3(-0.072, -0.038, -half_box.z), vec3(0.072, 0.020, -half_box.z + 0.030), met);
	if (d < far) {
		far = d;
		side = met;
		what = 4;
	}
	hit = from + way * far;

	// One pixel, in metres, at the far end, and no wider than what is drawn there.
	float soft = clamp(length(fwidth(at)) * (1.0 + far * 1.5) * 0.6, 0.0003, 0.004);
	vec3 flat_on = abs(side);
	vec2 over = flat_on.x > 0.5 ? hit.zy : (flat_on.y > 0.5 ? hit.xz : hit.xy);
	float grain = rough_noise(over * 90.0) * 0.5 + rough_noise(over * 23.0) * 0.5;
	vec3 colour = paint * (0.88 + 0.2 * grain);
	float metal = 0.0;
	float rough = 0.62;
	// Corners between walls gather shade.
	vec3 room = vec3(half_box.xy - abs(hit.xy), hit.z + half_box.z) + flat_on * 1.0;
	float corner = min(min(room.x, room.y), room.z);
	float shade = mix(0.45, 1.0, smoothstep(0.0, 0.06, corner));
	if (what == 0) {
		if (flat_on.z < 0.5) {
			// A folded seam half way down, a row of rivets along it, and a scuffed track where units have been dragged.
			float seam = abs(hit.z + 0.205) - 0.0011;
			colour *= 1.0 - 0.65 * inside(seam, soft);
			float along = flat_on.x > 0.5 ? hit.y : hit.x;
			vec2 rivet = vec2(hit.z + 0.190, mod(along + 0.029, 0.058) - 0.029);
			float dome = length(rivet) - 0.0042;
			colour = mix(colour, rail * 0.75, inside(dome, soft) * 0.8);
			colour *= 1.0 - 0.45 * inside(abs(dome - 0.001) - 0.0006, soft);
			if (flat_on.y > 0.5 && hit.y < 0.0) {
				float drag = smoothstep(0.55, 0.8, rough_noise(vec2(hit.x * 260.0, hit.z * 9.0))) * smoothstep(0.03, 0.0, abs(abs(hit.x) - 0.17) - 0.02);
				colour = mix(colour, rail * 0.7, drag * 0.55);
			}
		}
		// The bare edge everything is pushed past.
		colour = mix(colour, rail, 0.5 * smoothstep(-0.006, -0.001, hit.z) * step(0.35, grain));
	} else if (what == 1) {
		colour = rail * (0.85 + 0.25 * rough_noise(vec2(over.x * 12.0, over.y * 400.0)));
		metal = 0.7;
		rough = 0.38;
		shade = mix(0.6, 1.0, smoothstep(0.0, 0.05, hit.z + half_box.z));
	} else {
		shade = 0.85;
		colour = what == 2 ? paint * 0.72 : plate;
		rough = what == 2 ? 0.55 : 0.45;
		if (flat_on.z > 0.5) {
			if (what == 2) {
				vec2 screw = abs(hit.xy - vec2(0.0, -0.010)) - vec2(0.172, 0.062);
				colour = mix(colour, rail, inside(length(screw) - 0.0055, soft));
				colour *= 1.0 - 0.4 * inside(-(hit.z + half_box.z - 0.013), soft);
			} else if (what == 3) {
				// A socket for each of the round couplings.
				float r = length(vec2(abs(hit.x) - 0.135, hit.y + 0.010));
				colour = mix(colour, rail, inside(abs(r - 0.0195) - 0.0022, soft));
				colour *= 1.0 - 0.9 * inside(r - 0.0165, soft);
				colour = mix(colour, contact, inside(r - 0.0045, soft));
			} else {
				// Two rows of contacts.
				vec2 pin = vec2(mod(hit.x + 0.005, 0.010) - 0.005, abs(hit.y + 0.009) - 0.0085);
				float in_row = step(abs(hit.x), 0.060);
				float slot = max(abs(pin.x) - 0.0026, abs(pin.y) - 0.0058);
				colour *= 1.0 - 0.6 * inside(max(abs(hit.x) - 0.064, abs(hit.y + 0.009) - 0.0185), soft);
				colour = mix(colour, contact, inside(slot, soft) * in_row);
			}
		}
	}
	// Daylight, or what there is of it, thins out towards the back.
	float sky = clamp(1.0 / (1.0 + pow(-hit.z / 0.16, 1.6)), 0.0, 1.0);
	float sky_side = flat_on.z > 0.5 ? 1.0 : 0.8;
	shade *= mix(0.16, 1.0, sky) * sky_side;
	// A unit part of the way in: what lies beside and behind it is as good as black.
	float packed = smoothstep(0.0, 0.03, filled);
	shade *= 1.0 - packed * 0.65;

	ALBEDO = colour * mix(1.0, 0.6, packed);
	METALLIC = metal;
	ROUGHNESS = rough;
	SPECULAR = 0.3 * shade;
	AO = shade;
	AO_LIGHT_AFFECT = 0.0; // light() does it better
	NORMAL = normalize(side.x * to_local_x + side.y * to_local_y + side.z * to_local_z);
}

void light() {
	// A lamp only reaches what it can see through the opening.
	vec3 l = vec3(dot(LIGHT, to_local_x), dot(LIGHT, to_local_y), dot(LIGHT, to_local_z));
	float through = 0.0;
	if (l.z > 0.001) {
		vec2 gate = hit.xy + l.xy * (-hit.z / l.z);
		vec2 in_by = half_box.xy - abs(gate);
		float blur = 0.004 - hit.z * 0.12;
		through = smoothstep(-blur, blur, in_by.x) * smoothstep(-blur, blur, in_by.y);
	}
	float dark = 1.0 - smoothstep(0.0, 0.03, filled) * 0.7;
	float falls = max(dot(NORMAL, LIGHT), 0.0);
	// What the lit walls throw about the box reaches the rest of it.
	float bounce = 0.14 * max(l.z, 0.0) * (1.0 + hit.z / (half_box.z * 1.3));
	DIFFUSE_LIGHT += (falls * through + bounce) * dark * ATTENUATION * LIGHT_COLOR / PI;
	vec3 h = normalize(LIGHT + VIEW);
	float shine = pow(max(dot(NORMAL, h), 0.0), mix(90.0, 12.0, ROUGHNESS)) * mix(0.06, 0.7, METALLIC);
	SPECULAR_LIGHT += shine * falls * through * dark * ATTENUATION * LIGHT_COLOR * SPECULAR_AMOUNT;
}
