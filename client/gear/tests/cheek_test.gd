## godot --headless --path client -s res://gear/tests/cheek_test.gd
## Aiming, a stock lies along the cheek and never in it: every gun with a stock, on each of the game's own people.
extends SceneTree

const GUNS := ["ostrell_lr9", "ostrell_sg8", "harrow_breaker", "dray_no20", "cal_sporting", "cal_brace", "kettle_lever", "patch_choir", "volt_long44", "reef_fan"]
## Metres from a point of the gun inside the head to the nearest point of the skin. A cheek gives that much.
const DEEP := 0.007

var _wrong := 0


func _initialize() -> void:
	await process_frame
	for body: String in BodyFit.PEOPLE:
		_aim(body)
	print("cheek: %d guns on %d people, %d wrong" % [GUNS.size(), BodyFit.PEOPLE.size(), _wrong])
	quit(1 if _wrong else 0)


func _aim(body: String) -> void:
	var rig := PersonRig.new()
	rig.auto_update = false
	rig.always_animate = true
	root.add_child(rig)
	rig.set_ground_probe(func(from: Vector3, delta: Vector3) -> Dictionary:
		return {"position": Vector3(from.x, 0, from.z), "normal": Vector3.UP} if from.y >= 0 and from.y + delta.y <= 0 else {})
	rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/suit_dray_%s.glb" % body, false)
	var skeleton := rig.get_skeleton()
	var skin := _skin(skeleton)
	if skin.size() < 3000:
		_wrong += 1
		printerr("FAIL %s: only %d points of skin found" % [body, skin.size()])
		return
	var box := AABB(skin[0], Vector3.ZERO)
	for p in skin:
		box = box.expand(p)
	for id: String in GUNS:
		var gun := GunModel.new()
		rig.tool_mount().add_child(gun)
		gun.build(id)
		rig.set_gun(gun.to_local(gun.point("hand_left").global_position), gun.eye_shouldered(true, false), 1.0, 1.0)
		for i in 90:
			rig.set_motion(Vector3.ZERO, Basis.IDENTITY, Vector3.ZERO, 0, 0.0, 0.0)
			rig.advance(1.0 / 60)
		skeleton.force_update_all_bone_transforms()
		var head := (skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone("head"))).affine_inverse()
		var deep := 0.0
		for m: MeshInstance3D in gun.find_children("*", "MeshInstance3D", true, false):
			if m.is_visible_in_tree():
				deep = maxf(deep, _deepest(m.mesh, head * m.global_transform, skin, box))
		if deep > DEEP:
			_wrong += 1
			printerr("FAIL %s: %s is %.0f mm in the head" % [body, id, deep * 1000])
		gun.free()
	rig.free()


func _deepest(mesh: Mesh, place: Transform3D, skin: PackedVector3Array, box: AABB) -> float:
	var deep := 0.0
	if not (place * mesh.get_aabb()).intersects(box):
		return 0.0
	var seen := {}
	for v in mesh.get_faces():
		var p := place * v
		var near := Vector3i(p * 250)
		if not box.has_point(p) or seen.has(near):
			continue
		seen[near] = true
		var hits := 0
		var gap := 1.0
		for i in range(0, skin.size(), 3):
			gap = minf(gap, skin[i].distance_to(p))
			if absf(skin[i].y - p.y) < 0.05 and Geometry3D.ray_intersects_triangle(p, Vector3(0.9998, 0.013, 0.011), skin[i], skin[i + 1], skin[i + 2]) != null:
				hits += 1
		if hits % 2 == 1:
			deep = maxf(deep, gap)
	return deep


## The triangles of skin that go with the head, in the head's own space.
func _skin(skeleton: Skeleton3D) -> PackedVector3Array:
	var out := PackedVector3Array()
	for m: MeshInstance3D in skeleton.find_children("*", "MeshInstance3D", true, false):
		if m.skin == null:
			continue
		var bind := -1
		for k in m.skin.get_bind_count():
			if m.skin.get_bind_name(k) == "head" or m.skin.get_bind_bone(k) == skeleton.find_bone("head"):
				bind = k
		for s in m.mesh.get_surface_count():
			var look := m.mesh.surface_get_material(s)
			if bind < 0 or look == null or not look.resource_name.begins_with("skin"):
				continue
			var parts := m.mesh.surface_get_arrays(s)
			var at: PackedVector3Array = parts[Mesh.ARRAY_VERTEX]
			var bones: PackedInt32Array = parts[Mesh.ARRAY_BONES]
			var weights: PackedFloat32Array = parts[Mesh.ARRAY_WEIGHTS]
			var each := bones.size() / at.size()
			var to_head := m.skin.get_bind_pose(bind)
			var on_head := func(v: int) -> bool:
				var sum := 0.0
				for k in each:
					if bones[v * each + k] == bind:
						sum += weights[v * each + k]
				return sum > 0.6
			var points: PackedInt32Array = parts[Mesh.ARRAY_INDEX]
			for i in range(0, points.size(), 3):
				if on_head.call(points[i]) and on_head.call(points[i + 1]) and on_head.call(points[i + 2]):
					for k in 3:
						out.append(to_head * at[points[i + k]])
	return out
