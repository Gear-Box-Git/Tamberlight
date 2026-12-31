// The hard plates and the helmet of the shared Dray suit in a paint scheme that was earned. Shape, shading, seams and
// lettering come from the suit's own pictures. The mask is made by art/gear/suit_scheme.py.
shader_type spatial;

uniform sampler2D suit_colour : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D suit_normal : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D suit_orm : filter_linear_mipmap_anisotropic;
uniform sampler2D scheme : filter_linear_mipmap_anisotropic;
uniform vec3 main : source_color;
uniform vec3 second : source_color;
uniform vec3 stripe : source_color;
uniform vec3 which; // which of the mask's patterns this scheme uses

void fragment() {
	vec3 c = texture(suit_colour, UV).rgb;
	vec3 orm = texture(suit_orm, UV).rgb;
	float light = dot(c, vec3(0.3, 0.55, 0.15));
	float most = max(c.r, max(c.g, c.b));
	float tint = smoothstep(0.3, 0.55, (most - min(c.r, min(c.g, c.b))) / max(most, 0.01));
	float bare = smoothstep(0.3, 0.6, orm.b);
	// White paint, and the coloured lines on it. Rubber, webbing and lettering are dark and stay as they are.
	float white = smoothstep(0.30, 0.45, light) * (1.0 - tint) * (1.0 - bare);
	float line = tint * (1.0 - bare);
	float on = dot(texture(scheme, UV).rgb, which);
	vec3 paint = mix(main, stripe, clamp(on, 0.0, 1.0));
	c = mix(c, paint * min(light / 0.72, 1.15), white);
	c = mix(c, second * clamp(light / 0.06, 0.6, 1.2), line);
	ALBEDO = c;
	METALLIC = orm.b;
	ROUGHNESS = orm.g;
	AO = orm.r;
	NORMAL_MAP = texture(suit_normal, UV).rgb;
}
