// Everyday clothes. Weave, seams, pockets, hems and ribs are drawn from where a point lies on the garment, so they
// stay sharp up close and every colour shares one model. art/character/wear.py says what UV, UV2 and COLOR hold.
shader_type spatial;
render_mode cull_disabled;

uniform int part = 0; // 0 body, 1 sleeve, 2 leg, 3 knitted band, 4 collar, 5 skirt
uniform int cut = 0; // 0 tee, 1 shirt with buttons, 2 jumper, 3 bomber, 4 trousers, 5 cargo trousers, 6 quilted, 7 coat, 8 knitted, 9 plain, 10 webbing, 11 cap, 12 its peak
uniform sampler2D weave : repeat_enable, filter_linear_mipmap_anisotropic; // slope, slope, shade, roughness
uniform float weave_scale = 16.0; // repeats per metre
uniform float tone = 0.2;
uniform float bump = 0.6;
uniform vec3 cloth : source_color = vec3(0.3);
uniform vec3 thread : source_color = vec3(0.4);
uniform float rough = 0.85;
uniform float sheen = 0.0;
uniform float metal = 0.0;
uniform float under = 0.0; // 1 under something without sleeves, 2 under something with them: what it hides is left out
uniform float lift = 0.0; // metres it is drawn nearer than it is, so that what is beneath never shows through a fold

varying float hid;

float ridge(float d, float w) {
	return 1.0 - smoothstep(0.0, w, abs(d));
}

float box(vec2 p, vec2 at, vec2 half_size, float r) {
	vec2 d = abs(p - at) - half_size + r;
	return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - r; // below 0 inside
}

float step_up(float d) {
	return 1.0 - smoothstep(-0.0009, 0.0009, d);
}

// Ribs of knitting, gone before they are finer than the picture.
float ribs(float x, float pitch, float high, float px) {
	return high * sin(x * 6.2832 / pitch) * (1.0 - smoothstep(pitch * 0.12, pitch * 0.35, px));
}

const float BUTTONS = 0.085;

// How far inside a button: below 0 on one. They go down the front every BUTTONS metres.
float button(vec2 p) {
	float y = mod(p.y - 0.02, BUTTONS) - BUTTONS * 0.5;
	y += 1.0 - step(-0.235, p.y); // none below where a coat opens
	return length(vec2(p.x, y)) - (cut == 7 ? 0.0105 : 0.0058);
}

bool closes(float front) {
	return front > 0.5 && (cut == 1 || cut == 3 || cut == 6 || cut == 7) && (part == 0 || part == 5);
}

// Metres above the cloth.
float height(vec2 p, vec2 edge, float front, float px) {
	float x = abs(p.x);
	if (part == 3 || cut == 8) {
		return ribs(p.x, 0.0046, 0.0009, px);
	}
	if (cut == 10) {
		return ribs(p.y + p.x, 0.0030, 0.0003, px);
	}
	if (cut == 12) {
		return 0.0008 * step_up(mod(edge.x, 0.011) - 0.005) * (1.0 - step_up(edge.x - 0.009));
	}
	if (cut == 9 || part == 4) {
		return 0.0;
	}
	if (cut == 11) {
		return -0.0016 * ridge(abs(fract(p.x / 0.58 * 6.0) - 0.5) * 0.097, 0.0018);
	}
	float h = 0.0;
	if (cut == 2) {
		float band = step_up(edge.x - 0.055);
		return mix(ribs(p.x, 0.0080, 0.0006, px) + 0.0012 * (1.0 - band), ribs(p.x, 0.0046, 0.0011, px), band);
	}
	h += 0.0010 * step_up(edge.x - 0.018); // a hem is double
	if (part == 1) {
		h -= 0.0012 * ridge(x - 0.204, 0.003);
	}
	if (part == 0 && cut != 0) {
		h -= 0.0012 * ridge(x - 0.262, 0.003); // down the side
		h -= 0.0012 * ridge(p.y - 0.345 - 0.12 * x * step(0.5, front), 0.003); // the yoke
	}
	if (closes(front)) {
		h += 0.0016 * step_up(x - (cut == 7 ? 0.030 : 0.015)); // the placket
		if (cut == 1 || cut == 7) {
			h += 0.0022 * step_up(button(p)) - 0.0012 * step_up(button(p) + 0.0026);
		} else {
			h -= 0.0030 * step_up(x - 0.0065);
			h += 0.0016 * step_up(x - 0.0030) * mix(step(0.5, fract(p.y * 260.0 + step(0.0, p.x) * 0.5)), 0.5, smoothstep(0.0005, 0.0015, px));
		}
	}
	if (part == 0 && front > 0.5) {
		if (cut == 1) {
			h += 0.0015 * step_up(box(vec2(x, p.y), vec2(0.085, 0.265), vec2(0.046, 0.052), 0.006));
			h += 0.0015 * step_up(box(vec2(x, p.y), vec2(0.085, 0.307), vec2(0.049, 0.018), 0.004));
		} else if (cut == 3 || cut == 6) {
			float a = box((vec2(x, p.y) - vec2(0.108, 0.035)) * mat2(vec2(0.94, 0.34), vec2(-0.34, 0.94)), vec2(0.0), vec2(0.008, 0.060), 0.003);
			h += 0.0020 * step_up(a) - 0.0022 * ridge(a + 0.008, 0.0012);
		}
	}
	if (part == 5 && front > 0.5 && cut == 7) {
		h += 0.0020 * step_up(box(vec2(x, p.y), vec2(0.150, -0.150), vec2(0.072, 0.024), 0.005));
	}
	if (part == 2) {
		// Seams down the outside and the inside, and a waistband.
		h -= 0.0012 * ridge(p.x, 0.0022) + 0.0012 * ridge(x - 0.298, 0.0022);
		h += 0.0012 * step_up(edge.y - 0.038);
		float pocket = (p.x - 0.045 - (0.13 - p.y) * 0.25);
		h -= 0.0016 * ridge(pocket, 0.0020) * step(0.005, p.y) * step(p.y, 0.14);
		if (cut == 5) {
			h += 0.0022 * step_up(box(p, vec2(0.0, 0.300), vec2(0.072, 0.090), 0.008));
			h += 0.0020 * step_up(box(p, vec2(0.0, 0.236), vec2(0.077, 0.030), 0.006));
			h += 0.0014 * step_up(box(vec2(abs(x), p.y), vec2(0.149, 0.415), vec2(0.064, 0.105), 0.012)) * step(0.0, p.x);
		}
	}
	return h;
}

void vertex() {
	hid = under > 1.5 ? COLOR.a : under > 0.5 ? COLOR.b : 0.0;
	vec4 at = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	vec4 real = PROJECTION_MATRIX * at;
	vec4 near = PROJECTION_MATRIX * vec4(at.xyz * (1.0 - min(lift / max(length(at.xyz), 0.02), 0.5)), 1.0);
	POSITION = vec4(real.xy, near.z / near.w * real.w, real.w);
}

// Dashes of thread along a line: `d` metres from it, `along` metres on.
float stitch(float d, float along, float px) {
	float seen = clamp(0.0012 / px, 0.0, 1.0);
	return ridge(d, 0.0008 + px) * mix(0.6, step(0.3, fract(along * 300.0)), seen) * min(0.0008 / px + 0.15, 1.0);
}

void fragment() {
	// A shirt ends just inside the trousers, and trousers under a long coat begin at the hip, or they come through where the body folds.
	bool inside = part == 0 && cut < 2 && UV.y < 0.013 || part == 2 && under > 1.5 && UV.y < 0.15;
	if (hid > 0.98 || inside) {
		discard;
	}
	vec2 p = UV;
	vec2 edge = UV2;
	float front = COLOR.g;
	float px = max(length(fwidth(p)) * 0.7, 0.00001);
	vec4 w = texture(weave, p * weave_scale);
	float h = height(p, edge, front, px);
	float x = abs(p.x);

	float sewn = cut < 8 && part != 3 ? stitch(edge.x - 0.016, p.x + p.y, px) : 0.0;
	float dark = 0.0;
	float shiny = metal;
	if (cut == 0 && part == 0) {
		sewn = max(sewn, stitch(edge.y - 0.004, p.x, px));
	}
	if (cut == 12) {
		sewn = stitch(mod(edge.x, 0.011) - 0.003, p.x, px);
	}
	if (cut == 2) {
		sewn = 0.0;
	}
	if (closes(front)) {
		float wide = cut == 7 ? 0.030 : 0.015;
		sewn = max(sewn, stitch(x - wide + 0.003, p.y, px));
		if (cut == 1 || cut == 7) {
			float b = button(p);
			dark = step_up(b) * 0.75;
			sewn *= 1.0 - step_up(b);
		} else {
			dark = step_up(x - 0.0065);
			shiny = step_up(x - 0.0030);
		}
	}
	if (part == 0 && front > 0.5 && cut == 1) {
		sewn = max(sewn, stitch(box(vec2(x, p.y), vec2(0.085, 0.265), vec2(0.046, 0.052), 0.006) + 0.003, p.x + p.y, px) * step(p.y, 0.289));
		sewn = max(sewn, stitch(box(vec2(x, p.y), vec2(0.085, 0.307), vec2(0.049, 0.018), 0.004) + 0.003, p.x + p.y, px));
		float b = length(vec2(x - 0.085, p.y - 0.296)) - 0.0050;
		dark = max(dark, step_up(b) * 0.75);
	}
	if (part == 5 && front > 0.5 && cut == 7) {
		sewn = max(sewn, stitch(box(vec2(x, p.y), vec2(0.150, -0.150), vec2(0.072, 0.024), 0.005) + 0.004, p.x + p.y, px));
	}
	if (part == 2) {
		sewn = max(sewn, max(stitch(edge.y - 0.036, p.x, px), stitch(edge.y - 0.003, p.x, px)));
		sewn = max(sewn, stitch(x - 0.0055, p.y, px) * step(0.0, p.x));
		if (cut == 5) {
			sewn = max(sewn, stitch(box(p, vec2(0.0, 0.300), vec2(0.072, 0.090), 0.008) + 0.004, p.x + p.y, px) * step(0.266, p.y));
			sewn = max(sewn, stitch(box(p, vec2(0.0, 0.236), vec2(0.077, 0.030), 0.006) + 0.004, p.x + p.y, px));
		}
	}
	vec3 colour = cloth * (1.0 + (w.b - 0.5) * 2.0 * tone);
	colour = mix(colour, thread, sewn * 0.55);
	colour = mix(colour, cloth * 0.30 + 0.01, dark);
	colour = mix(colour, vec3(0.55, 0.52, 0.46), shiny * (1.0 - metal));
	// Cloth fades where it is rubbed, at the edges of hems and seams, and is darker beneath them.
	vec2 slope = vec2(dFdx(h), dFdy(h)) / px;
	colour *= 1.0 - 0.35 * clamp(length(slope) * 0.6, 0.0, 1.0);
	colour *= FRONT_FACING ? 1.0 : 0.45;

	vec3 n = normalize(FRONT_FACING ? NORMAL : -NORMAL);
	vec3 dx = dFdx(VERTEX);
	vec3 dy = dFdy(VERTEX);
	vec3 r1 = cross(dy, n);
	vec3 r2 = cross(n, dx);
	float det = dot(dx, r1);
	float fine = h;
	vec3 g = sign(det) * (dFdx(fine) * r1 + dFdy(fine) * r2);
	n = normalize(abs(det) * n - g);
	// The weave's own relief, along the way that UV runs.
	vec2 du = vec2(dFdx(p.x), dFdy(p.x));
	vec2 dv = vec2(dFdx(p.y), dFdy(p.y));
	vec3 tu = (r1 * du.x + r2 * du.y) / max(abs(det), 1e-12) * sign(det);
	vec3 tv = (r1 * dv.x + r2 * dv.y) / max(abs(det), 1e-12) * sign(det);
	vec2 tilt = (w.rg - 0.5) * 2.0 * bump;
	n = normalize(n + normalize(tu + 1e-6) * tilt.x + normalize(tv + 1e-6) * tilt.y);

	ALBEDO = colour;
	NORMAL = n;
	ROUGHNESS = clamp(rough + (w.a - 0.5) * 0.25, 0.05, 1.0);
	ROUGHNESS = mix(ROUGHNESS, 0.36, max(shiny, dark * 0.7) * (1.0 - metal));
	METALLIC = shiny;
	SPECULAR = mix(0.25, 0.5, shiny);
	AO = mix(0.5, 1.0, COLOR.r);
	AO_LIGHT_AFFECT = 0.4;
	RIM = sheen;
	RIM_TINT = 0.6;
}
