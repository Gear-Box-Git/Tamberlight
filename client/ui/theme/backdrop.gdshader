shader_type canvas_item;
// The live scene, blurred and darkened, behind full screens.
uniform sampler2D screen : hint_screen_texture, repeat_disable, filter_linear_mipmap;
uniform vec3 tint : source_color = vec3(0.055, 0.078, 0.086);
uniform float cover : hint_range(0.0, 1.0) = 0.85;
uniform float blur : hint_range(0.0, 5.0) = 3.0;

void fragment() {
	vec3 c = vec3(0.0);
	vec2 px = SCREEN_PIXEL_SIZE * exp2(blur);
	for (int x = -1; x <= 1; x++) {
		for (int y = -1; y <= 1; y++) {
			c += textureLod(screen, SCREEN_UV + vec2(float(x), float(y)) * px, blur).rgb;
		}
	}
	COLOR = vec4(mix(c / 9.0, tint, cover), 1.0);
}
