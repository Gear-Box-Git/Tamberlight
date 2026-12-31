// Shared helpers for Tamberlight effects.

// Glow of hot metal or gas. Invisible below about 850 K, dull red, orange, then white-yellow. Never blue.
vec3 heat_ramp(float k) {
	vec3 c = mix(vec3(0.0), vec3(0.10, 0.006, 0.001), smoothstep(840.0, 980.0, k));
	c = mix(c, vec3(0.38, 0.040, 0.006), smoothstep(960.0, 1230.0, k));
	c = mix(c, vec3(1.05, 0.27, 0.04), smoothstep(1200.0, 1550.0, k));
	c = mix(c, vec3(2.1, 1.15, 0.42), smoothstep(1520.0, 2000.0, k));
	return c;
}

float dither(vec2 p) {
	return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));
}

// Metres from the camera to the opaque surface at this pixel.
float scene_distance(sampler2D depth_tex, vec2 uv, mat4 inv_proj) {
	float d = textureLod(depth_tex, uv, 0.0).r;
	vec4 v = inv_proj * vec4(uv * 2.0 - 1.0, d, 1.0);
	return length(v.xyz / v.w);
}

float hash1(uint n) {
	n = (n << 13U) ^ n;
	n = n * (n * n * 15731U + 789221U) + 1376312589U;
	return float(n & uint(0x7fffffff)) / float(0x7fffffff);
}
