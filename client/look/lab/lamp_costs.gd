extends SceneTree
## Lists every lamp that casts shadows in a fixed view, and what it draws each time anything moves in its light.
## Needs no graphics card or screen, and takes about half a minute.
##   godot --headless --fixed-fps 30 --path client -s res://look/lab/lamp_costs.gd -- view=hold level=ultra
## Triangles are of the full meshes, so more than is drawn. A point of light draws some things twice or more.


func _initialize() -> void:
	_run()


func _run() -> void:
	var arg := {"view": "hangar", "level": "high"}
	for a in OS.get_cmdline_user_args():
		arg[a.get_slice("=", 0)] = a.get_slice("=", 1)
	await process_frame
	UiSettings.shared().set_value("graphics", arg.level)
	var stage := SpeedViews.new()
	root.add_child(stage)
	var cam := Camera3D.new()
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	root.add_child(cam)
	cam.make_current()
	stage.build(arg.view)
	stage.show_view(arg.view, cam)
	for i in 90:  # people appear one a frame
		stage.run(0.0, 0.1, cam.global_position)
		await process_frame
	var casters := root.find_children("*", "GeometryInstance3D", true, false).filter(func(g: GeometryInstance3D) -> bool:
		return g.is_visible_in_tree() and g.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
	for l: Light3D in root.find_children("*", "Light3D", true, false):
		if l.shadow_enabled and l.is_visible_in_tree() and not l is DirectionalLight3D:
			print("%s at %s, reach %.0f m, %.0f m away: %s" % [l.get_class(), l.global_position.snapped(Vector3.ONE), ViewCount.reach_of(l),
				l.global_position.distance_to(cam.global_position), _drawn(l, casters, stage.ship)])
	OS.kill(OS.get_process_id())  # the world's threads can hold up a normal quit


func _drawn(l: Light3D, casters: Array, ship: ShipModel) -> String:
	var by := {}  # what -> [triangles, draws]
	var all := 0
	for g: GeometryInstance3D in casters:
		var box := g.global_transform * g.get_aabb()
		var near := l.global_position.clamp(box.position, box.end)
		if g.layers & l.shadow_caster_mask == 0 or near.distance_to(l.global_position) > ViewCount.reach_of(l):
			continue
		if l is SpotLight3D and (l.global_basis.inverse() * (box.get_center() - l.global_position)).z > box.size.length() * 0.5:
			continue  # behind it
		var mesh: Mesh = g.multimesh.mesh if g is MultiMeshInstance3D else g.mesh if g is MeshInstance3D else null
		if mesh == null:
			continue
		var triangles := 0
		for s in mesh.get_surface_count():
			var n := (mesh as ArrayMesh).surface_get_array_index_len(s) if mesh is ArrayMesh else 0
			triangles += (n if n > 0 else (mesh.surface_get_arrays(s)[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()) / 3
		if g is MultiMeshInstance3D:
			triangles *= g.multimesh.instance_count
		var path := String(g.get_path())
		var what := "people" if "PersonRig" in path else String(ship.get_path_to(g)).get_slice("/", 0) if ship.is_ancestor_of(g) else "the place"
		var was: Array = by.get(what, [0, 0])
		by[what] = [was[0] + triangles, was[1] + mesh.get_surface_count()]
		all += triangles
	var parts: Array[String] = []
	for what: String in by:
		parts.append("%s %d in %d draws" % [what, by[what][0], by[what][1]])
	return "%d triangles; %s" % [all, ", ".join(parts)]
