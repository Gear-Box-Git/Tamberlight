class_name Ember
extends Sprite3D
## The amber spark a ship leaves where its Wick drive took it away: small, steady and silent.
## It keeps its size on screen, so it can be found from far off. See docs/WICK_DRIVE.md.

const COLOUR := Color("facb95")
## It fades over its last seconds.
const FADE := 20.0

static var _spark: GradientTexture2D

var left := 0.0


static func create(seconds: float) -> Ember:
	var e := Ember.new()
	e.left = seconds
	if _spark == null:
		var g := Gradient.new()
		g.offsets = [0.0, 0.12, 0.3, 1.0]
		g.colors = [Color.WHITE, COLOUR, Color(COLOUR, 0.25), Color(COLOUR, 0.0)]
		_spark = GradientTexture2D.new()
		_spark.gradient = g
		_spark.fill = GradientTexture2D.FILL_RADIAL
		_spark.fill_from = Vector2(0.5, 0.5)
		_spark.fill_to = Vector2(1.0, 0.5)
	e.texture = _spark
	e.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	e.fixed_size = true
	e.pixel_size = 0.0006
	return e


func _process(delta: float) -> void:
	left -= delta
	modulate.a = clampf(left / FADE, 0.0, 1.0)
