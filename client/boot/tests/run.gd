extends SceneTree
## godot --headless --path client -s res://boot/tests/run.gd
## What a player is offered beside a real door, seat, crate and job board.

var failed := 0
var checks := 0


class Things:
	extends Node3D
	var rovers := {}
	var nodes := {}
	var places := {}
	var bases := {}
	var ships := {}
	var crates := {}
	var goods := {}
	var people := {}
	var players := {}
	var locks := {}
	var unseen := {}
	var prizes := {}


## Stands in for the scene that has the people about.
class Passing extends Node3D:
	var all := []
	func people() -> Array: return all


## Stands in for an outpost with one desk.
class Desks extends Node3D:
	var place := "ostrell_bastion"
	var desk := "term_shop"
	func points() -> Array: return [{"name": desk, "kind": "terminal", "at": [0.0, 0.0, 0.0], "radius": 1.8}]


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
	var hands: RefCounted = load("res://boot/hands.gd").new(all) # naming the class would load it before the Game node is known
	var me := {"context": "foot", "person": {"carrying": null, "stance": "Stand"}, "pose": {"frame": {"Body": 7}, "pos": [500.0, 0.0, 0.0], "rot": [0.0, 0.0, 0.0, 1.0]}}
	var use := func(id: String) -> bool: return id == "use"

	# The clinic door, from both sides of the button.
	var door := Vector3(69.0, 0.3, 2.05)
	expect(offer(hands, me, -1, door + Vector3(0, 0, 1), door), ["Open the door"])
	expect(hands.press(me, -1, use), {"type": "Interact", "target": 1, "point": "door_clinic"})
	expect(hands.press(me, -1, func(_id: String) -> bool: return false), {})
	# Right up against it, past the spot its button is at.
	expect(offer(hands, me, -1, door + Vector3(0.2, 0, 0.65), door + Vector3(0.2, 1, 4)), ["Open the door"])
	expect(offer(hands, me, -1, door + Vector3(0.2, 0, 0.5), door + Vector3(6, 1, 0.5)), [])
	# What a story asks for comes first, also half a metre further off and at eye height. Then the door is there again.
	var notice := {"act": "Look", "position": door + Vector3(0.5, 1.6, 0), "up": Vector3.UP, "radius": 1.3, "text": "Read the notice"}
	expect(offer(hands, me.merged({"marks": [notice]}), -1, door + Vector3(0, 0, 1), door), ["Read the notice"])
	expect(hands.press(me, -1, use), {"type": "Story", "value": "Look"})
	expect(offer(hands, me, -1, door + Vector3(0, 0, 1), door), ["Open the door"])
	# Nor does somebody passing by take the door's place, with full hands or not. Once it is open they can be talked to.
	var passing := Passing.new()
	hands.scene = passing
	passing.all = [{"at": door + Vector3(0.2, 0, 0.4), "name": "Petra Kaplan", "resident": 12}]
	expect(offer(hands, me, -1, door + Vector3(0, 0, 1), door), ["Open the door"])
	var full := me.merged({"person": {"carrying": 3, "stance": "Stand"}}, true)
	expect(offer(hands, full, -1, door + Vector3(0, 0, 1), door), ["Put down", "Open the door"])
	vantry.set_point("door_clinic", 1.0, 0.0)
	expect(offer(hands, me, -1, door + Vector3(0, 0, 1), door), ["Talk to Petra Kaplan"])
	# Of two in a story, whoever it waits for, even when the other stands a step nearer.
	passing.all = [{"at": door + Vector3(0.2, 0, 0.1), "name": "Ines Marrow", "who": "ines"}, {"at": door + Vector3(-0.3, 0, -0.7), "name": "Sefa Marrow", "who": "sefa", "awaited": true}]
	expect(offer(hands, me, -1, door + Vector3(0, 0, 1), door), ["Talk to Sefa Marrow"])
	hands.scene = null
	passing.free()
	expect(offer(hands, me, -1, door + Vector3(0, 0, 1), door), ["Shut the door"])
	expect(offer(hands, me, -1, door + Vector3(0, 0, 1), door + Vector3(0, 0, 9)), [])

	# A fort's gate, by someone who arrives outside it.
	var fort := Place.new()
	fort.place = "ostrell_canyon_fort"
	fort.position = Vector3(0, 0, 3000)
	all.add_child(fort)
	all.places[5] = fort
	expect(offer(hands, me, -1, Vector3(1.5, 0, 3000 - 42.0), Vector3(3.4, 0, 3000 - 37.8)), ["Open the gate"])
	expect(hands.press(me, -1, use), {"type": "Interact", "target": 5, "point": "bay_gate"})

	# First Landing: old switches, the generator and a door that needs it. None can be put back, so then nothing is offered,
	# and its lamps burn only while the generator runs.
	var ruin := Place.new()
	ruin.place = "first_landing"
	ruin.position = Vector3(0, 0, 9000)
	all.add_child(ruin)
	all.places[6] = ruin
	for i in 600:
		if ruin.is_built: break
		await process_frame
	for old: Array in [["term_power_2", "Throw the old switch", false], ["term_start", "Start the old generator", true], ["door_old_school", "Open the door", true]]:
		var p: Dictionary = ruin.points().filter(func(q: Dictionary) -> bool: return q["name"] == old[0])[0]
		var at := ruin.to_global(Place._v(p["at"]))
		expect(offer(hands, me, -1, at + Vector3(0.3, 0, 0.1), ruin.to_global(Place._v(p["origin"]))), [old[1]])
		expect(hands.press(me, -1, use), {"type": "Interact", "target": 6, "point": old[0]})
		expect([old[0], hands.use.has("why")], [old[0], old[2]])
		ruin.set_point(old[0], 1.0, 0.0)
		expect([old[0], offer(hands, me, -1, at + Vector3(0.3, 0, 0.1), ruin.to_global(Place._v(p["origin"])))], [old[0], []])
		expect([old[0], ruin.get_node("on_term_start").visible], [old[0], old[0] != "term_power_2"])
	ruin.set_point("term_start", 0.0, 0.0)
	expect(ruin.get_node("on_term_start").visible, false)
	all.places.erase(6)
	ruin.queue_free()

	# A ship desk in each hall opens the ships screen, with no tank to fill beside it. A lift says where it goes.
	var number := 20
	for hall: Array in [["corrin_hall", "term_call_1", "ride_1"], ["vantry_hall", "term_call_3", "ride_6"]]:
		var h := Place.new()
		h.place = hall[0]
		h.position = Vector3(0, 0, -3000 - number * 500)
		all.add_child(h)
		all.places[number] = h
		await process_frame
		var spot := func(name: String) -> Vector3:
			var p: Dictionary = h.points().filter(func(q: Dictionary) -> bool: return q["name"] == name)[0]
			return h.to_global(Place._v(p["at"]))
		var desk: Vector3 = spot.call(hall[1])
		expect(offer(hands, me, -1, desk + Vector3(0, 0, 0.8), desk), ["Ship desk"])
		expect(hands.press(me, -1, use), {"screen": "ships"})
		var button: Vector3 = spot.call(hall[2])
		expect(offer(hands, me, -1, button + Vector3(-0.6, 0, 0), button), ["Go to your hangar"])
		number += 1
	var bay := Place.new()
	bay.place = "pit_small"
	bay.position = Vector3(0, 0, -20000)
	all.add_child(bay)
	all.places[30] = bay
	await process_frame
	var up: Vector3 = bay.to_global(Place._v(bay.points().filter(func(q: Dictionary) -> bool: return q["name"] == "ride_ring")[0]["at"]))
	expect(offer(hands, me, -1, up + Vector3(0, 0, -0.6), up), ["Go up to the hall"])
	expect(hands.press(me, -1, use), {"type": "Interact", "target": 30, "point": "ride_ring"})
	# The marker for your ship leads to the lift, in the hall and in any other hangar, and to her in her own.
	# The way to a job board leads out of every hangar by its own lift.
	var ways: GDScript = load("res://boot/guide.gd")
	var on_foot := UiState.new()
	on_foot.context = "foot"
	var hers := 31
	for size: String in ["corrin_hangar", "bay_small", "bay_medium", "bay_large", "pit_small", "pit_medium", "pit_large"]:
		if not FileAccess.file_exists("res://assets/places/%s.json" % size):
			continue
		var home := Place.new()
		home.place = size
		home.position = Vector3(0, 0, -20000 - hers * 400)
		all.add_child(home)
		all.places[hers] = home
		for i in 600:
			if home.is_built and bay.is_built: break
			await process_frame
		var hall_at: Vector3 = all.places[20 if hers % 2 else 21].to_global(Vector3(5, 1, 5))
		var at_home := home.to_global(Vector3(0, 2, 0))
		var mine := {"mine": {"id": 77, "position": at_home, "distance": 200.0}}
		var first := func(from: Vector3, goal: String) -> String:
			on_foot.jobs = [{"goal": goal}] if goal != "" else []
			return ways.markers(on_foot, all, from, -1, false, [], mine)[0]["name"]
		expect([size, first.call(hall_at, "Enter"), first.call(bay.to_global(Vector3(3, 1, 3)), "Sit"), first.call(home.to_global(Vector3(3, 1, 3)), "Sit"), first.call(home.to_global(Vector3(3, 1, 3)), "")],
			[size, "Lift", "Lift", "Your ship", "Job board" if size == "corrin_hangar" else "Lift"])
		# The lifts stand in niches outside the rooms. The freight lift at Corrin counted as another hangar, so the
		# marker led to the other lift.
		var car: Dictionary = home.data["spawns"].filter(func(p: Dictionary) -> bool: return p["name"] == "car_ring")[0]
		expect([size, first.call(home.to_global(Place._v(car["at"])), "Sit")], [size, "Your ship"])
		for job: String in ways.DROPS:
			for to: Array in ways.DROPS[job].filter(func(d: Array) -> bool: return d[0] == size):
				on_foot.jobs = [{"goal": "Deliver", "to": job}]
				expect([size, job, ways.markers(on_foot, all, home.to_global(Vector3(3, 1, 3)), -1, true, [], mine)[0]["name"]], [size, job, to[1]])
		all.places.erase(hers)
		home.queue_free()
		hers += 1

	# The pilot's seat, only from inside the ship.
	var seat: Vector3 = tern.global_transform * tern.data.seat("pilot")["pos"]
	expect(offer(hands, me, 2, seat + Vector3(0, 0, 1), seat), ["Take the pilot's seat"])
	expect(hands.press(me, 2, use), {"type": "Interact", "target": 2, "point": "seat_pilot"})
	expect(offer(hands, me, -1, seat + Vector3(0, 0, 1), seat), [])

	# The drawers under the Tern's bench: the one looked at, open and shut, and nothing is asked of the server.
	for n in [1, 5]:
		var drawer: Node3D = tern.find_child("drawer_bench_%d" % n, true, false)
		var eyes := drawer.global_position + Vector3(0, 0.9, 1.0)
		var looking := Transform3D(Basis.looking_at(drawer.global_position - eyes), eyes)
		var stand := eyes - Vector3(0, 1.65, 0)
		expect(hands.look(me, 2, stand, looking).map(func(p: Dictionary) -> String: return p["text"]), ["Open the drawer"])
		expect(String(hands.use["drawer"]), "drawer_bench_%d" % n)
		expect(hands.press(me, 2, use), {})
		tern.set_group("drawer_bench_%d" % n, 1.0)
		looking = Transform3D(Basis.looking_at(drawer.global_position - eyes), eyes)
		expect(hands.look(me, 2, stand, looking).map(func(p: Dictionary) -> String: return p["text"]), ["Shut the drawer"])
		tern.set_group("drawer_bench_%d" % n, 0.0)

	# Nobody can sit on a bench yet, so none is offered.
	for p: Dictionary in vantry.points():
		if p["kind"] == "seat":
			expect(hands._point_words(p, vantry), "")

	# The button beside the entry steps, from the ground but not from inside.
	var button: Vector3 = tern.global_transform * Vector3(tern.data.door("door_side")["buttons"][0])
	var ground := button + Vector3(1.4, 0, 0)
	ground.y = tern.global_position.y + tern.data.ground
	expect(offer(hands, me, -1, ground, button), ["Open the door"])
	expect(hands.press(me, -1, use), {"type": "Interact", "target": 2, "point": "door_side"})
	expect(offer(hands, me, 2, ground, button), [])

	# A pirate's door that is locked, half cut, and cut through.
	all.prizes[2] = {"locked": true}
	expect(offer(hands, me, -1, ground, button), ["Locked. Cut through the door"])
	all.locks["2/cut_door_side"] = [0.4, Time.get_ticks_msec() / 1000.0]
	expect(offer(hands, me, -1, ground, button), ["Cutting. Stay by the door, 40%"])
	all.locks["2/cut_door_side"] = [0.4, -10.0]
	expect(offer(hands, me, -1, ground, button), ["Go on cutting, 40% through"])
	all.locks["2/cut_door_side"] = [1.0, -10.0]
	expect(offer(hands, me, -1, ground, button), [])
	all.locks.erase("2/cut_door_side")
	all.prizes.erase(2)

	# The cargo door from its own button under the wing, and from the foot of its ramp, which is too far from the button.
	var cargo: Vector3 = tern.global_transform * Vector3(tern.data.door("door_cargo")["buttons"][0])
	expect(offer(hands, me, -1, cargo - Vector3(1.4, 0, 0), cargo), ["Open the door"])
	expect(hands.press(me, -1, use), {"type": "Interact", "target": 2, "point": "door_cargo"})
	for e: Dictionary in tern.data.raw["entries"]:
		if e["name"] == "cargo_ramp":
			var foot: Vector3 = tern.global_transform * e["pos"]
			expect(offer(hands, me, -1, foot - Vector3(1, 0, 0), foot), ["Open the door"])
	# The Wren's is beside her steps. A ship without a button opens from the foot of them.
	var wren := ShipModel.create("wren")
	wren.position = Vector3(2000, 50, 0)
	all.add_child(wren)
	all.ships[4] = wren
	await process_frame
	var wren_door: Dictionary = wren.data.door("door_entry")
	var wren_button: Vector3 = wren.global_transform * Vector3(wren_door["buttons"][0])
	expect(offer(hands, me, -1, Vector3(wren_button.x + 1.2, wren.position.y + wren.data.ground, wren_button.z), wren_button), ["Open the door"])
	var had: Array = wren_door["buttons"]
	wren_door["buttons"] = []
	var foot: Vector3 = wren.global_transform * wren.data.raw["entries"][0]["pos"]
	expect(offer(hands, me, -1, foot + Vector3(0.5, 0, 0), foot), ["Open the door"])
	expect(hands.press(me, -1, use), {"type": "Interact", "target": 4, "point": "door_entry"})
	expect(offer(hands, me, 4, foot + Vector3(0.5, 0, 0), foot), [])
	wren_door["buttons"] = had

	# In space the door waits for the air, and says so. The hold is only emptied when asked twice.
	var now := Time.get_ticks_msec() / 1000.0
	all.locks = {"2/wait_door_side": [1.0, now], "2/air_airlock": [0.4, now]}
	expect(offer(hands, me, -1, ground, button), ["Open it now. The air is still at 40% and will rush out"])
	all.locks = {"2/wait_door_side": [0.0, now], "2/air_airlock": [0.4, now]}
	expect(offer(hands, me, -1, ground, button), ["Open the door"])
	all.locks = {"2/warn_door_side": [1.0, now]}
	expect(offer(hands, me, -1, ground, button), ["Press again to let all the air out and open the door to space"])
	for d: Dictionary in tern.data.doors:
		if not "outside" in d["joins"]:
			all.locks = {"2/warn_%s" % d["name"]: [1.0, now]}
			expect("the air in here" in hands._door_words(2, d), true)
	all.locks = {"2/warn_door_side": [2.0, now]}
	expect(offer(hands, me, -1, ground, button), ["Press again to open. Step out and the ship leaves you behind"])
	all.locks = {}

	# A crate: lift it, then put it down in front.
	expect(offer(hands, me, -1, Vector3(500, 0, 0), crate.position), ["Pick up the crate"])
	expect(hands.press(me, -1, use), {"type": "PickUp", "item": 3})
	me["person"]["carrying"] = 3
	expect(offer(hands, me, 2, Vector3(500, 0, 0), crate.position), ["Strap it down", "Put down"])
	expect(offer(hands, me, -1, Vector3(500, 0, 0), crate.position), ["Put down"])
	var down: Dictionary = hands.press(me, -1, func(id: String) -> bool: return id == "put_down")
	expect(is_equal_approx(down["pose"]["pos"][2], -hands.PUT_DOWN), true)
	expect(down["strap"], false)
	# With the head turned a quarter to the left and the feet still ahead, it goes where they look.
	me["person"]["look_yaw"] = PI / 2
	down = hands.press(me, -1, func(id: String) -> bool: return id == "put_down")
	expect(is_equal_approx(down["pose"]["pos"][0], 500.0 - hands.PUT_DOWN) and absf(down["pose"]["pos"][2]) < 0.001, true)
	me["person"]["look_yaw"] = 0.0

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
	# An outpost's counter trades as well. Maps hang in some places and aboard some ships.
	var outpost := Desks.new()
	outpost.position = Vector3(0, 0, -3000)
	all.add_child(outpost)
	all.places[6] = outpost
	expect(offer(hands, me, -1, outpost.position + Vector3(0, 0, 1), outpost.position), ["Buy and sell"])
	# But a weather post can be read, and that asks the server.
	outpost.desk = "term_weather"
	expect(offer(hands, me, -1, outpost.position + Vector3(0, 0, 1), outpost.position), ["Read the weather"])
	expect(hands.press(me, -1, use), {"type": "Interact", "target": 6, "point": "term_weather"})
	outpost.desk = "term_map"
	expect(offer(hands, me, -1, outpost.position + Vector3(0, 0, 1), outpost.position), ["Look at the map"])
	expect(hands.press(me, -1, use), {"screen": "map"})
	var desks: Array = tern.data.raw.get("terms", [])
	tern.data.raw["terms"] = [{"name": "term_map", "pos": tern.data.seat("pilot")["pos"] + Vector3(0, 0, 3), "use": "map", "reach": 1.3}]
	var chart: Vector3 = tern.global_transform * tern.data.raw["terms"][0]["pos"]
	expect(offer(hands, me, 2, chart + Vector3(0, 0, 1), chart), ["Look at the map"])
	expect(hands.press(me, 2, use), {"screen": "map"})
	tern.data.raw["terms"] = desks
	all.places.erase(6)
	outpost.free()
	expect(offer(hands, me, -1, other.position + Vector3(0, 0, 2), other.position), []) # a guard
	all.players[4] = true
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
	me = {"context": "pilot", "here": "oru", "tower": 7, "landing": {}}
	expect(offer(hands, me, 2, seat, seat + Vector3.FORWARD), ["Call the tower", "Leave the seat"])
	expect(hands.press(me, 2, func(id: String) -> bool: return id == "tower"), {"type": "HailTower", "station": 7})
	me["landing"] = {"state": "cleared"}
	expect(offer(hands, me, 2, seat, seat + Vector3.FORWARD), ["Leave the seat"])

	# A tent of someone's: its door outside, and the panel beside it inside.
	var base := BaseSite.create("Home", func(_x: float, _z: float) -> float: return 1.0)
	base.position = Vector3(-900, 0, 0)
	all.add_child(base)
	all.bases[8] = base
	base.show_modules([{"id": 4, "kind": "tent", "x": 8, "z": 8, "turn": 0, "level": 1, "running": true, "health": 10}])
	var flap := base.global_transform * Vector3(2.5, 0, 0)
	me = {"context": "foot", "person": {"carrying": null, "stance": "Stand"}, "pose": {"frame": {"Body": 7}, "pos": [500.0, 0.0, 0.0], "rot": [0.0, 0.0, 0.0, 1.0]}}
	expect(offer(hands, me, -1, flap + Vector3(0, 0, -1), flap), ["Open the door"])
	expect(hands.use["action"], {"type": "Interact", "target": 8, "point": "door_4"})
	base.set_point("door_4", 1.0, 0.0)
	expect(offer(hands, me, -1, flap + Vector3(0, 0, -1), flap), ["Shut the door"])
	expect(absf(base.model.leaves[4].position.x - 1.2) < 0.2 or absf(base.model.leaves[4].position.x - 3.8) < 0.2, true)
	# In every room with a way in, the panel works for whoever stands at it, and the door for whoever stands at that.
	for kind: String in BaseModel.load_spec().modules:
		base.set_point("door_4", 0.0, 0.0)
		base.show_modules([{"id": 4, "kind": kind, "x": 8, "z": 8, "turn": 1, "level": 1, "running": true, "health": 10}])
		if base.model.leaves.is_empty():
			continue
		var leaf: Transform3D = base.global_transform * base.model.leaves[4].transform
		leaf.origin.y = base.global_position.y
		var panel: Vector3 = base.global_transform * base.model.panels[4]
		panel.y = leaf.origin.y
		expect([kind, offer(hands, me, -1, panel + leaf.basis.z * 0.7, panel)], [kind, ["See to the base"]])
		expect(hands.use["screen"], "base")
		expect([kind, offer(hands, me, -1, leaf * Vector3(0, 0, 1.3), leaf.origin)], [kind, ["Open the door"]])

	# The server says when a crate is strapped down and let go.
	var entities: Node3D = load("res://boot/entities.gd").new()
	var held := CargoCrate.create("cold_medicine")
	entities.crates[9] = held
	for on: bool in [true, false]:
		entities._on_event({"type": "CrateStrapped", "id": 9, "strapped": on})
		expect(held._straps.size() > 0 and held._straps.all(func(n: Node3D) -> bool: return n.visible == on), true)
	held.free()

	# The rod of a Wick drive glows while the lights go out, and is spent once they come back.
	entities.ships[8] = tern
	for step: Array in [[0.0, 0.0], [0.4, 0.4], [0.9, 0.9], [0.8, 0.0], [0.0, 0.0]]:
		entities._wick(8, step[0])
		expect(is_equal_approx(tern._wick.emission_energy_multiplier, step[1] * 8.0), true)
	entities.ships.clear()

	# A kind of ship nobody has seen yet loads a little at a time, and then hears what it missed.
	var fire := VfxRoot.new()
	root.add_child(fire)
	entities.scenery = load("res://boot/scenery.gd").new()
	root.add_child(entities)
	var fry := {"kind": {"type": "Ship", "model": "fry"}}
	expect(ShipFiles.is_loaded("fry"), false)
	entities._bring(20, fry)
	entities._bring(21, fry)  # goes away before it is there
	entities._bring(22, fry)
	entities._on_state(20, {"person": null, "ship": {"gear": 0.0, "dimmed": 0.0}})
	entities._on_state(20, {"person": null, "ship": {"gear": 1.0, "dimmed": 0.7}})
	entities.prizes[20] = {"locked": true}  # as the clamps note it, while she is still being loaded
	entities._remove(21)
	expect(entities.ships.size(), 0)
	for i in 2000:
		if entities._coming.is_empty():
			break
		await process_frame
	expect(entities.ships.size() == 2 and entities.ships.has_all([20, 22]), true)
	expect(entities.nodes.size() == 2 and entities.nodes.has_all([20, 22]), true)
	expect(entities._dimmed.get(20), 0.7)
	expect(entities.prizes, {20: {"locked": true}})
	# Wing lights from the start, landing lights only on the lift engines with the legs out.
	for step: Array in [[0.0, 0.5, false], [1.0, 0.5, true], [1.0, 0.0, false]]:
		entities._outside_lights(20, {"gear": step[0], "lift": step[1]})
		expect(entities.ships[20]._lights_on[&"nav"], true)
		expect(entities.ships[20]._lights_on.get(&"landing", false), step[2])
	expect(ShipFiles.is_loaded("fry"), true)
	# A player looks as they chose, and changes at once when they choose again. Somebody without a look has a face of their own.
	var look := PersonLook.plain("body_f")
	entities.me = 40
	entities._on_spawned(40, {"kind": {"type": "Person", "name": "Ada", "player": true, "look": look}})
	entities._on_spawned(41, {"kind": {"type": "Person", "name": "Bo", "player": false, "look": null}})
	expect([entities.body_of(40), entities.body_of(41)], ["body_f", "body_f"])
	expect(GearStage.own_look, look)
	var bones: Skeleton3D = entities.people[40].get_skeleton()
	var stripped := []
	entities.changing.connect(func(id: int) -> void: stripped.append(id))
	var older := look.duplicate(true)
	older.shape.old = 80
	entities._on_event({"type": "Look", "who": 40, "look": older})
	var skin: MeshInstance3D = bones.find_children("skin_head", "MeshInstance3D", true, false)[0]
	expect(is_equal_approx(skin.get_blend_shape_value(skin.find_blend_shape_by_name("old")), 0.8), true)
	expect(entities.people[40].get_skeleton() == bones and stripped.is_empty(), true)
	entities._on_event({"type": "Look", "who": 40, "look": PersonLook.plain("body_m2")})
	entities._on_event({"type": "Look", "who": 41, "look": look})
	entities._on_event({"type": "Look", "who": 99, "look": look}) # out of sight
	expect(stripped, [40, 41])
	# Somebody else's slate comes up when the server says they read it, lit and empty. Your own follows your keys.
	var calm := {"helmet_on": false, "tool": null, "tool_on": false, "carrying": null}
	entities._dress(41, calm.merged({"reading": true}))
	entities._dress(40, calm.merged({"reading": true}))
	var theirs: UiWristSlate = entities.slate_of(41)
	expect([theirs.raised(), entities.slate_of(40).raised(), theirs.viewport, theirs.apps], [true, false, null, null])
	theirs.advance(1.0)
	entities._tools[41].step(0.1)
	expect(theirs.is_open() and theirs._glass.visible, true)
	entities._dress(41, calm.merged({"reading": false}))
	theirs.advance(1.0)
	expect([theirs.raised(), theirs.fold, theirs._glass.visible], [false, 0.0, false])
	# What injuries left is on the face and not in the look that was chosen.
	var scars_on := func(id: int) -> Vector3: return entities.people[id].get_skeleton().find_children("skin_head", "MeshInstance3D", true, false)[0].get_active_material(0).get_shader_parameter("scars_much")
	entities.set_scars(41, [0, 80, 0])
	expect([scars_on.call(41), look.marks.scar_cheek, entities.looks[41].marks.scar_cheek], [Vector3(0, 0.8, 0), 0, 0])
	var chosen := look.duplicate(true)
	chosen.marks.scar_brow = 50
	entities._on_event({"type": "Look", "who": 41, "look": chosen})
	expect(scars_on.call(41), Vector3(0.5, 0.8, 0))
	entities.set_scars(41, [0, 0, 0])
	expect(scars_on.call(41), Vector3(0.5, 0, 0))
	entities._on_event({"type": "Look", "who": 41, "look": look})
	entities.set_scars(40, [90, 0, 0])
	entities._on_event({"type": "Look", "who": 40, "look": PersonLook.plain("body_m")}) # the new body has it too
	expect(scars_on.call(40), Vector3(0.9, 0, 0))
	entities._on_event({"type": "Look", "who": 40, "look": PersonLook.plain("body_m2")})
	entities.set_scars(40, [0, 0, 0])
	expect(scars_on.call(40), Vector3.ZERO)
	stripped.resize(2)
	expect(entities.people[40].get_skeleton() != bones and entities.body_of(40) == "body_m2", true)
	# Everyday clothes show without helmet and armour only. What hangs on the suit comes off when that changes.
	stripped.clear()
	entities._helmets[40] = false
	var outfit := {"on": true, "worn": {"shirt": {"id": "tee", "colour": 1}, "headgear": {"id": "cap", "colour": 0}}}
	entities._on_event({"type": "Clothes", "who": 40, "outfit": outfit})
	entities._on_event({"type": "Clothes", "who": 99, "outfit": outfit})
	var shirt := func() -> bool: return entities.people[40].get_skeleton().get_children().any(func(m: Node) -> bool: return m.get_meta(&"clothes", "") == "tee" and m.mesh.get_surface_count() > 0)
	expect([entities.in_clothes(40), shirt.call(), stripped], [true, true, [40]])
	# Light plates, which everybody starts in, go beneath.
	expect([PersonClothes.covered_by(["dray_light_chest", "dray_light_pressure"]), PersonClothes.covered_by(["dray_light_legs", "harrow_heavy_chest"])], [false, true])
	entities.set_armoured(40, true)
	expect([entities.in_clothes(40), shirt.call(), stripped], [false, false, [40, 40]])
	entities.set_armoured(40, false)
	expect(shirt.call(), true)
	entities._dress(40, {"helmet_on": true, "tool": null, "tool_on": false, "carrying": null})
	expect([entities.in_clothes(40), shirt.call()], [false, false])
	entities._dress(40, {"helmet_on": false, "tool": null, "tool_on": false, "carrying": null})
	entities._on_event({"type": "Look", "who": 40, "look": look}) # another body
	expect([shirt.call(), stripped.size()], [true, 6])
	entities._on_event({"type": "Clothes", "who": 40, "outfit": {"on": false, "worn": outfit["worn"]}})
	expect(shirt.call(), false)
	entities._on_spawned(42, {"kind": {"type": "Person", "name": "Cy", "player": true, "look": look, "outfit": outfit}})
	expect(entities.in_clothes(42), true)
	entities._remove(42)
	entities._remove(40)
	entities._remove(41)
	expect(entities.looks.has(40) or entities.outfits.has(40) or entities.scars.has(40), false)
	GearStage.own_look = {}

	# Sparks fly while a seam warms, and stop when it cools. Drilling and cracking raise dust.
	var seam_work := SeamRock.create(3)
	root.add_child(seam_work)
	var cold := {"heat": 0.0, "tested": null, "drilled": 0.0, "ready": false, "gone": false}
	var puffs := func() -> int: return fire.bursts._next[BurstVfx.Kind.DUST]
	var before: int = puffs.call()
	seam_work.show_state(cold.merged({"drilled": 0.2}, true))
	expect(puffs.call() != before and seam_work._sparks == null, true)
	seam_work.show_state(cold.merged({"heat": 0.3}, true))
	expect(seam_work._sparks.get_child(0).emitting, true)
	seam_work._process(1.0)
	expect(seam_work._sparks.get_child(0).emitting or seam_work._sparks.get_child(1).visible, false)
	seam_work.show_state(cold.merged({"heat": 0.4}, true))
	expect(seam_work._sparks.get_child(0).emitting and seam_work._sparks.get_child(1).visible, true)
	seam_work.show_state(cold.merged({"heat": 0.35}, true))
	seam_work._process(5.0)
	expect(seam_work._sparks == null, true)
	before = puffs.call()
	seam_work.break_open("Plain")
	expect(puffs.call() != before, true)
	seam_work.free()
	# A crate on the ground that goes out of sight is remembered. One in a ship is not.
	var spot := Place.new()
	root.add_child(spot)
	spot.position = Vector3(100, 0, 0)
	entities.places[1] = spot
	for id: int in [30, 31]:
		entities.crates[id] = CargoCrate.create("lampstone")
		entities.nodes[id] = entities.crates[id]
		entities.goods[id] = "lampstone"
		entities._lit[id] = id == 31
		entities.add_child(entities.nodes[id])
		entities.nodes[id].global_position = Vector3(110, 0, 4)
		entities._remove(id)
	expect(entities.unseen, {30: ["lampstone", spot, Vector3(10, 0, 4)]})
	spot.free()
	entities.scenery.free()
	entities.free()
	fire.free()
	var ember := Ember.create(30.0)
	ember._process(5.0)
	expect(ember.modulate.a, 1.0)
	ember._process(15.0)
	expect(ember.modulate.a, 0.5)
	ember.free()

	# The hand tool: with both hands free, and the heads for work where shops are switched on.
	var tools := ToolChoice.new()
	var change := func(id: String) -> bool: return id == "tool_head"
	var nothing := func(_id: String) -> bool: return false
	var trigger := func(id: String) -> bool: return id == "tool_use"
	me = {"context": "foot", "person": {"carrying": null, "stance": "Stand"}}
	expect(tools.input(me, change, trigger), {"tool": "Scan", "trigger": true})
	expect(tools.input(me, change, trigger), {"tool": null, "trigger": false})
	_tool_heads(me.duplicate(true), change, nothing)
	me["deals"] = {"open": true}
	expect(tools.input(me, nothing, trigger), {"tool": null, "trigger": false})
	var rock := SeamRock.create(1)
	all.add_child(rock)
	rock.position = Vector3(500, 1, 498)
	rock.rotation.y = PI
	var view := Transform3D(Basis(), Vector3(500, 1.6, 500)).looking_at(rock.position)
	var hints := func() -> Array: return tools.prompts(me, [rock], view).map(UiHintList.words)
	expect(hints.call(), ["Take out the cutter"])
	expect(tools.input(me, change, trigger), {"tool": "Cutter", "trigger": true})
	# A seam that is worked out says so, and for how long.
	var fresh := rock.state
	rock.show_state(fresh.merged({"gone": true, "back_s": 170}, true))
	expect(tools.prompts(me, [rock], view)[0]["off"], "nothing left in it for 3 min, try another")
	rock.show_state(fresh)
	expect(tools.prompts(me, [rock], view)[0]["off"], "")
	expect(hints.call(), ["Warm the rock (hold)", "Take out the drill"])
	tools.input(me, change, nothing)
	expect(hints.call(), ["Test the rock (hold)", "Put the tool away"])
	rock.show_state({"heat": 0.1, "tested": "lampstone", "drilled": 0.0, "ready": false, "gone": false})
	expect(hints.call(), ["Crack the rock: warm it with the cutter first", "Put the tool away"])
	rock.show_state({"heat": 0.7, "tested": "lampstone", "drilled": 0.0, "ready": true, "gone": false})
	expect(hints.call(), ["Crack the rock (hold)", "Put the tool away"])
	rock.show_state({"heat": 0.95, "tested": "lampstone", "drilled": 0.0, "ready": false, "gone": false})
	expect(hints.call(), ["Crack the rock: too hot, let it cool", "Put the tool away"])
	# Every ore asks for something else, and says so once it is tested.
	var game := root.get_node("/root/Game")
	var wants: Dictionary = game.seam("burrow_prospect", "seam_1")
	rock.lode = wants
	rock.show_state({"heat": 0.1, "tested": "lampstone", "drilled": 0.0, "ready": false, "gone": false})
	expect(hints.call()[0], "Crack the belt lampstone: brittle, never drill it too cold or too hot")
	tools.head = "Cutter"
	expect(hints.call()[0], "Warm the belt lampstone (hold)")
	# Hot enough for anybody, and a little more for those who want it clean.
	rock.show_state({"heat": wants["enough"] + 0.01, "tested": "lampstone", "drilled": 0.0, "ready": true, "gone": false})
	expect(hints.call()[0], "Warm it more for a clean break (hold)")
	rock.show_state({"heat": wants["enough"] + 0.01, "tested": "lampstone", "drilled": 0.0, "ready": true, "gone": false, "held": true})
	expect(hints.call()[0], "Warm the belt lampstone: hot enough to crack")
	_heat_between(rock)
	rock.show_state({"heat": 0.7, "tested": "lampstone", "drilled": 0.0, "ready": false, "gone": false})
	expect(hints.call()[0], "Warm the belt lampstone: too hot, let it cool")
	tools.head = "Drill"
	rock.lode = SeamRock.USUAL
	var icy := SeamRock.create(2, game.seam("windfall", "seam_1"))
	var bare := SeamRock.create(2)
	expect(icy.lode["rock"] and icy.get_child_count() == bare.get_child_count() + 1, true)
	bare.free()
	icy.free()
	var rig := Place.new()
	rig.place = "windfall"
	root.add_child(rig)
	var out_there: Node3D = load("res://boot/entities.gd").new()
	out_there.places[77] = rig
	out_there._seam(77, "seam_2", {"heat": 0.0, "tested": null, "drilled": 0.0, "ready": false, "gone": false})
	var lying: SeamRock = out_there.seams["77/seam_2"]
	expect(lying.position, Vector3(27.0, 0.4, 10.0))
	expect((lying.basis * Vector3.FORWARD).y > 0.7 and (lying.basis * Vector3.FORWARD).x < -0.5, true)
	rig.free()
	out_there.free()
	rock.show_state({"heat": 0.0, "tested": null, "drilled": 0.0, "ready": false, "gone": true})
	expect(hints.call(), ["Work the rock: nothing left in it for 1 min, try another", "Put the tool away"])
	me["person"]["carrying"] = 3
	expect(tools.input(me, nothing, trigger), {"tool": null, "trigger": false})
	expect(hints.call(), [])

	# A job that asks for scans puts the scanner first.
	me = {"context": "foot", "deals": {"open": true}, "person": {"carrying": null, "stance": "Stand"}, "marks": [
		{"position": rock.position, "aim": rock.position, "way": Vector3.UP, "up": Vector3.UP, "radius": 4.0, "ship": false, "hold": false, "tool": "Scan", "look": "Steam", "over": 0.0, "who": 0, "ring": true, "next": true}]}
	tools.head = ""
	hints = func() -> Array: return tools.prompts(me, [], view).map(UiHintList.words)
	expect(hints.call(), ["Take out the scanner"])
	expect(tools.input(me, change, trigger), {"tool": "Scan", "trigger": true})
	expect(hints.call(), ["Scan it (hold)", "Take out the cutter"])
	# Guns share the button. They come first, unless there is work for a tool here.
	tools.guns = Guns.new()
	tools.head = ""
	var next := func() -> String:
		var what := tools._next(me)
		tools.head = "" if what.begins_with("gun:") else what
		tools.guns.hand = int(what.trim_prefix("gun:")) if what.begins_with("gun:") else -1
		return what
	expect(range(6).map(func(_i: int) -> String: return next.call()), ["Scan", "Cutter", "Drill", "gun:0", "gun:1", ""])
	tools.guns.hand = 0
	expect(tools.input(me, nothing, trigger), {"tool": null, "trigger": false})
	tools.guns.hand = -1
	me["marks"] = []
	tools.prompts(me, [], view)
	expect(range(5).map(func(_i: int) -> String: return next.call()), ["gun:0", "gun:1", "Cutter", "Drill", ""])
	tools.guns.free()
	me["marks"] = [{"position": rock.position, "way": Vector3.UP, "up": Vector3.UP, "radius": 4.0, "ship": false, "hold": false, "tool": "Scan", "look": "Steam", "over": 0.0, "who": 0, "ring": true, "next": true}]
	var marks := JobMarks.new()
	all.add_child(marks)
	marks.show_marks([{"position": Vector3(1, 2, 3), "way": Vector3.FORWARD, "up": Vector3.UP, "radius": 60.0, "ship": true, "hold": false, "tool": null, "look": "", "over": 0.0, "who": 0, "ring": true, "next": true}] + me["marks"])
	marks.show_marks([{"position": Vector3(1, 2, 3), "way": Vector3.FORWARD, "up": Vector3.UP, "radius": 60.0, "ship": true, "hold": false, "tool": null, "look": "", "over": 0.0, "who": 0, "ring": true, "next": true}])
	expect(marks._rings.map(func(r: Node3D) -> bool: return r.visible), [true, false])
	expect(marks._rings[0].global_basis.y.normalized().is_equal_approx(Vector3.FORWARD), true)
	# People who wait stand on a floor turned any way, under their ring, and go when the job does.
	var waiting := {"position": Vector3(4, 0, 0), "way": Vector3.FORWARD, "up": Vector3.RIGHT, "radius": 3.0, "ship": false, "hold": false, "tool": null, "look": "Person", "over": 2.1, "who": 0, "ring": true, "next": true}
	marks.show_marks([waiting, waiting.merged({"look": "Hurt"}, true)])
	var person: Node3D = marks._looks["Person"][0]
	expect(person.global_basis.y.is_equal_approx(Vector3.RIGHT), true)
	expect(marks._rings[0].global_position.is_equal_approx(Vector3(4 + 2.1, 0, 0)), true)
	expect([marks._looks["Hurt"][0].get_child(0).is_down(), person.get_child(0).is_down()], [true, false])
	# The next in line keeps their own face when the first is done.
	marks.show_marks([waiting, waiting.merged({"who": 1}, true)])
	marks.show_marks([waiting.merged({"who": 1}, true)])
	expect([person.visible, marks._looks["Person"][1].visible], [false, true])
	marks.show_marks([])
	expect(marks._looks["Person"][1].visible, false)
	# Everything a job can lay out has a shape, and none of it sinks into the floor.
	for thing_look: String in ["Crate", "Beacon", "Panel", "Scrap", "Rock"]:
		for nth in 3:
			var thing := JobThings.make(thing_look, nth)
			all.add_child(thing)
			expect(thing.find_children("*", "MeshInstance3D", true, false).is_empty(), false)
			thing.free()
	# A guard walks where the server says, the ring goes with them, and they stand upright on any floor.
	var eyes := JobEyes.new()
	all.add_child(eyes)
	var guard := {"name": "Night guard", "people": true, "moves": 1.3, "reach": 4.0, "position": Vector3(5, 0, 0), "way": Vector3.FORWARD, "up": Vector3.RIGHT}
	var patrol := {"name": "Patrol cutter", "people": false, "moves": 20.0, "reach": 60.0, "position": Vector3(0, 90, 0), "way": Vector3.RIGHT, "up": Vector3.UP}
	var rider := {"who": 0, "position": Vector3(3, 1, 0), "way": Vector3.BACK, "up": Vector3.UP}
	eyes.show_eyes([guard, patrol], [rider], 0.1)
	for i in 5:
		guard["position"] += Vector3.FORWARD * 0.13
		eyes.show_eyes([guard, patrol], [rider], 0.1)
	expect(eyes._eyes[0]["node"].global_basis.y.is_equal_approx(Vector3.RIGHT), true)
	expect(eyes._eyes[0]["ring"].global_position.distance_to(guard["position"]) < 0.1, true)
	expect(is_equal_approx(eyes._eyes[0]["walked"].length(), 0.65), true)
	expect(eyes._eyes[1]["node"].global_position, Vector3(0, 90, 0))
	expect(eyes._riders[0].global_position, Vector3(3, 1, 0))
	# The first one gone leaves the other, and the end of the job leaves nobody.
	eyes.show_eyes([patrol], [], 0.1)
	expect([eyes._eyes.size(), eyes._eyes[0]["name"], eyes._riders.size()], [1, "Patrol cutter", 0])
	eyes.show_eyes([], [], 0.1)
	await process_frame
	expect(eyes.get_child_count(), 0)

	# The outside view: straight behind and above, looking past the ship the way it flies.
	var out := ShipView.new()
	var box := AABB(Vector3(-12, -4, -20), Vector3(24, 8, 40))
	var free := func(_from: Vector3, _way: Vector3, _r: float) -> float: return 1.0
	var at := out.place(Transform3D(), box, Vector2.ZERO, 1.0, 1.0, free)
	expect(at.origin.z > 30.0 and at.origin.y > 5.0 and is_zero_approx(at.origin.x) and rad_to_deg((-at.basis.z).angle_to(Vector3.FORWARD)) < 10.0, true)
	# All the way round, and from below.
	var ahead := out.place(Transform3D(), box, Vector2(PI, 0), 1.0, 100.0, free)
	expect(ahead.origin.z < -30.0 and is_equal_approx(ahead.origin.y, at.origin.y), true)
	expect(out.place(Transform3D(), box, Vector2(0, 9.0), 1.0, 100.0, free).origin.y < -35.0, true)
	expect(out.place(Transform3D(), box, Vector2.ZERO, 0.5, 100.0, free).origin.z < at.origin.z * 0.6, true)
	# A wall close behind brings it in over the ship's back, never inside it.
	var tight := out.place(Transform3D(), box, Vector2.ZERO, 1.0, 0.01, func(from: Vector3, _way: Vector3, _r: float) -> float: return 0.0 if from != Vector3.ZERO else 1.0)
	expect(tight.origin.y > box.end.y and absf(tight.origin.z) < 0.01, true)
	# It turns with the ship, a little behind it, and catches up.
	out.forget()
	out.place(Transform3D(), box, Vector2(0.5, 0), 1.0, 0.016, free)
	var turned := Transform3D(Basis(Vector3.UP, 0.1))
	var held_back := out.place(turned, box, Vector2(0.5, 0), 1.0, 0.016, free).basis.get_euler().y
	expect(held_back > 0.5 and held_back < 0.55, true)
	for i in 100:
		held_back = out.place(turned, box, Vector2(0.5, 0), 1.0, 0.016, free).basis.get_euler().y
	expect(absf(held_back - 0.6) < 0.002, true)
	expect([10.0, 40.0, 300.0].map(ShipView.size_of), ["small", "medium", "large"])
	# Every ship is a sensible size, and its nose is in the picture.
	for name in ShipData.names():
		var data := ShipData.load_ship(name)
		if data == null:
			continue
		expect(absf(data.box.size.z / data.length - 1.0) < 0.35, true)
		out.forget()
		var eye := out.place(Transform3D(), data.box, Vector2.ZERO, 1.0, 1.0, free)
		expect((eye.affine_inverse() * Vector3(0, data.box.end.y, data.box.position.z)).z < 0.0, true)

	# On foot, one marker leads to the next step of the job.
	var guide: GDScript = load("res://boot/guide.gd")
	var st := UiState.new()
	st.context = "foot"
	all.goods[3] = "cold_medicine"
	var to := ["vantry.clinic"]
	var lead := func(goal: String, ship: int, carrying: bool) -> String:
		st.jobs = [{"goal": goal, "good": "cold_medicine", "cargo": "Medicine", "to": to[0]}]
		var m: Array = guide.markers(st, all, Vector3(500, 0, 5), ship, carrying)
		return m[0]["name"] if m.size() == 1 and m[0]["distance"] > 0.0 else ""
	expect(lead.call("Load", -1, false), "Medicine")
	expect(lead.call("Load", -1, true), "Your ship")
	expect(lead.call("Sit", -1, false), "Your ship")
	expect(lead.call("Sit", 2, false), "Pilot's seat")
	expect(lead.call("Deliver", -1, true), "Clinic")
	to[0] = "vantry.pad"
	expect(lead.call("Deliver", -1, true), "Landing pad")
	to[0] = "corrin.freight"
	expect(lead.call("Deliver", -1, false), "Your ship") # it is at the other port
	expect(lead.call("Deliver", 2, false), "Pilot's seat")
	to[0] = "vantry.pad"
	expect(lead.call("Shop", -1, false), "Job board")
	# The points of a job have markers of their own, which were once lost on foot.
	st.jobs = [{"goal": "Do"}]
	expect(guide.markers(st, all, Vector3.ZERO, -1, false, [{"name": "1 of 4"}]), [{"name": "1 of 4"}])
	# What was dug has to be on a pad to be sold, and is not sent there twice.
	var sell := func(at: Vector3) -> String:
		st.jobs = [{"goal": "Shop", "wants": ["Sell", "cold_medicine", 90]}]
		all.nodes[3].position = at
		return guide.markers(st, all, Vector3(500, 0, 5), -1, false)[0]["name"]
	expect(sell.call(vantry.global_transform * Vector3(40, 0, 50)), "Crate to bring to the pad")
	expect(sell.call(vantry.global_transform * Vector3(18, 0, 11)), "Job board")
	expect(sell.call(vantry.global_transform * Vector3(2, 0, 78)), "Job board")
	# A crate behind a wall is not sent to us, but the way back to it is still known until we stand there.
	sell.call(vantry.global_transform * Vector3(40, 0, 50))
	all.unseen[3] = ["cold_medicine", vantry, Vector3(40, 0, 50)]
	all.crates.erase(3)
	expect(guide.markers(st, all, Vector3(500, 0, 5), -1, false)[0]["name"], "Crate to bring to the pad")
	expect(guide.markers(st, all, vantry.global_transform * Vector3(41, 0, 50), -1, false)[0]["name"], "Job board")
	expect(guide.markers(st, all, Vector3(500, 0, 5), -1, false)[0]["name"], "Job board")
	expect(lead.call("Burn", 2, false), "Pilot's seat")
	expect(lead.call("Land", -1, false), "Your ship")
	st.jobs = []
	expect(guide.markers(st, all, Vector3.ZERO, -1, false).map(func(m: Dictionary) -> Array: return [m["name"], m["idle"]]), [["Job board", true]])
	# Your own ship, and not one that is nearer. She has a marker of her own when she is not where you are going.
	var mine := {"mine": {"id": 2, "position": all.ships[2].global_position, "distance": 90.0}}
	expect(guide.markers(st, all, Vector3.ZERO, -1, false, [], mine).map(func(m: Dictionary) -> String: return m["name"]), ["Job board", "Your ship"])
	# In the store of a port she is nowhere to walk to, and the way is to a ship desk, if there is one.
	mine["mine"]["distance"] = 1.0e11
	var names := func() -> Array: return guide.markers(st, all, Vector3.ZERO, -1, false, [], mine).map(func(m: Dictionary) -> String: return m["name"])
	expect(names.call(), ["Job board", "Ship desk"])
	st.jobs = [{"goal": "Land"}]
	expect(names.call(), ["Ship desk"])
	# From the lodgings in the hall at Corrin, the board on that floor, and not the one straight below.
	st.jobs = []
	var hall: Place = all.places[20]
	var board: Dictionary = guide.markers(st, all, hall.to_global(Vector3(10.9, 5.0, 18.6)), -1, false, [], mine)[0]
	expect([board["name"], hall.to_local(board["position"]).y > 5.0], ["Job board", true])
	st.jobs = [{"goal": "Land"}]
	var with_desks: Array = [20, 21].map(func(k: int) -> Node: return all.places[k])
	[20, 21].map(func(k: int) -> bool: return all.places.erase(k))
	expect(names.call(), [])
	[20, 21].map(func(k: int) -> void: all.places[k] = with_desks[k - 20])
	mine["mine"]["distance"] = 90.0
	# Told to put the crate down here, they get paid: it lands on the square.
	st.jobs = [{"goal": "Deliver", "good": "cold_medicine", "to": "vantry.clinic"}]
	var told := []
	for away: float in [0.3, 0.9, 1.5, 2.0, 2.4, 4.0]:
		var stood: Vector3 = vantry.global_transform * Vector3(71.6 - away, 0, 4.95)
		if guide.markers(st, all, stood, -1, true)[0].get("note", "") == "put the crate down here":
			told.append(away)
			expect(absf(away - hands.PUT_DOWN) <= 0.9, true)
	expect(told, [0.3, 0.9, 1.5])
	# One put down short of the square lies there and is not handed over. Nothing led back to it.
	st.jobs[0]["cargo"] = "Medicine"
	all.crates[3] = freight
	all.nodes[3].global_position = vantry.global_transform * Vector3(67, 0, 1.7)
	expect(guide.markers(st, all, vantry.global_transform * Vector3(60, 0, 2), -1, false)[0]["name"], "Medicine")
	all.crates.erase(3)
	st.jobs = [{"goal": "Burn"}]
	var there: Array = guide.markers(st, all, Vector3.ZERO, -1, false, [], mine)
	expect([there.size(), there[0]["goal"], there[0]["position"].distance_to(all.ships[2].global_position) < 30.0], [1, true, true])
	# A site that only the job's own card knows. It led to the pilot's seat.
	st.jobs = [{"goal": "Deliver", "good": "parcel", "to": "vantry.port", "drops": [["vantry", "Port desk", [25.0, 1.2, -8.0]]]}]
	var desk_way: Dictionary = guide.markers(st, all, vantry.global_position, -1, true)[0]
	expect([desk_way["name"], desk_way["position"].is_equal_approx(vantry.global_transform * Vector3(25.0, 1.2, -8.0))], ["Port desk", true])
	# Crates that are still out of sight lead to where they wait, and did not lead anywhere.
	st.jobs = [{"goal": "Load", "good": "no_such_good", "waits": [["vantry", "Port desk", [25.0, 1.2, -8.0]]]}]
	expect(guide.markers(st, all, vantry.global_position, -1, false)[0]["name"], "Port desk")
	st.jobs = [{"goal": "Burn"}]
	# The marker led through the hull of a ship that was shut, with no word of how to get in.
	var into := func(carrying: bool) -> Array:
		st.jobs = [{"goal": "Load" if carrying else "Sit", "good": "cold_medicine"}]
		var m: Dictionary = guide.markers(st, all, cargo - Vector3(6, 0, 0), -1, carrying, [], mine)[0]
		return [m.get("note", ""), m["position"].distance_to(cargo) < 0.1]
	expect(into.call(true), ["open the ramp here", true])
	tern.set_group(&"door_side", 1.0)
	expect(into.call(true), ["open the ramp here", true])
	expect(into.call(false), ["", false])
	tern.set_group(&"door_cargo", 1.0)
	expect(into.call(true), ["", false])
	tern.set_group(&"door_cargo", 0.0)
	tern.set_group(&"door_side", 0.0)
	# A port where your ship has to stand is not walked to.
	expect(guide.markers(st, all, Vector3.ZERO, -1, false, [{"name": "1 of 1", "distance": 51.0, "landed": true}], mine).map(func(m: Dictionary) -> String: return m["name"]), ["Your ship"])
	# A story's place is walked to where it is near, and flown to where it is far.
	var story := mine.merged({"errand": {"aboard": false}})
	expect(guide.markers(st, all, Vector3.ZERO, 2, false, [{"name": "Vex", "distance": 80.0}], story)[0]["name"], "Vex")
	expect(guide.markers(st, all, Vector3.ZERO, 2, false, [{"name": "Vex", "distance": 9.0e6}], story)[0]["name"], "Pilot's seat")

	_outpost_words()
	await _outposts()
	await _warm_up()
	await _freeze_line()
	await _speed_test()

	_lying_view()
	print("boot: %d checks, %d failed" % [checks, failed])
	quit(1 if failed > 0 or checks < 89 else 0)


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
	# A busy machine sleeps longer than it is asked to.
	var found := Array(text.split("\n")).filter(func(l: String) -> bool:
		return l.begins_with("freeze") and l.contains("a slow test ") and l.get_slice("a slow test ", 1).to_float() >= 79.0)
	expect(found.size(), 1)
	expect(FrameLog.begin(self) == log, true)


## F5 gives one line for each view, and the clock and the view move on while it times.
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
	var log := FrameLog.begin(self)
	expect(log._place().begins_with("speed test"), true)
	# The log outlives the scene, and a lambda can count as valid when its scene is gone. A method never does.
	expect(log.place.is_custom(), false)
	test.free()
	expect(log._place().begins_with("between scenes"), true)


## With only what is on in normal play, nothing at an outpost offers what it would then refuse.
func _outpost_words() -> void:
	var hands: RefCounted = (load("res://boot/hands.gd") as GDScript).new(null)
	hands._trade = true
	var said := {}
	var re := RegEx.create_from_string("name: \"([^\"]+)\", kind: \"(terminal|bed|seat|ladder|board|counter)\"")
	for site: PackedStringArray in _scenes("res://../data/world/sites.ron"):
		var place := Place.new()
		place.place = site[0]
		for m in re.search_all(FileAccess.get_file_as_string("res://assets/places/%s.ron" % site[0])):
			var words: String = hands._point_words({"name": m.get_string(1), "kind": m.get_string(2)}, place)
			if words != "":
				said[words] = true
		place.free()
	var all := said.keys()
	all.sort()
	expect(all, ["Buy and sell", "Fill the ship's tank, up to 200 credits", "Hear the news", "Look at the job board", "Look at the map", "Read the weather", "Repair your ship", "See to your ships", "Send your crates to Corrin", "Ship desk", "Take the blue key, two notches", "Take the red key, one notch", "Take the yellow key, three notches", "Use the vault's lock"])
	# A repair desk names the price once the server has said it, and not while the work is going on.
	var shop := Place.new()
	for told: Array in [[1234.0, null, "Repair your ship for 1,234 credits"], [0.0, null, "Repair your ship"], [1234.0, 20.0, "Repair your ship"], [null, null, "Repair your ship"]]:
		hands.on_combat({"type": "Workshop", "price": told[0], "left": told[1]})
		expect(hands._point_words({"name": "term_repair", "kind": "terminal"}, shop), told[2])
	shop.free()
	# A shop desk sells wherever the server has a shop.
	var shops := RegEx.create_from_string("outpost: \"([^\"]+)\"").search_all(FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../data/market/outposts.ron")))
	expect(hands.TRADES.slice(2), shops.map(func(m: RegExMatch) -> String: return m.get_string(1)))
	# An outfitter's counter is for clothes only where somebody sells them.
	var sellers := RegEx.create_from_string("place: \"([^\"]+)\", point: \"term_outfitter\"").search_all(FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../data/clothes/clothes.ron")))
	expect(hands.OUTFITTERS, sellers.map(func(m: RegExMatch) -> String: return m.get_string(1)))


func _scenes(list: String) -> Array:
	var text := FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("..").path_join(list.trim_prefix("res://../")))
	var found := RegEx.create_from_string("scene: \"([^\"]+)\"").search_all(text)
	expect(found.size(), 58)
	return found.map(func(m: RegExMatch) -> PackedStringArray: return PackedStringArray([m.get_string(1)]))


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
	# A station's hangars are named one by one. One of them alone brings the station, which stays until the last is gone.
	var stacks := 56
	var marks: Array = Place._read("stackhouse").spawns.filter(func(s: Dictionary) -> bool: return s.name.contains("_origin_"))
	var port := {"file": "stackhouse", "marks": marks}
	var mark: Dictionary = marks.filter(func(m: Dictionary) -> bool: return m.name == "small_origin_7")[0]
	var at := Vector3(mark.at[0], mark.at[1], mark.at[2])
	var bay: Place = scenery.open("bay_small", stacks, false, at, port)
	expect(bay.get_meta("number"), 7)
	expect(bay in scenery.ring.hangars, false)
	expect(bay.position.is_equal_approx(at), true)
	var house: Place = scenery.open("stackhouse", stacks, false, Vector3.ZERO, port)
	expect(bay.get_parent(), house)
	scenery.shut(house)
	await process_frame
	expect(is_instance_valid(bay), true)
	scenery.shut(bay)
	await process_frame
	expect(is_instance_valid(bay), false)
	# People at an outpost walk about.
	var refinery: Place = scenery.open("harrow_refinery", 49, false)
	while not refinery.is_built:
		await process_frame
	scenery.run_to(10.0, 10.0, refinery.global_position)
	expect(refinery.residents._who.all(func(w: Dictionary) -> bool: return w.has("pose")), true)


func offer(hands: RefCounted, me: Dictionary, ship: int, feet: Vector3, at: Vector3) -> Array:
	var eyes := feet + Vector3(0, 1.6, 0)
	var camera := Transform3D(Basis(), eyes).looking_at(at + Vector3(0, 1.0, 0))
	return hands.look(me, ship, feet, camera).map(func(p: Dictionary) -> String: return p["text"])


func expect(got: Variant, want: Variant) -> void:
	checks += 1
	if got != want:
		failed += 1
		push_error("check %d: got %s, wanted %s" % [checks, got, want])


## As much of `Fight` as `ToolChoice` asks about.
class Guns:
	extends Node
	var on := true
	var hand := -1

	func guns() -> Array:
		return [{"name": "Courier"}, {"name": "Steward"}]

	func in_hand() -> int:
		return hand

	func is_down() -> bool:
		return false


## Someone knocked down sees the room, and not the inside of their own collar.
func _lying_view() -> void:
	var rig := PersonRig.new()
	rig.auto_update = false
	rig.always_animate = true
	root.add_child(rig)
	rig.set_look("res://assets/character/body_m.glb", "", false)
	rig.set_motion(Vector3(0, 0, -500), Basis(), Vector3.ZERO, 0, 0.0, 0.0)
	var camera := PersonCamera.new()
	root.add_child(camera)
	camera.rig = rig
	var go := func() -> float:
		for i in 240:
			rig.advance(1.0 / 60.0)
			camera.follow(1.0 / 60.0)
		return camera.global_position.y - rig.eye_transform().origin.y
	expect(absf(go.call()) < 0.05, true)
	camera.down = true
	rig.set_down(1)
	expect(go.call() > 0.6, true)
	camera.down = false
	rig.set_down(0)
	expect(absf(go.call()) < 0.05, true)
	rig.queue_free()
	camera.queue_free()


## Between two tellings the heat goes on as it did, but not for long and never past the end.
func _heat_between(rock: SeamRock) -> void:
	rock.state = rock.state.merged({"heat": 0.4, "hands": 1}, true)
	rock._told = Time.get_ticks_msec() - 130
	rock.show_state(rock.state.merged({"heat": 0.413}, true))
	expect(absf(rock._slope - 0.1) < 0.02, true)
	rock._told -= 100
	expect(rock.heat_now() > 0.42 and rock.heat_now() < 0.43, true)
	rock._told -= 60000
	expect(rock.heat_now() < 0.45, true)
	# Nobody is at it, so it stays where the server said it is.
	rock.state["hands"] = 0
	expect(rock.heat_now(), 0.413)
	# It breaks: pieces fly, and the cracks are gone.
	rock._cracks = 0.8
	rock.break_open("Clean")
	expect([rock._shards != null, rock._cracks, rock.drilling()], [true, 0.0, false])


## The head for what is in front comes first, and a second button turns to any head.
func _tool_heads(me: Dictionary, change: Callable, nothing: Callable) -> void:
	var tools := ToolChoice.new()
	var news: Node3D = load("res://gear/tool_root.gd").new() # by name, it would load before there is a Game
	tools.news = news
	me["id"] = 4
	var view := Transform3D()
	var hints := func() -> Array: return tools.prompts(me, [], view).map(UiHintList.words)
	var turn := func(id: String) -> bool: return id == "gun_mode"
	expect(hints.call(), [])
	tools.front = "Beam"
	expect(hints.call(), ["Take out the beam"])
	tools.input(me, change, nothing)
	expect(tools.head, "Beam")
	news.hear({"type": "Aim", "on": {"type": "Crate", "value": 9}, "no": null})
	expect(hints.call(), ["Lift the crate (hold)", "Put the tool away", "Turn to the sealer"])
	news.hear({"type": "Aim", "on": {"type": "Crate", "value": 9}, "no": "Strapped"})
	expect(hints.call()[0], "Lift the crate: strapped down, pick it up by hand")
	news.hear({"type": "Beam", "who": 4, "on": 9})
	expect(hints.call(), ["Let go to set it down", "Put the tool away"])
	news.hear({"type": "Beam", "who": 4, "on": null})
	# Without trade the heads for work stay shut, and with it they are there.
	var round_it := func(n: int) -> Array: return range(n).map(func(_i: int) -> String:
		tools.input(me, turn, nothing)
		return tools.head)
	expect(round_it.call(3), ["Patch", "Scan", "Beam"])
	me["deals"] = {"open": true}
	expect(round_it.call(6), ["Patch", "Scan", "Cutter", "Drill", "Med", "Beam"])
	round_it.call(1)
	# From a head that only the second button gives, the first goes to what is in front, or puts it away.
	expect(tools._next(me), "Beam")
	tools.front = ""
	expect(tools._next(me), "")
	news.hear({"type": "Aim", "on": {"type": "Person", "value": 4}, "no": null})
	expect(hints.call()[0], "Seal your suit (hold)")
	news.hear({"type": "Aim", "on": {"type": "Person", "value": 7}, "no": "NoFiller"})
	expect(hints.call()[0], "Seal their suit: no sealant, it fills aboard a ship or indoors")
	news.hear({"type": "Aim", "on": null, "no": null})
	expect(hints.call()[0], "Seal a tear or a hole: nothing to seal here")
	tools.head = "Scan"
	for on: Variant in [{"type": "Ship", "value": 3}, {"type": "Part", "value": "Reactor"}, "Rock"]:
		news.hear({"type": "Aim", "on": on, "no": null})
		expect(hints.call()[0], "Scan it (hold)")
	news.panel.free()
	news.free()
