extends SceneTree
## Pictures of battle damage on real ship models, outside and in, without a server.
##
##   xvfb-run -a godot --path client --resolution 1280x720 -s res://combat/tests/pictures.gd -- --to=/tmp/damage [--ships=tern,stray]
##
## For each ship: fresh hits and old ones from two sides, then a wreck. For the Tern, a room on fire.

class Stage:
	extends Node3D
	var ships: Dictionary[int, ShipModel] = {}

var to := "/tmp/damage"
var names: PackedStringArray = ["tern", "stray", "magpie"]
var stage := Stage.new()
var cam := Camera3D.new()
var fight: Node3D # CombatRoot, which names Game and so can only be loaded once that is there


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--to="): to = a.trim_prefix("--to=")
		if a.begins_with("--ships="): names = a.trim_prefix("--ships=").split(",")
	DirAccess.make_dir_recursive_absolute(to)
	RenderingServer.render_loop_enabled = false # drawing is slow where there is no graphics card
	_run.call_deferred()


func _run() -> void:
	root.add_child(stage)
	root.add_child(cam)
	cam.make_current()
	cam.far = 5000.0
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-35, 40, 0)
	sun.light_energy = 1.6
	root.add_child(sun)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.01, 0.012, 0.02)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.4, 0.45, 0.6)
	env.environment.ambient_light_energy = 0.25
	env.environment.glow_enabled = true
	root.add_child(env)
	fight = load("res://combat/combat_root.gd").new(null, stage)
	fight._edge = ShaderMaterial.new()
	root.add_child(fight)
	fight.set_process(false)
	fight.sparks.set_process(false) # stepped by hand below, or a slow frame would age it all away
	for n in names:
		await _ship(n)
	quit()


func _ship(called: String) -> void:
	var model := ShipModel.create(called)
	stage.add_child(model)
	stage.ships = {1: model}
	var size: float = model.data.length
	for g in model.light_groups():
		model.set_lights(g, g != ShipModel.ALARM)
	var box := AABB()
	for m: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		box = box.merge(m.global_transform * m.get_aabb())
	var half := box.size / 2.0
	var marks := []
	var dice := RandomNumberGenerator.new()
	dice.seed = 3
	for i in 14:
		var axis: int = [0, 1, 2, 0, 1][i % 5]
		var at := Vector3(dice.randf_range(-0.7, 0.7), dice.randf_range(-0.6, 0.6), dice.randf_range(-0.8, 0.8))
		at[axis] = 1.0 if dice.randf() < 0.6 else -1.0
		var out := Vector3.ZERO
		out[axis] = at[axis]
		marks.append({"at": box.get_center() + at * half, "out": out, "deep": half[axis], "size": dice.randf_range(1.0, 4.0)})
	fight.state = _state(1.0)
	fight._looks[1] = {"hull": 0.9, "marks": marks.slice(0, 10), "new": true}
	fight._put_scars()
	var scars: CombatScars = model.get_node("Scars")
	fight._looks[1] = {"hull": 0.6, "marks": marks, "new": true}
	fight._put_scars()
	await _shoot(called + "_right", box.get_center() + Vector3(0.5, 0.25, -0.32) * size, box.get_center(), 12)
	for m in scars.marks: m["hot"] = 0.001
	await _shoot(called + "_left_old", box.get_center() + Vector3(-0.42, 0.2, 0.4) * size, box.get_center(), 12)
	fight.state = _state(0.0)
	fight._looks[1]["hull"] = 0.0
	await _shoot(called + "_wreck", box.get_center() + Vector3(0.42, 0.26, 0.42) * size, box.get_center(), 90)
	if called == "tern":
		fight.sparks.clear()
		model.set_aboard(true)
		await _shoot(called + "_hold_fire", Vector3(1.4, -0.5, -9.6), Vector3(-0.4, -1.3, -2.0), 90)
		await _shoot(called + "_galley", Vector3(1.8, 2.0, -3.8), Vector3(-2.0, 1.0, -1.0), 90)
	model.queue_free()
	fight.sparks.clear()
	fight._dead.clear()
	await process_frame


func _state(hull: float) -> Dictionary:
	return {
		"ship": 1, "status": "Working" if hull > 0.0 else "Disabled", "contacts": [{"id": 1, "status": "Working" if hull > 0.0 else "Disabled"}],
		"rooms": [
			{"at": Vector3(0, -0.97, -4.1), "half": Vector3(2.56, 1.07, 6.4), "fire": 0.7, "air": 0.8, "smoke": 0.5, "breach": false},
			{"at": Vector3(0, 1.4, -2.7), "half": Vector3(2.6, 1.15, 1.5), "fire": 0.0, "air": 0.8, "smoke": 0.2, "breach": true}],
	}


func _shoot(called: String, from: Vector3, at: Vector3, frames: int) -> void:
	cam.look_at_from_position(from, at)
	for i in frames:
		fight._wrecks(1.0 / 30.0)
		fight._rooms(1.0 / 30.0)
		fight.sparks._process(1.0 / 30.0)
	RenderingServer.render_loop_enabled = true
	for i in 6:
		await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("%s/%s.png" % [to, called])
	RenderingServer.render_loop_enabled = false
	print("saved %s with %d flashes, %d streaks, %d puffs" % [called, fight.sparks.flashes.size(), fight.sparks.dashes.size(), fight.sparks.puffs.size()])
