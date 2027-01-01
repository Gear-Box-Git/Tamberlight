// The skin of a player's own person. Three pictures of real skin, from deep to fair, are mixed to the tone they chose, and
// what they chose besides is laid over it from masks made by art/character/looks.py: stubble, the shadow of hair on the
// scalp, make-up, freckles and scars.

uniform sampler2D skin_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D skin_b : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float skin_mix = 0.0; // 0 is skin_a
uniform vec3 tone = vec3(1.0);
uniform sampler2D normals : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable; // open to the sky, rough

uniform sampler2D hairs : hint_default_black, filter_linear_mipmap_anisotropic, repeat_enable; // stubble, short hairline, tied hairline
uniform sampler2D paint : hint_default_black, filter_linear_mipmap, repeat_enable; // lips, lids, lash line
uniform sampler2D marks : hint_default_black, filter_linear_mipmap_anisotropic, repeat_enable; // blush, freckles, brows
uniform sampler2D scars : hint_default_black, filter_linear_mipmap_anisotropic, repeat_enable; // brow, cheek, lip
uniform vec3 hairs_much = vec3(0.0);
uniform vec3 paint_much = vec3(0.0);
uniform vec3 marks_much = vec3(0.0);
uniform vec3 scars_much = vec3(0.0);
uniform vec3 hair_colour : source_color = vec3(0.2);
uniform vec3 lip_colour : source_color = vec3(0.5, 0.2, 0.2);
uniform vec3 shadow_colour : source_color = vec3(0.3);

void fragment() {
	vec3 skin = mix(texture(skin_a, UV).rgb, texture(skin_b, UV).rgb, skin_mix) * tone;
	float light = dot(skin, vec3(0.3, 0.6, 0.1));
	vec3 o = texture(orm, UV).rgb;
	float rough = o.g;

	vec3 m = texture(marks, UV).rgb * marks_much;
	skin = mix(skin, skin * vec3(0.66, 0.42, 0.32), m.g);
	skin = mix(skin, skin * vec3(1.12, 0.62, 0.62), m.r);
	// A scar is smooth and paler than the skin, and pink at its edge.
	vec3 s = texture(scars, UV).rgb * scars_much;
	float scar = max(s.r, max(s.g, s.b));
	skin = mix(skin, skin * vec3(0.98, 0.58, 0.54), smoothstep(0.04, 0.5, scar));
	skin = mix(skin, mix(skin * 1.5, vec3(light) * vec3(1.9, 1.35, 1.2), 0.45), smoothstep(0.45, 0.85, scar));
	rough = mix(rough, 0.38, scar * 0.7);

	vec3 p = texture(paint, UV).rgb * paint_much;
	skin = mix(skin, shadow_colour * (0.55 + 0.45 * clamp(light * 3.0, 0.0, 1.5)), min(p.g * 1.15, 0.85));
	skin = mix(skin, vec3(0.008), min(p.b * 1.6, 0.92));
	skin = mix(skin, lip_colour * clamp(0.55 + light * 1.5, 0.0, 1.25), p.r * 0.88);
	rough = mix(rough, 0.34, p.r * 0.7);

	vec3 h = texture(hairs, UV).rgb * hairs_much;
	skin = mix(skin, hair_colour * 0.5, h.r);
	skin = mix(skin, hair_colour * 0.42, max(h.g, h.b));
	skin = mix(skin, hair_colour * 0.55, m.b);

	ALBEDO = skin;
	ROUGHNESS = rough;
	AO = o.r;
	AO_LIGHT_AFFECT = 0.35;
	SPECULAR = 0.30;
	NORMAL_MAP = texture(normals, UV).rgb;
#ifdef NEAR
	// It stands up a little.
	if (scar > 0.01) {
		vec2 e = vec2(1.0 / 1024.0, 0.0);
		float right = dot(texture(scars, UV + e.xy).rgb * scars_much, vec3(1.0));
		float below = dot(texture(scars, UV + e.yx).rgb * scars_much, vec3(1.0));
		NORMAL_MAP.xy += vec2(-(right - s.r - s.g - s.b), below - s.r - s.g - s.b) * 0.35;
	}
	SSS_STRENGTH = 0.22;
#endif
}
