// The jackets that mentors earn. Seams, zip, pockets and badges are drawn from where a point lies on the garment,
// so they stay sharp up close and need no pictures of their own. art/gear/jacket.py says what UV, UV2 and COLOR hold.
shader_type spatial;

uniform int part = 0; // 0 body, 1 sleeve, 2 knitted band
uniform sampler2D weave : repeat_enable, filter_linear_mipmap_anisotropic;
uniform float weave_scale = 16.0; // repeats per metre
uniform float tone = 0.2;
uniform float bump = 0.6;
uniform vec3 cloth : source_color = vec3(0.3);
uniform vec3 trim : source_color = vec3(0.7); // piping, stripes on the bands and the thread
uniform float roughness = 0.7;
uniform float sheen = 0.0;
uniform sampler2D badge : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec4 badge_at = vec4(0.0, 0.3, 0.14, 0.14); // middle and half size on the back, metres
uniform sampler2D name_tag : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec4 tag_at = vec4(-0.085, 0.31, 0.034, 0.034); // the same on the chest

float to_line(vec2 p, vec2 a, vec2 b) {
	vec2 d = b - a;
	return length(p - a - d * clamp(dot(p - a, d) / dot(d, d), 0.0, 1.0));
}

float ridge(float d, float w) {
	return 1.0 - smoothstep(0.0, w, abs(d));
}

// Metres above the cloth.
float height(vec2 p, float front) {
	float h = 0.0;
	if (part == 2) {
		return 0.0011 * sin(p.x * 1450.0);
	}
	if (part == 1) {
		h -= 0.0016 * ridge(abs(p.x) - 0.204, 0.004); // the seam under the arm
		return h;
	}
	float x = abs(p.x);
	if (front > 0.5) {
		h += 0.0022 * (1.0 - smoothstep(0.019, 0.022, x)); // the placket
		h -= 0.0030 * (1.0 - smoothstep(0.0065, 0.008, x)); // where the zip lies
		h += 0.0014 * (1.0 - smoothstep(0.0026, 0.0036, x)) * step(0.5, fract(p.y * 260.0 + step(0.0, p.x) * 0.5));
		float welt = to_line(vec2(x, p.y), vec2(0.128, 0.052), vec2(0.088, 0.165));
		h += 0.0020 * (1.0 - smoothstep(0.0065, 0.0085, welt)) - 0.0024 * ridge(welt, 0.0013);
	}
	h -= 0.0014 * ridge(p.y - 0.385 - 0.12 * x * step(0.5, front), 0.003); // the yoke
	h -= 0.0012 * ridge(x - 0.262, 0.003); // down the side
	return h;
}

void vertex() {
	// Drawn as if a little nearer than it is, so that a fold of the suit beneath never shows through a crease,
	// however the wearer bends. Where it is on the screen stays the same.
	vec4 at = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	vec4 real = PROJECTION_MATRIX * at;
	vec4 near = PROJECTION_MATRIX * vec4(at.xyz * (1.0 - min(0.010 / max(length(at.xyz), 0.02), 0.5)), 1.0);
	POSITION = vec4(real.xy, near.z / near.w * real.w, real.w);
}

void fragment() {
	vec2 p = UV;
	float front = COLOR.g;
	vec4 w = texture(weave, p * weave_scale);
	float light = (w.b - 0.5) * 2.0;
	vec3 colour = cloth * (1.0 + light * tone);
	float rough = roughness + (w.a - 0.5) * 0.3;
	float metal = 0.0;
	float x = abs(p.x);
	float px = max(length(fwidth(p)), 0.00001);

	if (part == 0) {
		if (front > 0.5) {
			float tape = 1.0 - smoothstep(0.0065, 0.0065 + px, x);
			colour = mix(colour, cloth * 0.35, tape);
			float teeth = 1.0 - smoothstep(0.0032, 0.0032 + px, x);
			colour = mix(colour, vec3(0.62, 0.56, 0.44), teeth);
			metal = teeth;
			rough = mix(rough, 0.35, teeth);
			// Stitching beside the placket and round the pockets.
			float welt = to_line(vec2(x, p.y), vec2(0.128, 0.052), vec2(0.088, 0.165));
			float thread = max(ridge(x - 0.0175, 0.0007 + px * 0.5), ridge(welt - 0.0052, 0.0007 + px * 0.5)) * step(0.35, fract(p.y * 330.0));
			colour = mix(colour, trim, thread * 0.75);
			colour *= 1.0 - 0.6 * ridge(welt, 0.0014 + px * 0.5);
			vec2 t = (UV2 - tag_at.xy) / tag_at.zw * vec2(-0.5, -0.5) + 0.5;
			vec4 c = texture(name_tag, t);
			float on = c.a * step(max(abs(t.x - 0.5), abs(t.y - 0.5)), 0.5);
			colour = mix(colour, c.rgb, on);
			rough = mix(rough, 0.85, on);
		} else {
			vec2 t = (UV2 - badge_at.xy) / badge_at.zw * vec2(0.5, -0.5) + 0.5;
			vec4 c = texture(badge, t);
			float on = c.a * step(max(abs(t.x - 0.5), abs(t.y - 0.5)), 0.5);
			colour = mix(colour, c.rgb, on);
			rough = mix(rough, 0.85, on);
		}
		float yoke = p.y - 0.385 - 0.12 * x * step(0.5, front);
		float sew = max(ridge(yoke + 0.0045, 0.0007 + px * 0.5), ridge(yoke - 0.0045, 0.0007 + px * 0.5)) * step(0.35, fract(p.x * 330.0));
		colour = mix(colour, trim, sew * 0.5);
	} else if (part == 2) {
		// Two thin stripes round every band.
		float s = min(abs(p.y - 0.017), abs(p.y - 0.030));
		colour = mix(colour, trim * (1.0 + light * tone), 1.0 - smoothstep(0.0032, 0.0032 + px, s));
		colour *= 0.78 + 0.22 * mix(sin(p.x * 1450.0), 0.4, smoothstep(0.0008, 0.0025, px));
	}

	// The slope of all that, as a turn of the normal. Fades out before it is finer than the screen.
	vec3 dpx = dFdx(VERTEX);
	vec3 dpy = dFdy(VERTEX);
	vec2 dux = dFdx(p);
	vec2 duy = dFdy(p);
	float det = dux.x * duy.y - dux.y * duy.x;
	if (abs(det) > 1e-14) {
		vec3 along_u = (dpx * duy.y - dpy * dux.y) / det;
		vec3 along_v = (dpy * dux.x - dpx * duy.x) / det;
		float e = max(0.0004, px * 0.5);
		float here = height(p, front);
		vec2 g = vec2(height(p + vec2(e, 0.0), front) - here, height(p + vec2(0.0, e), front) - here) / e;
		g *= 1.0 - smoothstep(0.0012, 0.004, px);
		g += (w.rg - 0.5) * bump;
		NORMAL = normalize(NORMAL - normalize(along_u) * g.x - normalize(along_v) * g.y);
	}
	ALBEDO = colour * mix(0.6, 1.0, COLOR.r);
	METALLIC = metal;
	ROUGHNESS = clamp(rough, 0.05, 1.0);
	AO = COLOR.r;
	AO_LIGHT_AFFECT = 0.3;
	RIM = sheen;
	RIM_TINT = 0.6;
}
