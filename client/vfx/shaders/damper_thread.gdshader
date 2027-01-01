// A thread of amber light from a damper (y = -0.5) to the flame it holds (y = 0.5), with beads running
// back along it: the flame is being drawn off. Turned to the camera and never thinner than `min_pixels`.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

uniform vec3 along = vec3(0.0, 1.0, 0.0);
uniform float width = 1.2;
uniform float min_pixels = 5.0;
uniform vec3 colour : source_color = vec3(0.98, 0.72, 0.42);

void vertex() {
	UV = vec2(VERTEX.x + 0.5, VERTEX.y + 0.5);
	vec3 c = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.0)).xyz;
	vec3 a = mat3(VIEW_MATRIX) * along;
	vec3 at = c + a * VERTEX.y;
	vec3 side = normalize(cross(a, c) + vec3(1e-6));
	float px = 2.0 * max(-at.z, 0.01) / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);
	VERTEX = at + side * VERTEX.x * max(width, px * min_pixels);
}

void fragment() {
	float x = abs(UV.x * 2.0 - 1.0);
	float core = exp(-x * x * 14.0);
	float bead = pow(0.5 + 0.5 * sin((UV.y * 40.0 + TIME * 3.0) * 6.2832), 8.0);
	ALBEDO = colour * (1.0 + 1.6 * bead);
	ALPHA = core * (0.6 + 0.4 * bead) * (1.0 - x);
}
