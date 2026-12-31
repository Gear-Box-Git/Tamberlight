shader_type spatial;
// The safety line. Never thinner than about a pixel, so it does not break up far off.
render_mode ambient_light_disabled;

uniform vec3 cord : source_color;

void vertex() {
	float far = -(MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).z;
	VERTEX += NORMAL * max(far * 0.0014 - 0.006, 0.0);
}

void fragment() {
	ALBEDO = cord;
	ROUGHNESS = 0.8;
}

void light() {
	// Lamps only: the sun's shadow map is too coarse to keep daylight off a thin cord.
	if (!LIGHT_IS_DIRECTIONAL) {
		DIFFUSE_LIGHT += max(dot(NORMAL, LIGHT), 0.0) * ATTENUATION * LIGHT_COLOR / PI;
	}
}
