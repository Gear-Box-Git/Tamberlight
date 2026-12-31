shader_type canvas_item;
// Grain shows on middle tones and fades out of blacks and whites, as film does.
uniform sampler2D screen : hint_screen_texture, filter_nearest, repeat_disable;
uniform float grain : hint_range(0.0, 1.0) = 0.25;
uniform float corners : hint_range(0.0, 1.0) = 0.1; // light, because the HUD darkens the corners behind its text too

float hash(vec2 p, float t) {
	vec3 q = fract(vec3(p.xyx) * 0.1031 + t);
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

void fragment() {
	vec3 c = textureLod(screen, SCREEN_UV, 0.0).rgb;
	vec2 p = floor(FRAGCOORD.xy);
	float t = fract(floor(TIME * 24.0) * 0.137);
	float n = hash(p, t) + hash(p + 71.7, t) - 1.0;
	float y = dot(c, vec3(0.2126, 0.7152, 0.0722));
	c += n * grain * 0.07 * (0.25 + 3.0 * y * (1.0 - y)) * smoothstep(0.0, 0.06, y);
	vec2 q = (SCREEN_UV - 0.5) * vec2(1.0, 0.8);
	c *= 1.0 - corners * smoothstep(0.12, 0.62, dot(q, q) * 2.4);
	COLOR = vec4(c, 1.0);
}
