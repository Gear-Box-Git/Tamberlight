shader_type spatial;
// The safety line. COLOR: daylight. Never thinner than about a pixel, so it does not break up far off.
uniform vec3 cord : source_color;

varying float day;

void vertex() {
	day = COLOR.r;
	float far = -(MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).z;
	VERTEX += NORMAL * max(far * 0.0014 - 0.006, 0.0);
}

void fragment() {
	ALBEDO = cord;
	ROUGHNESS = 0.8;
	AO = day * day;
	AO_LIGHT_AFFECT = 0.0;
}

void light() {
	// The sun's shadow map is too coarse to keep daylight off a thin cord, so it only counts near a mouth, as on the walls.
	float reach = ATTENUATION * (LIGHT_IS_DIRECTIONAL ? smoothstep(0.03, 0.25, day) : 1.0);
	DIFFUSE_LIGHT += max(dot(NORMAL, LIGHT), 0.0) * reach * LIGHT_COLOR / PI;
}
