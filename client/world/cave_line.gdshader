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
	vec3 lit = LIGHT_COLOR * reach;
	if (!LIGHT_IS_DIRECTIONAL) {
		// Squeezed as on the walls, or the cord burns out to white.
		lit *= 1.45 / (1.0 + max(lit.r, max(lit.g, lit.b)) * 0.5 / 7.0);
	}
	// Soft round the sides. A black edge thinner than a pixel would show as dashes.
	DIFFUSE_LIGHT += clamp((dot(NORMAL, LIGHT) + 0.8) / 1.8, 0.0, 1.0) * lit / PI;
}
