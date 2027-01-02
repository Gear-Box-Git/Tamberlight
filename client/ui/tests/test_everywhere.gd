extends UiTest
## Every screen, in every state we can think of, at every window shape and text size.

const Kit := preload("res://gear/dev/kit_shot.gd")
const Fight := preload("res://ui/tests/test_combat.gd")
const Shot := preload("res://gear/dev/locker_shot.gd")
const Bases := preload("res://bases/tests/demo.gd")

const SIZES: Array[Vector2i] = [Vector2i(1440, 810), Vector2i(1024, 768), Vector2i(1280, 1024), Vector2i(1920, 1200), Vector2i(2560, 1080), Vector2i(3840, 1080)]
const TEXTS: Array[float] = [1.0, 0.8, 2.0]
const LONG := "Bartholomew Featherstonehaugh"


## Facts at the far end of what the server allows.
static func extreme(s: UiState) -> void:
	UiDemo.fill(s)
	var offers := []
	for i in 40:
		var o: Dictionary = UiDemo.offers()[i % 7].duplicate(true)
		o["id"] = 100 + i
		o["title"] = "Carry the last of the winter medicine to the far side of the canyon"
		o["line"] = "Hauling, 128 crates of unusually fragile laboratory glass, spoils in 38 min"
		o["pay"] = 98765432
		o["why_not"] = "They trust you 1 of 5, and need 3. You also need a ship with room for 128 crates."
		offers.append(o)
	var crew := []
	var jobs := []
	for i in 16:
		crew.append({"name": LONG + " %d" % i, "where": "Wreck of the Patience, forward cargo handling deck", "doing": "Cutting the long drive out of its bay", "online": i % 3 != 0, "talking": i % 2 == 0, "you": i == 0})
	for i in 6:
		var j := UiDemo.first_job()
		j.merge({"id": 200 + i, "title": offers[0]["title"], "line": offers[0]["line"], "pay": 98765432, "hint": "Take the lift from your flat, then walk to the far end of the hangar and round the back of the ship."}, true)
		jobs.append(j)
	var log := range(50).map(func(i: int) -> Dictionary: return {"text": "Wreck of the Patience, salvage share", "amount": -98765432, "when": "23:59"})
	s.take({"player_name": LONG, "offers": offers, "crew": crew, "jobs": jobs, "money": 9876543210, "money_log": log, "law": "wanted in every port",
		"places": {"oru": {"trip_min": 4000.0, "fuel": 1.5, "weather": "Sandstorm in the southern basin", "law": "City guard, very strict", "crew": [LONG, LONG + " 2", "Juno", "Ari"],
			"note": "Something is in the way from here. Fly round it first.", "note_tone": "attention", "wick": {"cost": 9876.0, "trouble": "no_glass"}}},
		"wick": {"glass": 12.0, "glass_max": 9999.0, "warm_s": 60.0}, "route": "",
		"objective": {"title": offers[0]["title"], "steps": range(6).map(func(i: int) -> Dictionary: return {"text": "Carry crate %d to the clinic behind the market" % i, "done": i < 2}), "hint": jobs[0]["hint"]}})


static func blank(s: UiState) -> void:
	s.take({"connected": true, "context": "foot"})


## What a player would see as broken: words cut off, off the window, or on top of each other.
static func faults(under: Control, seen: Rect2) -> Array[String]:
	var out: Array[String] = []
	var kept: Array = [] # [control, what shows of it]
	for c: Control in under.find_children("*", "Control", true, false):
		if not (c is Label or c is Button or c is LineEdit) or not c.is_visible_in_tree() or c.modulate.a < 0.05:
			continue
		var words := str(c.get("text")).left(34)
		if words == "" and not c is LineEdit:
			continue
		var r := c.get_global_rect()
		var shows := r
		var inside := false
		var p := c.get_parent()
		while p != null and p != under.get_parent():
			if p is ScrollContainer or (p is Control and p.clip_contents):
				var hole: Rect2 = p.get_global_rect()
				var slides: bool = p is ScrollContainer and p.horizontal_scroll_mode != ScrollContainer.SCROLL_MODE_DISABLED
				if not slides and not inside and (r.position.x < hole.position.x - 1 or r.end.x > hole.end.x + 1):
					out.append("'%s' is cut at the side" % words)
				inside = p is ScrollContainer or inside
				if not inside and (r.position.y < hole.position.y - 1 or r.end.y > hole.end.y + 1):
					out.append("'%s' is cut above or below" % words)
				shows = shows.intersection(hole)
			p = p.get_parent()
		if c is Label and c.text_overrun_behavior == TextServer.OVERRUN_NO_TRIMMING and c.size.x + 1 < c.get_combined_minimum_size().x:
			out.append("'%s' is squeezed" % words)
		if not inside and not seen.grow(1).encloses(r):
			out.append("'%s' leaves the window: %s" % [words, r])
		if shows.size.x > 2 and shows.size.y > 2:
			for k in kept:
				var other: Rect2 = k[1]
				var both := shows.intersection(other)
				if both.size.x > 3 and both.size.y > 5 and not k[0].is_ancestor_of(c) and not c.is_ancestor_of(k[0]):
					out.append("'%s' covers '%s'" % [words, str(k[0].get("text")).left(34)])
			kept.append([c, shows])
	return out


func _sweep(name: String, make: Callable, prepare: Callable) -> void:
	var told := {}
	for facts: Array in [["no facts", blank], ["normal", func(s: UiState) -> void: UiDemo.fill(s)], ["extreme", extreme]]:
		for text in TEXTS:
			UiSettings.shared().set_value("text_scale", text)
			var s := UiState.new()
			(facts[1] as Callable).call(s)
			var link := UiGameLink.new(s)
			var c := UiControls.new()
			tree.root.add_child(link)
			tree.root.add_child(c)
			var screen: UiScreen = make.call()
			screen.setup(s, link, c)
			tree.root.add_child(screen)
			for dims in SIZES:
				tree.root.size = dims
				await frames(2)
				for page: Array in prepare.call(screen, facts[0]):
					(page[1] as Callable).call()
					await frames(3)
					var where := "%s%s" % [name, " " + page[0] if page[0] != "" else ""]
					for f in faults(screen, tree.root.get_visible_rect()):
						var id := "%s: %s" % [where, f.get_slice(":", 0)]
						if not told.has(id):
							told[id] = true
							check(false, "%s, %s, %s, text %s: %s" % [where, facts[0], dims, text, f])
					var has := tree.root.gui_get_focus_owner()
					if (has == null or not screen.is_ancestor_of(has)) and not told.has(where):
						told[where] = true
						check(false, "%s, %s, %s, text %s: nothing has focus" % [where, facts[0], dims, text])
					elif dims == SIZES[0] and [facts[0], text] in [["normal", 1.0], ["extreme", 2.0]] and not told.has(where + " reach"):
						for f in await _out_of_reach(screen):
							told[where + " reach"] = true
							check(false, "%s, %s, text %s: %s" % [where, facts[0], text, f])
			screen.free()
			link.free()
			c.free()
	tree.root.size = Vector2i(UiStyle.REF)


const WAYS: Array[JoyButton] = [JOY_BUTTON_DPAD_DOWN, JOY_BUTTON_DPAD_RIGHT, JOY_BUTTON_DPAD_UP, JOY_BUTTON_DPAD_LEFT]


## Walks a screen with a controller's four directions, as a player would, until it has been to everything that showed
## at first. Says what it never comes to, or comes to out of sight. Lists follow what has focus, so where one stands is
## the control and all that can be pressed at that moment.
func _out_of_reach(screen: Control) -> Array[String]:
	var out: Array[String] = []
	var wanted := {}
	for c in _stops(screen):
		wanted[_known_as(screen, c)] = _called(c)
	for list: ScrollContainer in screen.find_children("*", "ScrollContainer", true, false):
		var bar := list.get_v_scroll_bar()
		if not list.is_visible_in_tree() or list.focus_mode == Control.FOCUS_ALL or list.vertical_scroll_mode == ScrollContainer.SCROLL_MODE_DISABLED \
				or bar.max_value <= bar.page + 2.0 or _stops(screen).any(func(c: Control) -> bool: return list.is_ancestor_of(c)):
			continue
		await _pull(1.0)
		var got := list.scroll_vertical
		await _pull(-1.0)
		if got <= 0 or (screen is UiScreen and not screen.hints.get_children().any(func(k: Node) -> bool: return k is UiKeyHint and k.visible and "Read on" in k.shown())):
			var said := list.find_children("*", "Label", true, false)
			out.append("no way to read to the end of '%s'" % (said[0].text.left(30) if not said.is_empty() else str(list.name)))
	var been := {} # where: {way: where that led}
	var tried := {} # control: {way: true}, whatever else showed then
	var here := await _look(screen, out, wanted)
	var moves := 0
	while moves < (20000 if OS.has_environment("REACH") else 250): # the longest lists take thousands
		moves += 1
		if wanted.is_empty() or here == "":
			break
		var way := _next_way(been, here, tried)
		if way == JOY_BUTTON_INVALID:
			way = _next_way(been, here, {})
		if way == JOY_BUTTON_INVALID:
			break
		var c := tree.root.gui_get_focus_owner()
		tried.get_or_add(here.get_slice(" #", 0), {})[way] = true
		if c.has_signal("adjust") and way in [JOY_BUTTON_DPAD_LEFT, JOY_BUTTON_DPAD_RIGHT]:
			been[here][way] = here # these change the setting
			continue
		for again in 40:
			tree.root.push_input(pad_button(way))
			tree.root.push_input(pad_button(way, false))
			if c is BaseButton or c is LineEdit or tree.root.gui_get_focus_owner() != c:
				break # only a map or a plan has steps of its own to take first
		var there := await _look(screen, out, wanted, c)
		been[here][way] = there
		here = there
	for w: String in wanted.values() if moves < 250 or OS.has_environment("REACH") else []:
		out.append("no way to %s with a controller, after %d moves" % [w, moves])
	return out


## The right stick, held up or down for a moment.
func _pull(way: float) -> void:
	for v in [way, 0.0]:
		var e := InputEventJoypadMotion.new()
		e.axis = JOY_AXIS_RIGHT_Y
		e.axis_value = v
		tree.root.push_input(e)
		var began := Time.get_ticks_msec() # a frame here may take no time at all
		while Time.get_ticks_msec() < began + 40: await frames(12)


func _look(screen: Control, out: Array[String], wanted: Dictionary, before: Control = null) -> String:
	await frames(4)
	var at := tree.root.gui_get_focus_owner()
	if at == null or not screen.is_ancestor_of(at):
		out.append("focus is lost")
		return ""
	var seen := at.get_global_rect()
	var p := at.get_parent()
	while p != null and p != screen:
		if p is ScrollContainer: seen = seen.intersection(p.get_global_rect())
		p = p.get_parent()
	var says := "%s has focus out of sight, %s" % [_called(at), at.get_global_rect()]
	if at != before and at.size.y > 2 and seen.intersection(tree.root.get_visible_rect()).size.y < minf(12.0, at.size.y) and not says in out:
		out.append(says)
	var me := _known_as(screen, at)
	wanted.erase(me)
	return me + " #" + str(hash(_stops(screen).map(func(c: Control) -> String: return _known_as(screen, c))))


## A way not yet tried from here, or else the first step to the nearest place that has one.
## Ways never tried from the same control come first, given `tried`.
static func _next_way(been: Dictionary, here: String, tried: Dictionary) -> JoyButton:
	var queue: Array = [[here, JOY_BUTTON_INVALID]]
	var met := {here: true}
	while not queue.is_empty():
		var at: Array = queue.pop_front()
		var known: Dictionary = been.get_or_add(at[0], {})
		for way in WAYS:
			var first: JoyButton = way if at[1] == JOY_BUTTON_INVALID else at[1]
			if not known.has(way):
				if not tried.get(at[0].get_slice(" #", 0), {}).has(way): return first
				continue
			if not met.has(known[way]):
				met[known[way]] = true
				queue.append([known[way], first])
	return JOY_BUTTON_INVALID


static func _stops(screen: Control) -> Array:
	return screen.find_children("*", "Control", true, false).filter(func(c: Control) -> bool:
		return c.focus_mode == Control.FOCUS_ALL and c.is_visible_in_tree() and not (c is BaseButton and c.disabled))


static func _known_as(screen: Control, c: Control) -> String:
	var out := str(c.get("text")).left(20)
	var n: Node = c
	while n != screen:
		out = "%d/%s" % [n.get_index(), out]
		n = n.get_parent()
	return out


static func _called(c: Control) -> String:
	return "'%s' (%s)" % [str(c.get("text") if c.get("text") != null else c.name).left(34), c.get_class()]


func _plain(_s: UiScreen, _f: String) -> Array:
	return [["", func() -> void: pass]]


func _setup() -> void:
	var r := tree.root
	r.content_scale_size = Vector2i(UiStyle.REF)
	r.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	r.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND


func test_menus_everywhere() -> void:
	_setup()
	for made: GDScript in [UiTitleScreen, UiServersScreen, UiPauseScreen, UiCreditsScreen]:
		await _sweep(made.get_global_name(), made.new, _plain)


func test_settings_everywhere() -> void:
	_setup()
	await _sweep("Settings", UiSettingsScreen.new, func(s: UiSettingsScreen, _f: String) -> Array:
		return UiSettingsScreen.page_names().map(func(p: String) -> Array: return [p, func() -> void:
			s.open_page(p)
			s.first_focus()]))


func test_map_and_jobs_everywhere() -> void:
	_setup()
	await _sweep("Map", UiMapScreen.new, func(s: UiMapScreen, _f: String) -> Array:
		return ["corrin", "oru", "grindstone"].map(func(p: String) -> Array: return [p, func() -> void: s.view.select(p)]))
	await _sweep("Jobs", UiJobsScreen.new, _plain)


func test_wrist_everywhere() -> void:
	_setup()
	await _sweep("Wrist", UiWristFlat.new, func(s: UiWristFlat, _f: String) -> Array:
		return UiWristApps.APPS.map(func(a: String) -> Array: return [a, s.open_app.bind(a)]))


func test_deals_everywhere() -> void:
	_setup()
	for made: GDScript in [UiTradeScreen, UiContractScreen, UiWorksScreen, UiYardScreen, UiSwapScreen]:
		await _sweep(made.get_global_name(), made.new, func(s: UiDealScreen, f: String) -> Array:
			if f != "no facts":
				s.link.names[4] = "Ari" if f == "normal" else LONG
				s.state.take({"deals": UiDemo.deals().merged({"works": UiDemo.works(), "ships": UiDemo.ships(), "swap": UiDemo.swap()})})
			return [["", s.first_focus]])


## Situations a HUD can be in: [name, scene, what to change].
static func _situations() -> Array:
	var out := []
	var crowd := func(h: UiHud) -> void:
		var x := UiState.new()
		extreme(x)
		h.state.take({"objective": x.objective, "crew": x.crew, "player_name": LONG})
		for i in 3:
			h.state.said.emit({"who": LONG, "text": "Everybody hold on to something, the wind over this canyon is much worse than the tower told us it would be, and the left flap is stiff.", "channel": "Party", "kind": "speech"})
			h.state.notice.emit("The wick went out and its glass is lost. Too near the station, fly 10 km out (%d)" % i, "danger")
		h.state.prompts = ["use", "put_down", "strap", "wrist", "tool_use", "tool_aim", "lamp", "menu"].map(func(a: String) -> Dictionary: return {"action": a, "text": "Open the locked cargo door behind you", "hold": true, "off": "It is stuck"})
	out.append(["crowded foot", "hud_foot", crowd])
	out.append(["crowded air", "hud_air", func(h: UiHud) -> void:
		crowd.call(h)
		h.state.ship.merge({"hull": 0.1, "fuel": 0.01, "stalling": true, "heat": 0.95, "gear": 0.5, "panels": 0.5, "g": 7.0, "speed": 123456.0, "height": 9876543.0, "climb": -900.0}, true)
		h.chat.open()])
	out.append(["crowded space", "hud_space", crowd])
	out.append(["lost connection", "hud_space", func(h: UiHud) -> void: h.state.take({"retrying": true})])
	out.append(["over a menu", "hud_foot", func(h: UiHud) -> void:
		crowd.call(h)
		h.quiet = true])
	for l: Dictionary in [{"state": "asked"}, {"state": "queued", "queue": 12, "station": "Corrin Ring"}, {"state": "cleared", "station": "Corrin Ring", "pad": 14, "distance": 98765432.0, "height": 1234567.0, "side": -98765.0},
			{"state": "cleared", "station": "Corrin Ring", "pad": 1, "leaving": true, "door_s": 14.0, "side": 11.0, "distance": 5.0}, {"state": "landed", "station": "Vantry"}]:
		out.append(["landing %s" % l, "hud_air", func(h: UiHud) -> void: h.state.take({"landing": l})])
	for why: String in [""] + UiWords.WICK.keys():
		out.append(["wick %s" % why, "hud_wick", func(h: UiHud) -> void: h.state.take({"wick": UiDemo.wick(0.5, why)})])
	return out


func test_hud_everywhere() -> void:
	const Scenes := preload("res://ui/tests/scenes_hud.gd")
	var told := {}
	for text in TEXTS:
		UiSettings.shared().set_value("text_scale", text)
		for at: Array in _situations():
			for dims: Vector2 in [Vector2(1440, 810), Vector2(1440, 1152), Vector2(1440, 900), Vector2(1920, 810), Vector2(2880, 810)]:
				var box := SubViewport.new()
				box.size = Vector2i(dims)
				tree.root.add_child(box)
				var h: UiHud = (Scenes as GDScript).call(at[1], box)
				await frames(1)
				(at[2] as Callable).call(h)
				await frames(3)
				var all := h.blocks()
				if h.quiet:
					all.assign([h.speech, h.warnings, h.party].filter(func(c: Control) -> bool: return c.is_visible_in_tree() and c.size.y > 1).map(func(c: Control) -> Rect2: return Rect2(c.position, c.size)))
				var bad := ""
				for i in all.size():
					if not Rect2(Vector2.ZERO, dims).grow(1).encloses(all[i]): bad = "%s leaves the screen" % all[i]
					for j in i:
						if all[i].grow(-1).intersects(all[j].grow(-1)): bad = "%s covers %s" % [all[i], all[j]]
				if bad != "" and not told.has(at[0]):
					told[at[0]] = true
					check(false, "%s, %s, text %s: %s" % [at[0], dims, text, bad])
				box.free()


func test_people_everywhere() -> void:
	_setup()
	await _sweep("People", UiPeopleScreen.new, func(s: UiPeopleScreen, f: String) -> Array:
		if f != "no facts":
			s.link.names = {11: "Sam", 12: "Ari" if f == "normal" else LONG, 14: "Teo"}
			s.link.me = 11
			s.state.take({"social": UiDemo.social()})
		return [UiPeopleScreen.WAITING, UiPeopleScreen.PARTY, UiPeopleScreen.FRIENDS, UiPeopleScreen.NEAR, UiPeopleScreen.MET, UiPeopleScreen.COMPANY, UiPeopleScreen.RANKS, UiPeopleScreen.BLOCKED].map(func(g: String) -> Array:
			return [g, func() -> void:
				s.group = g
				s.refresh()
				s.first_focus()]))


func test_war_everywhere() -> void:
	_setup()
	await _sweep("War", UiWarScreen.new, func(s: UiWarScreen, f: String) -> Array:
		if f != "no facts":
			var facts := UiDemo.war()
			if f != "normal":
				facts["war"]["wars"][0]["them"]["name"] = LONG
			s.state.take({"social": facts})
		return [UiWarScreen.WARS, UiWarScreen.CHALLENGE, UiWarScreen.SHIPS].map(func(g: String) -> Array:
			return [g, func() -> void:
				s.group = g
				s.refresh()
				s.first_focus()]))


func test_systems_everywhere() -> void:
	_setup()
	await _sweep("Systems", UiSystemsScreen.new, func(s: UiSystemsScreen, f: String) -> Array:
		if f != "no facts" and s.state.combat.is_empty():
			s.state.combat = Fight.fight()
			s.state.combat.merge({"role": "Engineer", "fine": true}, true)
			s.state.combat["docked"] = {"price": 1234 if f == "normal" else 98765432, "seconds": 40, "left": null}
		return [["", s.first_focus]])


## Every page of the fitting screen, on a small ship and on one with a gun on every corner.
func test_fitting_everywhere() -> void:
	_setup()
	await _sweep("Fitting", FittingScreen.new, func(s: FittingScreen, f: String) -> Array:
		if f == "no facts":
			return [["", s.first_focus]]
		if s.link.game == null:
			var dock := UiDemo.Dock.new()
			dock.mounts = 2 if f == "normal" else 11
			s.link.attach(dock)
			s.state.combat = Fight.fight().merged({"role": "Engineer", "fine": true, "docked": {"price": 0, "seconds": 0, "left": null if f == "normal" else 39.0}}, true)
			s._look()
			s._lay_out()
		return ["", "bay:Reactor", "mount:1", "loose"].map(func(p: String) -> Array: return [p, func() -> void:
			s._open(p)]))


## What the server says of one base and its workbench.
static func making(base_name: String) -> Dictionary:
	var card := {"id": 9, "name": base_name, "body": 2, "lat": 36.0, "lon": -18.0, "rent_minutes": 5000, "last": [3, "NoFuel"]}
	var goods := ["copper_wire", "hull_plate", "metal_ore", "fine_steel"].map(func(g: String) -> Dictionary: return {"good": g, "kg": 8400, "quality": 500, "crates": [{"kind": g, "kg": 40, "by_hand": true}]})
	return {"open": true, "bases": true, "mine": [card],
		"base": {"card": card, "may": {"build": true, "own": true}, "plots": [[0, 0]], "modules": [{"id": 1, "kind": "tent", "x": 8, "z": 8, "turn": 0, "level": 1, "running": true, "on": true, "health": 900}],
			"queue": [], "power": [0, 0, 0, 0, 0], "air": true, "goods": goods, "room": 50000, "yard": [], "yard_room": 100, "racks": 4, "things": [], "crates": [],
			"guests": [{"id": 5, "name": base_name, "role": "Builder"}], "ore_left": 0, "log": [[3, "NoFuel"]]},
		"bench": {"bench": "base.9", "level": 0, "goods": goods, "crates": [], "things": [], "orders": [], "known": [], "trust": []}}


func test_bases_everywhere() -> void:
	_setup()
	var fill := func(s: UiScreen, f: String) -> void:
		if f != "no facts": s.state.take({"making": making("Dust & Tea" if f == "normal" else LONG)})
	await _sweep("Bases", HomesScreen.new, func(s: HomesScreen, f: String) -> Array:
		fill.call(s, f)
		return [HomesScreen.MINE, HomesScreen.GROUND].map(func(g: String) -> Array: return [g, s._pick_group.bind(g)]))
	var at_base := func() -> StoresScreen:
		var s := StoresScreen.new()
		s.at_base = true
		return s
	await _sweep("Stores", at_base, func(s: StoresScreen, f: String) -> Array:
		fill.call(s, f)
		return [StoresScreen.STORE, StoresScreen.YARD, StoresScreen.CRATES, StoresScreen.THINGS, StoresScreen.RACKS, StoresScreen.PEOPLE].map(func(g: String) -> Array: return [g, s._pick_group.bind(g)]))
	await _sweep("Workbench", CraftScreen.new, func(s: CraftScreen, f: String) -> Array:
		if f != "no facts": s.craft = Bases.craft()
		return CraftScreen.GROUPS.map(func(g: String) -> Array: return [g, func() -> void:
			s.group = g
			s.refresh()
			s.first_focus()]))
	await _sweep("Base", BaseScreen.new, func(s: BaseScreen, f: String) -> Array:
		if f != "no facts": s.base = Bases.base()
		return ["running", "build"].map(func(p: String) -> Array: return [p, func() -> void:
			s.open(p)
			s.first_focus()]))


## What a counter sells and what you have on, with names of any length.
static func shelf(name: String, price: int) -> Dictionary:
	var rows := []
	for k: Array in [["gun", "gun_a"], ["part", "sight_a"], ["ammo", "rounds_a"], ["thrown", "thrown_a"], ["blade", "blade_a"], ["care", "dressing"],
			["armour", "armour_a_helmet"], ["armour", "armour_a_chest"], ["armour", "armour_a_arms"], ["armour", "armour_a_legs"], ["armour", "armour_a_boots"],
			["armour", "armour_a_pack"], ["armour", "armour_a_pressure"], ["armour", "armour_a_skin"]]:
		rows.append({"id": k[1], "kind": k[0], "name": name, "line": name + " · 4.2 kg · Harrow", "price": price, "left": [null, 0, 12][rows.size() % 3]})
	return {"target": 1, "point": "", "rows": rows, "stored": [{"id": "sight_a", "sides": null, "parts": []}, {"id": "thrown_a", "sides": null, "parts": []},
		{"id": "armour_a_helmet", "sides": [0.2, 0.9, 1.0, 0.5], "parts": []}]}


static func kit(name: String) -> Dictionary:
	var gun := {"name": name, "loaded": 30, "capacity": 30, "spare": 1200, "mode": 0}
	return {"guns": [gun, gun], "in_hand": 0, "worn": [{"name": name, "sides": [0.2, 0.9]}, {"name": name, "sides": [1.0, 0.9]}],
		"blade": "blade_a", "thrown": [["thrown_a", 3]], "dressings": 4, "supplies": 2, "weight_kg": 32.0, "limit_kg": 30.0}


func test_shelf_everywhere() -> void:
	_setup()
	await _sweep("Shelf", ShelfScreen.new, func(s: ShelfScreen, f: String) -> Array:
		if f != "no facts":
			var name := "Harrow long rifle" if f == "normal" else LONG
			s.state.take({"shelf": shelf(name, 1200 if f == "normal" else 98765432), "fight": {"kit": kit(name)}})
		return ["", "gun", "armour:pressure"].map(func(k: String) -> Array: return [k, func() -> void:
			s.kind = k
			s.refresh()
			s.first_focus()]))


func test_kit_everywhere() -> void:
	_setup()
	await _sweep("Your gear", KitScreen.new, func(s: KitScreen, f: String) -> Array:
		if f != "no facts":
			var has := Kit.belongings("pile" if f == "normal" else "over")
			if f != "normal":
				for list: String in ["guns", "worn"]:
					for g: Dictionary in has["kit"][list]: g["name"] = LONG
				has["near"][0]["name"] = LONG
				has["near"][0]["who"] = 31
			s.state.take({"fight": has})
		return ["gun:0", "bag:loose:Mm68:Hot", "pile31:gear:0:patch_rattle"].map(func(k: String) -> Array: return [k, func() -> void:
			var t := s._find(k)
			if t != null:
				t.grab_focus()
				t.pressed.emit()
			else:
				s.first_focus()]))


class TestGame:
	extends RefCounted
	var place := "Vantry"
	func test_places() -> Array:
		return ["Corrin Ring", "Harrow"].map(func(g: String) -> Dictionary: return {"group": g, "id": "a", "name": place, "foot": true, "ship": true})
	func test_ships() -> Array: return [{"name": "Tern", "maker": place, "model": "tern"}]
	func has_preview(_p: String) -> bool: return place == "Vantry"
	func test_jobs() -> Array:
		return [{"key": "a", "title": "Medicine for " + place, "line": "Hauling, 1 crate", "about": "Take it to %s." % place, "station": "corrin", "seated": false, "fights": false}]


func test_test_menu_everywhere() -> void:
	_setup()
	await _sweep("Test menu", TestScreen.new, func(s: TestScreen, f: String) -> Array:
		if s.link.game == null: # it only opens in a game
			s.link.game = TestGame.new()
			if f != "normal" and f != "no facts": s.link.game.place = LONG
			s._places = s.link.game.test_places()
		return ["Try this", "Jobs", "Ships", "Repairs and supplies", "Time of day"].map(func(p: String) -> Array: return [p, func() -> void:
			s.open_page(p)
			s.first_focus()]))


func test_stories_everywhere() -> void:
	_setup()
	await _sweep("Stories", UiStoriesScreen.new, func(s: UiStoriesScreen, f: String) -> Array:
		if f != "no facts":
			s.state.take({"story": _tales(f == "extreme")})
		return UiStoriesScreen.GROUPS.map(func(g: Array) -> Array: return [g[1], func() -> void:
			s._pick_group(g[0])
			s.first_focus()]))
	await _sweep("Talk", UiTalkScreen.new, func(s: UiTalkScreen, f: String) -> Array:
		if f == "no facts":
			return [["", s.first_focus]]
		var long := f == "extreme"
		s.state.take({"story": _tales(long)})
		var says := {"who": LONG if long else "Vex", "text": UiDemo.stories()["stories"][0]["summary"].repeat(5 if long else 1)}
		return [["speaking", func() -> void:
				s.lines = [says, says]
				s.at = 0
				s._redraw()],
			["asking", func() -> void:
				s.lines = [says]
				s.at = 0
				s.why = UiWords.refusal("NotEnoughMoney")
				s._redraw()],
			["offering", func() -> void:
				s.hear({"type": "StoryTalk", "who": "Vex", "lines": [], "offer": {"id": "x", "title": "Second Place", "summary": says["text"], "begun": false}})
				s.offer = null]])


## The longest a writer could make them.
static func _tales(long: bool) -> Dictionary:
	var out := UiDemo.stories()
	if long:
		for s: Dictionary in out["stories"]:
			for k: String in ["title", "starts_with", "chapter", "objective", "way", "summary"]:
				s[k] = LONG + ", " + str(s[k]).repeat(3)
			if s["ask"] != null:
				for o: Dictionary in s["ask"]["options"]:
					o["text"] = str(o["text"]).repeat(3)
	return out


func test_gear_everywhere() -> void:
	_setup()
	for made: GDScript in [SuitLockerScreen, WorkbenchScreen]:
		await _sweep(made.get_global_name(), made.new, func(s: GearScreen, f: String) -> Array:
			if f != "no facts":
				Shot.fill(s)
			var slots := [""] if f == "no facts" else (["", "chest", "skin"] if s is SuitLockerScreen else ["", "sight"])
			return slots.map(func(p: String) -> Array: return [p, s.open_slot.bind(p)]))
	await _sweep("Range", RangeScreen.new, _plain)
	var at := FiringRange.new(null)
	at.set_process(false)
	tree.root.add_child(at)
	at.lane = 2
	await _sweep("Range lane", RangeScreen.new, _plain)
	at.free()
