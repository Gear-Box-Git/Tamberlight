class_name UiCockpitScreens
extends Node
## Lights up the screens in a ship model.
##
## The model holds a mesh for each screen, named `screen_course`, `screen_load`, `screen_systems`,
## `screen_flight` or `screen_radar`, with UVs 0..1 across the glass (4:3, top left is 0,0).
## A ShipModel knows its own screens, so there we go through set_screen_texture instead.
## Call: UiCockpitScreens.fit(ship_node, ui_state). Free the returned node to blank the screens.

const RATE := 15.0 ## redraws a second; one screen is redrawn per step, in turn

var _views: Array[SubViewport] = []
var _next := 0
var _wait := 0.0


static func fit(ship: Node, state: UiState) -> UiCockpitScreens:
	var c := UiCockpitScreens.new()
	c.name = "CockpitScreens"
	if ship.has_method("set_screen_texture"):
		for s: StringName in ship.call("screen_names"):
			var kind := str(s).trim_prefix("screen_")
			if kind in UiCockpitPanel.KINDS:
				# The glass is 0.34 x 0.24 m, a little wider than 4:3.
				var v := c._view(UiCockpitPanel.make(kind, state), Vector2i(680, 480))
				ship.call("set_screen_texture", s, v.get_texture())
				c.tree_exiting.connect(func() -> void:
					if is_instance_valid(ship):
						ship.call("set_screen_texture", s, null))
		ship.add_child(c)
		return c
	for m in ship.find_children("screen_*", "MeshInstance3D", true, false):
		var kind: String = str(m.name).trim_prefix("screen_")
		if kind in UiCockpitPanel.KINDS:
			c._add(m, UiCockpitPanel.make(kind, state))
	ship.add_child(c)
	return c


func count() -> int:
	return _views.size()


func _view(panel: UiCockpitPanel, pixels: Vector2i) -> SubViewport:
	var v := SubViewport.new()
	v.size = pixels
	v.disable_3d = true
	v.render_target_update_mode = SubViewport.UPDATE_ONCE
	v.add_child(panel)
	var back := ColorRect.new()
	back.color = UiCockpitPanel.BACK
	back.size = Vector2(pixels)
	panel.position = (Vector2(pixels) - UiCockpitPanel.SIZE) / 2.0
	v.add_child(back)
	v.move_child(back, 0)
	add_child(v)
	_views.append(v)
	return v


func _add(mesh: MeshInstance3D, panel: UiCockpitPanel) -> void:
	var v := _view(panel, Vector2i(UiCockpitPanel.SIZE))
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(0.85, 0.85, 0.85)
	m.albedo_texture = v.get_texture()
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	mesh.material_override = m


func _process(dt: float) -> void:
	if _views.is_empty():
		return
	_wait += dt
	if _wait < 1.0 / (RATE * _views.size()):
		return
	_wait = 0.0
	var v := _views[_next]
	_next = (_next + 1) % _views.size()
	(v.get_child(1) as UiCockpitPanel).queue_redraw()
	v.render_target_update_mode = SubViewport.UPDATE_ONCE
