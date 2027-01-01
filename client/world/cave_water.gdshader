shader_type spatial;
// Still water in a cave. It mirrors what is on screen; cave.gdshader darkens what is below.
render_mode ambient_light_disabled, cull_disabled, shadows_disabled, specular_schlick_ggx;

uniform sampler2D screen : hint_screen_texture, filter_linear_mipmap;
uniform sampler2D depth : hint_depth_texture, filter_nearest;

float seen(vec2 uv, mat4 back) {
	vec4 v = back * vec4(uv * 2.0 - 1.0, texture(depth, uv).r, 1.0);
	return v.z / v.w;
}

void fragment() {
	vec3 n = NORMAL * (FRONT_FACING ? 1.0 : -1.0);
	n = dot(n, VIEW) < 0.0 ? -n : n;
	vec3 ray = reflect(-VIEW, n);
	vec3 mirrored = vec3(0.0);
	float step_size = 0.12;
	vec3 at = VERTEX;
	for (int i = 0; i < 48; i++) {
		at += ray * step_size;
		vec4 c = PROJECTION_MATRIX * vec4(at, 1.0);
		vec2 uv = c.xy / c.w * 0.5 + 0.5;
		if (c.w < 0.0 || any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) {
			break;
		}
		float gap = seen(uv, INV_PROJECTION_MATRIX) - at.z;
		if (gap > 0.0 && gap < step_size * 2.5 + 0.1) {
			// Close in on the place, or the mirror picture comes apart into the steps.
			vec3 back = ray * step_size;
			for (int k = 0; k < 5; k++) {
				back *= 0.5;
				at += gap > 0.0 ? -back : back;
				c = PROJECTION_MATRIX * vec4(at, 1.0);
				uv = c.xy / c.w * 0.5 + 0.5;
				gap = seen(uv, INV_PROJECTION_MATRIX) - at.z;
			}
			vec2 edge = smoothstep(vec2(0.0), vec2(0.08), uv) * smoothstep(vec2(1.0), vec2(0.92), uv);
			mirrored = textureLod(screen, uv, 0.0).rgb * edge.x * edge.y;
			break;
		}
		step_size *= 1.09;
	}
	float facing = max(dot(n, VIEW), 0.0);
	float mirror = 0.02 + 0.98 * pow(1.0 - facing, 5.0);
	ALBEDO = vec3(0.004, 0.008, 0.008);
	EMISSION = mirrored * mirror;
	ALPHA = clamp(mirror + 0.12, 0.0, 1.0);
	EMISSION /= max(ALPHA, 0.001);
	ROUGHNESS = 0.04;
	SPECULAR = 0.5;
}
