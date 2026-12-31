shader_type spatial;
// Inside of a rocket nozzle. Each point glows with the engine nearest to it, hottest deep in the throat.

uniform vec4 base : source_color = vec4(0.1, 0.09, 0.09, 1.0);
uniform float roughness = 0.7;
uniform int count = 0;
uniform vec4 mouths[48];   // xyz centre of the mouth, w radius
uniform vec3 fires[48];
uniform float levels[48];

varying flat float level;
varying float depth;

void vertex() {
	float best = 1e9;
	int at = 0;
	for (int i = 0; i < count; i++) {
		float d = distance(VERTEX, mouths[i].xyz) / mouths[i].w;
		if (d < best) { best = d; at = i; }
	}
	level = count > 0 ? levels[at] : 0.0;
	depth = clamp(dot(mouths[at].xyz - VERTEX, fires[at]) / (mouths[at].w * 1.6), 0.0, 1.0);
}

void fragment() {
	ALBEDO = base.rgb;
	ROUGHNESS = roughness;
	METALLIC = 0.3;
	float heat = level * mix(0.04, 1.0, depth * depth);
	EMISSION = mix(vec3(1.0, 0.06, 0.01), vec3(1.0, 0.55, 0.22), heat) * heat * 10.0;
}
