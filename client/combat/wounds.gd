class_name CombatWounds
extends Node3D
## Damage inside the ship we are in: torn holes in the walls of holed rooms, the patch over one that
## was sealed, patched parts, and burnt ones that spit sparks.

## A part with less health than this is burnt and sparks.
const BURNT := 0.35

static var _torn: ImageTexture
static var _patch: ImageTexture
static var _patch_orm: ImageTexture

var _ship := -1
var _marks: Array = []
## Room to {"at", "out"}, ship axes: where its hole is or was.
var _holes: Dictionary[int, Dictionary] = {}
## What is drawn now: a name for each thing to its decal.
var _shown: Dictionary[String, Decal] = {}


## `s` is the combat state, {} for none. `marks` are where the ship was hit, from her last "Look".
func show_state(s: Dictionary, model: Node3D, marks: Array) -> void:
	var want := {}
	if not s.is_empty():
		if s["ship"] != _ship:
			_ship = s["ship"]
			_holes.clear()
		_marks = marks
		transform = model.global_transform
		var rooms: Array = s["rooms"]
		for i in rooms.size():
			if rooms[i]["breach"]:
				want["hole %d" % i] = hole_of(i, rooms[i])
			elif _holes.has(i):
				if s.get("hull", 1.0) >= 1.0: # a dock has put in a new wall
					_holes.erase(i)
				else:
					want["sealed %d" % i] = _holes[i]
		for p: Dictionary in s.get("parts", []):
			var burnt: bool = p.get("health", 1.0) < BURNT
			if burnt or p.get("patched", false):
				want[("burnt " if burnt else "patch ") + str(p["name"])] = {"at": p["at"], "out": _aisle(p, rooms)}
	for called: String in _shown.keys():
		if not want.has(called):
			_shown[called].queue_free()
			_shown.erase(called)
	for called: String in want:
		if not _shown.has(called):
			_shown[called] = _decal(called, want[called])


## Where the hole in a room is: on the wall nearest the last hit that could have made it, or the outer
## side wall when nobody knows. It stays there.
func hole_of(i: int, room: Dictionary) -> Dictionary:
	if _holes.has(i):
		return _holes[i]
	var half: Vector3 = room["half"]
	var best := {"at": room["at"] + Vector3(half.x * (1.0 if room["at"].x >= 0.0 else -1.0), half.y * 0.2, 0), "out": Vector3(1.0 if room["at"].x >= 0.0 else -1.0, 0, 0)}
	var near := INF
	for m: Dictionary in _marks:
		var local: Vector3 = m["at"] - room["at"]
		var out: Vector3 = m["out"]
		var on := local.clamp(-half * 0.75, half * 0.75)
		for axis in 3:
			if absf(out[axis]) > 0.5: on[axis] = signf(out[axis]) * half[axis]
		var far := (local - on).slide(out).length() # not how thick the hull is there
		if far < near:
			near = far
			best = {"at": room["at"] + on, "out": out}
	_holes[i] = best
	return best


## Which way a part faces: level, towards the middle of its room.
static func _aisle(p: Dictionary, rooms: Array) -> Vector3:
	var r: int = p.get("room", -1)
	if r < 0 or r >= rooms.size():
		return Vector3.UP
	var to: Vector3 = (rooms[r]["at"] - p["at"]) / (rooms[r]["half"] as Vector3)
	if maxf(absf(to.x), absf(to.z)) < 0.1:
		return Vector3.UP
	return Vector3(signf(to.x), 0, 0) if absf(to.x) >= absf(to.z) else Vector3(0, 0, signf(to.z))


func _decal(called: String, where: Dictionary) -> Decal:
	if _torn == null:
		_paint()
	var d := CombatScars.soot() if called.begins_with("burnt") else Decal.new()
	d.cull_mask = VfxKit.SOLID
	var wide := 0.55
	var deep := 1.2
	if called.begins_with("hole"):
		d.texture_albedo = _torn
		deep = 0.9
	elif not called.begins_with("burnt"):
		d.texture_albedo = _patch
		d.texture_orm = _patch_orm
		wide = 0.7 if called.begins_with("sealed") else 0.38
		deep = 0.9 if called.begins_with("sealed") else 1.2
	else:
		wide = 1.1
	d.size = Vector3(wide, deep, wide)
	d.normal_fade = 0.4
	d.upper_fade = 0.05
	d.lower_fade = 0.05
	# It looks along its own -y: out through a wall, and into a part from the aisle.
	var into: Vector3 = where["out"] if called.begins_with("hole") or called.begins_with("sealed") else -where["out"]
	var side := into.cross(Vector3.UP if absf(into.y) < 0.9 else Vector3.RIGHT).normalized()
	side = side.rotated(into, 0.0 if called.begins_with("patch") else float(hash(called) % 60) / 60.0)
	d.transform = Transform3D(Basis(side, -into, side.cross(-into)), where["at"])
	add_child(d)
	return d


## Places that spit sparks: parts burnt enough. Drawn world.
func sparking() -> Array:
	var out := []
	for called: String in _shown:
		if called.begins_with("burnt"):
			out.append(_shown[called].global_position)
	return out


## Once: a black hole with a torn bright rim, and a riveted plate with sealant round it.
static func _paint() -> void:
	const N := 128
	var noise := FastNoiseLite.new()
	noise.seed = 8
	noise.frequency = 0.05
	var torn := Image.create(N, N, false, Image.FORMAT_RGBA8)
	var patch := Image.create(N, N, false, Image.FORMAT_RGBA8)
	var orm := Image.create(N, N, false, Image.FORMAT_RGBA8)
	for y in N:
		for x in N:
			var p := Vector2(x + 0.5, y + 0.5) / N * 2.0 - Vector2.ONE
			var rough := noise.get_noise_2d(x, y)
			var r := p.length() * (1.0 + noise.get_noise_2d(p.angle() * 45.0 + 300.0, 20.0) * 0.9)
			var c := Color(0.004, 0.005, 0.008) # space behind it
			c = c.lerp(Color(0.6, 0.58, 0.54), smoothstep(0.3, 0.34, r) * smoothstep(0.48, 0.4, r))
			c = c.lerp(Color(0.05, 0.045, 0.04), smoothstep(0.42, 0.5, r))
			c.a = 1.0 if r < 0.46 else smoothstep(0.95, 0.45, r) * 0.85
			torn.set_pixel(x, y, c)
			var box := maxf(absf(p.x), absf(p.y))
			var glue := smoothstep(0.98, 0.9, box + rough * 0.05)
			var plate := 1.0 if box < 0.8 else 0.0
			var tone := 0.55 + rough * 0.1
			var q := Color(0.1, 0.1, 0.09).lerp(Color(tone, tone * 0.99, tone * 0.95), plate)
			var near := Vector2(0.68 - absf(p.x), fposmod(p.y * 3.4 + 0.5, 1.0) / 3.4 - 0.147)
			var across := Vector2(0.68 - absf(p.y), fposmod(p.x * 3.4 + 0.5, 1.0) / 3.4 - 0.147)
			var rivet := minf(near.length() if absf(p.y) < 0.75 else 1.0, across.length() if absf(p.x) < 0.75 else 1.0)
			if plate > 0.5 and rivet < 0.05: q = Color(0.75, 0.74, 0.7)
			elif plate > 0.5 and rivet < 0.07: q = q.darkened(0.5)
			q.a = glue
			patch.set_pixel(x, y, q)
			orm.set_pixel(x, y, Color(1.0, 0.45 if plate > 0.5 else 0.9, 0.3 * plate, glue))
	for i: Image in [torn, patch, orm]: i.generate_mipmaps()
	_torn = ImageTexture.create_from_image(torn)
	_patch = ImageTexture.create_from_image(patch)
	_patch_orm = ImageTexture.create_from_image(orm)
