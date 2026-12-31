// A cut block of ice: clear enough to see cracks and bubbles inside, white where it was sawn or knocked.
// Solid, not see-through, so that a row of blocks costs nothing to sort. Vertex red is edge wear.
shader_type spatial;

uniform sampler2D noise : repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 deep : source_color = vec3(0.33, 0.47, 0.51);
uniform vec3 pale : source_color = vec3(0.50, 0.63, 0.67);
uniform vec3 frost : source_color = vec3(0.76, 0.83, 0.85);

varying vec3 local;
varying vec3 facing;
varying vec3 eye;

void vertex() {
	local = VERTEX;
	facing = NORMAL;
	eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
}

float grain(vec3 p, vec3 w) {
	return texture(noise, p.zy).r * w.x + texture(noise, p.xz).r * w.y + texture(noise, p.xy).r * w.z;
}

void fragment() {
	vec3 w = pow(abs(facing), vec3(6.0));
	w /= w.x + w.y + w.z;
	vec3 into = refract(normalize(local - eye), normalize(facing), 0.76);
	float cracks = 0.0;
	float cloud = 0.0;
	for (int i = 1; i <= 3; i++) {
		float d = float(i);
		vec3 p = local + into * 0.07 * d;
		float n = grain(p * 0.55 + d * 0.37, w);
		cracks += smoothstep(0.012, 0.0, abs(n - 0.5)) * (1.1 - 0.3 * d);
		cloud += grain(p * 1.1 + d * 0.21, w) / 3.0;
	}
	float skin = grain(local * 1.3 + 0.4, w);
	float white = smoothstep(0.32, 0.85, COLOR.r * 0.95 + (skin - 0.5) * 0.7);
	white = max(white, smoothstep(0.35, 0.9, skin) * (0.45 + 0.5 * max(facing.y, 0.0)));
	vec3 colour = mix(deep, pale, smoothstep(0.25, 0.75, cloud));
	colour = mix(colour, frost, clamp(cracks * 0.7, 0.0, 0.75));
	ALBEDO = mix(colour, frost, white) * mix(0.75, 1.0, COLOR.g);
	ROUGHNESS = mix(0.12, 0.75, white);
	SPECULAR = 0.45;
}
