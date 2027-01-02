class_name PlaceSpots
## What makes a sound in each built place, and where. Metres in the place's own axes, as in assets/places.
## Written by hand beside the drawings: when a place is rebuilt, look here too.

## The first room that holds you counts, so small rooms come before the hall round them.
## `walls` keep sound in unless `door` is open. `hall` has its own air with space outside: a curtain of moving
## air holds it in at the door line, so it has air with the big door open too (art/places/README.md).
const ROOMS := {
	"corrin_hangar": [
		{"bed": "flat", "box": AABB(Vector3(22.65, -0.5, 13.0), Vector3(8.25, 3.8, 14.6)), "walls": true, "door": "door_flat", "hall": true},
		{"bed": "flat", "box": AABB(Vector3(-1.2, -0.2, 32.7), Vector3(2.4, 2.9, 2.6)), "walls": true, "door": "door_ride_ring_a", "hall": true},
		{"bed": "hangar", "box": AABB(Vector3(-23.25, -1.0, -34.0), Vector3(54.5, 19.0, 67.5)), "hall": true},
	],
	"corrin_hall": [
		{"bed": "flat", "box": AABB(Vector3(11.70, -0.25, -5.70), Vector3(2.4, 3.0, 2.4)), "walls": true, "door": "door_ride_1_a", "hall": true},
		{"bed": "flat", "box": AABB(Vector3(11.70, -0.29, -2.70), Vector3(2.4, 3.0, 2.4)), "walls": true, "door": "door_ride_2_a", "hall": true},
		{"bed": "flat", "box": AABB(Vector3(11.70, -0.29, 0.30), Vector3(2.4, 3.0, 2.4)), "walls": true, "door": "door_ride_3_a", "hall": true},
		{"bed": "flat", "box": AABB(Vector3(11.70, -0.25, 3.30), Vector3(2.4, 3.0, 2.4)), "walls": true, "door": "door_ride_4_a", "hall": true},
		{"bed": "ring_hall", "box": AABB(Vector3(-10.5, -1.0, -48.5), Vector3(26.0, 16.0, 97.0)), "hall": true, "crowd": true},
	],
	"bay_small": [
		{"bed": "flat", "box": AABB(Vector3(-1.2, -0.2, 16.7), Vector3(2.4, 2.9, 2.6)), "walls": true, "door": "door_ride_ring_a", "hall": true},
		{"bed": "hangar", "box": AABB(Vector3(-14.0, -1.0, -17.5), Vector3(28.0, 14.0, 35.0)), "hall": true},
	],
	"bay_large": [
		{"bed": "flat", "box": AABB(Vector3(-1.2, -0.2, 112.2), Vector3(2.4, 2.9, 2.6)), "walls": true, "door": "door_ride_ring_a", "hall": true},
		{"bed": "hangar", "box": AABB(Vector3(-36.0, -1.0, -113.0), Vector3(72.0, 55.0, 226.0)), "hall": true},
	],
	# The pits are on the ground at Vantry, in its air, so what is outside is heard through the open roof.
	"pit_small": [
		{"bed": "flat", "box": AABB(Vector3(-1.2, -0.2, 16.7), Vector3(2.4, 2.9, 2.6)), "walls": true, "door": "door_ride_ring_a"},
		{"bed": "hangar", "box": AABB(Vector3(-13.3, -1.0, -16.5), Vector3(26.6, 12.0, 33.0))},
	],
	"pit_medium": [
		{"bed": "flat", "box": AABB(Vector3(-1.2, -0.2, 31.5), Vector3(2.4, 2.9, 2.6)), "walls": true, "door": "door_ride_ring_a"},
		{"bed": "hangar", "box": AABB(Vector3(-23.3, -1.0, -31.3), Vector3(46.6, 18.0, 62.6))},
	],
	"vantry_hall": [
		{"bed": "flat", "box": AABB(Vector3(43.3, -0.2, -42.9), Vector3(2.4, 2.9, 2.6)), "walls": true, "door": "door_ride_1_a"},
		{"bed": "flat", "box": AABB(Vector3(48.3, -0.2, -42.9), Vector3(2.4, 2.9, 2.6)), "walls": true, "door": "door_ride_2_a"},
		{"bed": "flat", "box": AABB(Vector3(53.3, -0.2, -42.9), Vector3(2.4, 2.9, 2.6)), "walls": true, "door": "door_ride_3_a"},
		{"bed": "flat", "box": AABB(Vector3(58.3, -0.2, -42.9), Vector3(2.4, 2.9, 2.6)), "walls": true, "door": "door_ride_4_a"},
		{"bed": "flat", "box": AABB(Vector3(63.3, -0.2, -42.9), Vector3(2.4, 2.9, 2.6)), "walls": true, "door": "door_ride_5_a"},
		{"bed": "flat", "box": AABB(Vector3(68.3, -0.2, -42.9), Vector3(2.4, 2.9, 2.6)), "walls": true, "door": "door_ride_6_a"},
		{"bed": "ring_hall", "box": AABB(Vector3(36.0, -1.0, -68.0), Vector3(42.0, 12.0, 26.0)), "crowd": true},
	],
	# No air outside, so its rooms are all there is to hear.
	"sill_camp": [
		{"bed": "clinic", "box": AABB(Vector3(-32.0, -0.2, -22.0), Vector3(22.0, 3.8, 12.0)), "walls": true, "door": "door_clinic"},
		{"bed": "ring_hall", "box": AABB(Vector3(-12.0, -0.2, -38.0), Vector3(24.0, 4.6, 16.0)), "walls": true, "door": "door_thaw", "crowd": true},
		{"bed": "flat", "box": AABB(Vector3(-34.0, -0.2, -36.0), Vector3(22.0, 3.8, 12.0)), "walls": true, "door": "door_bunks"},
		{"bed": "flat", "box": AABB(Vector3(12.0, -0.2, -38.0), Vector3(12.0, 3.8, 10.0)), "walls": true, "door": "door_kitchen"},
		{"bed": "hangar", "box": AABB(Vector3(24.0, -0.2, -38.0), Vector3(10.0, 3.8, 10.0)), "walls": true, "door": "door_plant"},
		{"bed": "flat", "box": AABB(Vector3(26.0, -0.2, -20.0), Vector3(10.0, 3.8, 8.0)), "walls": true, "door": "door_weather"},
		{"bed": "hangar", "box": AABB(Vector3(10.0, -0.2, -22.0), Vector3(16.0, 3.8, 12.0)), "walls": true, "door": "door_workshop"},
		{"bed": "flat", "box": AABB(Vector3(-10.0, -0.2, -22.0), Vector3(20.0, 3.8, 12.0)), "crowd": true},
	],
	"vantry": [
		{"bed": "clinic", "box": AABB(Vector3(64.6, 0.0, 2.95), Vector3(8.4, 3.4, 6.0)), "walls": true, "door": "door_clinic"},
		{"bed": "vantry_street", "box": AABB(Vector3(36.0, -1.0, -3.3), Vector3(60.0, 14.0, 6.6)), "crowd": true},
		{"bed": "canyon", "box": AABB(Vector3(44.0, -1.0, 41.0), Vector3(26.0, 20.0, 26.0))},
		{"bed": "vantry_pad", "box": AABB(Vector3(-30.0, -3.0, -108.0), Vector3(74.0, 50.0, 280.0)), "crowd": true},
		{"bed": "canyon", "box": AABB(Vector3(-700.0, -160.0, -700.0), Vector3(1000.0, 280.0, 1700.0))},
	],
	"corrin_yards": [
		{"bed": "clinic", "box": AABB(Vector3(-108, 0, 10), Vector3(18, 4, 9))},
		{"bed": "ring_hall", "box": AABB(Vector3(-22, -0.5, 11), Vector3(44, 12.0, 28)), "crowd": true},
		{"bed": "ring_hall", "box": AABB(Vector3(-52, 0, -33), Vector3(28, 6, 24)), "crowd": true},
		{"bed": "hangar", "box": AABB(Vector3(64, 0, -38), Vector3(44, 14, 28.3))},
		{"bed": "flat", "box": AABB(Vector3(23, 0, -28), Vector3(18, 8, 19))},
		{"bed": "hangar", "box": AABB(Vector3(-110, -1, -175), Vector3(220, 61, 139)), "crowd": true},
		{"bed": "vantry_street", "box": AABB(Vector3(-120, -1, -36), Vector3(240, 21, 76)), "crowd": true},
		{"bed": "vantry_pad", "box": AABB(Vector3(-210, -3, -120), Vector3(335, 53, 365)), "crowd": true},
	],
}
static var _found: Dictionary[String, Array] = {}

## `at` or a moving part's `node`; `wait` is seconds between, shortest and longest; `near` is how close you must be.
## `on`: only while this switch of the place is on.
## `worker`: only while one of the residents stands within reach of that spot.
## `vfx` runs between the two `show` seconds of it.
const SPOTS := {
	"corrin_hangar": [
		{"sound": "hangar/tool", "at": Vector3(9.95, 1.02, 31.25), "wait": Vector2(1.5, 5), "worker": Vector3(9.6, 0, 30.2)},
		{"sound": "hangar/tool", "at": Vector3(-15.9, 1.3, 14.0), "wait": Vector2(4, 11), "worker": Vector3(-14.8, 0, 14.4)},
		{"sound": "hangar/tool", "at": Vector3(-14.4, 1.1, -6.5), "wait": Vector2(6, 16), "worker": Vector3(-13.6, 0, -6.4), "db": -3.0},
		{"sound": "hangar/tool", "at": Vector3(14.9, 0.9, 6.8), "wait": Vector2(5, 14), "worker": Vector3(13.8, 0, 6.6), "db": -3.0},
		# The crane over the bay hangs still, so this is another one, through the wall.
		{"sound": "hangar/crane", "at": Vector3(-22.5, 12.0, 10.0), "wait": Vector2(70, 160), "db": -11.0, "near": 90.0},
		{"sound": "hangar/pa_chime", "at": Vector3(21.5, 10.5, 0.0), "wait": Vector2(150, 330), "db": -4.0, "near": 90.0},
		{"sound": "place/terminal", "at": Vector3(23.9, 1.3, 17.2)},
	],
	"corrin_hall": [
		{"sound": "hangar/pa_chime", "at": Vector3(1.2, 9.0, 1.0), "wait": Vector2(110, 260), "db": -5.0, "near": 90.0},
		{"sound": "place/terminal", "at": Vector3(-3.6, 9.4, -24.0)},
		{"sound": "place/terminal", "at": Vector3(-3.6, 9.4, 23.0)},
		{"sound": "place/vent", "at": Vector3(14.0, 2.8, 24.0), "db": -4.0},
	],
	"sill_camp": [
		{"sound": "place/terminal", "at": Vector3(30.1, 1.1, -12.6)},
		{"sound": "place/vent", "at": Vector3(28.5, 1.4, -36.9), "db": -2.0},
		{"sound": "hangar/tool", "at": Vector3(12.1, 1.0, -21.3), "wait": Vector2(4, 12), "worker": Vector3(12.1, 0, -20.2)},
	],
	"vantry_hall": [
		{"sound": "hangar/pa_chime", "at": Vector3(57.0, 7.0, -55.0), "wait": Vector2(100, 240), "db": -5.0, "near": 60.0},
		{"sound": "place/terminal", "at": Vector3(39.5, 1.2, -66.4)},
		{"sound": "place/terminal", "at": Vector3(57.0, 5.0, -43.0)},
	],
	"vantry": [
		# Two pipes that end in the open: over the noodle kitchen, and across the lane.
		{"sound": "vantry/steam", "at": Vector3(45.6, 5.5, -2.3), "wait": Vector2(9, 24), "vfx": "steam", "show": Vector2(0.0, 1.9)},
		{"sound": "vantry/steam", "at": Vector3(54.4, 6.1, 2.0), "wait": Vector2(14, 40), "db": -3.0, "vfx": "steam", "show": Vector2(0.0, 1.6)},
		{"sound": "vantry/washing", "at": Vector3(43.3, 8.2, 0), "wait": Vector2(6, 20)},
		{"sound": "vantry/washing", "at": Vector3(50.0, 11.4, 0), "wait": Vector2(9, 28)},
		{"sound": "vantry/washing", "at": Vector3(61.4, 6.2, 0), "wait": Vector2(6, 20)},
		{"sound": "vantry/washing", "at": Vector3(73.2, 7.8, 0), "wait": Vector2(7, 22)},
		{"sound": "vantry/washing", "at": Vector3(84.5, 7.0, 0), "wait": Vector2(7, 24)},
		# The shutters you can see stay shut, so these are in the lanes behind.
		{"sound": "vantry/shutter", "at": Vector3(57.0, 2.0, -12.0), "wait": Vector2(60, 170), "db": -4.0, "near": 45.0},
		{"sound": "vantry/shutter", "at": Vector3(82.0, 2.0, 12.0), "wait": Vector2(70, 200), "db": -4.0, "near": 45.0},
		{"sound": "place/vent", "at": Vector3(25.5, 3.2, 17.7), "db": -3.0},
		{"node": "tram/tram_car_1"}, {"node": "tram/tram_car_2"}, {"node": "tram/tram_car_3"},
		{"node": "tram/tram_car_4"}, {"node": "tram/tram_car_5"}, {"node": "tram/tram_car_6"},
		{"vfx": "street_dust", "at": Vector3(63.0, 0.35, 0.0), "size": Vector3(50.0, 1.2, 4.4), "near": 70.0},
	],
	"corrin_yards": [
		# Welders and riveters in the slips, and the plate works across the gate.
		{"sound": "hangar/tool", "at": Vector3(-8.0, 6.5, -96.0), "wait": Vector2(2, 7), "near": 70.0},
		{"sound": "hangar/tool", "at": Vector3(9.0, 6.5, -128.0), "wait": Vector2(4, 13), "near": 70.0},
		{"sound": "hangar/tool", "at": Vector3(82.0, 4.0, -92.0), "wait": Vector2(5, 15), "near": 60.0},
		{"sound": "hangar/tool", "at": Vector3(65.0, 1.3, -20.5), "wait": Vector2(3, 10), "near": 30.0},
		{"sound": "hangar/crane", "at": Vector3(0.0, 30.0, -110.0), "wait": Vector2(50, 140), "db": -6.0, "near": 120.0},
		{"sound": "hangar/pa_chime", "at": Vector3(0.0, 9.0, 25.0), "wait": Vector2(110, 260), "db": -5.0, "near": 60.0},
		# The pans of the canteen.
		{"sound": "vantry/steam", "at": Vector3(73.9, 1.6, 25.3), "wait": Vector2(7, 19), "db": -6.0, "near": 20.0, "vfx": "steam", "show": Vector2(0.0, 2.6)},
		{"sound": "vantry/steam", "at": Vector3(72.2, 1.6, 25.3), "wait": Vector2(11, 29), "db": -8.0, "near": 20.0, "vfx": "steam", "show": Vector2(0.0, 2.2)},
		{"sound": "vantry/shutter", "at": Vector3(-20.0, 2.0, 12.0), "wait": Vector2(70, 200), "db": -4.0, "near": 45.0},
		{"sound": "place/terminal", "at": Vector3(30.3, 1.3, -12.0)},
		{"sound": "place/terminal", "at": Vector3(39.3, 1.3, 21.5)},
	],
	"first_landing": [
		{"sound": "ship/reactor", "at": Vector3(10.2, 1.4, -14.1), "on": "term_start", "near": 60.0},
	],
}
const TRAM := {"sound": "vantry/tram", "wait": Vector2(0, 0.5), "near": 130.0, "moving": true}

## Pieces that make the same sound wherever a builder has put them, from their own origin.
const PIECES := {
	"pr_terminal": {"sound": "place/terminal", "at": Vector3(0, 1.2, 0)},
	"pr_terminal_ship": {"sound": "place/terminal", "at": Vector3(0, 1.2, 0)},
	"bl_plate_vent": {"sound": "place/vent", "at": Vector3(0, 0.6, 0.1)},
	"hg_panel_vent": {"sound": "place/vent", "at": Vector3(0, 0.6, 0.1)},
	"pt_power_cart": {"sound": "place/vent", "at": Vector3(0.6, 1.0, 0.7)},
	"sk_air_unit": {"sound": "place/vent", "at": Vector3.ZERO},
}


## The rooms of a place. One not written down here gets them from its own light volumes.
static func rooms(place: Place) -> Array:
	if ROOMS.has(place.place):
		return ROOMS[place.place]
	if not _found.has(place.place):
		_found[place.place] = _own_rooms(place)
	return _found[place.place]


static func _own_rooms(place: Place) -> Array:
	return place.data.probes.filter(func(p: Dictionary) -> bool: return p.interior).map(func(p: Dictionary) -> Dictionary:
		var size := Place._v(p.size)
		return {"bed": "hangar" if size.y > 6.0 else "flat", "box": AABB(Place._v(p.at) - size * 0.5, size), "walls": true})


## Everything in a place that sounds or shows.
static func spots(place: Place) -> Array:
	var out: Array = SPOTS.get(place.place, []).map(func(s: Dictionary) -> Dictionary: return s.merged(TRAM) if s.has("node") else s)
	for set: Dictionary in place.data.instances:
		if not PIECES.has(set.piece):
			continue
		for f: Array in set.xf:
			var spot: Dictionary = PIECES[set.piece].duplicate()
			spot.at = Transform3D(Vector3(f[0], f[1], f[2]), Vector3(f[3], f[4], f[5]), Vector3(f[6], f[7], f[8]), Vector3(f[9], f[10], f[11])) * spot.at
			out.append(spot)
	return out
