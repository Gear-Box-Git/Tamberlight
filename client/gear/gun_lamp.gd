## The lamp fitted to a gun, lit: its beam, and the bright lens that others see from far off. It hangs beside the gun
## and not under it, so that it stays on while its holder looks through the glass and the gun is hidden.
class_name GunLamp
extends SpotLight3D

## For each lamp part: half the angle of its beam in degrees, and how bright.
const KINDS := {"light_torch": [16.0, 7.0], "light_flood": [40.0, 3.5]}

var lens := MeshInstance3D.new()


## `metres` is how far the part says it lights.
func _init(part: String, metres: float) -> void:
	var kind: Array = KINDS.get(part, KINDS["light_torch"])
	light_color = Color("f2f5ff")
	light_energy = kind[1]
	spot_angle = kind[0]
	spot_range = metres
	spot_angle_attenuation = 0.8
	# Without shadows it would light the far side of a wall, and give its holder away through it.
	shadow_enabled = true
	var ball := SphereMesh.new()
	ball.radius = 0.014 if part == "light_torch" else 0.022
	ball.height = ball.radius * 2.0
	var glow := StandardMaterial3D.new()
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.albedo_color = Color("f2f5ff")
	glow.emission_enabled = true
	glow.emission = Color("f2f5ff")
	glow.emission_energy_multiplier = 6.0
	ball.material = glow
	lens.mesh = ball
	lens.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(lens)


## The lamp part among these, or "".
static func part_of(parts: Array) -> String:
	for p: String in parts:
		if p in KINDS:
			return p
	return ""


## Puts it where the part sits on this gun, pointing where the barrel does.
func follow(gun: GunModel, part: String) -> void:
	var piece := gun.find_child(part, true, false) as Node3D
	var at: Vector3 = gun.to_local(piece.global_position) if piece != null else gun.to_local(gun.point("muzzle").global_position)
	# The glass is on the part. The beam starts just past the muzzle, or the barrel would throw its own shadow over
	# half of what is lit.
	var ahead := minf(at.z - 0.05, gun.to_local(gun.point("muzzle").global_position).z - 0.03)
	global_transform = gun.global_transform.translated_local(Vector3(at.x, at.y, ahead))
	lens.position = Vector3(0, 0, at.z - 0.06 - ahead)
