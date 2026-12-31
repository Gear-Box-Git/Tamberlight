extends SceneTree
## Fights a real raider on a real server with the real game, and saves pictures.
##
##   cargo run -p tl-server --example skirmish
##   XDG_DATA_HOME=$(mktemp -d) xvfb-run -a godot --path client --resolution 1280x720 \
##     -s res://combat/tests/live.gd -- --join=127.0.0.1:28400 --shots=/tmp/fight [--seconds=60] [--gunner]
##     [--only="view,Hit theirs"]
##
## Buttons are pressed as a player would. Only the steering is a stand-in: it turns the nose, or the
## turret, to the lead mark. Without --shots it can run with --headless. Exits 1 if no round lands.

var pilot := Pilot.new()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var game := root.get_node("Game")
	if FileAccess.file_exists("user://identity.txt"):
		printerr("Set XDG_DATA_HOME to an empty folder first. This one belongs to a real player.")
		quit(1)
		return
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shots="): pilot.shots = a.trim_prefix("--shots=")
		if a.begins_with("--seconds="): pilot.left = float(a.trim_prefix("--seconds="))
		if a.begins_with("--only="): pilot.only = a.trim_prefix("--only=").split(",")
		if a == "--gunner": pilot.gunner = true
		if a.begins_with("--ship="): pilot.ship = a.trim_prefix("--ship=")
		if a.begins_with("--seat="): pilot.seat = a.trim_prefix("--seat=")
	RenderingServer.render_loop_enabled = pilot.shots == ""
	var boot: Node = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	pilot.boot = boot
	pilot.game = game
	game.combat.connect(pilot.on_news)
	root.add_child(pilot)
	if pilot.ship != "":
		while boot.ui.state.combat.is_empty():
			await process_frame
		var old: int = boot.ui.state.combat["ship"]
		game.request({"type": "Say", "channel": "Nearby", "text": "/ship %s fly" % pilot.ship})
		var wait := 10.0
		while wait > 0.0 and boot.ui.state.combat.get("ship", old) == old:
			wait -= 0.1
			await create_timer(0.1).timeout
		if wait <= 0.0:
			printerr("no %s to borrow" % pilot.ship)
			quit(1)
			return
	if pilot.gunner:
		while boot.ui.state.combat.is_empty():
			await process_frame
		game.request({"type": "LeaveSeat"})
		await create_timer(0.7).timeout
		# Straight across the room, asking for the seat until it is in reach.
		var tries := 40
		pilot.walking = true
		while tries > 0 and boot.ui.state.combat["role"] == null:
			tries -= 1
			game.request({"type": "Interact", "target": boot.ui.state.combat["ship"], "point": pilot.seat})
			await create_timer(0.3).timeout
		pilot.walking = false
		if boot.ui.state.combat["role"] == null:
			printerr("could not reach %s from %s" % [pilot.seat, boot.get_node("Entities").ships[boot.ui.state.combat["ship"]].global_transform.affine_inverse() * game.transform_of(game.local_state()["id"]).origin])
			quit(1)
			return
		await create_timer(1.0).timeout
		# Seats without a turret of their own take a free one, as a player would.
		if boot.ui.state.context != "gunner":
			pilot._key(KEY_C)


## After the controls and before Game, as Levers are.
class Pilot:
	extends Node
	var boot: Node
	var game: Node
	var shots := ""
	## Which news gets a picture.
	var only: PackedStringArray = ["Fired theirs", "Hit theirs", "Hit ours", "view"]
	var gunner := false
	## A ship to borrow first, which needs a server with `--preview ships`, and the seat to fight from.
	var ship := ""
	var seat := "seat_copilot"
	var left := 60.0
	var seen := {}
	var taken := {}
	var walking := false
	var _said := 0.0
	var _down := false
	var _mark := 0.0

	func _init() -> void:
		process_priority = -150

	func on_news(e: Dictionary) -> void:
		var mine: int = boot.ui.state.combat.get("ship", -1)
		var key: String = e["type"]
		if e.has("ship"):
			key += " ours" if e["ship"] == mine else " theirs"
		if e["type"] == "Happened":
			print("  ", e["text"])
		seen[key] = seen.get(key, 0) + 1
		_picture.call_deferred(key)

	func _process(dt: float) -> void:
		var s: Dictionary = boot.ui.state.combat
		if s.is_empty():
			return
		if walking:
			var model: ShipModel = boot.get_node("Entities").ships[s["ship"]]
			for x: Dictionary in model.data.seats:
				if x["name"] == seat:
					var to: Vector3 = x["pos"] - model.global_transform.affine_inverse() * game.transform_of(game.local_state()["id"]).origin
					game.set_foot({"yaw": atan2(-to.x, -to.z), "move_dir": [sin(Time.get_ticks_msec() * 0.002) * 1.4, 0, -1]}) # around what is in the way
			return
		left -= dt
		_said -= dt
		if _said < 0.0:
			_said = 5.0
			print("%s %s hull %.2f shield %s, target %s, %s, held %s, guns %s" % [boot.ui.state.context, s["role"], s["hull"], s["shield"], s["target"], s["contacts"].map(func(c: Dictionary) -> String: return "%s %s %d m" % [c["name"], c["status"], c["far"]]), s["held"], s["guns"].map(func(g: Dictionary) -> Array: return [g["rounds"], g["mine"]])])
		if left < 9.0 and not taken.has("view"):
			_picture("view")
		if left < 0.0:
			_done()
			return
		var c := {}
		for each: Dictionary in s["contacts"]:
			if each["id"] == s["target"]:
				c = each
		_mark -= dt
		if c.is_empty() and _mark < 0.0:
			_mark = 1.0
			_key(KEY_3)
			return
		if c.is_empty() or c["lead"] == null:
			return
		var ship: Transform3D = game.transform_of(s["ship"])
		var way: Vector3 = (ship.affine_inverse() * (c["lead"] as Vector3)).normalized()
		if boot.ui.state.context == "gunner":
			boot.ui.controls.gun_yaw = atan2(-way.x, -way.z)
			boot.ui.controls.gun_pitch = asin(way.y)
		else:
			var axis := Vector3.FORWARD.cross(way)
			var turn := (axis.normalized() * Vector3.FORWARD.angle_to(way) * 2.0).limit_length(1.0) if axis.length() > 0.0001 else Vector3.ZERO
			game.set_pilot({"rotate": turn, "aim": way})
		var press: bool = c["in_range"] and (Vector3.FORWARD.angle_to(way) < 0.2 or boot.ui.state.context == "gunner")
		if press != _down:
			_down = press
			_button(MOUSE_BUTTON_LEFT, press)
		if s["lock"] >= 1.0 and s["missiles"] > 0 and not seen.has("asked"):
			seen["asked"] = 1
			_key(KEY_1)

	func _button(which: MouseButton, down: bool) -> void:
		var e := InputEventMouseButton.new()
		e.button_index = which
		e.pressed = down
		Input.parse_input_event(e)

	func _key(code: Key) -> void:
		for down in [true, false]:
			var e := InputEventKey.new()
			e.physical_keycode = code
			e.pressed = down
			Input.parse_input_event(e)

	func _picture(what: String) -> void:
		if shots == "" or taken.get(what, 0) >= 1 or not what in only:
			return
		taken[what] = taken.get(what, 0) + 1
		await get_tree().process_frame # new things are put in place at the end of a frame
		# Without a graphics card a picture takes seconds, so only the ones we keep are drawn, at once,
		# while the fight stands still. The first few settle light and shaders.
		for i in 2 if taken.size() > 1 or taken[what] > 1 else 5:
			RenderingServer.force_draw(false)
		get_viewport().get_texture().get_image().save_png("%s_%s_%d.png" % [shots, what.replace(" ", "_"), taken[what]])

	func _done() -> void:
		set_process(false)
		print("SEEN ", seen)
		var ok: bool = seen.has("Fired ours") and seen.has("Hit theirs")
		print("FIGHT OK" if ok else "FIGHT FAILED")
		get_tree().quit(0 if ok else 1)
