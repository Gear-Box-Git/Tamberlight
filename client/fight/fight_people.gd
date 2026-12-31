class_name FightPeople
extends Node
## Guns, armour and injuries on everybody in sight. It holds what the server last said about each
## person, and puts it on their rig as soon as they have one.

## The skeleton's bone for each part an armour piece is made of.
const DOWN := {"Up": 0, "Down": 1, "Pressing": 2, "Still": 3, "GivenUp": 0}
## Seconds to bring a gun up, for people whose hands we are not told about.
const RAISE := 0.35
const HANDS_UP := [Transform3D(Basis(Vector3.RIGHT, PI / 2), Vector3(-0.32, 1.78, -0.12)), Transform3D(Basis(Vector3.RIGHT, PI / 2), Vector3(0.32, 1.78, -0.12))]


class Someone:
	var body := "" ## which of the four people, for the fit of their armour
	var gun_id := ""
	var parts: Array[String] = []
	var spec := {}
	var hold := "Lowered"
	var pieces: Array = []
	var how := "Up"
	var wanted := false
	# What is on the rig now.
	var rig: PersonRig
	var gun: GunModel
	var worn: Array[Node3D] = []
	var hat: Array[Node3D] = []
	var raised := 0.0
	var aimed := 0.0
	var jolt := 0.0
	var sway := 0.0
	var layer := -1
	var hands_up := false


var _all: Dictionary[int, Someone] = {}
var _entities: Node3D
var _mine := {}


func _init(entities: Node3D) -> void:
	_entities = entities


# What the server says


func hold(id: int, gun: Variant, how_held: String) -> void:
	var s := _who(id)
	var name: String = gun[0] if gun != null else ""
	var parts: Array[String] = []
	if gun != null:
		parts.assign(gun[1])
	s.hold = how_held
	if name != s.gun_id or parts != s.parts:
		s.gun_id = name
		s.parts = parts
		s.spec = Game.gun(name, PackedStringArray(parts)) if name != "" else {}
		_drop_gun(s)


func wear(id: int, pieces: Array) -> void:
	var s := _who(id)
	s.pieces = pieces
	_undress(s)
	if s.rig != null:
		_dress(s)


func set_how(id: int, value: String) -> void:
	_who(id).how = value


func set_wanted(id: int, value: bool) -> void:
	_who(id).wanted = value


## The player's own gun follows their input, not the server's echo of it.
func mine(hold_now: String, hands: Dictionary, spec: Dictionary) -> void:
	_mine = {"hold": hold_now, "sway": hands["sway"], "aim_s": spec.get("aim_s", 0.3)}


func forget(id: int) -> void:
	_all.erase(id)


func forget_all() -> void:
	_all.clear()


func how(id: int) -> String:
	return _all[id].how if _all.has(id) else "Up"


func is_wanted(id: int) -> bool:
	return _all.has(id) and _all[id].wanted


func spec_of(id: int) -> Dictionary:
	return _all[id].spec if _all.has(id) else {}


func gun_of(id: int) -> GunModel:
	return _all[id].gun if _all.has(id) and is_instance_valid(_all[id].gun) else null


func aimed_of(id: int) -> float:
	return _all[id].aimed if _all.has(id) else 0.0


func jolt(id: int, degrees: float) -> void:
	_who(id).jolt += degrees


func gun_event(id: int, event: String, value: int) -> void:
	var g := gun_of(id)
	if g != null:
		g.show_event(event, value, spec_of(id).get("gap", 0.1))


## Where the shot leaves the gun, or the person's chest when they have none that can be seen.
func muzzle(id: int) -> Vector3:
	var g := gun_of(id)
	if g != null and g.is_visible_in_tree():
		return g.point("muzzle").global_position
	var t := Game.transform_of(id)
	return t * Vector3(0.12, 1.35, -0.4)


# Each frame


func step(dt: float, me: int, limbs: Array, camera: Camera3D) -> void:
	for id: int in _all:
		var s := _all[id]
		var rig: PersonRig = _entities.people.get(id)
		if rig != s.rig:
			_bare(s)
			s.rig = rig
			s.body = _entities.body_of(id)
			if rig != null:
				_dress(s)
		if rig == null:
			continue
		if s.gun == null and s.gun_id != "":
			s.gun = GunModel.new()
			rig.tool_mount().add_child(s.gun)
			s.gun.build(s.gun_id, s.parts)
			s.layer = -1
		_pose(s, dt, id == me)
		if id == me:
			# Limbs in the server's order: head, chest, left arm, right arm, left leg, right leg.
			rig.set_hurt(1.0 - limbs[4], 1.0 - limbs[5], 1.0 - limbs[2], 1.0 - limbs[3])
		var inside := id == me and camera.global_position.distance_to(rig.eye_transform().origin) < PersonCamera.HEAD_CLEAR
		for h in s.hat:
			h.visible = not inside
		if s.layer != rig.light_layer:
			s.layer = rig.light_layer
			_light(rig.tool_mount(), s.layer)
			for piece in s.worn:
				_light(piece, s.layer)


func _pose(s: Someone, dt: float, own: bool) -> void:
	s.rig.set_down(DOWN[s.how])
	var up := s.how == "GivenUp"
	if up:
		s.rig.set_hands(HANDS_UP[0], HANDS_UP[1])
	elif s.hands_up:
		s.rig.set_hands(null, null)
	s.hands_up = up
	if s.gun == null or s.how != "Up":
		s.rig.clear_gun()
		if s.gun != null:
			s.gun.visible = s.how != "GivenUp"
		s.raised = 0.0
		s.aimed = 0.0
		return
	s.gun.visible = s.rig.get_stance() != 3 # climbing: both hands are on the ladder
	var held: String = _mine.get("hold", "Lowered") if own else s.hold
	var aim_time: float = maxf(0.12, s.spec.get("aim_s", 0.3))
	s.raised = move_toward(s.raised, 0.0 if held == "Lowered" else 1.0, dt / RAISE)
	s.aimed = move_toward(s.aimed, 1.0 if held == "Aiming" else 0.0, dt / aim_time)
	s.jolt = lerpf(s.jolt, 0.0, 1.0 - exp(-dt / 0.06))
	var eye := s.gun.eye()
	# The sights wander about the eye, just as the server says they do, and a shot throws them up.
	var off: Vector2 = Game.sway(_mine.get("sway", 0.0)) if own else Vector2.ZERO
	var turn := Basis.from_euler(Vector3(deg_to_rad(off.y + s.jolt * 0.35), deg_to_rad(-off.x), 0))
	s.gun.transform = Transform3D(turn, eye - turn * eye + Vector3(0, 0, minf(s.jolt * 0.008, 0.05)))
	var left := s.gun.point("hand_left")
	s.rig.set_gun(s.gun.position + s.gun.basis * s.gun.to_local(left.global_position), eye, smoothstep(0, 1, s.raised), smoothstep(0, 1, s.aimed))


# On and off


func _who(id: int) -> Someone:
	if not _all.has(id):
		_all[id] = Someone.new()
	return _all[id]


func _dress(s: Someone) -> void:
	var skeleton := s.rig.get_skeleton()
	if skeleton == null:
		return
	for id: String in s.pieces:
		var w := id.split("_")
		# Suits worn under the armour have no model of their own.
		if w.size() != 3 or not w[2] in ArmourModel.SLOTS or not ResourceLoader.exists(ArmourModel.FILE % [w[0], w[1], w[2]]):
			continue
		var made := ArmourModel.wear(skeleton, ArmourModel.BONES, w[0], w[1], w[2], [], 0.2, 0.05, s.body)
		s.worn.append_array(made)
		if w[2] == "helmet":
			s.hat.append_array(made)
	s.layer = -1


func _undress(s: Someone) -> void:
	for n in s.worn:
		if is_instance_valid(n):
			n.queue_free()
	s.worn.clear()
	s.hat.clear()


func _drop_gun(s: Someone) -> void:
	if is_instance_valid(s.gun):
		s.gun.queue_free()
	s.gun = null
	s.raised = 0.0
	s.aimed = 0.0


func _bare(s: Someone) -> void:
	_undress(s)
	_drop_gun(s)


static func _light(of: Node, layer: int) -> void:
	for m: VisualInstance3D in of.find_children("*", "VisualInstance3D", true, false):
		m.layers = layer


## What someone left behind when they died.
static func pack() -> Node3D:
	var root := (load(ArmourModel.FILE % ["dray", "medium", "pack"]) as PackedScene).instantiate() as Node3D
	GearLook.dress(root, [], 0.4, 0.3)
	# The model hangs on a standing back. Lay it on the ground.
	var hold := Node3D.new()
	hold.add_child(root)
	root.transform = Transform3D(Basis(Vector3.RIGHT, -PI / 2), Vector3(0, 0.25, 1.3))
	return hold
