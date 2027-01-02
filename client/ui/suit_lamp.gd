class_name UiSuitLamp
extends SpotLight3D
## The lamp on your own suit, on and off with "lamp" while on foot or floating. Only you see it: the
## server does not know of it yet.

## Set while a gun with a lamp of its own is in hand: the button is then for that one, and this stays as it is.
static var on_gun := false

const FOREHEAD := 1.62 ## metres above the feet

var controls: UiControls
var link: UiGameLink
var on := false


static func make(c: UiControls, l: UiGameLink) -> UiSuitLamp:
	var lamp := UiSuitLamp.new()
	lamp.controls = c
	lamp.link = l
	lamp.top_level = true
	lamp.light_color = Color("fff1dc")
	lamp.light_energy = 6.0
	lamp.spot_range = 45.0
	lamp.spot_angle = 32.0
	lamp.spot_angle_attenuation = 0.7
	lamp.visible = false
	return lamp


func _process(_dt: float) -> void:
	var walking := controls.context == "foot"
	if walking and not on_gun and Input.is_action_just_pressed("lamp"):
		on = not on
	var eye := get_viewport().get_camera_3d()
	visible = on and walking and eye != null
	if not visible:
		return
	global_transform = eye.global_transform
	# Seen from outside, the camera is behind you, but the lamp is still on your head.
	if link.game != null and link.game.has_method("transform_of"):
		var body: Transform3D = link.game.call("transform_of", link.me)
		var head := body * Vector3(0, FOREHEAD, 0)
		if body.origin != Vector3.ZERO and head.distance_to(eye.global_position) < 12.0:
			global_position = head - eye.global_basis.z * 0.2
