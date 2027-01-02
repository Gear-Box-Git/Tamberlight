## A ship from her left side, nose to the left, twice: whole, and cut open along the middle so that her rooms show.
## Both are still pictures, drawn when the ship or the size changes and never again: she is heavy.
class_name ShipSide
extends Node

signal drawn

## Frames to draw after a change, so that what loads late is in the picture.
const DRAWS := 3
## Things this close to the middle are left out of the cut, so that no wall on it hides a room.
const PAST := 0.05

var whole: Texture2D
var cut: Texture2D
var box := AABB() ## all of her, in her own axes. Empty without a picture.
var _views: Array[SubViewport] = []
var _cameras: Array[Camera3D] = []
var _model := ""
var _ship: ShipModel
var _size := Vector2i.ZERO
var _tall := 0.0
var _due := 0


func _init() -> void:
	for i in 2:
		var v := SubViewport.new()
		v.own_world_3d = i == 0
		v.transparent_bg = true
		v.msaa_3d = Viewport.MSAA_4X
		v.render_target_update_mode = SubViewport.UPDATE_DISABLED
		add_child(v)
		if i == 1:
			v.world_3d = _views[0].find_world_3d()
		var c := Camera3D.new()
		c.projection = Camera3D.PROJECTION_ORTHOGONAL
		c.basis = Basis(Vector3.UP, -PI / 2.0)
		v.add_child(c)
		_views.append(v)
		_cameras.append(c)
	var air := Environment.new()
	air.background_mode = Environment.BG_COLOR
	air.background_color = Color(0, 0, 0, 0)
	air.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	air.ambient_light_color = Color("aebfc4")
	air.ambient_light_energy = 0.5
	air.tonemap_mode = Environment.TONE_MAPPER_AGX
	var world := WorldEnvironment.new()
	world.environment = air
	_views[0].add_child(world)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, -65, 0)
	sun.light_energy = 1.3
	sun.light_cull_mask = ~ShipModel.INSIDE_LAYER & 0xFFFFF
	_views[0].add_child(sun)
	whole = _views[0].get_texture()
	cut = _views[1].get_texture()


## `model` is her folder in assets/ships. An unknown one leaves `box` empty.
func show_ship(model: String) -> void:
	if model == _model:
		return
	_model = model
	if _ship != null:
		_ship.free()
	_ship = ShipModel.create(model) if model in ShipData.names() else null
	box = AABB()
	if _ship != null:
		_views[0].add_child(_ship)
		_ship.process_mode = Node.PROCESS_MODE_DISABLED
		_ship.draw_every_room = true
		_ship.set_aboard(true)
		_ship.see_every_room()
		box = _ship.data.box
	_due = DRAWS


## The picture is `size` pixels, and as tall as `metres`, with the middle of `box` in the middle.
func frame(size: Vector2i, metres: float) -> void:
	if _ship == null or size == _size and is_equal_approx(metres, _tall):
		return
	_size = size
	_tall = metres
	var far := box.size.x + 2.0
	for i in 2:
		_views[i].size = size
		_cameras[i].size = metres
		_cameras[i].position = Vector3(box.position.x - 1.0 if i == 0 else -PAST, box.get_center().y, box.get_center().z)
		_cameras[i].near = 0.01
		_cameras[i].far = far
	_due = DRAWS


func _process(_dt: float) -> void:
	if _due > 0 and _ship != null and _size.y > 0:
		_due -= 1
		for v in _views:
			v.render_target_update_mode = SubViewport.UPDATE_ONCE
		drawn.emit()
