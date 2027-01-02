extends SceneTree
## Plays through a fight on a real server with a real client, by pressing the player's own keys.
##   tamberlight-server --port 28999 --save FOLDER --start lodgings --preview fight
##   godot --path client -s res://fight/tests/play.gd -- --join=127.0.0.1:28999 [--shots=FOLDER]
## --part=robbers needs a server with --start vantry:84,100, --part=gorge one with --test, and --part=town one with --start vantry:36,1, and --part=door one with --start vantry:69,8 (which is up on a roof).
## With --shots it also saves a picture of each step, which needs a screen. Quits with 1 if a step fails.

var game: Node
var boot: Node3D
var fight: Node
var shots := ""
var address := "" ## set by run.gd, which has no --join
var part := "" ## "gun" or "gear" for only that half
var failed := 0
var seen := {}


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shots="):
			shots = a.trim_prefix("--shots=")
		if a.begins_with("--part="):
			part = a.trim_prefix("--part=")
	_run.call_deferred()


func _run() -> void:
	game = root.get_node("/root/Game")
	game.connect("event", func(e: Dictionary) -> void:
		if e["type"] == "Fight":
			var name: String = e["value"]["type"]
			if name == "Gun":
				var what: Variant = e["value"]["what"]
				name = what if what is String else what["type"]
			seen[name] = seen.get(name, 0) + 1)
	game.connect("replied", func(_seq: int, refusal: String) -> void:
		if refusal != "":
			print("  refused: ", refusal))
	if shots != "":
		# Drawing without a graphics card is slow, so only what is saved is drawn, and plainly.
		RenderingServer.render_loop_enabled = false
		load("res://ui/settings/ui_settings.gd").call("shared").call("set_value", "graphics", "low")
	boot = (load("res://boot/boot.tscn") as PackedScene).instantiate()
	root.add_child(boot)
	if address != "":
		game.call("connect_to", address, "Pilot")
	fight = boot.get("guns")
	await until(func() -> bool: return game.call("local_state").has("id"), 60.0)
	await wait(1.5)
	check(fight.get("on"), "the server says fighting is on")
	check(fight.get("kit")["guns"].size() > 0, "a new player has a gun: %s" % str(fight.get("kit")).left(400))
	for c in boot.get_children(): # it waits for a steady picture, which never comes here
		if c is Curtain:
			c.free()
	if shots != "": # taking the curtain up turns drawing on again
		RenderingServer.render_loop_enabled = false
	if part in ["", "gun"]:
		await picture("start")

	if part in ["", "gun"]:
		await _gun()
	if part == "look":
		await tap(KEY_T)
		await wait(1.0)
		await tap(KEY_V)
		await wait(1.0)
		await picture("behind")
		var me: int = game.call("local_state")["id"]
		var eye := Camera3D.new()
		root.add_child(eye)
		var t: Transform3D = game.call("transform_of", me)
		eye.look_at_from_position(t * Vector3(1.1, 1.5, -1.9), t * Vector3(0, 1.05, 0), t.basis.y)
		eye.make_current()
		await picture("front")
	if part in ["", "range"]:
		await _range()
	if part in ["", "kit"]:
		await _kit()
	if part in ["", "gear"]:
		await _gear()
	if part in ["foam", "buy"]:
		await _foam()
	if part == "cameras":
		await _cameras()
	if part == "sickbay": # needs a server started without --start, so that they wake at the controls
		game.call("request", {"type": "LeaveSeat"})
		await wait(1.5)
		var ship: Transform3D = game.call("transform_of", game.call("ship_of", game.call("local_state")["id"]))
		var bed: Array = fight.call("things", ship * Vector3(0.2, 0.3, 2.4)).filter(func(t: Dictionary) -> bool: return t["action"]["value"].get("point") == "term_medical")
		check(bed.size() == 1 and bed[0]["at"].distance_to(ship * Vector3(0.2, 0.3, 2.4)) < bed[0]["reach"], "the sick bay offers a bed: %s" % [bed])
	if part == "robbers":
		await _robbers()
	if part == "here": # wherever the save has them
		await picture("here")
		boot.get("ui").open("wrist", "Law")
		await wait(0.3)
		await picture("here_law")
	if part == "types": # the same
		await _types()
	if part == "gorge": # needs a server with --test
		await _gorge()
	if part == "town":
		await _town()
	if part == "door": # needs a server with --start vantry:69,8 (which is up on a roof)
		await _door()
	await _more()
	print("seen: ", seen)
	print("PLAYED" if failed == 0 else "FAILED %d" % failed)
	_done()
	quit(1 if failed else 0)


## For whoever extends this.
func _more() -> void:
	pass


func _gun() -> void:
	# The gun comes to hand, fires, and is loaded again.
	await tap(KEY_T)
	await until(func() -> bool: return not fight.call("gun").is_empty(), 3.0)
	await until(func() -> bool: return fight.get("hands")["raised"] > 0.95, 3.0)
	check(fight.get("hands")["raised"] > 0.95, "the gun comes up")
	await picture("ready")
	var before: int = fight.call("loaded")
	click(MOUSE_BUTTON_LEFT, true)
	await wait(0.1)
	click(MOUSE_BUTTON_LEFT, false)
	await picture("shot", 0.0)
	await wait(0.6)
	check(seen.get("Shots", 0) >= 1, "it fires: %s" % seen)
	check(fight.call("loaded") < before, "and uses rounds: %d of %d" % [fight.call("loaded"), before])
	click(MOUSE_BUTTON_RIGHT, true)
	var aims := func() -> bool: return fight.get("aimed") > 0.95 and fight.get("hands")["aimed"] > 0.9
	await until(aims, 4.0) # the server answers late on a busy machine
	check(aims.call(), "it aims")
	await picture("aim")
	# The first pistol takes no scope, so this one is lent the power of one.
	var rig: Node3D = boot.get("entities").people[game.call("local_state")["id"]]
	check(fight.get("scoped") == 0.0 and rig.visible, "iron sights are looked over")
	fight.call("spec")["zoom"] = 6.0
	var through := func() -> bool: return fight.get("scoped") == 1.0 and not rig.visible and fight.get("hud").get("_scope").visible
	await until(through, 2.0)
	check(through.call(), "a scope is looked through")
	await picture("scope")
	fight.call("spec")["zoom"] = 1.0
	click(MOUSE_BUTTON_RIGHT, false)
	var back := func() -> bool: return fight.get("scoped") == 0.0 and rig.visible and not fight.get("hud").get("_scope").visible
	await until(back, 3.0)
	check(back.call(), "and lowering it brings the hands back")
	await tap(KEY_R)
	await until(func() -> bool: return seen.has("ReloadDone"), 6.0)
	check(seen.has("ReloadDone"), "it reloads: %s" % seen)

	var h: Node = fight.get("hud")
	print("cross ", h.get("_cross").visible, h.get("_cross").size, fight.get("aimed"), " fov ", boot.get("ui").hud.vertical_fov(root.get_viewport().get_camera_3d()), " sway ", game.call("sway", 0.26), root.get_viewport().get_camera_3d())


func _gear() -> void:
	# The gun wall in the lodgings over the hall, where they woke.
	await go_to("term_guns")
	await tap(KEY_F)
	await until(func() -> bool: return boot.get("ui").screen_name == "shelf", 3.0)
	check(boot.get("ui").screen_name == "shelf", "the gun locker opens")
	await picture("locker")
	var credits: Variant = boot.get("ui").state.money
	press_row("buy:dray_smoke")
	await wait(0.6)
	check(fight.get("kit")["thrown"].any(func(t: Array) -> bool: return t[0] == "dray_smoke"), "it sells smoke for money: %s to %s" % [credits, boot.get("ui").state.money])
	boot.get("ui").close_all()
	await open_counter("term_guns", "shelf")
	press_row("buy:handle_cord")
	await wait(0.4)
	press_row("workbench")
	await wait(0.4)
	check(boot.get("ui").screen_name == "workbench", "the locker leads to the workbench")
	press_row("slot:handle")
	await wait(0.3)
	press_row("fit:handle_cord")
	await wait(0.3)
	check(fight.get("kit")["guns"][0]["parts"].is_empty(), "nothing is changed before it is agreed to")
	press_row("pay")
	await wait(0.6)
	check(fight.get("kit")["guns"][0]["parts"] == ["handle_cord"], "a part goes on at the bench: %s" % [fight.get("kit")["guns"][0]["parts"]])
	await picture("bench")
	press_row("slot:handle")
	await wait(0.3)
	press_row("off")
	await wait(0.3)
	press_row("pay")
	await wait(0.6)
	check(fight.get("kit")["guns"][0]["parts"].is_empty(), "and comes off")
	await _build()
	boot.get("ui").close_all()

	# The wardrobe: a piece bought goes straight on, the old one is kept, and it all comes off again.
	await open_counter("term_wardrobe", "suit_locker")
	var worn := func() -> Array: return fight.get("kit")["worn"].map(func(p: Dictionary) -> String: return p["id"])
	press_row("slot:arms")
	await wait(0.3)
	press_row("buy:harrow_light_arms")
	await wait(0.6)
	check("harrow_light_arms" in worn.call() and not "dray_light_arms" in worn.call(), "bought arms go straight on: %s" % [worn.call()])
	check(boot.get("ui").state.shelf["stored"].any(func(i: Dictionary) -> bool: return i["id"] == "dray_light_arms"), "and the old ones are put away")
	press_row("off")
	await wait(0.6)
	check(not "harrow_light_arms" in worn.call(), "arms come off")
	press_row("take:%d" % _stored("harrow_light_arms"))
	await wait(0.6)
	check("harrow_light_arms" in worn.call(), "and go on again from the locker")
	press_row("paint:0:Teal")
	await wait(0.6)
	check(fight.get("kit")["paint"]["colours"][0] == [44, 112, 116], "it is painted: %s" % [fight.get("kit")["paint"]])
	await picture("wardrobe")
	boot.get("ui").close_all()
	# What everyone else sees of it.
	var people: Object = fight.get("people")
	var me: Object = people.get("_all")[game.call("local_state")["id"]]
	check(me.get("pieces").any(func(p: Array) -> bool: return p[0] == "harrow_light_arms"), "others are told what is worn: %s" % [me.get("pieces")])
	check(me.get("paint")[0].is_equal_approx(Color8(44, 112, 116)), "and its colour")
	check(me.get("worn").size() > 5, "and it is on the figure: %d nodes" % me.get("worn").size())
	if me.get("gun_id") != "":
		await tap(KEY_Q)
		await wait(0.6)
	check(me.get("sling") != null and me.get("sling").held().size() == 1, "the gun put away hangs at the hip")
	await tap(KEY_V)
	await wait(1.0)
	await picture("armour")
	await tap(KEY_G)
	await wait(2.5)
	check(seen.has("Thrown") and seen.has("Went"), "smoke is thrown and goes off: %s" % seen)
	await picture("smoke")
	await tap(KEY_V)

	# The wrist device.
	boot.get("ui").open("wrist", "Gear")
	await wait(0.5)
	await picture("gear")
	boot.get("ui").open("wrist", "Law")
	await wait(0.5)
	await picture("law")
	boot.get("ui").close_all()


## Everything they carry, beside the gun locker: into the backpack, the locker and onto the ground, and back again.
func _kit() -> void:
	var ui: Node = boot.get("ui")
	var has := func(box: String, id: String) -> bool:
		if box == "worn":
			return fight.get("kit")["guns"].any(func(g: Dictionary) -> bool: return g["id"] == id)
		var bag: Dictionary = fight.get("kit")["bag"]
		for p: Dictionary in fight.get("near"):
			if box != "bag" and (p["who"] == null) == (box == "locker"):
				bag = p["inside"]
		return (box == "bag" or not fight.get("near").is_empty()) and bag["gear"].any(func(g: Dictionary) -> bool: return g["id"] == id)
	await go_to("term_guns")
	var id: String = fight.get("kit")["guns"][0]["id"]
	while fight.call("in_hand") >= 0:
		await tap(KEY_1)
		await wait(0.5)
	await tap(KEY_1)
	await until(func() -> bool: return fight.call("in_hand") == 0, 3.0)
	check(fight.call("in_hand") == 0, "1 takes out the first gun")
	await tap(KEY_1)
	await until(func() -> bool: return fight.call("in_hand") == -1, 3.0)
	check(fight.call("in_hand") == -1, "and puts it away")
	await tap(KEY_I)
	await until(func() -> bool: return ui.screen_name == "kit" and fight.get("near").any(func(p: Dictionary) -> bool: return p["who"] == null), 3.0)
	check(ui.screen_name == "kit", "I opens your gear")
	check(fight.get("near").any(func(p: Dictionary) -> bool: return p["who"] == null), "with the locker beside you: %s" % [fight.get("near")])
	await picture("kit", 2.5)
	for to: Array in [["gun:0", "to:Bag:<null>", "bag"], ["bag:gear:", "to:Locker:<null>", "locker"], ["locker:gear:", "to:Ground:<null>", "pile"], ["pile", "to:Worn:<null>", "worn"]]:
		for t: KitTile in ui.screen._tiles():
			if str(t.get_meta("key")).begins_with(to[0]) and t.thing.get("id") == id:
				t.grab_focus()
				break
		await wait(0.1)
		press_row(to[1])
		await until(func() -> bool: return has.call(to[2], id), 3.0)
		check(has.call(to[2], id), "the gun goes from %s to the %s" % [to[0], to[2]])
		check([has.call("worn", id), has.call("bag", id)].count(true) == (1 if to[2] in ["worn", "bag"] else 0), "and is nowhere else on them")
		await wait(0.1)
	await picture("kit_after", 1.0)
	await tap(KEY_I)
	check(ui.screen == null, "and I shuts it again: %s" % ui.screen_name)
	await wait(0.5)
	check(boot.get("entities").packs.is_empty() and fight.get("kit")["dressings"] > 0, "leaving nothing on the ground")


## A gun from the counter, put together, tried at the range, and paid for without the part they have.
func _build() -> void:
	var ui: Node = boot.get("ui")
	ui.close()
	await wait(0.3)
	check(ui.screen_name == "shelf", "back from the bench is the counter: %s" % ui.screen_name)
	press_row("customise:dray_steward")
	await wait(0.4)
	press_row("slot:handle")
	await wait(0.3)
	press_row("fit:handle_cord")
	await wait(0.3)
	await picture("build")
	press_row("range")
	var lane: FiringRange = fight.get("lane")
	await until(func() -> bool: return lane.lane >= 0 and lane._carrier != null, 20.0)
	# The lane is told of before the gun, and the range is there at once the second time.
	await until(func() -> bool: return not fight.call("gun").is_empty(), 3.0)
	var lent: Dictionary = fight.call("gun")
	check(lent.get("id") == "dray_steward" and lent.get("parts") == ["handle_cord"], "the build goes to the range: %s" % [lent])
	await picture("build_range")
	fight.call("ask", {"type": "LeaveRange"})
	await until(func() -> bool: return ui.screen_name == "workbench", 8.0)
	check(ui.screen_name == "workbench" and ui.screen.parts == ["handle_cord"], "and is still on the bench after it: %s" % ui.screen_name)
	var had: float = ui.state.money
	press_row("pay")
	await wait(0.8)
	var guns: Array = fight.get("kit")["guns"]
	check(guns.size() == 2 and guns[-1]["id"] == "dray_steward" and guns[-1]["parts"] == ["handle_cord"], "it is bought as it was built: %s" % [guns[-1]])
	check(had - float(ui.state.money) == 980.0, "for the price of the gun alone: %s to %s" % [had, ui.state.money])
	await picture("built")
	# The rest of this expects only the pistol.
	ui.close()
	await wait(0.3)
	press_row("store:1")
	await wait(0.6)


func has_foam() -> bool:
	return fight.get("kit")["thrown"].any(func(t: Array) -> bool: return t[0] == "harrow_foam" and t[1] > 0)


## Foam on the floor and a light on the wall. `--part=buy` only buys them, for a run without
## drawing before one with it on the same save, because walking there is slow when drawn.
func _foam() -> void:
	if not has_foam():
		await go_to("term_guns")
		await tap(KEY_F)
		await until(func() -> bool: return boot.get("ui").screen_name == "shelf", 3.0)
		for id: String in ["harrow_foam", "dray_sticky_light"]:
			press_row("buy:%s" % id)
			await wait(0.6)
		boot.get("ui").close_all()
	if part == "buy":
		return
	var me: int = game.call("local_state")["id"]
	var t: Transform3D = game.call("transform_of", me)
	var ahead: Vector3 = -root.get_viewport().get_camera_3d().global_basis.z.slide(t.basis.y).normalized()
	for throw: Array in [["dray_sticky_light", -ahead + t.basis.y * 0.25], ["harrow_foam", -ahead - t.basis.y * 0.6]]:
		fight.call("ask", {"type": "Throw", "kind": throw[0], "dir": game.call("way_from", me, throw[1])})
		await wait(1.5)
	var there := func() -> Array: return boot.get("entities").nodes.values().filter(func(n: Node3D) -> bool: return n is StuckThing)
	await until(func() -> bool: return there.call().size() == 2, 8.0)
	check(there.call().size() == 2, "foam and a light stay where they landed: %s" % seen)
	await wait(1.0)
	var eye := Camera3D.new()
	root.add_child(eye)
	for n: Node3D in there.call():
		eye.look_at_from_position(n.global_position + t.basis.y * (1.5 if n.get_child(0) is MultiMeshInstance3D else -0.4) + (t.origin - n.global_position).slide(t.basis.y).normalized().rotated(t.basis.y, 0.9) * 1.9, n.global_position + t.basis.y * 0.3, t.basis.y)
		eye.make_current()
		await picture("stuck_%d" % n.get_child_count())


## The police cameras on the walls near here.
func _cameras() -> void:
	var near := func() -> Array: return boot.get("entities").nodes.values().filter(func(n: Node3D) -> bool: return n is StuckThing)
	await until(func() -> bool: return near.call().size() > 0, 20.0)
	check(near.call().size() > 0, "cameras hang here: %d" % near.call().size())
	var eye := Camera3D.new()
	root.add_child(eye)
	var i := 0
	for n: Node3D in near.call():
		var t := n.global_transform
		eye.look_at_from_position(t * Vector3(0.7, -0.25, -0.9), t * Vector3(0, 0.07, 0.05), t.basis.y)
		eye.make_current()
		await picture("camera_%d" % i)
		eye.global_transform = t.translated_local(Vector3(0, 0.08, -0.3))
		await picture("camera_%d_sees" % i)
		i += 1


## Shoots it out with the robbers in the gorge until one side is down.
func _robbers() -> void:
	await face(nearest(func(_id: int) -> bool: return true))
	await picture("robber")
	await tap(KEY_T)
	await wait(1.0)
	var end := Time.get_ticks_msec() + 25000
	while Time.get_ticks_msec() < end and not fight.call("is_down"):
		var foe := nearest(func(id: int) -> bool: return fight.get("people").how(id) == "Up")
		if foe < 0:
			break
		await face(foe)
		await shoot()
		if fight.call("loaded") == 0:
			await tap(KEY_R)
	print("robbers: ", seen, " hurt ", fight.get("hurt"))
	check(seen.has("Hit") or fight.get("hurt")["blood"] < 1.0, "somebody is hit")
	await until(func() -> bool: return fight.call("is_down"), 12.0)
	check(fight.call("is_down"), "the robbers put a lone player down")
	await wait(2.5)
	var lies: PersonRig = boot.get("entities").people[game.call("local_state")["id"]]
	var over: float = lies.global_basis.y.dot(root.get_viewport().get_camera_3d().global_position - lies.eye_transform().origin)
	check(over > 0.4, "the view is over them, not in their collar: %.2f m above their eyes" % over)
	check(boot.get("ui").state.markers.is_empty() and not boot.get("ui").hud.tips.visible, "and nothing lies over the words about it")
	await picture("down")
	key(KEY_F, true)
	await until(func() -> bool: return fight.get("wakes_in") >= 0.0, 12.0)
	key(KEY_F, false)
	check(fight.get("wakes_in") >= 0.0, "letting go ends it")
	await picture("dead")
	await until(func() -> bool: return fight.get("wakes_in") < 0.0 and not fight.call("is_down"), 20.0)
	check(not fight.call("is_down"), "and they wake again: %s" % [fight.get("hurt")])
	await wait(0.5)
	await picture("woken")
	print("woke with ", fight.get("kit"), " at ", boot.get("ui").state.place)


## The firing range at the counter, by the player's own keys: every gun fires, those that can go on firing do, and
## every gun is loaded.
## To the range from the gun locker, each of `--guns=a,b,c` tried there, and back again.
func _range() -> void:
	var ids := ["ostrell_sp2", "ostrell_p9", "harrow_breaker"]
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--guns="):
			ids = Array(a.trim_prefix("--guns=").split(","))
	var ui: Node = boot.get("ui")
	var lane: FiringRange = fight.get("lane")
	var own: Array = fight.get("kit")["guns"].duplicate(true)
	await go_to("term_guns")
	await open_counter("term_guns", "shelf")
	press_row("try:" + ids[0])
	await until(func() -> bool: return lane.lane >= 0 and lane._carrier != null, 20.0)
	check(lane.lane == 0 and ui.screen == null, "trying a gun goes to a lane of the range")
	await wait(0.2)
	check(ui.state.markers.is_empty(), "no marker lies over the target or the lane's screen: %s" % [ui.state.markers])
	await picture("range_arrive", 0.6)
	for id: String in ids:
		if id != ids[0]:
			await tap(KEY_F)
			await until(func() -> bool: return ui.screen_name == "range", 3.0)
			if id == ids[1]:
				await picture("range_screen")
			press_row("gun:" + id)
		await until(func() -> bool: return fight.call("gun").get("id", "") == id and fight.get("hands")["raised"] > 0.95 and lane._speed == 0.0 and ui.screen == null, 6.0)
		check(fight.call("gun").get("id", "") == id, "%s in hand at the range" % id)
		check(fight.get("kit")["guns"].size() == 1, "and nothing else")
		await picture("range_" + id)
		_aim_at(lane)
		click(MOUSE_BUTTON_RIGHT, true)
		await wait(1.0)
		_aim_at(lane)
		await picture("range_" + id + "_aim")
		var modes: Array = fight.call("spec")["modes"]
		var auto: bool = modes[mini(fight.call("gun")["mode"], modes.size() - 1)] == "Auto"
		click(MOUSE_BUTTON_LEFT, true)
		await until(func() -> bool: return lane.shots > 0, 3.0)
		await picture("range_" + id + "_firing", 0.0)
		await wait(0.8 if auto else 0.1)
		click(MOUSE_BUTTON_LEFT, false)
		click(MOUSE_BUTTON_RIGHT, false)
		await wait(0.5)
		var got := lane.results()
		check(got["shots"] >= (4 if auto else 1), "%s fires: %s" % [id, got])
		check(got["hits"] > 0, "%s leaves holes in the paper" % id)
		await picture("range_" + id + "_holes", 0.0)
		var left: int = fight.call("loaded")
		seen.erase("ReloadDone")
		await tap(KEY_R)
		await until(func() -> bool: return seen.has("ReloadDone"), 25.0)
		await wait(0.1)
		check(fight.call("loaded") > left, "%s loads: %d after %d" % [id, fight.call("loaded"), left])
	# Out to fifty metres with new paper.
	await tap(KEY_F)
	await until(func() -> bool: return ui.screen_name == "range", 3.0)
	press_row("far:50")
	await wait(1.5)
	await picture("range_carrier", 0.0)
	await until(func() -> bool: return lane._far == 50.0, 12.0)
	check(lane._far == 50.0 and lane.holes.is_empty(), "the paper runs out to 50 m with no holes")
	await picture("range_far")
	# And to the end of the range, where a gun with a scope still hits it.
	await tap(KEY_F)
	await until(func() -> bool: return ui.screen_name == "range", 3.0)
	press_row("far:100")
	await until(func() -> bool: return lane._far == 100.0, 15.0)
	check(lane._far == 100.0, "and to 100 m")
	if fight.call("spec")["zoom"] > 2.0:
		click(MOUSE_BUTTON_RIGHT, true)
		await wait(1.5)
		for i in 3:
			_aim_at(lane)
			await wait(0.1)
			click(MOUSE_BUTTON_LEFT, true)
			await wait(0.1)
			click(MOUSE_BUTTON_LEFT, false)
			if i == 0:
				await picture("range_100", 0.0)
			await wait(2.5)
		click(MOUSE_BUTTON_RIGHT, false)
		await wait(0.5)
		check(lane.results()["hits"] > 0, "hit at 100 m: %s" % [lane.results()])
		await picture("range_100_holes")
	await tap(KEY_F)
	await until(func() -> bool: return ui.screen_name == "range", 3.0)
	press_row("leave")
	await until(func() -> bool: return ui.screen_name == "shelf", 8.0)
	check(lane.lane < 0 and ui.screen_name == "shelf", "leaving goes back to the counter")
	check(fight.get("kit")["guns"].size() == own.size() and fight.get("kit")["guns"][0]["id"] == own[0]["id"], "with their own guns again")
	await picture("range_back")
	await tap(KEY_ESCAPE)


## Through the door in the street to the range, and out by the same door.
func _door() -> void:
	var lane: FiringRange = fight.get("lane")
	await go_to("way_range")
	await picture("door")
	await tap(KEY_F)
	await until(func() -> bool: return lane.lane >= 0 and lane._carrier != null, 20.0)
	check(lane.lane >= 0, "the door leads to a lane")
	await picture("door_in", 0.8)
	fight.call("ask", {"type": "LeaveRange"})
	await until(func() -> bool: return lane.lane < 0, 8.0)
	await wait(1.5)
	check(lane.lane < 0, "and out again")
	await picture("door_out")


## Points the view at the middle of the paper.
func _aim_at(lane: FiringRange) -> void:
	var camera: Camera3D = boot.get("camera")
	var me: Transform3D = game.call("transform_of", game.call("local_state")["id"])
	var way: Vector3 = camera.global_basis.inverse() * ((lane._place.global_transform * Vector3(FiringRange.LANES[lane.lane], FiringRange.MIDDLE, -lane._far)) - (me.origin + me.basis.y * 1.68))
	var c: Node = boot.get("ui").controls
	c.yaw = wrapf(c.yaw - atan2(way.x, -way.z), -PI, PI)
	c.pitch += atan2(way.y, Vector2(way.x, way.z).length())


## Each of `--guns=a,b,c` in hand, aimed, just fired, and halfway through loading. Two guns at a time.
func _types() -> void:
	var ids: Array = []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--guns="):
			ids = Array(a.trim_prefix("--guns=").split(","))
	for from in range(0, ids.size(), 2):
		game.call("request", TryList.ask(["arm", ids.slice(from, from + 2)]))
		await wait(1.5)
		for i in mini(2, ids.size() - from):
			var id: String = ids[from + i]
			await tap(KEY_T)
			await until(func() -> bool: return fight.call("in_hand") == i and fight.get("hands")["raised"] > 0.95, 4.0)
			check(fight.call("in_hand") == i, "%s in hand" % id)
			await picture(id + "_1ready")
			click(MOUSE_BUTTON_RIGHT, true)
			await wait(1.2)
			check(await _sights(id) < 1.5, "%s: its sights are on the middle of the picture" % id)
			await picture(id + "_2aim")
			var before: int = fight.call("loaded")
			click(MOUSE_BUTTON_LEFT, true)
			await until(func() -> bool: return fight.call("loaded") < before, 2.5)
			check(fight.call("loaded") < before, "%s fires" % id)
			await picture(id + "_3shot", 0.0)
			click(MOUSE_BUTTON_LEFT, false)
			click(MOUSE_BUTTON_RIGHT, false)
			await wait(0.4)
			seen.erase("ReloadDone")
			await tap(KEY_R)
			await wait(float(fight.call("spec")["reload"]) * 0.4)
			await picture(id + "_4load", 0.0)
			await until(func() -> bool: return seen.has("ReloadDone"), 16.0)
			check(seen.has("ReloadDone"), "%s loads" % id)


## How far the line of the sights is off the middle on average, degrees. They wander, so it takes a while.
func _sights(id: String) -> float:
	var gun: GunModel = fight.get("people")._all[game.call("local_state")["id"]].gun
	var off := Vector2.ZERO
	var at := Vector3.ZERO
	for i in 60:
		await process_frame
		var cam: Transform3D = boot.get("camera").global_transform
		var seen_as := cam.affine_inverse() * gun.global_transform
		var along := -seen_as.basis.z.normalized()
		off += Vector2(rad_to_deg(along.x), rad_to_deg(along.y)) / 60.0
		at += seen_as * gun.eye_shouldered(false) / 60.0
	print("  %s points %s off, its eye is %s from the eye, sway %.2f" % [id, off, at, fight.get("hands")["sway"]])
	return off.length() + Vector2(at.x, at.y).length() * 200.0 # nearer or further hardly matters


## The gunfight of the test menu, `--row=` counted from the first: every gun is fired and loaded at the way
## in, then the rest is fought from behind the rover.
func _gorge() -> void:
	var row := 0
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--row="):
			row = int(a.trim_prefix("--row="))
	var rows: Array = TryList.ALL.filter(func(r: Dictionary) -> bool: return r["title"].begins_with("A gunfight"))
	for a: Array in rows[row]["asks"]:
		game.call("request", TryList.ask(a))
	await wait(3.0)
	await picture("gorge")
	var guns: Array = fight.get("kit")["guns"]
	check(guns.size() == rows[row]["asks"][1][1].size(), "the guns are there: %s" % [guns.map(func(g: Dictionary) -> String: return g["name"])])
	for i in guns.size():
		await tap(KEY_T)
		await until(func() -> bool: return fight.get("hands")["raised"] > 0.95, 3.0)
		var name: String = guns[i]["id"]
		await picture(name + "_ready")
		var before: int = fight.call("loaded")
		click(MOUSE_BUTTON_LEFT, true)
		await wait(0.12)
		await picture(name + "_shot", 0.0)
		await wait(0.5)
		click(MOUSE_BUTTON_LEFT, false)
		check(fight.call("loaded") < before, "%s fires: %d of %d left" % [name, fight.call("loaded"), before])
		click(MOUSE_BUTTON_RIGHT, true)
		await wait(1.0)
		await picture(name + "_aim")
		click(MOUSE_BUTTON_RIGHT, false)
		await wait(0.3)
		seen.erase("ReloadDone")
		await tap(KEY_R)
		var long: float = fight.call("spec")["reload"]
		for part_way: float in [0.22, 0.45, 0.7]:
			await wait(long * 0.22)
			await picture("%s_load_%d" % [name, int(part_way * 100)], 0.0)
		await until(func() -> bool: return seen.has("ReloadDone"), 16.0)
		check(seen.has("ReloadDone"), "%s loads" % name)
	while fight.call("in_hand") != 0:
		await tap(KEY_T)
		await wait(0.4)
	var end := Time.get_ticks_msec() + 45000
	var hits := 0
	while Time.get_ticks_msec() < end and not fight.call("is_down"):
		var foe := nearest(func(id: int) -> bool: return fight.get("people").how(id) == "Up" and fight.get("people").is_wanted(id))
		if foe < 0:
			break
		await face(foe)
		click(MOUSE_BUTTON_RIGHT, true)
		await wait(0.4)
		await shoot()
		if seen.get("Hit", 0) > hits and hits < 3:
			hits = seen["Hit"]
			await picture("hit_%d" % hits, 0.0)
		if seen.get("Stung", 0) == 1:
			seen["Stung"] = 2
			await picture("stung", 0.0)
		if fight.call("loaded") == 0:
			click(MOUSE_BUTTON_RIGHT, false)
			await tap(KEY_R)
			await wait(1.0)
	click(MOUSE_BUTTON_RIGHT, false)
	await picture("after")
	check(seen.has("Shout"), "they call out")
	check(seen.has("Hit") or fight.call("is_down"), "somebody is hit: %s" % seen)


## Murders whoever is nearest in the street, and is taken to Hale for it.
func _town() -> void:
	await tap(KEY_T)
	await wait(1.5)
	var foe := nearest(func(id: int) -> bool: return fight.get("people").get("_all")[id].pieces.is_empty()) # no armour
	var end := Time.get_ticks_msec() + 25000
	while Time.get_ticks_msec() < end and not fight.call("is_down") and fight.get("prison").is_empty() and not fight.get("record").get("wanted", false):
		await face(foe)
		await shoot()
		if fight.call("loaded") == 0:
			await tap(KEY_R)
			await wait(1.5)
	print("town: ", seen, " record ", fight.get("record"), " shot at ", fight.get("people").how(foe))
	if not fight.call("is_down"):
		fight.call("ask", {"type": "GiveUp"})
	await until(func() -> bool: return not fight.get("prison").is_empty(), 25.0)
	check(not fight.get("prison").is_empty(), "the guards lock them up: %s" % [fight.get("prison")])
	await wait(1.5)
	await picture("prison")
	boot.get("ui").open("wrist", "Law")
	await wait(0.3)
	await picture("sentence")


func nearest(which: Callable) -> int:
	var me: int = game.call("local_state")["id"]
	var here: Vector3 = game.call("transform_of", me).origin
	var best := -1
	var near := 200.0
	for id: int in boot.get("entities").people:
		var d := here.distance_to(game.call("transform_of", id).origin)
		if id != me and d < near and which.call(id):
			near = d
			best = id
	return best


## Turns the player's eyes to someone's chest. True once they look at it.
func face(id: int) -> bool:
	var me: int = game.call("local_state")["id"]
	var c: Node = boot.get("ui").controls
	for i in 200:
		var t: Transform3D = game.call("transform_of", me)
		var o: Transform3D = game.call("transform_of", id)
		var eye: Transform3D = boot.get("entities").people[me].eye_transform()
		var way: Vector3 = (o.origin + o.basis.y * (1.2 if fight.get("people").how(id) == "Up" else 0.2) - eye.origin).normalized()
		var ahead: Vector3 = -boot.get("camera").global_basis.z
		var turn := ahead.slide(t.basis.y).signed_angle_to(way.slide(t.basis.y), t.basis.y)
		var up := asin(clampf(way.dot(t.basis.y), -1, 1)) - asin(clampf(ahead.dot(t.basis.y), -1, 1))
		if absf(turn) < 0.004 and absf(up) < 0.004:
			return true
		c.yaw = wrapf(c.yaw + clampf(turn, -0.1, 0.1), -PI, PI)
		c.pitch = clampf(c.pitch + clampf(up, -0.1, 0.1), -1.5, 1.5)
		await process_frame
	return false


func shoot() -> void:
	click(MOUSE_BUTTON_LEFT, true)
	await wait(0.08)
	click(MOUSE_BUTTON_LEFT, false)
	await wait(0.2)


func _done() -> void:
	pass


func check(ok: bool, what: String) -> void:
	print("ok   " if ok else "FAIL ", what)
	if not ok:
		failed += 1


func wait(seconds: float) -> void:
	await create_timer(seconds).timeout


func until(done: Callable, seconds: float) -> void:
	var end := Time.get_ticks_msec() + int(seconds * 1000)
	while not done.call() and Time.get_ticks_msec() < end:
		await process_frame


func key(code: Key, down: bool) -> void:
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.keycode = code
	e.pressed = down
	Input.parse_input_event(e)


func tap(code: Key) -> void:
	key(code, true)
	await wait(0.08)
	key(code, false)
	await wait(0.15)


func click(button: MouseButton, down: bool, at := Vector2.ZERO) -> void:
	var e := InputEventMouseButton.new()
	e.position = at
	e.global_position = at
	e.button_index = button
	e.pressed = down
	Input.parse_input_event(e)


## Walks to a counter and presses use, which must bring up this screen.
func open_counter(point: String, screen: String) -> void:
	await go_to(point)
	await tap(KEY_F)
	await until(func() -> bool: return boot.get("ui").screen_name == screen, 3.0)
	check(boot.get("ui").screen_name == screen, "%s opens the %s screen: %s" % [point, screen, boot.get("ui").screen_name])


func _stored(id: String) -> int:
	var all: Array = boot.get("ui").state.shelf["stored"]
	for i in all.size():
		if all[i]["id"] == id:
			return i
	return -1


func press_row(id: String) -> void:
	var ui: Node = boot.get("ui")
	for b: Button in ui.screen.find_children("*", "Button", true, false):
		if str(b.get_meta("key", "")) == id:
			b.pressed.emit()
			return
	check(false, "no row %s" % id)


## Turns towards a point of the nearest place that has it, and walks there.
func go_to(point: String) -> void:
	var me: int = game.call("local_state")["id"]
	var at := Vector3.INF
	for p: Node3D in boot.get("entities").places.values():
		for q: Dictionary in p.points():
			var here: Vector3 = p.global_transform * Vector3(q["at"][0], q["at"][1], q["at"][2])
			if q["name"] == point and here.distance_to(game.call("transform_of", me).origin) < at.distance_to(game.call("transform_of", me).origin):
				at = here
	var end := Time.get_ticks_msec() + 25000
	var walking := false
	var trail := PackedVector3Array()
	while Time.get_ticks_msec() < end:
		var t: Transform3D = game.call("transform_of", me)
		var way: Vector3 = (at - t.origin).slide(t.basis.y)
		if way.length() < 0.9:
			break
		var found: Dictionary = game.call("way_to", at) # round whatever stands between
		if found.has("trail"):
			trail = found["trail"]
		var flat := func(p: Vector3) -> float: return (p - t.origin).slide(t.basis.y).length()
		var near := 0
		for i in trail.size():
			if flat.call(trail[i]) < flat.call(trail[near]):
				near = i
		for i in range(near, trail.size()):
			if flat.call(trail[i]) > 0.8:
				way = (trail[i] - t.origin).slide(t.basis.y)
				break
		var ahead: Vector3 = -boot.get("camera").global_basis.z.slide(t.basis.y).normalized()
		var turn := ahead.signed_angle_to(way.normalized(), t.basis.y)
		var c: Node = boot.get("ui").controls
		c.yaw = wrapf(c.yaw + clampf(turn, -0.08, 0.08), -PI, PI)
		if (absf(turn) < 0.4) != walking:
			walking = not walking
			key(KEY_W, walking)
		await process_frame
	key(KEY_W, false)
	await wait(0.4)
	var left: float = at.distance_to(game.call("transform_of", me).origin)
	check(left < 1.3, "walks to %s: %.1f m away" % [point, left])


func picture(name: String, settle := 0.2) -> void:
	if shots == "":
		return
	if settle > 0.0:
		await wait(settle)
	RenderingServer.render_loop_enabled = true
	for i in (3 if name == "start" else 1): # any longer and the server lowers the gun for want of input
		await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(shots.path_join(name + ".png"))
	RenderingServer.render_loop_enabled = false
	await wait(1.5) # a slow frame leaves the client behind the server, which drops late input
