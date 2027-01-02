## The Dray & Sons hand tool in someone's hand. Shows what the rules in tl-gear decided;
## it decides nothing itself.
class_name HandTool
extends Node3D

const MODEL := preload("res://assets/gear/tool/dray_hand_tool.glb")
## Same order as data/gear/tool.ron, which is also the order round the drum.
const HEADS: Array[StringName] = [&"Beam", &"Patch", &"Scan", &"Cutter", &"Drill", &"Med"]
## Matches `swap` in data/gear/tool.ron.
const SWAP_SECONDS := 0.35

var head := 0
var _model: Node3D
var _drum: Node3D
var _lever: Node3D
var _trigger: Node3D
var _turn: Tween


func _ready() -> void:
	_model = MODEL.instantiate()
	add_child(_model)
	GearLook.dress(_model, [], 0.35, 0.08)
	_drum = _model.find_child("drum")
	_lever = _model.find_child("mode_lever")
	_trigger = _model.find_child("trigger")


## Turn the drum to a head by the short way round. The lever moves first, then the drum.
func select(kind: StringName) -> void:
	var to := HEADS.find(kind)
	if to < 0 or to == head:
		return
	head = to
	if _turn:
		_turn.kill()
	_turn = create_tween()
	_turn.tween_property(_lever, "rotation:x", deg_to_rad(28), SWAP_SECONDS * 0.2)
	# From wherever the drum is now, which may be between two heads.
	_turn.tween_property(_drum, "rotation:z", _drum.rotation.z + wrapf(drum_angle(to) - _drum.rotation.z, -PI, PI), SWAP_SECONDS * 0.6)\
			.set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_turn.tween_property(_lever, "rotation:x", 0.0, SWAP_SECONDS * 0.2)
	_turn.tween_callback(func() -> void: _drum.rotation.z = drum_angle(head))


func set_trigger(held: bool) -> void:
	_trigger.rotation.x = deg_to_rad(-12) if held else 0.0


## Where beams, sparks and glue start.
func nozzle() -> Transform3D:
	return (_model.find_child("nozzle") as Node3D).global_transform


## Drum angle, in radians, that brings a head to the top.
static func drum_angle(index: int) -> float:
	return index * TAU / 6
