extends RefCounted
## Demo fight scenes for capture.gd.

const Fight := preload("res://ui/tests/test_combat.gd")


static func combat_hud(root: Node) -> void:
	_space(root)
	var s := _state(root)
	var h := UiHud.new().setup(s, UiGameLink.new(s), UiControls.new())
	var f := CombatHud.make(s)
	f.avoid = h.blocks
	root.add_child(f)
	root.add_child(h)


static func combat_repairs(root: Node) -> void:
	_space(root)
	var s := _state(root)
	var order := {"type": "FixHere"}
	s.combat.merge({"role": null, "incoming": [], "contacts": [], "ship": -1, "repairs": [
		{"at": Vector3(-0.8, -0.3, -3), "reach": 1.6, "near": true, "text": "Patch the reactor", "order": order},
		{"at": Vector3(1.4, 0.2, -5), "reach": 1.6, "near": false, "text": "Swap a fuse for the cooler", "order": order}]}, true)
	root.add_child(CombatHud.make(s))


static func combat_systems(root: Node) -> void:
	_engineer(root, UiSystemsScreen.new())


## The same aboard the ship named in the environment variable SHIP, with her real rooms and bays.
static func combat_systems_real(root: Node) -> void:
	var ship := OS.get_environment("SHIP") if OS.has_environment("SHIP") else "tern"
	var screen := _engineer(root, UiSystemsScreen.new())
	var s := screen.state.combat
	var rooms := []
	for r: Dictionary in ShipData.load_ship(ship).rooms:
		var i := rooms.size()
		rooms.append({"name": String(r.name).replace("_", " "), "at": (r.min + r.max) / 2.0, "half": (r.max - r.min) / 2.0, "fire": 0.6 if i == 1 else 0.0,
			"air": 0.3 if i == 2 else 1.0, "smoke": 0.0, "breach": i == 2, "vent": false, "people": 1 if i < 2 else 0})
	var parts := []
	for b: Dictionary in RealBays.state(ship).bays:
		parts.append({"name": b.name, "state": 0.3 if b.name == "Cooler" else 1.0, "note": "", "at": b.at, "room": 0})
	s.merge({"ship": 7, "rooms": rooms, "parts": parts}, true)
	screen.link.ships[7] = {"model": ship, "state": {}}
	screen._refresh()


## A gunner looks over the engineer's shoulder: everything is grey and says why.
static func combat_systems_looking_on(root: Node) -> void:
	_engineer(root, UiSystemsScreen.new()).state.combat.merge({"role": "Gunner", "fine": false, "docked": null, "incoming": []}, true)


static func fitting_slots(root: Node) -> void:
	_engineer(root, FittingScreen.new())


static func fitting_reactor(root: Node) -> void:
	_at(_engineer(root, FittingScreen.new()), "bay:Reactor", "group:Halloran", "row:BHalloran:2")


static func fitting_gun(root: Node) -> void:
	_at(_engineer(root, FittingScreen.new()), "mount:1", "group:beam", "row:Quill:1")


static func fitting_loose(root: Node) -> void:
	_at(_engineer(root, FittingScreen.new()), "loose", "", "unit:5")


static func _at(s: FittingScreen, slot: String, tab: String, row: String) -> void:
	s._open(slot)
	for key: String in [tab, row]:
		for b: Button in s.find_children("*", "Button", true, false):
			if key != "" and str(b.get_meta("key", "")) == key:
				if key == tab: b.pressed.emit()
				else: b.focus_entered.emit()
				break


## An engineer at a dock, with the game's answers made up.
static func _engineer(root: Node, screen: UiScreen) -> UiScreen:
	var s := _state(root)
	s.combat.merge({"role": "Engineer", "fine": true, "docked": {"price": 1234, "seconds": 40, "left": null}}, true)
	var link := UiGameLink.new(s)
	link.attach(UiDemo.Dock.new())
	var c := UiControls.new()
	root.add_child(link)
	root.add_child(c)
	screen.setup(s, link, c)
	screen.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(screen)
	return screen


static func _state(_root: Node) -> UiState:
	var s := UiState.new()
	UiDemo.fill(s, "space")
	s.combat = Fight.fight()
	s.ship["shield_note"] = s.combat["shield_note"]
	return s


static func _space(root: Node) -> void:
	var cam := Camera3D.new()
	root.add_child(cam)
	cam.make_current()
