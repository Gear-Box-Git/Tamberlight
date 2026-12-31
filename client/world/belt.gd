class_name BeltView
extends Node3D
## Draws the Grindstone round one camera, next to world.tscn. Off unless a scene adds belt.tscn.
## See README.md in this folder.

## The last answer: richness, danger and area ("grindstone" where no law holds) at the camera.
var surroundings := {}

@onready var _rocks: Node3D = $Rocks
@onready var _band: ShaderMaterial = ($Band as MeshInstance3D).material_override
@onready var _points: ShaderMaterial = _rocks.point_material


func _ready() -> void:
	for m: ShaderMaterial in [_band, _points]:
		m.set_shader_parameter("sun_color", World.STAR)


## Call every frame after moving this node to the camera, with the same numbers as World.set_view.
func set_view(frame: int, x: float, y: float, z: float, seconds: float) -> void:
	var s: Dictionary = _rocks.look(frame, x, y, z, seconds)
	surroundings = s
	for m: ShaderMaterial in [_band, _points]:
		m.set_shader_parameter("sun_direction", s.sun_direction)
	_band.set_shader_parameter("band_basis", s.band_basis)
	_band.set_shader_parameter("band_camera", s.band_camera)
	_band.set_shader_parameter("hider_position", s.hider_position)
	_band.set_shader_parameter("hider_radius", s.hider_radius)
	_band.set_shader_parameter("ondra_pole", s.ondra_pole)
	_band.set_shader_parameter("strength", s.clear_air)
	$Band.visible = s.clear_air > 0.0
