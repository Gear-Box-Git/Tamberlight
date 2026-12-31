class_name CombatScars
extends Node3D
## The damage on one ship's outside: scorch marks where shots got through, glowing while they are
## fresh. Lives on the ship's model. The marks come from the server, so everybody sees the same ones.

## Seconds a new mark glows.
const COOLS := 7.0
const REACH := 260.0
## The marks fade out between here and REACH + a third, so a far fight costs nothing.

static var _burnt: ImageTexture
static var _ember: ImageTexture

## Each is {"decal", "at", "size", "hot"}.
var marks: Array[Dictionary] = []


## `look` is what the game says in a "Look" event. `quiet` for damage that was there before we came.
func show_look(look: Dictionary, quiet: bool) -> void:
	var left := marks
	marks = []
	for m: Dictionary in look["marks"]:
		var old := left.filter(func(o: Dictionary) -> bool: return o["at"].is_equal_approx(m["at"]))
		if old.is_empty():
			marks.append({"decal": _decal(m), "at": m["at"], "size": m["size"], "hot": 0.0 if quiet else 1.0})
			continue
		var o: Dictionary = old[0]
		left.erase(o)
		if m["size"] > o["size"]:
			o["decal"].size = _size(m)
			o["size"] = m["size"]
			o["hot"] = 1.0
		marks.append(o)
	for o in left:
		o["decal"].queue_free()
	for o in marks:
		o["decal"].emission_energy = 6.0 * o["hot"]


func _process(dt: float) -> void:
	for m in marks:
		if m["hot"] > 0.0:
			m["hot"] = maxf(m["hot"] - dt / COOLS, 0.0)
			m["decal"].emission_energy = 6.0 * m["hot"] * m["hot"]


## A cold mark, for anything else that is burnt. The caller gives it a size and a place: it looks along its own -y.
static func soot() -> Decal:
	if _burnt == null:
		_paint()
	var d := Decal.new()
	d.texture_albedo = _burnt
	d.normal_fade = 0.35
	d.upper_fade = 0.05
	d.lower_fade = 0.05
	d.distance_fade_enabled = true
	return d


func _decal(m: Dictionary) -> Decal:
	if _burnt == null:
		_paint()
	var d := Decal.new()
	d.texture_albedo = _burnt
	d.texture_emission = _ember
	d.size = _size(m)
	# Only what faces outwards is burnt, not the cabin wall behind it.
	d.normal_fade = 0.35
	d.upper_fade = 0.05
	d.lower_fade = 0.05
	d.distance_fade_enabled = true
	d.distance_fade_begin = REACH
	d.distance_fade_length = REACH / 3.0
	var out: Vector3 = m["out"]
	var side := out.cross(Vector3.UP if absf(out.y) < 0.9 else Vector3.RIGHT).normalized()
	# Turned by where it is, so that no two look alike.
	side = side.rotated(out, m["at"].x * 3.1 + m["at"].y * 5.3 + m["at"].z * 1.7)
	# From the box round the ship half way in, which is as deep as any of her outside lies.
	d.transform = Transform3D(Basis(side, out, side.cross(out)), m["at"] - out * m["deep"] * 0.5)
	add_child(d)
	return d


static func _size(m: Dictionary) -> Vector3:
	return Vector3(m["size"], m["deep"] + 0.6, m["size"])


## Both pictures, once: soot with a bitten edge and streaks, and the hot middle.
static func _paint() -> void:
	const N := 128
	var noise := FastNoiseLite.new()
	noise.seed = 5
	noise.frequency = 0.045
	noise.fractal_octaves = 4
	var soot := Image.create(N, N, false, Image.FORMAT_RGBA8)
	var ember := Image.create(N, N, false, Image.FORMAT_RGBA8)
	for y in N:
		for x in N:
			var p := Vector2(x + 0.5, y + 0.5) / N * 2.0 - Vector2.ONE
			var rough := noise.get_noise_2d(x, y)
			var streak := noise.get_noise_2d(p.angle() * 60.0 + 300.0, 40.0) * 0.45
			var r := p.length() * (1.0 + rough * 0.5 + streak)
			var a := smoothstep(0.95, 0.25, r)
			var bare := smoothstep(0.24, 0.16, r)
			var tone := lerpf(0.018, 0.1 + 0.08 * rough, bare)
			soot.set_pixel(x, y, Color(tone, tone * 0.95, tone * 0.9, a * 0.96))
			var hot := smoothstep(0.42, 0.05, r + absf(rough) * 0.35)
			ember.set_pixel(x, y, Color(hot, hot * hot * 0.42, hot * hot * hot * 0.12, 1.0))
	soot.generate_mipmaps()
	ember.generate_mipmaps()
	_burnt = ImageTexture.create_from_image(soot)
	_ember = ImageTexture.create_from_image(ember)
