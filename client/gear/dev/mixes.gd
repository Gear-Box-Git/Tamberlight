## Development only: a contact sheet of one person in a mix of armour, posed as the game poses them: from the
## front, back and both sides, then close at neck, shoulder, waist, knee and wrist.
## xvfb-run -a godot --path client -s res://gear/dev/mixes.gd -- out.png body pose mix [body pose mix ...]
## A mix is six sets in the order of ArmourModel.SLOTS, joined with +, or bare:dray (pressure suit) or skin:dray.
extends "res://gear/dev/posed.gd"

const CELL := Vector2i(270, 480)
const SHOT := preload("res://gear/dev/shot.gd")
const CLOSE := [["neck_01", 40.0], ["upperarm_r", 70.0], ["pelvis", 130.0], ["calf_r", 50.0], ["hand_r", 110.0]]


func _initialize() -> void:
	await process_frame
	var args := OS.get_cmdline_user_args()
	var rows := (args.size() - 1) / 3
	var sheet := Image.create(CELL.x * 9, CELL.y * rows, false, Image.FORMAT_RGB8)
	var studio = SHOT.new()
	var view: SubViewport = studio.call("_studio_in", CELL, root)
	var camera := view.get_node("Camera") as Camera3D
	camera.fov = 30
	view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	for row in rows:
		var body := args[1 + row * 3]
		var pose := args[2 + row * 3]
		var mix := args[3 + row * 3]
		var rig := await _posed(view, body, pose, mix)
		var skeleton := rig.get_skeleton()
		var middle := skeleton.global_transform * _origin(skeleton, "spine_02")
		for i in 9:
			var at := middle
			var far := 4.3
			var yaw: float = [0.0, 180.0, 90.0, -90.0, 0.0, 0.0, 0.0, 0.0, 0.0][i]
			if i >= 4:
				at = skeleton.global_transform * _origin(skeleton, CLOSE[i - 4][0])
				yaw = CLOSE[i - 4][1] - 90.0 if i != 4 else 40.0
				far = 1.5
			# The person faces -Z, so the front is seen from there.
			var from := Vector3(0, 0.18 if i >= 4 else 0.05, -1.0).normalized().rotated(Vector3.UP, deg_to_rad(yaw))
			camera.look_at_from_position(at + from * far, at)
			# One drawn frame for each shot: without a graphics card every frame costs seconds.
			view.render_target_update_mode = SubViewport.UPDATE_ONCE
			await RenderingServer.frame_post_draw
			var image := view.get_texture().get_image()
			image.convert(Image.FORMAT_RGB8)
			sheet.blit_rect(image, Rect2i(Vector2i.ZERO, CELL), Vector2i(i, row) * CELL)
		rig.free()
	sheet.save_png(args[0])
	quit()


func _posed(view: SubViewport, body: String, pose: String, mix: String) -> PersonRig:
	var gait := pose.ends_with("_a") or pose.ends_with("_b")
	var frames := 150 if gait else 90
	if gait:
		var trial := _dressed_rig(view, body, mix)
		var best := [-INF, 150]
		var bones := trial.get_skeleton()
		_move(trial, pose, frames, func(i: int) -> void:
			if i > 60 and _score(bones, pose) > best[0]:
				best[0] = _score(bones, pose)
				best[1] = i + 1)
		frames = best[1]
		trial.free()
		await process_frame
	var rig := _dressed_rig(view, body, mix)
	_move(rig, pose, frames, func(_i: int) -> void: pass)
	return rig


func _dressed_rig(view: SubViewport, body: String, mix: String) -> PersonRig:
	var rig := PersonRig.new()
	rig.auto_update = false
	rig.always_animate = true
	view.add_child(rig)
	rig.set_ground_probe(func(from: Vector3, delta: Vector3) -> Dictionary:
		return {"position": Vector3(from.x, 0, from.z), "normal": Vector3.UP} if from.y >= 0 and from.y + delta.y <= 0 else {})
	var suit := "" if mix.begins_with("skin:") else "res://assets/character/suit_dray_%s.glb" % body
	rig.set_look("res://assets/character/%s.glb" % body, suit, false)
	if mix.begins_with("skin:"):
		SuitLook.dress(rig, mix.get_slice(":", 1))
		return rig
	if mix.begins_with("bare:"):
		rig.set_covered(PackedStringArray(["plates", "pack", "helmet", "visor"]))
		SuitLook.dress(rig, mix.get_slice(":", 1))
		return rig
	rig.set_covered(PackedStringArray(["plates", "pack", "helmet", "visor", "boots"]))
	var sets := mix.split("+")
	SuitLook.dress(rig, sets[1].get_slice("_", 0))
	for i in 6:
		var of := sets[i].split("_")
		var held := ArmourModel.wear(rig.get_skeleton(), ArmourModel.BONES, of[0], of[1], ArmourModel.SLOTS[i], [], 0.3, 0.05, body)
		if i == 5:
			var stow := PackStow.new()
			rig.add_child(stow)
			stow.set_up(rig, held)
			rig.set_pack_width(stow.width())
	return rig
