extends Node3D
## Starts the game, follows the player with the camera, and runs the automatic checks.
##   -- --smoke          fly the demo for a moment without a screen, then quit
##   -- --capture=PATH   save one picture, then quit

const CHASE := Vector3(14, 9, 34)

@onready var camera: Camera3D = $Camera


func _ready() -> void:
	Game.connected.connect(func(you: int) -> void: print("connected as ", you))
	Game.disconnected.connect(func(reason: String) -> void: print("disconnected: ", reason))
	Game.host_local("Pilot")
	for arg in OS.get_cmdline_user_args():
		if arg == "--smoke":
			_smoke()
		elif arg.begins_with("--capture="):
			_capture(arg.trim_prefix("--capture="))


func _process(_dt: float) -> void:
	var me := Game.local_state()
	if not me.has("id"):
		return
	var id: int = Game.ship_of(me["id"])
	var subject: Transform3D = Game.transform_of(id if id >= 0 else me["id"])
	camera.global_position = subject * CHASE
	camera.look_at(subject.origin, subject.basis.y)


func _smoke() -> void:
	var seen := {"states": 0, "reply": false}
	Game.state_changed.connect(func(_id: int, _state: Dictionary) -> void: seen["states"] += 1)
	Game.replied.connect(func(_seq: int, refusal: String) -> void: seen["reply"] = refusal.is_empty())
	await get_tree().create_timer(0.5).timeout
	var ship := Game.ship_of(Game.local_state()["id"])
	var before := Game.transform_of(ship).origin
	Game.set_pilot({"throttle": 0.4, "assists": {"cruise": true}})
	Game.request({"type": "Interact", "target": ship, "point": "door_ramp"})
	await get_tree().create_timer(2.0).timeout
	var moved := Game.transform_of(ship).origin.distance_to(before)
	var pilot: Dictionary = Game.local_state()["pilot"]
	var drawn: Node3D = $Entities.nodes[ship]
	var good: bool = moved > 1.0 and seen["states"] > 10 and seen["reply"] \
		and is_equal_approx(pilot["throttle"], 0.4) and pilot["assists"]["cruise"] \
		and drawn.global_position.is_equal_approx(Game.transform_of(ship).origin)
	print("ship moved %.1f m, %d states, reply %s" % [moved, seen["states"], seen["reply"]])
	print("SMOKE OK" if good else "SMOKE FAILED")
	get_tree().quit(0 if good else 1)


func _capture(path: String) -> void:
	for i in 12:
		await RenderingServer.frame_post_draw
	var problem := get_viewport().get_texture().get_image().save_png(path)
	print("CAPTURED ", path) if problem == OK else print("capture failed: ", problem)
	get_tree().quit(problem)
