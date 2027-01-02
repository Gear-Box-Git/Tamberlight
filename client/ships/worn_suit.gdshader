// An empty pressure suit on a rack or in a locker, with the pictures of the suit people wear (art/ships/shipkit/pressure_suit.py).
// Corner colours dye it: rgb is the colour wanted, alpha says of what: 1 cloth, 0.5 plates, 0 as it was made.
shader_type spatial;

uniform sampler2D suit_colour : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D suit_normal : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D suit_orm : filter_linear_mipmap_anisotropic;

const float CLOTH = 0.235;              // how bright the cloth is in the picture
const float PLATE = 0.72;

void fragment() {
	vec3 c = texture(suit_colour, UV).rgb;
	vec3 orm = texture(suit_orm, UV).rgb;
	float light = dot(c, vec3(0.3, 0.55, 0.15));
	vec3 want = pow(COLOR.rgb, vec3(2.2));
	float most = max(c.r, max(c.g, c.b));
	float coloured = smoothstep(0.3, 0.55, (most - min(c.r, min(c.g, c.b))) / max(most, 0.01));
	float bare = smoothstep(0.3, 0.6, orm.b);
	float cloth = step(0.75, COLOR.a) * (1.0 - bare);
	// On plates only white paint is dyed. Rubber, lettering and the maker's stripes stay.
	float plate = step(0.25, COLOR.a) * step(COLOR.a, 0.75) * smoothstep(0.30, 0.45, light) * (1.0 - coloured) * (1.0 - bare);
	c = mix(c, want * min(light / CLOTH, 1.5), cloth);
	c = mix(c, want * min(light / PLATE, 1.15), plate);
	ALBEDO = c;
	METALLIC = orm.b;
	ROUGHNESS = orm.g;
	AO = orm.r;
	NORMAL_MAP = texture(suit_normal, UV).rgb;
}
