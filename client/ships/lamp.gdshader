shader_type spatial;
// A glowing lamp face. It follows the real lamp nearest to it; faces with none nearby stay lit.

uniform vec4 base : source_color = vec4(1.0);
uniform vec3 glow : source_color = vec3(1.0);
uniform float power = 5.0;
uniform float reach = 1.5;
uniform int count = 0;
uniform vec3 lamps[96];
uniform float levels[96];

varying float level;

void vertex() {
	float best = reach;
	level = 1.0;
	for (int i = 0; i < count; i++) {
		float d = distance(VERTEX, lamps[i]);
		if (d < best) { best = d; level = levels[i]; }
	}
}

void fragment() {
	ALBEDO = base.rgb * 0.6;
	ROUGHNESS = 0.5;
	EMISSION = glow * power * level;
}
