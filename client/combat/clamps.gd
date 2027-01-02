class_name CombatClamps
extends Node3D
## Two ships held together: the arms between them, a work light on the way across, and the sparks and sound of a door being cut.
## Works for whoever sees them, in a ship or out in a suit.

const THICK := 0.09
const STEEL := Color(0.32, 0.33, 0.34)
## News of a cut comes more often than this while somebody is at it, seconds.
const FRESH := 1.2
const SPARK := 0.035

var root: Node3D # CombatRoot
## Four arms for each ship that is held.
var _arms: Dictionary[int, Array] = {}
var _spark := 0.0
var _saw: LoopLayer
## Shines on the two doors from between them.
var _lamps: Dictionary[int, OmniLight3D] = {}
## The glare of a cut.
var _glare := OmniLight3D.new()
var _soft := Soften.Glow.new() ## the glare with "Soften bright flashes"
var _mesh := CylinderMesh.new()
var _foot := CylinderMesh.new()


func _init() -> void:
	var steel := StandardMaterial3D.new()
	steel.albedo_color = STEEL
	steel.metallic = 0.7
	steel.roughness = 0.45
	for m: CylinderMesh in [_mesh, _foot]:
		m.material = steel
		m.radial_segments = 12
		m.rings = 0
	_mesh.top_radius = THICK
	_mesh.bottom_radius = THICK
	_mesh.height = 1.0
	_foot.top_radius = THICK * 2.2
	_foot.bottom_radius = THICK * 3.0
	_foot.height = 0.3
	_glare.light_color = Color(1.0, 0.82, 0.6)
	_glare.omni_range = 5.0
	_glare.visible = false
	add_child(_glare)


func on_news(e: Dictionary) -> void:
	var was: Dictionary = root.entities.prizes.get(e["ship"], {})
	root.entities.prizes[e["ship"]] = e
	if was.is_empty() and e["held"] == null:
		return
	var ours: int = root.state.get("ship", -1)
	if ours < 0 or not ours in [e["held"], was.get("held"), e["ship"]]:
		return
	if e["held"] != was.get("held"):
		var on: bool = e["held"] != null
		root.ui.state.notice.emit(("Clamped on to %s. Her door is across from your %s" % [e["name"], e["room"]] if e["room"] != null and ours == e["held"] else "Clamped on to %s" % e["name"]) if on else "%s is loose" % e["name"], "good" if on else "attention")
		if on and ours == e["held"] and e["locked"] and Game.has_preview("fight"):
			root.ui.state.notice.emit("Her crew are armed. Draw your gun before you go in", "attention")
		elif on and ours == e["held"] and not e["locked"] and not e["taken"] and was.is_empty():
			root.ui.state.notice.emit("Her crew let you in. Carry off what you like from her hold", "good")
		root._sound("ship/gear_lock" if on else "ship/gear_up_lock", Vector3.ZERO, ours)
	if was.get("locked", false) and not e["locked"] and not e["taken"]:
		root.ui.state.notice.emit(("Her crew are out of it. " if Game.has_preview("fight") else "Her crew have given up. ") + "Sit at her controls to take her, or carry off what is in her hold", "good")
	if e["taken"] and not was.get("taken", false):
		root.ui.state.notice.emit("%s is yours. Bring her to a port to sell her" % e["name"], "good")


func step(dt: float) -> void:
	var prizes: Dictionary = root.entities.prizes
	for id: int in _arms.keys():
		if prizes.get(id, {}).get("held") == null or not root.entities.ships.has(id):
			for a: Node3D in _arms[id]: a.queue_free()
			_arms.erase(id)
			_lamps[id].queue_free()
			_lamps.erase(id)
	if prizes.is_empty():
		_glare.visible = false
		return
	for id: int in prizes:
		var p: Dictionary = prizes[id]
		if p["held"] == null or p["arms"] == null or not root.entities.ships.has(id) or not root.entities.ships.has(p["held"]):
			continue
		if not _arms.has(id):
			_arms[id] = range(4).map(func(_i: int) -> Node3D: return _arm())
			_lamps[id] = _lamp()
		var by: Transform3D = root.entities.ships[p["held"]].global_transform
		var her: Transform3D = root.entities.ships[id].global_transform
		for i in 4:
			_reach(_arms[id][i], by * p["arms"][i][0], her * p["arms"][i][1])
		# On the top arms, so that nobody has it in their face.
		var a: Vector3 = by * (p["arms"][0][0] as Vector3).lerp(p["arms"][1][0], 0.5)
		var b: Vector3 = her * (p["arms"][0][1] as Vector3).lerp(p["arms"][1][1], 0.5)
		_lamps[id].global_position = (a + b) / 2.0
		_lamps[id].omni_range = a.distance_to(b) / 2.0 + 4.0
	_cuts(dt)


func _arm() -> Node3D:
	var arm := Node3D.new()
	for mesh: Mesh in [_mesh, _foot, _foot]:
		var part := MeshInstance3D.new()
		part.mesh = mesh
		arm.add_child(part)
	add_child(arm)
	return arm


func _lamp() -> OmniLight3D:
	var l := OmniLight3D.new()
	l.light_color = Color("ffe9c8")
	l.light_energy = 2.5
	l.shadow_enabled = true # or it shines through the hulls into the rooms
	add_child(l)
	return l


## Lays an arm from one place to another, with a foot on each hull.
static func _reach(arm: Node3D, from: Vector3, to: Vector3) -> void:
	var long := from.distance_to(to)
	if long < 0.01:
		return
	var y := (to - from) / long
	var x := (Vector3.RIGHT if absf(y.x) < 0.9 else Vector3.UP).cross(y).normalized()
	arm.global_transform = Transform3D(Basis(x, y, x.cross(y)), (from + to) / 2.0)
	arm.get_child(0).scale = Vector3(1, long, 1)
	arm.get_child(1).position = Vector3(0, -long / 2.0, 0)
	arm.get_child(2).transform = Transform3D(Basis(Vector3.RIGHT, PI), Vector3(0, long / 2.0, 0))


func _cuts(dt: float) -> void:
	_spark -= dt
	var heard := false
	_glare.visible = false
	var now := Time.get_ticks_msec() / 1000.0
	for id: int in root.entities.prizes:
		var model: ShipModel = root.entities.ships.get(id)
		if model == null:
			continue
		for d: Dictionary in model.data.doors:
			var key := "%d/cut_%s" % [id, d["name"]]
			var cut: Array = root.entities.locks.get(key, [])
			if cut.is_empty() or cut[0] >= 1.0 or now - cut[1] > FRESH:
				continue
			var at := model.global_transform * edge(d, cut[0])
			if _saw == null and AudioDirector.current != null and SoundBank.shared().has("tool/cutter"):
				_saw = LoopLayer.new(self, "tool/cutter", true)
			if _saw != null:
				_saw.player.global_position = at
				heard = true
			var out := (at - model.global_transform * Vector3(0, d["pos"].y, d["pos"].z)).normalized()
			_glare.visible = true
			_glare.global_position = at + out * 0.25
			if _spark > 0.0:
				continue
			if not Soften.on():
				_glare.light_energy = randf_range(1.5, 4.0)
			root.sparks.flash(at + out * 0.1, Vector3.ZERO, 0.06, randf_range(0.12, 0.3), CombatSparks.WHITE)
			for i in 1 if Soften.on() else 3:
				var way := (Vector3(randfn(0, 1), randfn(0, 1), randfn(0, 1)).normalized() * 0.8 + out).normalized()
				root.sparks.dash(at + out * 0.08, way * randf_range(1.5, 5.0), randf_range(0.2, 0.6), 0.09, 0.008, CombatSparks.ORANGE * (0.5 if Soften.on() else 1.0))
	if Soften.on():
		if _glare.visible:
			_soft.feed()
		_glare.light_energy = _soft.step(dt) * 0.9
		_glare.visible = _soft.level > 0.0
	if _spark <= 0.0:
		_spark = SPARK
	if _saw != null:
		_saw.to(1.0 if heard else 0.0, dt)
	if heard and AudioDirector.current != null:
		AudioDirector.current.describe("tool/cutter", _saw.player.global_position, SoundBank.shared().items["tool/cutter"]["gain"], true)


## The place on the edge of a door that a cut has come to, in the ship's axes: up one side, over and down.
static func edge(door: Dictionary, part: float) -> Vector3:
	var wide: float = door["size"][0]
	var high: float = door["size"][1]
	var way := part * 2.0 * (wide + high)
	var across: float
	var up: float
	if way < high:
		across = -wide / 2.0
		up = way
	elif way < high + wide:
		across = way - high - wide / 2.0
		up = high
	elif way < 2.0 * high + wide:
		across = wide / 2.0
		up = 2.0 * high + wide - way
	else:
		across = wide / 2.0 - (way - 2.0 * high - wide)
		up = 0.0
	return door["pos"] + Vector3(0, up, across)
