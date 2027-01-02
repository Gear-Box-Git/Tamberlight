## Development only: writes where every part of armour goes on each of the game's people in the poses they are
## seen in, as the game itself moves them (PersonRig, ShoulderCap, KneeCap, HoseSwing). art/gear/check_posed.py
## reads it. godot --headless --path client -s res://gear/dev/posed.gd -- out.json [short]
extends SceneTree

const STEP := 1.0 / 60
const BODIES := ["body_m", "body_f", "body_m2", "body_f2"]
const POSES := ["stand", "walk_a", "walk_b", "run_a", "run_b", "crouch", "sit", "aim", "aim_up", "aim_down", "climb_a", "climb_b", "float"]
## What the check that runs with every landing looks at.
const SHORT_BODIES := ["body_m", "body_f2"]
const SHORT_POSES := ["stand", "run_a", "crouch", "aim"]
const SETS := ["harrow_light", "harrow_medium", "harrow_heavy", "ostrell_light", "ostrell_medium", "ostrell_heavy", "ostrell_powered",
	"reefwright_light", "reefwright_medium", "reefwright_heavy", "calloway_light", "calloway_medium", "calloway_heavy",
	"dray_light", "dray_medium", "dray_heavy"]
## The sets that reach furthest sideways at the shoulders, by HeadRoom.
const WIDEST_HELMET := "calloway_heavy"
const WIDEST_CHEST := "harrow_heavy"

var _short := false


func _initialize() -> void:
	await process_frame
	var args := OS.get_cmdline_user_args()
	_short = args.size() > 1
	var widths := _pack_widths()
	var out := {"widths": widths, "people": {}}
	for body: String in (SHORT_BODIES if _short else BODIES):
		out["people"][body] = await _person(body, widths)
	FileAccess.open(args[0], FileAccess.WRITE).store_string(JSON.stringify(out))
	quit()


## How wide each pack is, as the game tells the arms (PackStow.width).
func _pack_widths() -> Dictionary:
	var out := {}
	for set_name: String in SETS:
		var piece := (load("res://assets/gear/armour/%s_pack.glb" % set_name) as PackedScene).instantiate() as Node3D
		var node := piece.find_child("chest", true, false) as Node3D
		var box := AABB()
		for m: MeshInstance3D in node.find_children("*", "MeshInstance3D", true, false) + ([node] if node is MeshInstance3D else []):
			var at := Transform3D()
			var n: Node3D = m
			while n != node:
				at = n.transform * at
				n = n.get_parent()
			var b := at * m.get_aabb()
			box = b if box.size == Vector3.ZERO else box.merge(b)
		out[set_name] = snappedf(box.size.x, 0.02)
		piece.free()
	return out


func _person(body: String, widths: Dictionary) -> Dictionary:
	var rig := _rig(body)
	var skeleton := rig.get_skeleton()
	var out := {"place": {}, "poses": {}}
	for slot: String in ["", "helmet", "pack"]:
		out["place"][slot] = {}
		for part: String in ArmourModel.BONES:
			var bone := skeleton.find_bone(ArmourModel.BONES[part])
			var name: String = ArmourModel.BONES[part]
			if part.begins_with("shoulder"):
				var size: float = BodyFit.PEOPLE[body]["upper_arm"][0]
				out["place"][slot][part] = [part, _flat(Transform3D(Basis.from_scale(Vector3.ONE * size), Vector3.ZERO))]
			elif part.begins_with("knee"):
				out["place"][slot][part] = [part, _flat(Transform3D.IDENTITY)]
			elif part.begins_with("thigh"):
				out["place"][slot][part] = ["plate_" + part, _flat(Transform3D.IDENTITY)]
			else:
				out["place"][slot][part] = [name, _flat(skeleton.get_bone_global_rest(bone).affine_inverse() * ArmourModel.place(skeleton, ArmourModel.BONES, part, slot, body))]
	rig.free()
	await process_frame
	var distinct: Array = [0.0]
	for w: float in widths.values():
		if not distinct.has(w):
			distinct.append(w)
	for pose: String in (SHORT_POSES if _short else POSES):
		var one := await _pose(body, pose, 0.0)
		# Only a run takes a pack's width into account (animator.rs).
		one["wide"] = {}
		if pose.begins_with("run"):
			for w: float in distinct.slice(1):
				var other := await _pose(body, pose, w)
				var changed := {}
				for name: String in other["bones"]:
					if other["bones"][name] != one["bones"][name]:
						changed[name] = other["bones"][name]
				one["wide"][str(w)] = changed
		out["poses"][pose] = one
	return out


func _rig(body: String) -> PersonRig:
	var rig := PersonRig.new()
	rig.auto_update = false
	rig.always_animate = true
	root.add_child(rig)
	rig.set_ground_probe(func(from: Vector3, delta: Vector3) -> Dictionary:
		return {"position": Vector3(from.x, 0, from.z), "normal": Vector3.UP} if from.y >= 0 and from.y + delta.y <= 0 else {})
	rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/suit_dray_%s.glb" % body, true)
	return rig


## Puts a new person into one pose and reads them off.
func _pose(body: String, pose: String, width: float) -> Dictionary:
	var rig := _rig(body)
	rig.set_pack_width(width)
	var best := {}
	var most := [-INF] # a lambda keeps its own copy of a number
	var gait := pose.ends_with("_a") or pose.ends_with("_b")
	var skeleton := rig.get_skeleton()
	_move(rig, pose, 150 if gait else 90, func(frame: int) -> void:
		# The two ends of a stride or a climb: where one thigh or hand is furthest, then the other.
		if gait and frame > 60 and _score(skeleton, pose) > most[0]:
			most[0] = _score(skeleton, pose)
			best.assign(_read(body, skeleton)))
	if best.is_empty():
		best = _read(body, skeleton)
	rig.free()
	await process_frame
	return best


func _score(skeleton: Skeleton3D, pose: String) -> float:
	var side := "r" if pose.ends_with("_a") else "l"
	if pose.begins_with("climb"):
		return _origin(skeleton, "hand_" + side).y - _origin(skeleton, "pelvis").y
	return _origin(skeleton, "thigh_" + side).z - _origin(skeleton, "calf_" + side).z


## Moves someone as the game does until they are in `pose`, calling `each` after every frame.
func _move(rig: PersonRig, pose: String, frames: int, each: Callable) -> void:
	var skeleton := rig.get_skeleton()
	var vel := Vector3.ZERO
	var stance := 0
	var pitch := 0.0
	match pose:
		"walk_a", "walk_b": vel = Vector3.FORWARD * 1.5
		"run_a", "run_b": vel = Vector3.FORWARD * 4.5
		"crouch": stance = 1
		"sit": stance = 6
		"climb_a", "climb_b":
			stance = 3
			vel = Vector3.UP * 0.8
			rig.set_ladder(Vector3(0, 0, -0.35), Vector3.UP, Vector3.BACK, 20.0)
		"float": stance = 5
		"aim_up": pitch = 1.1
		"aim_down": pitch = -1.1
	if pose.begins_with("aim"):
		var gun := GunModel.new()
		rig.tool_mount().add_child(gun)
		gun.build("dray_no20")
		rig.set_gun(gun.to_local(gun.point("hand_left").global_position), gun.eye_shouldered(true, true), 1.0, 1.0)
	var at := Vector3.ZERO
	for i in frames:
		at += vel * STEP
		rig.set_motion(at, Basis.IDENTITY, vel, stance, 0.0, pitch)
		rig.advance(STEP)
		skeleton.force_update_all_bone_transforms()
		each.call(i)


func _origin(skeleton: Skeleton3D, bone: String) -> Vector3:
	return skeleton.get_bone_global_pose(skeleton.find_bone(bone)).origin


## What else may be on, as far as it moves the shoulder plates: nothing, each helmet (h:), each chest (c:), and
## each of those beside the widest of the other (b:chest:helmet), which pushes the plates furthest.
func _outfits() -> Array:
	var out: Array = [""]
	for set_name: String in SETS.filter(func(n: String) -> bool: return n != "ostrell_powered"):
		out.append_array(["h:" + set_name, "c:" + set_name, "b:%s:%s" % [set_name, WIDEST_HELMET], "b:%s:%s" % [WIDEST_CHEST, set_name]])
	out.append_array(["h:ostrell_powered", "c:ostrell_powered", "b:ostrell_powered:ostrell_powered"])
	return out


## How far each pack leans away from the belt of each chest plate: {chest: {pack: radians}}.
func _leans(skeleton: Skeleton3D, body: String) -> Dictionary:
	var packs := {}
	var held: Array[Node3D] = []
	for set_name: String in SETS:
		for h in _wear(skeleton, body, set_name, "pack"):
			held.append(h)
			if h.get_child(0) is PackRide:
				packs[set_name] = h.get_child(0)
	var out := {}
	for set_name: String in SETS:
		var chest := _wear(skeleton, body, set_name, "chest")
		out[set_name] = {}
		for pack: String in packs:
			packs[pack].step(1.0)
			out[set_name][pack] = snappedf(packs[pack].lean(), 0.0001)
		for h in chest:
			h.free()
	for h in held:
		h.free()
	return out


## Every bone, the knee plates, how the hoses give way, and the shoulder plates of every set beside every helmet.
func _read(body: String, skeleton: Skeleton3D) -> Dictionary:
	var bones := {}
	for i in skeleton.get_bone_count():
		bones[skeleton.get_bone_name(i)] = _flat(skeleton.get_bone_global_pose(i))
	var out := {"bones": bones}
	# Every helmet and chest is put on once, and then the plates are shown one outfit at a time.
	var worn: Array[Node3D] = []
	var rooms := {"": []}
	for slot: String in ["helmet", "chest"]:
		for set_name: String in SETS:
			var before := HeadRoom.of(skeleton).size()
			worn.append_array(_wear(skeleton, body, set_name, slot))
			rooms["%s:%s" % [slot[0], set_name]] = HeadRoom.of(skeleton).slice(before)
	for key: String in _outfits():
		if key.begins_with("b:"):
			rooms[key] = rooms["h:" + key.get_slice(":", 2)] + rooms["c:" + key.get_slice(":", 1)]
	var caps := {}
	var plain := {}
	for arms: String in SETS:
		var held := _wear(skeleton, body, arms, "arms")
		var own: Array[ShoulderCap] = []
		for h in held:
			if h.get_child(0) is ShoulderCap:
				own.append(h.get_child(0))
		var by := {}
		for key: String in _outfits():
			skeleton.set_meta(HeadRoom.NAME, rooms[key])
			for cap: ShoulderCap in own:
				var side := "shoulder_r" if skeleton.get_bone_name(cap._bone).ends_with("_r") else "shoulder_l"
				cap._new = true
				cap._rooms = []
				cap.step(1.0)
				var parent := skeleton.get_bone_global_pose(skeleton.get_bone_parent(cap._bone))
				var now := _flat(parent * cap.transform)
				if key == "":
					plain[side] = now
				else:
					if not by.has(key):
						by[key] = {}
					by[key][side] = now
		caps[arms] = by
		for h in held:
			h.free()
	# How each of Harrow's hoses gives way to the arms, and to each helmet.
	var hoses := {}
	for set_name: String in SETS.filter(func(n: String) -> bool: return n.begins_with("harrow")):
		hoses[set_name] = {}
		for h in _wear(skeleton, body, set_name, "pack"):
			for s in h.get_children():
				if s is HoseSwing:
					for key: String in _outfits().filter(func(k: String) -> bool: return not k.begins_with("c:")):
						var near: Array = rooms[key].filter(func(r: HeadRoom) -> bool: return not r.is_chest)
						hoses[set_name][key] = [0, 1].map(func(i: int) -> Array: return Array((s as HoseSwing).give_way(i, near)).map(func(v: Vector3) -> Array: return [snappedf(v.x, 0.0001), snappedf(v.y, 0.0001), snappedf(v.z, 0.0001)]))
			h.free()
	for h in worn:
		h.free()
	skeleton.remove_meta(HeadRoom.NAME)
	out["leans"] = _leans(skeleton, body)
	out["plain"] = plain
	out["caps"] = caps
	var legs := _wear(skeleton, body, "dray_medium", "legs")
	for h in legs:
		if h.get_child(0) is ThighPlate:
			var plate := h.get_child(0) as ThighPlate
			plate._follow()
			bones["plate_" + h.name.trim_prefix("legs_")] = _flat(skeleton.get_bone_global_pose(plate._bone) * plate.transform)
		if h.get_child(0) is KneeCap:
			var cap := h.get_child(0) as KneeCap
			cap._follow()
			var side := "knee_r" if cap._skeleton.get_bone_name(cap._bone).ends_with("_r") else "knee_l"
			var thigh := skeleton.get_bone_global_pose(skeleton.get_bone_parent(cap._bone))
			bones[side] = _flat(thigh * cap.transform)
	for h in legs:
		h.free()
	out["hose"] = hoses
	return out


func _wear(skeleton: Skeleton3D, body: String, set_name: String, slot: String) -> Array[Node3D]:
	var w := set_name.split("_")
	return ArmourModel.wear(skeleton, ArmourModel.BONES, w[0], w[1], slot, [], 0.2, 0.05, body)


func _same(a: Array, b: Array) -> bool:
	for i in 12:
		if absf(a[i] - b[i]) > 0.002:
			return false
	return true


static func _flat(t: Transform3D) -> Array:
	var b := t.basis
	var out := [b.x.x, b.y.x, b.z.x, t.origin.x, b.x.y, b.y.y, b.z.y, t.origin.y, b.x.z, b.y.z, b.z.z, t.origin.z]
	return out.map(func(v: float) -> float: return snappedf(v, 0.0001))
