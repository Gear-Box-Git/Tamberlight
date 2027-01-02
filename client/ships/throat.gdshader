shader_type spatial;
// Inside of a rocket nozzle. Each point glows with the engine nearest to it, hottest deep in the throat.
// A point outside that engine's reach is no part of a nozzle (the wall behind the engines, a dark well in a deck) and stays dark.

uniform vec4 base : source_color = vec4(0.1, 0.09, 0.09, 1.0);
uniform float roughness = 0.7;
uniform int count = 0;
uniform vec4 mouths[48];   // xyz centre of the mouth, w radius
uniform vec4 fires[48];   // xyz the way it blows, w how far from its middle line it still glows, in radii
uniform float levels[48];

varying flat int near;
varying vec3 place;

void vertex() {
	float best = 1e9;
	near = 0;
	for (int i = 0; i < count; i++) {
		float d = distance(VERTEX, mouths[i].xyz) / mouths[i].w;
		if (d < best) { best = d; near = i; }
	}
	place = VERTEX;
}

void fragment() {
	vec3 from = (mouths[near].xyz - place) / mouths[near].w;
	float up = dot(from, fires[near].xyz);
	float reach = fires[near].w * (1.0 - 0.13 * clamp(up, 0.0, 2.0));        // a bell narrows towards its throat
	bool inside = count > 0 && up < 3.8 && length(from - fires[near].xyz * up) < reach;
	float level = inside ? levels[near] : 0.0;
	float depth = clamp(up / 1.6, 0.0, 1.0);
	ALBEDO = base.rgb;
	ROUGHNESS = roughness;
	METALLIC = 0.3;
	// the wall stays dark: only the throat is white hot, with a thin dull red rim round it
	float core = level * smoothstep(0.80, 0.97, depth);
	float rim = level * pow(depth, 5.0);
	EMISSION = vec3(1.0, 0.16, 0.03) * rim * 0.5 + vec3(1.0, 0.86, 0.68) * core * 9.0;
}
