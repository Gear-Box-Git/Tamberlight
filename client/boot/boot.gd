extends Node3D
## Starts the game: puts up the interface, passes the controls on, and follows the player with
## the camera. Also runs the automatic checks.
##   -- --smoke          start a world, fly for a moment without a screen, then quit
##   -- --preview=NAME   switch on an unfinished feature in worlds started from here, such as combat or ships
##   -- --walkabout      start at home, walk to the ship and into it with real keys, then quit
##   -- --try-all        start every row of the test menu in a new test world, then quit
##   -- --play-money         play jobs from the board until there is money for a first ship, and buy it
##   -- --play-jobs[=WORDS]  play the jobs in a new test world with real keys, or those with a word in their key
##   -- --at-home        with --capture, start in the flat instead of the pilot's seat
##   -- --capture=PATH   start a world, save one picture, then quit
##   -- --fleet=FOLDER  with --preview=ships, borrow every ship in turn, fly it a little, save pictures, then quit
##   -- --outside        start with the view behind the ship
##   -- --speed-test     time the fixed views, as F5 on the title does, then quit; =hangar,hold for only those
##   -- --join=ADDRESS   join a server at once; works with the two above

const READING := Vector2(-0.1, -0.36) ## where the raised slate is from straight ahead, in radians
const WALK := 600.0 ## nobody is led further than this on foot, metres
const EYES := 1.3 ## how high over the floor a corner of the way is marked
const NECK := Vector2(1.9, 1.2) ## how far a pilot can turn their head, in radians

@onready var camera: PersonCamera = $Camera
@onready var world: World = $World
@onready var scenery: Scenery = $Scenery
@onready var entities: Node3D = $Entities
var caves: CaveView = preload("res://world/cave.tscn").instantiate()
var belt: BeltView
var ui: UiRoot
var hands: Hands
var guns: Fight
var fight: CombatRoot
var animals: AnimalsRoot
var tools := ToolChoice.new()
var tool_news: ToolRoot
var marks := JobMarks.new()
var eyes := JobEyes.new()
var trail := WayTrail.new()
var story: StoryScene
## Seen from behind instead of from the player's own eyes.
var outside := false
var _aboard := -1
var _crowd := CrowdShadows.new()
var _aboard_model := 0 ## its model, which can change under the same number
var _behind := ShipView.new()
var _follow := RoverView.new()
var _box := AABB(Vector3(-12, -4, -20), Vector3(24, 8, 40)) ## round the ship being flown
var _reading := 0.0
var _screens: UiCockpitScreens


func _ready() -> void:
	# Moved from here, so that everything after it in the frame sees where it went.
	camera.set_process(false)
	camera.wall_probe = Game.clear_way
	var smoke := false
	var capture := ""
	var join := ""
	var at_home := false
	var fleet := ""
	var walkabout := false
	var try_all := false
	var play_jobs := false
	var play_money := false
	var which: PackedStringArray = []
	for arg in OS.get_cmdline_user_args():
		if arg == "--smoke":
			smoke = true
		elif arg == "--walkabout":
			walkabout = true
			at_home = true
		elif arg.begins_with("--speed-test"):
			_time_views()
		elif arg == "--try-all":
			try_all = true
		elif arg.begins_with("--play-jobs"):
			play_jobs = true
			which = arg.trim_prefix("--play-jobs").trim_prefix("=").split(",", false)
		elif arg == "--play-money":
			play_money = true
		elif arg == "--at-home":
			at_home = true
		elif arg == "--outside":
			outside = true
		elif arg.begins_with("--capture="):
			capture = arg.trim_prefix("--capture=")
		elif arg.begins_with("--fleet="):
			fleet = arg.trim_prefix("--fleet=")
		elif arg.begins_with("--join="):
			join = arg.trim_prefix("--join=")
		elif arg.begins_with("--preview="):  # an unfinished feature, for worlds started here
			Game.preview(arg.trim_prefix("--preview="))
	# Nobody is there to choose a face in a run that plays or pictures the game by itself.
	if smoke or walkabout or try_all or play_jobs or capture != "" or fleet != "" \
			or Array(OS.get_cmdline_user_args()).any(func(a: String) -> bool: return a.begins_with("--speed-test")):
		UiRoot.ask_for_look = false
	add_child(caves)
	caves.open(world)
	_lay_belt()
	ui = preload("res://ui/ui_root.tscn").instantiate()
	add_child(ui)
	hands = Hands.new(entities)
	Game.combat.connect(hands.on_combat)
	guns = Fight.new(ui, entities, camera)
	add_child(guns)
	guns.lane.land = world.get_node("Ground")
	hands.more.append(guns.things)
	tools.guns = guns
	add_child(Levers.new(ui, tools, guns, func() -> bool: return outside))
	fight = CombatRoot.new(ui, entities)
	add_child(fight)
	hands.more.append(fight.outside_work)
	add_child(EngineeringRoot.new(ui, entities))
	hands.more.append(fight.nets.offers)
	add_child(marks)
	add_child(eyes)
	add_child(trail)
	animals = AnimalsRoot.new(ui)
	add_child(animals)
	tool_news = ToolRoot.new(ui, entities)
	tool_news.panel.first = animals.card
	add_child(tool_news)
	tools.news = tool_news
	entities.own_slate = func() -> UiWristSlate: return UiWristSlate.make(ui.state, ui.link)
	story = StoryScene.new(scenery)
	add_child(story)
	hands.scene = story
	add_child(AudioDirector.new())
	add_child(VfxRoot.new())
	add_child(VoiceChat.new(ui, entities))
	var look := Look.new()
	look.world = world
	add_child(look)
	var log := FrameLog.begin(get_tree())
	log.place = _where
	add_child(FaultReport.new(ui, _where))
	var measure := LookMeasure.new(look)
	measure.place = log.place
	add_child(measure)
	Game.disconnected.connect(_on_disconnected)
	Game.look_from.connect(func(yaw: float, pitch: float) -> void:
		ui.controls.yaw = yaw
		ui.controls.pitch = pitch)
	Game.took_wheel.connect(func(lamps: int) -> void:
		ui.controls.lamps = lamps
		ui.controls.wheel_look = Vector2.ZERO
		_follow.forget())
	Game.took_levers.connect(func(levers: Dictionary) -> void:
		ui.controls.throttle = levers["throttle"]
		ui.controls.flight_mode = levers["mode"]
		ui.controls.gear_down = levers["gear_down"]
		ui.controls.panels_open = levers["panels_open"]
		ui.controls.lift_engines = levers["lift_engines"])
	# Some servers have outposts in the belt, with no rocks round them.
	Game.connected.connect(func(_you: int) -> void: _lay_belt())
	if capture == "":
		Game.connected.connect(func(_you: int) -> void:
			var curtain := Curtain.new()
			curtain.words = "Getting your ship ready"
			add_child(curtain)
			curtain.lift_when_steady())
	if join != "":
		Game.connect_to(join, "Pilot")
	elif smoke or walkabout or capture != "" or fleet != "":
		Game.start_seated = not at_home
		Game.start_at_home = at_home
		Game.play_solo("Pilot")
	if smoke:
		_smoke()
	elif try_all:
		var good: bool = await TryAll.new().run(self)
		await _finish("TRY ALL", good)
	elif play_jobs:
		var good: bool = await PlayJobs.new().run(self, which)
		await _finish("PLAY JOBS", good)
	elif play_money:
		var good: bool = await PlayJobs.new().first_ship(self)
		await _finish("PLAY MONEY", good)
	elif walkabout:
		await _joined()
		var good: bool = await Walkabout.new().run(self)
		await _finish("WALKABOUT", good)
	elif capture != "":
		_capture(capture)
	elif fleet != "":
		var tour := FleetTour.new(self, fleet)
		add_child(tour)
		tour.run()


func _lay_belt() -> void:
	if belt:
		belt.queue_free()
	belt = preload("res://world/belt.tscn").instantiate()
	add_child(belt)


## Passes the controls on before Game steps, so that a key counts in the very next picture.
class Levers:
	extends Node
	var ui: UiRoot
	var tools: ToolChoice
	var guns: Fight
	var outside: Callable

	func _init(from: UiRoot, held: ToolChoice, armed: Fight, seen_from_outside: Callable) -> void:
		outside = seen_from_outside
		ui = from
		tools = held
		guns = armed
		process_priority = -200

	func _ready() -> void:
		ui.controls.process_priority = -300

	func _process(dt: float) -> void:
		match ui.state.context:
			"foot":
				var me := Game.local_state()
				var held := tools.input(me)
				var input := guns.foot(ui.controls.foot_input(dt), dt)
				# The trigger is the gun's while one is out.
				input.merge(held, not guns.on or guns.gun().is_empty() and not guns.is_down())
				guns.watch.low = input["crouch"]
				input["reading"] = ui.is_reading()
				Game.set_foot(input)
			"pilot":
				Game.set_pilot(ui.controls.pilot_input(dt))
			"drive":
				Game.set_wheel(ui.controls.drive_input(dt, outside.call(), ui.state.rover.get("speed", 0.0)))
			"gunner":
				Game.set_pilot(ui.controls.gunner_input(dt))


func _unhandled_input(event: InputEvent) -> void:
	if not ui.state.connected and SpeedTest.asked(event, ui.screen_name):
		_time_views()


func _time_views() -> void:
	SpeedTest.pad = ui.controls.device != "keys"
	get_tree().change_scene_to_file.call_deferred(SpeedTest.SCENE)


func _process(dt: float) -> void:
	if Input.is_action_just_pressed("view"):
		outside = not outside
		_behind.forget()
		_follow.forget()
	if Input.is_action_just_pressed("shoulder"):
		camera.swap_shoulder()
	var me := Game.local_state()
	if not me.has("id"):
		return
	_look_from(me, dt)
	_use_hands(me)
	scenery.run_to(me["time"], me["tram_time"], camera.global_position)
	story.run_to(me["time"], camera, dt)
	_crowd.run(entities.people.values(), camera.global_position, Quality.level("shadows"))
	scenery.light_way(me.get("lamps", 0), me["time"])
	var place: Array = Game.true_place(camera.global_position)
	for part: Node3D in [world, caves, belt]:
		part.global_position = camera.global_position
		part.callv("set_view", place)
	caves.light_way(camera.global_basis, me["context"] in ["foot", "drive"], guns.watch.hides())


func _look_from(me: Dictionary, dt: float) -> void:
	var ship: int = Game.ship_of(me["id"])
	var seated: bool = me["context"] == "pilot"
	var subject: Transform3D = Game.transform_of(ship) if seated else Transform3D()
	# Seated, the camera is at the eyes of a head that the ship does not know about.
	entities.nodes[me["id"]].visible = outside or not seated
	var rover: int = me["rover"].get("id", -1)
	entities.ride(rover)
	# Behind a parked ship is still inside it for someone who is walking about in there.
	var gunning: bool = me["context"] == "gunner" and fight.is_gunning()
	_go_aboard(-1 if (seated and outside) or gunning else ship)
	if not gunning:
		camera.fov = UiSettings.shared().get_value("fov")
		camera.bob = UiSettings.shared().get_value("bob")
	if seated and outside and entities.ships.has(ship):
		_box = entities.ships[ship].data.box
		ui.controls.view = ShipView.size_of(entities.ships[ship].data.length)
	else:
		ui.controls.view = "foot" if me["context"] in ["foot", "drive"] else ""
	if seated and entities.people.has(me["id"]):
		entities.people[me["id"]].auto_update = true  # moved on here only while it carries the camera
	if seated and outside:
		camera.global_transform = _behind.place(subject, _box, ui.controls.around, ui.controls.zoom, dt, Game.clear_outside.bind(ship))
		camera.snap()
	elif gunning:
		entities.nodes[me["id"]].visible = false
		camera.global_transform = fight.gunner_view()
		camera.fov = lerpf(camera.fov, UiSettings.shared().get_value("fov") * (0.4 if ui.controls.strength("gun_slow") > 0.5 else 1.0), minf(dt * 12.0, 1.0))
		camera.snap()
	elif seated:
		var turn: Vector2 = ui.controls.around.clamp(-NECK, NECK)
		camera.global_transform = subject * entities.eye(me["id"], ship) * Transform3D(Basis(Vector3.UP, turn.x) * Basis(Vector3.RIGHT, turn.y))
		camera.snap()
	elif outside and entities.rovers.has(rover):
		entities.people[me["id"]].auto_update = true
		var at: Transform3D = Game.transform_of(rover)
		var up: Vector3 = at.basis.y if ship >= 0 else VfxRoot.current.up_at(at.origin)
		var turn: Vector2 = ui.controls.wheel_look if me["context"] == "drive" else Vector2(me["person"]["look_yaw"], me["person"]["look_pitch"])
		camera.global_transform = _follow.place(at, up, turn, ui.controls.zoom, dt, Game.clear_way)
		camera.snap()
	elif entities.people.has(me["id"]):
		var body: PersonRig = entities.people[me["id"]]
		body.auto_update = false
		body.advance(dt)
		camera.rig = body
		ui.controls.floating = me["person"]["stance"] == "Float"
		camera.third_person = outside
		camera.down = guns.on and guns.is_down()
		_reading = move_toward(_reading, float(ui.slate != null and ui.slate.raised()), dt / 0.35)
		# From behind a gun it is a dark board across a quarter of the picture, so it is only there to be read.
		var slate: UiWristSlate = entities.slate_of(me["id"])
		if slate != null:
			slate.visible = outside or _reading > 0.0 or not (guns.on and guns.in_hand() >= 0)
		camera.around = ui.controls.around + READING * smoothstep(0.0, 1.0, _reading)
		camera.zoom = ui.controls.zoom
		camera.follow(dt)
	ui.hud.ladder.turn = camera.global_basis.inverse() * subject.basis if seated else Basis.IDENTITY


## A ship draws its rooms, lights them and runs its screens only for a camera that is inside.
func _go_aboard(ship: int) -> void:
	var model: int = entities.ships[ship].get_instance_id() if entities.ships.has(ship) else 0
	if ship == _aboard and model == _aboard_model:
		return
	if entities.ships.has(_aboard):
		entities.ships[_aboard].set_aboard(false)
	if is_instance_valid(_screens):
		_screens.queue_free()
	if entities.ships.has(ship):
		entities.ships[ship].set_aboard(true)
		_screens = UiCockpitScreens.fit(entities.ships[ship], ui.state)
	_aboard = ship
	_aboard_model = model


func _use_hands(me: Dictionary) -> void:
	# The slate on the arm is for eyes that can see it. Seated, or from outside, the flat one shows.
	ui.use_slate(entities.slate_of(me["id"]) if ui.state.context == "foot" and not outside else null)
	var ship: int = Game.ship_of(me["id"])
	var feet: Vector3 = Game.transform_of(me["id"]).origin
	hands.beamed = tool_news.beams.values()
	hands.beaming = tool_news.beams.has(me["id"])
	var prompts := hands.look(me, ship, feet, camera.global_transform)
	tools.wild = animals.in_reach(camera.global_position)
	tools.front = tool_news.suits(me, camera.global_transform, fight, guns.people)
	prompts.append_array(tools.prompts(me, entities.seams.values(), camera.global_transform))
	if ui.state.tale().get("ask") != null:
		prompts.push_front({"action": "answer", "text": "Answer"})
	ui.state.take({"prompts": guns.prompts(prompts)})
	marks.show_marks(me.get("marks", []))
	eyes.show_eyes(me.get("eyes", []), me.get("riders", []), get_process_delta_time())
	ui.hud.helpless = guns.on and guns.is_down()
	if ui.hud.helpless:
		_lead_nowhere(feet) # a marker from before would lie over what is said about being down
		ui.state.take({"calls": []})
		return
	ui.state.take({"calls": guns.calls_marked(feet, camera.global_basis, Game.thrown() if not guns.calls.is_empty() else [])})
	entities.aim_tool(me["id"], Input.is_action_pressed("tool_aim") and not (guns.on and not guns.gun().is_empty()), tool_news.outward())
	if ui.state.in_the_open():
		# "markers" has the way of a story too, "leads" only that of a job.
		# Nobody at a lane of the range is on their way anywhere, and a marker there lies over the target or its screen.
		if guns.lane.lane >= 0:
			_lead_nowhere(feet)
		else:
			_lead(me, ship, feet)
	else:
		trail.show_way([], feet, Vector3.UP)
	# The controller's answers to a stop are held with the button that straps a crate.
	var act := hands.press(me, ship, func(action: String) -> bool:
		return Input.is_action_just_pressed(action) and not (guns.is_stopped() and action in ["strap", "put_down"]))
	if ui.state.retrying and not act.is_empty(): # it would all happen at once on coming back
		ui.state.notice.emit("Wait until the connection is back.", "attention")
	elif act.has("order"):
		Game.ship_order(act["order"])
	elif act.has("screen"):
		ui.state.take({"counter": act.get("counter", {})})
		ui.open(act["screen"])
		if act.has("pump"):
			ui.screen.pump = act["pump"]
		if act.has("then"):
			Game.request(act["then"])
	elif not act.is_empty():
		guns.sent(act)
		ui.link.request(act, hands.use.get("why", {}) if act == hands.use.get("action") else {})


func _lead_nowhere(feet: Vector3) -> void:
	ui.state.take({"markers": []})
	trail.show_way([], feet, Vector3.UP)


## Marks where to go next, by the way that leads there: round corners, through doors and up ramps.
func _lead(me: Dictionary, ship: int, feet: Vector3) -> void:
	var to := Guide.markers(ui.state, entities, feet, ship, hands.has_crate(me), me.get("markers", me.get("leads", [])), me)
	var spots: PackedVector3Array = []
	var up: Vector3 = Game.transform_of(me["id"]).basis.y
	if not to.is_empty() and to[0].get("goal", false) and to[0]["distance"] < WALK and me["person"].get("stance", "") != "Float":
		var way := Game.way_to(to[0]["position"])
		if not way.is_empty():
			to[0] = to[0].merged({"distance": way["distance"], "note": way["note"] if way["note"] != "" else to[0].get("note", "")}, true)
			if way.has("position"):
				to[0]["position"] = way["position"] + up * EYES
			if not to[0].get("idle", false):
				spots = way["trail"]
	trail.show_way(spots, feet, up)
	ui.state.take({"markers": to})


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
		and entities.people[me["id"]].get_skeleton() != null and opening == 1 and ui.state.landing.get("state") == "cleared" \
		and drawn.global_position.is_equal_approx(Game.transform_of(ship).origin)
	print("ship moved %.1f m, %d states, reply %s, %d hangar doors opening, landing %s" % [moved, seen["states"], seen["reply"], opening, ui.state.landing])
	good = await _smoke_walk() and good
	# The server says on joining whether there are outposts, and the drawn ground has to agree.
	var outposts: bool = world.get_node("Ground").site("burrow_old_four") >= 0
	print("outposts: %s" % outposts)
	good = good and outposts and Game.has_preview("outposts")
	await _finish("SMOKE", good)


## Says how a check went and quits. Godot counts a sound that still plays as it closes as an error.
func _finish(check: String, good: bool) -> void:
	get_tree().paused = true
	for kind: String in ["AudioStreamPlayer", "AudioStreamPlayer3D"]:
		for player in get_tree().root.find_children("*", kind, true, false):
			player.stop()
	await get_tree().create_timer(0.5).timeout
	print(check + (" OK" if good else " FAILED"))
	get_tree().quit(0 if good else 1)


## For the frame log: which place, how the player looks at it, and where they are in that place's own metres.
func _where() -> String:
	if not ui.state.connected:
		return "title"
	var at := Game.true_place(camera.global_position)
	var view: String = ui.state.context + (" from behind" if outside else "")
	if _aboard >= 0:
		view += ", aboard"
	return "%s\t%s\t%d: %.0f %.0f %.0f" % [ui.state.place, view, at[0], at[1], at[2], at[3]]


## Out of the seat and a few steps on, with the same key a player would press.
func _smoke_walk() -> bool:
	Game.request({"type": "LeaveSeat"})
	await get_tree().create_timer(0.7).timeout
	var id: int = Game.local_state()["id"]
	var from := _aboard_at(id)
	_press(KEY_S, true)
	await get_tree().create_timer(1.5).timeout
	var to := _aboard_at(id)
	print("on foot: %s, walked from %s to %s, eyes %.2f m up" % [Game.local_state()["person"]["stance"], from, to, camera.global_position.distance_to(Game.transform_of(id).origin)])
	var walked: bool = ui.state.context == "foot" and from.distance_to(to) > 0.4
	_press(KEY_S, false)
	return walked and await _smoke_sit()


## Back to the seat and into it, the way a player would.
func _smoke_sit() -> bool:
	_press(KEY_W, true)
	for i in 50:
		await get_tree().create_timer(0.1).timeout
		if hands.use.get("text", "") == "Take the pilot's seat":
			break
	_press(KEY_W, false)
	for i in 90: # sitting down takes longer on a busy computer, which can also miss a key
		if ui.state.context == "pilot":
			break
		if i % 30 == 0:
			_press(KEY_F, true)
			await get_tree().create_timer(0.2).timeout
			_press(KEY_F, false)
		await get_tree().create_timer(0.1).timeout
	print("back in the seat: %s, offered %s" % [ui.state.context, hands.use.get("text", "nothing")])
	return ui.state.context == "pilot"


func _press(code: Key, down: bool) -> void:
	var key := InputEventKey.new()
	key.physical_keycode = code
	key.pressed = down
	Input.parse_input_event(key)


func _aboard_at(id: int) -> Vector3:
	return Game.transform_of(Game.ship_of(id)).affine_inverse() * Game.transform_of(id).origin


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
