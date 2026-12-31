class_name WindVfx
extends Node3D
## Dust the wind carries past a camera that is out of doors: grains in the air and low drifts over the ground.
## A clear day shows none. The thick air of a storm is the world's own haze; this gives it movement close by.
## Counts are the same at every graphics setting, because drifts hide things.

const GRAINS := 260
const DRIFTS := 46
const BOX := Vector3(9.0, 4.0, 9.0)
const DRIFT_BOX := Vector3(26.0, 1.0, 26.0)
## Wind, m/s, that starts to lift dust, and that lifts all it can.
const LIFTS := 7.0
const FULL := 20.0

var amount := 0.0
var _grains: MultiMeshInstance3D
var _drifts: MultiMeshInstance3D
var _run := Vector3.ZERO
var _last := Vector3.ZERO


func _init() -> void:
	_grains = _field(GRAINS, BOX, 0.0)
	_drifts = _field(DRIFTS, DRIFT_BOX, 2.2)
	visible = false


## Share of what the ground could give that is in the air. `storm` is the world's own dust, 0 to 1.
static func strength(wind: float, storm: float, loose: float) -> float:
	return clampf(smoothstep(LIFTS, FULL, wind) * 0.6 + storm, 0.0, 1.0) * loose


## Every frame. `eye` and `feet` are drawn positions; feet is the ground below, or null when that is not near.
func blow(delta: float, eye: Vector3, feet: Variant, up: Vector3, wind: Vector3, want: float, colour: Color) -> void:
	amount = VfxKit.approach(amount, want, 1.0, delta)
	visible = amount > 0.01
	var gone := wind * delta - (eye - _last)
	_last = eye
	if not visible:
		return
	var level := ShipVfx._level(up)
	# Whole boxes make no difference, and small numbers stay exact.
	_run += level.inverse() * gone
	_run = _run.posmodv(DRIFT_BOX * BOX * 2.0)
	_grains.global_transform = Transform3D(level, eye)
	_drifts.visible = feet != null
	if feet != null:
		_drifts.global_transform = Transform3D(level, feet)
	for f in [_grains, _drifts]:
		var m := f.material_override as ShaderMaterial
		m.set_shader_parameter("amount", amount)
		m.set_shader_parameter("run", _run)
		m.set_shader_parameter("wind", level.inverse() * wind)
		m.set_shader_parameter("colour", colour.lightened(0.15))


## The world moved by this much, or is drawn from elsewhere.
func shift_origin(offset: Vector3) -> void:
	_last += offset


func materials() -> Array[ShaderMaterial]:
	return [_grains.material_override, _drifts.material_override]


func _field(count: int, box: Vector3, size: float) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = VfxKit.quad()
	mm.instance_count = count
	for i in count:
		mm.set_instance_transform(i, Transform3D.IDENTITY)
	var f := MultiMeshInstance3D.new()
	f.multimesh = mm
	f.material_override = VfxKit.material("drift", {"noise2": VfxKit.noise2(), "box": box, "size": size})
	VfxKit.over_glass(f.material_override, true)
	f.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	f.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	f.custom_aabb = AABB(-box, box * 2.0).grow(size * 2.0)
	f.top_level = true
	add_child(f)
	return f
