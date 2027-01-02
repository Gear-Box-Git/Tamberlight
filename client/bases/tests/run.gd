extends SceneTree
## godot --headless --path client -s res://bases/tests/run.gd
## Exits 1 if anything fails. With `-- picture=<folder>` and a display it saves the screens as pictures instead.

const Demo := preload("res://bases/tests/demo.gd")

var checks := 0
var failed := 0
var asked: Array = []


## A script error stops a test half way, so errors count as failures.
class Errors:
	extends Logger
	var seen: Array[String] = []
	func _log_error(_f: String, file: String, line: int, code: String, why: String, _n: bool, type: int, _t: Array[ScriptBacktrace]) -> void:
		if type != ERROR_TYPE_WARNING:
			seen.append("%s:%d %s %s" % [file, line, code, why])


## Takes requests and answers none.
class Asked:
	extends RefCounted
	func request(_a: Dictionary) -> int:
		return 1


func _initialize() -> void:
	_run.call_deferred()


func check(ok: bool, what: String) -> void:
	checks += 1
	if not ok:
		failed += 1
		printerr("FAIL " + what)


func _run() -> void:
	UiSettings.shared().path = "user://test_settings.cfg"
	UiBindings.shared().path = "user://test_settings.cfg"
	UiSettings.shared().reset()
	root.size = Vector2i(UiStyle.REF)
	for a in OS.get_cmdline_user_args():
		if a.begins_with("picture="):
			await _pictures(a.trim_prefix("picture="))
			return
	var errors := Errors.new()
	OS.add_logger(errors)
	_every_module()
	_doorways()
	_doors_move()
	_screens_to_use()
	_legs_reach_the_ground()
	_placing_rules()
	_damage_shows()
	await _base_screen()
	await _craft_screen()
	await _supply()
	await _bare_ground()
	await _live_screens()
	await _plain_words()
	await _typing_a_name()
	await _room_for_the_facts()
	for e in errors.seen:
		check(false, e)
	print("bases: %d checks, %d failed" % [checks, failed])
	quit(1 if failed > 0 or checks < 60 else 0)


func _model(modules: Array) -> BaseModel:
	var b := BaseModel.new()
	b.build(modules)
	return b


func _one(key: String, level: int, more := {}) -> Dictionary:
	var m := {"id": 1, "key": key, "cell": Vector2i(2, 2), "turn": 0, "level": level, "running": true, "health": 1.0}
	m.merge(more, true)
	return m


func _count(b: BaseModel, piece: String) -> int:
	return b.laid.get(piece, []).size()


func _every_module() -> void:
	var spec := BaseModel.load_spec()
	check(spec.modules.size() == BaseBook.all().modules.size(), "a model for every module")
	check(spec.cell == BaseBook.all().base.cell_m and BaseModel.PLOT_CELLS == BaseBook.all().base.plot_cells, "cells and plots as in the rules")
	for key: String in spec.modules:
		var s: Dictionary = spec.modules[key]
		check(s.size == BaseBook.all().modules[key].size and s.levels == BaseBook.all().modules[key].levels.size(), key + ": size and levels as in the rules")
		for p: Dictionary in s.fixed + s.moving:
			check(BaseModel.piece(p.piece) != null, "%s: no piece %s" % [key, p.piece])
		for k: Dictionary in s.slots:
			for p: String in [k.plain, k.door]:
				check(p == "" or BaseModel.piece(p) != null, "%s: no piece %s" % [key, p])
		var tall := 0.0
		for level in range(0, int(s.levels) + 1):
			var b := _model([_one(key, level)])
			check(b.get_child_count() > 0, "%s level %d draws nothing" % [key, level])
			var box := AABB()
			for piece: String in b.laid:
				if not piece in ["leg", "foot", "brace", "step", "step_post", "porch", "ramp", "ladder"]:
					for item: Array in b.laid[piece]:
						var one: AABB = item[0] * BaseModel.piece(piece).get_aabb()
						box = one if box.size == Vector3.ZERO else box.merge(one)
			var half: Vector2 = Vector2(s.size[0], s.size[1]) * spec.cell * 0.5
			var c := BaseModel.middle(key, Vector2i(2, 2), 0)
			if level > 0:
				tall = box.end.y
				for n in b.get_children():
					if n is MeshInstance3D:
						tall = maxf(tall, (n.transform * n.get_aabb()).end.y)
				var over := maxf(maxf(c.x - half.x - box.position.x, box.end.x - c.x - half.x), maxf(c.z - half.y - box.position.z, box.end.z - c.z - half.y))
				check(over < 0.35, "%s level %d is %.2f m over its cells" % [key, level, over])
			b.free()
		check(tall > s.height * 0.8 and tall < s.height + 5.5, "%s is %.1f m tall, the rules say %.1f" % [key, tall, s.height])


## A base's door starts shut and sets off gently, as every other door does.
func _doors_move() -> void:
	var s := BaseSite.new()
	s.add_child(s.model)
	s.model.build([_one("living", 1)])
	var id: int = s.model.leaves.keys()[0]
	var leaf: Node3D = s.model.leaves[id]
	var shut := leaf.transform
	var door := "door_%d" % id
	check(s.point_open(door) == 0.0, "a door starts shut")
	s.set_point(door, 1.0)
	s._process(BaseSite.SLIDE_S * 0.1)
	var first := leaf.position.distance_to(shut.origin)
	check(first > 0.0 and first < BaseSite.SLIDE * 0.05, "it sets off gently, %.3f m in the first tenth" % first)
	s._process(BaseSite.SLIDE_S * 0.4)
	s.set_point(door, 1.0)
	check(absf(leaf.position.distance_to(shut.origin) - BaseSite.SLIDE * 0.5) < 0.01, "told twice, it carries on from half way")
	s.set_point(door, 0.0)
	s._process(BaseSite.SLIDE_S)
	check(leaf.transform.is_equal_approx(shut), "and shuts again")
	s.free()


func _doorways() -> void:
	# Side by side: one doorway, open on both modules.
	var pair := [_one("living", 1), _one("store", 1, {"id": 2, "cell": Vector2i(3, 2)})]
	var doors := BaseModel.links(pair)
	check(doors.size() == 1 and doors[0].is_equal_approx(Vector2(-25, -22.5)), "a doorway in the middle of the shared side, got %s" % [doors])
	var b := _model(pair)
	check(_count(b, "drum_side_door") == 1 and _count(b, "vault_side_door") == 1, "both sides of the doorway are open")
	check(_count(b, "door_leaf") == 2, "each has a way in from outside")
	b.free()
	# End to end, at every turn, the frames must meet exactly.
	for t in 4:
		var f := BaseModel.footprint("living", t)
		var ends := [_one("living", 1, {"turn": t, "cell": Vector2i(5, 5)}), _one("living", 1, {"id": 2, "turn": t, "cell": Vector2i(5, 5) + (Vector2i(f.x, 0) if t % 2 else Vector2i(0, f.y))})]
		b = _model(ends)
		check(BaseModel.links(ends).size() == 1 and _count(b, "drum_end_door") == 3, "two drums end to end at turn %d" % t)
		b.free()
	check(BaseModel.links([_one("living", 1), _one("store", 0, {"cell": Vector2i(3, 2)})]).is_empty(), "no doorway into something still being built")
	check(BaseModel.links([_one("living", 1), _one("generator", 1, {"cell": Vector2i(3, 2)})]).is_empty(), "no doorway into an open module")
	# With something in front there is a ladder, not a stair through it.
	b = _model([_one("store", 1, {"cell": Vector2i(4, 4)}), _one("generator", 1, {"id": 2, "cell": Vector2i(5, 3)})])
	check(_count(b, "ladder") > 0 and _count(b, "step") == 0, "a ladder where stairs do not fit")
	b.free()
	# No power: windows and lamps go dark.
	b = _model([_one("living", 1, {"running": false})])
	check(b.get_children().all(func(n: Node) -> bool: return not String(n.name).ends_with("_lit") and not n is Light3D), "dark without power")
	b.free()


## Whatever can be used has something drawn where it is used, indoors, whether the power is on or not.
func _screens_to_use() -> void:
	for key: String in BaseModel.load_spec().modules:
		for turn in 4:
			for on: bool in [true, false]:
				var what := "%s at turn %d%s" % [key, turn, "" if on else " without power"]
				var site := BaseSite.create("", func(_x: float, _z: float) -> float: return 1.5)
				site.show_modules([{"id": 1, "kind": key, "x": 4, "z": 4, "turn": turn, "level": 1, "running": on, "health": 10.0}])
				var uses := site.points().filter(func(p: Dictionary) -> bool: return p["kind"] == "terminal")
				check(uses.filter(func(p: Dictionary) -> bool: return p["name"] == "term_base").size() == site.model.leaves.size(), what + ": a screen for each way in")
				var f := BaseModel.footprint(key, turn)
				var room := Rect2(Vector2.ZERO, Vector2(f) * BaseModel.load_spec().cell)
				var mid := BaseModel.middle(key, Vector2i(4, 4), turn)
				room.position = Vector2(mid.x, mid.z) - room.size * 0.5
				for p: Dictionary in uses:
					var at := Vector2(p["at"][0], p["at"][2])
					var seen := site.model.laid.keys().any(func(n: String) -> bool:
						return (n.begins_with("door_panel") or n == "in_bench") and not n.ends_with("_lit") and site.model.laid[n].any(func(i: Array) -> bool:
							var box: AABB = (i[0] * BaseModel.piece(n).get_aabb()).grow(0.05)
							return Rect2(box.position.x, box.position.z, box.size.x, box.size.z).has_point(at)))
					check(seen, "%s: nothing to see at %s" % [what, p["name"]])
					check(room.has_point(at), "%s: %s is out of doors" % [what, p["name"]])
				site.free()


func _legs_reach_the_ground() -> void:
	var b := BaseModel.new()
	b.ground = func(x: float, z: float) -> float: return 3.0 + 0.1 * x - 0.05 * z
	b.build([_one("store", 1, {"cell": Vector2i(6, 6), "turn": 1})])
	var feet: Array = b.laid.foot
	var worst := 0.0
	for f: Array in feet:
		var p: Vector3 = f[0].origin
		worst = maxf(worst, absf(p.y + b.ground.call(p.x, p.z)))
	check(feet.size() == BaseModel.spec.modules.store.legs.size() and worst < 0.01, "every foot stands on the ground, off by %.2f" % worst)
	var low: Vector3 = b.laid.step[-1][0].origin
	var gap: float = low.y + b.ground.call(low.x, low.z)
	check(gap >= 0.0 and gap < 0.3, "the last step is %.2f m up" % gap)
	b.free()


func _placing_rules() -> void:
	var base := Demo.base()
	check(BaseBook.why_not(base, "tent", Vector2i(8, 1), 0) == "", "free level ground is fine")
	check("already" in BaseBook.why_not(base, "tent", Vector2i(6, 5), 0), "taken")
	check("outside" in BaseBook.why_not(base, "greenhouse", Vector2i(8, 14), 0), "off the plot")
	check("too far" in BaseBook.why_not(base, "tent", Vector2i(15, 14), 0), "too steep")
	check("as many" in BaseBook.why_not(base, "workshop", Vector2i(8, 1), 0), "one workshop only")
	# The same cases as in crates/tl-sim/tests/bases.rs.
	var tent := _one("tent", 1, {"id": 1, "cell": Vector2i(8, 8)})
	var ways := func(modules: Array, down: float) -> Array:
		return BaseModel.shut_in(modules, func(_x: float, _z: float) -> float: return down)
	for t: Array in [[7, true], [6, true], [5, false], [4, false]]:
		var by := _one("generator", 1, {"id": 2, "cell": Vector2i(8, t[0])})
		check((ways.call([tent, by], 3.0) == [1]) == t[1], "a generator at row %d in front of a tent's door" % t[0])
	var hall := _one("living", 1, {"id": 3, "cell": Vector2i(9, 8)})
	var near := _one("generator", 1, {"id": 2, "cell": Vector2i(8, 7)})
	check(ways.call([tent, near, hall], 3.0).is_empty(), "the hall next door lets people in")
	check(ways.call([tent, near, hall, _one("generator", 1, {"id": 4, "cell": Vector2i(9, 7)})], 3.0) == [1, 3], "both doors blocked")
	var bay := _one("rover_bay", 1, {"id": 1, "cell": Vector2i(7, 9)})
	check(ways.call([bay], 3.0).is_empty(), "a rover bay can be driven into")
	check(ways.call([bay, _one("shield", 1, {"id": 2, "cell": Vector2i(7, 7)})], 3.0) == [1], "a ramp needs its length clear")
	check(ways.call([tent], -1.0) == [1], "a door into the hillside is no way in")
	check(BaseBook.minutes(59.2) == "1 h" or BaseBook.minutes(59.2) == "60 min", "minutes")
	check(BaseBook.minutes(150) == "2 h 30 min", "hours and minutes")
	check(is_equal_approx(BaseBook.performance(500), 1.0) and BaseBook.performance(1000) > 1.0, "shop quality changes nothing")


## Soot below three quarters, smoke once broken, nothing on something sound, and never too much on a whole base.
func _damage_shows() -> void:
	var marks := func(b: BaseModel) -> Array:
		var out := [b.find_children("*", "Decal", true, false).size(), b.find_children("*", "GPUParticles3D", true, false).size()]
		b.free()
		return out
	for key: String in BaseModel.load_spec().modules:
		var sound: Array = marks.call(_model([_one(key, 1, {"health": 0.9})]))
		var hurt: Array = marks.call(_model([_one(key, 1, {"health": 0.5})]))
		var wreck: Array = marks.call(_model([_one(key, 1, {"health": 0.1})]))
		check(sound == [0, 0], "%s is clean while sound: %s" % [key, sound])
		check(hurt[0] >= 2 and hurt[1] == 0, "%s is sooty when hurt: %s" % [key, hurt])
		check(wreck[0] > hurt[0] and wreck[1] == (0 if key == "landing_pad" else 1), "%s smokes when broken: %s" % [key, wreck])
	var all := []
	for i in 40:
		all.append(_one("tent", 1, {"id": i + 1, "cell": Vector2i(i % 8, i / 8), "health": 0.1}))
	var most: Array = marks.call(_model(all))
	check(most == [BaseModel.MOST_BURNS, BaseModel.MOST_SMOKE], "a base in ruins keeps to its limits: %s" % [most])


func _show(s: UiScreen) -> void:
	s.setup(UiState.new(), null, null)
	root.add_child(s)
	await process_frame
	await process_frame


func _press(s: Node, key: String) -> bool:
	for n: Node in s.find_children("*", "Button", true, false):
		if n.get_meta("key", "") == key and not (n as Button).disabled:
			(n as Button).pressed.emit()
			return true
	return false


func _texts(s: Node) -> String:
	var out := ""
	for n: Node in s.find_children("*", "Label", true, false):
		out += (n as Label).text + "\n"
	for n: Node in s.find_children("*", "Button", true, false):
		out += (n as Button).text + "\n"
	return out


func _base_screen() -> void:
	var s := BaseScreen.new()
	s.base = Demo.base()
	s.asked.connect(func(r: Dictionary) -> void: asked.append(r))
	await _show(s)
	check("21.4 kW" in _texts(s) and "12 days" in _texts(s), "the first page shows power and rent")
	check(s.plan.has_focus(), "a controller starts on the plan")
	check(_press(s, "tab:build") and _press(s, "kind:tent"), "choose a tent")
	s.plan.move_to(Vector2i(6, 5))
	s.plan.pressed.emit(s.plan.at)
	check(asked.is_empty() and s.plan.why != "", "cannot place on top of something")
	s.plan.move_to(Vector2i(8, 1))
	check("short" in s.plan.why, "says what is missing: " + s.plan.why)
	s.base.aboard["suit_cloth"] = {"kg": 60, "quality": 500}
	s.refresh()
	check(s.plan.why == "", "enough with what you carry")
	s.turn()
	s.plan.pressed.emit(s.plan.at)
	check(asked == [{"type": "Place", "module": "tent", "cell": Vector2i(8, 1), "turn": 1}], "asks to place it, got %s" % [asked])
	check(s.back() and s.plan.placing == "" and s.back() and s.page == "running" and not s.back(), "back steps out one thing at a time")
	asked.clear()
	s._on_plan(Vector2i(7, 5))
	check(s.page == "module" and "Living drum, level 2 of 3" in _texts(s), "a press on the plan opens the module")
	check(_press(s, "Switch") and asked == [{"type": "Switch", "id": 1, "on": false}], "switch it off")
	asked.clear()
	check(_press(s, "down") and asked.is_empty(), "taking down asks first")
	check(_press(s, "down") and asked == [{"type": "TakeDown", "id": 1}], "then does it")
	s.base.may_build = false
	s.open("running")
	s._on_plan(Vector2i(7, 5))
	check(not _press(s, "Switch"), "guests cannot switch things")
	asked.clear()
	s.queue_free()
	await process_frame


func _craft_screen() -> void:
	var s := CraftScreen.new()
	s.craft = Demo.craft()
	s.asked.connect(func(r: Dictionary) -> void: asked.append(r))
	await _show(s)
	check(s.group == CraftScreen.REACH and s.listed()[0] in ["gun.ostrell_p9", "gun.harrow_torch", "gun.dray_plain"], "it opens on the plans you have, got %s" % [s.listed()])
	check(s.listed().any(func(k: String) -> bool: return k == "part.handle_cord") and not "gun.patch_bucket" in s.listed(), "then those you can buy")
	s.craft = {"bench": 2, "money": 1500, "trust": {}, "known": {}, "stock": {}}
	check(s.listed()[0] == "part.handle_cord" and "Plan, 160 credits" in _texts(s) and "Tie it on yourself" in _texts(s), "a new player sees what is cheapest first, and what it does: %s" % [s.listed()])
	s.craft = Demo.craft()
	_press(s, "group:Guns")
	check(s.listed().size() == 28, "all the guns are listed, got %d" % s.listed().size())
	s._choose("gun.ostrell_p9")
	check(s.why_not("gun.ostrell_p9") == "" and "Up " in _texts(s), "better steel shows as better")
	check(_press(s, "do") and asked == [{"type": "Make", "design": "gun.ostrell_p9"}], "make it, got %s" % [asked])
	asked.clear()
	s._choose("gun.patch_bucket")
	check("plan" in s.why_not("gun.patch_bucket") and not _press(s, "do"), "no plan and no trust")
	check(_press(s, "group:Materials"), "materials")
	s.craft = Demo.craft().merged({"things": false}, true)
	s.group = CraftScreen.REACH
	s.refresh()
	check(s.group == "Materials" and "mill_plate" in s.listed() and not _press(s, "group:Guns"), "where nobody fights there are only materials: %s" % [s.listed()])
	s.craft = Demo.craft()
	s._choose("mill_plate")
	check(_press(s, "do") and asked[0].type == "Refine", "refine a batch")
	asked.clear()
	check(_press(s, "order:2") and asked == [{"type": "Collect", "order": 2}], "pick up a finished order")
	asked.clear()
	for g in CraftScreen.GROUPS:
		s.group = g
		s.refresh()
		check(not s.listed().is_empty(), g + " is not empty")
	s.craft = {}
	check("Asking..." in _texts(s) and "no power" not in _texts(s) and "0 credits" not in _texts(s) and s.listed().is_empty(), "with nothing known it says it is asking, and no facts")
	s.queue_free()
	await process_frame


## Material is bought once, brought in, and never asked for twice.
func _supply() -> void:
	var state := UiState.new()
	state.money = 1500
	state.deals = {"open": true, "shop": {"place": "Corrin Ring", "crates": [], "shelves": [{"good": "fine_steel", "crate_kg": 400, "buy": [165, 331]}, {"good": "resin", "crate_kg": 180, "buy": []}]}}
	state.making = {"open": true, "bench": {"bench": "works.corrin", "level": 2, "goods": [{"good": "copper_wire", "kg": 5, "quality": 500, "crates": []}], "crates": [], "things": [], "orders": [], "known": [], "trust": []}}
	var s := CraftScreen.new()
	s.setup(state, UiGameLink.new(state), null)
	root.add_child(s)
	await process_frame
	var p := s.supply.plan([["fine_steel", 401], ["copper_wire", 5], ["resin", 1]])
	check(p.buy == [["fine_steel", 2, 800, 331]] and p.cost == 331 and p.lacks == ["resin"] and p.bring.is_empty(), "two crates of steel, the wire is there, and resin is sold out: %s" % [p])
	s.supply.fetch([["fine_steel", 1]])
	check(s.supply.busy and s.supply._bought.has("fine_steel"), "it buys")
	s.supply._asked = ""
	s.supply._next()
	check(s.supply.busy and s.supply._asked == "", "and waits for the crate rather than buying again")
	state.making["bench"]["crates"] = [{"item": "7", "good": "fine_steel", "kg": 400, "quality": 500}]
	s.supply._next()
	check(not s.supply.busy and s.desk.waiting, "then empties it into the store")
	state.making["bench"]["bench"] = "base.9"
	check(s.supply.plan([["resin", 1]]).buy.is_empty(), "a base has no shop")
	s.queue_free()
	await process_frame
	check(HomesScreen.first_takes().map(func(t: Array) -> int: return int(t[1])) == [60, 3340, 120], "what a first base takes: %s" % [HomesScreen.first_takes()])


func _bare_ground() -> void:
	var s := BaseScreen.new()
	s.base = Demo.base().merged({"modules": [], "queue": [], "stock": {}, "aboard": {}, "yard_room": 1000, "may_build": true,
		"crates": [{"item": "1", "good": "hull_plate", "kg": 700}, {"item": "2", "good": "hull_plate", "kg": 400}, {"item": "3", "good": "suit_cloth", "kg": 60}]}, true)
	s.asked.connect(func(r: Dictionary) -> void: asked.append(r))
	asked.clear()
	await _show(s)
	check("Rover bay" not in _texts(s), "what is of no use yet is not for sale")
	check("Nothing stands here yet" in _texts(s) and not _press(s, "tent"), "bare ground says what to do, and that the goods are still in the crates")
	check(_press(s, "Bring") and asked == [{"type": "Bring", "items": ["1", "3"]}], "the drones unload what there is room for, got %s" % [asked])
	s.base = s.base.merged({"crates": [], "aboard": {"hull_plate": {"kg": 700, "quality": 500}, "suit_cloth": {"kg": 60, "quality": 500}}}, true)
	check(_press(s, "tent") and s.plan.placing == "tent", "then a tent is one press away")
	asked.clear()
	s.queue_free()
	await process_frame


## What the server sends, through to the screens.
func _live_screens() -> void:
	check("1.2 t" in Making.happening({"Refuelled": {"kg": 1222}})[0] or "1,222 kg" in Making.happening({"Refuelled": {"kg": 1222}})[0], "a filled tank is told of: %s" % [Making.happening({"Refuelled": {"kg": 1222}})])
	var card := {"id": 9, "name": "Dust & Tea", "body": 2, "lat": 36.0, "lon": -18.0, "rent_minutes": 5000, "last": [3, "NoFuel"]}
	var leave := {"build": true, "own": true}
	var state := UiState.new()
	state.money = 500
	state.making = {
		"open": true, "bases": true, "mine": [card],
		"base": {"card": card, "may": leave, "plots": [[0, 0]], "modules": [{"id": 1, "kind": "tent", "x": 8, "z": 8, "turn": 0, "level": 1, "running": true, "on": true, "health": 900}],
			"queue": [], "power": [0, 0, 0, 0, 0], "air": true, "goods": [{"good": "copper_wire", "kg": 40, "quality": 500, "crates": [{"kind": "copper_wire", "kg": 40, "by_hand": true}]}],
			"room": 500, "yard": [], "yard_room": 100, "racks": 4, "things": [], "crates": [], "guests": [{"id": 5, "name": "Ann", "role": "Builder"}], "ore_left": 0, "log": [[3, "NoFuel"], [9, "NoFuel"], [9000, "NoPower"]]},
		"bench": {"bench": "base.9", "level": 0, "goods": [], "crates": [], "things": [], "orders": [], "known": [], "trust": []},
	}
	var b := Making.base(state)
	check(b.news == ["The generator has run out of fuel."], "old news is left out and none is said twice, got %s" % [b.news])
	check(b.held == 40 and b.rent_days == 3 and b.modules[0].health == 0.9, "the base in the screen's own terms")
	check(Making.where(card) == "Oru, 36.0° north, 18.0° west", "where it is: " + Making.where(card))

	var stores := StoresScreen.new()
	stores.at_base = true
	stores.setup(state, UiGameLink.new(state), null)
	root.add_child(stores)
	await process_frame
	await process_frame
	check("Copper wire" in _texts(stores) and "Draw" not in _texts(stores), "goods go by their own names")
	stores._pick_group(StoresScreen.PEOPLE)
	check("Ann" in _texts(stores), "who may come in")
	stores.queue_free()

	var homes := HomesScreen.new()
	homes.setup(state, null, null)
	root.add_child(homes)
	await process_frame
	await process_frame
	check("Dust & Tea" in _texts(homes) and "3 days" in _texts(homes), "your bases and their rent")
	var flies := func() -> bool: return homes._foot.get_children().any(func(n: Node) -> bool: return n is Button and n.text == "Fly there")
	check(not flies.call(), "on foot nobody is flown anywhere")
	state.context = "pilot"
	state.landing = {"state": "down"}
	homes.refresh()
	check(not flies.call(), "nor to where the ship stands already")
	state.landing = {}
	homes.refresh()
	check(flies.call(), "from the pilot's seat there is a course to it")
	homes.queue_free()
	await process_frame


func _made(mine: Array, modules := []) -> Dictionary:
	var card := {"id": 9, "name": "Dust & Tea", "body": 2, "lat": 36.0, "lon": -18.0, "rent_minutes": 100000, "last": null}
	return {"open": true, "bases": true, "mine": mine,
		"base": {"card": card, "may": {"build": false, "own": true}, "plots": [[0, 0]], "modules": modules,
			"queue": [], "power": [0, 0, 0, 0, 0], "air": true, "goods": [], "room": 500, "yard": [], "yard_room": 100, "racks": 4, "things": [], "crates": [], "guests": [], "ore_left": 0, "log": []},
		"bench": {"bench": "base.9", "level": 1, "goods": [], "crates": [], "things": [], "orders": [], "known": [], "trust": []}}


func _open(s: UiScreen, state: UiState, linked := true) -> void:
	s.setup(state, UiGameLink.new(state) if linked else null, null)
	root.add_child(s)
	await process_frame
	await process_frame


func _close(s: UiScreen) -> void:
	s.queue_free()
	await process_frame


## What the screens say when a thing cannot be done, or is not yet known.
func _plain_words() -> void:
	var state := UiState.new()
	var craft := CraftScreen.new()
	await _open(craft, state)
	craft.first_ask()
	state.notice.emit(UiWords.REFUSALS["TooFar"], "attention")
	check("Stand at a workbench" in _texts(craft), "away from a bench it says so: " + _texts(craft))
	state.making = _made([])
	state.take({"making": state.making})
	craft.craft = Making.craft(state)
	check("Stand at a workbench" not in _texts(craft), "and stops once it has heard")
	craft.craft = Demo.craft().merged({"trust": {}, "known": {}}, true)
	craft.group = "Guns"
	craft.refresh()
	check("Plan: needs trust 1 with " in _texts(craft) and "Plan at trust" not in _texts(craft), "says what trust, and with whom")
	check("rack" not in str(CraftScreen.USES) and "suit locker" not in str(CraftScreen.USES), "the places are those in the world")
	await _close(craft)

	var stores := StoresScreen.new()
	stores.at_base = true
	await _open(stores, UiState.new())
	check("Asking..." in _texts(stores) and "Workshop\n" not in _texts(stores) and "Nothing is kept" not in _texts(stores), "unheard of, the stores say nothing of themselves: " + _texts(stores))
	await _close(stores)
	UiSettings.shared().set_value("text_scale", 2.0)
	state = UiState.new()
	state.making = _made([])
	stores = StoresScreen.new()
	stores.at_base = true
	await _open(stores, state)
	stores._pick_group(StoresScreen.RACKS)
	check(stores._detail.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return l.text == "The racks are empty."), "with large text the empty words are on the right")
	await _close(stores)
	UiSettings.shared().reset()

	var card := {"id": 9, "name": "Dust & Tea", "body": 2, "lat": 36.0, "lon": -18.0, "rent_minutes": 100000, "last": null}
	state = UiState.new()
	state.making = _made([card])
	var homes := HomesScreen.new()
	await _open(homes, state, false)
	var said := _texts(homes)
	check("Rent can be paid 60 days ahead at most." in said and "Rent for 7 days" in said and "840 credits" in said, "why rent cannot be paid, and what it costs: " + said)
	check("Rename" in said and "Give up this base" in said and "Add the plot on the left" in said, "buttons that read apart: " + said)
	await _close(homes)
	var ground := HomesScreen.new()
	state.making["mine"] = []
	await _open(ground, state, false)
	check("choose The ground here" in _texts(ground), "how to claim")
	await _close(ground)
	await _ground_for_a_company()

	var base := BaseScreen.new()
	base.base = Demo.base().merged({"may_build": false, "rent_days": 60}, true)
	await _show(base)
	check("Only builders can build here." in _texts(base), "why Build is off")
	check("Rent can be paid 60 days ahead at most." in _texts(base), "why rent is off")
	await _close(base)
	state.making["base"]["card"]["rent_minutes"] = -10
	check(Making.base(state).owed, "rent owed is known")
	base = BaseScreen.new()
	base.base = Making.base(state)
	await _open(base, state)
	base._last = "Place"
	base.desk.answered.emit(UiWords.REFUSALS["NotAllowed"])
	check("The rent is owed. Pay it first." in _texts(base), "a refusal says the rent is owed")
	await _close(base)


## Ground can be claimed for the company one is in, and its bases say whose they are.
func _ground_for_a_company() -> void:
	var state := UiState.new()
	state.making = _made([{"id": 9, "name": "Lamp House", "body": 2, "lat": 36.0, "lon": -18.0, "rent_minutes": 5000, "last": null, "company": "Lamp and Line"}])
	var s := HomesScreen.new()
	await _open(s, state)
	check("Belongs to" in _texts(s) and "Lamp and Line" in _texts(s), "whose base it is")
	state.making["survey"] = {"water": 50, "ore": 50, "quality": 500, "danger": 100, "fee": 4000, "fit": true, "why_not": null}
	s.link.game = Asked.new()
	s._pick_group(HomesScreen.GROUND)
	check(not "It will belong to" in _texts(s), "no question without a company")
	state.social = {"company": {"id": 81, "name": "Lamp and Line", "tag": "LAMP"}}
	s.refresh()
	check("Claim it for Lamp and Line instead" in _texts(s), "the choice: " + _texts(s))
	s.for_company = true
	s.refresh()
	check("Claim it for yourself instead" in _texts(s) and s.name_edit.text == "Lamp and Line's base", "and back, with a name to go with it")
	state.making["survey"].merge({"fit": false, "why_not": "Rank"}, true)
	s.refresh()
	check("Your rank does not let you" in _texts(s), "why not")
	state.social = {}
	s.refresh()
	check(not s.for_company, "nobody claims for a company they have left")
	await _close(s)


## The screen is drawn again every few seconds, also while a name is being typed.
func _typing_a_name() -> void:
	var state := UiState.new()
	state.making = _made([{"id": 9, "name": "Dust & Tea", "body": 2, "lat": 36.0, "lon": -18.0, "rent_minutes": 5000, "last": null}])
	var s := HomesScreen.new()
	await _open(s, state, false)
	var e := s.name_edit
	e.grab_focus()
	e.edit()
	e.text = "New name"
	e.select(4, 8)
	e.caret_column = 3
	s.refresh()
	await process_frame
	e = s.name_edit
	check(e.text == "New name" and e.caret_column == 3, "the typing place stays, got %d" % e.caret_column)
	check(e.get_selected_text() == "name", "so does what is selected: '%s'" % e.get_selected_text())
	check(e.has_focus() and e.is_editing(), "and it is still being typed in")
	await _close(s)


## With large text the orders on the bench leave what a thing takes room to be read.
func _room_for_the_facts() -> void:
	UiSettings.shared().set_value("text_scale", 2.0)
	var s := CraftScreen.new()
	s.craft = Demo.craft()
	await _show(s)
	await process_frame
	var facts := (s._detail.get_parent() as Control)
	var side := facts.get_parent() as Control
	check(facts.size.y > side.size.y * 0.45, "the facts have %d of %d" % [facts.size.y, side.size.y])
	check(s._do.get_global_rect().end.y <= side.get_global_rect().end.y + 1, "the button is in view")
	await _close(s)
	UiSettings.shared().reset()


func _pictures(to: String) -> void:
	DirAccess.make_dir_recursive_absolute(to)
	root.content_scale_size = Vector2i(UiStyle.REF)
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	var back := ColorRect.new()
	back.color = Color("161a1b")
	back.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(back)
	for name: String in ["base", "build", "module", "craft"]:
		var s: UiScreen
		if name == "craft":
			s = CraftScreen.new()
			s.craft = Demo.craft()
		else:
			s = BaseScreen.new()
			s.base = Demo.base()
		await _show(s)
		match name:
			"build":
				s.pick("tent")
				s.base.aboard["suit_cloth"] = {"kg": 60, "quality": 500}
				s.plan.move_to(Vector2i(9, 2))
				s.refresh()
			"module":
				s._on_plan(Vector2i(7, 5))
			"craft":
				s._choose("gun.ostrell_p9")
				s.refresh()
		for i in 4:
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s/%s.png" % [to, name])
		s.free()
	quit()
