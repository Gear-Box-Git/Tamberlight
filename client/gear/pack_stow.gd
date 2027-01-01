## Hangs a backpack on the rear of the seat while its wearer sits, and gives it back when they stand.
## Add one beside the pack that ArmourModel.wear made:
##   var stow := PackStow.new(); rig.add_child(stow); stow.set_up(rig, ArmourModel.wear(..., "pack", ...))
##   stow.room = PackStow.room_behind("tern", "seat_pilot")   # when they sit down
class_name PackStow
extends Node3D

const ROOMS := "res://gear/seat_room.json"
const SEATED := 6                                  # tl_core::person::Stance
const SECONDS := 1.2
const OVER := 0.55                                 # how far the pack lifts, to clear the headrest
const HIPS := 0.09                                 # the pelvis above the seat
const MIDDLE := 0.35                               # the pack's middle above the seat; art/gear/seat_room.py measures there

## Metres from the middle of the seat to the first clear space behind it. At 0 the seat has no back and the pack
## stays on. Below 0 there is no room, and the pack is put out of sight.
var room := -1.0

var _rig: Node3D
var _skeleton: Skeleton3D
var _hold: Node3D
var _pack: Node3D
var _hoses: Array[Node3D] = []
var _worn: Transform3D
var _box: AABB
var _way := 0.0
## Both ends of the way, in the rig's space. The back that the pack leaves, and the seat that it leaves, stay where they were.
var _from: Transform3D
var _to: Transform3D

static var _rooms := {}


static func room_behind(ship: String, seat: String) -> float:
	if _rooms.is_empty():
		_rooms = JSON.parse_string(FileAccess.get_file_as_string(ROOMS))
	return _rooms.get(ship, {}).get(seat, -1.0)


## From side to side, in metres. PersonRig.set_pack_width wants to know.
func width() -> float:
	return _box.size.x


func set_up(rig: Node3D, held: Array[Node3D]) -> void:
	_rig = rig
	_skeleton = rig.get_skeleton()
	for h in held:
		if h.name.ends_with("hose"):
			_hoses.append(h)
		else:
			_hold = h
	_pack = _hold.get_child(0)
	_worn = _pack.transform
	_box = AABB()
	for m: MeshInstance3D in _pack.find_children("*", "MeshInstance3D", true, false) + ([_pack] if _pack is MeshInstance3D else []):
		var at := Transform3D()
		var n: Node3D = m
		while n != _pack:
			at = n.transform * at
			n = n.get_parent()
		var b := at * m.get_aabb()
		_box = b if _box.size == Vector3.ZERO else _box.merge(b)


## After the rig has moved.
func _process(delta: float) -> void:
	if _pack:
		step(delta)


func step(delta: float) -> void:
	var seated: bool = _rig.get_stance() == SEATED and room != 0.0
	var before := _way
	_way = move_toward(_way, 1.0 if seated else 0.0, delta / SECONDS)
	for h in _hoses:
		h.visible = _way == 0.0
	_pack.visible = _way == 0.0 or room >= 0.0
	if _way == 0.0:
		if _pack.get_parent() != _hold:
			_pack.reparent(_hold, false)
			_pack.transform = _worn
		return
	if _pack.get_parent() != self:
		_pack.reparent(self, false)
	var own := global_transform.affine_inverse() * _skeleton.global_transform
	if seated:
		var hips := (own * _skeleton.get_bone_global_pose(_skeleton.find_bone(ArmourModel.BONES["hips"]))).origin
		var middle := _box.get_center()
		_to = Transform3D(Basis(), hips + Vector3(-middle.x, MIDDLE - HIPS - middle.y, maxf(room, 0.0) - _box.position.z))
	if before == 0.0 or not seated:
		var back := own * _skeleton.get_bone_global_pose(_skeleton.find_bone(ArmourModel.BONES["chest"])) * _worn
		# A living back is never quite still, so by the end of the way the pack has caught up with it.
		_from = back if before == 0.0 else _from.interpolate_with(back, minf(1.0, maxf(delta * 8.0, delta / (_way * SECONDS + delta))))
	# Up, over the seat, and down.
	_pack.transform = _from.interpolate_with(_to, smoothstep(0.1, 0.6, _way))
	var high := lerpf(_from.origin.y, _to.origin.y, smoothstep(0.6, 1.0, _way))
	_pack.position.y = high + OVER * smoothstep(0.0, 0.4, _way) * (1.0 - smoothstep(0.55, 1.0, _way))


func is_stowed() -> bool:
	return _way == 1.0
