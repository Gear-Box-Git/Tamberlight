extends SceneTree
## godot --headless --path client -s res://boot/tests/run.gd
## What a player is offered beside a real door, seat, crate and job board.

var failed := 0
var checks := 0


class Things:
	extends Node3D
	var nodes := {}
	var places := {}
	var ships := {}
	var crates := {}
	var goods := {}
	var people := {}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var all := Things.new()
	root.add_child(all)
	var vantry := Place.new()
	vantry.place = "vantry"
	all.add_child(vantry)
	all.places[1] = vantry
	var tern := ShipModel.create("tern")
	tern.position = Vector3(1000, 50, 0)
	all.add_child(tern)
	all.ships[2] = tern
	var crate := Node3D.new()
	crate.position = Vector3(500, 0, -1)
	all.add_child(crate)
	all.nodes[3] = crate
	all.crates[3] = "cold_medicine"
	await process_frame
	var hands := Hands.new(all)
	var me := {"context": "foot", "person": {"carrying": null, "stance": "Stand"}, "pose": {"frame": {"Body": 7}, "pos": [500.0, 0.0, 0.0], "rot": [0.0, 0.0, 0.0, 1.0]}}
	var use := func(id: String) -> bool: return id == "use"

	# The clinic door, from both sides of the button.
	var door := Vector3(69.0, 0.3, 2.05)
	expect(offer(hands, me, -1, door + Vector3(0, 0, 1), door), ["Open the door"])
	expect(hands.press(me, -1, use), {"type": "Interact", "target": 1, "point": "door_clinic"})
	expect(hands.press(me, -1, func(_id: String) -> bool: return false), {})
	vantry.set_point("door_clinic", 1.0, 0.0)
	expect(offer(hands, me, -1, door + Vector3(0, 0, 1), door), ["Shut the door"])
	expect(offer(hands, me, -1, door + Vector3(0, 0, 1), door + Vector3(0, 0, 9)), [])

	# The pilot's seat, only from inside the ship.
	var seat: Vector3 = tern.global_transform * tern.data.seat("pilot")["pos"]
	expect(offer(hands, me, 2, seat + Vector3(0, 0, 1), seat), ["Take the pilot's seat"])
	expect(hands.press(me, 2, use), {"type": "Interact", "target": 2, "point": "seat_pilot"})
	expect(offer(hands, me, -1, seat + Vector3(0, 0, 1), seat), [])

	# The button beside the entry steps, from the ground but not from inside.
	var button: Vector3 = tern.global_transform * Vector3(tern.data.door("door_side")["buttons"][0])
	var ground := button + Vector3(1.4, 0, 0)
	ground.y = tern.global_position.y + tern.data.ground
	expect(offer(hands, me, -1, ground, button), ["Open the door"])
	expect(hands.press(me, -1, use), {"type": "Interact", "target": 2, "point": "door_side"})
	expect(offer(hands, me, 2, ground, button), [])

	# A crate: lift it, then put it down in front.
	expect(offer(hands, me, -1, Vector3(500, 0, 0), crate.position), ["Pick up the crate"])
	expect(hands.press(me, -1, use), {"type": "PickUp", "item": 3})
	me["person"]["carrying"] = 3
	expect(offer(hands, me, 2, Vector3(500, 0, 0), crate.position), ["Strap it down", "Put down"])
	expect(offer(hands, me, -1, Vector3(500, 0, 0), crate.position), ["Put down"])
	var down := hands.press(me, -1, func(id: String) -> bool: return id == "put_down")
	expect(is_equal_approx(down["pose"]["pos"][2], -Hands.PUT_DOWN), true)
	expect(down["strap"], false)

	# Shops and trade, only where they are switched on. A tonne of freight is not for carrying.
	me["person"]["carrying"] = null
	var counter := Vector3(30.7, 0.3, 9.0)
	var other := Node3D.new()
	other.position = Vector3(500, 0, 300)
	all.add_child(other)
	all.people[4] = other
	expect(offer(hands, me, -1, counter + Vector3(0, 0, 1), counter), [])
	expect(offer(hands, me, -1, other.position + Vector3(0, 0, 2), other.position), [])
	me["deals"] = {"open": true}
	expect(offer(hands, me, -1, counter + Vector3(0, 0, 1), counter), ["Buy and sell"])
	expect(hands.press(me, -1, use), {"screen": "trade"})
	expect(offer(hands, me, -1, other.position + Vector3(0, 0, 2), other.position), ["Trade with them"])
	expect(hands.press(me, -1, use), {"type": "Deal", "value": {"type": "Swap", "with": 4}})
	var freight := CargoCrate.create("food_tonne")
	freight.position = crate.position
	all.add_child(freight)
	all.nodes[3] = freight
	all.crates[3] = freight
	expect(offer(hands, me, -1, Vector3(500, 0, 0), crate.position), [])

	# A passenger can only get up.
	me["person"] = {"carrying": null, "stance": "Seated"}
	expect(offer(hands, me, 2, seat, seat + Vector3.FORWARD), ["Stand up"])
	expect(hands.press(me, 2, use), {"type": "LeaveSeat"})

	# Flying: the tower answers near its port, and only until it has cleared you.
	me = {"context": "pilot", "here": "oru", "landing": {}}
	expect(offer(hands, me, 2, seat, seat + Vector3.FORWARD), ["Call the tower", "Leave the seat"])
	expect(hands.press(me, 2, func(id: String) -> bool: return id == "tower"), {"type": "HailTower", "station": 7})
	me["landing"] = {"state": "cleared"}
	expect(offer(hands, me, 2, seat, seat + Vector3.FORWARD), ["Leave the seat"])

	# The server says when a crate is strapped down and let go.
	var entities: Node3D = load("res://boot/entities.gd").new()
	var held := CargoCrate.create("cold_medicine")
	entities.crates[9] = held
	for on: bool in [true, false]:
		entities._on_event({"type": "CrateStrapped", "id": 9, "strapped": on})
		expect(held._straps.size() > 0 and held._straps.all(func(n: Node3D) -> bool: return n.visible == on), true)
	held.free()
	entities.free()

	# The outside view: behind and above, all the way round, and never through what is in the way.
	var out := ShipView.new()
	var free := func(_way: Vector3, _r: float) -> float: return 1.0
	var at := out.place(Transform3D(), 40.0, Vector2.ZERO, 1.0, 1.0, free)
	expect(at.origin.z > 30.0 and at.origin.y > 5.0 and (-at.basis.z).dot(-at.origin.normalized()) > 0.999, true)
	var left := out.place(Transform3D(), 40.0, Vector2(PI, 0), 1.0, 100.0, free)
	expect(left.origin.z < -30.0 and is_equal_approx(left.origin.y, at.origin.y), true)
	expect(out.place(Transform3D(), 40.0, Vector2(0, 9.0), 1.0, 100.0, free).origin.y < -35.0, true)
	expect(is_equal_approx(out.place(Transform3D(), 40.0, Vector2.ZERO, 0.5, 100.0, free).origin.length(), at.origin.length() / 2.0), true)
	expect(is_equal_approx(out.place(Transform3D(), 40.0, Vector2.ZERO, 1.0, 0.01, func(_way: Vector3, _r: float) -> float: return 0.25).origin.length(), at.origin.length() / 4.0), true)

	# On foot, one marker leads to the next step of the job.
	var guide: GDScript = load("res://boot/guide.gd")
	var st := UiState.new()
	st.context = "foot"
	all.goods[3] = "cold_medicine"
	var lead := func(goal: String, ship: int, carrying: bool) -> String:
		st.jobs = [{"goal": goal, "good": "cold_medicine", "cargo": "Medicine"}]
		var m: Array = guide.markers(st, all, Vector3(500, 0, 5), ship, carrying)
		return m[0]["name"] if m.size() == 1 and m[0]["distance"] > 0.0 else ""
	expect(lead.call("Load", -1, false), "Medicine")
	expect(lead.call("Load", -1, true), "Your ship")
	expect(lead.call("Sit", -1, false), "Your ship")
	expect(lead.call("Sit", 2, false), "Pilot's seat")
	expect(lead.call("Deliver", -1, true), "Clinic")
	expect(lead.call("Burn", 2, false), "")
	st.jobs = []
	expect(guide.markers(st, all, Vector3.ZERO, -1, false), [])
	st.offers = [{"guide": true}]
	expect(guide.markers(st, all, Vector3.ZERO, -1, false).size(), 1)

	await _outposts()
	await _warm_up()
	await _freeze_line()
	await _speed_test()

	print("boot: %d checks, %d failed" % [checks, failed])
	quit(1 if failed > 0 or checks < 51 else 0)


## Outposts come and go in flight, so building one must never hold a frame up for long.
## Everything given to the warm-up is drawn once and thrown away, and says so when it is done.
func _warm_up() -> void:
	var warm := WarmUp.new()
	root.add_child(warm)
	var fixed := warm.get_child_count()
	var tree := Node3D.new()
	for i in 20:
		var m := MeshInstance3D.new()
		m.mesh = BoxMesh.new()
		tree.add_child(m)
	warm.show_all(tree)
	tree.free()
	warm.show_effects()
	expect(warm.is_done(), false)
	var frames := 0
	while not warm.is_done() and frames < 200:
		await process_frame
		frames += 1
	await process_frame
	expect(warm.is_done(), true)
	expect(warm.get_child_count(), fixed)
	expect(warm.find_children("*", "GPUParticles3D", true, false).size(), 0)
	warm.free()


## A slow frame gets a line that names what the game was doing in it.
func _freeze_line() -> void:
	var log := FrameLog.begin(self)
	await process_frame
	await process_frame
	var before := log.freezes
	FrameLog.doing("a slow test")
	OS.delay_msec(80)
	await process_frame
	await process_frame
	expect(log.freezes > before, true)
	var text := FileAccess.get_file_as_string("user://" + FrameLog.FILE)
	var found := Array(text.split("\n")).filter(func(l: String) -> bool: return l.begins_with("freeze") and l.contains("a slow test 8"))
	expect(found.size(), 1)
	expect(FrameLog.begin(self) == log, true)


## F8 gives one line for each view, and the clock and the view move on while it times.
func _speed_test() -> void:
	expect(SpeedTest.SHOW.filter(func(v: String) -> bool: return not SpeedViews.VIEWS.has(v)), [])
	var test: SpeedTest = load(SpeedTest.SCENE).instantiate()
	test.views = ["hangar", "ships_22"]
	test.settle = 0.05
	test.timed = 0.1
	test.write_file = false
	test.back = false
	root.add_child(test)
	var report: String = await test.finished
	var lines := report.strip_edges().split("\n")
	expect(lines.size(), 4)
	expect(lines[3].begins_with("ships_22"), true)
	expect(test._stage.find_children("*", "ShipModel", true, false).size() + test._stage._flames.size(), 22 + 21)
	await process_frame
	test.free()


func _outposts() -> void:
	var scenery: Node3D = (load("res://boot/scenery.gd") as GDScript).new()
	root.add_child(scenery)
	await process_frame
	var fort: Place = scenery.open("harrow_garage", 8, true)
	expect(scenery.open("harrow_garage", 8, true), fort)
	expect(scenery.find("harrow_garage", Vector3.ZERO), fort)
	# The server says how the doors stand long before they are built.
	fort.set_point("door_side", 1.0)
	expect(fort.is_built, false)
	var frames := 0
	while not fort.is_built and frames < 6000:
		await process_frame
		frames += 1
	expect(fort.is_built, true)
	expect(fort.points().size() > 0, true)
	expect(fort.point_open("door_side"), 1.0)
	expect(fort.get_node("standin_terrain").visible, false)
	var whole := Place.new()
	whole.place = "harrow_garage"
	root.add_child(whole)
	expect(fort.find_children("*", "", true, false).size(), whole.find_children("*", "", true, false).size())
	scenery.shut(fort)
	await process_frame
	expect(is_instance_valid(fort), false)
	expect(scenery.find("harrow_garage", Vector3.ZERO), null)


func offer(hands: Hands, me: Dictionary, ship: int, feet: Vector3, at: Vector3) -> Array:
	var eyes := feet + Vector3(0, 1.6, 0)
	var camera := Transform3D(Basis(), eyes).looking_at(at + Vector3(0, 1.0, 0))
	return hands.look(me, ship, feet, camera).map(func(p: Dictionary) -> String: return p["text"])


func expect(got: Variant, want: Variant) -> void:
	checks += 1
	if got != want:
		failed += 1
		push_error("check %d: got %s, wanted %s" % [checks, got, want])
