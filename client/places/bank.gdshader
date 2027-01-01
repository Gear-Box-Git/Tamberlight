shader_type spatial;
// The bank of earth round a building's footing: the same sand and stones as the moon's own ground beside it, whose pictures
// it uses. Laid on from above and from the sides, so nothing stretches on the slope.
render_mode diffuse_burley, specular_schlick_ggx, cull_disabled;

uniform sampler2D sand_close : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_close : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 sand : source_color = vec3(0.68, 0.50, 0.36);
uniform vec3 sand_red : source_color = vec3(0.60, 0.405, 0.285);
uniform vec3 stones : source_color = vec3(0.55, 0.35, 0.245);
varying vec3 at;
varying vec3 way;

void vertex() {
	at = VERTEX;
	way = NORMAL;
}

// Brightness, height, and slope along x and y, as made by world/make_ground.py.
vec4 seen(sampler2D picture, vec2 p) {
	return (texture(picture, p / 2.0) - vec4(0.5, 0.5, 0.502, 0.502)) + 0.6 * (texture(picture, p.yx / 8.0 + 0.37).rgab - vec4(0.5, 0.5, 0.502, 0.502));
}

void fragment() {
	vec3 w = pow(abs(normalize(way)), vec3(4.0));
	w /= w.x + w.y + w.z;
	vec4 s = seen(sand_close, at.xz) * w.y + seen(sand_close, at.zy) * w.x + seen(sand_close, at.xy) * w.z;
	vec4 r = seen(rock_close, at.xz) * w.y + seen(rock_close, at.zy) * w.x + seen(rock_close, at.xy) * w.z;
	vec4 wide = texture(noise, at.xz / 37.0);
	vec4 near = texture(noise, at.xz / 9.0 + 0.3);
	float bare = smoothstep(0.46, 0.78, wide.r + (near.r - 0.5) * 0.5 + r.g * 0.08 - s.g * 0.05);
	vec4 g = mix(s, r, bare);
	vec3 c = mix(mix(sand, sand_red, smoothstep(0.35, 0.65, near.g + wide.g - 0.35)), stones, bare);
	ALBEDO = c * (1.0 + clamp(g.r, -0.3, 0.08) * 0.5) * (0.82 + 0.36 * wide.r);
	ROUGHNESS = 0.95;
	SPECULAR = 0.25;
	vec3 tilt = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz;
	tilt = normalize(tilt - vec3(g.b, 0.0, g.a) * mix(0.45, 1.0, bare));
	NORMAL = normalize((VIEW_MATRIX * vec4(tilt, 0.0)).xyz);
}
