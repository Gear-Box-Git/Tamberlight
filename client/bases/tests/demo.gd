extends RefCounted
## A made-up base and workbench, for tests and pictures.

static func modules() -> Array:
	var out: Array = []
	for t: Array in [["living", 6, 5, 1, 2], ["living", 4, 4, 0, 1], ["greenhouse", 0, 3, 0, 1], ["workshop", 9, 5, 1, 2], ["store", 6, 6, 1, 1],
			["drill", 13, 5, 0, 1], ["wind_tower", 2, 9, 0, 1], ["wind_tower", 6, 10, 0, 2], ["water_works", 12, 8, 0, 2], ["generator", 5, 9, 0, 1],
			["tent", 1, 1, 0, 1], ["watch_mast", 3, 8, 0, 1], ["gun_post", 0, 13, 0, 0]]:
		out.append({"id": out.size() + 1, "key": t[0], "cell": Vector2i(t[1], t[2]), "turn": t[3], "level": t[4],
			"running": t[4] > 0 and t[0] != "generator", "on": true, "health": 0.42 if t[0] == "generator" else 0.94, "building": t[4] == 0})
	return out


static func base() -> Dictionary:
	var depths := {}
	for x in 16:
		for z in 16:
			depths[Vector2i(x, z)] = 2.6 + 1.8 * sin(x * 0.35) * cos(z * 0.3) + (6.0 if x > 13 and z > 11 else 0.0)
	return {"name": "Dust & Tea", "place": "Oru, 34 km north of Brinewell. Windy, with dust on the way", "plots": [Vector2i.ZERO], "modules": modules(),
		"power": {"made": 21400, "used": 19800, "wanted": 21800, "charge": 31000, "battery": 55000},
		"stock": {"metal_ore": {"kg": 8400, "quality": 610}, "drinking_water": {"kg": 1950, "quality": 500}, "hull_plate": {"kg": 1320, "quality": 540}, "food": {"kg": 260, "quality": 500}, "fine_steel": {"kg": 340, "quality": 720}, "copper_wire": {"kg": 90, "quality": 500}},
		"aboard": {"hull_plate": {"kg": 600, "quality": 500}}, "held": 12360, "room": 20000, "things": 17, "racks": 63, "rent_days": 12,
		"queue": [{"id": 13, "left": 22, "minutes": 60}], "news": ["The generator needs mending. It runs again once the drones have hull plate."],
		"may_build": true, "air": true, "depths": depths}


static func craft() -> Dictionary:
	return {"bench": 2, "place": "Dust & Tea workshop", "money": 8450,
		"stock": {"hull_plate": {"kg": 1320, "quality": 540}, "fine_steel": {"kg": 340, "quality": 820}, "copper_wire": {"kg": 90, "quality": 560}, "metal_ore": {"kg": 8400, "quality": 610}, "ceramic": {"kg": 12, "quality": 500}},
		"known": {"gun.ostrell_p9": 100, "gun.harrow_torch": 100, "gun.dray_plain": 100, "gun.patch_bucket": 34}, "trust": {"Ostrell Heavy": 3, "Harrow": 4, "Dray & Sons": 2},
		"orders": [{"id": 1, "name": "Pattern 9", "left": 6, "minutes": 16, "quality": 640}, {"id": 2, "name": "Fine steel", "left": 0, "minutes": 20, "quality": 600}]}
