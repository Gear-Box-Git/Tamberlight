## The ship on the fitting screen, seen three-quarter from her nose, with a name on a line to every slot.
## Her real model, drawn only when something about the picture has changed: she is heavy, and she stands still.
class_name FittingStage
extends GearStage

## Frames to draw after a change, so that what loads late is in the picture.
const DRAWS := 3
const FROM := Vector3(-0.85, 0.36, -0.6)

var labels := Labels.new()
var _ship: ShipModel
var _due := 0


func _init() -> void:
	super()
	labels.stage = self
	add_child(labels)
	view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	resized.connect(_frame_ship)


## `model` is her folder in assets/ships. An unknown one leaves the picture empty, and the names stay.
func show_ship(model: String, half: Vector3) -> void:
	if _shown == ["ship", model]:
		return
	_empty()
	_shown = ["ship", model]
	_ship = ShipModel.create(model) if model in ShipData.names() else null
	_box = AABB(-half, half * 2.0)
	if _ship != null:
		turntable.add_child(_ship)
		_ship.process_mode = Node.PROCESS_MODE_DISABLED
		_box = _ship.data.box
	_yaw = 0.0
	_frame_ship()
	_turned()


func _turned() -> void:
	super()
	_draw_again()


func _draw_again() -> void:
	_due = DRAWS
	labels.queue_redraw()


## So that she fills the picture from any side, with room for a row of names over her and one under her.
func _frame_ship() -> void:
	if _shown.is_empty() or _shown[0] != "ship" or size.y < 1.0:
		return
	camera.fov = 24
	var way := FROM.normalized()
	var tall := tan(deg_to_rad(camera.fov / 2.0))
	var wide := tall * size.x / size.y
	var free := clampf(1.0 - 2.6 * UiCallouts.row_height() / size.y, 0.4, 1.0)
	turntable.position = Vector3.ZERO
	# The corners of her box, as the camera sees them, tell how far off it has to be.
	var eye := Basis.looking_at(-way)
	var off := 0.0
	for i in 8:
		var c := eye.inverse() * (_box.get_endpoint(i) - _box.get_center())
		off = maxf(off, c.z + maxf(absf(c.x) / wide, absf(c.y) / (tall * free)))
	var middle := _box.get_center()
	camera.transform = Transform3D(eye, middle + way * off * 0.74)
	camera.near = 0.5
	camera.far = off * 4.0
	_draw_again()


func _process(dt: float) -> void:
	super(dt)
	if _due > 0 and is_visible_in_tree():
		_due -= 1
		view.render_target_update_mode = SubViewport.UPDATE_ONCE


## Where a place in the ship's axes is in the picture.
func seen(at: Vector3) -> Vector2:
	var p := camera.global_transform.affine_inverse() * (turntable.global_transform * at)
	var tall := tan(deg_to_rad(camera.fov / 2.0)) * maxf(0.01, -p.z)
	return Vector2(size.x / 2.0 + p.x / tall * size.y / 2.0, size.y / 2.0 - p.y / tall * size.y / 2.0)


class Labels:
	extends Control
	var stage: FittingStage
	## {"name", "at" in the ship's axes, "tone"}
	var slots: Array = []:
		set(v):
			slots = v
			queue_redraw()
	var chosen := -1:
		set(v):
			if v != chosen:
				chosen = v
				queue_redraw()
	var laid: Array = [] ## as `UiCallouts` placed them

	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		set_anchors_preset(Control.PRESET_FULL_RECT)

	func _draw() -> void:
		laid = []
		var all := []
		for i in slots.size():
			all.append({"at": stage.seen(slots[i]["at"]), "words": slots[i]["name"], "colour": UiStyle.tone(slots[i]["tone"]), "chosen": i == chosen})
		if all.is_empty() or size.y < 60.0:
			return
		for a: Dictionary in all:
			a["at"] = Vector2(a["at"]).clamp(Vector2(8, 8), size - Vector2(8, 8))
		var some := all
		if not UiCallouts.lay(all, Rect2(Vector2.ZERO, size)):
			some = all.filter(func(a: Dictionary) -> bool: return a["chosen"]) # no room for every name, so only the one in hand
			if not UiCallouts.lay(some, Rect2(Vector2.ZERO, size)):
				some = []
		UiCallouts.draw(self, some)
		laid = some
		for a: Dictionary in all:
			UiHudDraw.diamond(self, a["at"], 8 if a["chosen"] else 6, UiStyle.FILL if a["colour"] == UiStyle.TEXT else a["colour"], a["chosen"])
