// Heat haze behind the nozzles in air. Same box mesh as the plume, drawn before it.
shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_front, depth_test_disabled, depth_draw_never, shadows_disabled, fog_disabled;
#include "common.gdshaderinc"
#include "rooms.gdshaderinc"

uniform sampler2D screen_tex : hint_screen_texture, repeat_disable, filter_linear;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform sampler3D noise3 : repeat_enable, filter_linear;

varying flat float power;
varying flat vec3 cam;
varying vec3 dir;
varying vec3 wpos;

void vertex() {
	power = INSTANCE_CUSTOM.x;
	cam = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
	dir = VERTEX - cam;
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	// Closest pass of the view ray to the plume axis.
	float t = clamp(-dot(cam.xy, dir.xy) / max(dot(dir.xy, dir.xy), 1e-5), 0.0, 1.0);
	vec3 p = cam + dir * t;
	float mask = smoothstep(1.0, 0.25, length(p.xy)) * smoothstep(0.0, 0.08, p.z) * smoothstep(1.0, 0.4, p.z);
	float hit = t * length(wpos - CAMERA_POSITION_WORLD);
	mask *= step(hit, scene_distance(depth_tex, SCREEN_UV, INV_PROJECTION_MATRIX)) * power;
	if (mask < 0.01 || in_a_room(CAMERA_POSITION_WORLD + (wpos - CAMERA_POSITION_WORLD) * t)) {
		discard;
	}
	vec3 q = vec3(p.xy * 1.3, p.z * 2.2 - TIME * 1.6);
	vec2 n = vec2(texture(noise3, q).r, texture(noise3, q + vec3(0.37, 0.61, 0.13)).r) - 0.5;
	float reach = clamp(30.0 / max(hit, 8.0), 0.0, 1.5);
	// The screen copy has no haze in it, nor a sky, which is haze. So only what bending the light changes is added.
	vec3 change = textureLod(screen_tex, SCREEN_UV + n * 0.022 * mask * reach, 0.0).rgb - textureLod(screen_tex, SCREEN_UV, 0.0).rgb;
	float seen = scene_distance(depth_tex, SCREEN_UV, INV_PROJECTION_MATRIX);
	ALBEDO = change * smoothstep(0.0, 0.2, mask) * through_haze(min(seen, 1e5));
	ALPHA = 0.0;
}
