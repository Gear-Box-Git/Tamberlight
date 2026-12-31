extends Node3D
## Starts the game: puts up the interface, passes the controls on, and follows the player with
## the camera. Also runs the automatic checks.
##   -- --smoke          start a world, fly for a moment without a screen, then quit
##   -- --capture=PATH   start a world, save one picture, then quit
##   -- --outside        start with the view behind the ship
##   -- --join=ADDRESS   join a server at once; works with the two above

const CHASE := Vector3(14, 9, 34)
const INDOOR_SHADOWS := 60.0
## Eye height on foot, and the step back for the view from behind.
const STANDING := 1.65
const CROUCHED := 1.1
const BEHIND := Vector3(0.5, 0.2, 2.6)

@onready var camera: Camera3D = $Camera
@onready var world: World = $World
@onready var scenery: Scenery = $Scenery
@onready var sun: DirectionalLight3D = $World/Sun
@onready var _sun_reach := sun.directional_shadow_max_distance
@onready var entities: Node3D = $Entities
var ui: UiRoot
var hands: Hands
## Seen from behind instead of from the player's own eyes.
var outside := false
var _aboard := -1
var _screens: UiCockpitScreens


func _ready() -> void:
	var smoke := false
	var capture := ""
	var join := ""
	for arg in OS.get_cmdline_user_args():
		if arg == "--smoke":
			smoke = true
		elif arg == "--outside":
			outside = true
		elif arg.begins_with("--capture="):
			capture = arg.trim_prefix("--capture=")
		elif arg.begins_with("--join="):
			join = arg.trim_prefix("--join=")
	ui = preload("res://ui/ui_root.tscn").instantiate()
	add_child(ui)
	hands = Hands.new(entities)
	add_child(AudioDirector.new())
	add_child(VfxRoot.new())
	var log := FrameLog.new()
	log.place = func() -> String: return ui.state.place if ui.state.connected else "title"
	add_child(log)
	Game.disconnected.connect(_on_disconnected)
	if join != "":
		Game.connect_to(join, "Pilot")
	elif smoke or capture != "":
		Game.host_local("Pilot")
	if smoke:
		_smoke()
	elif capture != "":
		_capture(capture)


func _process(dt: float) -> void:
	match ui.state.context:
		"foot":
			Game.set_foot(ui.controls.foot_input(dt))
		"pilot":
			Game.set_pilot(ui.controls.pilot_input(dt))
	if Input.is_action_just_pressed("view"):
		outside = not outside
	var me := Game.local_state()
	if not me.has("id"):
		return
	_look_from(me)
	_use_hands(me)
	scenery.run_to(me["time"], camera.global_position)
	# In a closed room, most of the drawing would be the sun's shadows of things nobody can see.
	sun.directional_shadow_max_distance = INDOOR_SHADOWS if scenery.is_indoors(camera.global_position) else _sun_reach
	world.global_position = camera.global_position
	world.callv("set_view", Game.true_place(camera.global_position))


func _look_from(me: Dictionary) -> void:
	var ship: int = Game.ship_of(me["id"])
	var seated: bool = me["context"] == "pilot"
	var subject: Transform3D = Game.transform_of(ship if seated else me["id"])
	entities.nodes[me["id"]].visible = outside
	# Behind a parked ship is still inside it for someone who is walking about in there.
	_go_aboard(-1 if seated and outside else ship)
	if seated and outside:
		camera.global_position = subject * CHASE
		camera.look_at(subject.origin, subject.basis.y)
	elif seated:
		camera.global_transform = subject * entities.eye(me["id"], ship)
	else:
		var body := me["person"] as Dictionary
		var eyes := subject.translated_local(Vector3(0, CROUCHED if body.get("stance") == "Crouch" else STANDING, 0))
		# With weight only the head looks up and down; floating, the whole body already has.
		camera.global_transform = eyes if body.get("stance") == "Float" else eyes.rotated_local(Vector3.RIGHT, ui.controls.pitch)
		if outside:
			camera.translate_object_local(BEHIND)


## A ship draws its rooms, lights them and runs its screens only for a camera that is inside.
func _go_aboard(ship: int) -> void:
	if ship == _aboard:
		return
	if entities.ships.has(_aboard):
		entities.ships[_aboard].set_aboard(false)
	if is_instance_valid(_screens):
		_screens.queue_free()
	if entities.ships.has(ship):
		entities.ships[ship].set_aboard(true)
		_screens = UiCockpitScreens.fit(entities.ships[ship], ui.state)
	_aboard = ship


func _use_hands(me: Dictionary) -> void:
	var ship: int = Game.ship_of(me["id"])
	var feet: Vector3 = Game.transform_of(me["id"]).origin
	ui.state.take({"prompts": hands.look(me, ship, feet, camera.global_transform)})
	var act := hands.press(me, ship, Input.is_action_just_pressed)
	if act.has("screen"):
		ui.open(act["screen"])
	elif not act.is_empty():
		Game.request(act)


func _on_disconnected(reason: String) -> void:
	print("disconnected: ", reason)
	if reason != "":
		# After the interface has seen the connection go, so its own message does not win.
		ui.join_failed.call_deferred(reason)


func _smoke() -> void:
	var seen := {"states": 0, "reply": false}
	Game.state_changed.connect(func(_id: int, _state: Dictionary) -> void: seen["states"] += 1)
	Game.replied.connect(func(_seq: int, refusal: String) -> void: seen["reply"] = refusal.is_empty())
	await _joined()
	await get_tree().create_timer(0.5).timeout
	var ship := Game.ship_of(Game.local_state()["id"])
	var before := Game.transform_of(ship).origin
	ui.controls.throttle = 0.4
	Game.request({"type": "HailTower", "station": 5})
	await get_tree().create_timer(2.0).timeout
	var moved := Game.transform_of(ship).origin.distance_to(before)
	var me := Game.local_state()
	var drawn: Node3D = $Entities.nodes[ship]
	# The tower opens the hangar door of the ship it clears, and of no other.
	var opening: int = entities.places.values().filter(func(p: Place) -> bool: return p.point_open("door_main_1") > 0.0).size()
	var good: bool = moved > 1.0 and seen["states"] > 10 and seen["reply"] \
		and is_equal_approx(me["pilot"]["throttle"], 0.4) and ui.state.context == "pilot" and ui.state.place == "Corrin Ring" \
		and opening == 1 and ui.state.landing.get("state") == "cleared" \
		and drawn.global_position.is_equal_approx(Game.transform_of(ship).origin)
	print("ship moved %.1f m, %d states, reply %s, %d hangar doors opening, landing %s" % [moved, seen["states"], seen["reply"], opening, ui.state.landing])
	print("SMOKE OK" if good else "SMOKE FAILED")
	get_tree().quit(0 if good else 1)


func _joined() -> void:
	while not Game.local_state().has("id"):
		await get_tree().process_frame


func _capture(path: String) -> void:
	# Drawing is very slow without a graphics card, so only draw once the ground has been built.
	RenderingServer.render_loop_enabled = false
	await _joined()
	await get_tree().create_timer(4.0).timeout
	RenderingServer.render_loop_enabled = true
	for i in 6:
		await RenderingServer.frame_post_draw
	var problem := get_viewport().get_texture().get_image().save_png(path)
	print("CAPTURED ", path) if problem == OK else print("capture failed: ", problem)
	get_tree().quit(problem)
