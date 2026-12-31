shader_type spatial;
// One skin for every animal: the painted pictures, fine relief that holds up at half a metre, light through
// thin parts, and eyes drawn from numbers so they stay sharp at any distance.
//
// The model carries, for each point: CUSTOM0.xyz where it was at rest (in an eye: which way it lies from the
// eye's middle, +Z looking out), CUSTOM0.w what it is (0 skin, 1 eye, 2 dark bead, 3 blind bud), CUSTOM1.x how strong the
// fine relief is, CUSTOM1.y how thin it is, CUSTOM1.z how much it is leg, UV2 which way it faced at rest.

uniform sampler2D paint : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D relief : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D rough_shade : hint_default_white, filter_linear_mipmap;
uniform sampler2D glow : source_color, hint_default_black, filter_linear_mipmap;
uniform sampler2D grain : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
/// Metres one grain picture covers.
uniform float grain_size = 0.2;
uniform float grain_depth = 1.0;
/// How much the grain darkens its hollows.
uniform float grain_shade = 0.5;
/// Hair runs down the legs instead of back along them.
uniform bool combed = false;
uniform vec3 through : source_color = vec3(0.0);
uniform vec3 iris : source_color = vec3(0.5, 0.25, 0.05);
uniform vec3 iris_rim : source_color = vec3(0.1, 0.04, 0.01);
uniform vec3 white : source_color = vec3(0.3, 0.25, 0.2);
/// How far the iris reaches, as a share of the eyeball's width.
uniform float iris_size = 0.75;
/// Half width and height of the pupil, as a share of the iris.
uniform vec2 pupil = vec2(0.35, 0.35);
uniform vec3 lid : source_color = vec3(0.2, 0.15, 0.1);
/// 0 open, 1 shut.
instance uniform float shut = 0.0;
/// Where the eyes point, sideways and up, as a share of the eyeball.
instance uniform vec2 gaze = vec2(0.0);

varying vec3 rest;
varying vec3 facing;
varying vec3 kind;
varying flat float part;

void vertex() {
	rest = CUSTOM0.xyz;
	part = CUSTOM0.w;
	kind = CUSTOM1.xyz;
	facing = vec3(UV2, 1.0 - UV2.x - UV2.y);
}

float speck(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

float cloud(vec2 p) {
	vec2 i = floor(p), f = p - i;
	f *= f * (3.0 - 2.0 * f);
	return mix(mix(speck(i), speck(i + vec2(1, 0)), f.x), mix(speck(i + vec2(0, 1)), speck(i + vec2(1, 1)), f.x), f.y);
}

// Slope (over rest space) and height of the grain, laid on from three sides.
vec4 grain_at(vec3 p, vec3 w, float leg) {
	vec3 x = texture(grain, p.yz).rgb, y = texture(grain, p.xz).rgb, z = texture(grain, p.xy).rgb;
	vec3 xs = vec3(0.0, x.rg - 0.5);
	if (combed) {
		vec3 down = texture(grain, p.zy).rgb;
		xs = mix(xs, vec3(0.0, down.gr - 0.5), leg);
		x.b = mix(x.b, down.b, leg);
	}
	vec3 s = w.x * xs + w.y * vec3(y.r - 0.5, 0.0, y.g - 0.5) + w.z * vec3(z.rg - 0.5, 0.0);
	return vec4(s * 2.0, dot(w, vec3(x.b, y.b, z.b)));
}

void fragment() {
	if (part > 0.5) {
		vec3 d = normalize(rest);
		vec2 at = d.xy - gaze * (d.z > 0.0 ? 1.0 : 0.0);
		// The iris lies behind the clear front, so it shifts a little as you walk past.
		float r = d.z > 0.0 ? length(at) / iris_size : 2.0;
		float edge = fwidth(r) * 0.7 + 0.01;
		float a = atan(at.y, at.x);
		float rays = cloud(vec2(a * 14.0, r * 2.5)) * 0.6 + cloud(vec2(a * 37.0 + 5.0, r * 4.0)) * 0.4;
		float ring = cloud(vec2(a * 5.0 + 9.0, r * 9.0));
		vec3 c = iris * (0.45 + 0.9 * rays) * (0.75 + 0.5 * ring);
		c = mix(c * 1.5, c, smoothstep(0.35, 0.75, r));
		c = mix(c, iris_rim, smoothstep(0.72, 0.98, r));
		float hole = length(at / iris_size / pupil);
		c *= smoothstep(1.0 - fwidth(hole) - 0.04, 1.06, hole);
		float veins = smoothstep(0.55, 0.9, cloud(vec2(a * 9.0, r * 3.0)) * cloud(vec2(a * 23.0, r * 7.0)) * 1.9);
		vec3 ball = mix(white, white * vec3(0.7, 0.35, 0.3), veins * 0.6) * mix(1.0, 0.45, smoothstep(1.2, 1.9, r));
		c = mix(c, ball, smoothstep(1.0 - edge, 1.0 + edge, r));
		if (part > 2.5) {
			c = iris * mix(0.9, 0.55, smoothstep(0.2, 0.9, length(d.xy)));
		} else if (part > 1.5) {
			c = mix(iris_rim * 0.25, iris * 0.30, smoothstep(0.35, 0.8, length(d.xy)) * (0.5 + 0.5 * rays));
		}
		// The lids close from above and below and meet under the middle.
		float line = -0.25 - 0.25 * d.x * d.x;
		float cover = max(smoothstep(-0.02, 0.02, d.y - mix(1.1, line, shut)), smoothstep(-0.02, 0.02, mix(-1.1, line, shut) - d.y));
		cover *= step(0.02, shut) * step(part, 2.5);
		float crease = 0.8 + 0.2 * sin(d.y * 34.0 + 3.0 * d.x * d.x);
		ALBEDO = mix(c, lid * crease, cover);
		ROUGHNESS = mix(0.04, 0.6, cover);
		SPECULAR = mix(0.7, 0.4, cover);
	} else {
		vec3 orm = texture(rough_shade, UV).rgb;
		vec3 n = texture(relief, UV).rgb * 2.0 - 1.0;
		n.z = sqrt(max(0.0, 1.0 - dot(n.xy, n.xy)));
		vec3 N = normalize(TANGENT * n.x + BINORMAL * n.y + NORMAL * n.z);
		vec3 p = rest / grain_size;
		vec4 g = grain_at(p, facing, kind.z) * vec4(vec3(1.0), 0.6) + grain_at(p * 0.23 + 0.37, facing, kind.z) * vec4(vec3(0.6), 0.4);
		// Turn the slope over the resting body into a tilt of the surface as it lies now.
		vec3 vx = dFdx(VERTEX), vy = dFdy(VERTEX);
		vec3 rx = cross(vy, N), ry = cross(N, vx);
		float det = dot(vx, rx);
		vec3 s = g.xyz * grain_depth * kind.x;
		vec3 tilt = sign(det) * (dot(s, dFdx(rest)) * rx + dot(s, dFdy(rest)) * ry);
		NORMAL = normalize(abs(det) * N - tilt);
		float h = (g.w - 0.5) * kind.x;
		vec3 c = texture(paint, UV).rgb * (1.0 + 2.0 * grain_shade * h);
		ALBEDO = c;
		ROUGHNESS = clamp(orm.g - 0.35 * h, 0.05, 1.0);
		AO = orm.r;
		AO_LIGHT_AFFECT = 0.25;
		SPECULAR = 0.45;
		EMISSION = texture(glow, UV).rgb;
		BACKLIGHT = through * kind.y;
	}
}
