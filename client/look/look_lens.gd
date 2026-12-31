class_name LookLens
extends CanvasLayer
## Film grain and slightly darker corners, over the world and under the interface.

const SHADER := preload("lens.gdshader")

var grain := 0.25:
	set(v):
		grain = v
		_skin.set_shader_parameter("grain", v)

var _skin := ShaderMaterial.new()


func _init() -> void:
	layer = -100
	_skin.shader = SHADER
	_skin.set_shader_parameter("grain", grain)
	var r := ColorRect.new()
	r.material = _skin
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(r)
