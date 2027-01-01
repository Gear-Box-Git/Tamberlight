class_name UiWristSlate
extends Node3D
## The slate on the forearm. Origin is the hinge, on top of the arm; +X runs along the arm,
## and the open screen faces +Z, towards the wearer. Sizes in metres.
##
## Folded (0) it lies over the arm with the glass protected underneath. Open (1) it stands
## up and leans back a little. Opening and closing are each their own move, never one
## played in reverse, and either may interrupt the other from wherever it is.

signal opened
signal folded

const SCREEN := Vector2(0.232, 0.145)
const RIM := 0.007
const ANGLE_FOLDED := PI / 2
const ANGLE_OPEN := -0.21
const OPEN_S := 0.42
const CLOSE_S := 0.32
## How bright white is on the glass, whatever the eyes are used to. More than this would glow.
const BRIGHT := 1.2
const NOWHERE := Vector2(-1, -1)

## 0 folded, 1 open.
var fold := 0.0:
	set(v):
		fold = clampf(v, 0, 1)
		if _lid != null:
			_lid.rotation.x = lerpf(ANGLE_FOLDED, ANGLE_OPEN, fold)
			_power()

var apps: UiWristApps
var viewport: SubViewport

var _lid: Node3D
var _glass: MeshInstance3D
var _from := 0.0
var _to := -1.0 # -1 when at rest
var _t := 0.0
var _long := 1.0
var _lit_only := false


static func make(state: UiState, link: UiGameLink) -> UiWristSlate:
	var s := UiWristSlate.new()
	s.apps = UiWristApps.make(state, link)
	return s


## The slate other players see: the same shape with a plain lit screen and no viewport.
func screen_only() -> UiWristSlate:
	_lit_only = true
	if apps != null:
		if viewport != null:
			viewport.queue_free()
			viewport = null
		else:
			apps.free()
		apps = null
	if _glass != null:
		_glass.material_override = _screen_material()
	return self


func _ready() -> void:
	if not _lit_only and apps != null:
		viewport = SubViewport.new()
		viewport.size = Vector2i(UiWristApps.SIZE)
		viewport.disable_3d = true
		viewport.handle_input_locally = true
		viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
		add_child(viewport)
		viewport.add_child(apps)
		apps.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_build()
	fold = fold


func _exit_tree() -> void:
	# Never leave a half-made move behind if the arm is removed.
	_to = -1.0


func open() -> void:
	_move(1.0, OPEN_S)


func close() -> void:
	_move(0.0, CLOSE_S)


func is_open() -> bool:
	return fold >= 1.0


## True from the moment it starts to open until it starts to close.
func raised() -> bool:
	return _to > 0.5 or (_to < 0.0 and fold >= 1.0)


func _move(to: float, whole: float) -> void:
	if is_equal_approx(fold, to):
		_to = -1.0
		return
	if _to == to:
		return
	_from = fold
	_to = to
	_t = 0.0
	_long = maxf(0.08, whole * absf(to - fold))


func _process(dt: float) -> void:
	advance(dt)
	if fold > 0.0 and viewport != null:
		_shine()


## Eyes used to the dark or to a lit room see the same picture: the glass makes up for the difference.
func _shine() -> void:
	var cam := get_viewport().get_camera_3d()
	var look := cam.get_world_3d().environment if cam != null else null
	var paint := _glass.material_override as StandardMaterial3D
	paint.albedo_color = Color.WHITE * (BRIGHT / maxf(look.tonemap_exposure, 0.3) if look != null else 1.0)


func advance(dt: float) -> void:
	if _to < 0.0:
		return
	_t = minf(_t + dt / _long, 1.0)
	# Opening springs off the clip and settles. Closing starts gently and lands flat.
	var k := 1.0 - pow(1.0 - _t, 3.0) if _to > 0.5 else _t * _t * (3.0 - 2.0 * _t)
	fold = lerpf(_from, _to, k)
	if _t >= 1.0:
		var done := _to
		_to = -1.0
		fold = done
		if done > 0.5:
			opened.emit()
		else:
			folded.emit()


func _power() -> void:
	var on := fold > 0.05
	_glass.visible = on
	if viewport != null:
		var want := SubViewport.UPDATE_WHEN_VISIBLE if on else SubViewport.UPDATE_DISABLED
		if viewport.render_target_update_mode != want:
			viewport.render_target_update_mode = want
		apps.visible = on


## Where a ray meets the screen, in screen pixels, or NOWHERE. Only the front counts.
func pixel(from: Vector3, dir: Vector3) -> Vector2:
	if _glass == null or fold < 0.5:
		return NOWHERE
	var inv := _glass.global_transform.affine_inverse()
	var o := inv * from
	var d := inv.basis * dir
	if o.z <= 0.0 or d.z >= -0.0001:
		return NOWHERE
	var p := o + d * (-o.z / d.z)
	var uv := Vector2(p.x / SCREEN.x + 0.5, 0.5 - p.y / SCREEN.y)
	if uv.x < 0.0 or uv.y < 0.0 or uv.x > 1.0 or uv.y > 1.0:
		return NOWHERE
	return uv * UiWristApps.SIZE


## Passes a mouse event through the camera on to the screen. True when it landed there.
func send_mouse(camera: Camera3D, e: InputEventMouse) -> bool:
	if viewport == null:
		return false
	var p := pixel(camera.project_ray_origin(e.position), camera.project_ray_normal(e.position))
	var released: bool = e is InputEventMouseButton and not e.pressed
	if p == NOWHERE and not released:
		return false
	var c: InputEventMouse = e.duplicate()
	c.position = p
	c.global_position = p
	viewport.push_input(c, true)
	return p != NOWHERE


## Keys and controller buttons. True when the screen used it.
func send_event(e: InputEvent) -> bool:
	if viewport == null or fold < 0.5:
		return false
	viewport.push_input(e, true)
	return viewport.is_input_handled()


func _build() -> void:
	var dark := _metal(Color("2a2d2e"), 0.55, 0.5)
	var steel := _metal(Color("9a9da0"), 0.35, 0.85)
	var worn := _metal(Color("6d7072"), 0.5, 0.75)
	# Fixed to the arm: a base plate, two clamps and the orange clip.
	_box(self, Vector3(0.150, 0.006, 0.050), Vector3(0, -0.012, 0), dark)
	for x in [-0.058, 0.058]:
		_box(self, Vector3(0.030, 0.020, 0.022), Vector3(x, -0.002, 0), worn)
	var clip := _metal(Color("c8803c"), 0.6, 0.05)
	_box(self, Vector3(0.011, 0.010, 0.044), Vector3(0.085, -0.008, 0.006), clip)
	_box(self, Vector3(0.011, 0.007, 0.010), Vector3(0.085, -0.002, 0.024), clip)

	_lid = Node3D.new()
	add_child(_lid)
	var bar := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.0065
	cyl.bottom_radius = 0.0065
	cyl.height = 0.150
	cyl.radial_segments = 20
	cyl.rings = 1
	bar.mesh = cyl
	bar.rotation.z = PI / 2
	bar.material_override = steel
	_lid.add_child(bar)
	_box(_lid, Vector3(0.030, 0.017, 0.017), Vector3.ZERO, worn)
	var low := 0.013 # the slate starts just above the bar
	var mid := low + RIM + SCREEN.y / 2
	var w := SCREEN.x + RIM * 2
	var h := SCREEN.y + RIM * 2
	_box(_lid, Vector3(w, h, 0.006), Vector3(0, mid, -0.004), dark)
	_box(_lid, Vector3(0.030, 0.012, 0.007), Vector3(0, 0.009, -0.004), worn)
	_box(_lid, Vector3(w, RIM, 0.011), Vector3(0, low + RIM / 2, -0.002), worn)
	_box(_lid, Vector3(w, RIM, 0.011), Vector3(0, low + h - RIM / 2, -0.002), dark)
	for s in [-1.0, 1.0]:
		_box(_lid, Vector3(RIM * 0.9, h + 0.008, 0.013), Vector3(s * (w - RIM * 0.4) / 2, mid, -0.002), steel)
	_box(_lid, Vector3(0.011, 0.004, 0.012), Vector3(0.02, low + h + 0.001, -0.002), steel)
	_glass = MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = SCREEN
	_glass.mesh = q
	_glass.position = Vector3(0, mid, 0.0)
	_glass.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_glass.material_override = _screen_material()
	_lid.add_child(_glass)


func _screen_material() -> Material:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color.WHITE
	if viewport != null:
		m.albedo_texture = viewport.get_texture()
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	else:
		m.albedo_color = Color("1c2c2f")
	return m


static func _metal(c: Color, rough: float, metallic: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rough
	m.metallic = metallic
	return m


static func _box(parent: Node3D, dims: Vector3, at: Vector3, m: Material) -> void:
	var i := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = dims
	i.mesh = b
	i.position = at
	i.material_override = m
	parent.add_child(i)
