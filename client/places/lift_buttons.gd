class_name LiftButtons
extends RefCounted
## The buttons of one lift: on the panel in the car and at its landings. One glows amber from when it is pressed until the
## lift is there, and white while the lift stands at its floor. The little screen over them says where it is or which way it goes.
## The plates are in the place's model: art/places/kit/lifts.py.

const SEEN := 30.0
const WORDS := 18.0  ## The screen's words cannot be read from further away.
const OFF := Color(0.16, 0.17, 0.17)
const CALLED := Color(1.0, 0.56, 0.12)
const HERE := Color(0.86, 0.95, 1.0)

static var _cap: CylinderMesh
static var _glass: Dictionary[Color, StandardMaterial3D] = {}

var lift: Dictionary  ## Its `_movers` entry in the place.
var called: Dictionary[int, bool] = {}
var _caps: Array = []  # [floor, MeshInstance3D]
var _screens: Array[Label3D] = []
var _shown := ""


func _init(place: Node3D, of: Dictionary) -> void:
	lift = of
	var car: Node3D = of.node
	for p: Dictionary in of.spec.panels:
		var parent := car if p.rides else place
		var to := car.transform.affine_inverse() if p.rides else Transform3D.IDENTITY # it stands at 0 now
		var turned := Basis(Vector3.UP, deg_to_rad(p.yaw))
		for i: int in p.buttons.size():
			var cap := MeshInstance3D.new()
			cap.mesh = _shape()
			cap.transform = to * Transform3D(turned * Basis(Vector3.RIGHT, PI / 2), Place._v(p.spots[i]))
			cap.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			cap.visibility_range_end = SEEN
			parent.add_child(cap)
			_caps.append([int(p.buttons[i]), cap])
		var screen := Label3D.new()
		screen.transform = to * Transform3D(turned, Place._v(p.screen) + turned.z * 0.002)
		screen.pixel_size = 0.0008
		screen.font_size = 44
		screen.outline_size = 0
		screen.modulate = CALLED
		screen.visibility_range_end = WORDS
		parent.add_child(screen)
		_screens.append(screen)
	show_state()


## Where it stands, 0 or 1, or -1 on the way.
func stands_at() -> int:
	return int(lift.open) if lift.open == lift.goal else -1


## Whether the button for `floor_at` is lit because the lift has still to go there.
func is_called(floor_at: int) -> bool:
	return called.get(floor_at, false) or (stands_at() < 0 and int(lift.goal) == floor_at)


## The floor nearest to `at`, which is in the place's own axes.
func floor_of(at: Vector3) -> int:
	var low := Place._v(lift.spec.origin)
	return int(at.distance_squared_to(low + Place._v(lift.spec.travel)) < at.distance_squared_to(low))


func words() -> String:
	if stands_at() >= 0:
		return String(lift.spec.stops[stands_at()]).to_upper()
	return "GOING UP" if (lift.goal > lift.open) == (lift.spec.travel[1] > 0.0) else "GOING DOWN"


func show_state() -> void:
	var state := "%d %s %s %s" % [stands_at(), lift.goal, is_called(0), is_called(1)]
	if state == _shown:
		return
	_shown = state
	for c: Array in _caps:
		c[1].material_override = _lamp(CALLED if is_called(c[0]) else HERE if stands_at() == c[0] else OFF)
	for s in _screens:
		s.text = words()
		s.font_size = mini(44, int(44 * 10.0 / s.text.length()))


static func _shape() -> CylinderMesh:
	if _cap == null:
		_cap = CylinderMesh.new()
		_cap.top_radius = 0.027
		_cap.bottom_radius = 0.03
		_cap.height = 0.016
		_cap.radial_segments = 28
		_cap.rings = 1
	return _cap


static func _lamp(color: Color) -> StandardMaterial3D:
	if not _glass.has(color):
		var m := StandardMaterial3D.new()
		m.albedo_color = color if color == OFF else color * 0.6
		m.roughness = 0.35
		if color != OFF:
			m.emission_enabled = true
			m.emission = color
			m.emission_energy_multiplier = 1.6
		_glass[color] = m
	return _glass[color]
