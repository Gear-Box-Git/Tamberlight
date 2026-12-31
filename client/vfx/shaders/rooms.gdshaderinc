// Rooms of the ship the camera is in. Effects are drawn outside only, or dust, gas and glow would show
// through the walls. ShipVfx.keep_out_of() fills these in. A count of 0 is a camera outside.
uniform int room_count = 0;
uniform mat4 to_rooms; // world to that ship
uniform vec3 room_low[8];
uniform vec3 room_high[8];

// The moon's haze on the way here, per metre. It is drawn before anything see-through, so each effect has to
// fade by itself. ShipVfx.haze and BurstVfx.haze fill it in.
uniform float haze = 0.0;

float through_haze(float metres) {
	return exp(-haze * metres);
}

bool in_a_room(vec3 world) {
	if (room_count == 0) {
		return false;
	}
	vec3 p = (to_rooms * vec4(world, 1.0)).xyz;
	for (int i = 0; i < room_count; i++) {
		if (all(greaterThan(p, room_low[i])) && all(lessThan(p, room_high[i]))) {
			return true;
		}
	}
	return false;
}

// Metres along a ray before it leaves the rooms it starts in.
float leave_rooms(vec3 from, vec3 way) {
	float out_at = 0.0;
	if (room_count == 0) {
		return out_at;
	}
	vec3 o = (to_rooms * vec4(from, 1.0)).xyz;
	vec3 inv = 1.0 / (mat3(to_rooms) * way + vec3(1e-6));
	// Twice, for a view through one door into the next room.
	for (int i = 0; i < room_count * 2; i++) {
		int k = i % room_count;
		vec3 a = (room_low[k] - o) * inv;
		vec3 b = (room_high[k] - o) * inv;
		vec3 lo = min(a, b);
		vec3 hi = max(a, b);
		float enter = max(max(lo.x, lo.y), lo.z);
		float leave = min(min(hi.x, hi.y), hi.z);
		if (leave > enter && enter <= out_at + 0.3 && leave > out_at) {
			out_at = leave;
		}
	}
	return out_at;
}
