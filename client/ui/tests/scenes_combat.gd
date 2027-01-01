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
