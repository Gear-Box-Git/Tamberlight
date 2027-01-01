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
	var s := _state(root)
	s.combat["role"] = "Engineer"
	s.combat["docked"] = {"price": 1234, "seconds": 40, "left": null}
	var screen := UiSystemsScreen.new()
	screen.setup(s, UiGameLink.new(s), null)
	screen.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(screen)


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
