## godot --headless --path client -s res://gear/tests/slate_strap_test.gd
## The wrist slate on the game's own people, in every kind of clothes: its straps lie on what is worn, with nothing
## poking through them and no gap under them, and its cradle sits on the arm, whatever the arm does.
extends SceneTree

const STEP := 1.0 / 60
## Metres that anything may come out over a strap, and that a strap may stand off, its own thickness of 3 mm included.
const POKE := 0.0005
const GAP := 0.008
## How far under the joint the cradle's underside is, and how far off that what it lies on may be.
const RISE := 0.017
const OFF := 0.0025
## The middle of the cradle is this far from its joint, towards the reader.
const BACK := 0.072
const WAYS := 24
const WORN: Array[String] = ["none", "dray_light", "dray_medium", "dray_heavy", "ostrell_medium", "ostrell_heavy", "ostrell_powered", "harrow_light", "harrow_heavy", "reefwright_medium", "reefwright_heavy", "calloway_light", "calloway_heavy", "jacket_instructor", "jacket_flight_school"]
## What the person does: speed, stance, whether the slate is being read.
const MOTIONS := {
	"standing": [0.0, 0, false], "reading": [0.0, 0, true], "walking": [1.4, 0, false], "running": [4.5, 0, false],
	"crouching": [0.9, 1, false], "floating": [0.3, 5, false], "sitting": [0.0, 6, false]}

var _wrong := 0
var _measured := 0


func _initialize() -> void:
	await process_frame
	for body: String in BodyFit.PEOPLE:
		for worn: String in WORN:
			_person(body, worn)
			await process_frame
	print("slate straps: %d poses, %d wrong" % [_measured, _wrong])
	quit(1 if _wrong or _measured == 0 else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _person(body: String, worn: String) -> void:
	var rig := PersonRig.new()
	rig.auto_update = false
	rig.always_animate = true
	root.add_child(rig)
	rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/suit_dray_%s.glb" % body, false)
	var skeleton := rig.get_skeleton()
	var straps := SlateStraps.make(rig)
	rig.cradle_mount().add_child(straps)
	rig.advance(STEP)
	straps.step()
	# A full hall once spent a fifth of its draws on slates too small to see.
	for part: GeometryInstance3D in straps.parts():
		_check(part.visibility_range_end == SlateStraps.NEAR, "%s: %s is drawn however far off" % [body, part.name])
	var bare := _length(rig)
	# Dressed after the slate went on, so that the straps have to notice.
	if worn.begins_with("jacket"):
		EarnedLooks.wear(skeleton, body, [worn], "jacket")
		EarnedLooks.trim_suit(rig, body, true)
		rig.set_covered(PackedStringArray(["plates"]))
	elif worn != "none":
		var w := worn.split("_")
		rig.set_covered(PackedStringArray(["plates", "pack"]))
		SuitLook.dress(rig, w[0])
		ArmourModel.wear(skeleton, ArmourModel.BONES, w[0], w[1], "arms", [], 0.2, 0.05, body)
	rig.advance(STEP)
	_check(straps.step() or worn == "none", "%s on %s: the straps do not notice" % [worn, body])
	if worn.ends_with("powered"):
		_check(_length(rig) > bare + 0.03, "%s on %s: the straps are no longer" % [worn, body])
	var cloth := _cloth(rig, skeleton, straps)
	var t := 0.0
	for motion: String in MOTIONS:
		var how: Array = MOTIONS[motion]
		rig.set_reading(how[2])
		for i in 100:
			t += STEP
			var vel := Vector3(0, 0, -how[0])
			rig.set_motion(vel * t, Basis.IDENTITY, vel, how[1], 0.0, 0.0)
			rig.advance(STEP)
			if i >= 60 and i % 9 == 0:
				skeleton.force_update_all_bone_transforms()
				straps.step()
				_measure("%s on %s, %s" % [worn, body, motion], rig, skeleton, straps, cloth)
	rig.free()


func _length(rig: PersonRig) -> float:
	var out := 0.0
	for ring: PackedVector3Array in rig.slate_straps():
		for i in ring.size():
			out += ring[i].distance_to(ring[i - 1])
	return out


## What is worn on the left forearm: points close together along every edge, at rest, with what each follows.
func _cloth(rig: PersonRig, skeleton: Skeleton3D, straps: SlateStraps) -> Array:
	var mine := straps.parts()
	var elbow := skeleton.get_bone_global_rest(skeleton.find_bone("lowerarm_l")).origin
	var wrist := skeleton.get_bone_global_rest(skeleton.find_bone("hand_l")).origin
	var axis := (wrist - elbow).normalized()
	var out := []
	for m: MeshInstance3D in skeleton.find_children("*", "MeshInstance3D", true, false):
		if m in mine or not m.is_visible_in_tree() or "_lod" in m.name or m.is_queued_for_deletion():
			continue
		var held := m.get_parent()
		while held != skeleton and not held is BoneAttachment3D:
			held = held.get_parent()
		if held is BoneAttachment3D and held.bone_name not in ["lowerarm_l", "hand_l"]:
			continue
		var bones: Array[int] = []
		var binds: Array[Transform3D] = []
		var place := Transform3D.IDENTITY
		if held is BoneAttachment3D:
			bones = [skeleton.find_bone(held.bone_name)]
			binds = [(held.global_transform.affine_inverse() * m.global_transform)]
			place = skeleton.get_bone_global_rest(bones[0]) * binds[0]
		else:
			for b in m.skin.get_bind_count():
				var bone := m.skin.get_bind_bone(b)
				bones.append(bone if bone >= 0 else skeleton.find_bone(m.skin.get_bind_name(b)))
				binds.append(m.skin.get_bind_pose(b))
		for s in m.mesh.get_surface_count():
			var arrays := m.mesh.surface_get_arrays(s)
			var at: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] else PackedInt32Array(range(at.size()))
			var skinned: bool = not held is BoneAttachment3D
			var each: int = arrays[Mesh.ARRAY_BONES].size() / at.size() if skinned else 0
			var near := PackedByteArray()
			near.resize(at.size())
			for v in at.size():
				var arm := 0.0 if skinned else 1.0
				for k in range(v * each, v * each + each):
					if skeleton.get_bone_name(bones[arrays[Mesh.ARRAY_BONES][k]]) in ["lowerarm_l", "hand_l"]:
						arm += arrays[Mesh.ARRAY_WEIGHTS][k]
				near[v] = 1 if arm > 0.5 else 0
			for e in index.size():
				var a := index[e]
				var b := index[e + 1 if e % 3 < 2 else e - 2]
				if a > b or not near[a] or not near[b]:
					continue
				var steps := maxi(1, ceili(at[a].distance_to(at[b]) / 0.006))
				for i in steps + 1:
					var f := i / float(steps)
					var p := place * at[a].lerp(at[b], f)
					var pulls := []
					for end: Array in [[a, 1.0 - f], [b, f]]:
						if not skinned:
							pulls.append([bones[0], binds[0] * at[end[0]] * end[1], end[1]])
						for k in range(end[0] * each, end[0] * each + each):
							var w: float = arrays[Mesh.ARRAY_WEIGHTS][k] * end[1]
							if w > 0.0:
								var bone: int = arrays[Mesh.ARRAY_BONES][k]
								pulls.append([bones[bone], binds[bone] * at[end[0]] * w, w])
					out.append([(p - elbow).dot(axis), pulls])
	# One each in little cells would do, but the furthest out must stay: keep all that a strap or the cradle can touch.
	var reach := []
	for ring: PackedVector3Array in rig.slate_straps():
		reach.append((ring[0] - elbow).dot(axis))
	return out.filter(func(p: Array) -> bool: return p[0] > reach[0] - 0.02 and p[0] < reach[1] + 0.02).map(func(p: Array) -> Array: return [p[0] - reach[0], p[0] - reach[1], p[1]])


func _measure(name: String, rig: PersonRig, skeleton: Skeleton3D, straps: SlateStraps, cloth: Array) -> void:
	_measured += 1
	var poses: Array[Transform3D] = []
	for b in skeleton.get_bone_count():
		poses.append(skeleton.get_bone_global_pose(b))
	var elbow := poses[skeleton.find_bone("lowerarm_l")].origin
	var axis := (poses[skeleton.find_bone("hand_l")].origin - elbow).normalized()
	var u := axis.cross(Vector3.FORWARD if absf(axis.z) < 0.8 else Vector3.UP).normalized()
	var v := axis.cross(u)
	var out: Array = [_none(), _none()]
	var seat := (skeleton.global_transform.affine_inverse() * rig.cradle_mount().global_transform).affine_inverse()
	var high := -INF
	for p: Array in cloth:
		var now := Vector3.ZERO
		for pull: Array in p[2]:
			var pose := poses[pull[0]]
			now += pose.basis * pull[1] + pose.origin * pull[2]
		for i in 2:
			if absf(p[i]) < SlateStraps.WIDTH * 0.5:
				_reach(out[i], now - elbow, u, v)
		var on := seat * now
		if absf(on.x) < 0.065 and absf(on.z - BACK) < 0.022:
			high = maxf(high, on.y)
	var worst := [-INF, -INF]
	var mesh := straps._round.mesh
	var skin := straps._round.skin
	var bands := [mesh.surface_get_arrays(0), mesh.surface_get_arrays(1 + straps._buckle.get_surface_count())]
	for i in 2:
		var arrays: Array = bands[i]
		var mine := _none()
		for k in arrays[Mesh.ARRAY_VERTEX].size():
			var now := Vector3.ZERO
			for j in 3:
				var w: float = arrays[Mesh.ARRAY_WEIGHTS][k * 4 + j]
				now += poses[skeleton.find_bone(skin.get_bind_name(j))] * skin.get_bind_pose(j) * arrays[Mesh.ARRAY_VERTEX][k] * w
			_reach(mine, now - elbow, u, v)
		for k in WAYS:
			worst[0] = maxf(worst[0], out[i][k] - mine[k])
			worst[1] = maxf(worst[1], mine[k] - out[i][k])
		if OS.has_environment("SAY"):
			var l := "ring %d " % i
			for k in WAYS: l += "%4.0f/%-3.0f" % [1000 * out[i][k], 1000 * (mine[k] - out[i][k])]
			print(l, name)
	if OS.has_environment("SAY"):
		print("%s: poke %.4f gap %.4f cradle %.4f" % [name, worst[0], worst[1], high])
	_check(worst[0] < POKE, "%s: something comes %.4f m out over a strap" % [name, worst[0]])
	_check(worst[1] < GAP, "%s: a strap stands %.4f m off" % [name, worst[1]])
	_check(absf(high + RISE) < OFF, "%s: the cradle is %.4f m off what it lies on" % [name, -RISE - high])


func _none() -> PackedFloat32Array:
	var out := PackedFloat32Array()
	out.resize(WAYS)
	out.fill(-INF)
	return out


## How far this reaches from the bone, each way round.
func _reach(out: PackedFloat32Array, p: Vector3, u: Vector3, v: Vector3) -> void:
	var x := p.dot(u)
	var y := p.dot(v)
	for k in WAYS:
		out[k] = maxf(out[k], x * cos(TAU * k / WAYS) + y * sin(TAU * k / WAYS))
