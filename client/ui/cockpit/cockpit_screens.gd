class_name UiCockpitScreens
extends Node
## Lights up the screens in a ship model.
##
## The model holds a mesh for each screen, named `screen_` and a kind from UiCockpitPanel.KINDS or
## a name from OTHER_NAMES, with UVs 0..1 across the glass (4:3, top left is 0,0).
## A ShipModel knows its own screens, so there we go through set_screen_texture instead.
## Call: UiCockpitScreens.fit(ship_node, ui_state). Free the returned node to blank the screens.

## What to show on screens that ships call something else. Where a post has several screens, such
## as `screen_helm_1` to `screen_helm_5`, they take turns through the list.
const OTHER_NAMES := {
	"pilot": ["course", "main", "systems"], # the middle one, straight ahead, is flown by
	"helm": ["main", "course", "systems", "load", "radar"], "left": ["course", "radar", "load"], "right": ["systems", "load", "crew"],
	"map": ["course"], "navigator": ["course", "radar"], "cabin": ["course"], "passage": ["course", "crew"],
	"engine": ["systems", "load"], "engineer": ["systems", "load", "course", "crew"], "power": ["systems"],
	"scanner": ["radar", "course", "systems"], "scan": ["radar"], "probes": ["radar"], "traffic": ["radar", "course"], "gunner": ["radar", "systems"],
	"crane": ["load"], "tow": ["load"], "ore": ["load"], "medic": ["crew", "systems"],
}
## What is left of a screen where the ship's own fittings hide a part of it from the pilot's seat, in the
## panel's 640 x 480. The panel is drawn smaller, inside that. `test_cockpit_reading.gd` looks for itself.
const OPEN := {
	"arc_44": {"screen_main": Rect2(0, 44, 640, 436)}, # the hood over the screens
	"drudge": {"screen_load": Rect2(0, 0, 640, 405), "screen_systems": Rect2(0, 0, 640, 440)},
	"meridian": {"screen_main": Rect2(0, 88, 640, 392), "screen_load": Rect2(0, 60, 640, 420), "screen_map": Rect2(0, 60, 640, 420)},
	"relay": {"screen_main": Rect2(0, 88, 640, 392), "screen_crew": Rect2(0, 80, 640, 400)},
	"patience": {"screen_pilot_1": Rect2(0, 0, 480, 345), "screen_pilot_2": Rect2(0, 0, 640, 345), "screen_pilot_3": Rect2(160, 0, 480, 345)},
	"patience_wreck": {"screen_pilot_1": Rect2(0, 0, 480, 345), "screen_pilot_2": Rect2(0, 0, 640, 345), "screen_pilot_3": Rect2(160, 0, 480, 345)},
	"slow_lorry": {"screen_course": Rect2(0, 0, 640, 455), "screen_systems": Rect2(0, 0, 640, 455), "screen_load": Rect2(0, 0, 640, 385)},
	"stoat": {"screen_pilot_1": Rect2(0, 0, 640, 455), "screen_pilot_3": Rect2(0, 0, 640, 455)}, # the sticks
	"stoat_crew": {"screen_pilot_1": Rect2(0, 0, 540, 370), "screen_pilot_3": Rect2(100, 0, 540, 370)}, # the middle screen's rim
}
## Reefwright rims are rounded, and take the corners off every screen.
const ROUNDED := Rect2(42, 31, 556, 418)
const RATE := 15.0 ## redraws a second; one screen is redrawn per step, in turn

const BELLY_RATE := 10.0
const BELLY_PIXELS := Vector2i(640, 452) ## the same shape as the glass

var _views: Array[SubViewport] = []
var _belly: SubViewport
var _eye: Camera3D
var _panel_below: UiCockpitPanel
var _belly_wait := 0.0
var _next := 0
var _wait := 0.0


static func fit(ship: Node, state: UiState) -> UiCockpitScreens:
	var c := UiCockpitScreens.new()
	c.name = "CockpitScreens"
	if ship.has_method("set_screen_texture"):
		var shared := {} # kind and what is open of the glass -> SubViewport
		for s: StringName in ship.call("screen_names"):
			var kind := kind_of(s)
			# Screens that show the same thing share one picture.
			var open := open_glass((ship as ShipModel).data, s)
			if not shared.has([kind, open]):
				var panel := UiCockpitPanel.make(kind, state)
				if kind == "main":
					c._look_below(ship, panel)
				# The glass is 0.34 x 0.24 m, a little wider than 4:3.
				shared[[kind, open]] = c._view(panel, Vector2i(680, 480), open)
			var v: SubViewport = shared[[kind, open]]
			ship.call("set_screen_texture", s, v.get_texture())
			c.tree_exiting.connect(func() -> void:
				if is_instance_valid(ship):
					ship.call("set_screen_texture", s, null))
		ship.add_child(c)
		return c
	for m in ship.find_children("screen_*", "MeshInstance3D", true, false):
		c._add(m, UiCockpitPanel.make(kind_of(m.name), state))
	ship.add_child(c)
	return c


## The kind of panel for a screen in a model, and "systems" for names we do not know.
static func kind_of(screen: String) -> String:
	var k := screen.trim_prefix("screen_")
	if k in UiCockpitPanel.KINDS:
		return "systems" if k == "ship" else k
	var end := k.get_slice("_", k.get_slice_count("_") - 1)
	var turn := 0
	if end != k and (end.is_valid_int() or end.length() == 1):
		k = k.trim_suffix("_" + end)
		turn = maxi(int(end) - 1, 0) if end.is_valid_int() else end.unicode_at(0) - "a".unicode_at(0)
	if k in UiCockpitPanel.KINDS:
		return k
	var list: Array = OTHER_NAMES.get(k, ["systems"])
	return list[turn % list.size()]


## The part of a screen that the pilot can see.
static func open_glass(ship: ShipData, screen: String) -> Rect2:
	var whole := ROUNDED if ship.raw.get("maker", "") == "Reefwright" else Rect2(Vector2.ZERO, UiCockpitPanel.SIZE)
	return OPEN.get(ship.name, {}).get(screen, whole)


## Where a panel's own points land on a glass of which only `open` is to be seen.
static func inside(open: Rect2) -> Transform2D:
	var s := minf(open.size.x / UiCockpitPanel.SIZE.x, open.size.y / UiCockpitPanel.SIZE.y)
	return Transform2D(0.0, Vector2(s, s), 0.0, open.position + (open.size - UiCockpitPanel.SIZE * s) / 2.0)


func count() -> int:
	return _views.size()


func _view(panel: UiCockpitPanel, pixels: Vector2i, open := Rect2(Vector2.ZERO, UiCockpitPanel.SIZE)) -> SubViewport:
	var v := SubViewport.new()
	v.size = pixels
	v.disable_3d = true
	v.render_target_update_mode = SubViewport.UPDATE_ONCE
	v.add_child(panel)
	var back := ColorRect.new()
	back.color = UiCockpitPanel.BACK
	back.size = Vector2(pixels)
	var fit_in := inside(open)
	panel.position = (Vector2(pixels) - UiCockpitPanel.SIZE) / 2.0 + fit_in.origin
	panel.scale = fit_in.get_scale()
	v.add_child(back)
	v.move_child(back, 0)
	add_child(v)
	_views.append(v)
	return v


## Gives the main screen a camera under the hull, on ships that carry the mark for one.
func _look_below(ship: Node3D, panel: UiCockpitPanel) -> void:
	var marks: Dictionary = ship.data.raw.get("marks", {})
	if not marks.has("cam_belly"):
		return
	var at := UiGameLink._vector(marks["cam_belly"])
	_belly = SubViewport.new()
	_belly.size = BELLY_PIXELS
	_belly.render_target_update_mode = SubViewport.UPDATE_DISABLED
	_belly.positional_shadow_atlas_size = 0
	_eye = Camera3D.new()
	_eye.keep_aspect = Camera3D.KEEP_WIDTH
	_eye.fov = 90.0
	_eye.far = 20000.0
	_eye.cull_mask = 0xFFFFF & ~(ShipModel.OWN_HULL_LAYER | ShipModel.INSIDE_LAYER)
	_belly.add_child(_eye)
	add_child(_belly)
	panel.eye_at = at
	panel.below = _belly.get_texture()
	_panel_below = panel


## Straight down, with the nose at the top of the picture.
static func below(ship: Transform3D, at: Vector3) -> Transform3D:
	return ship * Transform3D(Basis(Vector3.RIGHT, Vector3.FORWARD, Vector3.UP), at)


func _film(dt: float) -> void:
	_belly_wait += dt
	if _belly == null or not _panel_below.shows_below() or _belly_wait < 1.0 / BELLY_RATE:
		return
	_belly_wait = 0.0
	_eye.global_transform = below((get_parent() as Node3D).global_transform.orthonormalized(), _panel_below.eye_at)
	_belly.render_target_update_mode = SubViewport.UPDATE_ONCE


func _add(mesh: MeshInstance3D, panel: UiCockpitPanel) -> void:
	var v := _view(panel, Vector2i(UiCockpitPanel.SIZE))
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(0.85, 0.85, 0.85)
	m.albedo_texture = v.get_texture()
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	mesh.material_override = m


func _process(dt: float) -> void:
	_film(dt)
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
