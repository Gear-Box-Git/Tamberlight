class_name UiSuitLamp
extends SpotLight3D
## The lamp on your own suit, on and off with "lamp" while on foot or floating. Only you see it: the
## server does not know of it yet.

## Where it sits on the chest: at the left of the collar, in front of the shoulder, so that it never lights the wearer.
const COLLAR := Vector3(-0.15, 0.2, -0.16)
const ENERGY := 2.4

var controls: UiControls
var on := false
var worn: Variant = null ## a Transform3D in the scene, from whoever knows the body. Without it, by the camera.
var spare := false ## a cave has lit its own already


static func make(c: UiControls) -> UiSuitLamp:
	var lamp := UiSuitLamp.new()
	lamp.controls = c
	lamp.top_level = true
	even_out(lamp)
	lamp.light_energy = ENERGY
	lamp.spot_angle = 36.0
	lamp.spot_angle_attenuation = 0.7
	lamp.visible = false
	return lamp


func _process(_dt: float) -> void:
	var walking := controls.context == "foot"
	if walking and Input.is_action_just_pressed("lamp"):
		on = not on
	var eye := get_viewport().get_camera_3d()
	visible = on and walking and not spare and eye != null
	if visible:
		global_transform = worn if worn is Transform3D else eye.global_transform


## Both suit lamps. Nearly as bright close by as far off: a real one is hundreds of times brighter at arm's length, and eyes
## make up for it where a picture only burns out. So a white cup stays a white cup at half a metre.
static func even_out(lamp: SpotLight3D) -> void:
	lamp.light_color = Color(1.0, 0.95, 0.87)
	lamp.light_specular = 0.3
	lamp.spot_range = 45.0
	lamp.spot_attenuation = 0.0


## Where the lamp of somebody's suit is, and that it points where they look. `SuitCollar` makes the lamp itself, where there is one.
static func on_suit(body: PersonRig, eyes: Basis) -> Transform3D:
	var made := _made(body)
	if made != null:
		return Transform3D(eyes.orthonormalized(), (made.call(&"beam") as Transform3D).origin)
	var bones := body.get_skeleton()
	var chest := bones.global_transform * bones.get_bone_global_pose(bones.find_bone("spine_03")).origin
	return Transform3D(eyes.orthonormalized(), chest + body.global_basis.orthonormalized() * COLLAR)


## Lights the glass of the lamp somebody wears, or puts it out.
static func shine(body: PersonRig, lit: bool) -> void:
	var made := _made(body)
	if made != null and made.get_meta(&"lit", null) != lit:
		made.set_meta(&"lit", lit)
		made.call(&"shine", lit)


static func _made(body: PersonRig) -> Node3D:
	var collar := body.get_node_or_null(^"SuitCollar")
	var made: Node3D = collar.get(&"lamp") if collar != null else null
	return made if made != null and made.visible else null
