shader_type spatial;
// A maker's skin with somebody's own colours on it. Where the picture has one of the maker's three colours, it gets
// the colour chosen instead and keeps its shade, so that panels, seams and dirt still show. Everything else, such as heat
// tiles and bare metal, is as the maker left it. Nothing here glows or reflects more than the maker's skin does.
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_tex : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D heat_tex : source_color, hint_default_black, filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(1.0);
uniform vec2 rough_metal = vec2(1.0);
uniform float normal_depth = 0.0;
uniform bool by_corner = false; // the mesh's own colours go over the picture: a Dray's band is one
uniform vec3 glow : source_color = vec3(0.0);
uniform float glow_power = 0.0;

uniform sampler2D grain_col : source_color, hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D grain_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float grain = 0.0;
uniform float grain_size = 1.2;

// As numbers on a screen, 0 to 1, not as light.
uniform vec3 maker[3];
uniform vec3 chosen[3];
uniform float painted[3]; // 1 where a colour was chosen
uniform float wear : hint_range(0.0, 1.0) = 0.0;
uniform sampler2D patches : hint_default_black, filter_linear_mipmap, repeat_enable; // soft noise

varying vec3 at;
varying vec3 facing;

void vertex() {
	at = VERTEX;
	facing = NORMAL;
}

vec3 to_light(vec3 c) {
	return mix(pow((c + 0.055) / 1.055, vec3(2.4)), c / 12.92, lessThan(c, vec3(0.04045)));
}

vec3 screen(vec3 c) {
	return mix(1.055 * pow(max(c, 0.0), vec3(1.0 / 2.4)) - 0.055, c * 12.92, lessThan(c, vec3(0.0031308)));
}

void fragment() {
	vec3 base = texture(albedo_tex, UV).rgb * tint;
	vec3 meant = base;
	if (by_corner) {
		// The tint was worked out as numbers on a screen, so the maker's own colour is found that way.
		meant *= to_light(COLOR.rgb);
		base *= COLOR.rgb;
	}
	vec4 orm = texture(orm_tex, UV);
	float rough = orm.g * rough_metal.x;
	float metal = orm.b * rough_metal.y;
	vec3 seen = screen(meant);
	vec3 out_col = vec3(0.0);
	float left = 1.0;
	float skin = 0.0;
	for (int i = 0; i < 3; i++) {
		float shade = clamp(dot(seen, vec3(0.3, 0.6, 0.1)) / dot(maker[i], vec3(0.3, 0.6, 0.1)), 0.78, 1.12);
		float off = distance(seen, maker[i] * shade);
		float is = (1.0 - smoothstep(0.045, 0.085, off)) * left;
		out_col += is * mix(base, to_light(clamp(chosen[i] * shade, 0.0, 1.0)), painted[i]);
		left -= is;
		skin += is;
	}
	base = out_col + base * left;

	vec3 w = pow(abs(normalize(facing)), vec3(4.0));
	w /= w.x + w.y + w.z;
	if (wear > 0.0) {
		// Dirt runs down the sides and lies in patches. Chips show the primer, and go first where hands and wind go.
		float runs = texture(patches, at.zy * vec2(0.9, 0.07)).r * w.x + texture(patches, at.xy * vec2(0.9, 0.07)).r * w.z + texture(patches, at.xz * 0.16).r * w.y;
		float spots = texture(patches, at.zy * 2.1).r * w.x + texture(patches, at.xy * 2.1).r * w.z + texture(patches, at.xz * 2.1).r * w.y;
		float broad = texture(patches, at.zy * 0.11).r * w.x + texture(patches, at.xy * 0.11).r * w.z + texture(patches, at.xz * 0.11).r * w.y;
		float dirt = smoothstep(0.75 - wear * 0.45, 1.05, runs * 0.6 + broad * 0.6) * wear;
		base = mix(base, base * vec3(0.52, 0.46, 0.38), dirt * 0.8);
		float chip = smoothstep(0.0, 0.03, spots * 0.75 + broad * 0.5 - (1.0 - wear * 0.16)) * skin * step(0.02, wear);
		base = mix(base, vec3(0.19, 0.18, 0.165), chip);
		rough = mix(rough, 0.78, max(dirt * 0.7, chip));
	}
	NORMAL_MAP = mix(vec3(0.5, 0.5, 1.0), texture(normal_tex, UV).rgb, step(0.001, normal_depth));
	NORMAL_MAP_DEPTH = normal_depth;
	if (grain > 0.0) {
		vec3 g = at / grain_size;
		vec3 fine = texture(grain_col, g.zy).rgb * w.x + texture(grain_col, g.xy).rgb * w.z + texture(grain_col, g.xz).rgb * w.y;
		base *= mix(vec3(1.0), fine, grain);
	}
	ALBEDO = base;
	ROUGHNESS = rough;
	METALLIC = metal;
	EMISSION = texture(heat_tex, UV).rgb * glow * glow_power;
}
