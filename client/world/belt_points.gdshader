shader_type spatial;
// Rocks too small on screen for triangles, one point each. UV: radius in metres, tone.
render_mode unshaded, blend_mix, depth_draw_never, shadows_disabled;

uniform vec3 color : source_color = vec3(0.40, 0.36, 0.325);
uniform vec3 sun_direction = vec3(0.0, 1.0, 0.0);
uniform vec3 sun_color = vec3(3.0, 2.88, 2.7);
uniform float largest = 0.0032; // Radius over distance. Larger rocks are drawn as shapes.
instance uniform float reach = 2000.0;

varying flat vec4 shine;
// The same light without its phase, the way to the sun from the camera, and how far the point shows as a ball.
varying flat vec3 bare;
varying flat vec3 sunward;
varying flat float ball;

void vertex() {
	vec3 to = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - CAMERA_POSITION_WORLD;
	float far = length(to);
	float seen = UV.x * 0.8 / far;
	float size = 2.0 * seen * PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y * 0.5;
	// A ball lit from the side: how much of its light comes this way.
	float a = acos(clamp(dot(-to / far, sun_direction), -1.0, 1.0));
	float phase = (sin(a) + (PI - a) * cos(a)) / PI;
	float fade = 1.0 - smoothstep(0.7, 1.0, far / reach);
	// Less than a pixel wide is drawn as a fainter pixel.
	shine.rgb = color * (0.65 + 0.7 * UV.y) * sun_color * phase * 0.667;
	bare = color * (0.65 + 0.7 * UV.y) * sun_color;
	sunward = mat3(VIEW_MATRIX) * sun_direction;
	ball = smoothstep(2.0, 4.0, size);
	shine.a = fade * min(1.0, size * size);
	POINT_SIZE = max(size, 1.0);
	if (UV.x / far >= largest || fade <= 0.0) {
		POINT_SIZE = 0.0;
		shine.a = 0.0;
	}
}

void fragment() {
	if (shine.a <= 0.003) {
		discard;
	}
	// The largest are several pixels wide, and would show as squares: give them a round edge and a dark side,
	// so that nothing jumps when a shape takes over.
	vec2 at = POINT_COORD * vec2(2.0, -2.0) + vec2(-1.0, 1.0);
	float r = dot(at, at);
	vec3 n = vec3(at, sqrt(max(1.0 - r, 0.0)));
	ALBEDO = mix(shine.rgb, bare * max(dot(n, sunward), 0.0), ball);
	ALPHA = shine.a * mix(1.0, smoothstep(1.15, 0.75, r), ball);
}
