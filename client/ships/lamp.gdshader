shader_type spatial;
// A glowing lamp face. It follows the real lamp nearest to it; faces with none nearby stay lit until the ship is dead.

uniform vec4 base : source_color = vec4(1.0);
uniform vec3 glow : source_color = vec3(1.0);
uniform float power = 5.0;
uniform float reach = 1.5;
uniform int count = 0;
uniform vec3 lamps[96];
uniform float levels[96];
uniform vec3 home;                  // the part's place in the ship
uniform vec2 ends;                  // z of the tail and the nose
uniform float dimmed = 0.0;         // 0 all lit, 1 all out, going out from the tail
uniform float dead = 0.0;           // 1 in an alarm, when the ship has lost its power: faces that are out glow a dull red

varying float level;

void vertex() {
	float best = reach;
	level = 1.0 - dead;
	for (int i = 0; i < count; i++) {
		float d = distance(VERTEX, lamps[i]);
		if (d < best) { best = d; level = levels[i]; }
	}
	// the same sum as ShipModel._still_lit
	float place = clamp((ends.x - VERTEX.z - home.z) / (ends.x - ends.y), 0.0, 1.0);
	level *= clamp((place - dimmed * 1.05) / 0.05 + 1.0, 0.0, 1.0);
}

void fragment() {
	ALBEDO = base.rgb * 0.6;
	ROUGHNESS = 0.5;
	EMISSION = glow * power * level + vec3(1.0, 0.04, 0.02) * (dead * (1.0 - level));
}
