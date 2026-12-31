class_name UiCockpitScreens
extends Node
## Lights up the screens in a ship model.
##
## The model holds a mesh for each screen, named `screen_course`, `screen_load`, `screen_systems`,
## `screen_flight` or `screen_radar`, with UVs 0..1 across the glass (4:3, top left is 0,0).
## Call: UiCockpitScreens.fit(ship_node, ui_state)

const RATE := 15.0 ## redraws a second; one screen is redrawn per step, in turn

var _views: Array[SubViewport] = []
var _next := 0
var _wait := 0.0


static func fit(ship: Node, state: UiState) -> UiCockpitScreens:
	var c := UiCockpitScreens.new()
	c.name = "CockpitScreens"
	for m in ship.find_children("screen_*", "MeshInstance3D", true, false):
		var kind: String = str(m.name).trim_prefix("screen_")
		if kind in UiCockpitPanel.KINDS:
			c._add(m, UiCockpitPanel.make(kind, state))
	ship.add_child(c)
	return c


func count() -> int:
	return _views.size()


func _add(mesh: MeshInstance3D, panel: UiCockpitPanel) -> void:
	var v := SubViewport.new()
	v.size = Vector2i(UiCockpitPanel.SIZE)
	v.disable_3d = true
	v.render_target_update_mode = SubViewport.UPDATE_ONCE
	v.add_child(panel)
	add_child(v)
	_views.append(v)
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
	(v.get_child(0) as UiCockpitPanel).queue_redraw()
	v.render_target_update_mode = SubViewport.UPDATE_ONCE
