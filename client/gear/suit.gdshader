// A maker's own cloth over the shared pressure suit. The folds, seams and shading come from the suit's
// textures; colour, weave and quilting are the maker's.
shader_type spatial;

uniform sampler2D suit_colour : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D suit_normal : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D suit_orm : filter_linear_mipmap_anisotropic;
uniform sampler2D weave : repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 cloth : source_color = vec3(0.5);
uniform vec3 trim : source_color = vec3(0.2);
uniform float weave_scale = 16.0; // repeats across the suit's texture
uniform float bump = 0.5;
uniform float tone = 0.3;
uniform float gloss = 0.0; // taken off the roughness
uniform float quilt = 0.0; // stitched squares, 0 for none
uniform float dirt : hint_range(0.0, 1.0) = 0.05;
uniform vec3 dust : source_color = vec3(0.55, 0.43, 0.32);

void fragment() {
	vec3 c = texture(suit_colour, UV).rgb;
	vec3 orm = texture(suit_orm, UV).rgb;
	vec4 w = texture(weave, UV * weave_scale);
	float light = dot(c, vec3(0.3, 0.5, 0.2));
	float most = max(c.r, max(c.g, c.b));
	float tint = smoothstep(0.45, 0.65, (most - min(c.r, min(c.g, c.b))) / max(most, 0.01));
	float metal = smoothstep(0.3, 0.6, orm.b);
	float fabric = 1.0 - metal;

	vec3 colour = mix(cloth * min(light / 0.25, 1.6), trim * 1.1, tint);
	colour *= 1.0 + (w.b - 0.5) * 2.0 * tone;
	// Diamonds with a stitched valley between them.
	vec2 q = vec2(UV.x + UV.y, UV.x - UV.y) * 26.0;
	vec2 near = fract(q) - 0.5;
	vec2 slope = sign(near) * smoothstep(0.32, 0.5, abs(near)) * quilt;
	float valley = max(smoothstep(0.44, 0.5, abs(near.x)), smoothstep(0.44, 0.5, abs(near.y))) * quilt;
	colour *= 1.0 - 0.35 * min(valley, 1.0);

	float settled = clamp((1.0 - orm.r) * 1.5 + (w.b - 0.5) * 0.6 + 0.2, 0.0, 1.0) * dirt * 1.5;
	ALBEDO = mix(mix(colour, dust, min(settled, 0.9)), c, metal);
	METALLIC = orm.b;
	ROUGHNESS = clamp(orm.g - gloss * fabric, 0.05, 1.0);
	AO = orm.r;
	vec3 n = texture(suit_normal, UV).rgb;
	n.xy += ((w.rg - 0.5) * bump + vec2(slope.x + slope.y, slope.x - slope.y) * 0.16) * fabric;
	NORMAL_MAP = n;
}
