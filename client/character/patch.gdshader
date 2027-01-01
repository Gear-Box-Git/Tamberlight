shader_type spatial;
// A stitched patch. It is drawn a little nearer than it is, as cloth.gdshader draws jackets, or the jacket would cover it.

uniform sampler2D picture : source_color, filter_linear_mipmap_anisotropic;
uniform float lift = 0.008; // metres; more than any garment in person_clothes.gd

void vertex() {
	vec4 at = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	vec4 real = PROJECTION_MATRIX * at;
	vec4 near = PROJECTION_MATRIX * vec4(at.xyz * (1.0 - min(lift / max(length(at.xyz), 0.02), 0.5)), 1.0);
	POSITION = vec4(real.xy, near.z / near.w * real.w, real.w);
}

void fragment() {
	ALBEDO = texture(picture, UV).rgb;
	ROUGHNESS = 0.85;
}
