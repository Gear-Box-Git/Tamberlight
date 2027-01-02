class_name SuitStands
extends Node3D
## Suits on display in shops: the same cloth and armour that players wear, hung on the same bones, with nobody inside.
## `Place.suit` in art/places/kit/place.py puts them down. They are dressed when someone comes near, one piece a frame,
## stand still for ever, and are taken away again when nobody is.

const NEAR := 24.0  ## Metres. Beyond this nobody is dressed.
const SLACK := 6.0  ## So that someone at the edge does not make them come and go.
const FILE := "res://assets/character/suit_dray_body_%s%s.glb"
const OWN := ["plates", "pack", "helmet", "visor", "boots"]  ## Of the shared suit. Armour takes their place.
const SETTLE := 3  ## Frames for loose parts to come to rest, before they stop for good.

var _stands: Array[Dictionary] = []
var _rooms: Place


func _init(place: Place) -> void:
	name = "SuitStands"
	_rooms = place
	for s: Dictionary in place.data.suits:
		_stands.append({"spec": s, "at": Vector3(s.at[0], s.at[1], s.at[2]), "suit": null, "todo": [], "wait": 0})


## `eye` is the camera, in the place's own axes. Call it every frame.
func look_from(eye: Vector3) -> void:
	for s in _stands:
		var away: float = eye.distance_to(s.at)
		if s.suit == null and away < NEAR:
			_stand_up(s)
			return
		if s.suit and away > NEAR + SLACK:
			s.suit.queue_free()
			s.suit = null
		elif s.suit and s.todo:
			_put_on(s, s.todo.pop_front())
			s.wait = SETTLE
			return
		elif s.suit and s.wait > 0:
			s.wait -= 1
			if s.wait == 0:
				s.suit.process_mode = Node.PROCESS_MODE_DISABLED


## How many are fully dressed.
func count() -> int:
	return _stands.filter(func(s: Dictionary) -> bool: return s.suit != null and s.todo.is_empty()).size()


func _stand_up(s: Dictionary) -> void:
	var suit := (load(FILE % [s.spec.body, "" if s.spec.near else "_lod1"]) as PackedScene).instantiate() as Node3D
	suit.transform = Transform3D(Residents.tilted(_rooms, s.at) * Basis(Vector3.UP, deg_to_rad(s.spec.yaw)), s.at)
	add_child(suit)
	SuitLook.dress(suit, _maker(s))
	for m: MeshInstance3D in suit.find_children("*", "MeshInstance3D", true, false):
		m.visible = OWN.all(func(part: String) -> bool: return not m.name.begins_with(part))
	var bones := _bones(suit)
	GearPoses.strike(bones, "stand")
	var neck := BoneAttachment3D.new()  # a dark head form, for what is seen through a visor
	bones.add_child(neck)
	neck.bone_name = "head"
	var head := MeshInstance3D.new()
	head.mesh = _head()
	head.position.y = 0.07
	neck.add_child(head)
	SuitCollar.lamp_on(bones)
	s.suit = suit
	s.todo = ArmourModel.SLOTS.duplicate()
	_finish(s)


func _put_on(s: Dictionary, slot: String) -> void:
	ArmourModel.wear(_bones(s.suit), ArmourModel.BONES, _maker(s), (s.spec.kind as String).get_slice("_", 1), slot, [], 0.05, 0.0, "body_" + s.spec.body)
	_finish(s)


## Rooms' own lamps light them. They cast no shadow: every lamp that casts one would draw them all again.
func _finish(s: Dictionary) -> void:
	var layer := Place.INDOOR_LAYER if _rooms._indoors(s.at) else 1
	for g: GeometryInstance3D in s.suit.find_children("*", "GeometryInstance3D", true, false):
		g.layers = layer
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


static func _maker(s: Dictionary) -> String:
	return (s.spec.kind as String).get_slice("_", 0)


static func _bones(suit: Node3D) -> Skeleton3D:
	return suit.find_children("*", "Skeleton3D", true, false)[0]


static var _form: SphereMesh


static func _head() -> SphereMesh:
	if _form == null:
		_form = SphereMesh.new()
		_form.radius = 0.085
		_form.height = 0.24
		_form.radial_segments = 24
		_form.rings = 12
		var dark := StandardMaterial3D.new()
		dark.albedo_color = Color("1b1c1e")
		dark.roughness = 0.8
		_form.material = dark
	return _form
