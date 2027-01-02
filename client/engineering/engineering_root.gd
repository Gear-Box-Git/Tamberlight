class_name EngineeringRoot
extends Node3D
## The service hatches of the ship the player is in, the units in them, and those that lie about or are carried.
## Boot adds one. It reads `bays` and `loose` of UiState.combat (crates/tl-client/src/engineering.rs) and touches a node only
## when something about it has changed. Everything hangs on the ship's model, so it goes where she goes.

const SWING := 0.5 ## seconds for a cover
const SLIDE := 0.6 ## seconds for a unit to come out or go in
## Work on a unit takes five seconds: bolts and couplings first, and it moves at the very end.
const LOOSENED := 0.08
const READ := 0.05
## Nobody makes out a shut hatch from further off than this, or its fuses and words, metres.
const FAR := 16.0
const FAR_SMALL := 5.0
## From a carrier's feet to the middle of a unit's front, which is turned to them.
const IN_HANDS := Vector3(0, 1.08, -0.28)
## The unit in a hatch of the usual width, 0.6 m, has this scale. Smaller and bigger hatches have their own.
const CARRIED := [0.72, 1.1]
## What only a crane shifts is drawn this much bigger for every size above 2.
const HEAVIER := 0.35
const ALL_FUSES := 0xFF


class Bay:
	var place: Node3D
	var hatch: Node3D
	var faces: Vector3
	var size: float ## scale of the hatch and of what is in it
	var unit: Node3D
	var look := [] ## kind, maker and size of `unit`
	var inside: Array[Node3D] = [] ## what the cover hides
	var open := 0.0
	var open_to := 0.0
	var out := 0.0
	var out_to := 0.0
	var fuses := -1
	var lamp := ""


class Loose:
	var node: Node3D
	var look := []
	var size: float
	var held := -2 ## by whom, -1 by nobody
	var at := Vector3.INF
	var kind := ""
	var fresh := false ## has just come out of a bay, whose own unit is still to be seen


var ui: UiRoot
var entities: Node3D
var bays: Dictionary[String, Bay] = {}
var loose: Dictionary[int, Loose] = {}
var _model: ShipModel
var _root: Node3D
var _said := {}
var _moving: Array[Bay] = []
var _wait := 0.0
var _job := ""


func _init(root: UiRoot, all: Node3D) -> void:
	ui = root
	entities = all


func _process(dt: float) -> void:
	var c: Dictionary = ui.state.combat if ui.state.connected else {}
	_wait -= dt
	if _wait <= 0.0 and not is_same(c, _said):
		_wait = READ
		show_state(c)
	if _root != null and is_instance_valid(_root) and _root.visible != _model.is_aboard():
		_root.visible = _model.is_aboard()
	if not _moving.is_empty():
		step(dt)


## Takes what the game says about the ship we are in: `UiState.combat`.
func show_state(c: Dictionary) -> void:
	_said = c
	var model: ShipModel = entities.ships.get(c.get("ship", -1)) if c.has("bays") else null
	if model != _model or not is_instance_valid(_root):
		_board(model)
	if model == null:
		return
	var job: String = c["doing"]["text"] if c.get("doing") != null else ""
	var left: float = c["doing"]["left"] if job != "" else 0.0
	_show_loose(c["loose"], false)
	for b: Dictionary in c["bays"]:
		if b["hatch"] != null:
			_show_bay(b, c["loose"], job, left)
	_show_loose(c["loose"], true)
	_job = job


func _board(model: ShipModel) -> void:
	if is_instance_valid(_root):
		_root.queue_free()
	for l: Loose in loose.values():
		if is_instance_valid(l.node):
			l.node.queue_free()
	entities.units.clear()
	bays.clear()
	loose.clear()
	_moving.clear()
	_model = model
	_root = null
	if model == null:
		return
	_root = Node3D.new()
	_root.name = "Engineering"
	_root.visible = model.is_aboard()
	model.add_child(_root)


## The maker of a ship, as its units name theirs, or nobody.
static func maker_of(model: ShipModel) -> String:
	for m: String in UnitLook.MAKERS:
		if String(model.data.raw.get("maker", "")).begins_with(m):
			return m
	return ""


## Where a hatch is, in the ship's axes: +Z out of it and +Y up. A lid on a low top says itself where its upper edge is.
static func placed(h: Dictionary) -> Transform3D:
	var n: Vector3 = h["faces"]
	var up := Vector3.UP - n * n.y
	if n.y > 0.9:
		up = h["up"]
	up = up.normalized()
	return Transform3D(Basis(up.cross(n), up, n), h["at"])


# ---------------------------------------------------------------- hatches

func _new_bay(b: Dictionary) -> Bay:
	var h: Dictionary = b["hatch"]
	var bay := Bay.new()
	bay.faces = h["faces"]
	bay.size = h["wide"] / 0.6
	bay.place = Node3D.new()
	bay.place.name = b["kind"]
	bay.place.transform = placed(h)
	var maker := maker_of(_model)
	bay.hatch = UnitLook.hatch(maker)
	bay.hatch.scale = Vector3.ONE * bay.size
	bay.place.add_child(bay.hatch)
	if h.get("deep", 0.0) > 0.0:
		bay.place.add_child(UnitLook.housing(maker, h["wide"], h["wide"] * 0.75, h["deep"], h.get("foot", 0.0)))
	for i in 8:
		bay.inside.append(bay.hatch.find_child("fuse_%d" % (i + 1), true, false))
	bay.inside.append(bay.hatch.find_child("mouth", true, false))
	_root.add_child(bay.place)
	_light(bay.place)
	return bay


func _show_bay(b: Dictionary, units: Array, job: String, left: float) -> void:
	var kind: String = b["kind"]
	var new := not bays.has(kind)
	if new:
		bays[kind] = _new_bay(b)
	var bay := bays[kind]
	# What is or is about to be in it.
	var part := b
	var to := 1.0 if b["out"] else 0.0
	var mine := job.ends_with(String(b["name"]).to_lower())
	if mine and job.begins_with("Pull out"):
		to = 1.0 if left < SLIDE else LOOSENED
	elif mine and job.begins_with("Fit") and b["out"] and left < SLIDE:
		for u: Dictionary in units:
			if u["mine"] and u["kind"] == kind:
				part = u
				to = 0.0
	var p: Dictionary = part["part"]
	var look := [kind, p["maker"], int(p["size"])]
	if (not b["out"] or to < 1.0) and look != bay.look:
		if bay.unit != null:
			bay.unit.free()
		bay.unit = UnitLook.unit(kind, look[1], look[2])
		bay.hatch.add_child(bay.unit)
		_light(bay.unit)
		bay.look = look
		_slide(bay)
	if bay.unit != null and (not b["out"] or to < 1.0):
		_wear(bay.unit, part)
	if bay.fuses != int(b["fuses"]):
		var more := _count(b["fuses"]) > _count(bay.fuses)
		for i in 8:
			var good := int(b["fuses"]) >> i & 1
			if bay.fuses < 0 or good != bay.fuses >> i & 1:
				UnitLook.set_fuse(bay.hatch, i + 1, good == 1)
		if bay.fuses >= 0 and more and not _job.begins_with("Swap"): # the player's own are heard already
			_sound("cabin/fuse_in", bay)
		bay.fuses = int(b["fuses"])
	var lamp := lamp_of(b)
	if lamp != bay.lamp:
		bay.lamp = lamp
		UnitLook.set_lamp(bay.hatch, lamp)
	var open := 1.0 if b["open"] else 0.0
	if new:
		bay.open = open
		bay.open_to = open
		bay.out = to
		bay.out_to = to
		_swing(bay)
		_slide(bay)
		return
	if open != bay.open_to:
		bay.open_to = open
		if open > 0.5:
			_sound("cabin/drawer_open", bay, -1.0)
			_sound("crate/unstrap", bay, -8.0)
		else:
			_sound("crate/set", bay, -3.0)
	if to != bay.out_to:
		if to == 1.0:
			_sound("crate/lift", bay)
			_sound("knock/hull", bay, -12.0)
		elif to == 0.0 and bay.out > 0.5:
			_sound("cabin/breech", bay, -5.0)
		bay.out_to = to
	if (bay.open != bay.open_to or bay.out != bay.out_to) and not bay in _moving:
		_moving.append(bay)


## What the lamp beside the hatch says: an empty or dead bay, one that needs somebody, or all is well.
static func lamp_of(b: Dictionary) -> String:
	if b["out"] or b["health"] <= 0.0 or int(b["fuses"]) == 0 or b["tone"] == "danger":
		return "danger"
	return "attention" if b["health"] < 0.6 or b.get("spent", false) or int(b["fuses"]) != ALL_FUSES or b["tone"] == "attention" else "good"


static func _count(bits: int) -> int:
	var n := 0
	for i in 8:
		n += bits >> i & 1
	return n


## Moves covers and units on. Only those on their way are looked at.
func step(dt: float) -> void:
	for i in range(_moving.size() - 1, -1, -1):
		var bay := _moving[i]
		if bay.open != bay.open_to:
			bay.open = move_toward(bay.open, bay.open_to, dt / SWING)
			_swing(bay)
		if bay.out != bay.out_to:
			bay.out = move_toward(bay.out, bay.out_to, dt / SLIDE)
			_slide(bay)
		if bay.open == bay.open_to and bay.out == bay.out_to:
			_moving.remove_at(i)
			for l: Loose in loose.values():
				if l.kind == bay.place.name and l.held != -2 and is_instance_valid(l.node):
					l.fresh = false
					l.node.visible = true


func _swing(bay: Bay) -> void:
	UnitLook.set_open(bay.hatch, smoothstep(0.0, 1.0, bay.open))
	for n in bay.inside:
		n.visible = bay.open > 0.0
	if bay.unit != null:
		bay.unit.visible = bay.open > 0.0 and bay.out < 1.0


func _slide(bay: Bay) -> void:
	var there := bay.unit != null and bay.out < 1.0
	UnitLook.slide(bay.hatch, bay.unit if there else null, UnitLook.DEEP * smoothstep(0.0, 1.0, bay.out))
	if bay.unit != null:
		bay.unit.visible = there and bay.open > 0.0
		UnitLook.tuck(bay.unit, bay.out <= LOOSENED)


# ---------------------------------------------------------------- loose units

## First the nodes that are gone (`put` false), so that a bay can take theirs over; then all the others.
func _show_loose(rows: Array, put: bool) -> void:
	if not put:
		var here := {}
		for u: Dictionary in rows:
			here[int(u["id"])] = true
		for id: int in loose.keys():
			if not here.has(id):
				_forget(id)
		return
	for u: Dictionary in rows:
		_show_unit(u)


func _forget(id: int) -> void:
	if is_instance_valid(loose[id].node):
		loose[id].node.queue_free()
	loose.erase(id)
	for carry: int in entities.units.keys():
		if not is_instance_valid(entities.units[carry]) or entities.units[carry].is_queued_for_deletion():
			entities.units.erase(carry)


func _show_unit(u: Dictionary) -> void:
	var id := int(u["id"])
	var p: Dictionary = u["part"]
	var look := [u["kind"], p["maker"], int(p["size"])]
	var held := int(u["held"]) if u["held"] != null else -1
	var l: Loose = loose.get(id)
	if l == null or l.look != look or not is_instance_valid(l.node): # its carrier went, and it with them
		if l != null:
			_forget(id)
		l = Loose.new()
		l.look = look
		l.kind = u["kind"]
		l.fresh = true
		l.size = size_of(u, bays.get(u["kind"]))
		l.node = UnitLook.unit(look[0], look[1], look[2])
		l.node.name = "Unit%d" % id
		loose[id] = l
	_wear(l.node, u)
	if l.held != held or (held < 0 and l.at != u["at"]):
		_lay(l, u, held)
	# Not seen twice while the same unit moves in its bay.
	var bay: Bay = bays.get(l.kind)
	var moving := bay != null and bay in _moving and bay.out < 1.0
	var twice := moving and (l.fresh if bay.out_to == 1.0 else l.held >= 0 and bool(u["mine"]))
	l.fresh = l.fresh and twice
	l.node.visible = l.held != -2 and not twice


## In its carrier's hands, or on the deck.
func _lay(l: Loose, u: Dictionary, held: int) -> void:
	var rig: Node3D = entities.people.get(held) if held >= 0 else null
	var up: Node3D = rig if rig != null else _root
	var carry := int(u["carry"])
	var turn := INF # keeps facing the way it was held
	if rig == null and l.held >= 0 and l.node.is_inside_tree():
		var out := (_root.global_basis.inverse() * l.node.global_basis.z)
		turn = atan2(out.x, out.z)
	if l.node.get_parent() != up:
		if l.node.get_parent() != null:
			l.node.get_parent().remove_child(l.node)
		up.add_child(l.node)
		_light(l.node)
	if rig != null:
		l.node.transform = Transform3D(Basis().scaled(Vector3.ONE * l.size), IN_HANDS)
		entities.units[carry] = l.node
		if l.held == -1:
			_sound_at("crate/lift", rig.global_position)
	else:
		entities.units.erase(carry)
		if turn == INF:
			turn = _facing(l, u)
		var basis := Basis(Vector3.UP, turn)
		# Its middle on the spot, and its underside on the deck.
		l.node.transform = Transform3D(basis.scaled(Vector3.ONE * l.size), u["at"] + Vector3(0, 0.17 * l.size, 0) + basis.z * 0.185 * l.size)
		if l.held >= 0:
			_sound_at("crate/set", l.node.global_position, 2.0)
	l.held = held if rig != null or held < 0 else -2 # look again for somebody who is not here yet
	l.at = u["at"]


## One that nobody here put down: with its front away from the hatch it came out of, a little askew.
func _facing(l: Loose, u: Dictionary) -> float:
	var askew := fposmod(int(u["id"]) * 0.618, 1.0) * 0.5 - 0.25
	var bay: Bay = bays.get(l.kind)
	if bay == null:
		return askew
	var out := bay.faces
	if absf(out.y) > 0.9:
		out = -bay.place.basis.y
	return atan2(out.x, out.z) + askew


## As big as in the hatch it is made for. What only a dock can shift is bigger the bigger its size.
static func size_of(u: Dictionary, bay: Bay) -> float:
	if u["part"]["heavy"]:
		return 1.0 + HEAVIER * maxf(int(u["part"]["size"]) - 2, 1)
	return clampf(bay.size if bay != null else 1.0, CARRIED[0], CARRIED[1])


# ---------------------------------------------------------------- shared

static func _wear(unit: Node3D, about: Dictionary) -> void:
	var now := [snappedf(about["health"], 0.01), about["patched"]]
	if unit.get_meta(&"worn", []) != now:
		unit.set_meta(&"worn", now)
		UnitLook.set_state(unit, about["health"], about["patched"])


## On the rooms' lamps, and out of the picture from far off.
static func _light(node: Node3D) -> void:
	ShipModel.light_inside(node, true)
	for g: GeometryInstance3D in node.find_children("*", "GeometryInstance3D", true, false):
		var small := g.name.begins_with("words") or g.name.begins_with("fuse_") or g.name == &"lamp"
		g.visibility_range_end = FAR_SMALL if small else FAR
		if small:
			g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _sound(id: String, bay: Bay, louder := 0.0) -> void:
	_sound_at(id, bay.place.global_position, louder)


func _sound_at(id: String, at: Vector3, louder := 0.0) -> void:
	var director := AudioDirector.current
	if director == null or not _model.is_aboard():
		return
	# Where there is no air it is heard only faintly, through gloves and deck.
	director.play_at(id, at, louder + AudioMix.to_db(maxf(AudioMix.air_gain(director.air_here), 0.06)))
