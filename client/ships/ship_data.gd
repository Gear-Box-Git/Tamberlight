class_name ShipData
extends RefCounted
## The numbers beside a ship's models: res://assets/ships/<name>/<name>.json.
## Loaded once and shared, so never change what the helpers return.
## Lists of 2, 3 or 4 numbers arrive as Vector2, Vector3 or Quaternion.

const FOLDER := "res://assets/ships"

static var _cache: Dictionary[String, ShipData] = {}

var name: String
var length: float
## Height of the ground with the gear down, in ship coordinates.
var ground: float
## Everything in the file, for whatever has no helper here (solids, terms, ladders, crates...).
var raw: Dictionary
var lamps: Array[Dictionary] = []
var doors: Array[Dictionary] = []
var seats: Array[Dictionary] = []
var rooms: Array[Dictionary] = []
var screens: Array[Dictionary] = []
var motions: Array[Dictionary] = []
var engines: Array[Dictionary] = []
var turrets: Array[Dictionary] = []
## The smallest box round the whole ship with its gear up, in ship coordinates.
var box: AABB


## Null, with an error, when there is no such ship.
static func load_ship(ship: String) -> ShipData:
	if _cache.has(ship):
		return _cache[ship]
	var path := "%s/%s/%s.json" % [FOLDER, ship, ship]
	if not ResourceLoader.exists(path):
		push_error("No ship called '%s': %s is missing. Ships here: %s" % [ship, path, ", ".join(names())])
		return null
	var json := load(path) as JSON
	if json == null or not json.data is Dictionary:
		push_error("%s is not readable JSON" % path)
		return null
	var d := ShipData.new()
	d._read(json.data)
	_cache[ship] = d
	return d


## Every ship folder in the project.
static func names() -> PackedStringArray:
	return DirAccess.get_directories_at(FOLDER)


## A seat by its name, or the first with that role ("pilot"). Empty if there is none.
func seat(name_or_role: String) -> Dictionary:
	var s := _named(seats, name_or_role)
	return s if s else _find(seats, "role", name_or_role)


## Where the camera goes for a seat, in ship coordinates, looking the way the seat faces.
func eye(name_or_role: String) -> Transform3D:
	var s := seat(name_or_role)
	if s.is_empty():
		push_error("%s has no seat '%s'" % [name, name_or_role])
		return Transform3D.IDENTITY
	return Transform3D(Basis.looking_at(s.faces), s.eye)


func door(door_name: String) -> Dictionary:
	return _named(doors, door_name)


func room(room_name: String) -> Dictionary:
	return _named(rooms, room_name)


## Name of the room holding this point (ship coordinates), or "" outside.
func room_at(point: Vector3, margin := 0.0) -> String:
	for r in rooms:
		if AABB(r.min, r.max - r.min).grow(margin).has_point(point):
			return r.name
	return ""


## kind: "main", "lift" or "small".
func engines_of(kind: String) -> Array[Dictionary]:
	return engines.filter(func(e: Dictionary) -> bool: return e.kind == kind)


func motions_of(group: String) -> Array[Dictionary]:
	return motions.filter(func(m: Dictionary) -> bool: return m.group == group)


## Every motion group, in file order.
func groups() -> PackedStringArray:
	var out := PackedStringArray()
	for m in motions:
		if not out.has(m.group):
			out.append(m.group)
	return out


## Flaps, rudders and sticks swing both ways from the middle, so their group runs -1..1.
## They are drawn centred: start 0 and rest 0. Every other group runs 0..1.
static func is_signed(m: Dictionary) -> bool:
	var g: String = m.group
	return (g.begins_with("flap_") or g.begins_with("rudder_") or g.begins_with("stick")) and m.start == 0.0 and m.rest == 0.0


func _read(d: Dictionary) -> void:
	raw = _native(d)
	name = raw.name
	length = raw.length
	ground = raw.ground
	lamps.assign(raw.lamps)
	doors.assign(raw.doors)
	seats.assign(raw.seats)
	rooms.assign(raw.rooms)
	screens.assign(raw.screens)
	motions.assign(raw.motions)
	engines.assign(raw.engines)
	turrets.assign(raw.get("turrets", []))
	for t in turrets:                                 # the file rounds them, and a hair short of 1 is half a degree off straight up
		t.up = (t.up as Vector3).normalized()
		t.rest = (t.rest as Vector3).normalized()
	var first := true
	for part: Dictionary in raw.get("shape", []):
		for p: Vector3 in part["points"]:
			box = AABB(p, Vector3.ZERO) if first else box.expand(p)
			first = false
	if first:
		box = AABB(Vector3(-0.3, -0.1, -0.5) * length, Vector3(0.6, 0.2, 1.0) * length)


static func _native(v: Variant) -> Variant:
	if v is Dictionary:
		var out := {}
		for k: String in v:
			out[k] = _native(v[k])
		return out
	if v is Array:
		if v.size() >= 2 and v.size() <= 4 and v.all(func(x: Variant) -> bool: return x is float or x is int):
			match v.size():
				2: return Vector2(v[0], v[1])
				3: return Vector3(v[0], v[1], v[2])
				4: return Quaternion(v[0], v[1], v[2], v[3])
		return v.map(_native)
	return v


static func _named(list: Array[Dictionary], wanted: String) -> Dictionary:
	return _find(list, "name", wanted)


static func _find(list: Array[Dictionary], key: String, wanted: String) -> Dictionary:
	for d in list:
		if d[key] == wanted:
			return d
	return {}
