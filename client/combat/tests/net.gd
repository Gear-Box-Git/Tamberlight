extends "res://combat/tests/board.gd"
## Spreads a pirate net and cuts it again in the running game, with real keys, from the test menu's own row: picks
## the crate up in the hold, goes out through the Tern's airlock, spreads it, floats to the hub and cuts.
## Prints NET OK. About two minutes.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://combat/tests/net.gd
##
## With a screen, `-- --pictures=FOLDER` saves what the player sees.


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--pictures="):
			pictures = a.trim_prefix("--pictures=")
	RenderingServer.render_loop_enabled = false
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	game.replied.connect(func(_seq: int, why: String) -> void:
		if why != "": print("refused: ", why))
	await _wait(0.5)
	boot.ui.screen.test_here.emit("Tester", true)
	await _until(func() -> bool: return boot.ui.state.connected and boot.ui.state.testing, 60)
	boot.ui.state.notice.connect(func(words: String, _tone: String) -> void: print("notice: ", words))
	await _wait(1.0)
	var row: Dictionary = TryList.ALL.filter(func(r: Dictionary) -> bool: return r["title"] == "Spread a pirate net")[0]
	say(TryList.ready(row, game.has_preview), "it can be tried")
	for ask: Array in row["asks"]:
		game.request(TryList.ask(ask))
		await _wait(0.4)
	await _until(func() -> bool: return boot.entities.goods.values().has("snare_net"), 20)
	legs = load("res://boot/walkabout.gd").new()
	legs.boot = boot
	legs.me = game.local_state()["id"]
	legs.ship = game.ship_of(legs.me)
	var crate: int = boot.entities.goods.find_key("snare_net")
	await _wait(3.0)
	if game.local_state()["context"] == "pilot":
		game.request({"type": "LeaveSeat"})
		await _until(func() -> bool: return game.local_state()["context"] == "foot", 10)
		await _wait(1.5)
	var tern: Node3D = boot.entities.ships[legs.ship]
	var at: Vector3 = tern.global_transform.affine_inverse() * boot.entities.nodes[crate].global_position
	var beside := Vector2(at.x, at.z) + (Vector2(0.6, -9.0) - Vector2(at.x, at.z)).normalized() * 1.0
	say(await legs._go([0.0, -15.0]) and await legs._open("door_cockpit") and await legs._go([0.0, -13.0], [0.0, -9.6], [-1.75, -9.6], [-1.75, -13.5], [0.6, -13.3], [0.6, -11.5]) and await legs._open("door_hold") and await legs._go([0.6, -9.0], [beside.x, beside.y]), "walks to the crate at %s" % at)
	say(await legs._use("Pick up the crate", 1.0) and game.local_state()["person"]["carrying"] == crate, "and has it in her arms")
	say(boot.hands.look(game.local_state(), legs.ship, _me(), boot.camera.global_transform).any(func(p: Dictionary) -> bool: return p["text"] == "Put down"), "in here it can only be put down")
	say(await legs._go([0.6, -9.0]) and await legs._open("door_hold") and await legs._go([0.6, -13.3]) and await legs._open("door_airlock") and await legs._go([0.6, -15.0], [1.2, -15.6]) and await legs._use("Open the door", 1.0), "takes it into the airlock")
	await _until(func() -> bool: return tern.group_value("door_side") > 0.9, 20)
	await _float(func() -> Vector3: return tern.global_transform * Vector3(3.4, -2.05, -15.2), 0.5)
	await _float(func() -> Vector3: return tern.global_transform * Vector3(16.0, -1.0, -15.2), 1.0)
	var offered: Array = boot.hands.look(game.local_state(), -1, _me(), boot.camera.global_transform)
	say(offered.any(func(p: Dictionary) -> bool: return p["text"] == "Spread the net"), "offered: %s" % [offered])
	await _picture("1_carried")
	_key(KEY_G)
	await _until(func() -> bool: return not boot.fight.nets.nets.is_empty(), 5)
	say(boot.fight.nets.nets.size() == 1, "it is out")
	if boot.fight.nets.nets.is_empty():
		await _end()
		return
	var id: int = boot.fight.nets.nets.keys()[0]
	var hub := func() -> Vector3: return game.net_at(id)
	await _wait(1.0)
	say(boot.fight.nets._drawn[id].visible and not boot.entities.crates.has(crate), "drawn, and the crate is used up")
	# Back a little to look at it.
	boot._press(KEY_S, true)
	await _wait(1.5)
	boot._press(KEY_S, false)
	await _wait(1.0)
	await _look_at(hub)
	await _picture("2_hub")
	await _float(hub, 2.5)
	await _look_at(hub)
	say(boot.hands.use.get("text", "") == "Cut the net loose", "offered: %s" % boot.hands.use.get("text", "nothing"))
	await _picture("3_near")
	_key(KEY_F)
	await _wait(6.0)
	say(boot.hands.use.get("text", "").begins_with("Cutting. Stay by the hub"), "offered: %s" % boot.hands.use.get("text", "nothing"))
	await _until(func() -> bool: return boot.fight.nets.nets.is_empty(), 12)
	say(boot.fight.nets.nets.is_empty() and boot.fight.nets._drawn.is_empty(), "cut, and gone")
	await _end()


func _end() -> void:
	print("NET OK" if ok else "NET FAILED")
	game.leave()
	await _wait(0.5)
	legs = null
	boot.queue_free()
	await _wait(0.5)
	quit(0 if ok else 1)
